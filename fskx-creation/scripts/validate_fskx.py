#!/usr/bin/env python3
"""
FSKX Archive Validator

Validates a .fskx archive.  Checks V1-V10 cover the FSKX 3.3 structure; V11-V18 repeat what
the FSKX platform's own validator (validate-fskx) and run-validator reject, so that an archive
that passes here is not refused after the upload.

  V1  valid ZIP                           V10 no INPUT/CONSTANT assigned in the model script
  V2  manifest.xml valid                  V11 no `if __name__ == "__main__":` (Python)
  V3  manifest entries exist in the ZIP   V12 sim.sedml: well-formed, level 1, all sections
  V4  root entry location="."             V13 sim.sedml values == metaData.json values
  V5  metadata.rdf well-formed            V14 metaData.json passes the platform schema
  V6  metaData.json sections              V15 every ZIP file is listed in the manifest
  V7  README.txt present                  V16 metadata.rdf references exist; scripts parse
  V8  exactly one modelScript             V17 FILE parameters point at files in the archive
  V9  every INPUT/CONSTANT in sim.sedml   V18 model.sbml parameters == metaData.json

Usage:
    python validate_fskx.py <file.fskx> [--schema FILE]
Exit code 0 = all checks passed (warnings are listed separately), 1 = at least one failed.
"""

import argparse
import ast
import json
import re
import sys
import zipfile
import xml.etree.ElementTree as ET
from pathlib import Path

_HERE = Path(__file__).resolve().parent
if str(_HERE) not in sys.path:
    sys.path.insert(0, str(_HERE))

import fskx_common as C  # noqa: E402
import preflight  # noqa: E402

NS_MANIFEST = {"m": "http://identifiers.org/combine.specifications/omex-manifest"}
NS_RDF = "http://www.w3.org/1999/02/22-rdf-syntax-ns#"
NS_DC = "http://purl.org/dc/elements/1.1/"
NS_SEDML = "http://sed-ml.org/"
NS_SBML = "http://www.sbml.org/sbml/level3/version1/core"


def _norm(p):
    p = p.strip()
    if p.startswith("./"):
        p = p[2:]
    return p.lstrip("/")


