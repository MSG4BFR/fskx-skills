"""
fskx_common.py - helpers shared by preflight.py, create_fskx.py, validate_fskx.py
and run_fskx.py.

Everything here mirrors what the FSKX platform itself does when it validates and
executes an archive, so that a problem is found on your machine and not only after the
upload.  Compatible with Python 3.9+.
"""

import json
import re
from pathlib import Path

# ---------------------------------------------------------------------------
# Enumerations of the Generic Model Metadata Schema 1.04 (modelMath.parameter)
# ---------------------------------------------------------------------------
CLASSIFICATIONS = ("INPUT", "OUTPUT", "CONSTANT")

DATA_TYPES = (
    "INTEGER", "DOUBLE", "NUMBER", "DATE", "FILE", "BOOLEAN",
    "VECTOROFNUMBERS", "VECTOROFSTRINGS", "MATRIXOFNUMBERS", "MATRIXOFSTRINGS",
    "OBJECT", "STRING",
)

# Spellings that are often produced by mistake -> the schema's spelling
DATA_TYPE_ALIASES = {
    "INT": "INTEGER", "INTEGERS": "INTEGER", "LONG": "INTEGER",
    "FLOAT": "DOUBLE", "NUMERIC": "DOUBLE", "REAL": "DOUBLE",
    "BOOL": "BOOLEAN", "TEXT": "STRING", "STR": "STRING", "CHARACTER": "STRING",
    "VECTOR": "VECTOROFNUMBERS", "ARRAY": "VECTOROFNUMBERS",
    "MATRIX": "MATRIXOFNUMBERS", "DATAFRAME": "OBJECT", "DICT": "OBJECT",
}

# Data types whose value is text in the script (and must be stored double-escaped)
TEXT_TYPES = ("STRING", "FILE", "DATE")

# ---------------------------------------------------------------------------
# Languages
# ---------------------------------------------------------------------------
LANG_SHORT = {"r": "r", "py": "py", "m": "m"}


def language_short(metadata):
    """'r' | 'py' | 'm' from metaData.json -> generalInformation.languageWrittenIn.
    Same rule as omex_functions.getLanguageWrittenIn()."""
    lang = (metadata.get("generalInformation", {}).get("languageWrittenIn") or "r").lower()
    if lang.startswith("r"):
        return "r"
    if lang.startswith("py"):
        return "py"
    if lang.startswith("octave"):
        return "m"
    return "r"


def language_name(short):
    return {"r": "R", "py": "Python", "m": "Octave"}[short]


# ---------------------------------------------------------------------------
# Quoting of STRING / FILE values ("\"data.csv\"" in metaData.json)
# ---------------------------------------------------------------------------
def is_quoted(value):
    v = (value or "").strip()
    return len(v) >= 2 and v[0] == v[-1] and v[0] in "\"'"


def unquote(value):
    v = (value or "").strip()
    return v[1:-1] if is_quoted(v) else v


def quote(value):
    return '"%s"' % value.replace('"', '\\"')


# ---------------------------------------------------------------------------
# fskx_config.json
# ---------------------------------------------------------------------------
CONFIG_NAME = "fskx_config.json"


def read_config(local_dir):
    """Raw fskx_config.json as dict ({} if missing). Raises ValueError if unreadable."""
    p = Path(local_dir) / CONFIG_NAME
    if not p.exists():
        return {}
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except json.JSONDecodeError as e:
        raise ValueError("%s is not valid JSON: %s" % (CONFIG_NAME, e))
    if not isinstance(data, dict):
        raise ValueError("%s must contain a JSON object" % CONFIG_NAME)
    return data


def script_names(local_dir, metadata):
    """(mainScript, visualizationScript, readme) as the packaging step will use them,
    including the language-dependent defaults."""
    lang = language_short(metadata)
    cfg = read_config(local_dir)

    def pick(key, default):
        v = cfg.get(key)
        return v.strip() if isinstance(v, str) and v.strip() else default

    return (pick("mainScript", "model.%s" % lang),
            pick("visualizationScript", "visualization.%s" % lang),
            pick("readme", "README.txt"))


# ---------------------------------------------------------------------------
# Top-level assignment detection (V10): a parameter id assigned at column 0
# ---------------------------------------------------------------------------
def top_level_assignments(source, language):
    """Names assigned at the start of a line (column 0) in the script, including every further
    statement of a line such as `a <- 1; b <- 2`.
    Python/Octave:  name = ...        R:  name <- ...,  name = ...,  ... -> name
    Assignments that only compare (==) are not counted."""
    names = []
    for line in source.splitlines():
        if not line or line[0] in " \t#":
            continue
        for k, seg in enumerate(line.split(";")):
            seg = seg if k == 0 else seg.lstrip()
            if not seg or seg.startswith("#"):
                continue
            m = re.match(r"^([A-Za-z_.][A-Za-z0-9_.]*)\s*(<<-|<-|=)(?!=)", seg)
            if m:
                names.append(m.group(1))
                continue
            if language == "r":
                m = re.match(r"^.*->>?\s*([A-Za-z_.][A-Za-z0-9_.]*)\s*$", seg)
                if m:
                    names.append(m.group(1))
            if language == "py":
                m = re.match(r"^([A-Za-z_][A-Za-z0-9_]*(?:\s*,\s*[A-Za-z_][A-Za-z0-9_]*)+)\s*=(?!=)", seg)
                if m:
                    names.extend(n.strip() for n in m.group(1).split(","))
                m = re.match(r"^([A-Za-z_][A-Za-z0-9_]*)\s*:\s*[^=]+=(?!=)", seg)
                if m:
                    names.append(m.group(1))
    return names
