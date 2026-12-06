"""把教材 Markdown 转成按出版社格式排版的 Word 文档。

只负责单章正文；书籍骨架（封面、目录、篇页）由 build.py 处理。
块级规则与 tools/print/md2typst.py 保持一致，但输出目标是 python-docx。
"""
from __future__ import annotations

import re
import sys
from pathlib import Path
from urllib.parse import unquote

from docx import Document
from docx.enum.table import WD_ALIGN_VERTICAL, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Mm, Pt
from markdown_it import MarkdownIt
from PIL import Image

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from tools.print.mermaid_render import render_png  # noqa: E402

MARKER_DIR = REPO_ROOT / "build" / "mermaid"

_MD = MarkdownIt("commonmark").enable(["table", "strikethrough"])

CAPTION_RE = re.compile(r"^(?P<kind>图|表|例)\s*(?P<chap>\d+|[A-Z])\s*-(?P<num>\d+)\s*[：:]\s*(?P<title>.+)$")
CHAPTER_RE = re.compile(r"^第\s*(\d+)\s*章\s*(.+)$")
SECTION_RE = re.compile(r"^(\d+(?:\.\d+)+)\s*(.*)$")
ITEM_RE = re.compile(r"^(?:(例|习题)\s*)?(\d+)-(\d+)\s*[：:]?\s*(.*)$")
TRAINING_RE = re.compile(r"^(综合实训|实训)\s*(\d+)-(\d+)\s*[：:]?\s*(.*)$")
CODE_CAPTION_RE = re.compile(r"^代码\s*\d+-\d+-\d+")
TASK_RE = re.compile(r"^\[([ xX])\]\s*(.*)$")

PUNCT_END = ("。", "？", "！", "：", "；", ".", "?", "!", ":", ";")
TEXT_WIDTH_MM = 148.0
FIGURE_MAX_WIDTH_MM = 145.0
FIGURE_MAX_HEIGHT_MM = 185.0


def _meaningful(children):
    return [c for c in (children or []) if not (c.type == "text" and c.content == "")]


def _plain(inline) -> str:
    return "".join(c.content for c in (inline.children or []) if c.type == "text")


def _caption_of(inline):
    children = _meaningful(inline.children)
    if len(children) == 3 and children[0].type == "em_open" and children[1].type == "text" \
            and children[2].type == "em_close":
        match = CAPTION_RE.match(children[1].content.strip())
        if match:
            return match.groupdict()
    return None


def _only_image(inline):
    """段落只含一个图片时返回 (src, alt)；混有其他文字时返回 None。"""
    children = _meaningful(inline.children)
    if len(children) == 1 and children[0].type == "image":
        token = children[0]
        return token.attrs.get("src", ""), token.content.strip()
    return None


def _bold_only(inline):
    """独立成段、整段加粗且像标题的短句；问句与长句仍按正文强调处理。"""
    children = _meaningful(inline.children)
    if len(children) < 3 or children[0].type != "strong_open":
        return None
    depth = 0
    for index, child in enumerate(children):
        if child.type == "strong_open":
            depth += 1
        elif child.type == "strong_close":
            depth -= 1
            if depth == 0:
                if index != len(children) - 1:
                    return None
                text = "".join(c.content for c in children[1:-1] if c.type == "text").strip()
                if len(text) > 24 or text.endswith(PUNCT_END):
                    return None
                return text
    return None


def _normalize_chapter(text: str) -> str:
    match = CHAPTER_RE.match(text.strip())
    if not match:
        return text.strip()
    return f"第 {match.group(1)} 章  {match.group(2).strip()}"


def _normalize_numbered(text: str) -> str:
    match = SECTION_RE.match(text.strip())
    if not match:
        return text.strip()
    title = match.group(2).strip()
    return f"{match.group(1)}  {title}" if title else match.group(1)


def _normalize_item(text: str) -> str:
    match = ITEM_RE.match(text.strip())
    if not match:
        return text.strip()
    kind, chap, num, title = match.groups()
    head = f"{kind or ''}{chap}-{num}"
    return f"{head}  {title.strip()}" if title.strip() else head


def _strip_component_marker(text: str) -> str:
    return re.sub(r"^[◇◆■□]\s*", "", text.strip())


def _display_width(text: str) -> int:
    width = 0
    for ch in text:
        if ch in r"\*_`":
            continue
        width += 2 if ord(ch) > 0x2E80 else 1
    return width


def _column_widths(rows, ncols: int) -> list[float]:
    raw = []
    for col in range(ncols):
        widest = max(
            (_display_width(_plain(row[col]) if row[col] is not None else "")
             for row in rows if col < len(row)),
            default=4,
        )
        raw.append(max(widest, 4))
    weights = [width ** 0.6 for width in raw]
    total = sum(weights)
    shares = [max(weight / total, 0.09) for weight in weights]
    scale = sum(shares)
    return [TEXT_WIDTH_MM * share / scale for share in shares]


