#!/usr/bin/env python3
"""
packages_json.py - write packages.json from what the scripts really import.

    python packages_json.py --local_dir <working_dir> [--unpinned] [--python-version 3.12]

Python: scans the model and visualization script for imports (standard library excluded), maps the
import name to the pip name (sklearn -> scikit-learn ...), and pins each package to the EXACT version
installed in the interpreter that runs this script - i.e. the environment in which you tested the model
with run_fskx.py. R: lists the libraries (library()/require()/pkg::) without versions.
--unpinned writes empty versions (the platform then installs the current wheel for its Python).

Why not guess versions: the platform installs each pinned version as-is. A guessed "1.11" means 1.11.0,
which has no wheel for newer Pythons: pip tries to compile it, fails, and the whole install of the model's
packages is aborted (the model then fails with "No module named numpy").

Build and test with Python 3.12 (the platform's version) so the recorded versions exist for it.
"""
import argparse
import ast
import json
import re
import sys
from importlib import metadata
from pathlib import Path

_HERE = Path(__file__).resolve().parent
if str(_HERE) not in sys.path:
    sys.path.insert(0, str(_HERE))

import fskx_common as C  # noqa: E402
from preflight import PY_IMPORT_TO_PIP, R_BASE_PACKAGES, _py_imports, _stdlib  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--local_dir", required=True)
    ap.add_argument("--unpinned", action="store_true")
    ap.add_argument("--python-version", help="Language string for Python, e.g. 3.12 (default: this interpreter)")
    a = ap.parse_args()
    d = Path(a.local_dir)
    meta = json.loads((d / "metaData.json").read_text(encoding="utf-8"))
    lang = C.language_short(meta)
    main_name, viz_name, _ = C.script_names(d, meta)
    files = [p for p in (d / main_name, d / viz_name) if p.exists()]
    if not files:
        sys.exit("no model script found in %s" % d)

    packages, notes = [], []
    if lang == "py":
        mods = set()
        for f in files:
            mods |= _py_imports(ast.parse(f.read_text(encoding="utf-8")))
        std = _stdlib()
        for mod in sorted(mods - std - {"__future__"}):
            pip = PY_IMPORT_TO_PIP.get(mod, mod)
            ver = ""
            if not a.unpinned:
                try:
                    ver = metadata.version(pip)
                except metadata.PackageNotFoundError:
                    notes.append("%s is not installed here: Version left empty (pip install it, then run again)" % pip)
            packages.append({"Package": pip, "Version": ver})
        pyver = a.python_version or "%d.%d" % sys.version_info[:2]
        language = "Python " + pyver
        if not a.python_version and sys.version_info[:2] != (3, 12):
            notes.append("this interpreter is Python %s, the platform runs 3.12: build/test with 3.12 or pass "
                         "--python-version 3.12 together with --unpinned" % pyver)
    elif lang == "r":
        libs = set()
        for f in files:
            src = f.read_text(encoding="utf-8")
            libs |= set(re.findall(r"\b(?:library|require|requireNamespace)\(\s*[\"']?([A-Za-z][A-Za-z0-9.]*)", src))
            libs |= set(re.findall(r"\b([A-Za-z][A-Za-z0-9.]*)::", src))
        packages = [{"Package": p, "Version": ""} for p in sorted(libs - R_BASE_PACKAGES)]
        language = meta["generalInformation"].get("languageWrittenIn", "R 4.5")
        notes.append("R: versions left empty (the platform uses a dated CRAN snapshot)")
    else:
        sys.exit("Octave: write packages.json by hand")

    (d / "packages.json").write_text(json.dumps({"Language": language, "PackageList": packages}, indent=2) + "\n",
                                     encoding="utf-8")
    print("wrote %s/packages.json: %s, %d package(s)" % (d, language, len(packages)))
    for p in packages:
        print("  %-24s %s" % (p["Package"], p["Version"] or "(any)"))
    for n in notes:
        print("  NOTE", n)
    if lang == "py":
        print("  Make sure metaData.json languageWrittenIn says %r" % language)


if __name__ == "__main__":
    main()
