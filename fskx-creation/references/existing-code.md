# Mode A: the user already has working model code

**Goal: make the main model script obey the FSKX rules with the smallest possible change. Do not
re-implement, restructure, rename, reformat or "improve" the model.** The user's numerics are the
deliverable; your job is the packaging contract around them. Everything else of the workflow
(metadata, packaging, validation, run, report) is unchanged.

## Procedure

1. **Scan** the code (changes nothing):
   ```bash
   python <this-skill>/scripts/scan_code.py my_model.py --emit-params params.json
   ```
   It lists literal assignments (parameter candidates, also `self.x = 1.0` in `__init__` and the body of an
   `if __name__ == "__main__":` block), computed variables (OUTPUT candidates), FSKX violations
   (main guard, `argparse`, `input()`, `plt.show`, `plt.savefig`, bare `plt.close`, `setwd`, absolute paths, plotting calls,
   unseeded random numbers) and the libraries for `packages.json`.
2. **Classify** each candidate (rule of `SKILL.md` step 2b: *if a user changed it, would the archive still
   be the published/validated model?*): scenario values → INPUT, calibrated/fitted/literature values →
   CONSTANT, results → OUTPUT. Loop / sweep values used only for plotting are neither: leave them in the
   visualization script. **Ask the user** when it is unclear which values are scenario inputs.
3. **Make the minimal edits** (the complete list of what you may change):

   | Problem in the original | Edit |
   |---|---|
   | `x = 5` (a parameter) at top level | delete the line; `x` becomes an INPUT/CONSTANT with value `5` in `metaData.json` |
   | `self.k = 0.8` in `__init__` | `self.k = k` (the injected variable); keep the class |
   | `if __name__ == "__main__":` | remove the line, dedent the body; delete CLI/demo parts |
   | `argparse`, `sys.argv`, `input()`, `readline` | replace by the injected parameters |
   | plotting inside the model code | cut it into `visualization.py` / `.r`, unchanged |
   | results computed inside plotting code or inside functions | compute them in the model script and assign them to top-level variables with the OUTPUT ids |
   | `plt.show()` | delete |
   | `plt.savefig("x.png")` (Python) | keep the file: `plt.gcf().savefig("x.png")` (or `fig.savefig`). The platform deletes `plt.savefig(...)` lines, the `Figure` method survives and the Execution Tool shows the file |
   | `ggsave("x.png")`, `png("x.png") ... dev.off()` (R) | keep (the Execution Tool shows the file); report that the platform, which wraps only device-free scripts, then writes no `plot.png` |
   | bare `plt.close()` / `plt.close('all')` | delete (the platform saves the open figure *after* the script; a closed one gives a blank `plot.png`). `plt.close(fig)` of one earlier figure may stay |
   | `setwd(...)`, absolute paths, `install.packages` | delete / bare file name / `packages.json` |
   | a name is reused for something else later (e.g. `optimal_temp` is a class parameter *and* a sweep variable in `__main__`) | rename the **later reuse** (sweep variable, loop variable); never rename the parameter the user's code uses |
   | a loop variable in the visualization has the name of an OUTPUT (e.g. `population`) | rename the loop variable |
   | stochastic model | leave it as it is; mention in the README/report that results vary, and offer a seed |

   Not allowed without asking the user: changing formulas, units, defaults, variable names of the model,
   algorithm, structure; removing features; adding validity checks. Keep comments and formatting.
   Variable names **become parameter ids** - keep them (they must be letters, digits, `_`).
4. **Metadata** from the paper (`scientific-paper-extraction`), or - when there is no paper - with
   placeholders reported to the user (identifier, reference, rights). The parameter list is yours from step 2;
   the values are the original hard-coded values, unchanged.
5. **Prove equivalence** (replaces the "number check against the paper"):
   ```bash
   python <this-skill>/scripts/compare_original.py --original my_model.py --archive model.fskx
   python <this-skill>/scripts/compare_original.py --original my_model.R  --archive model.fskx --r-docker rocker/r-ver:4.5
   ```
   Every OUTPUT must be `MATCH`. (Random models: both runs use the same seed; a model that draws random
   numbers in plotting code can differ - then compare with `--vars` on the deterministic outputs and say so.)
   A `DIFF` means your edit changed the model: find and undo it. Never "fix" the numerics to make it match.
6. **Continue with steps 6-8** of `SKILL.md` (preflight, build, validate, run, second scenario, look at the plot).

## The visualization in Mode A

Keep the user's plotting code (moved to the visualization script) and **all** the figures it draws, each as
its own image file. Do **not** redesign it. If the code draws several figures, leave the one that shows the
scenario best as the last open figure (the platform's `plot.png`). Report to the user if a figure does not
resemble a figure of the paper, or does not show the INPUT values, and if the paper has further figures the
model could reproduce (Rule 3 in `SKILL.md`), and offer to add or improve them. Only the technical rules
apply: no `plt.show()`, no `plt.savefig(...)` (use the `Figure` method), no bare `plt.close()`, results used
from the model script, no OUTPUT variable reassigned; the scenario box rule is a recommendation for *new*
plots only.

## The paper in Mode A

Compare the code with the paper's equations anyway, but only **report** discrepancies (equation number,
the two values); the user decides. Do not change the user's science.

## When to stop and ask / when a different workflow is needed

- The code needs a heavy restructuring to fit the contract (results exist only inside plot calls, several
  scenarios in one script, interactive GUI/Shiny, multiple output files from several scripts): do the
  smallest working split, tell the user what you could not preserve, and ask before going further.
- The code is not a model at all (a data-analysis notebook): FSKX needs inputs → outputs; ask what the model is.
