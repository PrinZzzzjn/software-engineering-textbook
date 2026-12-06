"""md2docx 图片段支持：插入、图题、缺图与缺图题告警。"""
from pathlib import Path

from docx import Document
from docx.enum.style import WD_STYLE_TYPE
from PIL import Image

from tools.docx.md2docx import convert_markdown

STYLES = ["图片样式", "图片标注", "表格标注", "款标题", "代码", "代码说明"]


def _blank_doc():
    doc = Document()
    existing = {s.name for s in doc.styles}
    for name in STYLES:
        if name not in existing:
            doc.styles.add_style(name, WD_STYLE_TYPE.PARAGRAPH)
    return doc


def _png(path: Path, size=(160, 90)) -> None:
    Image.new("RGB", size, "white").save(path)


def test_image_block_inserted_with_caption(tmp_path):
    _png(tmp_path / "a.png")
    doc = _blank_doc()
    builder = convert_markdown(
        doc, "![截图](a.png)\n\n*图 15-2：输入组件*\n", base_dir=tmp_path
    )
    assert len(doc.inline_shapes) == 1
    captions = [p.text for p in doc.paragraphs if p.style.name == "图片标注"]
    assert len(captions) == 1
    assert captions[0].startswith("图15-2")
    assert builder.warnings == []


def test_missing_image_warns_and_degrades_to_text(tmp_path):
    doc = _blank_doc()
    builder = convert_markdown(
        doc, "![截图](missing.png)\n\n*图 15-3：展示组件*\n", base_dir=tmp_path
    )
    assert len(doc.inline_shapes) == 0
    assert any("missing.png" in w for w in builder.warnings)
    assert any("截图" in p.text for p in doc.paragraphs)


def test_image_without_caption_warns_but_keeps_picture(tmp_path):
    _png(tmp_path / "b.png")
    doc = _blank_doc()
    builder = convert_markdown(doc, "![截图](b.png)\n", base_dir=tmp_path)
    assert len(doc.inline_shapes) == 1
    assert any("缺少图题" in w for w in builder.warnings)


def test_inline_image_inside_sentence_stays_text(tmp_path):
    _png(tmp_path / "c.png")
    doc = _blank_doc()
    convert_markdown(doc, "如图 ![图标](c.png) 所示。\n", base_dir=tmp_path)
    assert len(doc.inline_shapes) == 0
    assert any("图标" in p.text for p in doc.paragraphs)
