"""
Regression tests for the FSKX skills (fskx-creation + scientific-paper-extraction).

    pip install -r fskx-creation/scripts/requirements.txt pytest numpy matplotlib pypdf pymupdf
    pytest tests -q

R models are run only when Rscript is installed or FSKX_TEST_R_DOCKER=<image> is set
(e.g. rocker/r-ver:4.5); otherwise those tests are skipped, the packaging tests still run.

Every test that is named after a bug documents a defect that existed in the first version
of the skills (see CHANGES.md).
"""
import copy
import json
import os
import re
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
FC = ROOT / "fskx-creation" / "scripts"
SPE = ROOT / "scientific-paper-extraction"
sys.path.insert(0, str(FC))

R_DOCKER = os.environ.get("FSKX_TEST_R_DOCKER")
HAVE_R = shutil.which("Rscript") is not None or (R_DOCKER and shutil.which("docker"))


# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------
def run(script, *args, cwd=None):
    r = subprocess.run([sys.executable, str(FC / script), *map(str, args)], capture_output=True,
                       text=True, cwd=cwd)
    return r.returncode, r.stdout + r.stderr


def param(id, cl, dt="DOUBLE", value=None, unit="[]", desc="d"):
    p = {"id": id, "classification": cl, "name": id, "unit": unit, "dataType": dt, "description": desc}
    if value is not None:
        p["value"] = value
    return p


def base_meta(lang, params):
    meta = json.loads((SPE / "references" / "example-metadata-full.json").read_text(encoding="utf-8"))
    meta["generalInformation"]["languageWrittenIn"] = lang
    meta["modelMath"]["parameter"] = params
    meta["modelMath"].pop("qualityMeasures", None)
    return meta


def write(d, name, text):
    (d / name).write_text(text, encoding="utf-8")


def py_dir(tmp, model=None, viz=None, params=None, extra_cfg=True):
    d = tmp / "work"
    d.mkdir()
    params = params or [param("temp", "INPUT", value="25"), param("k", "CONSTANT", value="2"),
                        param("result", "OUTPUT")]
    write(d, "metaData.json", json.dumps(base_meta("Python 3.12", params)))
    write(d, "model.py", model or "result = k * temp\n")
    write(d, "visualization.py", viz if viz is not None else
          "import matplotlib.pyplot as plt\nplt.plot([0, temp], [0, result])\nplt.title('t=%s' % temp)\n")
    write(d, "packages.json", json.dumps({"Language": "Python 3.12", "PackageList": [
        {"Package": "matplotlib", "Version": ""}]}))
    write(d, "README.txt", "Test model: result = k * temp. Not a real model.\n")
    if extra_cfg:
        write(d, "fskx_config.json", json.dumps({"mainScript": "model.py", "visualizationScript": "visualization.py",
                                                  "readme": "README.txt"}))
    return d


def build(d, out=None):
    out = out or d.parent / "m.fskx"
    rc, txt = run("create_fskx.py", "--local_dir", d, "--output", out)
    return rc, txt, out


# ---------------------------------------------------------------------------
# Python pipeline
# ---------------------------------------------------------------------------
def test_python_pipeline(tmp_path):
    d = py_dir(tmp_path)
    rc, txt, out = build(d)
    assert rc == 0, txt
    rc, txt = run("validate_fskx.py", out)
    assert rc == 0, txt
    assert "All validation checks PASSED" in txt
    rc, txt = run("run_fskx.py", out, "--quiet")
    assert rc == 0, txt
    assert "OUTPUT result" in txt and "50" in txt and "RESULT: OK" in txt
    assert "plot.png (what the platform shows): yes" in txt


def test_run_scenario_override(tmp_path):
    d = py_dir(tmp_path)
    _, _, out = build(d)
    rc, txt = run("run_fskx.py", out, "--set", "temp=10", "--quiet")
    assert rc == 0 and "OUTPUT result" in txt and " 20" in txt
    rc, txt = run("run_fskx.py", out, "--set", "nothere=1", "--quiet")
    assert rc != 0


def test_default_script_names_follow_language(tmp_path):
    """bug: without fskx_config.json the main script defaulted to model.r for Python models"""
    d = py_dir(tmp_path, extra_cfg=False)
    rc, txt, out = build(d)
    assert rc == 0, txt
    with zipfile.ZipFile(out) as z:
        assert "model.py" in z.namelist() and "model.r" not in z.namelist()
    assert run("validate_fskx.py", out)[0] == 0


def test_default_output_location_and_rerun(tmp_path):
    """bug: default archive went into the working dir and was packed into the next archive;
    the 'temp' folder next to the archive was deleted"""
    d = py_dir(tmp_path)
    keep = tmp_path / "temp"
    keep.mkdir()
    write(keep, "precious.txt", "keep me")
    rc, txt = run("create_fskx.py", "--local_dir", d)
    assert rc == 0, txt
    arch = tmp_path / "work.fskx"
    assert arch.exists()
    shutil.copy(arch, d / "old.fskx")           # an earlier archive lying in the folder
    rc, txt = run("create_fskx.py", "--local_dir", d, "--output", tmp_path / "second" / "again.fskx")
    assert rc == 0, txt
    with zipfile.ZipFile(tmp_path / "second" / "again.fskx") as z:
        assert not any(n.endswith(".fskx") for n in z.namelist())
    assert (keep / "precious.txt").exists()
    assert run("validate_fskx.py", tmp_path / "second" / "again.fskx")[0] == 0


