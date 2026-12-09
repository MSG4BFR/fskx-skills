"""tools/build_dist.py: the packages and the index the platform's Skills page mirrors."""
import hashlib
import json
import re
import subprocess
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TOOL = ROOT / "tools" / "build_dist.py"


def build(out: Path):
    r = subprocess.run([sys.executable, str(TOOL), "--out", str(out), "--commit", "abc", "--date", "2026-01-02"],
                       capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr
    return json.loads((out / "index.json").read_text(encoding="utf-8"))


def test_every_skill_folder_is_listed_with_matching_sha256(tmp_path):
    index = build(tmp_path)
    names = {s["name"] for s in index["skills"]}
    assert names == {p.parent.name for p in ROOT.glob("*/SKILL.md")}
    assert index["schemaVersion"] == 1 and index["commit"] == "abc" and index["date"] == "2026-01-02"
    for s in index["skills"]:
        data = (tmp_path / s["file"]).read_bytes()
        assert s["file"] == f"{s['name']}.skill"
        assert s["sizeBytes"] == len(data)
        assert s["sha256"] == hashlib.sha256(data).hexdigest()
        assert s["description"]


def test_skill_file_is_a_zip_with_one_top_level_folder(tmp_path):
    for s in build(tmp_path)["skills"]:
        with zipfile.ZipFile(tmp_path / s["file"]) as z:
            names = z.namelist()
        assert f"{s['name']}/SKILL.md" in names
        assert {n.split("/")[0] for n in names} == {s["name"]}
        assert not [n for n in names if "__pycache__" in n or n.endswith(".pyc") or ".DS_Store" in n]


def test_build_is_reproducible(tmp_path):
    a = build(tmp_path / "a")
    b = build(tmp_path / "b")
    assert a == b


def test_removed_skill_disappears_from_output(tmp_path):
    (tmp_path / "old.skill").write_bytes(b"stale")
    build(tmp_path)
    assert not (tmp_path / "old.skill").exists()


def test_desktop_plugin_contains_all_skills_in_one_plugin(tmp_path):
    """Claude Desktop installs every uploaded .skill as its own plugin; skills that call each other must share one."""
    index = build(tmp_path)
    plugin = index["plugin"]
    data = (tmp_path / plugin["file"]).read_bytes()
    assert plugin["file"] == "fskx-creation-plugin.plugin"
    assert plugin["sizeBytes"] == len(data) and plugin["sha256"] == hashlib.sha256(data).hexdigest()
    assert plugin["skills"] == [s["name"] for s in index["skills"]]
    with zipfile.ZipFile(tmp_path / plugin["file"]) as z:
        names = z.namelist()
        manifest = json.loads(z.read(".claude-plugin/plugin.json"))
    assert ".claude-plugin/plugin.json" in names and "README.md" in names
    # contents at the zip root: no wrapper folder
    assert {n.split("/")[0] for n in names} == {".claude-plugin", "README.md", "skills"}
    for s in index["skills"]:
        assert f"skills/{s['name']}/SKILL.md" in names
    assert re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", manifest["name"])           # kebab-case
    assert re.fullmatch(r"\d+\.\d+\.\d+", manifest["version"])                   # semver
    assert manifest["description"] and manifest["author"]["name"]


def test_plugin_has_the_same_skill_files_as_the_skill_packages(tmp_path):
    index = build(tmp_path)
    with zipfile.ZipFile(tmp_path / index["plugin"]["file"]) as pz:
        in_plugin = {n[len("skills/"):] for n in pz.namelist() if n.startswith("skills/")}
    in_skills = set()
    for s in index["skills"]:
        with zipfile.ZipFile(tmp_path / s["file"]) as z:
            in_skills |= set(z.namelist())
    assert in_plugin == in_skills


def test_stale_plugin_file_is_removed(tmp_path):
    (tmp_path / "old-plugin.plugin").write_bytes(b"stale")
    build(tmp_path)
    assert not (tmp_path / "old-plugin.plugin").exists()


def test_skills_extracted_from_the_plugin_work_and_are_siblings(tmp_path):
    """What Claude Desktop unpacks: skills/<name>/ side by side; the skill's scripts run from there."""
    import shutil
    index = build(tmp_path / "dist")
    root = tmp_path / "unpacked"
    with zipfile.ZipFile(tmp_path / "dist" / index["plugin"]["file"]) as z:
        z.extractall(root)
    assert (root / "skills" / "fskx-creation" / "SKILL.md").is_file()
    assert (root / "skills" / "scientific-paper-extraction" / "SKILL.md").is_file()
    work = tmp_path / "work"
    shutil.copytree(ROOT / "examples" / "rubio-2018-hhp-chorizo-python", work, ignore=shutil.ignore_patterns("*.fskx"))
    r = subprocess.run([sys.executable, str(root / "skills" / "fskx-creation" / "scripts" / "preflight.py"),
                        "--local_dir", str(work)], capture_output=True, text=True)
    assert r.returncode == 0 and "NOT checked against the schema" not in r.stdout + r.stderr, r.stdout + r.stderr
