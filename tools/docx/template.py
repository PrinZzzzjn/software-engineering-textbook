"""从出版社格式参考 docx 生成干净的 Word 模板。

做法：打开参考文件，删除正文，只保留 styles.xml、页面设置与页眉页脚部件，
再补齐本书需要的扩展样式（提示、代码、代码说明）。生成的模板按章复用。
"""
from __future__ import annotations

from pathlib import Path

from docx import Document
from docx.enum.style import WD_STYLE_TYPE
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Pt

# pPr 子元素的顺序（OOXML 架构要求）
_AFTER_PBDR = (
    "w:shd", "w:tabs", "w:suppressAutoHyphens", "w:kinsoku", "w:wordWrap",
    "w:overflowPunct", "w:topLinePunct", "w:autoSpaceDE", "w:autoSpaceDN",
    "w:bidi", "w:adjustRightInd", "w:snapToGrid", "w:spacing", "w:ind",
    "w:contextualSpacing", "w:mirrorIndents", "w:suppressOverlap", "w:jc",
    "w:textDirection", "w:textAlignment", "w:textboxTightWrap",
    "w:outlineLvl", "w:divId", "w:cnfStyle", "w:rPr", "w:sectPr",
    "w:pPrChange",
)
_AFTER_SHD = _AFTER_PBDR[1:]


def _rfonts(rpr):
    rfonts = rpr.find(qn("w:rFonts"))
    if rfonts is None:
        rfonts = OxmlElement("w:rFonts")
        rpr.insert(0, rfonts)
    return rfonts


def _set_style_font(style, *, east: str | None = None, ascii_: str | None = None,
                    size: float | None = None, bold: bool | None = None) -> None:
    rpr = style.element.get_or_add_rPr()
    if east or ascii_:
        fonts = _rfonts(rpr)
        if east:
            fonts.set(qn("w:eastAsia"), east)
        if ascii_:
            fonts.set(qn("w:ascii"), ascii_)
            fonts.set(qn("w:hAnsi"), ascii_)
    if size is not None:
        style.font.size = Pt(size)
    if bold is not None:
        style.font.bold = bold


def _ensure_style(doc, name: str, *, base: str = "Normal"):
    try:
        return doc.styles[name]
    except KeyError:
        style = doc.styles.add_style(name, WD_STYLE_TYPE.PARAGRAPH)
        style.base_style = doc.styles[base]
        return style


def _add_left_border(style, *, size: int = 12, color: str = "999999") -> None:
    ppr = style.element.get_or_add_pPr()
    if ppr.find(qn("w:pBdr")) is not None:
        return
    pbdr = OxmlElement("w:pBdr")
    left = OxmlElement("w:left")
    left.set(qn("w:val"), "single")
    left.set(qn("w:sz"), str(size))
    left.set(qn("w:space"), "6")
    left.set(qn("w:color"), color)
    pbdr.append(left)
    ppr.insert_element_before(pbdr, *_AFTER_PBDR)


def _add_shading(style, *, fill: str = "F6F6F6") -> None:
    ppr = style.element.get_or_add_pPr()
    if ppr.find(qn("w:shd")) is not None:
        return
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), fill)
    ppr.insert_element_before(shd, *_AFTER_SHD)


def _set_indent_zero(style) -> None:
    """取消首行/左缩进；必须同时清掉 firstLineChars，否则中文段落仍按字符缩进。"""
    ppr = style.element.get_or_add_pPr()
    ind = ppr.find(qn("w:ind"))
    if ind is None:
        ind = OxmlElement("w:ind")
        ppr.append(ind)
    for key in ("w:firstLine", "w:firstLineChars", "w:left", "w:leftChars"):
        ind.set(qn(key), "0")


def _set_outline(style, level: int) -> None:
    ppr = style.element.get_or_add_pPr()
    for node in ppr.findall(qn("w:outlineLvl")):
        ppr.remove(node)
    node = OxmlElement("w:outlineLvl")
    node.set(qn("w:val"), str(level))
    ppr.insert_element_before(node, "w:divId", "w:cnfStyle", "w:rPr",
                              "w:sectPr", "w:pPrChange")