def test_hidden_files_not_packed(tmp_path):
    d = py_dir(tmp_path)
    write(d, ".DS_Store", "x")
    (d / "__pycache__").mkdir()
    write(d / "__pycache__", "m.pyc", "x")
    rc, txt, out = build(d)
    assert rc == 0, txt
    with zipfile.ZipFile(out) as z:
        assert not any(".DS_Store" in n or "__pycache__" in n for n in z.namelist())


# ---------------------------------------------------------------------------
# preflight: repairs and errors
# ---------------------------------------------------------------------------
def test_preflight_repairs_mechanical_problems(tmp_path):
    """bug: lower-case classification silently dropped from sim.sedml; INT / numeric value rejected by schema"""
    params = [param("temp", "input", "INT", 25), param("name", "CONSTANT", "STRING", "Listeria"),
              param("flag", "CONSTANT", "BOOLEAN", True), param("v", "CONSTANT", "VECTOROFNUMBERS", [1, 2]),
              param("result", "OUTPUT")]
    d = py_dir(tmp_path, params=params, model="result = temp\nr2 = name, flag, v\n")
    rc, txt = run("preflight.py", "--local_dir", d)
    assert rc == 0, txt
    assert txt.count("FIXED") >= 5
    meta = json.loads((d / "metaData.json").read_text(encoding="utf-8"))
    by = {p["id"]: p for p in meta["modelMath"]["parameter"]}
    assert by["temp"]["classification"] == "INPUT" and by["temp"]["dataType"] == "INTEGER"
    assert by["temp"]["value"] == "25"
    assert by["name"]["value"] == '"Listeria"'
    assert by["flag"]["value"] == "True" and by["v"]["value"] == "[1, 2]"
    rc, txt, out = build(d)
    assert rc == 0, txt
    assert run("validate_fskx.py", out)[0] == 0


@pytest.mark.parametrize("model,needle", [
    ("temp = 30\nresult = temp\n", "assigns INPUT/CONSTANT"),
    ("k = 1; result = k\n", "assigns INPUT/CONSTANT"),
    ("result = temp\nif __name__ == '__main__':\n    print(result)\n", "__main__"),
    ("result = temp\nx = input('?')\n", "input()"),
    ("result = (temp\n", "syntax error"),
])
def test_preflight_errors_python(tmp_path, model, needle):
    d = py_dir(tmp_path, model=model)
    rc, txt = run("preflight.py", "--local_dir", d)
    assert rc == 1 and needle in txt, txt
    rc, txt = run("create_fskx.py", "--local_dir", d, "--output", tmp_path / "x.fskx")
    assert rc == 1 and not (tmp_path / "x.fskx").exists()


@pytest.mark.parametrize("mutate,needle", [
    (lambda m: m["modelMath"]["parameter"].pop(), "no OUTPUT parameter"),
    (lambda m: m["modelMath"]["parameter"][0].pop("value"), "has no value"),
    (lambda m: m["modelMath"]["parameter"].append(copy.deepcopy(m["modelMath"]["parameter"][0])), "duplicate"),
    (lambda m: m["generalInformation"].pop("languageWrittenIn"), "languageWrittenIn"),
    (lambda m: m["generalInformation"].__setitem__("languageWrittenIn", "Fortran 77"), "must start with"),
    (lambda m: m["modelMath"]["parameter"][0].__setitem__("id", "bad id"), "valid Python variable"),
    (lambda m: m["modelMath"]["parameter"][0].__setitem__("classification", "PARAM"), "classification"),
    (lambda m: m["generalInformation"].pop("rights"), "schema"),
    (lambda m: m["generalInformation"]["creator"][0].pop("email"), "email"),
    (lambda m: m["generalInformation"]["creator"][0].__setitem__("email", "Not stated in the publication"), "email"),
])
def test_preflight_metadata_errors(tmp_path, mutate, needle):
    d = py_dir(tmp_path)
    meta = json.loads((d / "metaData.json").read_text(encoding="utf-8"))
    mutate(meta)
    write(d, "metaData.json", json.dumps(meta))
    rc, txt = run("preflight.py", "--local_dir", d, "--no-fix")
    assert rc == 1 and needle in txt, txt


def test_preflight_file_parameter_must_exist(tmp_path):
    params = [param("temp", "INPUT", value="25"), param("tab", "CONSTANT", "FILE", '"table.csv"'),
              param("result", "OUTPUT")]
    d = py_dir(tmp_path, params=params)
    rc, txt = run("preflight.py", "--local_dir", d)
    assert rc == 1 and "table.csv" in txt
    write(d, "table.csv", "a,b\n1,2\n")
    assert run("preflight.py", "--local_dir", d)[0] == 0


