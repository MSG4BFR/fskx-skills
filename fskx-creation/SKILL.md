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

0. **Read first** (the table below) and **set up** (once): create a Python environment.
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

## Step 0a: Read first - before any code

This file is the workflow; the details that make an archive valid are in the reference files. **Open and read
the files marked "always" completely now**, and the others at the step named (not "when stuck": the validators
check the output, they cannot tell whether you followed the guidance). Skimming file names does not count.

| File (in `<this-skill>/references/`) | Read | What it decides |
|---|---|---|
| `language-config.md` | **always**, now | language conventions, `x-py` vs `x-python`, package version rules |
| `code-harmonization.md` | **always**, before Step 2 | how to split model and visualization code; the recipes for the scenario box and for **several figures** (Rule 3) |
| `existing-code.md` | **Mode A** (the user gave code), before touching it | the minimal-edit procedure and the equivalence proof |
| `fskx-file-templates.md` | before Step 4 | the files of the archive and `fskx_config.json` |
| `fskxo-mapping.md` | only if you do Step 5 (`parameters.ttl`) | FSKXO terms |
| the `scientific-paper-extraction` skill (`SKILL.md`, and the files it tells you to read) | at Step 3 | `metaData.json` rules |

At the end, the report (Step 8) contains a **step ledger**: for every step and every file above, *done*,
*skipped* or *deviated*, with the reason. Do not write "followed the skill" unless the ledger shows it.

## Step 0: Set up

