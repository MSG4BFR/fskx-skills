from typing import Dict, Union
from urllib.parse import urlparse
import json
from queue import Full
import libsbml
from pathlib import Path
import libsedml
import os
from xml.etree import ElementTree as ET
import xml.dom.minidom

from io import BytesIO
import urllib.parse
import xml.sax.saxutils
import shutil
import zipfile
import io
import html
import re
import tempfile

from concurrent.futures import ThreadPoolExecutor
from pymetadata.console import console
from pymetadata.omex import EntryFormat, ManifestEntry, Omex, Manifest
def get_uris(major: int, minor: int, patch: int) -> Dict[str, str]:
    """
    Return a dictionary of URIs for a given version.

    Keys to URIs for each version:
    - 1.0.0, 1.0.2, 1.0.3: r, zip
    - 1.0.4-7: zip, tgz, tar_gz, r, pmf, sbml, matlab, php
    - 1.0.8-9: zip, tgz, tar_gz, r, pmf, sbml, json, matlab, php, plain, rdata
    - 1.0.10: zip, tgz, tar_gz, r, pmf, sbml, json, matlab, php, plain, rdata, csv
    - 1.0.11: zip, tgz, tar_gz, r, pmf, sbml, json, matlab, php, plain, rdata, csv, sedml
    - 1.0.12: zip, tgz, tar_gz, r, pmf, sbml, json, matlab, php, plain, rdata, csv, sedml, xlsx, bmp, jpeg, tiff, png
    """
    uris: Dict[str, str] = {}

    if major == 1 and minor == 0 and (patch == 0 or patch == 2 or patch == 3):
        uris["r"] = "http://www-r-project.org"
        uris["zip"] = "http://www.iana.org/assignments/media-types/application/zip"
    elif major == 1 and minor == 0 and (patch == 4 or patch == 5 or patch == 6 or patch == 7):
        uris["zip"] = "http://purl.org/NET/mediatypes/application/zip"
        uris["tgz"] = "http://purl.org/NET/mediatypes/application/x-tgz"
        uris["tar_gz"] = "http://purl.org/NET/mediatypes/application/x-tar.gz"
        uris["r"] = "http://purl.org/NET/mediatypes/application/r"
        uris["pmf"] = "http://purl.org/NET/mediatypes/application/x-pmf"
        uris["sbml"] = "http://purl.org/NET/mediatypes/application/sbml+xml"
        uris["matlab"] = "http://purl.org/NET/mediatypes/text/x-matlab"
        uris["php"] = "http://purl.org/NET/mediatypes/text/x-php"
    elif major == 1 and minor == 0 and (patch == 8 or patch == 9):
        uris["zip"] = "http://purl.org/NET/mediatypes/application/zip"
        uris["tgz"] = "http://purl.org/NET/mediatypes/application/x-tgz"
        uris["tar_gz"] = "http://purl.org/NET/mediatypes/application/x-tar.gz"
        uris["r"] = "http://purl.org/NET/mediatypes/application/r"
        uris["pmf"] = "http://purl.org/NET/mediatypes/application/x-pmf"
        uris["sbml"] = "http://purl.org/NET/mediatypes/application/sbml+xml"
        uris["json"] = "https://wwww.iana.org/assignments/media-types/application/json"
        uris["matlab"] = "http://purl.org/NET/mediatypes/text/x-matlab"
        uris["php"] = "http://purl.org/NET/mediatypes/text/x-php"
        uris["plain"] = "http://purl.org/NET/mediatypes/text-xplain"
        uris["rdata"] = "http://purl.org/NET/mediatypes/text/x-RData"
    elif major == 1 and minor == 0 and patch == 10:
        uris["zip"] = "http://purl.org/NET/mediatypes/application/zip"
        uris["tgz"] = "http://purl.org/NET/mediatypes/application/x-tgz"
        uris["tar_gz"] = "http://purl.org/NET/mediatypes/application/x-tar.gz"
        uris["r"] = "http://purl.org/NET/mediatypes/application/r"
        uris["pmf"] = "http://purl.org/NET/mediatypes/application/x-pmf"
        uris["sbml"] = "http://purl.org/NET/mediatypes/application/sbml+xml"
        uris["json"] = "https://www.iana.org/assignments/media-types/application/json"
        uris["matlab"] = "http://purl.org/NET/mediatypes/text/x-matlab"
        uris["php"] = "http://purl.org/NET/mediatypes/text/x-php"
        uris["plain"] = "http://purl.org/NET/mediatypes/text-xplain"
        uris["rdata"] = "http://purl.org/NET/mediatypes/text/x-RData"
        uris["csv"] = "https://www.iana.org/assignments/media-types/text/csv"
    elif major == 1 and minor == 0 and patch == 11:
        uris["zip"] = "http://purl.org/NET/mediatypes/application/zip"
        uris["tgz"] = "http://purl.org/NET/mediatypes/application/x-tgz"
        uris["tar_gz"] = "http://purl.org/NET/mediatypes/application/x-tar.gz"
        uris["r"] = "http://purl.org/NET/mediatypes/application/r"
        uris["pmf"] = "http://purl.org/NET/mediatypes/application/x-pmf"
        uris["sbml"] = "http://purl.org/NET/mediatypes/application/sbml+xml"
        uris["json"] = "https://www.iana.org/assignments/media-types/application/json"
        uris["matlab"] = "http://purl.org/NET/mediatypes/text/x-matlab"
        uris["php"] = "http://purl.org/NET/mediatypes/text/x-php"
        uris["plain"] = "http://purl.org/NET/mediatypes/text-xplain"
        uris["rdata"] = "http://purl.org/NET/mediatypes/text/x-RData"
        uris["csv"] = "https://www.iana.org/assignments/media-types/text/csv"
        uris["sedml"] = "http://identifiers.org/combine.specifications/sed-ml"
    elif major == 1 and minor == 0 and patch == 12:
        uris["ttl"] = "http://purl.org/NET/mediatypes/text/turtle"
        #uris["zip"] = "http://purl.org/NET/mediatypes/application/zip"
        uris["tgz"] = "http://purl.org/NET/mediatypes/application/x-tgz"
        uris["tar_gz"] = "http://purl.org/NET/mediatypes/application/x-tar.gz"
        uris["r"] = "http://purl.org/NET/mediatypes/application/r"
        uris["py"] = "http://purl.org/NET/mediatypes/application/python"
        uris["pmf"] = "http://purl.org/NET/mediatypes/application/x-pmf"
        uris["sbml"] = "http://purl.org/NET/mediatypes/application/sbml+xml"
        uris["json"] = "https://www.iana.org/assignments/media-types/application/json"
        uris["matlab"] = "http://purl.org/NET/mediatypes/text/x-matlab"
        uris["php"] = "http://purl.org/NET/mediatypes/text/x-php"
        uris["plain"] = "http://purl.org/NET/mediatypes/text-xplain"
        uris["rdata"] = "http://purl.org/NET/mediatypes/text/x-RData"
        uris["csv"] = "https://www.iana.org/assignments/media-types/text/csv"
        uris["sedml"] = "http://identifiers.org/combine.specifications/sed-ml"
        uris["xlsx"] = "https://www.iana.org/assignments/media-types/application/vnd.ms-excel"
        # Image URIs
        uris["bmp"] = "https://www.iana.org/assignments/media-types/image/bmp"
        uris["jpeg"] = "https://www.iana.org/assignments/media-types/image/jpeg"
        uris["tiff"] = "https://www.iana.org/assignments/media-types/image/tiff"
        uris["png"] = "http://purl.org/NET/mediatypes/image/png"
        uris["octave"] = "http://purl.org/NET/mediatypes/text/x-octave"

    return uris