def test_blank_plot_pattern(tmp_path):
    """bug: the harmonization example saved plot.png and closed the figure; the platform then writes an
    empty plot.png over it"""
    viz = ("import matplotlib.pyplot as plt\nplt.plot([0, temp], [0, result])\n"
           "plt.savefig('plot.png')\nplt.close()\n")
    d = py_dir(tmp_path, viz=viz)
    rc, txt = run("preflight.py", "--local_dir", d)
    assert rc == 1 and "BLANK" in txt
    rc, txt, out = build(d)           # preflight stops the build
    assert rc == 1
    rc, txt, out = (lambda r: (r[0], r[1], r))(run("create_fskx.py", "--local_dir", d, "--output",
                                                   tmp_path / "b.fskx", "--skip-preflight"))
    assert (tmp_path / "b.fskx").exists()
    rc, txt = run("run_fskx.py", tmp_path / "b.fskx", "--quiet")
    assert rc == 1 and "BLANK" in txt


def test_validity_error_is_reported(tmp_path):
    d = py_dir(tmp_path, model="if temp > 100:\n    raise ValueError('temp must be <= 100')\nresult = k * temp\n")
    _, _, out = build(d)
    rc, txt = run("run_fskx.py", out, "--set", "temp=500", "--quiet")
    assert rc == 1 and "temp must be <= 100" in txt


def test_missing_output_variable(tmp_path):
    d = py_dir(tmp_path, model="res = k * temp\n", viz="import matplotlib.pyplot as plt\nplt.plot([0, temp])\n")  # OUTPUT 'result' never defined
    _, _, out = build(d)
    rc, txt = run("run_fskx.py", out, "--quiet")
    assert rc == 1 and "never defined" in txt


# ---------------------------------------------------------------------------
# per-case table pattern: FILE constant + STRING selector + OUTPUT lookups
# ---------------------------------------------------------------------------
TABLE_MODEL = '''import csv
with open(table_file, newline="") as _fh:
    _table = {_r["organism"]: _r for _r in csv.DictReader(_fh)}
if organism not in _table:
    raise ValueError("Unknown organism %r. Available: %s" % (organism, ", ".join(sorted(_table))))
z_value = float(_table[organism]["z"])
d_ref = float(_table[organism]["d_ref"])
log_reduction = time / d_ref
'''


def table_dir(tmp):
    params = [param("organism", "INPUT", "STRING", '"Listeria"', desc="Listeria | Salmonella"),
              param("time", "INPUT", "DOUBLE", "5"),
              param("table_file", "CONSTANT", "FILE", '"table1.csv"'),
              param("z_value", "OUTPUT"), param("d_ref", "OUTPUT"), param("log_reduction", "OUTPUT")]
    d = py_dir(tmp, model=TABLE_MODEL, params=params,
               viz="import matplotlib.pyplot as plt\nplt.bar([organism], [log_reduction])\n")
    write(d, "table1.csv", "organism,z,d_ref\nListeria,6.0,2.5\nSalmonella,5.0,1.0\n")
    return d


def test_table_pattern_end_to_end(tmp_path):
    """bug: quoted STRING/FILE values vanished from model.sbml (invalid XML attribute)"""
    d = table_dir(tmp_path)
    rc, txt, out = build(d)
    assert rc == 0, txt
    rc, txt = run("validate_fskx.py", out)
    assert rc == 0 and "V17 PASS" in txt and "V18 PASS" in txt, txt
    with zipfile.ZipFile(out) as z:
        sbml = z.read("model.sbml").decode()
        sed = z.read("sim.sedml").decode()
    assert "&quot;Listeria&quot;" in sbml and "&quot;table1.csv&quot;" in sbml     # SBML annotation kept
    assert 'newValue="&quot;table1.csv&quot;"' in sed
    rc, txt = run("run_fskx.py", out, "--quiet")
    assert rc == 0 and "OUTPUT z_value" in txt and "6.0" in txt
    rc, txt = run("run_fskx.py", out, "--set", 'organism="Salmonella"', "--quiet")
    assert rc == 0 and "5.0" in txt
    rc, txt = run("run_fskx.py", out, "--set", 'organism="Ebola"', "--quiet")
    assert rc == 1 and "Available: Listeria, Salmonella" in txt


# ---------------------------------------------------------------------------
# validator catches tampering
# ---------------------------------------------------------------------------
def _tamper(src, dst, edit):
    with zipfile.ZipFile(src) as zi, zipfile.ZipFile(dst, "w", zipfile.ZIP_DEFLATED) as zo:
        for n in zi.namelist():
            data = zi.read(n)
            r = edit(n, data)
            if r is not None:
                zo.writestr(n, r)


@pytest.mark.parametrize("edit,check", [
    (lambda n, b: None if n == "model.py" else b, "V3"),
    (lambda n, b: None if n == "sim.sedml" else b, "V9"),
    (lambda n, b: b.replace(b'newValue="2"', b'newValue="3"') if n == "sim.sedml" else b, "V13"),
    (lambda n, b: b + b"\nif __name__ == '__main__':\n    pass\n" if n == "model.py" else b, "V11"),
    (lambda n, b: b + b"\nk = 5\n" if n == "model.py" else b, "V10"),
    (lambda n, b: b.replace(b'"rights"', b'"rightz"') if n == "metaData.json" else b, "V14"),
])
def test_validator_detects(tmp_path, edit, check):
    d = py_dir(tmp_path)
    _, _, out = build(d)
    bad = tmp_path / "bad.fskx"
    _tamper(out, bad, edit)
    rc, txt = run("validate_fskx.py", bad)
    assert rc == 1 and f"❌ {check} FAIL" in txt, txt


