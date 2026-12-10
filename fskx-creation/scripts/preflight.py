#!/usr/bin/env python3
"""
preflight.py - check (and where it is safe, repair) a FSKX working directory
BEFORE it is packaged.

    python preflight.py --local_dir <working_dir> [--no-fix] [--schema FILE]

What it does
  * repairs mechanical problems in metaData.json and says what it changed:
      classification -> upper case, dataType alias (INT -> INTEGER), numeric / boolean /
      list `value` -> string, STRING/FILE values -> double-escaped ("\\"x\\"")
  * reports problems that need a decision (ERROR = the platform will reject or the model
    cannot run; WARN = probably wrong, look at it)
  * validates metaData.json against the same relaxed schema the platform enforces

Exit code 0 = no ERROR, 1 = at least one ERROR.  create_fskx.py runs the same checks, so
packaging cannot silently skip them.

Compatible with Python 3.9+.  Optional: `pip install jsonschema` (schema check),
Rscript on PATH (R syntax check).
"""

import argparse
import ast
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

_HERE = Path(__file__).resolve().parent
if str(_HERE) not in sys.path:
    sys.path.insert(0, str(_HERE))

import fskx_common as C  # noqa: E402

# Our own copy first: the skill must work on its own (Claude Desktop installs every skill in a separate folder, a
# sibling skill folder cannot be assumed). tests/test_skills.py keeps the copy identical to the other skill's.
SCHEMA_CANDIDATES = [
    _HERE.parent / "references" / "genericModelMetadataSchema_104_relaxed.json",
    _HERE.parent.parent / "scientific-paper-extraction" / "references" / "genericModelMetadataSchema_104_relaxed.json",
]

R_BASE_PACKAGES = {"stats", "utils", "graphics", "grDevices", "methods", "datasets", "tools",
                   "parallel", "grid", "splines", "stats4", "compiler", "base"}

PY_IMPORT_TO_PIP = {
    "sklearn": "scikit-learn", "cv2": "opencv-python", "PIL": "pillow", "yaml": "pyyaml",
    "bs4": "beautifulsoup4", "skimage": "scikit-image", "dateutil": "python-dateutil",
    "mpl_toolkits": "matplotlib", "pkg_resources": "setuptools", "attr": "attrs",
}


class Report:
    def __init__(self):
        self.errors, self.warnings, self.fixes = [], [], []

    def error(self, msg):
        self.errors.append(msg)

    def warn(self, msg):
        self.warnings.append(msg)

    def fixed(self, msg):
        self.fixes.append(msg)

    @property
    def ok(self):
        return not self.errors

    def print(self):
        for m in self.fixes:
            print("  FIXED  %s" % m)
        for m in self.warnings:
            print("  WARN   %s" % m)
        for m in self.errors:
            print("  ERROR  %s" % m)
        print()
        print("preflight: %d error(s), %d warning(s), %d automatic fix(es)"
              % (len(self.errors), len(self.warnings), len(self.fixes)))


# ---------------------------------------------------------------------------
# metaData.json: normalisation
# ---------------------------------------------------------------------------
def _list_literal(values, lang):
    def one(v):
        if isinstance(v, bool):
            return ("True" if v else "False") if lang != "r" else ("TRUE" if v else "FALSE")
        if isinstance(v, (int, float)):
            return repr(v)
        return json.dumps(str(v), ensure_ascii=False)
    body = ", ".join(one(v) for v in values)
    return "c(%s)" % body if lang == "r" else "[%s]" % body


def author_email_warning(meta):
    """The platform marks a model whose first author has no e-mail with a warning (still valid)."""
    authors = (meta.get("generalInformation") or {}).get("author") or []
    if authors and isinstance(authors[0], dict) and "email" not in authors[0]:
        return ("generalInformation.author[0] has no e-mail address: the platform shows a warning. Add it only "
                "if the paper or the user gives one")
    return None