def validate(path, schema_path=None):
    results, warnings = [], []

    def add(cid, ok, msg):
        results.append((cid, ok, msg))

    # V1 -------------------------------------------------------------------
    try:
        zf = zipfile.ZipFile(path)
        bad = zf.testzip()
        names = zf.namelist()
        if bad:
            add("V1", False, f"corrupt entry in ZIP: {bad}")
        else:
            add("V1", True, f"Valid ZIP archive ({len(names)} files)")
    except Exception as e:  # noqa: BLE001
        add("V1", False, f"Not a valid ZIP: {e}")
        return results, warnings

    # V2 -------------------------------------------------------------------
    contents = []
    if "manifest.xml" not in names:
        add("V2", False, "manifest.xml not found in archive")
    else:
        try:
            manifest_root = ET.fromstring(zf.read("manifest.xml").decode("utf-8"))
            contents = manifest_root.findall("m:content", NS_MANIFEST)
            add("V2", True, "manifest.xml is valid XML")
        except ET.ParseError as e:
            add("V2", False, f"manifest.xml parse error: {e}")

    # V3 / V15 -------------------------------------------------------------
    listed = {_norm(c.get("location", "")) for c in contents if c.get("location") not in (None, ".")}
    missing = sorted(l for l in listed if l and l not in names)
    if contents:
        add("V3", not missing,
            f"All {len(contents)} manifest entries present" if not missing
            else f"Files in manifest but missing from archive: {missing}")
        extra = sorted(n for n in names if not n.endswith("/") and n not in listed
                       and n != "manifest.xml" and not n.startswith("__MACOSX"))
        add("V15", not extra,
            "Every file of the archive is listed in manifest.xml" if not extra
            else f"Files in the archive but not in manifest.xml: {extra}")

    # V4 -------------------------------------------------------------------
    dot = [c for c in contents if c.get("location") == "."]
    if not dot:
        add("V4", False, 'No Content element with location="."')
    elif "omex" not in dot[0].get("format", ""):
        add("V4", False, f'Root entry has wrong format: {dot[0].get("format")}')
    else:
        add("V4", True, "Archive root Content element correct")

    # V5 + rdf -------------------------------------------------------------
    rdf_root = None
    if "metadata.rdf" not in names:
        add("V5", False, "metadata.rdf not found")
    else:
        try:
            rdf_root = ET.fromstring(zf.read("metadata.rdf").decode("utf-8"))
            add("V5", True, "metadata.rdf is well-formed RDF/XML")
        except ET.ParseError as e:
            add("V5", False, f"metadata.rdf parse error: {e}")

    # V6 -------------------------------------------------------------------
    meta = None
    if "metaData.json" not in names:
        add("V6", False, "metaData.json not found")
    else:
        try:
            meta = json.loads(zf.read("metaData.json"))
            miss = [s for s in ("generalInformation", "scope", "modelMath") if s not in meta]
            if miss:
                add("V6", False, f"metaData.json missing sections: {miss}")
            else:
                n = len(meta.get("modelMath", {}).get("parameter", []))
                add("V6", True, f"metaData.json valid ({n} parameters)")
        except json.JSONDecodeError as e:
            add("V6", False, f"metaData.json parse error: {e}")

    # V7 -------------------------------------------------------------------
    if "README.txt" not in names:
        add("V7", False, "README.txt not found")
    else:
        readme = zf.read("README.txt").decode("utf-8", errors="replace")
        if len(readme.strip()) < 10:
            add("V7", False, "README.txt is nearly empty")
        else:
            add("V7", True, "README.txt present and non-empty")
            if "FSK-Lab" in readme and "FSKX Reader" in readme and len(readme) < 1500:
                warnings.append("README.txt is the generic FSK-Lab boilerplate: write a README that "
                                "describes this model")

    # V8 + roles -----------------------------------------------------------
    roles = {}
    if rdf_root is not None:
        for desc in rdf_root.iter(f"{{{NS_RDF}}}Description"):
            about = desc.get(f"{{{NS_RDF}}}about")
            for t in desc.findall(f"{{{NS_DC}}}type"):
                if t.text and about and about != ".":
                    roles.setdefault(t.text.strip(), []).append(_norm(about))
        n = len(roles.get("modelScript", []))
        if n == 1:
            add("V8", True, "Exactly one modelScript entry in metadata.rdf")
        else:
            add("V8", False, f"{n} modelScript entries in metadata.rdf (must be exactly 1)")
        absent = sorted(p for ps in roles.values() for p in ps if p not in names)
        add("V16", not absent,
            "metadata.rdf references only files that exist" if not absent
            else f"metadata.rdf references files missing from the archive: {absent}")

    model_script = (roles.get("modelScript") or [None])[0]
    if model_script is None:  # fall back to manifest master
        for c in contents:
            if c.get("master") == "true":
                model_script = _norm(c.get("location", ""))
                break
    lang = C.language_short(meta) if meta else "r"

    # V9 / V13 : sim.sedml vs metaData ---------------------------------------
    sed_values = {}
    if "sim.sedml" not in names:
        add("V9", False, "sim.sedml not found")
        add("V12", False, "sim.sedml not found")
    else:
        try:
            sroot = ET.fromstring(zf.read("sim.sedml").decode("utf-8"))
            problems = []
            if sroot.get("level") != "1" or sroot.get("version") not in ("1", "2"):
                problems.append(f"level/version {sroot.get('level')}/{sroot.get('version')} (need 1/1 or 1/2)")
            tags = {e.tag for e in sroot.iter()}
            for sec in ("listOfSimulations", "listOfModels", "listOfTasks", "listOfDataGenerators"):
                if f"{{{NS_SEDML}}}{sec}" not in tags:
                    problems.append(f"missing {sec}" + (" (the model needs at least one OUTPUT parameter)"
                                                         if sec == "listOfDataGenerators" else ""))
            add("V12", not problems, "sim.sedml is well-formed SED-ML level 1 with all required sections"
                if not problems else "sim.sedml: " + "; ".join(problems))
            first_model = next(iter(sroot.iter(f"{{{NS_SEDML}}}model")), None)
            if first_model is not None:
                for ch in first_model.iter(f"{{{NS_SEDML}}}changeAttribute"):
                    sed_values[ch.get("target")] = ch.get("newValue")
        except ET.ParseError as e:
            add("V12", False, f"sim.sedml parse error: {e}")
        if meta:
            params = meta.get("modelMath", {}).get("parameter", [])
            ic = [p for p in params if str(p.get("classification", "")).upper() in ("INPUT", "CONSTANT")]
            miss = [p["id"] for p in ic if p["id"] not in sed_values]
            if miss:
                add("V9", False, f"{len(miss)} parameter(s) in metaData.json but missing from sim.sedml: "
                                 f"{miss[:8]}{'...' if len(miss) > 8 else ''}")
            else:
                add("V9", True, f"All {len(ic)} INPUT/CONSTANT parameters have a changeAttribute in sim.sedml")
            diff = [p["id"] for p in ic if p["id"] in sed_values and sed_values[p["id"]] != str(p.get("value"))]
            add("V13", not diff, "sim.sedml values equal the metaData.json values" if not diff
                else f"sim.sedml value differs from metaData.json for: {diff[:8]}")

    # V14 schema -----------------------------------------------------------
    if meta is not None:
        rep = preflight.Report()
        preflight.check_schema(meta, schema_path, rep)
        if rep.errors:
            add("V14", False, "metaData.json violates the schema: " + " | ".join(e[:160] for e in rep.errors[:4])
                + (f" (+{len(rep.errors) - 4} more)" if len(rep.errors) > 4 else ""))
        elif rep.warnings:
            warnings.extend("V14: " + w for w in rep.warnings)
        else:
            add("V14", True, "metaData.json validates against the schema the platform enforces")
        if preflight.author_email_warning(meta):
            warnings.append("V14: " + preflight.author_email_warning(meta))

    # V10 / V11 / V16(syntax) ----------------------------------------------
    if model_script and model_script in names and meta:
        src = zf.read(model_script).decode("utf-8", errors="replace")
        params = meta.get("modelMath", {}).get("parameter", [])
        ids = {p["id"] for p in params if str(p.get("classification", "")).upper() in ("INPUT", "CONSTANT")}
        scripts = {model_script: src}
        viz = (roles.get("visualizationScript") or [None])[0]
        if viz and viz in names:
            scripts[viz] = zf.read(viz).decode("utf-8", errors="replace")
        clash = {}
        for name, text in scripts.items():
            hit = sorted(set(C.top_level_assignments(text, lang)) & ids)
            if hit:
                clash[name] = hit
        if clash:
            add("V10", False, "INPUT/CONSTANT parameters are assigned in a script (they must only come from "
                              f"sim.sedml): {clash}")
        else:
            add("V10", True, f"No parameter assignments found in {', '.join(scripts)}")
        if lang == "py":
            if re.search(r'^[^#\n]*if\s+__name__\s*==\s*[\'"]__main__[\'"]\s*:', src, re.M):
                add("V11", False, f'{model_script} contains `if __name__ == "__main__":` - the platform refuses it')
            else:
                add("V11", True, "No __main__ guard in the model script")
            for name, text in scripts.items():
                try:
                    ast.parse(text)
                except SyntaxError as e:
                    add("V16", False, f"{name}: Python syntax error line {e.lineno}: {e.msg}")
        # OUTPUT parameters appear in the code
        allsrc = "\n".join(scripts.values())
        for p in params:
            if str(p.get("classification", "")).upper() == "OUTPUT" and not re.search(
                    r"\b%s\b" % re.escape(p["id"]), allsrc):
                warnings.append(f"OUTPUT parameter {p['id']} does not appear in the scripts")
    elif model_script and model_script not in names:
        add("V10", False, f"model script '{model_script}' not found in archive")
    else:
        warnings.append("V10: could not identify the model script")

    # V17 FILE parameters --------------------------------------------------
    if meta:
        bad = []
        for p in meta.get("modelMath", {}).get("parameter", []):
            if p.get("dataType") == "FILE" and str(p.get("classification", "")).upper() in ("INPUT", "CONSTANT"):
                fn = C.unquote(str(p.get("value", "")))
                if fn and fn not in names:
                    bad.append(f"{p['id']}={fn}")
                if fn and not C.is_quoted(str(p.get("value", ""))):
                    bad.append(f"{p['id']} value not double-escaped")
        add("V17", not bad, "All FILE parameters point at files inside the archive" if not bad
            else f"FILE parameters with a problem: {bad}")

    # V18 model.sbml -------------------------------------------------------
    if meta and "model.sbml" in names:
        try:
            sb = ET.fromstring(zf.read("model.sbml").decode("utf-8"))
            sb_ids = {e.get("id") for e in sb.iter(f"{{{NS_SBML}}}parameter")}
            want = {p["id"] for p in meta.get("modelMath", {}).get("parameter", [])}
            add("V18", sb_ids == want, "model.sbml lists exactly the metaData.json parameters"
                if sb_ids == want else f"model.sbml and metaData.json differ: {sorted(sb_ids ^ want)}")
            with_val = {e.get("id") for e in sb.iter(f"{{{NS_SBML}}}parameter")
                        if any(True for _ in e.iter("{https://foodrisklabs.bfr.bund.de/wp-content/uploads/2017/01/"
                                                    "FSK-ML_guidance_document_021216.pdf}parameter"))}
            lost = [p["id"] for p in meta["modelMath"]["parameter"] if p.get("value") is not None and p["id"] not in with_val]
            if lost:
                warnings.append(f"model.sbml has no value annotation for: {lost[:8]}")
        except ET.ParseError as e:
            add("V18", False, f"model.sbml parse error: {e}")

    # packages.json --------------------------------------------------------
    if "packages.json" in names:
        try:
            pj = json.loads(zf.read("packages.json"))
            if not pj.get("PackageList"):
                warnings.append("packages.json lists no packages")
        except json.JSONDecodeError as e:
            add("V16", False, f"packages.json parse error: {e}")
    zf.close()
    return results, warnings


def print_results(results, warnings):
    print("=== FSKX Validation ===\n")
    for cid, ok, msg in sorted(results, key=lambda r: int(r[0][1:])):
        print(f"  {'✅' if ok else '❌'} {cid} {'PASS' if ok else 'FAIL'} — {msg}")
    if warnings:
        print()
        for w in warnings:
            print(f"  ⚠️  {w}")
    print()
    print("All validation checks PASSED." if all(ok for _, ok, _ in results)
          else "Some checks FAILED. Please fix the issues above.")


def main():
    ap = argparse.ArgumentParser(description="Validate a FSKX archive.")
    ap.add_argument("fskx")
    ap.add_argument("--schema", help="metadata schema (default: relaxed schema bundled with the skills)")
    a = ap.parse_args()
    results, warnings = validate(a.fskx, a.schema)
    print_results(results, warnings)
    sys.exit(0 if results and all(ok for _, ok, _ in results) else 1)


if __name__ == "__main__":
    main()
