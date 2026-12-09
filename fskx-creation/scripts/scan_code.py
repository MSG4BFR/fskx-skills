#!/usr/bin/env python3
"""
scan_code.py - look at EXISTING model code before harmonizing it for FSKX (Mode A).

    python scan_code.py model.py                       # report
    python scan_code.py model.R --emit-params params.json   # + skeleton parameter list for metaData.json

It reports
  * LITERAL assignments = parameter candidates (name, line, value, inferred FSKX dataType, where it
    sits: top level / inside an `if __name__` guard / `self.x` in a class __init__ / inside a function)
  * COMPUTED top-level variables = OUTPUT candidates (and intermediate variables)
  * FSKX violations to fix: __main__ guard, argparse/sys.argv/input(), plt.show/savefig/close,
    setwd / absolute paths, install.packages, plotting mixed into the model, random numbers without seed
  * imports / libraries to declare in packages.json

It changes nothing. --emit-params writes parameter objects (classification "TODO") that you edit:
decide INPUT / CONSTANT / OUTPUT with the rule of fskx-creation SKILL.md step 2b.

Python (AST based) and R (line based; R code written on one line with `;` is handled).
Compatible with Python 3.9+.
"""

import argparse
import ast
import json
import re
import sys
from pathlib import Path

_HERE = Path(__file__).resolve().parent
if str(_HERE) not in sys.path:
    sys.path.insert(0, str(_HERE))

STDLIB_HINT = {"os", "sys", "re", "json", "math", "csv", "random", "itertools", "functools", "collections",
               "datetime", "time", "pathlib", "typing", "statistics", "io", "copy", "warnings", "dataclasses"}


# ---------------------------------------------------------------------------
# dataType inference
# ---------------------------------------------------------------------------
def py_type(v):
    if isinstance(v, bool):
        return "BOOLEAN"
    if isinstance(v, int):
        return "INTEGER"
    if isinstance(v, float):
        return "DOUBLE"
    if isinstance(v, str):
        return "STRING"
    if isinstance(v, (list, tuple)):
        if v and all(isinstance(x, (list, tuple)) for x in v):
            return "MATRIXOFNUMBERS" if all(isinstance(y, (int, float)) for x in v for y in x) else "MATRIXOFSTRINGS"
        if all(isinstance(x, (int, float)) and not isinstance(x, bool) for x in v):
            return "VECTOROFNUMBERS"
        if all(isinstance(x, str) for x in v):
            return "VECTOROFSTRINGS"
        return "OBJECT"
    if v is None:
        return "OBJECT"
    return "OBJECT"


def value_text(v, dtype):
    """metaData.json value string (STRING/FILE double-escaped)."""
    if dtype in ("STRING", "FILE"):
        return '"%s"' % str(v).replace('"', '\\"')
    if isinstance(v, bool):
        return "True" if v else "False"
    return repr(v)