def normalise_metadata(meta, lang, rep):
    """Fix mechanical problems in place. Returns True if anything changed."""
    changed = False
    # an author e-mail that is no address ("Not stated in the publication", "") makes the model INVALID on the
    # platform; an absent one only gives a warning. The creator's is left alone: it must be asked for.
    authors = (meta.get("generalInformation") or {}).get("author") or []
    for i, person in enumerate(authors):
        if isinstance(person, dict) and "email" in person and "@" not in str(person["email"]):
            rep.fixed("author[%d]: removed email %r (not an address; leave the property out if it is not known)"
                      % (i, person.pop("email")))
            changed = True

    params = meta.get("modelMath", {}).get("parameter", [])
    for p in params:
        pid = p.get("id", "?")

        cl = p.get("classification")
        if isinstance(cl, str) and cl != cl.strip().upper():
            p["classification"] = cl.strip().upper()
            rep.fixed("parameter %s: classification %r -> %r" % (pid, cl, p["classification"]))
            changed = True

        dt = p.get("dataType")
        if isinstance(dt, str):
            up = dt.strip().upper()
            new = C.DATA_TYPE_ALIASES.get(up, up)
            if new != dt:
                p["dataType"] = new
                rep.fixed("parameter %s: dataType %r -> %r" % (pid, dt, new))
                changed = True

        if "value" in p and p["value"] is not None and not isinstance(p["value"], str):
            v = p["value"]
            if isinstance(v, bool):
                new = ("True" if v else "False") if lang != "r" else ("TRUE" if v else "FALSE")
            elif isinstance(v, (int, float)):
                new = repr(v)
            elif isinstance(v, list):
                new = _list_literal(v, lang)
            else:
                new = json.dumps(v, ensure_ascii=False)
            p["value"] = new
            rep.fixed("parameter %s: value %r is not a string -> %r" % (pid, v, new))
            changed = True
        elif p.get("value") is None and "value" in p:
            del p["value"]
            changed = True

        # STRING / FILE values must be double-escaped
        if (p.get("dataType") in ("STRING", "FILE")
                and p.get("classification") in ("INPUT", "CONSTANT")
                and isinstance(p.get("value"), str) and p["value"] != ""
                and not C.is_quoted(p["value"])):
            new = C.quote(p["value"])
            rep.fixed("parameter %s (%s): value %r was not double-escaped -> %s"
                      % (pid, p["dataType"], p["value"], new))
            p["value"] = new
            changed = True
    return changed


# ---------------------------------------------------------------------------
# script checks
# ---------------------------------------------------------------------------
def _py_imports(tree):
    mods = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            mods.update(a.name.split(".")[0] for a in node.names)
        elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
            mods.add(node.module.split(".")[0])
    return mods


def _stdlib():
    names = getattr(sys, "stdlib_module_names", None)
    if names:
        return set(names)
    return {"os", "sys", "re", "json", "math", "csv", "random", "itertools", "functools",
            "collections", "datetime", "time", "pathlib", "typing", "statistics", "io", "copy",
            "warnings", "dataclasses", "decimal", "fractions", "string", "textwrap", "logging",
            "argparse", "subprocess", "shutil", "tempfile", "zipfile", "glob", "pickle", "enum",
            "abc", "operator", "heapq", "bisect", "contextlib", "inspect", "numbers", "struct"}


def _norm_pkg(n):
    return re.sub(r"[-_.]+", "-", n).lower()


