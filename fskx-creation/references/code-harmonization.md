# Code Harmonization Rules for FSKX

When packaging model code for FSKX, the original implementation must be restructured to
follow FSKX conventions. The goal is a clean separation: parameters in sim.sedml, model
logic in the model script, and plotting in the visualization script.

## File Structure

All files live in the root folder of the FSKX archive. No subdirectories (discouraged),
no local file paths within scripts.

```
/
├── model.py (or model.R)         # Model logic only
├── visualization.py (or .R)      # Plotting only
├── sim.sedml                     # All parameter values
├── metaData.json                 # Metadata
├── paper.pdf                     # original model paper (if provided)
├── ... (other FSKX files)
└── data.csv (optional)           # Data files, if any
```

## The Model Script (model.py / model.R)

### What goes IN the model script

- Import statements / library calls
- Function definitions (ODE systems, helper calculations)
- The simulation execution (calling the ODE solver, processing results)
- Output assignment to global-scope variables
- Saving results to files (CSV, etc.)

### What MUST NOT be in the model script

- **No parameter value assignments.** All parameters (INPUT and CONSTANT alike) are injected
  by the FSKX tool at runtime from sim.sedml. The model script should reference parameter
  variables as if they already exist in scope.

- **No plotting code.** All visualization goes in the visualization script.

- **No `if __name__ == "__main__":` blocks** (Python). FSKX tools execute the script from
  another script, so code under `__main__` would never run - and the platform's validator
  refuses an archive that contains the guard.

- **No `argparse` or command-line argument parsing.** The FSKX tool does not call scripts
  with command-line arguments.

- **No user interaction** (`input()`, `readline()`, etc.).

- **No local file paths.** Reference data files by filename only (e.g., `"data.csv"`, not
  `"/home/user/data/data.csv"` or `"./data/data.csv"`).

### Parameter documentation block

Include a comment block at the top of the model script that lists every expected variable,
grouped by classification. This tells human readers what the FSKX tool will provide:

**Python example:**
```python
# All parameters are injected at runtime by the FSKX tool from sim.sedml.
# Do NOT declare any parameter values here.
#
# Expected variables in scope (CONSTANT):
#   mu_max, T_min, T_opt, lag_time, N0
#
# Expected variables in scope (INPUT):
#   temperature, initial_count, duration
```

**R example:**
```r
# All parameters are injected at runtime by the FSKX tool from sim.sedml.
# Do NOT declare any parameter values here.
#
# Expected variables in scope (CONSTANT):
#   mu_max, T_min, T_opt, lag_time, N0
#
# Expected variables in scope (INPUT):
#   temperature, initial_count, duration
```

### Output requirements

Results must be assigned to **global-scope variables**. The FSKX tool reads these after
the script finishes executing.

**Python:**
```python
# Good: global scope
output_df = pd.DataFrame({'time': t, 'concentration': conc})
output_df.to_csv('results.csv', index=False)
```

**R:**
```r
# Good: global scope
output_df <- data.frame(time = t, concentration = conc)
write.csv(output_df, "results.csv", row.names = FALSE)
```

### Code style preference

Keep the code as plain and flat as possible. Avoid elaborate class hierarchies, design
patterns, or deep function nesting. A reader should be able to follow the model logic
from top to bottom. Helper functions for ODE systems and unit conversions are fine, but
don't wrap everything in a class or build a framework.

## The Visualization Script (visualization.py / visualization.R)

The visualization script runs AFTER the model script. It can assume all of the model's
output variables are in scope (e.g., `output_df`, result arrays).

### What goes in the visualization script

- Import of plotting libraries
- Plot creation using the model's output variables
- One figure per paper figure (Rule 3 in `SKILL.md`), each saved with `fig.savefig("figNN_name.png")`; the main figure **last and left open**: the platform saves the open figure as `plot.png` itself (do NOT call `plt.show()`, `plt.savefig(...)` or a bare `plt.close()`; in R draw to the default device)

### What must NOT be in the visualization script

