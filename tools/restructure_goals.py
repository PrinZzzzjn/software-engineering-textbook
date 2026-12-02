"""把各章「本章学习目标」移出正文，归档为独立文档。

用法：
    python tools/restructure_goals.py --dry-run
    python tools/restructure_goals.py --apply
"""
from __future__ import annotations

import argparse
import re
import shutil
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
SOURCE_DIR = REPO_ROOT / "软件工程实践-2.0"
ARCHIVE = REPO_ROOT / "docs" / "正文删减留存" / "本章学习目标汇编.md"
BACKUP_DIR = REPO_ROOT / "build" / "goals_backup"

CHAPTER_RE = re.compile(r"^#\s*(第\s*\d+\s*章.*)$")
GOAL_HEAD = "## 本章学习目标"
SELF_CHECK_REPLACEMENTS = [
    ("**自检**：回到章首的学习目标，逐条问自己做到了没有——", "**自检**：逐条问自己做到了没有——"),
    ("**自检**：对照本章学习目标逐条检查——", "**自检**：逐条检查——"),
    ("**自检**：对照章首学习目标逐条检查——", "**自检**：逐条检查——"),
]


def chapter_files() -> list[Path]:
    files = sorted(SOURCE_DIR.glob("0[1-9]-*.md"))
    files += sorted(SOURCE_DIR.glob("1[0-9]-*.md"))
    files += sorted(SOURCE_DIR.glob("2[0-4]-*.md"))
    return [f for f in files if not any(w in f.name for w in ("修改版", "副本", "备份"))]


def extract(lines: list[str]) -> tuple[list[str], list[str]]:
    start = None
    for index, line in enumerate(lines):
        if line.strip() == GOAL_HEAD:
            start = index
            break
    if start is None:
        return lines, []
    end = len(lines)
    for index in range(start + 1, len(lines)):
        if lines[index].startswith("## "):
            end = index
            break
    body = lines[:start] + lines[end:]
    section = lines[start + 1:end]
    while section and not section[0].strip():
        section.pop(0)
    while section and not section[-1].strip():
        section.pop()
    return body, section


def collapse(text: str) -> str:
    return re.sub(r"\n{3,}", "\n\n", text).rstrip() + "\n"


def process(path: Path) -> dict:
    text = path.read_text(encoding="utf-8")
    lines = text.splitlines()
    match = CHAPTER_RE.match(lines[0].strip())
    title = match.group(1).strip() if match else path.stem
    body, section = extract(lines)
    new_text = collapse("\n".join(body))
    for old, new in SELF_CHECK_REPLACEMENTS:
        new_text = new_text.replace(old, new)
    return {"path": path, "title": title, "section": section, "text": new_text}


def main(argv=None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args(argv)
    if not args.dry_run and not args.apply:
        parser.error("use --dry-run or --apply")

    results = [process(path) for path in chapter_files()]
    print(f"章数 {len(results)}；抽出学习目标 {sum(len(r['section']) for r in results)} 行")
    for result in results:
        print(f"  {result['path'].name}: {len(result['section'])} 行")
    if args.dry_run:
        print(f"archive: {ARCHIVE.relative_to(REPO_ROOT)}")
        return 0

    BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    for result in results:
        shutil.copy2(result["path"], BACKUP_DIR / result["path"].name)
    parts = [
        "# 本章学习目标汇编（正文删减留存）",
        "",
        "> 2026-11-30 按正文修订要求，从 24 章正文中移出「本章学习目标」，保留原文，供备课、导学与检查使用。",
        "> 章节顺序与正文一致。",
        "",
    ]
    for result in results:
        if not result["section"]:
            continue
        parts += [f"## {result['title']}", ""]
        parts += result["section"]
        parts += ["", "---", ""]
    ARCHIVE.parent.mkdir(parents=True, exist_ok=True)
    ARCHIVE.write_bytes(("\n".join(parts).rstrip() + "\n").encode("utf-8"))
    for result in results:
        result["path"].write_text(result["text"], encoding="utf-8")
    print(f"备份：{BACKUP_DIR}")
    print(f"归档：{ARCHIVE}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
