# FSKX Skills

Claude skills that turn a scientific paper (and, optionally, model code) into a valid **FSKX**
archive for FSK-Lab / the FSKX platform.

| Skill | What it does |
|---|---|
| [`fskx-creation`](fskx-creation/SKILL.md) | Paper (+ code, R or Python) → harmonized model, visualization, `metaData.json`, packaging, validation, headless test run → `.fskx` |
| [`scientific-paper-extraction`](scientific-paper-extraction/SKILL.md) | Paper → `metaData.json` (Generic Model Metadata Schema 1.04) that passes the platform's validation |

`fskx-creation` calls `scientific-paper-extraction` through the Skill tool, so **install both**. Each skill also carries the few files it needs from the other (schema, `validate_metadata.py`, `pdf_tools.py`); a test keeps the copies identical.

## Install

**Claude Code** - copy both folders into your skills folder:

```bash
mkdir -p ~/.claude/skills && cp -r fskx-creation scientific-paper-extraction ~/.claude/skills/
```

(project-wide: `<project>/.claude/skills/`).

**Claude Desktop** - install the **plugin** `fskx-creation-plugin.plugin` from the
[latest release](https://github.com/MSG4BFR/fskx-skills/releases/tag/latest) (or from the FSKX platform's Skills
page), not the separate `.skill` files: Desktop gives every uploaded `.skill` its own plugin folder, and a skill
cannot find its sibling skill across plugins. The `.plugin` file (a zip with `.claude-plugin/plugin.json` and
`skills/<name>/` for **both** skills) keeps them together.

**claude.ai** - upload the two `.skill` files under *Settings → Capabilities → Skills*.

To build all files yourself: `python tools/build_dist.py` (writes `dist/`).

Python environment for the scripts (3.11 - 3.13, CI tests 3.11, 3.12 and 3.13; the platform's pinned `pymetadata` needs 3.11 or newer):

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r fskx-creation/scripts/requirements.txt
pip install -r fskx-creation/scripts/requirements-pdf.txt   # to read PDFs / render figures
```

## Use

For any run where fidelity matters, say so: *"Follow the skills strictly: read every file they refer to and list every
step you skipped or deviated from in your report."* (The skill requires a step ledger in the report; an assistant
can still be hurried, and the validators check the output, not the reading.)

Give Claude the paper (PDF) and, if you have it, the model code:

> Create an FSKX file from this paper: `paper.pdf` (code: `model.R`).

Without code Claude implements the model from the paper's equations. **With existing code Claude changes as little as possible** (parameters out, `__main__`/CLI out, plotting into the visualization script) and proves with `compare_original.py` that the archive computes exactly what your code computed ([`references/existing-code.md`](fskx-creation/references/existing-code.md)). Claude asks you which model /
figure to use when the paper is ambiguous. The creator in the metadata is you: Claude uses the e-mail address of
your account if it can see it (and names it in the report) and asks otherwise. An author address that the paper
does not state is left out; the platform then reports a warning.
It finishes with a report: what was built, the **number check** against the paper, deviations,
and what could not be verified.

What a finished archive has been through: preflight → `create_fskx.py` → `validate_fskx.py`
(V1-V18, including the platform's own rules) → `run_fskx.py` (headless run like the platform's,
with a second scenario) → a look at the plot. Design rules (only genuine scenario values are INPUT,
per-case tables as bundled CSV, the visualization reproduces as many of the paper's figures as the model can draw - one image file each, numbers reproduced) are in
[`fskx-creation/SKILL.md`](fskx-creation/SKILL.md), step 2b.

## Scripts (`fskx-creation/scripts`)

| Script | Purpose |
|---|---|
| `preflight.py` | check + safely repair a working directory before packaging |
| `create_fskx.py` | build the archive (runs the preflight) |
| `validate_fskx.py` | validate an archive (V1-V18) |
| `run_fskx.py` | run an archive headless, `--set name=value` for other scenarios, R via `--r-docker IMAGE` |
| `scan_code.py` | **existing code**: list parameter candidates, outputs and FSKX violations (changes nothing) |
| `compare_original.py` | **existing code**: prove the harmonized archive computes what the original code computes |
| `pdf_tools.py` | paper text, find phrases, render pages to PNG |
| `create_parameter_ttl.py` | optional FSKXO Turtle file (not read by the platform today) |

## Tests

```bash
pip install pytest numpy matplotlib pypdf pymupdf -r fskx-creation/scripts/requirements.txt
pytest tests -q                              # R tests run if Rscript is present, or:
FSKX_TEST_R_DOCKER=rocker/r-ver:4.5 pytest tests -q
CAACS_DIR=<code-analysis-and-compliance-service> python tests/platform_parity.py examples/<x>.fskx
```

`tests/platform_parity.py` runs an archive through the platform's own `validate_fskx` and
run-validator code (needs the CAACS repository). `examples/` holds worked examples (working directory + built `.fskx`): four built from real papers (the papers
themselves are not included) and two harmonized existing-code examples (`legacy-*`, originals in `tests/legacy/`).
See [`CHANGES.md`](CHANGES.md) for what differs from the first version.

## Releases (CI)

Every push to `main` runs the tests, builds one `<skill>.skill` per top-level folder that contains a `SKILL.md`
plus `index.json` (name, description, size, sha256, commit) with `tools/build_dist.py`, and attaches them to the
rolling release `latest`. The FSKX platform's Skills page lets a curator publish exactly these files, so **adding a
skill means adding a folder** whose `SKILL.md` frontmatter `name` equals the folder name. Protect `main` (pull
request + review): what lands there is what curators are offered to publish.

## License

[Eclipse Public License 2.0](LICENSE) (`EPL-2.0`). The downloadable packages contain the license text. The papers the
examples are based on are not part of this repository and keep their own rights.