- No model logic or computation
- No parameter declarations
- No data loading (the data comes from the model script's output)

**Python example:**
```python
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

fig, ax = plt.subplots(figsize=(10, 6))
ax.plot(output_df['time'], output_df['concentration'])
ax.set_xlabel('Time (hours)')
ax.set_ylabel('Concentration (log CFU/g)')
plt.tight_layout()
# the only figure, so also the main one: leave it open, the platform saves it as plot.png
# (with several figures see "Several figures" below: fig.savefig for each, main one last)
```

**R example:**
```r
library(ggplot2)

p <- ggplot(output_df, aes(x = time, y = concentration)) +
  geom_line() +
  xlab("Time (hours)") +
  ylab("Concentration (log CFU/g)") +
  theme_minimal()

print(p)   # draw on the default device; the platform saves it as plot.png (no ggsave / png())
```
With several R plots: `print(p2)`, `print(p3)`, ... and the main plot last; every page becomes its own
`plot_NNN.png` in the Execution Tool, the platform keeps the last page as `plot.png`. A `png()` / `pdf()` /
`ggsave()` call anywhere in the script switches the platform's wrapper off (no `plot.png` at all).

## Several figures (Rule 3): one file per paper figure, main figure last

```python
import numpy as np
import matplotlib.pyplot as plt


def _scenario_box(fig, text):                      # box OUTSIDE the axes (see the next recipe)
    fig.subplots_adjust(right=0.74)
    fig.text(0.76, 0.5, text, ha="left", va="center", fontsize=9,
             bbox=dict(boxstyle="round", fc="white", ec="grey"))


def _save(fig, name):
    # Figure METHOD on purpose: the platform deletes lines containing "plt.savefig(".
    fig.savefig(name, dpi=150, bbox_inches="tight")


# ---- Fig. 2 (secondary) ---------------------------------------------------------------------
fig2, ax = plt.subplots(figsize=(10, 6.5))
# ... the curves of the paper's Fig. 2, computed from the model's equation / the bundled table ...
ax.set_title("Fig. 2 - ...")
_scenario_box(fig2, "INPUT\n  organism: %s\n  T = %.1f degC" % (organism, temperature))
_save(fig2, "fig02_salmonella_regression.png")
plt.close(fig2)                                    # THIS figure; never plt.close() or plt.close('all')

# ---- Fig. 4: the paper's worked example (numbers from its caption), independent of the inputs ----
fig4, ax = plt.subplots(figsize=(9, 5.5))
# ... ax.text(..., "paper's example, independent of the inputs") ...
_save(fig4, "fig04_linear_inactivation_example.png")
plt.close(fig4)

# ---- Fig. 1 (MAIN: shows the user's point) - drawn LAST and left open --------------------------
fig1, ax = plt.subplots(figsize=(11.5, 7))
# ... ax.plot(temperature, log_d, "o") ...
_scenario_box(fig1, "INPUT\n  ...")
_save(fig1, "fig01_all_pathogens.png")
# no plt.close, no plt.show: the platform saves this open figure as plot.png
```
The result of one run: `fig01_...png`, `fig02_...png`, `fig04_...png` (the Execution Tool shows all of them,
in this order) and the platform's `plot.png` (= Fig. 1). Panels (a), (b) of one paper figure are
`fig, (ax_a, ax_b) = plt.subplots(2, 1, ...)`, both drawn. Do not draw data points the paper does not publish.

## Visualization recipe: scenario box outside the axes

```python
import numpy as np
import matplotlib.pyplot as plt

fig, ax = plt.subplots(figsize=(10.5, 6.5))
# ... reproduce the paper's figure here (contours, curve family, ...) ...
ax.plot(temperature, log_increase, "o", color="crimson", ms=9, zorder=5)       # the user's scenario
ax.annotate("%.2f log CFU/g" % log_increase, (temperature, log_increase),
            textcoords="offset points", xytext=(10, 8), color="crimson")

fig.subplots_adjust(right=0.74)                                               # free right margin
fig.text(0.76, 0.5,
         "INPUT\n  T = %.1f degC\n  t = %.1f d\nOUTPUT\n  increase = %.2f log CFU/g"
         % (temperature, storage_time, log_increase),
         ha="left", va="center", fontsize=9, bbox=dict(boxstyle="round", fc="white", ec="grey"))
```
For the one main figure no `plt.show()` and no save call are needed: the platform saves the open figure
(other figures: `fig.savefig`, see above). Do not call `plt.tight_layout()` after `subplots_adjust` (it
undoes the margin).

## Common Harmonization Patterns

### Pattern: Model with hardcoded parameters

**Before (not FSKX-compliant):**
```python
temperature = 25.0          # <- hardcoded
mu_max = 0.5                # <- hardcoded
result = mu_max * temperature
```

**After (FSKX-compliant):**
```python
# temperature and mu_max are injected by FSKX tool from sim.sedml
result = mu_max * temperature
```

The values `25.0` and `0.5` go into sim.sedml as `<changeAttribute>` elements.

### Pattern: Model with inline plotting

**Before:**
```python
result = compute_model(params)
plt.plot(result)             # <- plotting mixed with model
plt.savefig('output.png')   # <- the platform deletes plt.savefig(...) lines
```

**After — model.py:**
```python
result = compute_model(params)
output_df = pd.DataFrame(result)
```

**After — visualization.py:**
```python
import matplotlib.pyplot as plt
fig, ax = plt.subplots()
ax.plot(output_df)
fig.savefig('output.png')    # keep the file the user had (Figure method survives the platform)
# the figure stays open: the platform also saves it as plot.png
```

### Pattern: Python script with __main__ guard

**Before:**
```python
def run_model(params):
    return solve(params)

if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument('--temp', type=float, default=25)
    args = parser.parse_args()
    result = run_model({'temp': args.temp})
```

**After:**
```python
def run_model(temp):
    return solve({'temp': temp})

# temp is injected by FSKX tool
output = run_model(temp)
```

### Pattern: R script with function-wrapped parameters

**Before:**
```r
assign_parameters <- function(cpd) {
  params <- list(qc = 0.04, qf = 0.048)
  return(params)
}
result <- run_model(assign_parameters("PCB28"))
```

**After:**
```r
# qc, qf injected by FSKX tool
result <- run_model(list(qc = qc, qf = qf))
```

### Pattern: class-based or `self.`-parameter code

**Before** (parameters are attributes set in `__init__`, behaviour in methods, a demo in `__main__`):
```python
class GrowthModel:
    def __init__(self):
        self.min_temp = 5.2
        self.mu_opt = 0.8
    def rate(self, temp):
        return self.mu_opt * max(0.0, (temp - self.min_temp) / 31.8)

if __name__ == "__main__":
    m = GrowthModel()
    print(m.rate(25))
```

**After** - flat functions that take the injected variables; the demo and `__main__` are gone:
```python
# CONSTANT: min_temp, mu_opt     INPUT: temp
def rate(temp):
    return mu_opt * max(0.0, (temp - min_temp) / 31.8)     # Eq. 2

growth_rate = rate(temp)                                     # OUTPUT
```
Keep the *numerics* identical; compare `growth_rate` before and after for the same inputs.

### Pattern: R `source()` / helper files

`source("helpers.R")` is fine if `helpers.R` is a pure function library bundled in the working
directory (it is renamed `helpers.r` and the call updated). A helper file must not assign INPUT or
CONSTANT variables either. Prefer inlining small helpers.

### Pattern: a parameter table read from CSV

Two different situations - decide by asking *does the table hold several cases the user can choose from?*

1. **One parameter set** (the CSV only lists the model's own coefficients): turn each coefficient
   into a CONSTANT parameter (id, value in `metaData.json`) and read no file. Keep CSV files only
   for real data (observations, time series).
2. **One row per case** (organism, product, strain ...): keep the table as a bundled CSV, declare
   the filename as a CONSTANT of dataType `FILE`, add a STRING INPUT that selects the row, and
   expose the looked-up values as OUTPUT parameters (pattern below, Rule 2 of `SKILL.md`).

---

# Design principles (from Step 2b of SKILL.md)

Harmonizing the code is not only about where values live — it is about which
values a user may touch at all, and about the model being a faithful re-implementation.

## Classifying a parameter

Ask: **if a user changed this value, would the archive still represent the
published model?**

| Kind of value | Classification | Why |
|---|---|---|
| Scenario condition the model is evaluated at (temperature, time, dose, concentration) | INPUT | This is what the model is for |
| Which published case to use (organism, product, strain) | INPUT (STRING) | A choice the paper offers |
| Switch the paper itself defines (mean vs. 95% upper level) | INPUT (STRING) | A choice the paper offers |
| Filename of a bundled published data table | CONSTANT (FILE) | Fixed content |
| Fitted regression coefficient, z-value, reference temperature, rate constant | **never INPUT** | These *are* the model |
| Published constant looked up for the selected case | OUTPUT | Visible but not editable |
| Anything the model computes | OUTPUT | |

## Pattern: published table of per-case constants

Do not flatten a per-case table into editable scalars. Instead:

```python
# model.py  — injected: case_name (INPUT), table_file (CONSTANT), <scenario inputs>
import csv

with open(table_file, newline="") as _fh:
    _table = {_r["case"]: _r for _r in csv.DictReader(_fh)}

if case_name not in _table:
    raise ValueError("Unknown case %r. Available: %s"
                     % (case_name, ", ".join(sorted(_table))))

_case = _table[case_name]

# published constants for the selected case -> OUTPUT parameters
param_a = float(_case["param_a"])
param_b = float(_case["param_b"])

# ... the paper's equation, with its equation number cited ...
```

The INPUT/CONSTANT ids are never assigned at the start of a line, so this passes
the V10 check; `param_a` / `param_b` are OUTPUT, so assigning them is correct.

## Visualization script

The visualization is part of the deliverable, not decoration.

- Reproduce **every** figure (and panel) of the paper that the model and the paper's own numbers can
  draw — same axes, ranges and curve family — one `fig.savefig("figNN_*.png")` each, the main figure
  last and open (Rule 3 in `SKILL.md`). **If unsure which one is the main figure, ask the user.**
- Draw the whole published family of curves and highlight the selected case.
- Render **every INPUT parameter** in a text box on each plot that depends on it, together with the
  looked-up constants and the key outputs.
- Mark the user's specific scenario point on the curve and annotate its result.
- Read the injected variables from scope; never re-declare or hardcode them.
