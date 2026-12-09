"""tools/build_dist.py: the packages and the index the platform's Skills page mirrors."""
import hashlib
import json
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
