#!/usr/bin/env python3
"""
validate_metadata.py - validate a metaData.json (Generic Model Metadata Schema 1.04 / FSK-ML).

    python validate_metadata.py metaData.json                      # recommended
    python validate_metadata.py <schema.json> metaData.json        # explicit schema
    python validate_metadata.py metaData.json --verbose --strict

With ONE argument the schema bundled with this skill is used:
references/genericModelMetadataSchema_104_relaxed.json - the schema the FSKX platform enforces
when it validates an uploaded model. (genericModelMetadataSchema_104.json is the stricter
upstream original; pass it explicitly if you want that.)

Two kinds of checks
  1. JSON Schema validation (errors).
  2. FSKX rules the schema does not express (errors / warnings), see fskx_checks():
       - every INPUT and CONSTANT parameter has a value, and it is a string
       - STRING / FILE values are double-escaped:  "\\"Listeria\\""
       - parameter ids are unique and valid variable names
       - at least one OUTPUT parameter (the platform refuses models without)
       - the first creator has an e-mail address (error); the first author should have one (warning)
       - languageWrittenIn starts with Python / R / Octave
       - warnings: missing description / objective / units / equations, unknown keys, ...

Options
    --verbose   full error messages instead of a 200-character preview
    --strict    warnings (including unknown keys) make the run fail

Exit code 0 = valid (no errors), 1 = invalid or unreadable.
Needs:  pip install jsonschema
"""

import json
import re
import sys
from pathlib import Path

try:
    import jsonschema
    from jsonschema.exceptions import ValidationError, SchemaError
except ImportError:
    print("❌ Required package 'jsonschema' is not installed.  Install it with:  pip install jsonschema")
    sys.exit(1)

MAX_MSG_LEN = 200
NO_AUTHOR_EMAIL = ("generalInformation.author[0] has no e-mail address (the platform shows a warning): "
                   "add it if the paper or the user gives one, never a placeholder")
HERE = Path(__file__).resolve().parent
DEFAULT_SCHEMA = HERE.parent / "references" / "genericModelMetadataSchema_104_relaxed.json"
ROOT_EXTRA_KEYS = {"modelType"}  # conventional root key (99 % of platform models); not in the schema


