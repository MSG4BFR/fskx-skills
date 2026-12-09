# FSKX skills for Claude Desktop

One plugin with all the skills that create FSKX files for the FSKX platform and FSK-Lab:

- `fskx-creation` - builds a valid FSKX file from a scientific paper and, if you have it, your model code.
- `scientific-paper-extraction` - writes the FSKX metadata (`metaData.json`) from a paper; used by `fskx-creation`.

Both skills are in this one plugin on purpose: Claude Desktop gives every plugin its own folder, so a skill can
only find its sibling skill when they are installed together.

Use: give Claude the paper (PDF) and, if you have it, your model code, for example
"Create an FSKX file from this paper and my model code. Follow the skills strictly: read every file they refer to
and list every step you skipped or deviated from in your report."

Source, examples and issue tracker: https://github.com/MSG4BFR/fskx-skills