def list_files_with_extension(directory, extension):
    # Create a Path object for the directory
    directory_path = Path(directory / "simulations")
    # if directory path does not exist return empty list
    if not directory_path.exists():
        return []
    # Use a list comprehension to filter files by extension
    files = [str(file) for file in directory_path.glob(f'*{extension}') if file.name != f"defaultSimulation.{extension}"]
    return files


# SEDML

def createSEDML(metadata, languageWrittenIn, model_dir:Path):
    # Read session config
    session_config = read_session_config(model_dir)
    modelMath = metadata.get("modelMath", {})
    parameters = modelMath.get("parameter", [])
    json_data = modelMath
    # Create a new SED-ML document
    sedml_doc = libsedml.SedDocument(1, 1)

    # Add the SelectedSimulation annotation
    sedml_doc.appendAnnotation("<SelectedSimulation>0</SelectedSimulation>")

    # Create a steady-state simulation
    steady_state = sedml_doc.createSteadyState()
    steady_state.setId("steadyState")
    steady_state.setName("")

    # Add the sourceScript annotation for the steady-state simulation
    steady_state.appendAnnotation(f"<sourceScript language=\"https://iana.org/assignments/mediatypes/text/x-{languageWrittenIn}\" src=\"./param.{languageWrittenIn}\"/>")

    # Set the algorithm for the steady-state simulation
    algorithm = steady_state.createAlgorithm()
    algorithm.setKisaoID(" ")

    # Create the defaultsimulation model
    model = sedml_doc.createModel()
    model.setId("defaultSimulation")
    model.setLanguage(f"https://iana.org/assignments/mediatypes/text/x-{languageWrittenIn}")
    model_script_name = session_config["mainScript"]
    if model_script_name:
        model.setSource(model_script_name)
    else:
        model.setSource(f"model.{languageWrittenIn}")

    # Set model parameters (classification case-insensitive; value always written as text)
    for param in json_data["parameter"]:
        if str(param.get("classification", "")).upper() in ("INPUT", "CONSTANT"):
            if param.get("value") is None:
                raise ValueError(f"INPUT or CONSTANT parameter value missing for: {param.get('id')}")
            change = model.createChangeAttribute()
            change.setTarget(param["id"])
            change.setNewValue(str(param["value"]))




    model_files = list_files_with_extension(model_dir, languageWrittenIn)
    # Define separators for different languages
    separator = '<-'
    if languageWrittenIn == 'py':
        separator = '='
    elif languageWrittenIn == 'm':  # Octave
        separator = '='
    else:  # R
        separator = '<-'
    for model_file in model_files:
        model = sedml_doc.createModel()
        model.setId(Path(model_file).stem)
        model.setLanguage(f"https://iana.org/assignments/mediatypes/text/x-{languageWrittenIn}")
        model.setSource(model_file)

        # Read parameter values from the model scenario file
        with open(model_file, "r") as f:
            model_params = f.read().splitlines()

        for param in json_data["parameter"]:
            if str(param.get("classification", "")).upper() in ("INPUT", "CONSTANT"):
                id_re = re.compile(r"^" + re.escape(param["id"]) + r"\s*" + re.escape(separator))
                param_value = next((line.split(separator, 1)[1].strip() for line in model_params if id_re.match(line)), param.get("value", ""))
                change = model.createChangeAttribute()
                change.setTarget(param["id"])
                change.setNewValue(param_value)

    # Create tasks
    for model in sedml_doc.getListOfModels():
        task = sedml_doc.createTask()
        task.setId(f"task_{model.getId()}")
        task.setModelReference(model.getId())
        task.setSimulationReference("steadyState")

    # Create data generators
    for param in json_data["parameter"]:
        if str(param.get("classification", "")).upper() == "OUTPUT":
            data_generator = sedml_doc.createDataGenerator()
            data_generator.setId(param["id"])
            data_generator.setName(param.get("name", param["id"]))
            variable = data_generator.createVariable()
            variable.setId(param["id"])
            variable.setTaskReference(f"task_{sedml_doc.getListOfModels()[0].getId()}")
            variable.setModelReference(sedml_doc.getListOfModels()[0].getId())
            variable.setSymbol(f"urn:sedml:symbol:{param['id']}")
            data_generator.setMath(libsedml.parseFormula(param["id"]))

    # Create a listOfOutputs section

    plot2d = sedml_doc.createPlot2D()
    plot2d.setId("plot1")
    plot2d.setName("")
    vis_script_name = session_config["visualizationScript"]
    if vis_script_name:
        plot2d.appendAnnotation(f"<sourceScript language=\"https://iana.org/assignments/mediatypes/text/x-{languageWrittenIn}\" src=\"./{vis_script_name}\"/>")
    else:
        plot2d.appendAnnotation(f"<sourceScript language=\"https://iana.org/assignments/mediatypes/text/x-{languageWrittenIn}\" src=\"./visualization.{languageWrittenIn}\"/>")


    # Write the SED-ML file
    writer = libsedml.SedWriter()
    # Write the SED_ML document to a file
    sedml_tempfile = str(model_dir / "sim.sedml")
    writer.writeSedML(sedml_doc, sedml_tempfile)



