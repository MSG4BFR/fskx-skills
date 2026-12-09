#!/usr/bin/env python3
"""
run_fskx.py - run a .fskx archive headless, the way the FSKX platform's run-validator does.

    python run_fskx.py <file.fskx | extracted_dir> [--set name=value ...] [--keep DIR]
                       [--timeout 300] [--r-docker IMAGE]

What it does
  1. extracts the archive into a private temp directory (the archive is never modified)
  2. reads sim.sedml (INPUT/CONSTANT values), metadata.rdf (which file is model / visualization)
     and metaData.json (data types)
  3. writes ONE script:  parameter assignments + model script + visualization script
     (treated like the platform does: plt.show() -> savefig("plot.png"), other savefig removed,
     savefig("plot.png") appended when there is no plt.show(); R: png("plot.png") wrapper)
     + a block that stores every OUTPUT parameter in parameters.json
  4. runs it (Python: this interpreter, Agg backend; R: Rscript, or `docker run IMAGE`)
  5. reports: exit status, which OUTPUT parameters were produced, files created, last output

--set name=value overrides an INPUT for this run only (value as in sim.sedml, i.e. a string
needs its quotes:  --set 'organism="Listeria"'), so scenarios other than the default can be
tried: a model that only works for its default input is not finished.

Exit code: 0 = ran and every OUTPUT parameter exists, 1 = failed, 3 = R requested but
neither Rscript nor Docker is available.
"""

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile
import xml.etree.ElementTree as ET
from pathlib import Path

_HERE = Path(__file__).resolve().parent
if str(_HERE) not in sys.path:
    sys.path.insert(0, str(_HERE))

import fskx_common as C  # noqa: E402

IMAGE_SUFFIXES = (".png", ".svg", ".pdf", ".jpg", ".jpeg", ".gif", ".webp", ".bmp")

NS_RDF = "http://www.w3.org/1999/02/22-rdf-syntax-ns#"
NS_DC = "http://purl.org/dc/elements/1.1/"
NS_SEDML = "http://sed-ml.org/"

_NUMBER = re.compile(r"^[-+]?(\d+\.?\d*|\.\d+)([eE][-+]?\d+)?$")
_TRUE = {"true", "t", "yes", "1"}
_FALSE = {"false", "f", "no", "0"}


# ---------------------------------------------------------------------------
# value formatting (same decisions as the platform's run-validator)
# ---------------------------------------------------------------------------
def _is_list_literal(s, lang):
    s = s.strip()
    if lang == "py":
        return (s.startswith("[") and s.endswith("]")) or (s.startswith("(") and s.endswith(")"))
    return bool(re.match(r"^c\(.*\)$", s, re.S))


def literal_text(inner, lang):
    if lang == "py":
        return repr(inner)
    return '"%s"' % inner.replace("\\", "\\\\").replace('"', '\\"')


def format_value(raw, dtype, lang):
    value = (raw or "").strip()
    quoted = C.is_quoted(value)
    inner = C.unquote(value)
    dtype = (dtype or "").upper()
    t, f = ("True", "False") if lang == "py" else ("TRUE", "FALSE")
    if dtype == "BOOLEAN" and inner.strip().lower() in _TRUE | _FALSE:
        return t if inner.strip().lower() in _TRUE else f
    if not quoted and value.lower() in ("true", "false"):
        return t if value.lower() == "true" else f
    if _NUMBER.match(inner.strip()):
        if quoted and dtype in C.TEXT_TYPES:
            return literal_text(inner, lang)
        if lang == "py" and dtype == "INTEGER" and not re.match(r"^[-+]?\d+$", inner.strip()):
            fl = float(inner)
            if fl.is_integer():
                return str(int(fl))
        return inner.strip()
    if quoted:
        return inner.strip() if _is_list_literal(inner, lang) else literal_text(inner, lang)
    if dtype and dtype not in C.TEXT_TYPES:
        return value  # code: vectors, expressions, None, NA ...
    if _is_list_literal(value, lang):
        return value
    return literal_text(value, lang)


