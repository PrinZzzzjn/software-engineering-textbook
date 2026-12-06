"""单章 Word 样章构建入口：Markdown → 目标格式 docx（可选 PDF 预览）。

用法：
    python tools/docx/build.py 软件工程实践-2.0/01-软件工程基本概念.md \
        --out 样书/Word样章/第01章-软件工程基本概念.docx --pdf
"""
from __future__ import annotations

import argparse
import sys
from collections import Counter
from pathlib import Path

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Pt

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from tools.docx.md2docx import _normalize_chapter, convert_markdown  # noqa: E402
from tools.docx.template import _AFTER_PBDR, build_template  # noqa: E402

DEFAULT_REFERENCE = REPO_ROOT / "docs" / "教材格式参考 - 副本(1).docx"
DEFAULT_WORKDIR = REPO_ROOT / "build" / "docx"


def _set_run_font(run, east: str, size: float) -> None:
    run.font.size = Pt(size)
    rpr = run._element.get_or_add_rPr()
    fonts = rpr.find(qn("w:rFonts"))
    if fonts is None:
        fonts = OxmlElement("w:rFonts")
        rpr.insert(0, fonts)
    for key in ("w:ascii", "w:hAnsi", "w:eastAsia"):
        fonts.set(qn(key), east)


def _add_bottom_border(paragraph, *, size: int = 4) -> None:
    ppr = paragraph._p.get_or_add_pPr()
    if ppr.find(qn("w:pBdr")) is not None:
        return
    pbdr = OxmlElement("w:pBdr")
    bottom = OxmlElement("w:bottom")
    bottom.set(qn("w:val"), "single")
    bottom.set(qn("w:sz"), str(size))
    bottom.set(qn("w:space"), "1")
    bottom.set(qn("w:color"), "auto")
    pbdr.append(bottom)
    ppr.insert_element_before(pbdr, *_AFTER_PBDR)


def _clear(container) -> None:
    for paragraph in list(container.paragraphs):
        paragraph._element.getparent().remove(paragraph._element)
    for table in list(container.tables):
        table._element.getparent().remove(table._element)


def _set_header(container, title: str) -> None:
    _clear(container)
    paragraph = container.add_paragraph(style="header")
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = paragraph.add_run(title)
    _set_run_font(run, "楷体", 9)
    _add_bottom_border(paragraph)


def _page_field(paragraph) -> None:
    run = paragraph.add_run()
    _set_run_font(run, "宋体", 9)
    for tag, attrs, text in (
        ("w:fldChar", {"w:fldCharType": "begin"}, None),
        ("w:instrText", {"xml:space": "preserve"}, " PAGE  \\* MERGEFORMAT "),
        ("w:fldChar", {"w:fldCharType": "separate"}, None),
        ("w:t", {}, "1"),
        ("w:fldChar", {"w:fldCharType": "end"}, None),
    ):
        node = OxmlElement(tag)
        for key, value in attrs.items():
            node.set(qn(key), value)
        if text is not None:
            node.text = text
        run._r.append(node)


def setup_headers(doc, title: str) -> None:
    section = doc.sections[0]
    section.different_first_page_header_footer = True

    for name in ("header", "even_page_header"):
        container = getattr(section, name)
        container.is_linked_to_previous = False
        _set_header(container, title)
    _clear(section.first_page_header)

    for name in ("footer", "even_page_footer"):
        container = getattr(section, name)
        container.is_linked_to_previous = False
        _clear(container)
        paragraph = container.add_paragraph()
        paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
        _page_field(paragraph)
    _clear(section.first_page_footer)


def export_pdf(docx_path: Path, pdf_path: Path) -> Path:
    import pythoncom
    import win32com.client

    docx_path = docx_path.resolve()
    pdf_path = pdf_path.resolve()
    pythoncom.CoInitialize()
    word = win32com.client.DispatchEx("Word.Application")
    word.Visible = False
    word.DisplayAlerts = 0
    try:
        document = word.Documents.Open(str(docx_path), ReadOnly=False)
        document.Fields.Update()
        pdf_path.parent.mkdir(parents=True, exist_ok=True)
        document.SaveAs(str(pdf_path), FileFormat=17)  # wdFormatPDF
        document.Close(False)
    finally:
        word.Quit()
        pythoncom.CoUninitialize()
    return pdf_path


def render_preview(pdf_path: Path, out_dir: Path, dpi: int = 150) -> list[Path]:
    import pymupdf

    out_dir.mkdir(parents=True, exist_ok=True)
    paths = []
    with pymupdf.open(str(pdf_path)) as pdf:
        for index, page in enumerate(pdf, start=1):
            target = out_dir / f"page-{index:02d}.png"
            page.get_pixmap(dpi=dpi).save(str(target))
            paths.append(target)
    return paths


def report(doc, builder) -> None:
    styles = Counter(p.style.name for p in doc.paragraphs)
    print("段落样式：", dict(sorted(styles.items(), key=lambda x: -x[1])))
    print(f"表格：{len(doc.tables)}；图片：{len(doc.inline_shapes)}")
    for kind, numbers in builder.captions.items():
        if numbers:
            print(f"{kind}题号：{numbers}")
            expected = list(range(1, len(numbers) + 1))
            if numbers != expected:
                print(f"  ! {kind}题号不连续：期望 {expected}")
    for warning in builder.warnings:
        print("  !", warning)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="生成单章 Word 样章")
    parser.add_argument("source", help="章节 Markdown 路径")
    parser.add_argument("--out", required=True, help="输出 .docx 路径")
    parser.add_argument("--template", default=str(DEFAULT_REFERENCE), help="格式参考 docx")
    parser.add_argument("--workdir", default=str(DEFAULT_WORKDIR), help="模板与中间产物目录")
    parser.add_argument("--rebuild-template", action="store_true")
    parser.add_argument("--no-figure", action="store_true", help="跳过 mermaid 渲染")
    parser.add_argument("--pdf", action="store_true", help="用本机 Word 导出 PDF")
    parser.add_argument("--preview", action="store_true", help="把 PDF 首页渲染为 PNG")
    parser.add_argument("--dpi", type=int, default=150)
    args = parser.parse_args(argv)

    source = Path(args.source)
    if not source.exists():
        print(f"找不到章节文件：{source}", file=sys.stderr)
        return 2
    text = source.read_text(encoding="utf-8")
    first_line = text.splitlines()[0].strip()
    title = _normalize_chapter(first_line.lstrip("# ").strip())

    workdir = Path(args.workdir)
    template = workdir / "reference_clean.docx"
    if args.rebuild_template or not template.exists():
        build_template(args.template, template)
        print(f"模板：{template}")

    doc = Document(str(template))
    builder = convert_markdown(doc, text, resolve_mermaid=not args.no_figure,
                               base_dir=source.parent)

    core = doc.core_properties
    core.title = title
    core.subject = "软件工程实践（2.0）"
    setup_headers(doc, title)

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    doc.save(str(out))
    print(f"已生成：{out}")
    report(doc, builder)

    if args.pdf:
        pdf = out.with_suffix(".pdf")
        export_pdf(out, pdf)
        print(f"PDF：{pdf}")
        if args.preview:
            pages = render_preview(pdf, workdir / "preview", dpi=args.dpi)
            print(f"预览：{len(pages)} 页 → {pages[0].parent}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
