"""盘点每章表格与 mermaid 图，输出补题注/补引用所需的上下文。"""
from __future__ import annotations

import json
import re
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
SOURCE_DIR = REPO_ROOT / "软件工程实践-2.0"
OUT = REPO_ROOT / "build" / "caption_inventory.json"
REPORT = REPO_ROOT / "build" / "caption_inventory.md"

CAPTION_RE = re.compile(r"^\*(图|表)\s*(\d+)-(\d+)\s*[：:]\s*(.+)\*$")


def chapter_files():
    files = sorted(SOURCE_DIR.glob("0[1-9]-*.md"))
    files += sorted(SOURCE_DIR.glob("1[0-9]-*.md"))
    files += sorted(SOURCE_DIR.glob("2[0-4]-*.md"))
    return [f for f in files if not any(w in f.name for w in ("修改版", "副本", "备份"))]


def prev_paragraph(lines, index):
    j = index - 1
    while j >= 0 and not lines[j].strip():
        j -= 1
    if j < 0:
        return ""
    block = []
    while j >= 0 and lines[j].strip() and not lines[j].startswith("|") \
            and not lines[j].startswith("```"):
        block.append(lines[j])
        j -= 1
    return " ".join(reversed(block)).strip()


def next_paragraph(lines, index):
    j = index + 1
    while j < len(lines) and not lines[j].strip():
        j += 1
    if j >= len(lines):
        return ""
    block = []
    while j < len(lines) and lines[j].strip() and not lines[j].startswith("#") \
            and not lines[j].startswith("```"):
        block.append(lines[j])
        j += 1
    return " ".join(block).strip()


def inventory_chapter(path: Path) -> dict:
    lines = path.read_text(encoding="utf-8").splitlines()
    title = lines[0].lstrip("# ").strip()
    tables = []
    figures = []
    i = 0
    while i < len(lines):
        line = lines[i]
        if line.startswith("|") and i + 1 < len(lines) and re.match(r"^\|[\s:\-|]+\|$", lines[i + 1].strip()):
            header = [c.strip() for c in line.strip("|").split("|")]
            # caption just before (skip blanks)
            j = i - 1
            while j >= 0 and not lines[j].strip():
                j -= 1
            caption = None
            cap_line = None
            if j >= 0:
                m = CAPTION_RE.match(lines[j].strip())
                if m and m.group(1) == "表":
                    caption = lines[j].strip()
                    cap_line = j
            tables.append({
                "line": i + 1,
                "header": header,
                "prev": prev_paragraph(lines, cap_line if cap_line is not None else i),
                "caption": caption,
            })
            i += 2
            continue
        if line.startswith("```mermaid"):
            j = i + 1
            while j < len(lines) and not lines[j].startswith("```"):
                j += 1
            k = j + 1
            while k < len(lines) and not lines[k].strip():
                k += 1
            caption = lines[k].strip() if k < len(lines) else ""
            cap_match = CAPTION_RE.match(caption)
            figures.append({
                "line": i + 1,
                "prev": prev_paragraph(lines, i),
                "caption": caption if cap_match and cap_match.group(1) == "图" else None,
                "after": next_paragraph(lines, j + 1),
            })
            i = k
            continue
        i += 1
    return {"file": path.name, "title": title, "tables": tables, "figures": figures}


def main():
    data = [inventory_chapter(p) for p in chapter_files()]
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")

    report = ["# 图表题注与引用盘点", ""]
    for chapter in data:
        report.append(f"## {chapter['title']}（{chapter['file']}）")
        report.append("")
        for index, table in enumerate(chapter["tables"], start=1):
            report.append(f"### 表 {index}（第 {table['line']} 行）")
            report.append(f"- 现有题注：{table['caption'] or '无'}")
            report.append(f"- 表头：{' / '.join(table['header'])}")
            report.append(f"- 前文：{table['prev'][:220] or '无'}")
            report.append("")
        for index, figure in enumerate(chapter["figures"], start=1):
            report.append(f"### 图 {index}（第 {figure['line']} 行）")
            report.append(f"- 现有题注：{figure['caption'] or '无'}")
            report.append(f"- 前文：{figure['prev'][:220] or '无'}")
            report.append(f"- 后文：{figure['after'][:220] or '无'}")
            report.append("")
    REPORT.write_text("\n".join(report), encoding="utf-8")
    print(f"chapters={len(data)} tables={sum(len(c['tables']) for c in data)} "
          f"figures={sum(len(c['figures']) for c in data)}")
    print(f"report={REPORT}")


if __name__ == "__main__":
    main()