# Create a SBML File from Metadata
def createSBML(parameters, model_dir:Path):

    # Create a new SBML document
    document = libsbml.SBMLDocument(3, 1)
    model = document.createModel()
    model.setId("model")
    # Add the fsk namespace
    model = document.getModel()

    xmlns = libsbml.XMLNamespaces()
    xmlns.add("http://www.sbml.org/sbml/level3/version1/core", "")
    xmlns.add("https://foodrisklabs.bfr.bund.de/wp-content/uploads/2017/01/FSK-ML_guidance_document_021216.pdf", "fsk")
    document.setNamespaces(xmlns)

    # Add parameters to the model
    for param in parameters:
        parameter = model.createParameter()
        parameter.setId(param["id"])
        parameter.setName(param.get("name", param["id"]))
        parameter.setConstant(False)


        # Add annotations (the value is attribute-escaped: STRING/FILE values contain quotes)
        if param.get("value",None) != None:
            value_attr = xml.sax.saxutils.quoteattr(str(param["value"]))
            annotation = libsbml.XMLNode.convertStringToXMLNode(f"""
        <annotation>
        <fsk:parameter value={value_attr}/>
        </annotation>
        """, xmlns)
            if annotation is None:
                raise ValueError(f"Could not write the SBML annotation of parameter {param['id']}")
            parameter.setAnnotation(annotation)

    # Write the SBML document to a file
    sbml_tempfile = model_dir / "model.sbml"
    libsbml.writeSBMLToFile(document, str(sbml_tempfile))