# ---------------------------------------------------------------------------
# archive parsing
# ---------------------------------------------------------------------------
def read_archive(root):
    meta = json.loads((root / "metaData.json").read_text(encoding="utf-8"))
    roles = {}
    rdf = ET.fromstring((root / "metadata.rdf").read_text(encoding="utf-8"))
    for desc in rdf.iter("{%s}Description" % NS_RDF):
        about = desc.get("{%s}about" % NS_RDF)
        for t in desc.findall("{%s}type" % NS_DC):
            if t.text and about and about != ".":
                roles.setdefault(t.text.strip(), []).append(about.lstrip("./") if about.startswith("./") else about.lstrip("/"))
    sed = ET.fromstring((root / "sim.sedml").read_text(encoding="utf-8"))
    values = {}
    first = next(iter(sed.iter("{%s}model" % NS_SEDML)), None)
    if first is not None:
        for ch in first.iter("{%s}changeAttribute" % NS_SEDML):
            values[ch.get("target")] = ch.get("newValue")
    return meta, roles, values


PY_FOOTER = '''
# === platform footer: store OUTPUT parameters ===
import json as _json
def _fskx_ser(o):
    try:
        import pandas as _pd
        if isinstance(o, _pd.DataFrame):
            return {"__dataframe__": True, "shape": list(o.shape), "columns": [str(c) for c in o.columns],
                    "head": _json.loads(o.head(20).to_json(orient="records"))}
        if isinstance(o, _pd.Series):
            return _json.loads(o.head(50).to_json())
    except ImportError:
        pass
    try:
        import numpy as _np
        if isinstance(o, _np.ndarray):
            return {"__ndarray__": True, "shape": list(o.shape), "head": o.reshape(-1)[:50].tolist()}
        if isinstance(o, _np.generic):
            return o.item()
    except ImportError:
        pass
    return repr(o)[:500]
_out = {}
for _n in %(outputs)s:
    if _n in globals():
        _out[_n] = globals()[_n]
    else:
        _out[_n] = {"__missing__": True}
with open("parameters.json", "w", encoding="utf-8") as _f:
    _json.dump(_out, _f, default=_fskx_ser, indent=1)
'''

R_FOOTER = '''
# === platform footer: store OUTPUT parameters ===
.fskx_out <- c(%(outputs)s)
.fskx_lines <- character(0)
for (.n in .fskx_out) {
  if (exists(.n, inherits = TRUE)) {
    .fskx_lines <- c(.fskx_lines, paste0("OK ", .n, " ", paste(class(get(.n)), collapse = "/"),
                                        " len=", length(get(.n))))
  } else {
    .fskx_lines <- c(.fskx_lines, paste0("MISSING ", .n))
  }
}
writeLines(.fskx_lines, "parameters.txt")
'''


def platform_viz(text, lang):
    """The visualization script as the platform runs it.
    Python: `plt.show()` -> savefig('plot.png') + close; savefig() calls with another file name are
            removed; when the script has no plt.show(), savefig('plot.png') + close is appended.
            (So a script that itself saves plot.png and closes the figure ends up with a BLANK
            plot.png - preflight.py reports this.)
    R:      without its own graphics device (png/pdf/jpeg/svg/ggsave) the script is wrapped in
            png('plot.png') ... dev.off()."""
    if lang == "py":
        out, shown = [], False
        for line in text.splitlines():
            if "plt.savefig(" in line and not line.strip().startswith("#") and "plot.png" not in line:
                continue
            if "plt.show()" in line:
                shown = True
                ind = line[:len(line) - len(line.lstrip())]
                out += [ind + 'plt.savefig("plot.png", dpi=300, bbox_inches="tight")', ind + "plt.close()"]
            else:
                out.append(line)
        if not shown:
            out += ["", 'plt.savefig("plot.png", dpi=300, bbox_inches="tight")', "plt.close()"]
        return "\n".join(out)
    if lang == "r":
        if any(d in text for d in ("png(", "pdf(", "jpeg(", "svg(", "ggsave(")):
            return text
        return 'png("plot.png", width=800, height=600)\n' + text + "\ndev.off()"
    return text


def plot_is_blank(path):
    """True if the image has (almost) no non-white pixel, None if it cannot be decided."""
    try:
        import matplotlib.image as mpimg
        import numpy as np
        img = mpimg.imread(str(path))
        rgb = img[..., :3]
        return float((rgb < 0.97).any(axis=-1).mean()) < 0.0005
    except Exception:  # noqa: BLE001 - optional check
        return None


