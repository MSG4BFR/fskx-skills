#!/usr/bin/env python3
"""Build the downloadable skill packages and their index.

    python tools/build_dist.py [--out dist] [--commit <sha>] [--date YYYY-MM-DD]

Every top-level folder that contains a SKILL.md is a skill. For each one this writes
`<out>/<name>.skill` (a zip with the skill folder as its single top-level folder, the format Claude
accepts) and, once, `<out>/index.json` listing them. Adding a skill = adding a folder; nothing else.

The zips are reproducible (sorted entries, fixed timestamps), so the same sources give the same sha256.
The Skills page of the FSKX platform mirrors exactly these files and checks the sha256 of each one.
"""
import argparse
import hashlib
import json
import re
import subprocess
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKIP_DIRS = {"__pycache__", ".pytest_cache", ".git", ".venv", "node_modules"}
SKIP_FILES = {".DS_Store"}
SKILL_NAME = re.compile(r"^[a-z0-9][a-z0-9-]{0,62}$")  # also the file name: no path tricks possible
FIXED_TIME = (2020, 1, 1, 0, 0, 0)


def frontmatter(skill_md: Path) -> dict:
    """name / description from the YAML frontmatter (only the two keys we need, plain or folded `>` text)."""
    text = skill_md.read_text(encoding="utf-8")
    m = re.match(r"^---\n(.*?)\n---\n", text, re.S)
    if not m:
        raise ValueError(f"{skill_md}: no frontmatter")
    out, key, buf = {}, None, []
    for line in m.group(1).splitlines():
        km = re.match(r"^([A-Za-z_-]+):\s*(.*)$", line)
        if km and not line.startswith(" "):
            if key:
                out[key] = " ".join(buf).strip()
            key, rest = km.group(1), km.group(2).strip()
            buf = [] if rest in (">", "|", ">-", "|-") else [rest]
        elif key:
            buf.append(line.strip())
    if key:
        out[key] = " ".join(buf).strip()
    for needed in ("name", "description"):
        if not out.get(needed):
            raise ValueError(f"{skill_md}: frontmatter has no {needed}")
    return out


def skill_folders():
    return sorted(p for p in ROOT.iterdir() if p.is_dir() and (p / "SKILL.md").is_file())


def build_one(folder: Path, out_dir: Path) -> Path:
    target = out_dir / f"{folder.name}.skill"
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as z:
        for path in sorted(folder.rglob("*")):
            rel = path.relative_to(ROOT)
            if path.is_dir() or SKIP_DIRS & set(rel.parts) or path.name in SKIP_FILES or path.suffix == ".pyc":
                continue
            info = zipfile.ZipInfo(rel.as_posix(), FIXED_TIME)
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = (0o755 if path.stat().st_mode & 0o111 else 0o644) << 16
            z.writestr(info, path.read_bytes())
    return target


def git(*args) -> str:
    try:
        return subprocess.check_output(["git", "-C", str(ROOT), *args], text=True).strip()
    except Exception:
        return ""


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", default=str(ROOT / "dist"))
    ap.add_argument("--commit", default=git("rev-parse", "HEAD"))
    ap.add_argument("--date", default=git("log", "-1", "--format=%cs"))
    a = ap.parse_args()

    out_dir = Path(a.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    for old in out_dir.glob("*.skill"):
        old.unlink()  # a removed skill must disappear from the index and the release

    skills = []
    for folder in skill_folders():
        meta = frontmatter(folder / "SKILL.md")
        if meta["name"] != folder.name or not SKILL_NAME.match(folder.name):
            print(f"error: {folder.name}: frontmatter name '{meta['name']}' must equal the folder name "
                  f"and match {SKILL_NAME.pattern}", file=sys.stderr)
            return 1
        data = build_one(folder, out_dir).read_bytes()
        skills.append({
            "name": folder.name,
            "file": f"{folder.name}.skill",
            "description": meta["description"],
            "sizeBytes": len(data),
            "sha256": hashlib.sha256(data).hexdigest(),
        })
    if not skills:
        print("error: no skill folders found", file=sys.stderr)
        return 1
    index = {"schemaVersion": 1, "commit": a.commit, "date": a.date, "skills": skills}
    (out_dir / "index.json").write_text(json.dumps(index, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    for s in skills:
        print(f"{s['file']:42} {s['sizeBytes']:>9} bytes  {s['sha256'][:12]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