def test_validator_not_a_zip(tmp_path):
    f = tmp_path / "x.fskx"
    f.write_text("not a zip")
    rc, txt = run("validate_fskx.py", f)
    assert rc == 1 and "V1 FAIL" in txt


# ---------------------------------------------------------------------------
# R
# ---------------------------------------------------------------------------
def r_dir(tmp, rname="model.R"):
    d = tmp / "rwork"
    d.mkdir()
    params = [param("temp", "INPUT", value="25"), param("k", "CONSTANT", value="2"), param("result", "OUTPUT")]
    write(d, "metaData.json", json.dumps(base_meta("R 4.5", params)))
    write(d, rname, "result <- k * temp\ncat('result', result, '\\n')\n")
    write(d, "visualization.R", "plot(c(0, temp), c(0, result))\n")
    write(d, "packages.json", json.dumps({"Language": "R 4.5", "PackageList": []}))
    write(d, "README.txt", "R test model\n")
    write(d, "fskx_config.json", json.dumps({"mainScript": rname, "visualizationScript": "visualization.R"}))
    return d


def test_r_rename_and_config(tmp_path):
    """bug: model.R was renamed to model.r but fskx_config.json still said model.R (manifest listed missing
    files); on macOS the rename guard thought model.r already existed"""
    d = r_dir(tmp_path)
    rc, txt, out = build(d)
    assert rc == 0, txt
    with zipfile.ZipFile(out) as z:
        names = z.namelist()
    assert "model.r" in names and "visualization.r" in names and "model.R" not in names
    rc, txt = run("validate_fskx.py", out)
    assert rc == 0, txt
    assert json.loads((d / "fskx_config.json").read_text())["mainScript"] == "model.r"


def test_r_toplevel_assignment_detected(tmp_path):
    """bug: V10 only knew `name =`, so R `k <- 1` hard-coded values passed"""
    d = r_dir(tmp_path)
    write(d, "model.R", "k <- 3; temp <- 1\nresult <- k * temp\n")
    rc, txt = run("preflight.py", "--local_dir", d)
    assert rc == 1 and "assigns INPUT/CONSTANT" in txt and "'k'" in txt and "'temp'" in txt


@pytest.mark.skipif(not HAVE_R, reason="no Rscript and no FSKX_TEST_R_DOCKER")
def test_r_run(tmp_path):
    d = r_dir(tmp_path)
    rc, txt, out = build(d)
    assert rc == 0, txt
    args = ["--quiet"] + (["--r-docker", R_DOCKER] if R_DOCKER and not shutil.which("Rscript") else [])
    rc, txt = run("run_fskx.py", out, *args)
    assert rc == 0 and "OUTPUT result" in txt and "plot.png (what the platform shows): yes" in txt, txt


# ---------------------------------------------------------------------------
# metadata skill
# ---------------------------------------------------------------------------
def vm(*args):
    r = subprocess.run([sys.executable, str(SPE / "scripts" / "validate_metadata.py"), *map(str, args)],
                       capture_output=True, text=True)
    return r.returncode, r.stdout + r.stderr


@pytest.mark.parametrize("name", ["example-metadata.json", "example-metadata-full.json"])
def test_examples_are_valid_and_strict(name):
    """bug: the compact example violated the schema and --strict rejected the skill's own modelType"""
    rc, txt = vm(SPE / "references" / name, "--strict")
    assert rc == 0, txt


def test_validate_metadata_both_call_forms():
    ex = SPE / "references" / "example-metadata-full.json"
    schema = SPE / "references" / "genericModelMetadataSchema_104_relaxed.json"
    assert vm(ex)[0] == 0 and vm(schema, ex)[0] == 0


@pytest.mark.parametrize("mutate,needle", [
    (lambda m: m["modelMath"]["parameter"][0].__setitem__("classification", "input"), "classification"),
    (lambda m: m["modelMath"]["parameter"][0].__setitem__("dataType", "INT"), "dataType"),
    (lambda m: m["modelMath"]["parameter"][0].__setitem__("value", 5.0), "value"),
    (lambda m: m["generalInformation"].__setitem__("creationDate", "2025-11-10"), "creationDate"),
    (lambda m: m["modelMath"]["parameter"][-1].__setitem__("classification", "INPUT"), "no OUTPUT"),
    (lambda m: m["modelMath"]["parameter"].append(param("s", "INPUT", "STRING", "unquoted")), "double-escaped"),
    (lambda m: m["generalInformation"]["creator"][0].pop("email"), "e-mail"),
    (lambda m: m["generalInformation"]["creator"][0].__setitem__("email", "Not stated in the publication"), "email"),
    (lambda m: m["generalInformation"]["author"][0].__setitem__("email", "Not stated in the publication"), "email"),
])
def test_validate_metadata_rejects(tmp_path, mutate, needle):
    m = json.loads((SPE / "references" / "example-metadata-full.json").read_text(encoding="utf-8"))
    mutate(m)
    f = tmp_path / "m.json"
    f.write_text(json.dumps(m))
    rc, txt = vm(f)
    assert rc == 1 and needle in txt, txt


def test_validate_metadata_author_without_email_is_valid_with_a_warning(tmp_path):
    m = json.loads((SPE / "references" / "example-metadata-full.json").read_text(encoding="utf-8"))
    del m["generalInformation"]["author"][0]["email"]
    f = tmp_path / "m.json"
    f.write_text(json.dumps(m))
    rc, txt = vm(f)
    assert rc == 0 and "author[0] has no e-mail" in txt, txt


