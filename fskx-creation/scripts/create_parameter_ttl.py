#!/usr/bin/env python3
"""
create_parameter_ttl.py
=======================

Generate `parameters.ttl` - an RDF/Turtle description of an FSKX model's
parameters mapped onto the FSKXO ontology (http://semanticlookup.zbmed.de/km/fskxo/).

Run this BEFORE `create_fskx.py`: it writes `parameters.ttl` into the working
directory, and `create_fskx.py` then picks the file up automatically and adds
it to the archive as a resource entry.

    python create_parameter_ttl.py --local_dir <path/to/working_dir>

Property URIs are the slot_uri values of the FSKXO LinkML schema; class URIs
and controlled-vocabulary individuals come from `references/fskxo_terms.json`.

IMPORTANT: this script never invents a URI. Any term it cannot resolve is left
out of the graph, kept as a plain literal, and listed in the console report so
you can decide what to do about it.

Options:
    --local_dir DIR    Working directory containing metaData.json  (required)
    --output FILE      Output path (default: <local_dir>/parameters.ttl)
    --base-uri URI     Base URI for the model instance
                       (default: https://fskx.example.org/model/<slug>/)
    --lookup-csv FILE  Optional CSV of per-case published constants. If given,
                       each row becomes a skos:Concept linked to the matching
                       FSKXO micro-organism term where one exists.
    --organism-column  Column in the lookup CSV holding the organism name
                       (default: first column)
    --strict           Exit non-zero if any parameter is left unmapped.
"""

import argparse
import csv
import json
import re
import sys
from pathlib import Path

try:
    from rdflib import Graph, Namespace, URIRef, Literal
    from rdflib.namespace import RDF, RDFS, DCTERMS, SKOS, XSD
except ImportError:
    sys.exit("rdflib is required:  pip install rdflib")

SCRIPT_DIR = Path(__file__).resolve().parent
TERMS_FILE = SCRIPT_DIR.parent / "references" / "fskxo_terms.json"

FSKXO = Namespace("http://semanticlookup.zbmed.de/km/fskxo/")
SCHEMA = Namespace("http://schema.org/")
BIBO = Namespace("http://purl.org/ontology/bibo/")
IAO = Namespace("http://purl.obolibrary.org/obo/IAO_")

# --- FSKXO class URIs (LinkML class_uri) ------------------------------------
CLS = {
    "GenericModel":       FSKXO["FSKXO_0000000200"],
    "Reference":          FSKXO["FSKXO_0000000202"],
    "Parameter":          FSKXO["FSKXO_0000000214"],
    "ModelEquation":      FSKXO["FSKXO_0000000216"],
    "GeneralInformation": FSKXO["GeneralInformation"],
    "ModelMath":          FSKXO["ModelMath"],
    "Contact":            FSKXO["Contact"],
}

# --- FSKXO property URIs (LinkML slot_uri) ----------------------------------
P = {
    "generalInformation": FSKXO["FSKXO_0000000003"],
    "modelMath":          FSKXO["FSKXO_0000000016"],
    "modelType":          FSKXO["FSKXO_0000000044"],
    "reference":          FSKXO["FSKXO_0000000004"],
    "objective":          FSKXO["FSKXO_0000000052"],
    "status":             IAO["0000114"],
    "authorList":         FSKXO["FSKXO_0000000021"],
    "journal":            FSKXO["FSKXO_0000000047"],
    "parameter":          FSKXO["FSKXO_0000000017"],
    "modelEquation":      FSKXO["FSKXO_0000000019"],
    "fittingProcedure":   FSKXO["FSKXO_0000017806"],
    "classification":     FSKXO["FSKXO_0000000039"],
    "unitCategory":       FSKXO["FSKXO_0000000040"],
    "dataType":           FSKXO["FSKXO_0000000041"],
}

# --- unit label aliases: metaData.json spelling -> FSKXO vocabulary label ----
UNIT_ALIASES = {
    "°c": "°C", "degc": "°C", "deg c": "°C", "celsius": "°C", "c": "°C",
    "min": "min", "minute": "min", "minutes": "min",
    "h": "h", "hour": "h", "hours": "h", "s": "s", "second": "s", "seconds": "s",
    "day": "day", "days": "day", "week": "week", "year": "year", "month": "month",
    "dimensionless": "dimensionless", "-": "dimensionless", "": "dimensionless",
    "none": "dimensionless", "n/a": "dimensionless", "unitless": "dimensionless",
    "log10(cfu/g)": "log10(CFU/g)", "log10(cfu/ml)": "log10(CFU/mL)",
    "cfu/g": "CFU/g", "cfu/ml": "CFU/mL", "%": "%", "ph": "[pH]", "aw": "[aw]",
    "g": "g", "kg": "kg", "mg": "mg", "ml": "mL", "l": "L",
}