def _module_stores(tree):
    """Names bound at module level, including loop targets and assignments nested in if/for/while/with/try
    (but not inside function/class bodies, which have their own scope)."""
    names = set()

    def targets(t):
        if isinstance(t, ast.Name):
            names.add(t.id)
        elif isinstance(t, (ast.Tuple, ast.List)):
            for e in t.elts:
                targets(e)
        elif isinstance(t, ast.Starred):
            targets(t.value)

    def body(stmts):
        for n in stmts:
            if isinstance(n, ast.Assign):
                for t in n.targets:
                    targets(t)
            elif isinstance(n, (ast.AugAssign, ast.AnnAssign)):
                targets(n.target)
            elif isinstance(n, (ast.For, ast.AsyncFor)):
                targets(n.target)
                body(n.body)
                body(n.orelse)
            elif isinstance(n, (ast.While, ast.If)):
                body(n.body)
                body(n.orelse)
            elif isinstance(n, (ast.With, ast.AsyncWith)):
                for it in n.items:
                    if it.optional_vars is not None:
                        targets(it.optional_vars)
                body(n.body)
            elif isinstance(n, ast.Try):
                body(n.body)
                body(n.orelse)
                body(n.finalbody)
                for h in n.handlers:
                    body(h.body)
    body(tree.body)
    return names


IMAGE_SUFFIXES = (".png", ".svg", ".pdf", ".jpg", ".jpeg", ".gif", ".webp", ".bmp")


def _is_name(node, *names):
    return isinstance(node, ast.Name) and node.id in names


def _const_str(node):
    return node.value if isinstance(node, ast.Constant) and isinstance(node.value, str) else None


def _check_python_figures(tree, path, rep):
    """Rule 3 (SKILL.md): one Figure per paper figure, each saved as figNN_*.png with fig.savefig(); the main
    figure drawn last and left open (the platform saves it as plot.png after the script)."""
    created = saved = 0
    for node in ast.walk(tree):
        if not (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)):
            continue
        attr, recv = node.func.attr, node.func.value
        pyplot = _is_name(recv, "plt", "pyplot")
        if pyplot and attr in ("subplots", "figure"):
            created += 1
        if pyplot and attr == "close":
            arg = node.args[0] if node.args else None
            if arg is None or _const_str(arg) == "all":
                rep.error("%s: plt.close(%s) - the platform saves the open figure AFTER this script; with every "
                          "figure closed plot.png is BLANK. Close one specific figure, plt.close(fig), and leave the "
                          "main figure (drawn last) open." % (path.name, "" if arg is None else "'all'"))
        if attr == "savefig":
            saved += 1
            arg = node.args[0] if node.args else None
            name = _const_str(arg) if arg is not None else None
            if name is None and arg is None:
                for kw in node.keywords:
                    if kw.arg in ("fname",):
                        name = _const_str(kw.value)
            if pyplot:
                if name == "plot.png":
                    rep.warn("%s: plt.savefig('plot.png') is not needed (the platform saves the open figure as "
                             "plot.png) and with a closed figure it gives a blank plot; remove it" % path.name)
                else:
                    rep.warn("%s: plt.savefig(%r) - the platform DELETES lines containing plt.savefig(; to keep "
                             "this file use the Figure method: fig.savefig(%r, ...) (Rule 3)"
                             % (path.name, name or "...", name or "figNN_name.png"))
            elif name is not None:
                if name.startswith(("/", "\\")) or re.match(r"^[A-Za-z]:", name) or ".." in name.replace("\\", "/").split("/"):
                    rep.error("%s: savefig(%r) - write image files by bare file name into the working directory "
                              "(no absolute paths, no '..')" % (path.name, name))
                elif not name.lower().endswith(IMAGE_SUFFIXES):
                    rep.warn("%s: savefig(%r) has no image extension (%s): the Execution Tool shows only image "
                             "files" % (path.name, name, "/".join(IMAGE_SUFFIXES[:4])))
                elif name == "plot.png":
                    rep.warn("%s: fig.savefig('plot.png') - the platform writes plot.png itself from the open "
                             "figure and overwrites yours; use a name like fig01_<slug>.png" % path.name)
    if created == 1:
        rep.warn("%s draws ONE figure. Rule 3: reproduce every figure of the paper that the model can draw (one "
                 "fig.savefig('figNN_*.png') each, the main figure last and open) or say in the report why only one "
                 "(ignore this in Mode A / if the paper has no other reproducible figure)" % path.name)
    elif created > 1 and saved == 0:
        rep.warn("%s draws %d figures but saves none with fig.savefig('figNN_*.png'): give each paper figure its own "
                 "named file (Rule 3); the Execution Tool also captures unnamed figures, the platform only the last "
                 "open one" % (path.name, created))



