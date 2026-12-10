# Changes

## 2026-12-10 - license

Eclipse Public License 2.0 (`LICENSE`); `tools/build_dist.py` adds it to every skill folder of the packages.

## 2026-12-10 - e-mail addresses: author optional, creator is the user

A paper often states no e-mail address. The skill wrote `"Not stated in the publication"` into `email`; its own
validator did not check formats and passed it, the platform answered INVALID.
- The first **author** no longer needs an `email` (relaxed schema, same change as on the platform). Unknown = the
  property is left out; the validators warn. `preflight` removes an author "address" without `@`.
- The **creator** is the user: their address from the conversation or the environment, else Claude asks.
  It stays required.
- `validate_metadata.py` and `preflight` check formats like the platform does.

## 2026-12-10 - one plugin for Claude Desktop, reading cannot be skipped silently

Claude Desktop installs every uploaded `.skill` as its **own plugin** and a skill cannot see a skill of another
plugin. The skills that call each other must be in the same plugin.
- `tools/build_dist.py` also builds `fskx-creation-plugin.plugin` (zip: `.claude-plugin/plugin.json`, `README.md`,
  `skills/<every skill>/`), listed in `index.json` as `plugin` (name, file, version, skills, size, sha256). CI puts it
  into the release `latest`. Desktop users install this one file; claude.ai users still upload the `.skill` files.
- Claude Desktop reported that it had not read the reference files (the validators passed, so it felt done). Now:
  **Step 0a "Read first"** table in `fskx-creation` (which file, when, what it decides; the two files that matter for
  every run are marked *always*), a **step ledger** (done / skipped / deviated, with reason) at the top of the report,
  a checklist item, and the extraction skill's Step 1 is "Read first (required)" instead of "Orient". Tests fail when a
  reference file is missing from the table. Not done on purpose: a "read receipt" check in the preflight (it proves
  nothing and is easy to fake; the ledger is more honest, and the preflight already checks the conventions mechanically).
- README: prompt wording for runs where fidelity matters.

## 2026-12-10 - several figures per model

Found with the van Asselt paper: the skill reproduced one figure although the paper has five the model can draw
(Figs. 1, 2, 3, 4, 6). The "one plot per model" rule was a remnant of FSK-Lab; the FSKX Execution Tool shows every
image file a run writes and every matplotlib figure (checked: Python `fig.savefig` files, R pages on the default
device, an R `png()` device).
- Rule 3 now: make a **figure inventory** of the paper and reproduce every figure/panel the model and the paper's
  numbers can draw, partly reproducible ones as far as honest (no invented data points), each saved as
  `figNN_<slug>.png` with the **Figure method** `fig.savefig`; the main figure is drawn **last and left open**.
  The platform's validator still keeps one `plot.png` (the open figure at the end), deletes `plt.savefig(...)` lines
  with other names (text match; `fig.savefig` survives) and uploads only `plot.*`: so `plt.close(fig)` of earlier
  figures is fine, a bare `plt.close()` / `plt.close('all')` is an error (blank `plot.png`).
- `preflight.py`: new checks (`plt.close()` / `'all'`, `plt.savefig(` loses its file, `savefig` path must be a bare
  file name, one figure only / several unsaved figures hints, R own-device note). `run_fskx.py` lists `plot.png` and
  every image file, and fails on blank images, warns on identical files.
- Mode A keeps every figure the user's code draws (`plt.savefig(x)` becomes `plt.gcf().savefig(x)`).
- Example `van-asselt-2006-dz-values-python` now draws Figs. 1, 2, 3, 4, 6 (Fig. 5 documented as not reproducible).
- 12 new tests.

## 2026-12-10 - works when the skills are installed separately