@pytest.mark.parametrize("placeholder", ["Not stated in the publication", "", None])
def test_preflight_removes_a_placeholder_author_email_and_warns(tmp_path, placeholder):
    d = py_dir(tmp_path)
    meta = json.loads((d / "metaData.json").read_text(encoding="utf-8"))
    author = {"givenName": "A", "familyName": "B"}
    if placeholder is not None:
        author["email"] = placeholder
    meta["generalInformation"]["author"] = [author]
    write(d, "metaData.json", json.dumps(meta))
    rc, txt = run("preflight.py", "--local_dir", d)
    assert rc == 0 and "author[0] has no e-mail" in txt, txt
    written = json.loads((d / "metaData.json").read_text(encoding="utf-8"))
    assert "email" not in written["generalInformation"]["author"][0]


def test_strict_flags_unknown_keys(tmp_path):
    m = json.loads((SPE / "references" / "example-metadata-full.json").read_text(encoding="utf-8"))
    m["modelMath"]["qualityMeasures"][0]["r2"] = 0.9
    f = tmp_path / "m.json"
    f.write_text(json.dumps(m))
    assert vm(f)[0] == 0
    rc, txt = vm(f, "--strict")
    assert rc == 1 and "unknown key" in txt


# ---------------------------------------------------------------------------
# helpers & pdf tools
# ---------------------------------------------------------------------------
def test_top_level_assignments():
    import fskx_common as C
    assert C.top_level_assignments("a = 1; b = 2\nif x == 3:\n  y = 1\nc, d = f()\nz == 2\n", "py") == ["a", "b", "c", "d"]
    assert C.top_level_assignments("a <- 1; b = 2\n3 -> c\n  d <- 4\n# e <- 5\nf == 1\n", "r") == ["a", "b", "c"]


def test_pdf_tools(tmp_path):
    pytest.importorskip("matplotlib")
    pytest.importorskip("pypdf")
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    pdf = tmp_path / "p.pdf"
    fig = plt.figure()
    fig.text(0.1, 0.5, "Table 2 shows the results; Equation (3) is fitted.")
    fig.savefig(pdf)
    rc, txt = run("pdf_tools.py", "find", pdf, "Table 2", "Figure 9")
    assert rc == 0 and "[1]" in txt and "-" in txt
    rc, txt = run("pdf_tools.py", "text", pdf)
    assert rc == 0 and "Equation (3)" in txt
    try:
        import pymupdf  # noqa: F401
    except ImportError:
        try:
            import fitz  # noqa: F401
        except ImportError:
            pytest.skip("PyMuPDF not installed")
    rc, txt = run("pdf_tools.py", "render", pdf, "--pages", "1", "--outdir", tmp_path / "pg")
    assert rc == 0 and (tmp_path / "pg" / "page_01.png").exists()


# ---------------------------------------------------------------------------
# optional ttl step
# ---------------------------------------------------------------------------
def test_parameters_ttl_optional_step(tmp_path):
    pytest.importorskip("rdflib")
    d = py_dir(tmp_path)
    rc, txt = run("create_parameter_ttl.py", "--local_dir", d)
    assert rc == 0, txt
    assert (d / "parameters.ttl").exists()
    rc, txt, out = build(d)
    assert rc == 0, txt
    with zipfile.ZipFile(out) as z:
        assert "parameters.ttl" in z.namelist()
    assert run("validate_fskx.py", out)[0] == 0


# ---------------------------------------------------------------------------
# the worked examples (built from real papers) stay buildable, valid and runnable
# ---------------------------------------------------------------------------
EXAMPLES = sorted(p for p in (ROOT / "examples").glob("*") if p.is_dir())


@pytest.mark.parametrize("ex", EXAMPLES, ids=[p.name for p in EXAMPLES])
def test_examples(tmp_path, ex):
    work = tmp_path / "w"
    shutil.copytree(ex, work)
    rc, txt, out = build(work)
    assert rc == 0, txt
    rc, txt = run("validate_fskx.py", out)
    assert rc == 0, txt
    is_r = any(work.glob("model.r"))
    if is_r and not HAVE_R:
        pytest.skip("R model, no Rscript / FSKX_TEST_R_DOCKER")
    args = ["--quiet"] + (["--r-docker", R_DOCKER] if is_r and R_DOCKER and not shutil.which("Rscript") else [])
    rc, txt = run("run_fskx.py", out, *args)
    assert rc == 0 and "plot.png (what the platform shows): yes" in txt, txt
    if work.name.startswith("van-asselt"):      # Rule 3: Figs. 1, 2, 3, 4, 6 (Fig. 5 shows unpublished data)
        assert "figure files written by the script: 5" in txt, txt


# ---------------------------------------------------------------------------
# Mode A: existing code
# ---------------------------------------------------------------------------
LEGACY = ROOT / "tests" / "legacy"


def test_scan_code_python():
    rc, txt = run("scan_code.py", LEGACY / "demo_model.py")
    assert rc == 0
    for needle in ("max_growth_rate", "initial_count", "selected_temp", 'if __name__ == "__main__"', "plt.show()",
                   "plt.savefig()", "matplotlib, numpy, scipy", "doubling_time"):
        assert needle in txt, needle