# Shortest genus abbreviation that may be widened to a genus-level match.
# "Staph." / "Strept." are specific; "E." / "C." are not.
MIN_GENUS_PREFIX = 4

# unit label -> unit-category label (only unambiguous cases)
UNIT_CATEGORY = {
    "°C": "Temperature", "K": "Temperature", "degF": "Temperature",
    "min": "Time", "h": "Time", "s": "Time", "day": "Time",
    "week": "Time", "month": "Time", "year": "Time",
    "dimensionless": "Dimensionless Quantity",
}


def slug(text):
    out = re.sub(r"[^0-9A-Za-z]+", "_", str(text)).strip("_")
    return out or "x"


class Terms:
    """Resolves labels to FSKXO URIs; records anything it cannot resolve."""

    def __init__(self, path):
        self.data = json.loads(Path(path).read_text(encoding="utf-8")) if Path(path).exists() else {}
        if not self.data:
            print(f"WARNING: term registry not found at {path} - "
                  "no controlled-vocabulary URIs will be emitted.")
        self.misses = []

    def get(self, vocab, label, context=""):
        table = self.data.get(vocab, {})
        if label in table:
            return FSKXO[table[label]]
        low = {k.lower(): v for k, v in table.items()}
        if str(label).lower() in low:
            return FSKXO[low[str(label).lower()]]
        self.misses.append(f"{context or vocab}: no FSKXO term for {label!r}")
        return None

    def organism(self, name):
        """
        Best-effort organism lookup, tolerant of the abbreviated binomials used
        in papers ("L. monocytogenes", "Staph. aureus").

        Returns (uri, skos_predicate) or (None, None). Never guesses across a
        different species epithet - only the genus is ever widened, and that is
        reported as a skos:broadMatch.
        """
        table = self.data.get("microorganism", {})
        if not table:
            return None, None
        low = {k.lower().strip(): v for k, v in table.items()}
        n = str(name).lower().strip()

        # 1. exact label
        if n in low:
            return FSKXO[low[n]], SKOS.exactMatch

        # 2. abbreviated binomial: "<genus-prefix>. <species>"
        m = re.match(r"^([a-z]+)\.?\s+([a-z][a-z\-]+)$", n)
        if m:
            genus_pre, species = m.group(1), m.group(2)
            cands = [(k, v) for k, v in low.items()
                     if k.startswith(genus_pre) and re.search(rf"\b{re.escape(species)}$", k)]
            if cands:
                k, v = min(cands, key=lambda kv: len(kv[0]))
                # "Listeria monocytogenes" is an exact concept match for
                # "L. monocytogenes"; "Genus - G. species" is a close match.
                pred = SKOS.closeMatch if " - " in k else SKOS.exactMatch
                return FSKXO[v], pred
            # 2b. species not in FSKXO -> widen to the genus, but ONLY when the
            # abbreviation is specific enough to identify one genus. A one- or
            # two-letter abbreviation ("E.") matches dozens of genera, so
            # widening it would silently invent a wrong organism.
            if len(genus_pre) >= MIN_GENUS_PREFIX:
                gcands = [(k, v) for k, v in low.items()
                          if k.startswith(genus_pre) and " " not in k and "-" not in k]
                if gcands:
                    k, v = min(gcands, key=lambda kv: len(kv[0]))
                    return FSKXO[v], SKOS.broadMatch

        # 3. single-word genus
        if " " not in n and n in low:
            return FSKXO[low[n]], SKOS.exactMatch
        genus = n.split()[0] if n.split() else ""
        if genus and genus in low:
            return FSKXO[low[genus]], SKOS.broadMatch
        return None, None


