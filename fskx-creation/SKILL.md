---
name: fskx-creation
description: >
  Create a valid FSKX archive (.fskx file) from a scientific paper, with or without existing
  model code. If code is supplied it is harmonized; if only the paper is supplied the model is
  implemented from the paper's equations. The FSKX format is a ZIP/OMEX-based container for
  sharing food safety and risk assessment models (FSK-Lab, RAKIP, the FSKX platform). Use this
  skill whenever the user wants to create an FSKX file, package a model as FSKX, convert a paper
  (and code) into an FSKX archive, build an FSK-ML model package, or mentions creating an OMEX
  archive for a food safety model. Also trigger when the user mentions FSKX, FSK-Lab or RAKIP, or
  asks to package R or Python model code together with metadata from a publication. Trigger on
  phrases like "create FSKX", "package as fskx", "make an FSKX file", "build FSKX archive",
  "create model package", "FSKX from paper", or any combination of a scientific paper with model
  code (or without it) that needs to be packaged in a standardized exchange format.
---

# FSKX Archive Creation

Create a valid FSKX archive from a scientific paper (PDF) and, optionally, model code (R or Python).

**What "done" means.** An archive is finished when (1) it passes `validate_fskx.py`, (2) it has
been *run* with `run_fskx.py` and produced every OUTPUT parameter and a plot, and (3) the model is
a faithful implementation of the paper (Step 2b). A file that merely validates is not finished.

## Inputs and outputs

| | |
|---|---|
| **Input** | the paper (PDF) - or none if the user only has code; optional: the user's model code (`.py` / `.R`), data files, a figure the model should reproduce |
| **Output** | `<name>.fskx` + a short report to the user (Step 8) |

If no code is supplied you write the model yourself from the paper (**Mode B**); if code is
supplied you restructure it (**Mode A**). Both modes follow the same steps.

## Workflow

0. **Set up** (once): find the skill folders, create a Python environment.
1. **Read** the paper (and the code); decide language and mode.
2. **Design the model** (Step 2b rules) and **harmonize** the code.
3. **Extract metadata** → `metaData.json` with the `scientific-paper-extraction` skill.
4. **Assemble the working directory.**
5. *(optional)* `parameters.ttl` (FSKXO RDF).
6. **Build** → `preflight` → `create_fskx.py`.
7. **Verify** → `validate_fskx.py` → `run_fskx.py` (default **and** a second scenario) → look at the plot.
8. **Report** to the user: what was built, what was assumed, what could not be verified.

Stop and ask the user (do not guess) at the points marked **ASK**.

---

## Step 0: Set up

