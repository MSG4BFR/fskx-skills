# Language Configuration for FSKX Archives

FSKX supports R and Python model implementations. Use this reference to get the correct
URIs, media types, and conventions for each language.

## Media Types for manifest.xml

The `format` attribute on `<content>` elements in `manifest.xml` must use these URIs:

| Language | Media Type URI |
|----------|---------------|
| **Python** | `http://purl.org/NET/mediatypes/application/python` |
| **R** | `http://purl.org/NET/mediatypes/application/r` |

These apply to ALL script files in the archive: model script, visualization script, and
any helper scripts.

Example for a Python model:
```xml
<content location="model.py" master="true"
         format="http://purl.org/NET/mediatypes/application/python"/>
<content location="visualization.py"
         format="http://purl.org/NET/mediatypes/application/python"/>
```

Example for an R model:
```xml
<content location="model.r" master="true"
         format="http://purl.org/NET/mediatypes/application/r"/>
<content location="visualization.r"
         format="http://purl.org/NET/mediatypes/application/r"/>
```

## SED-ML Language URIs

The `language` attribute on `<model>` and `<sourceScript>` elements in `sim.sedml`:

| Language | SED-ML Language URI |
|----------|-------------------|
| **Python** | `https://iana.org/assignments/mediatypes/text/x-py` |
| **R** | `https://iana.org/assignments/mediatypes/text/x-r` |
| **Octave** | `https://iana.org/assignments/mediatypes/text/x-m` |

(`x-py`, not `x-python`: that is what `create_fskx.py` and the platform's own GUI write.)

Example:
```xml
<model id="defaultSimulation"
       language="https://iana.org/assignments/mediatypes/text/x-py"
       source="./model.py">
```

## Media Types for Other File Types

| File | Media Type URI |
|------|---------------|
| Archive root (`.`) | `http://identifiers.org/combine.specifications/omex` |
| `manifest.xml` | `http://identifiers.org/combine.specifications/omex-manifest` |
| `metadata.rdf` | `http://identifiers.org/combine.specifications/omex-metadata` |
| `sim.sedml` | `http://identifiers.org/combine.specifications/sed-ml` |
| JSON files | `https://www.iana.org/assignments/media-types/application/json` |
| `README.txt` | `http://purl.org/NET/mediatypes/text-xplain` |
| CSV files | `https://www.iana.org/assignments/media-types/text/csv` |
| PNG images | `https://www.iana.org/assignments/media-types/image/png` |
| PDF files | `https://www.iana.org/assignments/media-types/application/pdf` |
| Excel files | `https://www.iana.org/assignments/media-types/application/vnd.openxmlformats-officedocument.spreadsheetml.sheet` |

## packages.json Language String

| Language | `"Language"` value | Example |
|----------|--------------------|---------|
| **Python** | `"Python 3"` or `"Python 3.x"` | `"Language": "Python 3.11"` |
| **R** | `"R 4.4"` or `"R 4.x"` | `"Language": "R 4.4"` |

## Common Packages

Versions must be the **exact full versions you tested with** (`scripts/packages_json.py` writes them) or empty. Never guess a
short pin such as `1.11`: it means `1.11.0`, which may have no wheel for the platform's Python 3.12; the install of all
the model's packages then fails. The versions below are only an illustration of the format.

### Python
```json
{
  "Language": "Python 3.11",
  "PackageList": [
    {"Package": "numpy", "Version": "1.26.4"},
    {"Package": "scipy", "Version": "1.13.1"},
    {"Package": "pandas", "Version": "2.2.2"},
    {"Package": "matplotlib", "Version": "3.9.2"}
  ]
}
```

### R
```json
{
  "Language": "R 4.4",
  "PackageList": [
    {"Package": "deSolve", "Version": "1.40"},
    {"Package": "dplyr", "Version": "1.1.4"},
    {"Package": "ggplot2", "Version": "3.5.2"}
  ]
}
```

## File Extensions

| Language | Model script | Visualization script |
|----------|-------------|---------------------|
| **Python** | `model.py` | `visualization.py` |
| **R** | `model.r` | `visualization.r` |

`create_fskx.py` renames `*.R` to `*.r` (and updates `fskx_config.json`, `metaData.json` and script texts), so either spelling may be used in the working directory.

## languageWrittenIn (metaData.json)

This field in `generalInformation` should match the packages.json Language value:

| Language | Value |
|----------|-------|
| **Python** | `"Python 3.11"` |
| **R** | `"R 4.4"` |
