#!/usr/bin/env python3
"""
compare_original.py - prove that a harmonized FSKX archive still computes what the user's ORIGINAL
code computes (Mode A: existing code).

    python compare_original.py --original my_model.py  --archive model.fskx [--seed 1] [--vars a,b]
    python compare_original.py --original my_model.R   --archive model.fskx --r-docker rocker/r-ver:4.5

It runs
  A. the original script, unmodified (as `__main__`, headless), and
  B. the archive's script exactly as run_fskx.py runs it (sim.sedml values + model + visualization),
with the same random seed, each in its own copy of the archive's data files, and compares the OUTPUT
variables of the archive (or --vars) with a relative tolerance (--rtol, default 1e-9):
numbers, strings, lists, numpy arrays, pandas DataFrames/Series (Python); all.equal() (R).

Prerequisite: the INPUT/CONSTANT values in metaData.json are the values hard-coded in the original
code (that is what harmonizing means: the values move out of the script, they do not change).

Result per variable: MATCH / DIFF (shows the first difference) / NOT IN ORIGINAL (a new output; shown,
not an error) / MISSING IN ARCHIVE (error).  Exit code 0 = no DIFF and nothing missing, 1 otherwise,
3 = R requested but unavailable.
"""

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

_HERE = Path(__file__).resolve().parent
if str(_HERE) not in sys.path:
    sys.path.insert(0, str(_HERE))

import fskx_common as C  # noqa: E402
import run_fskx as R  # noqa: E402

PY_DRIVER = r'''
import json, math, os, sys, traceback, random
orig, merged, d1, d2, seed, rtol, names = sys.argv[1:8]
names = json.loads(names); seed = int(seed); rtol = float(rtol)
os.environ["MPLBACKEND"] = "Agg"

def reseed():
    random.seed(seed)
    try:
        import numpy as np
        np.random.seed(seed)
    except ImportError:
        pass

def run(path, cwd, as_main):
    ns = {"__name__": "__main__" if as_main else "fskx", "__file__": path}
    old = os.getcwd(); os.chdir(cwd)
    sys.path.insert(0, cwd)
    try:
        reseed()
        exec(compile(open(path, encoding="utf-8").read(), path, "exec"), ns)
    finally:
        os.chdir(old); sys.path.remove(cwd)
        try:
            import matplotlib.pyplot as plt
            plt.close("all")
        except ImportError:
            pass
    return ns

def norm(v):
    try:
        import numpy as np
        if isinstance(v, np.ndarray): return norm(v.tolist())
        if isinstance(v, np.generic): return v.item()
    except ImportError:
        pass
    try:
        import pandas as pd
        if isinstance(v, pd.DataFrame): return {"__df__": [str(c) for c in v.columns], "rows": norm(v.values.tolist())}
        if isinstance(v, pd.Series): return {"__series__": norm(v.values.tolist())}
    except ImportError:
        pass
    if isinstance(v, (list, tuple)): return [norm(x) for x in v]
    if isinstance(v, dict): return {str(k): norm(x) for k, x in v.items()}
    return v

def diff(a, b, path="value"):
    if isinstance(a, bool) or isinstance(b, bool) or a is None or b is None:
        return None if a == b else "%s: %r != %r" % (path, a, b)
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        if isinstance(a, float) and math.isnan(a) and isinstance(b, float) and math.isnan(b): return None
        return None if math.isclose(a, b, rel_tol=rtol, abs_tol=1e-12) else "%s: %r != %r" % (path, a, b)
    if isinstance(a, list) and isinstance(b, list):
        if len(a) != len(b): return "%s: length %d != %d" % (path, len(a), len(b))
        for i, (x, y) in enumerate(zip(a, b)):
            d = diff(x, y, "%s[%d]" % (path, i))
            if d: return d
        return None
    if isinstance(a, dict) and isinstance(b, dict):
        if a.keys() != b.keys(): return "%s: keys %s != %s" % (path, sorted(a)[:5], sorted(b)[:5])
        for k in a:
            d = diff(a[k], b[k], "%s.%s" % (path, k))
            if d: return d
        return None
    return None if a == b else "%s: %s %r != %s %r" % (path, type(a).__name__, str(a)[:60], type(b).__name__, str(b)[:60])

try:
    ns1 = run(orig, d1, True)
except BaseException:
    print("ORIGINAL FAILED"); traceback.print_exc(); sys.exit(2)
try:
    ns2 = run(merged, d2, False)
except BaseException:
    print("ARCHIVE FAILED"); traceback.print_exc(); sys.exit(2)
for n in names:
    if n not in ns2: print("MISSING_ARCHIVE", n); continue
    if n not in ns1: print("NEW", n, repr(norm(ns2[n]))[:80]); continue
    d = diff(norm(ns1[n]), norm(ns2[n]))
    print("MATCH" if d is None else "DIFF", n, d or "")
'''