# RDF Metadata


def createRDF(model_dir,languageWrittenIn):
    session_config = read_session_config(model_dir)
    model_script_name = session_config["mainScript"]
    if not model_script_name:
        model_script_name = f"model.{languageWrittenIn}"
    vis_script_name = session_config["visualizationScript"]
    if not vis_script_name:
        vis_script_name = f"visualization.{languageWrittenIn}"
    readme_name = session_config["readme"]
    if not readme_name:
        readme_name = "README.txt"
    # Create the root element
    root = ET.Element('rdf:RDF', {
        'xmlns:rdf': 'http://www.w3.org/1999/02/22-rdf-syntax-ns#',
        'xmlns:dcterms': 'http://purl.org/dc/terms/',
        'xmlns:vCard': 'http://www.w3.org/2006/vcard/ns#'
    })

    # Add the description for conformsTo
    description = ET.SubElement(root, 'rdf:Description', {'rdf:about': '.'})
    conformsTo = ET.SubElement(description, 'dcterms:conformsTo')
    conformsTo.text = '2.0'

    # Add descriptions for different file types
    file_types = {
        f'/{vis_script_name}': 'visualizationScript',
        '/workspace.RData': 'workspace',
        f'/{model_script_name}': 'modelScript',
        f'/{readme_name}': 'readme'
    }

    for file_path, file_type in file_types.items():
        description = ET.SubElement(root, 'rdf:Description', {'rdf:about': file_path})
        file_type_element = ET.SubElement(description, 'dc:type', {'xmlns:dc': 'http://purl.org/dc/elements/1.1/'})
        file_type_element.text = file_type

    # Create the XML tree and write it to a file with formatting
    tree = ET.ElementTree(root)
    xml_string = ET.tostring(root, encoding='utf-8')
    parsed_xml = xml.dom.minidom.parseString(xml_string)
    pretty_xml = parsed_xml.toprettyxml(indent="  ")

    with open(str(model_dir / 'metadata.rdf'), 'w', encoding='utf-8') as f:
        f.write(pretty_xml)