# ---------------------------------------------------------------------------
# Python
# ---------------------------------------------------------------------------
def scan_python(src):
    tree = ast.parse(src)
    lits, computed, flags, imports = [], [], [], set()

    def literal(node):
        try:
            return True, ast.literal_eval(node)
        except Exception:  # noqa: BLE001
            return False, None

    def const_expr(node):
        """number-only arithmetic such as 60 * 60 or 1e-3 / 2 counts as a literal too"""
        if all(isinstance(n, (ast.BinOp, ast.UnaryOp, ast.Constant, ast.operator, ast.unaryop, ast.Load))
               for n in ast.walk(node)):
            try:
                v = eval(compile(ast.Expression(node), "<expr>", "eval"), {"__builtins__": {}})  # noqa: S307
                if isinstance(v, (int, float)) and not isinstance(v, bool):
                    return True, v
            except Exception:  # noqa: BLE001
                pass
        return False, None

    def handle_assign(targets, value, line, where):
        ok, v = literal(value)
        if not ok:
            ok, v = const_expr(value)
        for t in targets:
            names = []
            if isinstance(t, ast.Name):
                names = [t.id]
            elif isinstance(t, ast.Attribute) and isinstance(t.value, ast.Name) and t.value.id == "self":
                names = [t.attr]
            elif isinstance(t, ast.Tuple):
                names = [e.id for e in t.elts if isinstance(e, ast.Name)]
            for n in names:
                if ok and len(names) == 1:
                    dt = py_type(v)
                    lits.append({"name": n, "line": line, "where": where, "value": value_text(v, dt),
                                 "dataType": dt, "raw": ast.get_source_segment(src, value) or ""})
                elif where in ("top level", "inside __main__ guard"):
                    computed.append({"name": n, "line": line, "where": where})

    def walk_body(body, where):
        for node in body:
            if isinstance(node, ast.Assign):
                handle_assign(node.targets, node.value, node.lineno, where)
            elif isinstance(node, ast.AnnAssign) and node.value is not None:
                handle_assign([node.target], node.value, node.lineno, where)
            elif isinstance(node, ast.If):
                is_main = (isinstance(node.test, ast.Compare) and isinstance(node.test.left, ast.Name)
                           and node.test.left.id == "__name__")
                if is_main:
                    flags.append((node.lineno, 'if __name__ == "__main__": guard - the platform refuses it; '
                                               "dedent the body (its assignments are scanned below)"))
                    walk_body(node.body, "inside __main__ guard")
                else:
                    walk_body(node.body, where)
                    walk_body(node.orelse, where)
            elif isinstance(node, ast.ClassDef):
                for sub in node.body:
                    if isinstance(sub, ast.FunctionDef) and sub.name == "__init__":
                        walk_body(sub.body, "self.attribute in %s.__init__" % node.name)
                    elif isinstance(sub, ast.Assign):
                        handle_assign(sub.targets, sub.value, sub.lineno, "class attribute of " + node.name)
            elif isinstance(node, (ast.For, ast.While, ast.With, ast.Try)):
                pass  # loop variables are not parameters

    walk_body(tree.body, "top level")

    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imports.update(a.name.split(".")[0] for a in node.names)
        elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
            imports.add(node.module.split(".")[0])
        elif isinstance(node, ast.Call):
            f = node.func
            name = f.id if isinstance(f, ast.Name) else (f.attr if isinstance(f, ast.Attribute) else "")
            owner = f.value.id if isinstance(f, ast.Attribute) and isinstance(f.value, ast.Name) else ""
            if name == "input":
                flags.append((node.lineno, "input() blocks a headless run - replace by a parameter"))
            elif name in ("show", "savefig", "close") and owner in ("plt", "pyplot", "fig"):
                flags.append((node.lineno, "%s.%s(): the visualization script must leave the figure open "
                                           "(no show/savefig/close)" % (owner, name)))
            elif name in ("plot", "semilogy", "scatter", "bar", "hist", "contour", "contourf", "imshow", "subplots",
                          "figure") and owner in ("plt", "ax", "axes", "pyplot"):
                flags.append((node.lineno, "plotting call %s.%s() - move all plotting to visualization.py" % (owner, name)))
            elif name in ("ArgumentParser", "parse_args"):
                flags.append((node.lineno, "argparse: the platform passes no command-line arguments - use parameters"))
            elif owner == "random" or (owner in ("np", "numpy") and name in ("random",)) or name in (
                    "rand", "randn", "normal", "uniform", "choice", "default_rng"):
                flags.append((node.lineno, "random numbers: set a seed (declare it as CONSTANT) so results are reproducible"))
        elif isinstance(node, ast.Attribute) and node.attr == "argv" and isinstance(node.value, ast.Name) and node.value.id == "sys":
            flags.append((node.lineno, "sys.argv: the platform passes no command-line arguments"))
        elif isinstance(node, ast.Constant) and isinstance(node.value, str):
            if re.match(r"^(/Users/|/home/|[A-Za-z]:\\\\|\.\./)", node.value):
                flags.append((node.lineno, "absolute/relative path %r - use a bare file name" % node.value))
    return lits, computed, sorted(set(flags)), sorted(imports - STDLIB_HINT - set(getattr(sys, "stdlib_module_names", ())))


# ---------------------------------------------------------------------------
# R
# ---------------------------------------------------------------------------
R_NUM = r"[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?L?"
R_STR = r"\"(?:[^\"\\]|\\.)*\"|'(?:[^'\\]|\\.)*'"
R_ATOM = r"(?:%s|%s|TRUE|FALSE|T|F|NULL|NA)" % (R_NUM, R_STR)
R_VEC = r"c\(\s*%s(?:\s*,\s*%s)*\s*\)" % (R_ATOM, R_ATOM)
R_LIT = re.compile(r"^(?:%s|%s)$" % (R_ATOM, R_VEC))


def r_type(text):
    t = text.strip()
    if t in ("TRUE", "FALSE", "T", "F"):
        return "BOOLEAN"
    if re.match(r"^%s$" % R_STR, t):
        return "STRING"
    if re.match(r"^[-+]?\d+L$", t):
        return "INTEGER"
    if re.match(r"^%s$" % R_NUM, t):
        return "DOUBLE"
    if t.startswith("c("):
        inner = t[2:-1]
        if re.search(R_STR, inner):
            return "VECTOROFSTRINGS"
        return "VECTOROFNUMBERS"
    return "OBJECT"


