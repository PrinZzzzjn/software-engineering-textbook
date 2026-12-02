"""为全书表格补题注、为图表补「如表/图 N-X 所示」正文引用。

题注文字来自 tools/caption_titles.json，按章内出现顺序编号。
用法：
    python tools/apply_captions.py --dry-run
    python tools/apply_captions.py --apply
"""
from __future__ import annotations

import argparse
import json
import re
import shutil
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
SOURCE_DIR = REPO_ROOT / "软件工程实践-2.0"
TITLES = REPO_ROOT / "tools" / "caption_titles.json"
BACKUP_DIR = REPO_ROOT / "build" / "caption_backup"

TABLE_CAPTION_RE = re.compile(r"^\*表\s*\d+-\d+\s*[：:]")
FIGURE_CAPTION_RE = re.compile(r"^\*图\s*\d+-\d+\s*[：:]")
DELIM_RE = re.compile(r"^\|[\s:\-|]+\|$")
HEADING_RE = re.compile(r"^#{1,6}\s")
OTHER_START = ("- ", "* ", "> ", "|", "```", "**代码", "*图", "*表")
STRUCTURAL_TITLES = {"关键判断", "故障排查速查", "本章代码的完整版本位置"}


def chapter_files() -> list[Path]:
    files = sorted(SOURCE_DIR.glob("0[1-9]-*.md"))
    files += sorted(SOURCE_DIR.glob("1[0-9]-*.md"))
    files += sorted(SOURCE_DIR.glob("2[0-4]-*.md"))
    return [f for f in files if not any(w in f.name for w in ("修改版", "副本", "备份"))]


def find_tables(lines: list[str]) -> list[dict]:
    tables = []
    in_code = False
    i = 0
    while i < len(lines) - 1:
        if lines[i].startswith("```"):
            in_code = not in_code
            i += 1
            continue
        if not in_code and lines[i].startswith("|") and DELIM_RE.match(lines[i + 1].strip()):
            header = i
            j = i - 1
            while j >= 0 and not lines[j].strip():
                j -= 1
            caption = j if j >= 0 and TABLE_CAPTION_RE.match(lines[j].strip()) else None
            tables.append({"header": header, "caption": caption})
            i += 2
            while i < len(lines) and lines[i].startswith("|"):
                i += 1
            continue
        i += 1
    return tables


def find_figures(lines: list[str]) -> list[dict]:
    figures = []
    in_code = False
    i = 0
    while i < len(lines):
        if lines[i].startswith("```"):
            if not in_code and lines[i].startswith("```mermaid"):
                start = i
                j = i + 1
                while j < len(lines) and not lines[j].startswith("```"):
                    j += 1
                k = j + 1
                while k < len(lines) and not lines[k].strip():
                    k += 1
                caption = k if k < len(lines) and FIGURE_CAPTION_RE.match(lines[k].strip()) else None
                figures.append({"start": start, "end": j, "caption": caption})
                i = j + 1
                in_code = False
                continue
            in_code = not in_code
        i += 1
    return figures


def prev_block(lines: list[str], anchor: int) -> tuple[str, int, int]:
    j = anchor - 1
    while j >= 0 and not lines[j].strip():
        j -= 1
    if j < 0:
        return "none", -1, -1
    if HEADING_RE.match(lines[j]):
        return "heading", j, j
    if lines[j].startswith(OTHER_START):
        return "other", j, j
    end = j
    while j >= 0 and lines[j].strip() and not HEADING_RE.match(lines[j]) \
            and not lines[j].startswith(OTHER_START):
        j -= 1
    return "para", j + 1, end


def add_reference(lines, anchor, kind, chap, num, title) -> int:
    """在 anchor 之前补正文引用；返回新增行数。"""
    block, start, end = prev_block(lines, anchor)
    ref = f"{kind} {chap}-{num}"
    if block == "para":
        text = " ".join(lines[start:end + 1])
        if ref in text or f"{kind}{chap}-{num}" in text:
            return 0
        last = end

        if kind == "表" and "下表" in lines[last]:
            if "如下表" in lines[last]:
                lines[last] = lines[last].replace("如下表", f"如表 {chap}-{num} 所示", 1)
            else:
                lines[last] = lines[last].replace("下表", f"表 {chap}-{num}", 1)
            return 0
        if kind == "图" and ("下图" in lines[last] or "这张图" in lines[last]):
            lines[last] = lines[last].replace("下图", f"图 {chap}-{num}", 1)
            lines[last] = lines[last].replace("这张图", f"图 {chap}-{num}", 1)
            return 0

        stripped = lines[last].rstrip()
        if stripped.endswith("：") or stripped.endswith(":"):
            if "如下" in stripped:
                replaced = re.sub(r"如下([：:])\s*$", f"如{kind} {chap}-{num} 所示\\1", lines[last])
                if replaced != lines[last]:
                    lines[last] = replaced
                    return 0
            lines[last] = re.sub(r"([：:])\s*$", f"（{kind} {chap}-{num}）\\1", lines[last])
            return 0
        if stripped.endswith(("。", "！", "？", ".")):
            lines[last] = lines[last] + f"如{kind} {chap}-{num} 所示。"
        else:
            lines[last] = lines[last] + f"，如{kind} {chap}-{num} 所示。"
        return 0

    if block == "heading" and title in STRUCTURAL_TITLES:
        return 0

    if block == "heading":
        lines[anchor:anchor] = [f"{title}如{kind} {chap}-{num} 所示。", ""]
        return 2

    lines[anchor:anchor] = [f"如{kind} {chap}-{num} 所示。", ""]
    return 2