def build_script(root, meta, roles, values, lang, overrides):
    dtypes = {p["id"]: p.get("dataType") for p in meta["modelMath"]["parameter"]}
    lines = []
    if lang == "py":
        lines += ["import matplotlib as _mpl", "_mpl.use('Agg')"] if _has("matplotlib") else []
    lines.append("# === INPUT PARAMETERS (sim.sedml) ===")
    merged = dict(values)
    merged.update(overrides)
    for name, raw in merged.items():
        lines.append("%s %s %s" % (name, "=" if lang == "py" else "<-", format_value(raw, dtypes.get(name), lang)))
    model = (roles.get("modelScript") or [None])[0]
    viz = (roles.get("visualizationScript") or [None])[0]
    lines.append("# === MODEL CODE (%s) ===" % model)
    lines.append((root / model).read_text(encoding="utf-8"))
    if viz and (root / viz).exists() and (root / viz).read_text(encoding="utf-8").strip():
        lines.append("# === VISUALIZATION CODE (%s) ===" % viz)
        lines.append(platform_viz((root / viz).read_text(encoding="utf-8"), lang))
    outputs = [p["id"] for p in meta["modelMath"]["parameter"] if str(p.get("classification")).upper() == "OUTPUT"]
    if lang == "py":
        lines.append(PY_FOOTER % {"outputs": json.dumps(outputs)})
    else:
        lines.append(R_FOOTER % {"outputs": ", ".join(json.dumps(o) for o in outputs)})
    return "\n".join(lines), outputs


def _has(mod):
    import importlib.util
    return importlib.util.find_spec(mod) is not None


