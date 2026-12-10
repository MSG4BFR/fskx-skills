# Scientific Paper to Metadata Schema Field Mapping Guide

## Quick Reference: Where to Find Information in Papers

### General Information Section

| Schema Field | Where to Find in Paper | Notes |
|--------------|----------------------|-------|
| **name** | Title, abstract, or methods | Model name or study identifier |
| **identifier** | DOI, supplementary materials | Use DOI as identifier if available |
| **description** | Abstract, introduction | Detailed description of what the model does |
| **objective** | Abstract, introduction, end of intro | Study aims, research objectives |
| **author** | Author list (first page) | Extract name, affiliation, and `email` only if printed (omit otherwise) |
| **creator** | Person filling out this form | The user you work for, with their own `email` (SKILL.md, Step 4) |
| **creationDate** | Publication date | Date paper was published - use [year, month, day] array |
| **modificationDate** | Revision dates | Array of date arrays for multiple revisions |
| **rights** | License section, footer | CC-BY, etc. |
| **availability** | Data availability statement | "true" or "false" string |
| **language** | Full text | "English", "German", etc. |
| **software** | Methods/Code availability | "FSK-Lab", "R", etc. |
| **languageWrittenIn** | Methods | "R 4.0", "Python 3.8", etc. |
| **format** | File format | ".fskx", ".R", etc. |
| **modelCategory** | Methods, model description | modelClass, modelClassComment, basicProcess |
| **status** | Overall status | "Curated", "Draft", etc. |
| **reference** | Bibliography/citation info | Paper's own citation details |

### Scope Section

| Schema Field | Where to Find in Paper | Notes |
|--------------|----------------------|-------|
| **product** | Abstract, introduction | Food/chemical being modeled |
| **hazard** | Introduction, methods | Pathogen or chemical hazard |
| **populationGroup** | Methods, study design | Target population |
| **generalComment** | Throughout paper | Key findings, limitations |
| **temporalInformation** | Methods, results | Time period of study/data |
| **spatialInformation** | Methods | Geographic region |

### Data Background Section

| Schema Field | Where to Find in Paper | Notes |
|--------------|----------------------|-------|
| **study** | Title, abstract | Type of study (survey, experimental) |
| **studySample** | Methods | Sample description |
| **dataSource** | Methods, data collection | Where data came from |
| **collectionTool** | Methods | Survey instruments, sampling methods |
| **numberOfNonConsecutiveOneDay** | Methods | Dietary recall details |
| **dietaryAssessmentMethod** | Methods | FFQ, 24hr recall, etc. |
| **foodDescriptors** | Methods | FoodEx2, recipe details |

### Model Math Section

| Schema Field | Where to Find in Paper | Notes |
|--------------|----------------------|-------|
| **parameter** | Methods, equations, tables | All model parameters with units |
| **parameter.id** | Equations, variable definitions | Variable name (e.g., "mu_max") |
| **parameter.classification** | Methods | Input, output, constant |
| **parameter.value** | Results, tables | Numerical value |
| **parameter.unit** | Throughout | Always extract units |
| **parameter.dataType** | Context | Numeric, categorical, etc. |
| **parameter.description** | Methods, figure captions | What the parameter represents |
| **qualityMeasures** | Results | R², RMSE, validation metrics |
| **modelEquation** | Methods, equations | The actual mathematical formula |
| **fittingProcedure** | Methods | How parameters were estimated |

## Common Paper Sections and What to Extract

### Understanding Parameter Data Types

When extracting parameters, use these data types based on the parameter's nature:

| Data Type | Use For | Examples |
|-----------|---------|----------|
| **DOUBLE** | Decimal/floating point numbers | 0.45, 37.5, -2.3, 125.6 |
| **INTEGER** | Integer numbers (`INT` is NOT valid) | 5, 100, 24, -10 |
| **BOOLEAN** | True/false values | "TRUE" / "FALSE" (R), "True" / "False" (Python) |
| **STRING** | Text values, categorical, identifiers | "Baranyi", "high", "urban" |
| **VECTOROFNUMBERS** | 1D array of numbers | Python `"[1, 2, 3]"`, R `"c(1, 2, 3)"` |
| **VECTOROFSTRINGS** | 1D array of text | Python `"[\"a\", \"b\"]"`, R `"c(\"a\", \"b\")"` |
| **MATRIXOFNUMBERS** | 2D array of numbers | Time-series data, observations |
| **MATRIXOFSTRINGS** | 2D array of text | Categorical data tables |
| **OBJECT** | Any script specific object representing a table, dict, dataframe or list | "df_results_table", table" |
| **FILE** | A file(name) containing data used by or generated in the model | "outputdata", "results_excel" |


