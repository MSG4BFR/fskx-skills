# FSKX File Templates

Templates for the small set of files that you, as the agent, must author by hand and place
in the working directory before running `scripts/create_fskx.py`. Replace placeholders
(marked with `{{...}}`) with actual values.

> **Auto-generated, NOT authored by hand**: `manifest.xml`, `sim.sedml`, `model.sbml`,
> `metadata.rdf`, and `workspace.RData` are produced by `scripts/create_fskx.py` from the
> files below. Do not write these by hand — anything with a matching name in the working
> directory will be overwritten by the script.

## fskx_config.json

Tells the packaging script which filenames to use for each role. If this file is missing
the script falls back to defaults (`model.<lang>`, `visualization.<lang>`, `README.txt`; `<lang>` = `py` or `r`).

```json
{
  "mainScript": "{{model_script_filename}}",
  "visualizationScript": "{{visualization_script_filename}}",
  "readme": "{{readme_filename_or_null}}",
  "paper": "{{paper_filename_or_null}}"
}
```

Any value can be `null`. Example for a Python model:

```json
{
  "mainScript": "model.py",
  "visualizationScript": "visualization.py",
  "readme": "README.txt",
  "paper": "paper.pdf"
}
```

## packages.json

Declares the language and pinned package versions. If missing, the script generates a stub
with an empty `PackageList` and a default language string (`Python 3.9` / `R 4.3` /
`Octave 9`) — usable but not informative: the platform then installs no packages for the model, so
author it yourself and list every non-standard library the scripts import.

```json
{
  "Language": "{{language_string}}",
  "PackageList": [
    {
      "Package": "{{package_name}}",
      "Version": "{{package_version}}"
    }
  ]
}
```

`Version`: the exact full version you tested with, or `""` - never a guessed short pin (`1.11`); generate the file with
`scripts/packages_json.py`. See `language-config.md` for the `Language` string format.

## README.txt

Plain-text human-readable description. If missing, the script writes a generic FSK-Lab
boilerplate. Provide a real one whenever possible.

```
## {{model_name}}

### Description

{{model_description — what the model does, from the paper abstract/intro}}

### Reference

{{full_citation}}
Contact: {{contact_email}}

### Model Structure

The FSKX archive contains:
  - {{model_script_filename}}     Main model script
  - {{visualization_script_filename}}  Visualization script
  - metaData.json                 Model metadata
  - packages.json                 Software dependencies
  - sim.sedml                     Simulation settings (auto-generated)
  - manifest.xml                  OMEX manifest (auto-generated)
  - metadata.rdf                  RDF metadata (auto-generated)
  - README.txt                    This file
  - paper.pdf                     Original paper (if provided)

### Input Parameters

{{list each INPUT parameter with name, unit, and default value}}

### Output

{{describe the model output variables and any saved files}}

### Software Requirements

{{language and package requirements}}

### FSK-Lab

This model is made available in FSK-ML format as an .fskx file. To execute the
model or to perform model-based predictions, it is recommended to use the software
FSK-Lab, an open-source extension of the KNIME data analytics platform.
Installation instructions: https://foodrisklabs.bfr.bund.de/fsk-lab_de/

### License

{{license/rights from the paper}}
```

## metaData.json — parameter shape

The full `metaData.json` is produced by the `scientific-paper-extraction` skill. The one
shape that matters for the packaging script is each entry under `modelMath.parameter`:

```json
{
  "id": "{{param_id}}",
  "classification": "{{INPUT|CONSTANT|OUTPUT}}",
  "name": "{{param_name}}",
  "unit": "{{unit_or_[]}}",
  "dataType": "{{DOUBLE|INTEGER|STRING|FILE|...}}",
  "description": "{{short description}}",
  "value": "{{default_value_for_INPUT_or_CONSTANT}}"
}
```

**Critical rules**:

- Every INPUT and CONSTANT parameter must have a `value`. The packaging script raises an
  error if one is missing.
- The `id` must match the variable name used in the model script exactly. The script
  writes one `<changeAttribute target="{id}" newValue="{value}" />` per INPUT/CONSTANT
  entry into the auto-generated `sim.sedml`.
- For STRING/FILE parameters whose `value` should appear quoted in the script's namespace,
  pre-escape the quotes in `metaData.json`:

```json
{
  "id": "country",
  "classification": "INPUT",
  "dataType": "STRING",
  "value": "\"Germany\""
}
```

```json
{
  "id": "input_file",
  "classification": "INPUT",
  "dataType": "FILE",
  "value": "\"data.csv\""
}
```

The script writes the value using the "&quot;" escape method into `sim.sedml`.

## What the script produces (reference only)

For traceability, here is roughly what `scripts/create_fskx.py` writes into the archive.
You do not need to author any of this — it is here only so you can recognise the structure
when inspecting an archive.

### manifest.xml (auto-generated)

Lists every file with the right OMEX/IANA media type, sets `master="true"` on the model
script entry, and includes the archive root entry (`location="."`).

### sim.sedml (auto-generated)

One `<model>` element pointing at the model script, with one `<changeAttribute>` per
INPUT/CONSTANT parameter (taken from `metaData.json`), one `<dataGenerator>` per OUTPUT
parameter, a single `task_defaultSimulation` task, and a `plot2D` whose annotation points
at the visualization script.

### model.sbml (auto-generated)

A bare SBML L3v1 document with one `<parameter>` per `modelMath.parameter` entry, each
annotated with the value from `metaData.json` under the `fsk:` namespace.

### metadata.rdf (auto-generated)

RDF with one `<rdf:Description>` per role: the model script gets `dc:type=modelScript`,
the visualization script gets `dc:type=visualizationScript`, the README gets
`dc:type=readme`, and the workspace placeholder gets `dc:type=workspace`. There is always
exactly one `modelScript` entry, satisfying validator check V8.