R_DRIVER = r'''
args <- commandArgs(TRUE)
orig <- args[1]; merged <- args[2]; d1 <- args[3]; d2 <- args[4]; seed <- as.integer(args[5]); tol <- as.numeric(args[6])
vars <- strsplit(args[7], ",")[[1]]
runit <- function(path, dir) {
  e <- new.env(parent = globalenv()); old <- setwd(dir); on.exit(setwd(old))
  set.seed(seed)
  sys.source(path, envir = e, keep.source = FALSE)
  e
}
e1 <- tryCatch(runit(orig, d1), error = function(err) { cat("ORIGINAL FAILED:", conditionMessage(err), "\n"); quit(status = 2) })
e2 <- tryCatch(runit(merged, d2), error = function(err) { cat("ARCHIVE FAILED:", conditionMessage(err), "\n"); quit(status = 2) })
for (v in vars) {
  if (!exists(v, envir = e2, inherits = FALSE)) { cat("MISSING_ARCHIVE", v, "\n"); next }
  if (!exists(v, envir = e1, inherits = FALSE)) { cat("NEW", v, "\n"); next }
  r <- all.equal(get(v, envir = e1), get(v, envir = e2), tolerance = tol)
  if (isTRUE(r)) cat("MATCH", v, "\n") else cat("DIFF", v, paste(r, collapse = " | "), "\n")
}
'''


def main():
    ap = argparse.ArgumentParser(description="Compare the original code with the harmonized archive.")
    ap.add_argument("--original", required=True, help="the user's original model script (.py / .R), unmodified")
    ap.add_argument("--archive", required=True, help="the harmonized .fskx")
    ap.add_argument("--seed", type=int, default=1, help="random seed set before each run (default 1)")
    ap.add_argument("--vars", help="comma-separated variables to compare (default: the OUTPUT parameters)")
    ap.add_argument("--rtol", type=float, default=1e-9)
    ap.add_argument("--r-docker", metavar="IMAGE")
    a = ap.parse_args()

    orig = Path(a.original).resolve()
    if not orig.is_file():
        sys.exit("not found: %s" % orig)
    with tempfile.TemporaryDirectory(prefix="fskx_cmp_") as tmp:
        tmp = Path(tmp).resolve()
        new = tmp / "new"
        with zipfile.ZipFile(a.archive) as zf:
            zf.extractall(new)
        meta, roles, values = R.read_archive(new)
        lang = C.language_short(meta)
        if (lang == "r") != (orig.suffix.lower() == ".r"):
            sys.exit("language mismatch: archive is %s, original is %s" % (C.language_name(lang), orig.suffix))
        script, outputs = R.build_script(new, meta, roles, values, lang, {})
        merged = new / ("fullModelScript." + ("py" if lang == "py" else "r"))
        merged.write_text(script, encoding="utf-8")
        names = [v.strip() for v in a.vars.split(",")] if a.vars else outputs
        old = tmp / "orig"
        shutil.copytree(new, old, ignore=shutil.ignore_patterns("fullModelScript.*", "parameters.*"))
        orig_copy = old / ("__original__" + orig.suffix)
        shutil.copy(orig, orig_copy)

        if lang == "py":
            cmd = [sys.executable, "-c", PY_DRIVER, str(orig_copy), str(merged), str(old), str(new),
                   str(a.seed), str(a.rtol), json.dumps(names)]
        else:
            drv = tmp / "driver.R"
            drv.write_text(R_DRIVER, encoding="utf-8")
            if shutil.which("Rscript"):
                cmd = ["Rscript", str(drv), str(orig_copy), str(merged), str(old), str(new), str(a.seed),
                       str(a.rtol), ",".join(names)]
            elif a.r_docker and shutil.which("docker"):
                cmd = ["docker", "run", "--rm", "-v", "%s:/w" % tmp, "-w", "/w", a.r_docker, "Rscript", "/w/driver.R",
                       "/w/orig/" + orig_copy.name, "/w/new/" + merged.name, "/w/orig", "/w/new", str(a.seed),
                       str(a.rtol), ",".join(names)]
            else:
                print("R original: neither Rscript nor --r-docker IMAGE available - NOT RUN")
                sys.exit(3)
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=900)
        out = r.stdout.strip().splitlines()
        results = [l for l in out if l.split(" ", 1)[0] in ("MATCH", "DIFF", "NEW", "MISSING_ARCHIVE")]
        print("Comparing %s with %s (seed %d, rtol %g)" % (orig.name, Path(a.archive).name, a.seed, a.rtol))
        if r.returncode == 2 or not results and r.returncode != 0:
            print("\n".join(out[-5:]))
            print((r.stderr or "")[-1500:])
            print("\nRESULT: FAILED - one of the two runs raised an error (see above)")
            sys.exit(1)
        bad = 0
        for l in results:
            kind, _, rest = l.partition(" ")
            label = {"MATCH": "MATCH            ", "DIFF": "DIFF             ", "NEW": "NOT IN ORIGINAL  ",
                     "MISSING_ARCHIVE": "MISSING IN ARCHIVE"}[kind]
            print("  %s %s" % (label, rest[:200]))
            bad += kind in ("DIFF", "MISSING_ARCHIVE")
        n_match = sum(l.startswith("MATCH") for l in results)
        print("\nRESULT: %s (%d of %d variables identical)" % ("OK" if not bad else "DIFFERENCES FOUND", n_match, len(names)))
        if not bad:
            print("Note: this proves the harmonized code computes what the original code computes at its "
                  "hard-coded values; it does not check the science against the paper.")
        sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