**Important (the schema and the platform enforce these):**
- Data types in upper case exactly as in the table: `DOUBLE`, `INTEGER`, `STRING`, ... (not `INT`).
- Classifications: `"INPUT"`, `"OUTPUT"`, `"CONSTANT"` - **upper case only** (the schema rejects lower case).
- `value` is always a **string** (`"25.0"`, not `25.0`); mandatory for INPUT and CONSTANT; none for OUTPUT.
- INPUT or CONSTANT parameters of dataType `STRING` or `FILE` **MUST** have double-escaped values: `"\"myStringValue\""` or `"\"myFileName.csv\""`.
- Dates: arrays `[year, month, day]`; `modificationDate` an array of such arrays. ("YYYY-MM-DD" strings are rejected.)
- `unit` is mandatory on every parameter; use `"[]"` for dimensionless values.
- Quality-measure keys: `sse`, `mse`, `rmse`, `rsquared`, `aic`, `bic`.

## Common Paper Sections and What to Extract

### Abstract
- Model name/type
- **Model description** (what it does, its purpose)
- **Study objective** (research aims, goals)
- Study objective
- Key findings (for generalComment)
- Population/product scope

### Introduction
- Background context
- Hazard identification
- Study rationale

### Methods
- **Model equations** (most important!)
- Parameter definitions
- Data sources
- Study design
- Statistical methods
- Software used (format field)

### Results
- **Parameter values** (critical!)
- Quality metrics (R², p-values)
- Tables with fitted parameters
- Validation results

### Discussion
- Model limitations
- Assumptions
- Generalizability

### Tables
- Parameter estimates with confidence intervals
- Model comparison metrics
- Descriptive statistics

### Figures
- Captions often contain parameter values
- Model fits and validation plots

## Extraction Strategy

1. **First pass**: Identify model type, main equations, and key parameters
2. **Second pass**: Extract all parameter values, units, and descriptions
3. **Third pass**: Gather metadata (authors, dates, references)
4. **Fourth pass**: Extract quality measures and validation info
5. **Final check**: Ensure all required fields are populated

## Common Challenges

### Units
- Always extract units with values
- Watch for unit conversions in text
- Check if units are in figure captions

### Parameter Names
- Authors may use inconsistent notation
- Greek letters: μ (mu), σ (sigma), λ (lambda)
- Subscripts indicate specific parameters

### Parameter Values
- STRING / FILE values of INPUT and CONSTANT parameters are double-escaped: `"\"myStringValue\""`, `"\"myFileName.csv\""`
- PDF text extraction drops minus signs and exponents: read table values and coefficients from the page image
- Printed coefficients are often rounded (`0.00007`): copy them as printed, do not "improve" them
- Table columns that look alike (mean vs. upper 95 % limit, log10 vs. ln) are easy to swap: check header and footnotes

### Multiple Models
- Papers may present several model variants
- Each variant may need separate metadata entry
- Compare models in results/discussion

### Missing Information
- Not all schema fields will be in every paper
- Focus on required fields first
- Mark uncertain extractions for review
- `email` fields hold a real address or are absent: never a placeholder, never one person's address for another.

## Required Fields by Section (platform schema, "relaxed")

### generalInformation
- name, identifier, creationDate, rights, reference (the paper's citation) - required by the schema
- creator[0] with an `email` (required); author[0] with an `email` if known (missing = warning, not an error)
- **description** and **objective** - not required, but expected
- languageWrittenIn - needed by the FSKX packaging step (`Python 3.12`, `R 4.4`)

### scope
- product: each item needs `name` and `unit`; hazard: each item needs `name`; populationGroup: each item needs `name`

### dataBackground
- study.title (if a `study` is given)

### modelMath
- parameter (at least one, and at least one with classification OUTPUT)
  - id, classification, name, unit, dataType - required
  - description - expected
  - value - INPUT and CONSTANT (a string)
- modelEquation: each item needs `name` and `modelEquation` (transcribe with equation number)
- qualityMeasures, fittingProcedure - when the paper reports them