def createFSKX(model_dir:Path, archive_path:Path):

    # Read session config
    session_config = read_session_config(model_dir)

    metadata = getModelMetadata(model_dir / "metaData.json")
    languageWrittenIn = getLanguageWrittenIn(metadata)
    if languageWrittenIn.startswith("r"):
        format_key = "r"
    elif languageWrittenIn.startswith("py"):
        format_key = "py"
    elif languageWrittenIn.startswith("m"):
        format_key = "octave"
    else:
        format_key = "r"

    uris = get_uris(1,0,12)


    # Create a list of ManifestEntry objects
    entries = [
        ManifestEntry(location=".", format="http://identifiers.org/combine.specifications/omex"),
        ManifestEntry(location="./manifest.xml", format="http://identifiers.org/combine.specifications/omex-manifest")

    ]

    # Create a Manifest instance with the entries
    manifest = Manifest(entries=entries)

    # Create an Omex instance with the Manifest
    omex = Omex()
    omex.manifest = manifest

    # MODEL METADATA
    omex.add_entry(
        entry=ManifestEntry(
            location="./metaData.json",
            format=uris.get("json"),
            master=False,
        ),
        entry_path=model_dir / "metaData.json",
    )


    # SED-ML
    createSEDML(metadata,languageWrittenIn,model_dir)
    omex.add_entry(
        entry=ManifestEntry(
            location="./sim.sedml",
            format=uris.get("sedml"), #EntryFormat.SEDML,
            master=False,
        ),
        entry_path=model_dir / "sim.sedml",
    )
    # Model SBML
    modelMath = metadata.get("modelMath", {})
    parameters = modelMath.get("parameter", [])
    createSBML(parameters,model_dir)
    omex.add_entry(
        entry=ManifestEntry(
            location="./model.sbml",
            format=uris.get("sbml"),#EntryFormat.SBML,
            master=False,
        ),
        entry_path=model_dir / "model.sbml",
    )
    # Add model script

    #model_script_path = model_dir / f"model.{languageWrittenIn}"
    model_script_name = session_config["mainScript"]
    if not model_script_name:
        model_script_name = f"model.{languageWrittenIn}"
    if model_script_name:
        model_script_path = model_dir / model_script_name
        if not model_script_path.exists():
            raise FileNotFoundError(f"Model script {model_script_name} not found in {model_dir}")
        omex.add_entry(
            entry=ManifestEntry(
                location=model_script_name,
                format=uris.get(format_key),#"text/x-r-source",  # Use "text/plain" if you want a more generic type
                master=True,
            ),
            entry_path=model_script_path,
        )


    # Add visualization script
    # Add visualization script using the mapping from session config
    vis_script_name = session_config["visualizationScript"]
    if not vis_script_name:
        vis_script_name = f"visualization.{languageWrittenIn}"
    if vis_script_name:
        vis_script_path = model_dir / vis_script_name
        if not vis_script_path.exists():
            with open(vis_script_path, "w") as f:
                f.write("")
        omex.add_entry(
            entry=ManifestEntry(
                location=vis_script_name,
                format=uris.get(format_key),
                master=True,
            ),
            entry_path=vis_script_path,
        )


    # add Metadata RDF
    createRDF(model_dir,languageWrittenIn)
    #rdf_path = str(model_dir / "metadata.rdf")
    omex.add_entry(
        entry=ManifestEntry(
            location="./metadata.rdf",
            format="http://identifiers.org/combine.specifications/omex-metadata",
            master=False,
        ),
        entry_path= model_dir / "metadata.rdf",
    )

    # README
    # Add README if specified in session config
    readme_name = session_config["readme"]
    if not readme_name:
        readme_name = "README.txt"
    if readme_name:
        readme_path = model_dir / readme_name
        if not readme_path.exists():
            with open(readme_path, "w") as f:
                f.write("## FSK-Lab\nThis model is made available in the FSK-ML format, i.e. as .fskx file.To execute the model or to perform model-based predictions it is recommended to use the software FSK-Lab. FSK-Lab is an open-source extension of the open-source data analytics platform KNIME. To install FSK-Lab follow the installation instructions available at: https://foodrisklabs.bfr.bund.de/fsk-lab_de/. Once FSK-Lab is installed a new KNIME workflow should be created and the \"FSKX Reader\" node should be dragged into it. This \"FSKX Reader\" node can be configured to read in the given \".fskx\" file. To perform a model-based prediction connect the out-port of the \"FSKX Reader\" node with the \"FSK Simulation Configurator JS\" node to adjust if necessary input parameters and store this into a user defined simulation setting, After that connect the output port with the input of a FSK Runner node that perform the simulation and look at the results at the node's outport.\n##FSK-Lab")

        omex.add_entry(
            entry=ManifestEntry(
                location=f"./{readme_name}",
                format="http://purl.org/NET/mediatypes/text-xplain",
                master=False,
            ),
            entry_path= readme_path,
        )
    # PACKAGES JSON
    packages_path = model_dir / "packages.json"
    if not packages_path.exists():
        p = {
                "Language": "Python 3.9" if languageWrittenIn == "py" else "R 4.3" if languageWrittenIn == "r" else "Octave 9",
                "PackageList": []
        }
        with open(packages_path, "w") as f:
            json.dump(p,f)
    omex.add_entry(
        entry=ManifestEntry(
            location="./packages.json",
            format=uris.get("json"),
            master=False,
        ),
        entry_path=packages_path,
    )

    # Workspace RData
    workspace_path = model_dir / "workspace.RData"
    if not workspace_path.exists():
        workspace_path.touch()
    omex.add_entry(
        entry=ManifestEntry(
            location="./workspace.RData",
            format=uris.get("rdata"),
            master=False,
        ),
        entry_path= workspace_path,
    )

    # Resource Files
    add_files_recursively(omex, model_dir, model_dir, uris, languageWrittenIn, model_script_name, vis_script_name, readme_name)

    omex.to_omex(archive_path)
    # Clean Omex temp folder:
    if omex._tmp_dir and omex._tmp_dir.exists():
        shutil.rmtree(omex._tmp_dir)
    decode_filenames_in_archive(archive_path)

