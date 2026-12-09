# Mapping FSKX metadata to the FSKXO ontology

`scripts/create_parameter_ttl.py` expresses the model's parameters in RDF using the
FSKXO ontology. This file documents the URIs it uses and how to extend them.

Ontology: **FSKXO 2.0.0** — `http://semanticlookup.zbmed.de/km/fskxo/`
Source of truth: `fskxo-full.owl` (individuals, classes) and the FSKXO **LinkML**
schema `fskxo.linkml.yaml` (property URIs = `slot_uri`).

Both files are published by ZB MED / BfR. They are NOT bundled with this skill
(the OWL is ~9 MB); only the compact registry `fskxo_terms.json` is.

## Namespaces

| Prefix | IRI | Note |
|---|---|---|
| `fskxo` | `http://semanticlookup.zbmed.de/km/fskxo/` | |
| `dcterms` | `http://purl.org/dc/terms/` | |
| `schema` | `http://schema.org/` | **http**, not https — FSKXO/LinkML uses http. rdflib pre-binds `schema:` to the https form, so the script rebinds it with `override=True, replace=True`, otherwise the output serialises as `schema1:`. |
| `bibo` | `http://purl.org/ontology/bibo/` | |
| `skos` | `http://www.w3.org/2004/02/skos/core#` | |
| `iao` | `http://purl.obolibrary.org/obo/IAO_` | |

## Class URIs (LinkML `class_uri`)

| Class | URI |
|---|---|
| GenericModel | `fskxo:FSKXO_0000000200` |
| Reference | `fskxo:FSKXO_0000000202` |
| Parameter | `fskxo:FSKXO_0000000214` |
| ModelEquation | `fskxo:FSKXO_0000000216` |
| GeneralInformation | `fskxo:GeneralInformation` |
| ModelMath | `fskxo:ModelMath` |
| Contact | `fskxo:Contact` |

## Parameter properties (LinkML `slot_uri`)

| Field in metaData.json | Property | Range |
|---|---|---|
| `id` | `dcterms:identifier` | literal |
| `name` | `schema:name` | literal |
| `description` | `dcterms:description` | literal |
| `classification` | `fskxo:FSKXO_0000000039` | **URI** (Input/Output/Constant) |
| `dataType` | `fskxo:FSKXO_0000000041` | **URI** |
| `unit` | `schema:unitText` | literal |
| (unit as IRI) | `schema:unitCode` | **URI** — see note below |
| `unitCategory` | `fskxo:FSKXO_0000000040` | **URI** |
| `value` | `schema:value` | literal |
| `source` | `dcterms:source` | literal/URI |
| `subject` | `dcterms:subject` | literal/URI |

**Note on `schema:unitCode`.** The LinkML `Parameter` class defines only
`schema:unitText` (a literal) and `unitCategory`; it has no slot for a unit *IRI*.
The script therefore adds `schema:unitCode` — standard schema.org — to point at the
FSKXO unit individual. This is a deliberate, documented extension. If your project
has a different convention for unit IRIs, change it in `create_parameter_ttl.py`.

## Controlled vocabularies in `fskxo_terms.json`

| Key | FSKXO parent class | Entries |
|---|---|---|
| `parameterClassification` | `FSKXO_0000017479` | Constant / Input / Output |
| `parameterDataType` | `FSKXO_0000017800` | Double, String, File, Integer, … |
| `parameterUnitCategory` | `FSKXO_0000017776` | Temperature, Time, Dimensionless Quantity, … |
| `parameterUnit` | `FSKXO_0000017483` | 304 units (`°C`, `min`, `dimensionless`, …) |
| `parameterSource` | `FSKXO_0000017818` | data-source categories |
| `software`, `publicationStatus`, `microorganism` | | 18 / 9 / 3944 |
| `common` | | Predictive model, inactivation, Curated, Journal Article, Published, FSK-Lab |

Regenerate or extend the registry from a newer OWL with rdflib: collect
`rdfs:label` for every individual typed with the parent class above and store
`{label: local_id}`.

## Matching rules the script applies

- **Units** — the metaData spelling is normalised through an alias table
  (`degC`, `°c`, `celsius` → `°C`), then looked up. Unit *category* is derived
  only for unambiguous units (temperature, time, dimensionless).
- **Micro-organisms** — abbreviated binomials common in papers
  (`L. monocytogenes`, `Staph. aureus`) are resolved by matching the species
  epithet exactly and the genus by prefix. FSKXO's `Genus - G. species` labels
  yield `skos:closeMatch`, plain binomials `skos:exactMatch`.
  A genus-only fallback (`skos:broadMatch`) is applied **only** when the genus
  abbreviation is at least `MIN_GENUS_PREFIX` (4) characters — a one-letter
  abbreviation like `E.` matches dozens of genera, and widening it would
  silently assert a wrong organism.
- **Anything unresolved** is left as a literal and reported. Never hand-edit a
  URI into the output to make the report clean; if a term is genuinely missing
  from FSKXO, say so to the user.

## Known gaps in FSKXO 2.0.0

- No logarithmic time unit (e.g. `log10 min`), which predictive-microbiology
  D-value models need — such parameters get `unitText` only.
- `Programming language` lists only specific old Python/R builds.
- No `Biological agent` individual for the Hazard `type` field.
- No properties for per-case published constants (z-value, reference
  temperature). Use a clearly-namespaced local extension and declare each
  property as `rdf:Property` with an `rdfs:comment` saying it is local.
