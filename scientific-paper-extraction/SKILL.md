---
name: scientific-paper-extraction
description: Extract structured metadata from scientific papers (especially food safety, microbiology, and predictive modeling papers) and map it to the Generic Model Metadata Schema (FSK-ML 1.04), producing a metaData.json that the FSKX platform accepts. Use this skill when the user asks to extract information from a paper, create metadata from a research article, convert paper content to structured format, or fill out the Generic Model Metadata Schema from a scientific publication (PDF or text). Also used by the fskx-creation skill (step 3) to produce the metaData.json of an FSKX archive.
---

# Scientific Paper to Metadata Extraction

Extract information from a scientific paper into a `metaData.json` that follows the Generic Model
Metadata Schema (FSK-ML 1.04) **and** passes the validation of the FSKX platform.

Needs: `pip install jsonschema`. Paths: `<this-skill>` = the folder containing this `SKILL.md`.

## Hard rules (the schema and the platform enforce these)

| Rule | Correct | Wrong |
|---|---|---|
| `classification` | `"INPUT"`, `"OUTPUT"`, `"CONSTANT"` - **upper case only** | `"input"` |
| `dataType` | `INTEGER` `DOUBLE` `NUMBER` `DATE` `FILE` `BOOLEAN` `VECTOROFNUMBERS` `VECTOROFSTRINGS` `MATRIXOFNUMBERS` `MATRIXOFSTRINGS` `OBJECT` `STRING` | `INT`, `FLOAT`, `NUMERIC` |
| `value` | always a **string**: `"25.0"`, `"[1, 2, 3]"`, `"TRUE"` | `25.0`, `[1, 2, 3]`, `true` |
| STRING / FILE `value` (INPUT, CONSTANT) | **double-escaped**: `"\"Listeria\""`, `"\"data.csv\""` | `"Listeria"` |
| `value` | mandatory for every INPUT and CONSTANT; OUTPUT has none | INPUT without value |
| `unit` | on every parameter; `"[]"` if dimensionless | missing |
| parameter `id` | unique, a valid variable name (letters, digits, `_`), identical to the variable in the code | `"mu max"` |
| dates (`creationDate`, ...) | array `[2025, 11, 10]`; `modificationDate` an array of such arrays | `"2025-11-10"` |
| OUTPUT | **at least one** OUTPUT parameter (platform refuses models without) | none |
| first `creator` | has `email`: the address of the person you build this for (Step 4) | missing, or a placeholder |
| first `author` | has `email` if the paper or the user gives one; otherwise **no `email` property** | `"email": "Not stated in the publication"`, `"email": ""`, a guessed address |
| `languageWrittenIn` | starts with `Python`, `R` or `Octave`: `"Python 3.12"`, `"R 4.4"` | missing |
| root | `"modelType": "genericModel"` | - |
| quality measures | key names `sse mse rmse rsquared aic bic` | `r2` |

Required objects (relaxed schema): `generalInformation` {`name`, `identifier`, `creationDate`,
`rights`, `reference`}; every `scope.product` {`name`, `unit`}; every `hazard` {`name`};
`dataBackground.study` {`title`}; `modelMath.parameter[]` {`id`, `classification`, `name`, `unit`,
`dataType`}; every `modelEquation[]` {`name`, `modelEquation`}.

## Workflow

### Step 1: Read first (required - not optional background)
Do this before you extract anything; the result is judged against these files.
1. **Read `references/field-mapping-guide.md` completely** (where each field lives in a paper).
2. **Open `references/example-metadata-full.json`** (complete) or `example-metadata.json` (compact) and use it as the template - both are validated.
3. Do not read the 100 KB schema top to bottom: consult `references/genericModelMetadataSchema_104_relaxed.json` only for the object you are filling (search for its name) when a field is unclear.
4. When you were called by `fskx-creation`, tell it in your answer that 1 and 2 were done (its report lists it).

### Step 2: Read the paper
Read all of it, including tables, equations and figure captions. **PDF text extraction loses minus
signs, Greek letters and exponents** - read equations and table values from the rendered page image
(`python <this-skill>/scripts/pdf_tools.py render paper.pdf --pages 4`), not only from text.