def test_scan_code_r_and_emit(tmp_path):
    out = tmp_path / "p.json"
    rc, txt = run("scan_code.py", LEGACY / "possas1.r", "--emit-params", out)
    assert rc == 0 and "NPMmean" in txt and "random numbers" in txt and "gridExtra" in txt
    ps = {p["id"]: p for p in json.loads(out.read_text())}
    assert ps["NPMmean"]["value"] == "-1.34" and ps["NPMmean"]["classification"] == "TODO"
    assert ps["Nmix"]["classification"] == "OUTPUT?"


def test_scan_code_one_line_statements(tmp_path):
    f = tmp_path / "m.R"
    f.write_text("a <- 1; b <- 'x'; c <- c(1, 2)\nd <- a + b\n")
    rc, txt = run("scan_code.py", f)
    assert "a  " in txt and "VECTOROFNUMBERS" in txt and "STRING" in txt


LEGACY_CASES = [("legacy-salmonella-growth-python", "demo_model.py"), ("legacy-possas-mixture-r", "possas1.r")]


@pytest.mark.parametrize("example,original", LEGACY_CASES)
def test_compare_original_matches(tmp_path, example, original):
    work = tmp_path / "w"
    shutil.copytree(ROOT / "examples" / example, work)
    rc, txt, out = build(work)
    assert rc == 0, txt
    if original.endswith(".r") and not HAVE_R:
        pytest.skip("R model, no Rscript / FSKX_TEST_R_DOCKER")
    args = ["--original", LEGACY / original, "--archive", out]
    if original.endswith(".r") and R_DOCKER and not shutil.which("Rscript"):
        args += ["--r-docker", R_DOCKER]
    rc, txt = run("compare_original.py", *args)
    assert rc == 0 and "RESULT: OK" in txt and "DIFF" not in txt, txt


def test_compare_original_detects_changes(tmp_path):
    work = tmp_path / "w"
    shutil.copytree(ROOT / "examples" / "legacy-salmonella-growth-python", work)
    meta = json.loads((work / "metaData.json").read_text(encoding="utf-8"))
    for p in meta["modelMath"]["parameter"]:
        if p["id"] == "max_growth_rate":
            p["value"] = "0.9"
    write(work, "metaData.json", json.dumps(meta))
    rc, txt, out = build(work)
    assert rc == 0, txt
    rc, txt = run("compare_original.py", "--original", LEGACY / "demo_model.py", "--archive", out)
    assert rc == 1 and "DIFF" in txt and "DIFFERENCES FOUND" in txt


def test_visualization_must_not_reassign_output(tmp_path):
    """Mode A lesson: the original's loop variable `population` in the plotting code overwrote the OUTPUT"""
    viz = "import matplotlib.pyplot as plt\nfor t in [1, 2]:\n    result = t\nplt.plot([0, temp])\n"
    d = py_dir(tmp_path, viz=viz)
    rc, txt = run("preflight.py", "--local_dir", d)
    assert rc == 1 and "reassigns OUTPUT" in txt and "result" in txt


# ---------------------------------------------------------------------------
# packages.json: guessed pins broke the Execution Tool (scipy==1.11 has no wheel for Python 3.12,
# pip tried to compile it, the whole install failed and numpy was missing too)
# ---------------------------------------------------------------------------
def test_guessed_package_pin_is_warned(tmp_path):
    d = py_dir(tmp_path)
    write(d, "packages.json", json.dumps({"Language": "Python 3.12", "PackageList": [
        {"Package": "scipy", "Version": "1.11"}, {"Package": "numpy", "Version": "1.26.4"}]}))
    rc, txt = run("preflight.py", "--local_dir", d)
    assert "scipy==1.11 is a guessed pin" in txt and "numpy==1.26.4 is a guessed" not in txt


def test_packages_json_helper(tmp_path):
    d = py_dir(tmp_path, model="import numpy as np\nimport sklearn\nresult = float(np.sum([k, temp]))\n")
    rc, txt = run("packages_json.py", "--local_dir", d, "--unpinned", "--python-version", "3.12")
    assert rc == 0, txt
    data = json.loads((d / "packages.json").read_text())
    names = {p["Package"] for p in data["PackageList"]}
    assert data["Language"] == "Python 3.12" and {"numpy", "scikit-learn", "matplotlib"} <= names
    assert all(p["Version"] == "" for p in data["PackageList"])
    rc, txt = run("packages_json.py", "--local_dir", d)       # pinned to the installed versions
    pinned = {p["Package"]: p["Version"] for p in json.loads((d / "packages.json").read_text())["PackageList"]}
    assert pinned["numpy"].count(".") >= 2


# ---------------------------------------------------------------------------
# each skill works on its own (Claude Desktop installs every skill in a separate folder)
# ---------------------------------------------------------------------------
SHARED_COPIES = [
    ("scientific-paper-extraction/references/genericModelMetadataSchema_104_relaxed.json",
     "fskx-creation/references/genericModelMetadataSchema_104_relaxed.json"),
    ("scientific-paper-extraction/scripts/validate_metadata.py", "fskx-creation/scripts/validate_metadata.py"),
    ("fskx-creation/scripts/pdf_tools.py", "scientific-paper-extraction/scripts/pdf_tools.py"),
]