def check_python(path, role, meta_ids, rep, declared):
    src = path.read_text(encoding="utf-8", errors="replace")
    try:
        tree = ast.parse(src)
    except SyntaxError as e:
        rep.error("%s: Python syntax error line %s: %s" % (path.name, e.lineno, e.msg))
        return None, None
    # the platform rejects the main guard in the model script
    for node in tree.body:
        if isinstance(node, ast.If) and isinstance(node.test, ast.Compare):
            t = node.test
            if (isinstance(t.left, ast.Name) and t.left.id == "__name__"):
                msg = ('%s: contains `if __name__ == "__main__":` - the platform rejects this '
                       "(the file is run as a script, not imported). Remove the guard and "
                       "dedent its body, or delete it." % path.name)
                if role == "model":
                    rep.error(msg)
                else:
                    rep.warn(msg)
    # visualization: several figures, each saved with the Figure method; the platform saves the *open* figure
    # itself as plot.png after the script (and deletes plt.savefig(...) lines, it only matches that text)
    if role == "visualization":
        _check_python_figures(tree, path, rep)
    # interactive calls make a headless run hang or fail
    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            f = node.func
            if isinstance(f, ast.Name) and f.id == "input":
                rep.error("%s: input() blocks a headless run" % path.name)
            if isinstance(f, ast.Attribute) and f.attr == "show" and role == "model":
                rep.warn("%s: .show() in the model script (plotting belongs in the visualization "
                         "script)" % path.name)
    # imports vs packages.json
    if declared is not None:
        std = _stdlib()
        decl = {_norm_pkg(n) for n in declared}
        for mod in sorted(_py_imports(tree)):
            if mod in std or mod in ("__future__",):
                continue
            pip = PY_IMPORT_TO_PIP.get(mod, mod)
            if _norm_pkg(pip) not in decl and _norm_pkg(mod) not in decl:
                rep.warn("%s imports '%s' but packages.json does not list '%s'"
                         % (path.name, mod, pip))
    # parameter ids assigned at top level; all module-level stores (for the OUTPUT-overwrite check)
    return set(C.top_level_assignments(src, "py")), _module_stores(tree)


def check_r(path, role, rep, declared):
    src = path.read_text(encoding="utf-8", errors="replace")
    rscript = shutil.which("Rscript")
    if rscript:
        r = subprocess.run([rscript, "-e", "invisible(parse(file=commandArgs(TRUE)[1]))", str(path)],
                           capture_output=True, text=True)
        if r.returncode != 0:
            rep.error("%s: R syntax error: %s" % (path.name, (r.stderr or r.stdout).strip()[-400:]))
    if declared is not None:
        decl = {n.lower() for n in declared}
        used = set(re.findall(r"\b(?:library|require|requireNamespace)\(\s*[\"']?([A-Za-z][A-Za-z0-9.]*)", src))
        used |= set(re.findall(r"\b([A-Za-z][A-Za-z0-9.]*)::", src))
        for pkg in sorted(used):
            if pkg not in R_BASE_PACKAGES and pkg.lower() not in decl:
                rep.warn("%s uses R package '%s' but packages.json does not list it" % (path.name, pkg))
    if role == "visualization" and re.search(r"\b(png|pdf|jpeg|svg|ggsave)\(", src):
        rep.warn("%s opens its own graphics device / ggsave: the platform wraps only scripts WITHOUT such a call in "
                 "png('plot.png'), so it will write no plot.png at all (the files you save still exist and the "
                 "Execution Tool shows them). Prefer the default device: every print(p)/plot() is one more figure "
                 "there, and the platform keeps the LAST one as plot.png - draw the main figure last." % path.name)
    if re.search(r"^\s*(readline|readLines\(\s*\"stdin\"|scan\(\s*file\s*=\s*\"stdin\")", src, re.M):
        rep.error("%s: reads from stdin - a headless run would block" % path.name)
    top = set(C.top_level_assignments(src, "r"))
    every = set(re.findall(r"^\s*([A-Za-z_.][A-Za-z0-9_.]*)\s*(?:<-|=(?!=))", src, re.M))   # incl. loop bodies
    return top, every