def add_files_recursively(omex, base_dir, current_dir, uris, languageWrittenIn, model_script_name, vis_script_name, readme_name):
    for item in sorted(current_dir.iterdir()):
        if item.name.startswith(".") or item.name == "__pycache__" or item.suffix.lower() == ".fskx":
            continue  # .DS_Store, .git, caches and archives built earlier are not model resources
        if item.is_file() and item.name not in ["manifest.xml", "metaData.json", "sim.sedml", "model.sbml", f"{model_script_name}", f"{vis_script_name}", "metadata.rdf", f"{readme_name}", "packages.json", "workspace.RData", "fskx_config.json"]:
            file_extension = item.suffix[1:].lower()
            file_format = uris.get(file_extension, "https://knime.bfr.berlin/mediatypes/resourceFile")
            encoded_file_name = xml.sax.saxutils.escape(item.name)
            omex.add_entry(
                entry=ManifestEntry(
                    location=f"{current_dir.relative_to(base_dir)}/{encoded_file_name}",
                    format=file_format,
                    master=False,
                ),
                entry_path=item,
            )
        elif item.is_dir():
            add_files_recursively(omex, base_dir, item,  uris, languageWrittenIn, model_script_name, vis_script_name, readme_name)

def decode_filenames_in_archive(archive_path: Path):
    # Create a temporary directory to extract the files
    temp_dir = Path(tempfile.mkdtemp(prefix="fskx_decode_"))

    # Extract the files from the archive
    with zipfile.ZipFile(archive_path, "r") as zip_ref:
        zip_ref.extractall(temp_dir)

    # Rename the files with decoded names
    for file_path in temp_dir.rglob("*"):
        if file_path.is_file():
            decoded_name = html.unescape(file_path.name)
            new_path = file_path.with_name(decoded_name)
            file_path.rename(new_path)

    # Recreate the archive with the updated filenames
    with zipfile.ZipFile(archive_path, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as zip_ref:
        for file_path in temp_dir.rglob("*"):
            if file_path.is_file():
                arcname = file_path.relative_to(temp_dir)
                zip_ref.write(file_path, arcname)

    # Remove the temporary directory
    shutil.rmtree(temp_dir)
# PATHS & VARIABLES
uris = get_uris(1,0,12)
#print(os.getcwd())
#BASE_DIR: Path = Path(os.getcwd())
#MODEL_DIR=BASE_DIR / "model_dir"
#ARCHIVE_PATH= MODEL_DIR / "archive.fskx"

# Load metadata to determine the scripting language
#metadata_path = MODEL_DIR / "metaData.json"
def getModelMetadata(metadata_path:Path):
    with open(metadata_path) as metadata_file:
        metadata = json.load(metadata_file)
    return metadata
def getLanguageWrittenIn(metadata):

    # Get 'generalInformation' dictionary safely with a default of an empty dict if not found.
    general_info = metadata.get("generalInformation", {})

    # Get 'languageWrittenIn' with a default value of 'r' if not found, and convert it to lower case.
    language = general_info.get("languageWrittenIn", "r").lower()
    if language.startswith("r"):
        return "r"
    elif language.startswith("py"):
        return "py"
    elif language.startswith("octave"):
        return "m"  # Octave uses .m file extension
    return "r"  # default to R

#metadata = getModelMetadata(MODEL_DIR / "metaData.json")

#print(uris.get("r"))
#print(getLanguageWrittenIn(metadata))
#ARCHIVE_PATH= MODEL_DIR / "archive.fskx"




def read_session_config(model_dir: Path) -> dict:
    """Read and parse the fskx_config.json file with fallbacks for empty values."""
    # Default values
    defaults = {
        "mainScript": None,
        "visualizationScript": None,
        "readme": None,
        "paper": None
    }

    config_path = model_dir / "fskx_config.json"
    if not config_path.exists():
        return defaults

    with open(config_path) as f:
        config = json.load(f)

    # Clean and validate the config values
    cleaned_config = {}
    for key, default_value in defaults.items():
        value = config.get(key, default_value)
        # Replace empty strings with default values
        cleaned_config[key] = value.strip() if isinstance(value, str) and value.strip() else default_value

    return cleaned_config