@pytest.mark.parametrize("a,b", SHARED_COPIES)
def test_vendored_copies_are_identical(a, b):
    assert (ROOT / a).read_bytes() == (ROOT / b).read_bytes(), f"{b} differs from {a}: copy the changed file to both"


def test_skills_do_not_point_into_a_sibling_folder():
    """No instruction or script may need the other skill's folder (`<spe>`, `<fskx-creation>`, `../`)."""
    for skill in ("fskx-creation", "scientific-paper-extraction"):
        for path in (ROOT / skill).rglob("*.md"):
            text = path.read_text(encoding="utf-8")
            assert "<spe>" not in text and "<fskx-creation>" not in text, path


def test_fskx_creation_alone_validates_metadata_against_the_schema(tmp_path):
    alone = tmp_path / "plugin_A" / "skills" / "fskx-creation"
    shutil.copytree(ROOT / "fskx-creation", alone, ignore=shutil.ignore_patterns("__pycache__"))
    work = tmp_path / "work"
    shutil.copytree(ROOT / "examples" / "rubio-2018-hhp-chorizo-python", work,
                    ignore=shutil.ignore_patterns("*.fskx", "__pycache__"))
    r = subprocess.run([sys.executable, str(alone / "scripts" / "preflight.py"), "--local_dir", str(work)],
                       capture_output=True, text=True)
    out = r.stdout + r.stderr
    assert r.returncode == 0, out
    assert "NOT checked against the schema" not in out, out
    # the bundled metadata validator runs from the same folder (default schema = the bundled copy)
    r = subprocess.run([sys.executable, str(alone / "scripts" / "validate_metadata.py"), str(work / "metaData.json")],
                       capture_output=True, text=True)
    assert r.returncode == 0 and "VALID" in (r.stdout + r.stderr), r.stdout + r.stderr


