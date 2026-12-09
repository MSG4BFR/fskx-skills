#!/usr/bin/env python3
"""
FSKX Archive Builder

Build a valid .fskx archive from a directory of model files. Given a working directory
with the user-authored files (model script, visualization script, metaData.json, optional
packages.json / README.txt / fskx_config.json / parameters.ttl / data files), this script

  1. normalises R script names (model.R -> model.r) and line endings,
  2. runs the preflight checks (preflight.py) and stops on errors,
  3. auto-generates the OMEX scaffolding (manifest.xml, sim.sedml, model.sbml,
     metadata.rdf, workspace.RData) and packs everything into one .fskx file.

Required in <local_dir>:
    metaData.json        Generic Model Metadata (modelMath.parameter with INPUT/CONSTANT values)
    <model script>       name from fskx_config.json -> mainScript (default model.py / model.r)

Optional in <local_dir>:
    fskx_config.json     {"mainScript": "model.py", "visualizationScript": "visualization.py",
                          "readme": "README.txt", "paper": "paper.pdf"}   (values may be null)
    <visualization>      plotting script (default visualization.py / visualization.r)
    README.txt           a generic FSK-Lab text is generated if missing
    packages.json        an EMPTY package list is generated if missing
    parameters.ttl       FSKXO description of the parameters (create_parameter_ttl.py)
    any other file       (CSV, PDF, ...) is added as a resource file

Auto-generated (never write these by hand; existing files of these names are overwritten):
    manifest.xml, sim.sedml, model.sbml, metadata.rdf, workspace.RData

Usage:
    python create_fskx.py --local_dir <dir> [--output <file.fskx>] [--skip-preflight]

Without --output the archive is written next to the working directory:
<parent of local_dir>/<name of local_dir>.fskx
"""

import argparse
import re
import sys
from pathlib import Path

_SCRIPT_DIR = Path(__file__).resolve().parent
if str(_SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(_SCRIPT_DIR))

from omex_functions import createFSKX  # noqa: E402
import preflight  # noqa: E402

TEXT_SUFFIXES = {".r", ".py", ".txt", ".md", ".json", ".config", ".ttl"}
LINE_ENDING_SUFFIXES = {".r", ".py", ".txt", ".md", ".config"}  # never touch .json/.csv/.ttl bytes


def normalize_r_scripts(directory):
    """
    1. Rename every *.R file to *.r (FSKX archives use the lower-case extension).
    2. Replace the old names by the new ones in text files, INCLUDING fskx_config.json and
       metaData.json (the old version left fskx_config.json pointing at a file that no
       longer existed, so the manifest listed files missing from the archive).
    3. Normalise line endings of scripts and text files to LF.

    Returns {old filename: new filename}.
    """
    directory = Path(directory)
    mapping = {}
    for fp in sorted(directory.rglob("*")):
        if fp.is_file() and fp.suffix == ".R":
            new = fp.with_suffix(".r")
            # Compare real directory entries: on case-insensitive file systems (macOS, Windows)
            # new.exists() is True for the very file that is being renamed.
            if new.name in {p.name for p in fp.parent.iterdir()}:
                raise ValueError(f"Cannot rename {fp.name}: {new.name} already exists")
            fp.rename(new)
            mapping[fp.name] = new.name

    for fp in directory.rglob("*"):
        if not (fp.is_file() and fp.suffix.lower() in TEXT_SUFFIXES):
            continue
        if fp.name.startswith(".") or "__pycache__" in fp.parts:
            continue
        try:
            content = fp.read_bytes().decode("utf-8")  # bytes: no newline translation (Path.read_text(newline=) is 3.13+ only)
        except UnicodeDecodeError:
            continue
        new_content = content
        for old, new in mapping.items():
            new_content = re.sub(r"(?<![\w.\-/])" + re.escape(old) + r"(?![\w])", new, new_content)
        if fp.suffix.lower() in LINE_ENDING_SUFFIXES:
            new_content = new_content.replace("\r\n", "\n").replace("\r", "\n")
        if new_content != content:
            fp.write_bytes(new_content.encode("utf-8"))
    return mapping


def create_fskx_from_local(local_dir, output_path=None, run_preflight=True):
    """
    Create an FSKX archive from a working directory.

    Returns the absolute Path of the archive. Raises ValueError with a readable message when
    the preflight finds errors.
    """
    local_dir_path = Path(local_dir).resolve()
    if not local_dir_path.is_dir():
        raise ValueError(f"Directory not found: {local_dir_path}")
    if not (local_dir_path / "metaData.json").is_file():
        raise ValueError(
            f"metaData.json not found in {local_dir_path}. "
            "This file is required to determine model parameters and language."
        )

    if output_path is None:
        output_path = local_dir_path.parent / f"{local_dir_path.name}.fskx"
    else:
        output_path = Path(output_path).resolve()
    output_path.parent.mkdir(parents=True, exist_ok=True)
    if local_dir_path in output_path.parents and output_path.suffix.lower() != ".fskx":
        raise ValueError("--output must end in .fskx")

    normalize_r_scripts(local_dir_path)

    if run_preflight:
        rep = preflight.run_preflight(local_dir_path, fix=True)
        rep.print()
        if not rep.ok:
            raise ValueError("preflight found %d error(s); fix them and run again "
                             "(or use --skip-preflight at your own risk)" % len(rep.errors))

    createFSKX(local_dir_path, output_path)
    return output_path


def main():
    parser = argparse.ArgumentParser(
        description="Create an FSKX archive from a local directory of model files."
    )
    parser.add_argument("--local_dir", required=True, metavar="PATH",
                        help="working directory with metaData.json, scripts, data files")
    parser.add_argument("--output", default=None, metavar="PATH",
                        help="where to write the .fskx file "
                             "(default: <parent of local_dir>/<local_dir name>.fskx)")
    parser.add_argument("--skip-preflight", action="store_true",
                        help="do not run the preflight checks (not recommended)")
    args = parser.parse_args()

    try:
        archive = create_fskx_from_local(args.local_dir, args.output,
                                         run_preflight=not args.skip_preflight)
        print(f"Created FSKX: {archive}")
    except Exception as e:  # noqa: BLE001 - one readable line instead of a traceback
        print(f"Error creating FSKX: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