def _set_caption_spacing(doc) -> None:
    """收紧题注段前间距：表题 0.5 行，图题段前/段后各 0.25 行。"""
    # 以文档网格 15.7 pt/行为准；beforeLines/afterLines 为百分之一行
    for name, before_lines, after_lines in (("表格标注", 50, 0), ("图片标注", 25, 25)):
        style = doc.styles[name]
        ppr = style.element.get_or_add_pPr()
        spacing = ppr.find(qn("w:spacing"))
        if spacing is None:
            spacing = OxmlElement("w:spacing")
            ppr.insert_element_before(
                spacing, "w:ind", "w:contextualSpacing", "w:mirrorIndents",
                "w:suppressOverlap", "w:jc", "w:textDirection", "w:textAlignment",
                "w:textboxTightWrap", "w:outlineLvl", "w:divId", "w:cnfStyle",
                "w:rPr", "w:sectPr", "w:pPrChange",
            )
        spacing.set(qn("w:beforeLines"), str(before_lines))
        spacing.set(qn("w:before"), str(round(before_lines * 15.7 / 100 * 20)))
        spacing.set(qn("w:afterLines"), str(after_lines))
        spacing.set(qn("w:after"), str(round(after_lines * 15.7 / 100 * 20)))


def _add_book_styles(doc) -> None:
    """参考书没有的本书扩展样式。"""
    # 目录层级：专题=1 级、章=2 级、节以下不进目录
    _set_outline(doc.styles["章标题"], 1)
    _set_outline(doc.styles["节标题"], 2)
    _set_outline(doc.styles["项标题"], 3)
    _set_outline(doc.styles["款标题"], 4)

    part = _ensure_style(doc, "专题标题", base="章标题")
    _set_style_font(part, size=28)
    _set_outline(part, 0)
    part.paragraph_format.space_before = Pt(0)
    part.paragraph_format.space_after = Pt(0)

    front = _ensure_style(doc, "前置标题", base="章标题")
    _set_outline(front, 0)

    tip = _ensure_style(doc, "提示")
    _set_style_font(tip, east="楷体", size=10.5)
    _set_indent_zero(tip)
    tip.paragraph_format.space_before = Pt(3)
    tip.paragraph_format.space_after = Pt(3)
    _add_left_border(tip)

    code = _ensure_style(doc, "代码")
    _set_style_font(code, east="宋体", ascii_="Consolas", size=8.5)
    _set_indent_zero(code)
    code.paragraph_format.space_before = Pt(3)
    code.paragraph_format.space_after = Pt(3)
    code.paragraph_format.line_spacing = 1.0
    _add_shading(code, fill="F6F6F6")

    caption = _ensure_style(doc, "代码说明")
    _set_style_font(caption, east="宋体", size=9)
    _set_indent_zero(caption)
    caption.paragraph_format.space_before = Pt(6)
    caption.paragraph_format.space_after = Pt(0)
    caption.paragraph_format.keep_with_next = True

    _set_caption_spacing(doc)


def _fix_section(doc) -> None:
    section = doc.sections[0]

    sect = section._sectPr
    # 单章样张不按双页起排
    for node in sect.findall(qn("w:type")):
        sect.remove(node)
    pg_sz = sect.find(qn("w:pgSz"))
    if pg_sz is not None:
        pg_sz.set(qn("w:w"), "10490")
        pg_sz.set(qn("w:h"), "14742")
    pg_mar = sect.find(qn("w:pgMar"))
    if pg_mar is not None:
        for key, value in {
            "top": "1361", "right": "964", "bottom": "1134",
            "left": "1134", "header": "1021", "footer": "851", "gutter": "0",
        }.items():
            pg_mar.set(qn("w:" + key), value)
    grid = sect.find(qn("w:docGrid"))
    if grid is None:
        grid = OxmlElement("w:docGrid")
        sect.append(grid)
    grid.set(qn("w:type"), "linesAndChars")
    grid.set(qn("w:linePitch"), "314")
    grid.set(qn("w:charSpace"), "-410")
    if sect.find(qn("w:titlePg")) is None:
        sect.append(OxmlElement("w:titlePg"))


def _fix_normal(doc) -> None:
    normal = doc.styles["Normal"]
    # 参考文件正文段的实际缩进是 416 twips（2 字符）；样式里的 636 是旧缓存值
    normal.paragraph_format.first_line_indent = Pt(20.8)
    normal.paragraph_format.widow_control = True
    rpr = normal.element.get_or_add_rPr()
    _rfonts(rpr).set(qn("w:eastAsia"), "宋体")


def build_template(ref_path: str | Path, out_path: str | Path) -> Path:
    ref_path = Path(ref_path)
    out_path = Path(out_path)
    if not ref_path.exists():
        raise FileNotFoundError(f"找不到格式参考文件：{ref_path}")

    doc = Document(str(ref_path))
    body = doc.element.body
    sect = body.find(qn("w:sectPr"))
    if sect is None:
        raise RuntimeError("参考文件缺少 sectPr（页面设置）")
    for child in list(body):
        if child is not sect:
            body.remove(child)

    _fix_section(doc)
    _fix_normal(doc)
    _add_book_styles(doc)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    doc.save(str(out_path))
    return out_path