def build(meta, terms, base, lookup_rows=None, organism_col=None):
    g = Graph()
    BASE = Namespace(base)
    for pfx, ns in [("fskxo", FSKXO), ("dcterms", DCTERMS), ("bibo", BIBO),
                    ("skos", SKOS), ("rdfs", RDFS), ("xsd", XSD), ("iao", IAO),
                    ("", BASE)]:
        g.bind(pfx, ns)
    # rdflib pre-binds schema: to https://schema.org/ ; FSKXO uses http://
    g.bind("schema", SCHEMA, override=True, replace=True)

    gi = meta.get("generalInformation", {}) or {}
    mm = meta.get("modelMath", {}) or {}

    M, GI, MM = BASE["model"], BASE["generalInformation"], BASE["modelMath"]

    g.add((M, RDF.type, CLS["GenericModel"]))
    if gi.get("name"):
        g.add((M, RDFS.label, Literal(gi["name"], lang="en")))
    g.add((M, P["modelType"], Literal(meta.get("modelType", "genericModel"))))
    g.add((M, P["generalInformation"], GI))
    g.add((M, P["modelMath"], MM))

    # ---- general information (light touch: identity + provenance) ----------
    g.add((GI, RDF.type, CLS["GeneralInformation"]))
    for key, pred in [("name", DCTERMS.title), ("identifier", DCTERMS.identifier),
                      ("description", DCTERMS.description), ("rights", DCTERMS.rights),
                      ("language", DCTERMS.language), ("format", DCTERMS.format)]:
        if gi.get(key):
            g.add((GI, pred, Literal(gi[key], lang="en") if key in ("name", "description")
                   else Literal(gi[key])))
    if gi.get("objective"):
        g.add((GI, P["objective"], Literal(gi["objective"], lang="en")))
    if gi.get("languageWrittenIn"):
        g.add((GI, SCHEMA.programmingLanguage, Literal(gi["languageWrittenIn"])))
    if gi.get("status"):
        u = terms.get("common", gi["status"], "generalInformation.status")
        g.add((GI, P["status"], u if u else Literal(gi["status"])))
    if gi.get("software"):
        u = terms.get("software", gi["software"], "generalInformation.software")
        if u:
            g.add((GI, FSKXO["FSKXO_0000000049"], u))
    if isinstance(gi.get("creationDate"), list) and len(gi["creationDate"]) == 3:
        y, mo, d = gi["creationDate"]
        g.add((GI, DCTERMS.created, Literal(f"{y:04d}-{mo:02d}-{d:02d}", datatype=XSD.date)))
    for person in (gi.get("author") or []):
        n = BASE["author_" + slug(person.get("familyName", "anon"))]
        g.add((GI, SCHEMA.author, n)); g.add((n, RDF.type, CLS["Contact"]))
        for k, pred in [("familyName", SCHEMA.familyName), ("givenName", SCHEMA.givenName),
                        ("email", SCHEMA.email), ("organization", SCHEMA.affiliation)]:
            if person.get(k):
                g.add((n, pred, Literal(person[k])))
    for i, ref in enumerate(gi.get("reference") or []):
        n = BASE[f"reference_{i+1}"]
        g.add((GI, P["reference"], n)); g.add((n, RDF.type, CLS["Reference"]))
        for k, pred in [("title", DCTERMS.title), ("abstract", DCTERMS.abstract)]:
            if ref.get(k):
                g.add((n, pred, Literal(ref[k], lang="en")))
        if ref.get("doi"):
            g.add((n, BIBO.doi, Literal(ref["doi"])))
        if ref.get("authorList"):
            g.add((n, P["authorList"], Literal(ref["authorList"])))
        if ref.get("journal"):
            g.add((n, P["journal"], Literal(ref["journal"])))
        if ref.get("status"):
            u = terms.get("publicationStatus", ref["status"], "reference.status")
            if u:
                g.add((n, FSKXO["FSKXO_0000000048"], u))

    # ---- model math + parameters (the core of this file) -------------------
    g.add((MM, RDF.type, CLS["ModelMath"]))
    if mm.get("fittingProcedure"):
        g.add((MM, P["fittingProcedure"], Literal(mm["fittingProcedure"], lang="en")))
    for i, eq in enumerate(mm.get("modelEquation") or []):
        n = BASE[f"modelEquation_{i+1}"]
        g.add((MM, P["modelEquation"], n)); g.add((n, RDF.type, CLS["ModelEquation"]))
        if eq.get("name"):
            g.add((n, SCHEMA.name, Literal(eq["name"], lang="en")))
        if eq.get("modelEquation"):
            g.add((n, DCTERMS.references, Literal(eq["modelEquation"])))

    for prm in (mm.get("parameter") or []):
        pid = prm.get("id")
        if not pid:
            continue
        n = BASE[f"parameter_{slug(pid)}"]
        g.add((MM, P["parameter"], n))
        g.add((n, RDF.type, CLS["Parameter"]))
        g.add((n, RDFS.label, Literal(pid)))
        g.add((n, DCTERMS.identifier, Literal(pid)))
        if prm.get("name"):
            g.add((n, SCHEMA.name, Literal(prm["name"], lang="en")))
        if prm.get("description"):
            g.add((n, DCTERMS.description, Literal(prm["description"], lang="en")))
        if prm.get("value") is not None:
            g.add((n, SCHEMA.value, Literal(str(prm["value"]).strip('"'))))

        cls_label = str(prm.get("classification", "")).capitalize()
        u = terms.get("parameterClassification", cls_label, f"parameter[{pid}].classification")
        if u:
            g.add((n, P["classification"], u))
        dt_label = str(prm.get("dataType", "")).capitalize()
        u = terms.get("parameterDataType", dt_label, f"parameter[{pid}].dataType")
        if u:
            g.add((n, P["dataType"], u))

        raw_unit = str(prm.get("unit", "") or "")
        if raw_unit:
            g.add((n, SCHEMA.unitText, Literal(raw_unit)))
            canon = UNIT_ALIASES.get(raw_unit.lower().strip(), raw_unit)
            u = terms.get("parameterUnit", canon, f"parameter[{pid}].unit")
            if u:
                g.add((n, SCHEMA.unitCode, u))
                uc = UNIT_CATEGORY.get(canon)
                if uc:
                    ucu = terms.get("parameterUnitCategory", uc, f"parameter[{pid}].unitCategory")
                    if ucu:
                        g.add((n, P["unitCategory"], ucu))

    # ---- optional: per-case published constants ----------------------------
    if lookup_rows:
        ppar = None
        for prm in (mm.get("parameter") or []):
            if str(prm.get("dataType", "")).upper() == "STRING" and \
               str(prm.get("classification", "")).upper() == "INPUT":
                ppar = BASE[f"parameter_{slug(prm['id'])}"]
                break
        for row in lookup_rows:
            name = row.get(organism_col) if organism_col else list(row.values())[0]
            if not name:
                continue
            n = BASE[f"case_{slug(name)}"]
            if ppar is not None:
                g.add((ppar, SKOS.member, n))
            g.add((n, RDF.type, SKOS.Concept))
            g.add((n, SKOS.prefLabel, Literal(name)))
            uri, pred = terms.organism(re.sub(r"\s*\(.*?\)", "", name))
            if uri is not None:
                g.add((n, pred, uri))
            else:
                g.add((n, RDFS.comment,
                       Literal("No FSKXO micro-organism term found for this case.", lang="en")))
            for col, val in row.items():
                if col == (organism_col or list(row)[0]) or val in (None, ""):
                    continue
                try:
                    float(val)
                except (TypeError, ValueError):
                    continue
                g.add((n, URIRef(base + "col/" + slug(col)), Literal(val, datatype=XSD.decimal)))
    return g


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--local_dir", required=True)
    ap.add_argument("--output")
    ap.add_argument("--base-uri", dest="base_uri")
    ap.add_argument("--lookup-csv")
    ap.add_argument("--organism-column")
    ap.add_argument("--strict", action="store_true")
    a = ap.parse_args()

    wd = Path(a.local_dir).resolve()
    meta_path = wd / "metaData.json"
    if not meta_path.exists():
        sys.exit(f"metaData.json not found in {wd}")
    meta = json.loads(meta_path.read_text(encoding="utf-8"))

    base = a.base_uri or ("https://fskx.example.org/model/"
                          + slug(meta.get("generalInformation", {}).get("name", "model")).lower()
                          + "/")
    if not base.endswith(("/", "#")):
        base += "/"

    rows = None
    if a.lookup_csv:
        p = Path(a.lookup_csv)
        if not p.is_absolute():
            p = wd / p
        if p.exists():
            with open(p, newline="", encoding="utf-8") as fh:
                rows = list(csv.DictReader(fh))
        else:
            print(f"WARNING: lookup CSV not found: {p}")

    terms = Terms(TERMS_FILE)
    g = build(meta, terms, base, rows, a.organism_column)

    out = Path(a.output) if a.output else wd / "parameters.ttl"
    out.write_bytes(g.serialize(format="turtle", encoding="utf-8"))
    print(f"Created parameter TTL: {out}  ({len(g)} triples)")

    if terms.misses:
        print(f"\n{len(terms.misses)} term(s) could not be mapped to FSKXO "
              "(kept as literals, no URI invented):")
        for m in terms.misses:
            print("   -", m)
        if a.strict:
            sys.exit("Aborting: --strict and unmapped terms present.")
    else:
        print("All controlled-vocabulary terms resolved to FSKXO URIs.")


if __name__ == "__main__":
    main()