def main():
    ap = argparse.ArgumentParser(description="Run a FSKX archive headless (platform-style).")
    ap.add_argument("fskx", help=".fskx file or an already extracted directory")
    ap.add_argument("--set", action="append", default=[], metavar="NAME=VALUE",
                    help="override an INPUT value for this run (value as in sim.sedml)")
    ap.add_argument("--keep", metavar="DIR", help="extract/run in DIR and keep the results there")
    ap.add_argument("--timeout", type=int, default=300)
    ap.add_argument("--r-docker", metavar="IMAGE", help="run R models in this Docker image if Rscript is missing")
    ap.add_argument("--quiet", action="store_true", help="do not print the model's output")
    a = ap.parse_args()

    overrides = {}
    for kv in a.set:
        if "=" not in kv:
            sys.exit("--set expects NAME=VALUE, got %r" % kv)
        k, v = kv.split("=", 1)
        overrides[k.strip()] = v

    src = Path(a.fskx)
    if not src.exists():
        sys.exit("not found: %s" % src)
    tmp_ctx = None
    if a.keep:
        work = Path(a.keep).resolve()
        work.mkdir(parents=True, exist_ok=True)
        if any(work.iterdir()):
            sys.exit("--keep directory must be empty: %s" % work)
    else:
        tmp_ctx = tempfile.TemporaryDirectory(prefix="fskx_run_")
        work = Path(tmp_ctx.name).resolve()
    root = work / "run"
    if src.is_dir():
        shutil.copytree(src, root)
    else:
        with zipfile.ZipFile(src) as zf:
            for n in zf.namelist():  # no path traversal
                if n.startswith("/") or ".." in Path(n).parts:
                    sys.exit("unsafe path in archive: %s" % n)
            zf.extractall(root)

    meta, roles, values = read_archive(root)
    lang = C.language_short(meta)
    for k in overrides:
        if k not in values:
            sys.exit("--set %s: not an INPUT/CONSTANT parameter of this model (%s)" % (k, ", ".join(values)))

    script, outputs = build_script(root, meta, roles, values, lang, overrides)
    script_name = "fullModelScript." + ("py" if lang == "py" else "r")
    (root / script_name).write_text(script, encoding="utf-8")

    env = dict(os.environ, MPLBACKEND="Agg", PYTHONIOENCODING="utf-8")
    before = {p.name for p in root.iterdir()}
    before_rel = {str(p.relative_to(root)) for p in root.rglob("*") if p.is_file()}
    if lang == "py":
        cmd = [sys.executable, script_name]
    elif lang == "r":
        if shutil.which("Rscript"):
            cmd = ["Rscript", script_name]
        elif a.r_docker and shutil.which("docker"):
            cmd = ["docker", "run", "--rm", "-v", "%s:/work" % root, "-w", "/work", a.r_docker, "Rscript", script_name]
        else:
            print("R model: neither Rscript nor --r-docker IMAGE available - NOT RUN")
            sys.exit(3)
    else:
        print("Octave models are not run by this tool - NOT RUN")
        sys.exit(3)

    print("Running %s (%s) with %d input value(s)%s ..." % (
        script_name, " ".join(cmd[:2]), len(values), " [%d overridden]" % len(overrides) if overrides else ""))
    try:
        r = subprocess.run(cmd, cwd=root, env=env, capture_output=True, text=True, timeout=a.timeout)
        rc, out, err = r.returncode, r.stdout, r.stderr
    except subprocess.TimeoutExpired as e:
        rc, out, err = 124, (e.stdout or b"").decode("utf-8", "replace") if isinstance(e.stdout, bytes) else (e.stdout or ""), \
            "TIMEOUT after %ds" % a.timeout

    status = []
    ok = rc == 0
    if not a.quiet and out.strip():
        print("--- stdout (last 25 lines) ---")
        print("\n".join(out.strip().splitlines()[-25:]))
    if rc != 0:
        print("--- stderr (last 40 lines) ---")
        print("\n".join(err.strip().splitlines()[-40:]))
        print("\nRESULT: FAILED (exit code %s)" % rc)
        print("The merged script is %s" % (root / script_name))
        if tmp_ctx and not a.keep:
            keep = Path(tempfile.mkdtemp(prefix="fskx_failed_"))
            shutil.copytree(root, keep / "run")
            print("Copied to %s for debugging" % (keep / "run"))
        sys.exit(1)

    missing = []
    if lang == "py":
        pj = root / "parameters.json"
        if pj.exists():
            data = json.loads(pj.read_text(encoding="utf-8"))
            for o in outputs:
                v = data.get(o)
                if isinstance(v, dict) and v.get("__missing__"):
                    missing.append(o)
                else:
                    s = json.dumps(v, ensure_ascii=False)
                    status.append("  OUTPUT %-24s %s" % (o, s[:110] + ("..." if len(s) > 110 else "")))
        else:
            missing = outputs
    else:
        pt = root / "parameters.txt"
        for line in (pt.read_text(encoding="utf-8").splitlines() if pt.exists() else []):
            if line.startswith("MISSING"):
                missing.append(line.split()[1])
            else:
                status.append("  OUTPUT " + line[3:])
    new = sorted(p.name for p in root.iterdir() if p.name not in before and p.name not in
                 ("parameters.json", "parameters.txt", script_name))
    print("\n".join(status))
    print("  files created: %s" % (", ".join(new) or "none"))
    # figures: what the platform shows (plot.png = the open figure at the end) and every image file the
    # script wrote (the FSKX Execution Tool shows all of them; Rule 3 = one file per paper figure)
    images = sorted(str(p.relative_to(root)) for p in root.rglob("*")
                    if p.is_file() and p.suffix.lower() in IMAGE_SUFFIXES and p.name != "plot.png"
                    and str(p.relative_to(root)) not in before_rel)
    platform_plot = (root / "plot.png").exists()
    print("  plot.png (what the platform shows): %s" % ("yes" if platform_plot else "NO"))
    print("  figure files written by the script: %s" % (("%d: %s" % (len(images), ", ".join(images))) if images else "none"))
    if lang == "py" and not platform_plot and not images:
        print("  NO figure at all: the visualization script produced no figure")
    blank = []
    for img in (["plot.png"] if platform_plot else []) + images:
        if img.lower().endswith(".png") and plot_is_blank(root / img):
            blank.append(img)
    seen = {}
    for img in images:
        digest = hashlib.sha256((root / img).read_bytes()).hexdigest()
        if digest in seen:
            print("  WARNING: %s and %s are identical files: two paper figures drawn into the same Figure?" % (seen[digest], img))
        seen.setdefault(digest, img)
    if blank:
        print("  WARNING: BLANK image(s): %s. Usual cause: a bare plt.close() / plt.close('all') (or savefig + close of "
              "the main figure) in the visualization script: the platform saves the OPEN figure after the script. "
              "Close only specific earlier figures with plt.close(fig) and leave the main figure open." % ", ".join(blank))
        missing = missing or []
    if len(images) == 0 and platform_plot:
        print("  NOTE: only plot.png. Rule 3: one named file per reproducible paper figure "
              "(fig.savefig('figNN_*.png')), the main figure last.")
    if missing:
        print("\nRESULT: FAILED - OUTPUT parameter(s) never defined by the scripts: %s" % ", ".join(missing))
        sys.exit(1)
    if blank:
        print("\nRESULT: FAILED - blank image")
        sys.exit(1)
    if a.keep:
        print("results kept in %s" % root)
    print("\nRESULT: OK")
    sys.exit(0)


if __name__ == "__main__":
    main()