def scan_r(src):
    lits, computed, flags, libs = [], [], [], set()
    depth = 0
    for i, line in enumerate(src.splitlines(), 1):
        code = re.sub(r"#.*$", "", line) if "#" in line and not re.search(r"[\"'].*#.*[\"']", line) else line
        at_top = depth == 0 and line[:1] not in (" ", "\t")
        if at_top:
            for seg in code.split(";"):
                seg = seg.strip()
                m = re.match(r"^([A-Za-z_.][A-Za-z0-9_.]*)\s*(?:<-|=)(?!=)\s*(.+)$", seg)
                if not m:
                    continue
                name, rhs = m.group(1), m.group(2).strip()
                if R_LIT.match(rhs):
                    dt = r_type(rhs)
                    value = rhs
                    if dt == "STRING":
                        value = '"%s"' % rhs[1:-1]
                    elif dt == "BOOLEAN":
                        value = "TRUE" if rhs in ("TRUE", "T") else "FALSE"
                    lits.append({"name": name, "line": i, "where": "top level", "value": value, "dataType": dt, "raw": rhs})
                else:
                    computed.append({"name": name, "line": i, "where": "top level"})
        depth += code.count("{") + code.count("(") - code.count("}") - code.count(")")
        depth = max(depth, 0)
        for m in re.finditer(r"\b(?:library|require|requireNamespace)\(\s*[\"']?([A-Za-z][A-Za-z0-9.]*)", code):
            libs.add(m.group(1))
        for m in re.finditer(r"\b([A-Za-z][A-Za-z0-9.]*)::", code):
            libs.add(m.group(1))
        checks = [
            (r"\bsetwd\(", "setwd(): the working directory is the archive root - remove it"),
            (r"\binstall\.packages\(", "install.packages(): declare the package in packages.json instead"),
            (r"\b(readline|readLines\(\s*\"stdin\"|commandArgs)\(", "reads user input / command-line arguments - use parameters"),
            (r"\bsource\(", "source(): fine only for a bundled helper file that assigns no INPUT/CONSTANT"),
            (r"\b(png|pdf|jpeg|svg|dev\.off|ggsave|windows|x11)\(", "graphics device / ggsave: leave drawing to the default device"),
            (r"\b(plot|hist|barplot|boxplot|lines|points|ggplot|contour|image|persp|par)\(", "plotting call - move all plotting to visualization.r"),
            (r"\b(rnorm|runif|rbinom|rpois|sample|rexp|rgamma|rbeta)\(", "random numbers: set.seed() with a CONSTANT seed makes results reproducible"),
            (r"[\"'](/Users/|/home/|[A-Za-z]:[\\/])", "absolute path - use a bare file name"),
        ]
        for pat, msg in checks:
            if re.search(pat, code):
                flags.append((i, msg))
    return lits, computed, sorted(set(flags)), sorted(libs - {"stats", "utils", "graphics", "grDevices", "methods", "datasets"})


# ---------------------------------------------------------------------------
def main():
    ap = argparse.ArgumentParser(description="Scan existing model code before FSKX harmonization.")
    ap.add_argument("script")
    ap.add_argument("--emit-params", metavar="FILE", help="write a skeleton parameter list (classification TODO)")
    a = ap.parse_args()
    path = Path(a.script)
    src = path.read_text(encoding="utf-8", errors="replace")
    is_r = path.suffix.lower() == ".r"
    try:
        lits, computed, flags, libs = scan_r(src) if is_r else scan_python(src)
    except SyntaxError as e:
        sys.exit("%s: syntax error line %s: %s" % (path.name, e.lineno, e.msg))

    print("=== %s (%s) ===" % (path.name, "R" if is_r else "Python"))
    print("\nLITERAL assignments - parameter candidates (decide INPUT / CONSTANT; see SKILL.md step 2b):")
    if lits:
        print("  %-22s %-5s %-16s %-30s %s" % ("name", "line", "dataType", "where", "value"))
        for x in lits:
            print("  %-22s %-5s %-16s %-30s %s" % (x["name"], x["line"], x["dataType"], x["where"], x["value"][:60]))
    else:
        print("  none")
    seen = set()
    names = [x["name"] for x in lits]
    dup = sorted({n for n in names if names.count(n) > 1})
    if dup:
        print("\n  NOTE assigned more than once as a literal (loop/sweep values, not parameters?): %s" % ", ".join(dup))
    print("\nCOMPUTED variables - OUTPUT candidates (the model's results; intermediates need no parameter):")
    for x in computed:
        if x["name"] not in seen:
            seen.add(x["name"])
            print("  %-22s line %-5s %s" % (x["name"], x["line"], x["where"]))
    if not computed:
        print("  none at top level - results may be hidden inside functions/classes: make them global variables")
    print("\nFSKX violations / things to fix:")
    for line, msg in flags or []:
        print("  line %-5s %s" % (line, msg))
    if not flags:
        print("  none found")
    print("\nPackages to declare in packages.json:", ", ".join(libs) or "(only the standard library / base R)")

    if a.emit_params:
        uniq = {}
        for x in lits:     # a name assigned several times (sweep values): the first literal is the candidate
            uniq.setdefault(x["name"], {"id": x["name"], "classification": "TODO", "name": x["name"], "unit": "[]",
                                        "dataType": x["dataType"], "description": "TODO", "value": x["value"]})
        for x in computed:
            uniq.setdefault(x["name"], {"id": x["name"], "classification": "OUTPUT?", "name": x["name"], "unit": "[]",
                                        "dataType": "DOUBLE", "description": "TODO"})
        Path(a.emit_params).write_text(json.dumps(list(uniq.values()), indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print("\nskeleton written to %s (edit classification, unit, description, dataType; delete what is not a parameter)" % a.emit_params)


if __name__ == "__main__":
    main()