Found with Claude Desktop, which installs every `.skill` in its own plugin folder (no shared parent):
- `fskx-creation` assumed `scientific-paper-extraction` was a sibling folder (`<spe>`). Its own copy of the
  metadata schema was missing, so `preflight.py` silently skipped the schema check (a warning only).
  Now each skill carries what it needs from the other: schema + `validate_metadata.py` in `fskx-creation`,
  `pdf_tools.py` in `scientific-paper-extraction`. The instructions call the other skill through the Skill tool
  and no longer need its path. Tests keep the copies identical and run each skill alone from a separate folder.
- Setup text: Python 3.11 - 3.13 (3.10 does not work), `python3` instead of a hard-coded `python3.12`.

## 2026-12-09 - robust version

Base: the original `fskx-creation` / `scientific-paper-extraction` skills, merged with the additions
found in the team lead's copy (design rules 1-3, `parameters.ttl` step, double-escaped STRING/FILE
values, `ttl` media type, FSKXO files, README of the validator call), then tested against real papers
(Rubio 2018 Python + R, Danyluk 2014, van Asselt 2006), the platform's own validators and the FSKX
Execution Tool.

### Bugs fixed in the first version
| Area | Problem |
|---|---|
| `create_fskx.py` | `model.R` renamed to `model.r` but `fskx_config.json` not updated -> manifest listed missing files (V3); on macOS the rename guard failed (case-insensitive file system) |
| `omex_functions.py` | lower-case classification (`input`) silently dropped from `sim.sedml`; numeric `value` crashed; default main script was `model.r` for Python models without config |
| `omex_functions.py` | `model.sbml` lost the value of every STRING/FILE parameter (quotes broke the XML annotation) |
| `omex_functions.py` | default archive was written into the working dir and packed into the next archive; a `temp` folder next to the archive was deleted; `.DS_Store`/`__pycache__` packed |
| `omex_functions.py` | missing model script became a silent *empty* model |
| `validate_fskx.py` V10 | only knew `name =`: R `k <- 1` hard-coded values passed; only the first of `a <- 1; b <- 2` found |
| `language-config.md` | SED-ML language `x-python` (code and platform write `x-py`) |
| `requirements.txt` | pinned `libsbml 5.20.2` / `libsedml 2.0.32`: no wheels for current Python; now the platform's pins |
| `scientific-paper-extraction` | schema out of date (platform enforces the *relaxed* schema); skill allowed `INT`, lower-case classification and `YYYY-MM-DD` dates - all rejected by the schema; quality key `r2` (is `rsquared`); `--strict` rejected the skill's own `modelType`; the compact example violated the schema; calling the validator with one argument validated nothing |
| harmonization example | visualization saved `plot.png` and closed the figure: the platform then overwrites it with a **blank** plot |

### New
- `preflight.py`, `run_fskx.py`, `pdf_tools.py`, `fskx_common.py`; `validate_fskx.py` V11-V18 (platform rules: `__main__`, sim.sedml sections, schema, FILE parameters, ...)
- Paper-only mode (Mode B), number check against the paper, validity ranges, report to the user, PDF pitfalls (lost minus signs, rounded coefficients), plot layout rule (scenario box outside the axes)
- `validate_metadata.py`: platform schema by default + FSKX rules + unknown-key warnings
- 62 pytest tests, `platform_parity.py`, four worked examples

### Existing code (Mode A) - added 2026-12-09
- Same skill, not a sub-skill: only step 2 differs. New `references/existing-code.md` (minimal-edit list), `scan_code.py`, `compare_original.py` (runs the original and the archive side by side, same seed, compares the OUTPUT variables), preflight check *visualization reassigns an OUTPUT variable*.
- Examples: `legacy-salmonella-growth-python` (class-based code with `__main__`), `legacy-possas-mixture-r` (stochastic R model); both MATCH their originals.

### Open
- `parameters.ttl` (team lead's addition) is kept as an optional step: the platform does not read it.
- CAACS `validate_fskx` required `model.sbml`; relaxed in CAACS branch `optional-model-sbml` (commit ef0db11, not yet merged).
