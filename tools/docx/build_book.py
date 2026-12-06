"""生成全书 Word 合集：封面 → 前言 → 目录 → 24 章 → 术语表。

只产出 .docx，不导出 PDF。目录与页码用 Word 域，生成后用本机 Word 更新一次。
用法：
    python tools/docx/build_book.py --out 样书/Word合集/软件工程实践-2.0-合集.docx
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Pt

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from tools.docx.build import (  # noqa: E402
    DEFAULT_REFERENCE, DEFAULT_WORKDIR, _clear, _page_field, _set_header,
    _set_run_font,
)
from tools.docx.md2docx import _normalize_chapter, convert_markdown  # noqa: E402
from tools.docx.template import build_template  # noqa: E402

SOURCE = REPO_ROOT / "软件工程实践-2.0"

FRONT = [("00-前言.md", "前言")]
CHAPTER_GLOB = ("0[1-9]-*.md", "1[0-9]-*.md", "2[0-4]-*.md")
APPENDIX = None  # 术语表不放入合集（保留源文件 术语表.md）

# 专题起始章号 → 目录一级标题
PARTS = {
    1: "第一专题  软件工程基础",
    3: "第二专题  后端服务开发",
    14: "第三专题  前端界面构建",
    21: "第四专题  软件系统部署",
}


def chapter_files() -> list[Path]:
    files: list[Path] = []
    for pattern in CHAPTER_GLOB:
        files += sorted(SOURCE.glob(pattern))
    return [f for f in files if not any(w in f.name for w in ("修改版", "副本", "备份"))]


def set_page_numbering(section, *, fmt: str | None = None, start: int | None = None,
                       remove: bool = False) -> None:
    sect = section._sectPr
    for node in sect.findall(qn("w:pgNumType")):
        sect.remove(node)
    if remove:
        return
    node = OxmlElement("w:pgNumType")
    if fmt:
        node.set(qn("w:fmt"), fmt)
    if start is not None:
        node.set(qn("w:start"), str(start))
    sect.insert_element_before(
        node, "w:cols", "w:formProt", "w:vAlign", "w:noEndnote", "w:titlePg",
        "w:textDirection", "w:bidi", "w:rtlGutter", "w:docGrid",
        "w:printerSettings", "w:sectPrChange",
    )


def clear_first_page(section) -> None:
    section.first_page_header.is_linked_to_previous = False
    section.first_page_footer.is_linked_to_previous = False
    _clear(section.first_page_header)
    _clear(section.first_page_footer)


def set_header_text(section, title: str) -> None:
    for name in ("header", "even_page_header"):
        header = getattr(section, name)
        header.is_linked_to_previous = False
        _set_header(header, title)


def set_footer_number(section) -> None:
    section.footer.is_linked_to_previous = False
    _clear(section.footer)
    paragraph = section.footer.add_paragraph()
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    _page_field(paragraph)
    section.even_page_footer.is_linked_to_previous = False
    _clear(section.even_page_footer)
    paragraph = section.even_page_footer.add_paragraph()
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    _page_field(paragraph)


def add_toc_field(paragraph) -> None:
    run = paragraph.add_run()
    begin = OxmlElement("w:fldChar")
    begin.set(qn("w:fldCharType"), "begin")
    begin.set(qn("w:dirty"), "true")
    instr = OxmlElement("w:instrText")
    instr.set(qn("xml:space"), "preserve")
    instr.text = ' TOC \\o "1-2" \\h \\z \\u '
    separate = OxmlElement("w:fldChar")
    separate.set(qn("w:fldCharType"), "separate")
    placeholder = OxmlElement("w:t")
    placeholder.text = "右键更新目录"
    end = OxmlElement("w:fldChar")
    end.set(qn("w:fldCharType"), "end")
    for node in (begin, instr, separate, placeholder, end):
        run._r.append(node)


def add_cover(doc) -> None:
    section = doc.sections[0]
    section.different_first_page_header_footer = True
    for name in ("header", "even_page_header", "first_page_header"):
        _clear(getattr(section, name))
    for name in ("footer", "even_page_footer", "first_page_footer"):
        _clear(getattr(section, name))
    set_page_numbering(section, remove=True)

    title = doc.add_paragraph()
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    title.paragraph_format.space_before = Pt(120)
    run = title.add_run("软件工程实践")
    _set_run_font(run, "方正小标宋简体", 36)

    subtitle = doc.add_paragraph()
    subtitle.alignment = WD_ALIGN_PARAGRAPH.CENTER
    subtitle.paragraph_format.space_before = Pt(18)
    run = subtitle.add_run("（2.0）")
    _set_run_font(run, "方正小标宋简体", 28)

    note = doc.add_paragraph()
    note.alignment = WD_ALIGN_PARAGRAPH.CENTER
    note.paragraph_format.space_before = Pt(60)
    run = note.add_run("教材合集")
    _set_run_font(run, "宋体", 18)

    date = doc.add_paragraph()
    date.alignment = WD_ALIGN_PARAGRAPH.CENTER
    date.paragraph_format.space_before = Pt(100)
    run = date.add_run("2026 年 11 月")
    _set_run_font(run, "宋体", 14)


def add_front_section(doc, filename: str, header: str) -> None:
    section = doc.add_section(WD_SECTION.NEW_PAGE)
    section.different_first_page_header_footer = True
    set_header_text(section, header)
    clear_first_page(section)
    set_footer_number(section)
    set_page_numbering(section, fmt="lowerRoman", start=1)
    before = len(doc.paragraphs)
    text = (SOURCE / filename).read_text(encoding="utf-8")
    convert_markdown(doc, text, base_dir=SOURCE)
    _restyle_first_heading(doc, before, "前置标题")


def _restyle_first_heading(doc, before: int, style_name: str) -> None:
    for paragraph in doc.paragraphs[before:]:
        if paragraph.style.name == "章标题":
            paragraph.style = doc.styles[style_name]
            return


def set_vertical_alignment(section, value: str = "center") -> None:
    sect = section._sectPr
    for node in sect.findall(qn("w:vAlign")):
        sect.remove(node)
    node = OxmlElement("w:vAlign")
    node.set(qn("w:val"), value)
    sect.insert_element_before(
        node, "w:noEndnote", "w:titlePg", "w:textDirection", "w:bidi",
        "w:rtlGutter", "w:docGrid", "w:printerSettings", "w:sectPrChange",
    )


def add_part_section(doc, title: str, *, start: bool = False) -> None:
    section = doc.add_section(WD_SECTION.NEW_PAGE)
    section.different_first_page_header_footer = True
    # 专题页不显示页眉页脚；后续页沿用前置部分的 PAGE 域
    section.first_page_header.is_linked_to_previous = False
    section.first_page_footer.is_linked_to_previous = False
    _clear(section.first_page_header)
    _clear(section.first_page_footer)
    set_vertical_alignment(section)
    set_page_numbering(section, fmt="decimal", start=1 if start else None)
    paragraph = doc.add_paragraph(style="专题标题")
    paragraph.add_run(title)


def add_toc_section(doc) -> None:
    section = doc.add_section(WD_SECTION.NEW_PAGE)
    section.different_first_page_header_footer = False
    set_header_text(section, "目录")
    set_page_numbering(section, fmt="lowerRoman")
    heading = doc.add_paragraph(style="章标题")
    heading.add_run("目录")
    ppr = heading._p.get_or_add_pPr()
    outline = OxmlElement("w:outlineLvl")
    outline.set(qn("w:val"), "9")
    ppr.append(outline)
    add_toc_field(doc.add_paragraph())


def add_body_section(doc, filename: str) -> str:
    text = (SOURCE / filename).read_text(encoding="utf-8")
    first_line = text.splitlines()[0].strip()
    title = _normalize_chapter(first_line.lstrip("# ").strip())
    section = doc.add_section(WD_SECTION.NEW_PAGE)
    section.different_first_page_header_footer = True
    set_header_text(section, title)
    clear_first_page(section)
    set_vertical_alignment(section, "top")
    set_page_numbering(section, fmt="decimal")
    builder = convert_markdown(doc, text, base_dir=SOURCE)
    for warning in builder.warnings:
        print(f"  ! {filename}: {warning}")
    return title


def add_appendix(doc, filename: str, header: str) -> None:
    path = SOURCE / filename
    if not path.exists():
        return
    section = doc.add_section(WD_SECTION.NEW_PAGE)
    section.different_first_page_header_footer = True
    set_header_text(section, header)
    clear_first_page(section)
    set_vertical_alignment(section, "top")
    set_page_numbering(section, fmt="decimal")
    before = len(doc.paragraphs)
    builder = convert_markdown(doc, path.read_text(encoding="utf-8"), base_dir=path.parent)
    _restyle_first_heading(doc, before, "前置标题")
    for warning in builder.warnings:
        print(f"  ! {filename}: {warning}")


def update_fields(path: Path) -> None:
    import pythoncom
    import win32com.client

    path = path.resolve()
    pythoncom.CoInitialize()
    word = win32com.client.DispatchEx("Word.Application")
    word.Visible = False
    word.DisplayAlerts = 0
    try:
        document = word.Documents.Open(str(path))
        document.Repaginate()
        try:
            for index in range(1, document.TablesOfContents.Count + 1):
                document.TablesOfContents(index).Update()
        except Exception:
            pass
        document.Fields.Update()
        document.Repaginate()
        document.Save()
        document.Close(False)
    finally:
        word.Quit()
        pythoncom.CoUninitialize()


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="生成全书 Word 合集")
    parser.add_argument("--out", required=True)
    parser.add_argument("--template", default=str(DEFAULT_REFERENCE))
    parser.add_argument("--workdir", default=str(DEFAULT_WORKDIR))
    parser.add_argument("--rebuild-template", action="store_true")
    parser.add_argument("--no-update-fields", action="store_true")
    args = parser.parse_args(argv)

    workdir = Path(args.workdir)
    template = workdir / "reference_clean.docx"
    if args.rebuild_template or not template.exists():
        build_template(args.template, template)

    doc = Document(str(template))
    add_cover(doc)
    for filename, header in FRONT:
        add_front_section(doc, filename, header)
    add_toc_section(doc)
    titles = []
    body_started = False
    for path in chapter_files():
        number = int(path.name[:2])
        if number in PARTS:
            add_part_section(doc, PARTS[number], start=not body_started)
            body_started = True
        titles.append(add_body_section(doc, path.name))
    if APPENDIX is not None:
        for filename, header in (APPENDIX,):
            add_appendix(doc, filename, header)

    doc.core_properties.title = "软件工程实践（2.0）"
    doc.core_properties.subject = "教材合集"
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    doc.save(str(out))
    print(f"已生成：{out}（{len(titles)} 章）")

    if not args.no_update_fields:
        update_fields(out)
        print("目录与页码已用 Word 更新")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
