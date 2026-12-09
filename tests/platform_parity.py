#!/usr/bin/env python3
"""
platform_parity.py - run a .fskx through the FSKX platform's OWN validators (not the skill's copies).

    CAACS_DIR=/path/to/code-analysis-and-compliance-service \
        python tests/platform_parity.py model.fskx [--lang py|r]

  1. validate_fskx/script.py  (structure + schema + sedml + __main__ checks)  via a local HTTP server
  2. validate_run_py312/script.py functions (Python archives): parse sim.sedml, build the
     fullModelScript exactly as the platform does and execute it; prints the OUTPUT file parameters.json

Needs: pip install boto3 requests check-jsonschema   (the platform scripts import them).
R archives: step 2 builds the script with the platform's create_full_r_model_script() and runs it with
Rscript, or - if Rscript is missing - in Docker:  --r-docker rocker/r-ver:4.5
Exit code 0 only if everything that ran passed.
"""
import http.server
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import zipfile
from pathlib import Path


def load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.path.insert(0, str(Path(path).parent))
    spec.loader.exec_module(mod)
    return mod


def main():
    caacs = os.environ.get("CAACS_DIR")
    if not caacs or len(sys.argv) < 2:
        sys.exit(__doc__)
    fskx = Path(sys.argv[1]).resolve()
    caacs = Path(caacs)
    ok = True

    # 1. platform validate-fskx via HTTP
    handler = lambda *a, **k: http.server.SimpleHTTPRequestHandler(*a, directory=str(fskx.parent), **k)  # noqa: E731
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    url = "http://127.0.0.1:%d/%s" % (srv.server_address[1], fskx.name)
    r = subprocess.run([sys.executable, str(caacs / "validate_fskx" / "script.py"), "--fskx_url", url],
                       capture_output=True, text=True)
    srv.shutdown()
    print("== platform validate-fskx:", "VALID" if "is VALID" in r.stdout and r.returncode == 0 else "FAILED")
    if r.returncode != 0 or "is VALID" not in r.stdout:
        ok = False
        print(r.stdout[-1500:], r.stderr[-800:])

    # 2. platform run-validator functions (Python only)
    meta = None
    with zipfile.ZipFile(fskx) as zf:
        meta = json.loads(zf.read("metaData.json"))
    lang = (meta["generalInformation"].get("languageWrittenIn") or "r").lower()
    r_docker = None
    if "--r-docker" in sys.argv:
        r_docker = sys.argv[sys.argv.index("--r-docker") + 1]
    if not lang.startswith("py"):
        run = load(caacs / "validate_run_r" / "script.py", "platform_run_r")
        with tempfile.TemporaryDirectory() as tmp:
            ex = Path(tmp).resolve() / "ex"
            with zipfile.ZipFile(fskx) as zf:
                zf.extractall(ex)
            scripts = run.parse_metadata_rdf(str(ex))
            models, tasks, dgens = run.parse_sim_sedml(str(ex))
            types = run.load_parameter_types(str(ex))
            for tid, t in tasks.items():
                mi = models[t["model_reference"]]
                code = run.parameter_assignments(mi["raw_changes"], types, "r")
                work = Path(tmp).resolve() / ("task_" + tid)
                shutil.copytree(ex, work)
                full = work / "fullModelScript.r"
                made = run.create_full_r_model_script(
                    str(ex / scripts["modelScript"]),
                    str(ex / scripts["visualizationScript"]) if scripts.get("visualizationScript") else None,
                    code, dgens, str(full), tid)
                if shutil.which("Rscript"):
                    cmd = ["Rscript", "fullModelScript.r"]
                elif r_docker:
                    cmd = ["docker", "run", "--rm", "-v", "%s:/work" % work, "-w", "/work", r_docker,
                           "Rscript", "fullModelScript.r"]
                else:
                    print("== platform run-validator (R): NOT RUN - no Rscript; use --r-docker IMAGE")
                    continue
                p = subprocess.run(cmd, cwd=work, capture_output=True, text=True, timeout=600)
                produced = sorted(f.name for f in work.iterdir() if f.name not in {x.name for x in ex.iterdir()})
                good = made and p.returncode == 0
                print("== platform run-validator (R) task %s: %s; new files: %s" % (tid, "OK" if good else "FAILED", produced))
                print(p.stdout[-600:])
                if not good:
                    ok = False
                    print((p.stderr or "")[-1500:])
    if lang.startswith("py"):
        run = load(caacs / "validate_run_py312" / "script.py", "platform_run_py")
        with tempfile.TemporaryDirectory() as tmp:
            ex = Path(tmp) / "ex"
            with zipfile.ZipFile(fskx) as zf:
                zf.extractall(ex)
            scripts = run.parse_metadata_rdf(str(ex))
            models, tasks, dgens = run.parse_sim_sedml(str(ex))
            types = run.load_parameter_types(str(ex))
            if not tasks:
                print("== platform run-validator: FAILED - no task in sim.sedml")
                sys.exit(1)
            for tid, t in tasks.items():
                mi = models[t["model_reference"]]
                code = run.parameter_assignments(mi["raw_changes"], types, "python")
                work = Path(tmp) / ("task_" + tid)
                shutil.copytree(ex, work)
                full = work / "fullModelScript.py"
                made = run.create_full_model_script(
                    str(ex / scripts["modelScript"]),
                    str(ex / scripts["visualizationScript"]) if scripts.get("visualizationScript") else None,
                    code, dgens, str(full), tid)
                success, out, err = run.execute_script(str(full), str(work))
                pj = work / "parameters.json"
                print("== platform run-validator task %s: %s; parameters.json %s; plot.png %s" % (
                    tid, "OK" if (made and success) else "FAILED", "yes" if pj.exists() else "NO",
                    "yes" if (work / "plot.png").exists() else "no"))
                if not (made and success):
                    ok = False
                    print((err or out)[-1500:])
                elif pj.exists():
                    print(pj.read_text()[:600])
                if not pj.exists():
                    ok = False
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
