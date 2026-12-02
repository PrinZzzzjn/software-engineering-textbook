"""正文结构迁移：移出示范例题与课堂活动块，独立习题改名思考题。

用法：
    python tools/restructure_body.py --dry-run
    python tools/restructure_body.py --apply
"""
from __future__ import annotations

import argparse
import re
import shutil
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
SOURCE_DIR = REPO_ROOT / "软件工程实践-2.0"
ARCHIVE_DIR = REPO_ROOT / "docs" / "正文删减留存"
BACKUP_DIR = REPO_ROOT / "build" / "restructure_backup"

CHAPTER_RE = re.compile(r"^#\s*(第\s*\d+\s*章.*)$")
EXERCISE_HEADING = "## 独立习题"
NEW_EXERCISE_HEADING = "## 思考题"
QUESTION_LABEL = re.compile(r"^\*\*题目\*\*[：:]\s*(.*)$")


def chapter_files() -> list[Path]:
    files = sorted(SOURCE_DIR.glob("0[1-9]-*.md"))
    files += sorted(SOURCE_DIR.glob("1[0-9]-*.md"))
    files += sorted(SOURCE_DIR.glob("2[0-4]-*.md"))
    return [f for f in files if not any(w in f.name for w in ("修改版", "副本", "备份"))]


def split_section(lines: list[str], predicate) -> tuple[list[str], list[str], list[str]]:
    """返回 (前置, 抽出的节, 后续)。节从匹配行到下一个 `## ` 之前。"""
    start = None
    for index, line in enumerate(lines):
        if predicate(line):
            start = index
            break
    if start is None:
        return lines, [], []
    end = len(lines)
    for index in range(start + 1, len(lines)):
        if lines[index].startswith("## "):
            end = index
            break
    return lines[:start], lines[start:end], lines[end:]


def trim_blank(lines: list[str]) -> list[str]:
    while lines and not lines[-1].strip():
        lines.pop()
    while lines and not lines[0].strip():
        lines.pop(0)
    return lines


def collapse_blank(text: str) -> str:
    return re.sub(r"\n{3,}", "\n\n", text)


def demote_example_headings(section: list[str]) -> list[str]:
    out = []
    for line in section:
        if line.startswith("#### 例"):
            out.append("### " + line[5:])
        else:
            out.append(line)
    return out


def process_chapter(path: Path) -> dict:
    text = path.read_text(encoding="utf-8")
    lines = text.splitlines()
    title_match = CHAPTER_RE.match(lines[0].strip())
    title = title_match.group(1).strip() if title_match else path.stem

    rest, example, tail = split_section(lines, lambda l: l.strip() == "## 示范例题")
    after_example = rest + tail
    rest2, activity, tail2 = split_section(
        after_example, lambda l: l.strip().startswith("## ◇ 课堂活动块")
    )
    new_lines = rest2 + tail2

    # 独立习题 → 思考题
    renamed = 0
    for index, line in enumerate(new_lines):
        if line.strip() == EXERCISE_HEADING:
            new_lines[index] = NEW_EXERCISE_HEADING
            renamed += 1

    # 去掉“题目：”标签
    stripped = 0
    cleaned = []
    for line in new_lines:
        match = QUESTION_LABEL.match(line)
        if match:
            stripped += 1
            remainder = match.group(1).strip()
            if remainder:
                cleaned.append(remainder)
            continue
        cleaned.append(line)

    new_text = collapse_blank("\n".join(cleaned)).rstrip() + "\n"
    return {
        "path": path,
        "title": title,
        "example": trim_blank(example[1:]) if example else [],
        "activity": trim_blank(activity[1:]) if activity else [],
        "new_text": new_text,
        "renamed": renamed,
        "stripped": stripped,
        "example_lines": len(example),
        "activity_lines": len(activity),
    }


def build_archives(results: list[dict]) -> dict[Path, str]:
    example_head = [
        "# 示范例题汇编（正文删减留存）",
        "",
        "> 2026-11-30 按正文修订要求，从 24 章正文中移出示范例题，保留原题、解答与编号，供备课与题库使用。",
        "> 章节顺序与正文一致；题号保持原样。",
        "",
    ]
    activity_head = [
        "# 课堂活动块汇编（正文删减留存）",
        "",
        "> 2026-11-30 按正文修订要求，从正文中移出课堂活动块，保留原文，供教学组织参考。",
        "",
    ]
    example_parts = list(example_head)
    activity_parts = list(activity_head)
    for result in results:
        if result["example"]:
            example_parts += [f"## {result['title']}", ""]
            example_parts += demote_example_headings(result["example"])
            example_parts += ["", "---", ""]
        if result["activity"]:
            activity_parts += [f"## {result['title']}", ""]
            activity_parts += result["activity"]
            activity_parts += ["", "---", ""]
    return {
        ARCHIVE_DIR / "示范例题汇编.md": "\n".join(example_parts).rstrip() + "\n",
        ARCHIVE_DIR / "课堂活动块汇编.md": "\n".join(activity_parts).rstrip() + "\n",
    }


def main(argv=None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args(argv)
    if not args.dry_run and not args.apply:
        parser.error("use --dry-run or --apply")

    results = [process_chapter(path) for path in chapter_files()]
    archives = build_archives(results)

    total_example = sum(r["example_lines"] for r in results)
    total_activity = sum(r["activity_lines"] for r in results)
    total_renamed = sum(r["renamed"] for r in results)
    total_stripped = sum(r["stripped"] for r in results)
    print(f"章数 {len(results)}；示范例题 {total_example} 行；课堂活动 {total_activity} 行")
    print(f"独立习题改名 {total_renamed} 处；去掉题目标签 {total_stripped} 处")
    for result in results:
        print(f"  {result['path'].name}: example={result['example_lines']} "
              f"activity={result['activity_lines']} strip={result['stripped']}")

    if args.dry_run:
        for path, content in archives.items():
            print(f"archive: {path.relative_to(REPO_ROOT)} ({len(content.splitlines())} 行)")
        return 0

    BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    for result in results:
        shutil.copy2(result["path"], BACKUP_DIR / result["path"].name)
    ARCHIVE_DIR.mkdir(parents=True, exist_ok=True)
    for path, content in archives.items():
        path.write_text(content, encoding="utf-8")
    for result in results:
        result["path"].write_text(result["new_text"], encoding="utf-8")
    print(f"备份：{BACKUP_DIR}")
    print(f"归档：{ARCHIVE_DIR}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