def load_json_file(filepath):
    try:
        with open(filepath, "r", encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        print(f"❌ File not found: {filepath}")
        sys.exit(1)
    except json.JSONDecodeError as exc:
        print(f"❌ Invalid JSON in '{filepath}':\n   {exc}")
        sys.exit(1)


def pick_validator(schema):
    uri = schema.get("$schema", "")
    for key, cls in (("draft-04", jsonschema.Draft4Validator), ("draft-06", jsonschema.Draft6Validator),
                     ("draft-07", jsonschema.Draft7Validator), ("2019-09", jsonschema.Draft201909Validator),
                     ("2020-12", jsonschema.Draft202012Validator)):
        if key in uri:
            return cls
    return jsonschema.Draft7Validator


def json_path(error):
    if not error.absolute_path:
        return "$"
    return "$" + "".join(f"[{p}]" if isinstance(p, int) else f".{p}" for p in error.absolute_path)


def format_error(error, verbose=False):
    msg = error.message
    cut = False
    if not verbose and len(msg) > MAX_MSG_LEN:
        msg, cut = msg[:MAX_MSG_LEN], True
    lines = [f"  Path : {json_path(error)}", f"  Rule : {error.validator} = {json.dumps(error.validator_value)[:160]}",
             f"  Error: {msg}"]
    if cut:
        lines.append("         … (truncated, run with --verbose)")
    return "\n".join(lines)


def validate_schema(schema, document):
    cls = pick_validator(schema)
    try:
        cls.check_schema(schema)
    except SchemaError as exc:
        print(f"⚠️  Warning: the schema itself may not be valid: {exc.message}\n")
    # check formats like the platform does: without a checker "email": "Not stated" would pass
    errors = list(cls(schema, format_checker=jsonschema.FormatChecker()).iter_errors(document))
    errors.sort(key=jsonschema.exceptions.relevance)
    return errors


# ---------------------------------------------------------------------------
# unknown keys (typo detector) - warnings only
# ---------------------------------------------------------------------------
def _resolve(schema, node, depth=0):
    """Follow $ref / allOf one level so that property lists can be found."""
    if not isinstance(node, dict) or depth > 8:
        return {}
    if "$ref" in node and node["$ref"].startswith("#/"):
        cur = schema
        for part in node["$ref"][2:].split("/"):
            cur = cur.get(part, {})
        return _resolve(schema, cur, depth + 1)
    if "allOf" in node and "properties" not in node:
        for sub in node["allOf"]:
            r = _resolve(schema, sub, depth + 1)
            if r.get("properties"):
                return r
    return node


def unknown_keys(schema, node, doc, path="$", out=None):
    out = [] if out is None else out
    node = _resolve(schema, node)
    if isinstance(doc, dict) and node.get("properties"):
        for k, v in doc.items():
            if k not in node["properties"]:
                if not (path == "$" and k in ROOT_EXTRA_KEYS):
                    out.append(f"{path}.{k}")
            else:
                unknown_keys(schema, node["properties"][k], v, f"{path}.{k}", out)
    elif isinstance(doc, list) and isinstance(node.get("items"), dict):
        for i, v in enumerate(doc):
            unknown_keys(schema, node["items"], v, f"{path}[{i}]", out)
    return out


# ---------------------------------------------------------------------------
# FSKX rules
# ---------------------------------------------------------------------------
def _is_quoted(v):
    v = v.strip()
    return len(v) >= 2 and v[0] == v[-1] and v[0] in "\"'"


def fskx_checks(doc):
    errors, warnings = [], []
    gi = doc.get("generalInformation", {}) or {}
    mm = doc.get("modelMath", {}) or {}
    params = mm.get("parameter", []) or []

    lang = gi.get("languageWrittenIn")
    if not lang:
        errors.append("generalInformation.languageWrittenIn is missing (e.g. \"Python 3.12\", \"R 4.4\")")
    elif not re.match(r"^(python|r|octave)\b", str(lang).strip(), re.I):
        errors.append(f"generalInformation.languageWrittenIn = {lang!r} must start with Python, R or Octave")

    for role in ("author", "creator"):
        people = gi.get(role) or []
        if not people:
            warnings.append(f"generalInformation.{role} is empty")
            continue
        first = people[0] if isinstance(people[0], dict) else {}
        if role == "creator" and not first.get("email"):
            errors.append("generalInformation.creator[0] needs an e-mail address: use the address of the "
                          "person the file is built for (ask them if you do not know it)")
        elif role == "author" and "email" not in first:
            warnings.append(NO_AUTHOR_EMAIL)

    if not gi.get("description"):
        warnings.append("generalInformation.description is empty (what the model does)")
    if not gi.get("objective"):
        warnings.append("generalInformation.objective is empty (study aim)")
    if not (mm.get("modelEquation") or []):
        warnings.append("modelMath.modelEquation is empty: transcribe the equation(s) of the paper")
    if not doc.get("scope", {}).get("product"):
        warnings.append("scope.product is empty")

    seen = set()
    n_out = 0
    for i, p in enumerate(params):
        pid = p.get("id", f"#{i}")
        cl, dt = p.get("classification"), p.get("dataType")
        where = f"modelMath.parameter[{i}] ({pid})"
        if pid in seen:
            errors.append(f"{where}: duplicate id")
        seen.add(pid)
        if not re.match(r"^[A-Za-z_][A-Za-z0-9_]*$", str(pid)):
            errors.append(f"{where}: id must be a valid variable name (letters, digits, '_')")
        if cl == "OUTPUT":
            n_out += 1
        if cl in ("INPUT", "CONSTANT"):
            v = p.get("value")
            if v is None or v == "":
                errors.append(f"{where}: {cl} parameter has no value")
            elif not isinstance(v, str):
                errors.append(f"{where}: value must be a STRING (write {json.dumps(str(v))}, not {json.dumps(v)})")
            elif dt in ("STRING", "FILE") and not _is_quoted(v):
                errors.append(f"{where}: {dt} value {v!r} must be double-escaped: {json.dumps(chr(34) + v + chr(34))}")
            elif dt in ("DOUBLE", "INTEGER", "NUMBER") and _is_quoted(v):
                warnings.append(f"{where}: numeric {dt} value {v} is quoted; it will be injected as text")
        if not p.get("description"):
            warnings.append(f"{where}: no description")
        if p.get("unit") in (None, ""):
            warnings.append(f"{where}: empty unit (use \"[]\" for dimensionless)")
    if params and n_out == 0:
        errors.append("no OUTPUT parameter: the platform refuses a model without one (declare the results "
                      "the model computes as OUTPUT)")
    if not params:
        errors.append("modelMath.parameter is empty")
    return errors, warnings


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    verbose, strict = "--verbose" in sys.argv, "--strict" in sys.argv

    if len(args) == 1:
        schema_path, doc_path = str(DEFAULT_SCHEMA), args[0]
    elif len(args) == 2:
        schema_path, doc_path = args
    else:
        print("Usage: python validate_metadata.py [<schema.json>] <metaData.json> [--verbose] [--strict]")
        sys.exit(1)

    print(f"Schema  : {schema_path}")
    print(f"Document: {doc_path}\n")
    schema, document = load_json_file(schema_path), load_json_file(doc_path)

    errors = validate_schema(schema, document)
    f_err, f_warn = [], []
    if isinstance(document, dict) and ("modelMath" in document or "generalInformation" in document):
        f_err, f_warn = fskx_checks(document)
        for k in unknown_keys(schema, schema, document):
            f_warn.append(f"unknown key {k} (typo? the schema does not define it)")

    if errors:
        print(f"❌ Schema validation failed — {len(errors)} error(s):\n")
        for i, e in enumerate(errors, 1):
            print(f"[{i}]\n{format_error(e, verbose)}\n")
    else:
        print("✅ Schema validation passed.")
    if f_err:
        print(f"\n❌ FSKX rules violated — {len(f_err)} error(s):")
        for m in f_err:
            print(f"  - {m}")
    if f_warn:
        print(f"\n⚠️  {len(f_warn)} warning(s):")
        for m in f_warn:
            print(f"  - {m}")

    failed = bool(errors or f_err or (strict and f_warn))
    print()
    print("❌ NOT VALID" if failed else "✅ VALID" + (" (with warnings)" if f_warn else ""))
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