Paths: `<this-skill>` is the folder that contains this `SKILL.md` (the skill's base directory). Everything
the commands below need is inside it, **including the metadata validator and schema**. In a Claude Desktop
plugin that contains both skills they sit side by side under `skills/`; installed on their own they can be
anywhere, so never rely on a sibling path: you call `scientific-paper-extraction` through the Skill tool (Step 3).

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
- **Which figures can the visualization reproduce?** Make a **figure inventory** of the paper: every figure
  (and every panel a, b, ...) with its number, what it shows, and one of **reproduce** (the model equations
  and the numbers printed in the paper's tables/captions are enough), **partly** (e.g. the model curves yes,
  the experimental data points are not published) or **cannot** (photo, scheme, other model, raw data not in
  the paper). Rule 3 reproduces *all* of the first two kinds. Only the choice of the **main** figure (the one
  that shows the user's scenario, drawn last) may need a question: if no figure matches the model output,
  **ASK**; in an unattended run choose the best match and say so prominently in the report.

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

**Rule 3 - The visualization reproduces the paper's figures: as many as the model can draw, not just one.**
A paper usually has several figures that the model and the numbers printed in the paper can reproduce, and the
user gets all of them from one run. A bare single-line plot is not acceptable, and neither is one figure when
the inventory (Step 1) lists more reproducible ones.
- **One figure per paper figure**, drawn as the paper draws it: same axes, ranges, curve family, units, the paper's figure number in the title. The panels (a), (b) of one figure are subplots of one figure, **both** drawn (not switched by an INPUT). Where the paper's axis label contradicts its own numbers, follow the numbers and report the deviation.
- **Partly reproducible** figures: draw what the model gives (e.g. the regression lines), write on the figure that the paper's data points are not published and are not shown. **Never invent data points.** A figure that shows the paper's worked example with fixed numbers (from a caption or the text) is drawn with those numbers and labelled "paper's example, independent of the inputs".
- **Cannot** be reproduced (photo, scheme, other model, raw data not in the paper): no plot; list it with the reason in the report.
- **Save every figure to its own image file** with the *Figure method*: `fig.savefig("fig02_salmonella_regression.png", dpi=150, bbox_inches="tight")`. Name = `fig<NN>_<slug>.png`, two digits so the files sort in paper order, bare file name (working directory). Use `fig.savefig`, **not** `plt.savefig`: the platform deletes `plt.savefig(...)` lines (text match). The FSKX Execution Tool shows **every** image file a run writes (png, svg, pdf, jpg ... in any folder) and every matplotlib figure, up to 64.
- **The main figure is drawn last and left open.** The platform's single-plot capture saves the *current* figure as `plot.png` after your script. Draw the figure that shows the scenario best (the user's point marked) last; close the others with `plt.close(fig)` of that figure - **never** a bare `plt.close()` or `plt.close('all')` (they make `plot.png` blank).
- **Scenario box on every figure that depends on INPUTs**: all INPUT values, the looked-up constants and the key outputs, **outside the axes** (right margin, `fig.subplots_adjust(right=0.74)` + `fig.text(0.76, 0.5, ...)`; recipe in `references/code-harmonization.md`): a box inside the axes hides curves, labels or the marked point. Figures that do not depend on the inputs carry no box. Mark the user's point and annotate the resulting value where the figure has a place for it; keep it inside the axes (widen the axis when the input lies on or beyond the edge, e.g. `max(15, 1.1 * storage_time)`).
- Keep the published axis ranges as default; extend them only if the input is outside.
- **Size of the job:** the whole visualization script should run in well under a minute. Up to about a dozen figures is fine; if the paper has many more, reproduce the ones that carry the model and name the others in the report.
- The model must work when the visualization is run **after** the model in the same namespace: it uses the injected INPUT variables and the model's results directly.

### Script rules (what the platform does with your code)

The platform builds **one script**: `INPUT/CONSTANT assignments` (from `sim.sedml`) → model
script → visualization script, runs it in the archive's root folder with no display and no
keyboard, then reads the OUTPUT variables from the final namespace and saves the figure.
Therefore:

- **Never assign INPUT/CONSTANT variables in the model or visualization script** (not even as "defaults"). They arrive injected. Document them in a comment block at the top of the model script.
- **No `if __name__ == "__main__":`** in Python (the platform refuses the archive). No `argparse`, `input()`, `sys.argv`, `plt.show()` in the model script.
- **Every OUTPUT parameter must be a variable that exists after the scripts have run** (top level, or created at top level by calling a function). Name the variable exactly like the `id`.
- Plotting only in the visualization script (Rule 3). **Python: matplotlib, one `Figure` per paper figure, each saved with `fig.savefig("figNN_name.png")`; the main figure last and left open.** No `plt.show()`; no `plt.savefig(...)` (the platform deletes those lines; `fig.savefig` is safe); no bare `plt.close()` / `plt.close('all')` and no `savefig("plot.png")` (the platform saves the open figure as `plot.png` *after* your script, a closed figure gives a blank one). `plt.close(fig)` of an earlier figure is fine. **R:** draw to the default device (base graphics, or `print(p)` for each ggplot2 plot): every new page is one more figure (the Execution Tool saves each page as its own `plot_NNN.png`); the platform's single `plot.png` is the **last** page, so draw the main figure last. Do not open `png()`/`pdf()`/`ggsave()` yourself unless a figure needs it: the platform wraps only scripts without a device call, so with one it writes **no** `plot.png` (your own files still exist and the Execution Tool shows them).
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
decides INPUT vs CONSTANT (ask when unclear). Rule 3 (reproduce the paper's figures) is not imposed on the
user's own plotting code, but **every figure their code draws is kept** (see `references/existing-code.md`) and
you offer to add the paper's other reproducible figures afterwards.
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
- **E-mail addresses** (the extraction skill, Step 4, has the rule): the **creator** is the user you build the
  file for - use the address they gave or your environment states, otherwise **ASK**; never take one from
  elsewhere (git configuration, files on the computer). The **first author**'s `email` only if the paper or the user gives it;
  otherwise leave the property out (the platform shows a warning). Never a placeholder or a guessed address.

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
- `run_fskx.py` must end with `RESULT: OK`, list every OUTPUT with a plausible value, and list the figures: `plot.png` (what the platform shows = the main figure) **and** one image file per paper figure. **Open every image in `run_default/run/` and look at it:** does it resemble its paper figure? Are all INPUTs visible where they matter? Are axes/units right? Is any image blank or a duplicate of another? Does the number of images match your figure inventory? Fix and rebuild until it does.
- Run a **second scenario** (`--set name=value`, quoting as in sim.sedml: a string needs its quotes) and an **invalid** one (outside the validity range / unknown case) to confirm the error is clear.
- Compare a result with the paper once more (Rule 1 number check) using the *built archive*, not your development script. **Mode A:** `compare_original.py` (all OUTPUT = MATCH) instead.
- R models: `Rscript` must be installed, or `--r-docker rocker/r-ver:4.5`.

Do not ship an archive that failed any of these; if something cannot be verified (no R, no
display), say so in the report.

## Step 8: Report to the user

**Step ledger first** (a table the user can read in ten seconds): one row per Step 0a-8 and per reference file of the table in Step 0a, with *done* / *skipped* / *deviated* and the reason, e.g. `fskxo-mapping.md | skipped | no parameters.ttl requested`. A step you did not do is listed as skipped, never silently left out.

Then, short and factual: the archive path; mode and language (Mode A: the list of edits you made to the user's code and the `compare_original.py` result); which model/figure of the paper; the INPUT
set and why other values are CONSTANT; the figure inventory (which paper figures are reproduced, which only partly or not at all, and why; which one is the main figure and why); the number check (paper value vs. yours); every deviation,
assumption and unresolved item (the creator e-mail used and where it came from, a missing first-author e-mail, units not in FSKXO, ambiguous figure, rounded coefficients,
extrapolation limits); the validation and run results; what was *not* verified. Do not claim
more than was checked.

## Handling data files

- Place data files in the working directory root; they are packed automatically with the right media type.
- Reference them by bare filename; if a parameter holds the filename, declare it `FILE` (or `STRING`) with an escaped value: `"value": "\"data.csv\""`. In `sim.sedml` this appears as `&quot;data.csv&quot;`; the platform hands the script the string `data.csv`.
- Do not bundle large or restricted data; do not bundle the paper if its licence forbids redistribution.

## Quality checklist

- [ ] **Read-first table (Step 0a) done** - the "always" files were opened and read; the **step ledger** is in the report
- [ ] Equations, symbols, units follow the paper; equation numbers cited (Mode A: discrepancies *reported*, not changed)
- [ ] **Number check** from the paper reproduced (or deviation explained with numbers); **Mode A: `compare_original.py` = all MATCH**
- [ ] No fitted/published constant is an INPUT; per-case tables are bundled CSV + selector + OUTPUTs
- [ ] Validity range stated and enforced; invalid selector gives a clear error
- [ ] No INPUT/CONSTANT assigned in any script; no `__main__` guard; no `input()`/`plt.show()` in the model
- [ ] ≥ 1 OUTPUT parameter; every OUTPUT variable exists after the run
- [ ] **Figure inventory** made; every reproducible figure (and panel) is drawn, each saved as `figNN_*.png` with `fig.savefig`; main figure last and open; partly/not reproducible ones named in the report; no invented data
- [ ] Figures that depend on INPUTs show them (box outside the axes) and mark the user's point
- [ ] `metaData.json` validated (Step 3), `languageWrittenIn` matches `packages.json`
- [ ] Creator = the user, with their e-mail (asked if unknown) and the source named in the report; no placeholder in any `email`; missing first-author e-mail reported
- [ ] `packages.json` lists every non-standard import
- [ ] `README.txt` written for this model (not the boilerplate)
- [ ] `validate_fskx.py` all PASS; `run_fskx.py` RESULT OK (default + second scenario); every image viewed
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