### Step 3: Extract, in this order
1. **modelMath** - the model equation(s) *with the paper's equation numbers*; **all parameters**: id, classification, name, unit, dataType, description, value; quality measures (R², RMSE, validation statistics); fitting procedure.
2. **generalInformation** - name, identifier (DOI), authors (name, email, affiliation), creator, creationDate, rights/licence, languageWrittenIn, software, modelCategory, status, `reference` (the paper's own citation), **description** (what the model does), **objective** (study aim).
3. **scope** - product(s), hazard(s), population group, spatial/temporal information.
4. **dataBackground** - study (title!), samples, laboratory, assay as far as the paper reports them.

Classification of parameters (when called from `fskx-creation`, use the list you were given):
- **INPUT** - a scenario condition a user may change *and the published model still stays valid* (temperature, time, dose, aw, a case selector, a mean-vs-upper-limit switch). Put the valid range and the default's origin in the description.
- **CONSTANT** - a fitted/published value that is part of the model (coefficients, z-values, reference temperatures, a file name of a bundled table). Never INPUT.
- **OUTPUT** - everything the model computes and reports (and constants looked up for a selected case).

### Step 4: Missing information
- Optional fields: leave them out. Never invent authors, emails, DOIs, licences, dates or values.
- Required fields the paper does not provide: write a clearly marked placeholder (`"Not stated in the publication"`), and list it in your answer so the user can fix it. **Never in an `email` field**: a text that is no address makes the whole model INVALID on the platform.
- **Author e-mail**: look at the first page, its footnotes and the correspondence line. Copy only an address that is printed there for that person (or that the user gives you). For the first author none found = omit `email` and say so in your answer (the platform then shows a warning, the model stays valid). Do not construct an address from a name and an institute.
- **Creator** = the person you are building this for (they are responsible for the FSKX file), not a paper author. Take their e-mail, in this order: (1) an address they gave in this conversation; (2) the user's e-mail if your environment states it; (3) otherwise **ask**. Do not take an address from anywhere else (git configuration, files on the computer, code headers, earlier models). The same for the name: ask if you do not know it. In your answer, name the address you used and where it came from, so the user can change it before sharing the file. If there is nobody to ask, leave `email` out and say clearly that the platform will reject the model until it is added.
- Uncertain readings (a blurred table value, an ambiguous column): choose the most likely, mention it in the parameter `description` and in your answer.
- Several models in one paper: one `metaData.json` per model, or - if the user wants one file - separate parameters with descriptive ids; ask.

### Step 5: Validate

```bash
python <this-skill>/scripts/validate_metadata.py metaData.json            # schema the platform enforces + FSKX rules
python <this-skill>/scripts/validate_metadata.py metaData.json --strict   # warnings fail too (unknown keys, missing descriptions)
```

Fix every error. Fix the warnings unless there is a reason not to. (The call with an explicit
schema `validate_metadata.py <schema.json> metaData.json` also works.) `genericModelMetadataSchema_104.json`
is the stricter upstream schema; the platform uses the `_relaxed` one.

## Output

One JSON file `metaData.json` with the keys `modelType`, `generalInformation`, `scope`,
`dataBackground`, `modelMath`. Give the user: the file, the list of placeholders / uncertain values,
and the validation result.

## Quality checklist

- [ ] `validate_metadata.py` says VALID (`--strict` preferably without warnings)
- [ ] Every parameter has id, classification, name, unit, dataType, description; INPUT/CONSTANT have a string value; STRING/FILE values double-escaped
- [ ] ≥ 1 OUTPUT parameter; ids identical to the variables in the model code
- [ ] Equations transcribed with their equation numbers; values checked against the page image
- [ ] `description` and `objective` written; `reference` filled from the paper itself
- [ ] Creator e-mail is the user's (source named in the answer); first-author e-mail from the paper or the user, otherwise omitted and reported; no placeholder in any `email`; dates as arrays
- [ ] Nothing invented; uncertain items reported

## Key resources

- `references/field-mapping-guide.md` - where to find each field
- `references/example-metadata-full.json`, `example-metadata.json` - validated templates
- `references/genericModelMetadataSchema_104_relaxed.json` - schema enforced by the platform; `..._104.json` upstream original
- `scripts/validate_metadata.py` - validator (schema + FSKX rules)
- `scripts/pdf_tools.py` - read the paper, render page images (needs `pip install pymupdf pypdf`)

## Tips

1. Start with the tables: results tables hold most parameter values; the equation is in Methods/Results.
2. Check the supplementary material for parameters.
3. The corresponding author usually gives the e-mail address.
4. Use the paper's own suggested citation for `reference`.