# ---------------------------------------------------------------------------
# schema
# ---------------------------------------------------------------------------
def check_schema(meta, schema_path, rep):
    try:
        import jsonschema
    except ImportError:
        rep.warn("jsonschema is not installed: metaData.json was NOT checked against the schema "
                 "(pip install jsonschema)")
        return
    path = Path(schema_path) if schema_path else next((p for p in SCHEMA_CANDIDATES if p.exists()), None)
    if not path or not path.exists():
        rep.warn("schema file not found (use --schema): metaData.json was NOT checked against the schema")
        return
    schema = json.loads(path.read_text(encoding="utf-8"))
    cls = jsonschema.validators.validator_for(schema)
    # check formats like the platform does: without a checker "email": "Not stated" would pass
    validator = cls(schema, format_checker=jsonschema.FormatChecker())
    errs = sorted(validator.iter_errors(meta), key=lambda e: list(map(str, e.absolute_path)))
    for e in errs[:25]:
        where = "$" + "".join("[%s]" % p if isinstance(p, int) else ".%s" % p for p in e.absolute_path)
        rep.error("schema: %s: %s" % (where, e.message[:220]))
    if len(errs) > 25:
        rep.error("schema: ... and %d more" % (len(errs) - 25))


# ---------------------------------------------------------------------------
# main entry
# ---------------------------------------------------------------------------
def run_preflight(local_dir, fix=True, schema_path=None):
    local_dir = Path(local_dir).resolve()
    rep = Report()

    meta_path = local_dir / "metaData.json"
    if not meta_path.is_file():
        rep.error("metaData.json not found in %s" % local_dir)
        return rep
    try:
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as e:
        rep.error("metaData.json is not valid JSON: %s" % e)
        return rep

    for sec in ("generalInformation", "scope", "dataBackground", "modelMath"):
        if sec not in meta:
            rep.error("metaData.json has no '%s' section" % sec)
    if not rep.ok:
        return rep

    gi = meta["generalInformation"]
    lang_str = gi.get("languageWrittenIn")
    if not lang_str:
        rep.error("generalInformation.languageWrittenIn is missing (e.g. \"Python 3.11\" or \"R 4.4\"); "
                  "the packaging step would silently assume R")
    elif not re.match(r"^(python|r|octave)\b", lang_str.strip(), re.I):
        rep.error("generalInformation.languageWrittenIn=%r must start with Python, R or Octave" % lang_str)
    lang = C.language_short(meta)

    # --- parameters -------------------------------------------------------
    changed = normalise_metadata(meta, lang, rep)
    warning = author_email_warning(meta)
    if warning:
        rep.warn(warning)
    params = meta["modelMath"].get("parameter", [])
    if not params:
        rep.error("modelMath.parameter is empty")
    seen = {}
    id_re = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$") if lang != "r" else re.compile(r"^[A-Za-z_.][A-Za-z0-9_.]*$")
    for i, p in enumerate(params):
        pid = p.get("id")
        if not pid:
            rep.error("modelMath.parameter[%d] has no id" % i)
            continue
        if pid in seen:
            rep.error("duplicate parameter id %r" % pid)
        seen[pid] = p
        if not id_re.match(pid):
            rep.error("parameter id %r is not a valid %s variable name" % (pid, C.language_name(lang)))
        if "." in pid and lang == "r":
            rep.warn("parameter id %r contains '.': the schema asks for letters, digits and '_' only" % pid)
        cl, dt = p.get("classification"), p.get("dataType")
        if cl not in C.CLASSIFICATIONS:
            rep.error("parameter %s: classification %r not in %s" % (pid, cl, C.CLASSIFICATIONS))
        if dt not in C.DATA_TYPES:
            rep.error("parameter %s: dataType %r not in %s" % (pid, dt, C.DATA_TYPES))
        if cl in ("INPUT", "CONSTANT") and not (isinstance(p.get("value"), str) and p["value"] != ""):
            rep.error("parameter %s (%s) has no value - sim.sedml cannot be written" % (pid, cl))
        if cl == "OUTPUT" and p.get("value"):
            rep.warn("parameter %s is an OUTPUT but has a value; it is ignored by sim.sedml" % pid)
        if "unit" not in p:
            rep.error("parameter %s has no unit (use \"[]\" for dimensionless)" % pid)
        if dt in ("DOUBLE", "INTEGER", "NUMBER") and cl in ("INPUT", "CONSTANT"):
            v = p.get("value", "")
            if isinstance(v, str) and C.is_quoted(v):
                rep.warn("parameter %s is %s but its value %s is quoted: it would be injected as text"
                         % (pid, dt, v))
        if dt == "FILE" and cl in ("INPUT", "CONSTANT") and isinstance(p.get("value"), str):
            fn = C.unquote(p["value"])
            if fn and not (local_dir / fn).exists():
                rep.error("parameter %s names the file %r which is not in the working directory" % (pid, fn))
    if lang == "py":
        for pid in seen:
            import keyword
            if keyword.iskeyword(pid):
                rep.error("parameter id %r is a Python keyword" % pid)

    n_in = sum(1 for p in params if p.get("classification") == "INPUT")
    n_out = sum(1 for p in params if p.get("classification") == "OUTPUT")
    if n_in == 0:
        rep.warn("no INPUT parameter: users cannot change anything in this model")
    if n_out == 0:
        rep.error("no OUTPUT parameter: sim.sedml would get no data generator and the platform "
                  "refuses the archive (listOfDataGenerators); declare the model results as OUTPUT")

    if changed and fix:
        meta_path.write_text(json.dumps(meta, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    elif changed:
        rep.warn("metaData.json needs the repairs listed as FIXED above (--no-fix: not written)")

    # --- files ------------------------------------------------------------
    try:
        main_name, viz_name, readme_name = C.script_names(local_dir, meta)
    except ValueError as e:
        rep.error(str(e))
        return rep

    def find(name):
        p = local_dir / name
        if p.exists():
            return p
        # R: model.R is renamed to model.r by create_fskx.py
        if name.endswith(".R") and (local_dir / (name[:-2] + ".r")).exists():
            return local_dir / (name[:-2] + ".r")
        if name.endswith(".r") and (local_dir / (name[:-2] + ".R")).exists():
            return local_dir / (name[:-2] + ".R")
        return None

    packages = None
    pj = local_dir / "packages.json"
    if pj.exists():
        try:
            pdata = json.loads(pj.read_text(encoding="utf-8"))
            packages = [x.get("Package", "") for x in pdata.get("PackageList", [])]
            pl = str(pdata.get("Language", ""))
            if pl and lang_str and pl.split()[0].lower() != lang_str.split()[0].lower():
                rep.error("packages.json Language %r and metaData languageWrittenIn %r disagree" % (pl, lang_str))
            if lang == "py" and not pdata.get("PackageList"):
                rep.warn("packages.json lists no packages")
            for x in pdata.get("PackageList", []):
                v = str(x.get("Version") or "")
                if lang == "py" and re.match(r"^\d+(\.\d+)?$", v):
                    rep.warn("packages.json: %s==%s is a guessed pin (it means %s.0, which often has no wheel for "
                             "the platform's Python 3.12; pip then tries to compile it and the whole package install "
                             "fails). Use the exact version you tested with (scripts/packages_json.py) or leave "
                             "Version empty." % (x.get("Package"), v, v))
        except (json.JSONDecodeError, AttributeError) as e:
            rep.error("packages.json is not valid: %s" % e)
    else:
        rep.warn("packages.json is missing: a stub with an EMPTY package list will be generated, "
                 "the platform then installs nothing for the model")

    mainp = find(main_name)
    if not mainp:
        rep.error("main script %r (fskx_config.json mainScript, default model.%s) not found" % (main_name, lang))
    vizp = find(viz_name)
    if not vizp:
        rep.warn("visualization script %r not found: an EMPTY one will be generated (no plot)" % viz_name)
    if not (local_dir / readme_name).exists():
        rep.warn("%s not found: a generic FSK-Lab boilerplate will be written; write a real README" % readme_name)

    input_ids = {pid for pid, p in seen.items() if p.get("classification") in ("INPUT", "CONSTANT")}
    output_ids = {pid for pid, p in seen.items() if p.get("classification") == "OUTPUT"}
    assigned_by_role = {}
    for role, path in (("model", mainp), ("visualization", vizp)):
        if not path:
            continue
        if lang == "py":
            assigned, stores = check_python(path, role, input_ids, rep, packages)
        elif lang == "r":
            assigned, stores = check_r(path, role, rep, packages)
        else:
            assigned = set(C.top_level_assignments(path.read_text(encoding="utf-8", errors="replace"), "py"))
            stores = assigned
        assigned_by_role[role] = set(stores or set())
        clash = sorted((assigned or set()) & input_ids)
        if clash:
            rep.error("%s assigns INPUT/CONSTANT parameter(s) %s at top level: this overrides the value "
                      "the user chose (sim.sedml injects them before the script runs). Delete the "
                      "assignment(s)." % (path.name, clash))

    # the platform reads the OUTPUT variables AFTER the visualization script: a visualization that
    # reassigns one (typically a loop variable called like the result) silently changes the result
    over = sorted(assigned_by_role.get("model", set()) & assigned_by_role.get("visualization", set()) & output_ids)
    if over:
        (rep.error if lang == "py" else rep.warn)(
            "visualization script reassigns OUTPUT variable(s) %s that the model script computes: the "
            "platform reads the outputs after the visualization, so the results would be wrong. Rename the "
            "variable in the visualization (e.g. loop variables)." % over)

    # OUTPUT variables must be produced by the model or visualization script
    if mainp:
        src_all = mainp.read_text(encoding="utf-8", errors="replace")
        if vizp:
            src_all += "\n" + vizp.read_text(encoding="utf-8", errors="replace")
        for pid, p in seen.items():
            if p.get("classification") == "OUTPUT" and not re.search(r"\b%s\b" % re.escape(pid), src_all):
                rep.warn("OUTPUT parameter %s does not appear in the model/visualization script" % pid)

    # --- schema -----------------------------------------------------------
    check_schema(meta, schema_path, rep)
    return rep


def main():
    ap = argparse.ArgumentParser(description="Check a FSKX working directory before packaging.")
    ap.add_argument("--local_dir", required=True)
    ap.add_argument("--no-fix", action="store_true", help="report only, do not rewrite metaData.json")
    ap.add_argument("--schema", help="schema file (default: the relaxed schema bundled with the skills)")
    a = ap.parse_args()
    print("=== FSKX preflight: %s ===" % a.local_dir)
    rep = run_preflight(a.local_dir, fix=not a.no_fix, schema_path=a.schema)
    rep.print()
    sys.exit(0 if rep.ok else 1)


if __name__ == "__main__":
    main()