Paths: `<this-skill>` is the folder that contains this `SKILL.md` (the skill's base directory). Everything
the commands below need is inside it, **including the metadata validator and schema**: do not assume that
`scientific-paper-extraction` is a sibling folder. Claude Desktop installs every skill in its own folder, so it
can be anywhere. You never need its path: you call it through the Skill tool (Step 3).

```bash
# Use the newest of python3.13 / python3.12 / python3.11 that exists (`python3 --version`); the platform runs 3.12.
# Python 3.11 - 3.13 work, 3.10 and older do not (the pinned pymetadata needs 3.11).
python3 -m venv .venv-fskx && source .venv-fskx/bin/activate
pip install -r <this-skill>/scripts/requirements.txt
pip install -r <this-skill>/scripts/requirements-pdf.txt            # only to read PDFs
```

Install the model's own libraries (numpy, scipy, matplotlib, pandas ...) into the same
environment: `run_fskx.py` runs Python models with this interpreter. For R models you need
`Rscript` (or Docker, see Step 7).

If `pip install` fails on `python_libsbml`/`python_libsedml`, the Python version is too new or too
old for the pinned wheels: use Python 3.12 (the version the platform itself uses; conda: `conda create -n fskx python=3.12`).

## Step 1: Read the inputs

```bash
python <this-skill>/scripts/pdf_tools.py find   paper.pdf "Table 1" "Fig. 2" "Equation"
python <this-skill>/scripts/pdf_tools.py text   paper.pdf --out paper.txt
python <this-skill>/scripts/pdf_tools.py render paper.pdf --pages 4 --outdir pages   # then LOOK at pages/page_04.png
```

Read the whole paper, then look at the page images of every equation, parameter table and the
figure(s) the model could reproduce.

> **PDF text extraction is lossy.** Minus signs, Greek letters, exponents and sub/superscripts are
> often dropped or garbled (`176.77 + 394.9·aw` instead of `−176.77 + 394.9·aw`). Never copy an
> equation or a table value from the extracted text alone: read it from the rendered page image,
> and confirm the whole equation with the number check in Step 2b / Rule 1.

Decide:
- **Language.** Code given → its language. No code → **Python** unless the user asked for R.
- **Mode A** (code given: only adapt it to the FSKX rules, `references/existing-code.md`) / **Mode B** (paper only: write the model). No paper at all (code only)? Mode A; the paper-derived metadata fields become clearly marked placeholders that you report.
- **Which paper result is the model?** One model per archive. If the paper presents several
  models, **ASK** which one (or build one archive per model).
- **Which figure should the visualization reproduce?** Note the figure number and what it shows.
  If it is not obvious, or no figure matches the model output, **ASK**. If the user cannot be
  asked (unattended run), choose the best-matching figure, and say so prominently in the report.

Read `references/language-config.md` for the language conventions.

## Step 2: Harmonize / write the model code

### Step 2b: Design rules (read before writing any code)

These rules decide whether the archive is a faithful implementation or a plausible-looking
imitation. They matter more than any formatting detail.

**Rule 1 - Stay as close to the paper as possible.** Implement exactly the equations the paper
defines, with the paper's symbols and units. Do not add derived quantities the paper does not
describe and do not silently "improve" a relationship. Cite the equation number in a comment next
to the line that implements it.

*Number check (mandatory).* Before packaging, reproduce at least one number printed in the paper
by running your code: a worked example in the text, a row of a results table, a value read off the
discussion ("12.3 min are needed for a 4-log reduction"). Write the check down (inputs, paper's
value, your value). If the numbers differ:
1. re-read the equation from the page image (dropped minus signs, `10^x` vs `e^x`, ln vs log10, per-hour vs per-minute);
2. check units and the table column (mean vs upper 95 % limit, similar-looking columns);
3. consider that the paper *prints rounded coefficients* (e.g. `0.00007` for a coefficient multiplied by 302500): a residual deviation of a few percent that no sign/unit error explains is the paper's own rounding.
Never tune a coefficient until a number fits. If a deviation remains after 1-3, keep the paper's
values, and report the deviation (numbers included) in the README and to the user.

**Rule 2 - Only genuinely user-settable values may be INPUT.** Apply this test to every value:
*if a user changed it, would the archive still represent the published model?*

- **No → not an INPUT.** Fitted coefficients, z-values, reference temperatures, calibrated rate
  constants, published table values *are* the model: they are **CONSTANT** (single published
  value) or come from a bundled table (below). Exposing them as INPUT lets a user produce numbers
  the paper does not support while the metadata still cites the paper.
- **Yes → INPUT.** Scenario conditions the model is built to be evaluated at (temperature, time,
  dose, concentration, pH, aw), the choice of which published case to use, and switches the paper
  itself offers (mean vs. 95 % upper prediction level).

Keep the INPUT set as small as the science allows. Three meaningful inputs beat eight that
invite nonsense. Inputs should default to a scenario that the paper itself discusses, and the
valid range stated in the paper goes into the parameter description (and is enforced, below).

*When the published parameters differ per case* (organism, product, strain), do not flatten them
into editable scalars:
1. reproduce the paper's table verbatim as a bundled CSV and declare its filename as a **CONSTANT** of dataType `FILE` (value `"\"table1.csv\""`);
2. expose the case selector (e.g. organism name) as a **STRING INPUT**; list the permitted values in its description;
3. look the values up in the model script and expose them as **OUTPUT** parameters, so the user sees which constants were applied but cannot edit them;
4. reject an unknown selector with a clear error that lists the valid options.

*Validity range.* Most predictive models are valid only inside the experimental range. Check
INPUT values against it and either raise a clear error or print/return a warning - say which in
the README. Do not extrapolate silently.

**Rule 3 - The visualization must resemble a figure from the paper.** A bare single-line plot is
not acceptable when the paper contains a figure the model can reproduce.
- Reproduce **that** figure: same axes, ranges, family of curves, units. If several cases are drawn, draw the whole published family and highlight the selected case.
- **Every INPUT parameter must be visible in the plot**, together with the looked-up constants and key outputs: the scenario must be reconstructable from the image alone. Put this text box **outside the axes** (right margin, `fig.subplots_adjust(right=0.74)` + `fig.text(0.76, 0.5, ...)`; see `references/code-harmonization.md`): a box inside the axes almost always hides curves, contour labels or the marked point.
- Mark the user's point on the curve/surface and annotate the resulting value. Keep the marked point inside the axes: widen the axis range when the input lies on or beyond the edge (e.g. `max(15, 1.1 * storage_time)`).
- Extend an axis beyond the paper's range only if the input is outside it; keep the published range as default.
- The model must work when `visualization` is run **after** the model in the same namespace: it uses the injected INPUT variables and the model's results directly.

### Script rules (what the platform does with your code)

The platform builds **one script**: `INPUT/CONSTANT assignments` (from `sim.sedml`) → model
script → visualization script, runs it in the archive's root folder with no display and no
keyboard, then reads the OUTPUT variables from the final namespace and saves the figure.
Therefore:

- **Never assign INPUT/CONSTANT variables in the model or visualization script** (not even as "defaults"). They arrive injected. Document them in a comment block at the top of the model script.
- **No `if __name__ == "__main__":`** in Python (the platform refuses the archive). No `argparse`, `input()`, `sys.argv`, `plt.show()` in the model script.
- **Every OUTPUT parameter must be a variable that exists after the scripts have run** (top level, or created at top level by calling a function). Name the variable exactly like the `id`.
- Plotting only in the visualization script. **Python: matplotlib; leave the figure open - no `plt.show()`, no `savefig`, no `plt.close()`.** The platform saves the open figure as `plot.png` *after* your script; if you call `savefig('plot.png')` and `plt.close()` yourself, it overwrites your plot with a blank one. **R:** draw to the default device (base graphics, or `print(p)` for ggplot2); do not open `png()`/`pdf()` yourself.
- Data files by bare filename (the working directory is the archive root); never absolute paths, never downloads.
- Set random seeds when the model is stochastic and document the seed (a CONSTANT).
- Python scripts run as a single concatenated file: do not rely on `__file__`, relative imports or module-level `return`.
- Parameter `id`s: letters, digits, `_`; valid variable names; unique.

Read `references/code-harmonization.md` for the concrete before/after patterns (functions, classes,
loops, R `source()`, tables) and the per-case-table pattern.

**Mode A (the user has working code): change as little as possible.** The user's numerics are the
deliverable; you only adapt the *packaging contract* around them. Follow
`references/existing-code.md`: `scripts/scan_code.py` lists parameter candidates and violations, you
make only the listed edits (parameter literals out, `__main__`/argparse/`input` out, plotting into the
visualization script, results as top-level variables), and `scripts/compare_original.py` **proves** the
archive computes the same OUTPUT values as the original code. Do not re-implement, rename or "fix" the
model; report anything in the code that disagrees with the paper instead of changing it. Rule 2 still
decides INPUT vs CONSTANT (ask when unclear); Rule 3 (paper figure) is not imposed on the user's own
plotting code.
**Mode B:** write `model.py` / `model.r` and `visualization.py` / `visualization.r` from the
paper following the rules above (Rules 1-3 apply in full).

## Step 3: Extract metadata from the paper

**Use the `scientific-paper-extraction` skill** (Skill tool: `scientific-paper-extraction`, or its
installed qualified name, e.g. `<plugin>:scientific-paper-extraction`). If it is not listed, look for its folder
(`find ~ -type d -name scientific-paper-extraction -path '*skills*' 2>/dev/null`) and read its `SKILL.md`; if it
is not installed at all, tell the user to install both skills from the platform's Skills page and stop.
Do not write `metaData.json` from memory: the schema has many non-obvious requirements (`value` must be a
string, `creationDate` a `[y, m, d]` array, units mandatory, ...) that the skill documents and validates.

Give it the parameter list you derived in Step 2 (id, classification, unit, dataType, value). The
metadata must say the same as the code:

- every variable the scripts expect from the platform is an INPUT/CONSTANT with a `value`;
- every result is an OUTPUT; there must be **at least one OUTPUT** (the platform rejects archives without);
- INPUT/CONSTANT of dataType `STRING`/`FILE` have double-escaped values: `"value": "\"table1.csv\""`;
- `generalInformation.languageWrittenIn` starts with `Python`, `R` or `Octave` (e.g. `Python 3.12`, `R 4.4`);
- `modelEquation` contains the equation(s) as printed in the paper with their numbers.

Validate (works with one or two arguments; checks the schema the platform enforces plus FSKX rules):

```bash
python <this-skill>/scripts/validate_metadata.py metaData.json
```

## Step 4: Assemble the working directory

One folder, files in its root:

| File | Required | Purpose |
|---|---|---|
| `metaData.json` | yes | Step 3 |
| `model.py` / `model.r` | yes | model script (name in `fskx_config.json`) |
| `visualization.py` / `visualization.r` | strongly | plot script |
| `fskx_config.json` | strongly | `{"mainScript": ..., "visualizationScript": ..., "readme": "README.txt", "paper": "paper.pdf"}` |
| `packages.json` | strongly | every non-standard library the scripts import, with the **exact full version you tested with** (or an empty `"Version": ""`) - **never a guessed pin** such as `1.11`: the platform installs them as written, a pin without a wheel for its Python 3.12 makes the whole install fail and the model dies with "No module named numpy". Generate it: `python <this-skill>/scripts/packages_json.py --local_dir <working_dir>` (uses the versions of your Python 3.12 test environment; `--unpinned` leaves versions empty) |
| `README.txt` | strongly | real description: model, inputs with defaults and valid ranges, outputs, validity range, the number check, deviations from the paper, citation |
| data files, `paper.pdf` | as needed | CSV tables the model reads; the paper (if the licence allows) |

Templates: `references/fskx-file-templates.md`. R script names: `model.R` is renamed `model.r`
automatically (and `fskx_config.json` updated). Never create `manifest.xml`, `sim.sedml`,
`model.sbml`, `metadata.rdf`, `workspace.RData`: they are generated and overwritten.

## Step 5: (optional) parameters.ttl

Writes an RDF/Turtle description of the parameters mapped onto the FSKXO ontology. **The FSKX platform does not read it today;** create it only when the user asks for it.

```bash
pip install rdflib
python <this-skill>/scripts/create_parameter_ttl.py --local_dir <working_dir> \
    [--lookup-csv table1.csv --organism-column organism] [--strict]
```

It never invents a URI: unresolved units/organisms stay literals and are listed - pass that list on
to the user. See `references/fskxo-mapping.md`.

## Step 6: Build the archive

```bash
python <this-skill>/scripts/preflight.py   --local_dir <working_dir>       # check + safe repairs
python <this-skill>/scripts/create_fskx.py --local_dir <working_dir> --output <name>.fskx
```

`create_fskx.py` runs the preflight itself and stops on errors. Typical messages:

| Message | Meaning / fix |
|---|---|
| `... assigns INPUT/CONSTANT parameter(s) [...] at top level` | delete the assignment from the script (value comes from `metaData.json`) |
| `contains if __name__ == "__main__"` | remove the guard, dedent its body |
| `no OUTPUT parameter` | declare the results as OUTPUT parameters in `metaData.json` |
| `parameter X has no value` | add `value` (string) to the INPUT/CONSTANT |
| `names the file ... not in the working directory` | add the data file or fix the name |
| `schema: ...` | fix `metaData.json` as stated (see the `scientific-paper-extraction` skill) |
| FIXED lines | mechanical repairs (upper-case classification, `INT`→`INTEGER`, numeric value→string, quoting) - read them |

## Step 7: Verify

```bash
python <this-skill>/scripts/validate_fskx.py <name>.fskx          # structure + platform rules V1-V18
python <this-skill>/scripts/run_fskx.py      <name>.fskx --keep run_default
python <this-skill>/scripts/run_fskx.py      <name>.fskx --set 'temp=12' --keep run_second   # a different scenario
```

- `validate_fskx.py` must end with *All validation checks PASSED*. Read the warnings too.
- `run_fskx.py` must end with `RESULT: OK`, list every OUTPUT with a plausible value, and say `plot produced: yes`. **Open `run_default/run/plot.png` and look at it:** does it resemble the paper's figure? Are all INPUTs visible? Are axes/units right? Fix and rebuild until it does.
- Run a **second scenario** (`--set name=value`, quoting as in sim.sedml: a string needs its quotes) and an **invalid** one (outside the validity range / unknown case) to confirm the error is clear.
- Compare a result with the paper once more (Rule 1 number check) using the *built archive*, not your development script. **Mode A:** `compare_original.py` (all OUTPUT = MATCH) instead.
- R models: `Rscript` must be installed, or `--r-docker rocker/r-ver:4.5`.

Do not ship an archive that failed any of these; if something cannot be verified (no R, no
display), say so in the report.

## Step 8: Report to the user

Short, factual: the archive path; mode and language (Mode A: the list of edits you made to the user's code and the `compare_original.py` result); which model/figure of the paper; the INPUT
set and why other values are CONSTANT; the number check (paper value vs. yours); every deviation,
assumption and unresolved item (units not in FSKXO, ambiguous figure, rounded coefficients,
extrapolation limits); the validation and run results; what was *not* verified. Do not claim
more than was checked.

## Handling data files

- Place data files in the working directory root; they are packed automatically with the right media type.
- Reference them by bare filename; if a parameter holds the filename, declare it `FILE` (or `STRING`) with an escaped value: `"value": "\"data.csv\""`. In `sim.sedml` this appears as `&quot;data.csv&quot;`; the platform hands the script the string `data.csv`.
- Do not bundle large or restricted data; do not bundle the paper if its licence forbids redistribution.

## Quality checklist

- [ ] Equations, symbols, units follow the paper; equation numbers cited (Mode A: discrepancies *reported*, not changed)
- [ ] **Number check** from the paper reproduced (or deviation explained with numbers); **Mode A: `compare_original.py` = all MATCH**
- [ ] No fitted/published constant is an INPUT; per-case tables are bundled CSV + selector + OUTPUTs
- [ ] Validity range stated and enforced; invalid selector gives a clear error
- [ ] No INPUT/CONSTANT assigned in any script; no `__main__` guard; no `input()`/`plt.show()` in the model
- [ ] ≥ 1 OUTPUT parameter; every OUTPUT variable exists after the run
- [ ] Visualization reproduces an identifiable paper figure (or the user chose); all INPUTs visible; user's point marked
- [ ] `metaData.json` validated (Step 3), `languageWrittenIn` matches `packages.json`
- [ ] `packages.json` lists every non-standard import
- [ ] `README.txt` written for this model (not the boilerplate)
- [ ] `validate_fskx.py` all PASS; `run_fskx.py` RESULT OK (default + second scenario); plot viewed
- [ ] Report written (Step 8)

## Key resources

- `scripts/preflight.py` - check/repair a working directory
- `scripts/create_fskx.py` - build the archive (runs the preflight)
- `scripts/validate_fskx.py` - archive validator V1-V18 (includes the platform's own rules)
- `scripts/run_fskx.py` - headless run like the platform; `--set` for scenarios
- `scripts/scan_code.py`, `scripts/compare_original.py` - Mode A: scan existing code, prove the harmonized archive equals the original
- `scripts/packages_json.py` - write `packages.json` from the real imports and tested versions
- `scripts/pdf_tools.py` - read paper text / render figure pages
- `scripts/create_parameter_ttl.py` - optional FSKXO Turtle file
- `references/existing-code.md` (Mode A), `language-config.md`, `fskx-file-templates.md`, `code-harmonization.md`, `fskxo-mapping.md`, `fskxo_terms.json`
- Sibling skill `scientific-paper-extraction` - `metaData.json`