def remap_numbers(lines, chap, items, kind) -> None:
    """已有题注编号与出现顺序不一致时，先同步正文里的旧编号。"""
    mapping = {}
    for index, item in enumerate(items, start=1):
        if item["caption"] is None:
            continue
        match = re.match(rf"^\*(?:{kind})\s*\d+-(\d+)\s*[：:]", lines[item["caption"]].strip())
        if match and int(match.group(1)) != index:
            mapping[int(match.group(1))] = index
    if not mapping:
        return
    for old, new in mapping.items():
        lines[:] = [re.sub(rf"(?<!\d){kind}\s*{chap}-{old}(?!\d)", f"{kind} {chap}-{new}", line)
                    for line in lines]


def process_chapter(path: Path, titles: dict) -> dict:
    lines = path.read_text(encoding="utf-8").splitlines()
    filename = path.name
    chap = int(filename[:2])
    table_titles = titles[filename]["tables"]
    figure_titles = titles[filename]["figures"]

    tables = find_tables(lines)
    figures = find_figures(lines)
    if len(tables) != len(table_titles):
        raise ValueError(f"{filename}: 表格 {len(tables)} 张，题注标题 {len(table_titles)} 条")
    if len(figures) != len(figure_titles):
        raise ValueError(f"{filename}: 图 {len(figures)} 幅，题注标题 {len(figure_titles)} 条")

    remap_numbers(lines, chap, figures, "图")
    remap_numbers(lines, chap, tables, "表")
    tables = find_tables(lines)
    figures = find_figures(lines)

    # 一、补题注：从后往前插入，避免行号漂移
    changes = 0
    table_jobs = [(index, table, table_titles[index - 1])
                  for index, table in enumerate(tables, start=1)]
    for index, table, title in sorted(table_jobs, key=lambda x: x[1]["header"], reverse=True):
        caption = f"*表 {chap}-{index}：{title}*"
        if table["caption"] is not None:
            lines[table["caption"]] = caption
        else:
            prefix = [""] if table["header"] > 0 and lines[table["header"] - 1].strip() else []
            lines[table["header"]:table["header"]] = prefix + [caption, ""]
            changes += 1
    # 表题插入会移动后面的图，图题位置必须重新定位
    figures = find_figures(lines)
    figure_jobs = [(index, figure, figure_titles[index - 1])
                   for index, figure in enumerate(figures, start=1)]
    for index, figure, title in sorted(figure_jobs, key=lambda x: x[1]["start"], reverse=True):
        caption = f"*图 {chap}-{index}：{title}*"
        if figure["caption"] is not None:
            lines[figure["caption"]] = caption
        else:
            pos = figure["end"] + 1
            lines[pos:pos] = ["", caption]
            changes += 1

    # 二、补正文引用：题注插入后重新定位
    tables = find_tables(lines)
    figures = find_figures(lines)
    ref_jobs = [("table", index, table, table_titles[index - 1])
                for index, table in enumerate(tables, start=1)]
    ref_jobs += [("figure", index, figure, figure_titles[index - 1])
                 for index, figure in enumerate(figures, start=1)]
    # 表格以题注为锚点（前一段是引言）；图以围栏起点为锚点（前一段在图之前）
    def anchor_of(kind, item):
        if kind == "table":
            return item["caption"] if item["caption"] is not None else item["header"]
        return item["start"]

    for kind, index, item, title in sorted(ref_jobs, key=lambda x: anchor_of(x[0], x[2]), reverse=True):
        add_reference(lines, anchor_of(kind, item), "表" if kind == "table" else "图",
                      chap, index, title)

    text = "\n".join(lines)
    text = re.sub(r"\n{3,}", "\n\n", text).rstrip() + "\n"
    return {"path": path, "text": text, "tables": len(tables), "figures": len(figures),
            "changes": changes}


def main(argv=None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args(argv)
    if not args.dry_run and not args.apply:
        parser.error("use --dry-run or --apply")

    titles = json.loads(TITLES.read_text(encoding="utf-8"))
    results = [process_chapter(path, titles) for path in chapter_files()]
    print(f"章数 {len(results)}；表 {sum(r['tables'] for r in results)}；"
          f"图 {sum(r['figures'] for r in results)}；新插入题注 {sum(r['changes'] for r in results)}")
    for result in results:
        print(f"  {result['path'].name}: tables={result['tables']} figures={result['figures']} inserted={result['changes']}")

    if args.apply:
        BACKUP_DIR.mkdir(parents=True, exist_ok=True)
        for result in results:
            shutil.copy2(result["path"], BACKUP_DIR / result["path"].name)
            result["path"].write_text(result["text"], encoding="utf-8")
        print(f"备份：{BACKUP_DIR}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