class DocxBuilder:
    def __init__(self, doc, resolve_mermaid=True, base_dir=None):
        self.doc = doc
        self.resolve_mermaid = resolve_mermaid
        self.base_dir = Path(base_dir) if base_dir is not None else None
        self.tokens = []
        self.pending_table_caption = None
        self.warnings: list[str] = []
        self.captions: dict[str, list[int]] = {"图": [], "表": [], "例": []}

    # ---------- inline ----------
    def _add_run(self, paragraph, text, *, bold=False, italic=False, code=False):
        if not text:
            return None
        run = paragraph.add_run(text)
        run.bold = bold
        run.italic = italic
        if code:
            run.font.name = "Consolas"
            run.font.size = Pt(9.5)
            rpr = run._element.get_or_add_rPr()
            fonts = rpr.find(qn("w:rFonts"))
            if fonts is None:
                fonts = OxmlElement("w:rFonts")
                rpr.insert(0, fonts)
            fonts.set(qn("w:ascii"), "Consolas")
            fonts.set(qn("w:hAnsi"), "Consolas")
            shd = OxmlElement("w:shd")
            shd.set(qn("w:val"), "clear")
            shd.set(qn("w:color"), "auto")
            shd.set(qn("w:fill"), "F2F2F2")
            rpr.append(shd)
        return run

    def _add_inline(self, paragraph, inline, *, force_bold=False, skip_prefix=None,
                    strip_emoji=False):
        bold = force_bold
        italic = False
        skip = skip_prefix
        for child in inline.children or []:
            kind = child.type
            if kind == "text":
                text = child.content
                if strip_emoji:
                    text = text.replace("💡", "").lstrip()
                if skip is not None:
                    if text.startswith(skip):
                        text = text[len(skip):]
                        skip = None
                    elif skip and skip.startswith(text):
                        skip = skip[len(text):]
                        continue
                    else:
                        skip = None
                self._add_run(paragraph, text, bold=bold, italic=italic)
            elif kind == "code_inline":
                self._add_run(paragraph, child.content, bold=bold, code=True)
            elif kind == "strong_open":
                bold = True
            elif kind == "strong_close":
                bold = force_bold
            elif kind == "em_open":
                italic = True
            elif kind == "em_close":
                italic = False
            elif kind == "s_open":
                pass
            elif kind == "s_close":
                pass
            elif kind == "hardbreak":
                paragraph.add_run().add_break()
            elif kind == "softbreak":
                pass
            elif kind == "image":
                self._add_run(paragraph, child.content or "")
            # link_open / link_close / html_inline：只保留文字

    # ---------- blocks ----------
    def render(self, text: str) -> None:
        self.tokens = _MD.parse(text)
        i = 0
        while i < len(self.tokens):
            i = self._render_block(i)
        if self.pending_table_caption is not None:
            self.warnings.append("表题后没有紧跟表格：" + self.pending_table_caption["title"])

    def _render_block(self, i):
        token = self.tokens[i]
        kind = token.type

        if kind == "heading_open":
            level = int(token.tag[1])
            plain = _plain(self.tokens[i + 1])
            self._add_heading(level, plain)
            return i + 3

        if kind == "paragraph_open":
            inline = self.tokens[i + 1]
            image = _only_image(inline)
            if image is not None:
                src, alt = image
                following = self.tokens[i + 3] if i + 3 < len(self.tokens) else None
                caption, consumed = None, 3
                if following is not None and following.type == "paragraph_open":
                    candidate = _caption_of(self.tokens[i + 4])
                    if candidate and candidate["kind"] == "图":
                        caption, consumed = candidate, 4
                self._add_picture(src, caption, alt)
                return i + consumed

            caption = _caption_of(inline)
            if caption:
                if caption["kind"] == "表":
                    self.pending_table_caption = caption
                else:
                    self._add_caption(caption)
                return i + 3

            pseudo = _bold_only(inline)
            if pseudo is not None:
                p = self.doc.add_paragraph(style="款标题")
                p.add_run(pseudo)
                return i + 3

            if CODE_CAPTION_RE.match(_plain(inline).strip()):
                following = self.tokens[i + 3] if i + 3 < len(self.tokens) else None
                if following is not None and following.type in ("fence", "code_block") \
                        and (following.info or "").strip().split(" ")[0] != "mermaid":
                    p = self.doc.add_paragraph(style="代码说明")
                    self._add_inline(p, inline)
                    return i + 3

            p = self.doc.add_paragraph(style="Normal")
            self._add_inline(p, inline)
            return i + 3

        if kind in ("bullet_list_open", "ordered_list_open"):
            return self._render_list(i, 0)

        if kind == "blockquote_open":
            return self._render_blockquote(i)

        if kind == "table_open":
            caption = self.pending_table_caption
            self.pending_table_caption = None
            return self._render_table(i, caption)

        if kind in ("fence", "code_block"):
            if kind == "fence" and (token.info or "").strip().split(" ")[0] == "mermaid" \
                    and self.resolve_mermaid:
                following = self.tokens[i + 1] if i + 1 < len(self.tokens) else None
                caption = None
                consumed = 1
                if following is not None and following.type == "paragraph_open":
                    candidate = _caption_of(self.tokens[i + 2])
                    if candidate and candidate["kind"] == "图":
                        caption = candidate
                        consumed = 4
                self._add_figure(token.content, caption)
                return i + consumed
            p = self.doc.add_paragraph(style="代码")
            lines = token.content.rstrip("\n").split("\n")
            for index, line in enumerate(lines):
                run = p.add_run(line)
                run.font.name = "Consolas"
                if index < len(lines) - 1:
                    run.add_break()
            return i + 1

        if kind == "hr":
            return i + 1

        return i + 1

    def _add_heading(self, level: int, text: str) -> None:
        text = text.strip()
        if level == 1:
            style, text = "章标题", _normalize_chapter(text)
        elif level == 2:
            style = "节标题"
            text = _strip_component_marker(text)
            training = TRAINING_RE.match(text)
            if training:
                label = "综合实训" if training.group(1) == "综合实训" else "实训"
                head = f"{label}{training.group(2)}-{training.group(3)}"
                tail = training.group(4).strip()
                text = f"{head}  {tail}" if tail else head
            elif SECTION_RE.match(text):
                text = _normalize_numbered(text)
        elif level == 3:
            if ITEM_RE.match(text):
                style, text = "款标题", _normalize_item(text)
            else:
                style = "项标题"
                if SECTION_RE.match(text):
                    text = _normalize_numbered(text)
                else:
                    text = _strip_component_marker(text)
        else:
            style, text = "款标题", _normalize_item(text)
        p = self.doc.add_paragraph(style=style)
        p.add_run(text)

    def _add_caption(self, caption) -> None:
        self.captions.setdefault(caption["kind"], []).append(int(caption["num"]))
        text = f"{caption['kind']}{caption['chap']}-{caption['num']}  {caption['title'].strip()}"
        if caption["kind"] == "图":
            style = "图片标注"
        elif caption["kind"] == "表":
            style = "表格标注"
        else:
            style = "款标题"
        p = self.doc.add_paragraph(style=style)
        p.add_run(text)

    def _add_figure(self, block: str, caption) -> None:
        png = render_png(block, MARKER_DIR)
        with Image.open(png) as image:
            px_w, px_h = image.size
        natural_w = px_w / 3 * 0.13
        natural_h = px_h / 3 * 0.13
        width_mm = min(FIGURE_MAX_WIDTH_MM, natural_w)
        if natural_w and natural_h * width_mm / natural_w > FIGURE_MAX_HEIGHT_MM:
            width_mm = natural_w * FIGURE_MAX_HEIGHT_MM / natural_h
        p = self.doc.add_paragraph(style="图片样式")
        p.add_run().add_picture(str(png), width=Mm(width_mm))
        if caption is not None:
            self._add_caption(caption)
        else:
            self.warnings.append("插图缺少图题")

    def _add_picture(self, src: str, caption, alt: str = "") -> None:
        """插入 Markdown 图片段：相对 base_dir 解析，按版心宽缩放。"""
        raw = unquote(src)
        path = Path(raw)
        if not path.is_absolute():
            path = (self.base_dir or Path.cwd()) / path
        if not path.exists():
            self.warnings.append(f"图片文件缺失：{src}")
            p = self.doc.add_paragraph(style="Normal")
            self._add_run(p, alt or src)
            return
        with Image.open(path) as image:
            px_w, px_h = image.size
        width_mm = FIGURE_MAX_WIDTH_MM
        if px_w and px_h * width_mm / px_w > FIGURE_MAX_HEIGHT_MM:
            width_mm = px_w * FIGURE_MAX_HEIGHT_MM / px_h
        p = self.doc.add_paragraph(style="图片样式")
        p.add_run().add_picture(str(path), width=Mm(width_mm))
        if caption is not None:
            self._add_caption(caption)
        else:
            self.warnings.append("插图缺少图题")

    def _render_blockquote(self, i: int) -> int:
        i += 1
        while self.tokens[i].type != "blockquote_close":
            token = self.tokens[i]
            if token.type == "paragraph_open":
                p = self.doc.add_paragraph(style="提示")
                self._add_inline(p, self.tokens[i + 1], strip_emoji=True)
                i += 3
            elif token.type in ("bullet_list_open", "ordered_list_open"):
                i = self._render_list(i, 0)
            elif token.type in ("fence", "code_block"):
                i = self._render_block(i)
            else:
                i += 1
        return i + 1

    def _skip_list(self, i: int) -> int:
        open_type = self.tokens[i].type
        close_type = "bullet_list_close" if open_type == "bullet_list_open" else "ordered_list_close"
        depth = 0
        while i < len(self.tokens):
            if self.tokens[i].type == open_type:
                depth += 1
            elif self.tokens[i].type == close_type:
                depth -= 1
                if depth == 0:
                    return i + 1
            i += 1
        return i

    def _render_list(self, i: int, depth: int) -> int:
        ordered = self.tokens[i].type == "ordered_list_open"
        close_type = "ordered_list_close" if ordered else "bullet_list_close"
        i += 1
        number = 1
        while i < len(self.tokens) and self.tokens[i].type != close_type:
            if self.tokens[i].type != "list_item_open":
                i += 1
                continue
            i += 1
            paragraphs = []
            nested = []
            while i < len(self.tokens) and self.tokens[i].type != "list_item_close":
                token = self.tokens[i]
                if token.type == "paragraph_open":
                    paragraphs.append(self.tokens[i + 1])
                    i += 3
                elif token.type in ("bullet_list_open", "ordered_list_open"):
                    nested.append(i)
                    i = self._skip_list(i)
                elif token.type == "blockquote_open":
                    i = self._render_blockquote(i)
                elif token.type in ("fence", "code_block"):
                    i = self._render_block(i)
                else:
                    i += 1
            for index, inline in enumerate(paragraphs):
                p = self.doc.add_paragraph(style="Normal")
                if index == 0:
                    plain = _plain(inline).strip()
                    task = TASK_RE.match(plain)
                    if task:
                        prefix = "■ " if task.group(1).lower() == "x" else "□ "
                        self._add_run(p, prefix)
                        marker = plain[:task.start(2) - task.start(0)]
                        self._add_inline(p, inline, skip_prefix=marker)
                    else:
                        if ordered:
                            prefix = f"（{number}）" if depth == 0 else f"{number}）"
                        else:
                            # 条目自带 A. / （1） / 1. 等序号时，不再叠加圆点
                            prefix = "" if re.match(r"^([A-Za-z][.、]|（\d+）|\d+[.、])", plain) else "·"
                        self._add_run(p, prefix)
                        self._add_inline(p, inline)
                else:
                    self._add_inline(p, inline)
            for nested_i in nested:
                self._render_list(nested_i, depth + 1)
            if ordered:
                number += 1
            i += 1
        return i + 1

    def _parse_table(self, i: int):
        i += 1
        rows = []
        current = None
        while self.tokens[i].type != "table_close":
            token = self.tokens[i]
            if token.type == "tr_open":
                current = []
                i += 1
            elif token.type == "tr_close":
                if current is not None:
                    rows.append(current)
                current = None
                i += 1
            elif token.type in ("th_open", "td_open"):
                if current is not None:
                    current.append(self.tokens[i + 1])
                i += 3
            else:
                i += 1
        return i + 1, rows

    def _render_table(self, i: int, caption) -> int:
        i, rows = self._parse_table(i)
        if not rows:
            return i
        ncols = max(len(row) for row in rows)
        for row in rows:
            while len(row) < ncols:
                row.append(None)
        if caption is not None:
            self._add_caption(caption)
        else:
            self.warnings.append("表格缺少题注")

        widths = _column_widths(rows, ncols)
        table = self.doc.add_table(rows=len(rows), cols=ncols)
        table.style = "Table Grid"
        table.alignment = WD_TABLE_ALIGNMENT.CENTER
        table.autofit = False

        for col, width in enumerate(widths):
            table.columns[col].width = Mm(width)

        for r, row in enumerate(rows):
            row_pr = table.rows[r]._tr.get_or_add_trPr()
            cant = OxmlElement("w:cantSplit")
            row_pr.insert_element_before(cant, "w:trHeight", "w:tblHeader",
                                         "w:tblCellSpacing", "w:jc", "w:hidden")
            if r == 0:
                header = OxmlElement("w:tblHeader")
                row_pr.insert_element_before(header, "w:tblCellSpacing", "w:jc", "w:hidden")
            for c in range(ncols):
                cell = table.cell(r, c)
                cell.width = Mm(widths[c])
                cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
                p = cell.paragraphs[0]
                p.style = "表格样式"
                inline = row[c]
                if inline is not None:
                    self._add_inline(p, inline, force_bold=(r == 0))
        return i


def convert_markdown(doc, text: str, *, resolve_mermaid: bool = True,
                     base_dir=None) -> DocxBuilder:
    builder = DocxBuilder(doc, resolve_mermaid=resolve_mermaid, base_dir=base_dir)
    builder.render(text)
    return builder