def test_extraction_skill_alone_runs_its_scripts(tmp_path):
    alone = tmp_path / "plugin_B" / "skills" / "scientific-paper-extraction"
    shutil.copytree(ROOT / "scientific-paper-extraction", alone, ignore=shutil.ignore_patterns("__pycache__"))
    r = subprocess.run([sys.executable, str(alone / "scripts" / "pdf_tools.py"), "--help"], capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr
    r = subprocess.run([sys.executable, str(alone / "scripts" / "validate_metadata.py"),
                        str(alone / "references" / "example-metadata-full.json")], capture_output=True, text=True)
    assert r.returncode == 0 and "VALID" in (r.stdout + r.stderr), r.stdout + r.stderr


# ---------------------------------------------------------------------------
# several figures (Rule 3): one file per paper figure, the main figure last and open
# ---------------------------------------------------------------------------
MULTI_VIZ = (
    "import matplotlib.pyplot as plt\n"
    "fig2, ax = plt.subplots()\nax.plot([0, temp], [0, k])\n"
    "fig2.savefig('fig02_second.png', dpi=80)\nplt.close(fig2)\n"
    "fig1, ax = plt.subplots()\nax.plot([0, temp], [0, result])\n"
    "fig1.savefig('fig01_main.png', dpi=80)\n")


def test_several_figures_pass_preflight_and_run(tmp_path):
    d = py_dir(tmp_path, viz=MULTI_VIZ)
    rc, txt = run("preflight.py", "--local_dir", d)
    assert rc == 0 and "0 warning" in txt, txt
    rc, txt, out = build(d)
    assert rc == 0, txt
    rc, txt = run("run_fskx.py", out, "--quiet", "--keep", tmp_path / "kept")
    assert rc == 0 and "RESULT: OK" in txt, txt
    assert "plot.png (what the platform shows): yes" in txt
    assert "figure files written by the script: 2: fig01_main.png, fig02_second.png" in txt, txt
    assert "BLANK" not in txt and "identical" not in txt
    # the platform's plot.png is the MAIN figure (drawn last, left open), not blank
    assert (tmp_path / "kept" / "run" / "plot.png").stat().st_size > 1000


def test_plt_savefig_with_a_name_is_deleted_by_the_platform_fig_savefig_survives(tmp_path):
    viz = ("import matplotlib.pyplot as plt\nfig, ax = plt.subplots()\nax.plot([0, temp], [0, result])\n"
           "plt.savefig('lost.png')\nfig.savefig('kept.png')\n")
    d = py_dir(tmp_path, viz=viz)
    rc, txt = run("preflight.py", "--local_dir", d)
    assert "plt.savefig('lost.png')" in txt and "DELETES" in txt and "fig.savefig('lost.png'" in txt, txt
    out = tmp_path / "m.fskx"
    run("create_fskx.py", "--local_dir", d, "--output", out, "--skip-preflight")
    rc, txt = run("run_fskx.py", out, "--quiet")
    assert rc == 0 and "kept.png" in txt and "lost.png" not in txt.replace("plt.savefig('lost.png')", ""), txt


@pytest.mark.parametrize("close_call", ["plt.close()", "plt.close('all')", 'plt.close("all")'])
def test_closing_everything_is_an_error_and_gives_a_blank_plot(tmp_path, close_call):
    viz = ("import matplotlib.pyplot as plt\nfig, ax = plt.subplots()\nax.plot([0, temp], [0, result])\n"
           "fig.savefig('fig01_a.png')\n%s\n" % close_call)
    d = py_dir(tmp_path, viz=viz)
    rc, txt = run("preflight.py", "--local_dir", d)
    assert rc == 1 and "BLANK" in txt and "plt.close(fig)" in txt, txt
    out = tmp_path / "m.fskx"
    run("create_fskx.py", "--local_dir", d, "--output", out, "--skip-preflight")
    rc, txt = run("run_fskx.py", out, "--quiet")
    assert rc == 1 and "BLANK image" in txt, txt


def test_closing_one_specific_figure_is_fine(tmp_path):
    rc, txt = run("preflight.py", "--local_dir", py_dir(tmp_path, viz=MULTI_VIZ))
    assert "plt.close(fig2)" not in txt and rc == 0


@pytest.mark.parametrize("name,needle", [("/tmp/x.png", "bare file name"), ("../x.png", "bare file name"),
                                         ("C:/x.png", "bare file name")])
def test_savefig_must_write_into_the_working_directory(tmp_path, name, needle):
    viz = ("import matplotlib.pyplot as plt\nfig, ax = plt.subplots()\nax.plot([0, temp], [0, result])\n"
           "fig.savefig(%r)\n" % name)
    rc, txt = run("preflight.py", "--local_dir", py_dir(tmp_path, viz=viz))
    assert rc == 1 and needle in txt, txt


def test_one_figure_hint_and_unsaved_figures_hint(tmp_path):
    one = "import matplotlib.pyplot as plt\nfig, ax = plt.subplots()\nax.plot([0, temp], [0, result])\n"
    rc, txt = run("preflight.py", "--local_dir", py_dir(tmp_path, viz=one))
    assert rc == 0 and "draws ONE figure" in txt and "Rule 3" in txt, txt
    two = one + "fig2, ax2 = plt.subplots()\nax2.plot([0, 1], [0, 1])\n"
    d = tmp_path / "second"
    d.mkdir()
    rc, txt = run("preflight.py", "--local_dir", py_dir(d, viz=two))
    assert rc == 0 and "draws 2 figures but saves none" in txt, txt


def test_blank_secondary_figure_and_identical_files_are_reported(tmp_path):
    viz = ("import matplotlib.pyplot as plt\n"
           "fig2 = plt.figure()\nfig2.savefig('fig02_empty.png')\nplt.close(fig2)\n"      # nothing drawn: blank
           "fig1, ax = plt.subplots()\nax.plot([0, temp], [0, result])\n"
           "fig1.savefig('fig01_a.png')\nfig1.savefig('fig03_same.png')\n")               # same figure twice
    d = py_dir(tmp_path, viz=viz)
    out = tmp_path / "m.fskx"
    run("create_fskx.py", "--local_dir", d, "--output", out, "--skip-preflight")
    rc, txt = run("run_fskx.py", out, "--quiet")
    assert rc == 1 and "BLANK image(s): fig02_empty.png" in txt and "identical files" in txt, txt


def test_r_own_device_hint(tmp_path):
    d = r_dir(tmp_path)
    # the fixture's file is visualization.R: use exactly that name (macOS is case-insensitive, Linux is not)
    (d / "visualization.R").write_text('png("fig02_x.png")\nplot(1:3)\ndev.off()\nplot(1:3)\n')
    rc, txt = run("preflight.py", "--local_dir", d)
    assert "will write no plot.png at all" in txt and "draw the main figure last" in txt, txt


# ---------------------------------------------------------------------------
# the reading steps cannot be skipped silently (Claude Desktop admitted skipping the reference files)
# ---------------------------------------------------------------------------
def _read_first_table():
    text = (ROOT / "fskx-creation" / "SKILL.md").read_text(encoding="utf-8")
    start = text.index("## Step 0a: Read first")
    return text[start:text.index("## Step 0: Set up")]


def test_every_reference_markdown_is_in_the_read_first_table():
    table = _read_first_table()
    for md in sorted((ROOT / "fskx-creation" / "references").glob("*.md")):
        assert f"`{md.name}`" in table, f"{md.name} is not in the Step 0a table of fskx-creation/SKILL.md"


def test_read_first_table_names_only_existing_files_and_the_must_reads_are_marked_always():
    table = _read_first_table()
    for name in re.findall(r"^\| `([^`]+\.md)`", table, re.M):
        assert (ROOT / "fskx-creation" / "references" / name).is_file(), name
    for must in ("language-config.md", "code-harmonization.md"):
        assert re.search(r"`%s` \| \*\*always\*\*" % re.escape(must), table), must


def test_ledger_and_checklist_require_the_reading_to_be_reported():
    text = (ROOT / "fskx-creation" / "SKILL.md").read_text(encoding="utf-8")
    assert "**Step ledger first**" in text
    assert "- [ ] **Read-first table (Step 0a) done**" in text


def test_extraction_skill_first_step_is_marked_required():
    text = (ROOT / "scientific-paper-extraction" / "SKILL.md").read_text(encoding="utf-8")
    assert "### Step 1: Read first (required" in text
    for name in ("field-mapping-guide.md", "example-metadata-full.json"):
        assert (ROOT / "scientific-paper-extraction" / "references" / name).is_file()
        assert name in text.split("### Step 2")[0]
