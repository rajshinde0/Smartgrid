"""Render a project Markdown document as a Word .docx file.

    python tools/make_docx.py                      # the full report
    python tools/make_docx.py --study              # the presentation study guide
    python tools/make_docx.py --contributions      # the individual-contributions note
    python tools/make_docx.py --in X.md --out Y.docx [--plain]

Why a converter and not pandoc: pandoc is not installed on the machine this
project is built on, and adding a binary dependency to hand in one file is a bad
trade. This handles exactly the Markdown the project's own `report` module
emits -- headings, pipe tables, figures with italic captions, fenced code,
blockquotes and lists -- and nothing else, which is why it fits in one file.

The .docx is a *derived* artefact. `docs/PROJECT_REPORT.md` stays canonical;
re-run this after the notebooks change anything.
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor

ROOT = Path(__file__).resolve().parent.parent

# Matches the project's own palette (src/viz.py) so the document and the
# figures it embeds do not look like they came from different places.
INK = RGBColor(0x0B, 0x0B, 0x0B)
INK_2 = RGBColor(0x52, 0x51, 0x4E)
INK_3 = RGBColor(0x89, 0x87, 0x81)
DEEP = RGBColor(0x20, 0x45, 0x37)
RULE = "E1E0D9"
HEAD_FILL = "F2F2EE"

BODY_FONT = "Georgia"
SANS_FONT = "Calibri"
MONO_FONT = "Consolas"

MAX_IMAGE_IN = 6.1


# --------------------------------------------------------------------------
# Low-level docx helpers. python-docx has no API for several of these, so they
# are built from the underlying XML.
# --------------------------------------------------------------------------
def shade(element, fill: str) -> None:
    """Paint a solid background behind a paragraph or table cell."""
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:fill"), fill)
    element.get_or_add_pPr().append(shd) if element.tag.endswith("}p") else \
        element.get_or_add_tcPr().append(shd)


def cell_shade(cell, fill: str) -> None:
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:fill"), fill)
    cell._tc.get_or_add_tcPr().append(shd)


def para_shade(paragraph, fill: str) -> None:
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:fill"), fill)
    paragraph._p.get_or_add_pPr().append(shd)


def para_border(paragraph, *, left: str | None = None, bottom: str | None = None,
                size: int = 6) -> None:
    pbdr = OxmlElement("w:pBdr")
    for side, colour in (("left", left), ("bottom", bottom)):
        if colour is None:
            continue
        el = OxmlElement(f"w:{side}")
        el.set(qn("w:val"), "single")
        el.set(qn("w:sz"), str(size))
        el.set(qn("w:space"), "6")
        el.set(qn("w:color"), colour)
        pbdr.append(el)
    paragraph._p.get_or_add_pPr().append(pbdr)


def table_borders(table, colour: str = RULE) -> None:
    tbl_pr = table._tbl.tblPr
    borders = OxmlElement("w:tblBorders")
    for side in ("top", "left", "bottom", "right", "insideH", "insideV"):
        el = OxmlElement(f"w:{side}")
        el.set(qn("w:val"), "single")
        el.set(qn("w:sz"), "4")
        el.set(qn("w:color"), colour)
        borders.append(el)
    tbl_pr.append(borders)


def repeat_header(row) -> None:
    """Make a table's header row reappear after a page break."""
    tr_pr = row._tr.get_or_add_trPr()
    el = OxmlElement("w:tblHeader")
    el.set(qn("w:val"), "true")
    tr_pr.append(el)


def add_hyperlink(paragraph, url: str, text: str, size: Pt) -> None:
    part = paragraph.part
    r_id = part.relate_to(
        url, "http://schemas.openxmlformats.org/officeDocument/2006/relationships/hyperlink",
        is_external=True)
    link = OxmlElement("w:hyperlink")
    link.set(qn("r:id"), r_id)
    run = OxmlElement("w:r")
    r_pr = OxmlElement("w:rPr")
    for tag, val in (("w:color", "204537"), ("w:u", "single")):
        el = OxmlElement(tag)
        el.set(qn("w:val"), "single" if tag == "w:u" else val)
        r_pr.append(el)
    fonts = OxmlElement("w:rFonts")
    fonts.set(qn("w:ascii"), BODY_FONT)
    fonts.set(qn("w:hAnsi"), BODY_FONT)
    r_pr.append(fonts)
    sz = OxmlElement("w:sz")
    sz.set(qn("w:val"), str(int(size.pt * 2)))
    r_pr.append(sz)
    run.append(r_pr)
    t = OxmlElement("w:t")
    t.text = text
    t.set(qn("xml:space"), "preserve")
    run.append(t)
    link.append(run)
    paragraph._p.append(link)


def add_field(paragraph, instruction: str) -> None:
    """Insert a Word field (page number, TOC) as a run."""
    run = paragraph.add_run()
    begin = OxmlElement("w:fldChar")
    begin.set(qn("w:fldCharType"), "begin")
    instr = OxmlElement("w:instrText")
    instr.set(qn("xml:space"), "preserve")
    instr.text = instruction
    sep = OxmlElement("w:fldChar")
    sep.set(qn("w:fldCharType"), "separate")
    end = OxmlElement("w:fldChar")
    end.set(qn("w:fldCharType"), "end")
    for el in (begin, instr, sep, end):
        run._r.append(el)


# --------------------------------------------------------------------------
# Inline Markdown
# --------------------------------------------------------------------------
INLINE = re.compile(
    r"(\*\*.+?\*\*"          # bold
    r"|(?<!\*)\*(?!\*).+?(?<!\*)\*(?!\*)"   # italic
    r"|`[^`]+`"              # code
    r"|\[[^\]]+\]\([^)]+\)"  # link
    r"|<https?://[^>]+>)",   # autolink
    re.DOTALL)


def write_inline(paragraph, text: str, *, size: Pt, colour=INK,
                 base_italic: bool = False, base_bold: bool = False,
                 font: str = BODY_FONT) -> None:
    """Emit `text` into `paragraph`, honouring inline Markdown."""
    text = text.replace("\n", " ")
    for piece in INLINE.split(text):
        if not piece:
            continue
        bold, italic, mono, link_url = base_bold, base_italic, False, None
        body = piece

        if piece.startswith("**") and piece.endswith("**") and len(piece) > 4:
            bold, body = True, piece[2:-2]
        elif piece.startswith("*") and piece.endswith("*") and len(piece) > 2:
            italic, body = True, piece[1:-1]
        elif piece.startswith("`") and piece.endswith("`"):
            mono, body = True, piece[1:-1]
        elif piece.startswith("[") and "](" in piece:
            body, link_url = piece[1:piece.index("](")], piece[piece.index("](") + 2:-1]
        elif piece.startswith("<http"):
            body = link_url = piece[1:-1]

        if link_url:
            add_hyperlink(paragraph, link_url, body, size)
            continue

        run = paragraph.add_run(body)
        run.font.name = MONO_FONT if mono else font
        run.font.size = Pt(size.pt - 0.5) if mono else size
        run.font.bold = bold
        run.font.italic = italic
        run.font.color.rgb = colour


# --------------------------------------------------------------------------
# Block Markdown
# --------------------------------------------------------------------------
class Renderer:
    def __init__(self, doc: Document, *, body_pt: float = 10.5,
                 skip_h1: bool = True):
        self.doc = doc
        self.body = Pt(body_pt)
        # With a cover page the H1 is already shown there, so it is dropped.
        # Without one (a short standalone document) it is the page's title.
        self.skip_h1 = skip_h1
        self.figures = 0
        self.tables = 0
        self.missing_images: list[str] = []

    # -- paragraphs ------------------------------------------------------
    def paragraph(self, text: str, *, style: str | None = None, size: Pt | None = None,
                  colour=INK, italic=False, bold=False, space_after=7,
                  space_before=0, font=BODY_FONT, align=None):
        p = self.doc.add_paragraph(style=style)
        p.paragraph_format.space_after = Pt(space_after)
        p.paragraph_format.space_before = Pt(space_before)
        p.paragraph_format.line_spacing = 1.18
        if align is not None:
            p.alignment = align
        write_inline(p, text, size=size or self.body, colour=colour,
                     base_italic=italic, base_bold=bold, font=font)
        return p

    def title(self, text: str):
        """The document's own name, when there is no cover page to carry it."""
        p = self.doc.add_paragraph()
        p.paragraph_format.space_after = Pt(9)
        run = p.add_run(re.sub(r"[*`]", "", text))
        run.font.name = SANS_FONT
        run.font.size = Pt(22)
        run.font.bold = True
        run.font.color.rgb = DEEP
        para_border(p, bottom=RULE, size=8)
        return p

    def heading(self, level: int, text: str):
        # Markdown ## is the report's top section level; map it to Heading 1.
        sizes = {2: 17, 3: 13, 4: 11.5}
        if level == 2:
            self.doc.add_paragraph().add_run().add_break(WD_BREAK.PAGE)
        p = self.doc.add_paragraph()
        p.paragraph_format.space_before = Pt(2 if level == 2 else 13)
        p.paragraph_format.space_after = Pt(6 if level == 2 else 4)
        p.paragraph_format.keep_with_next = True
        clean = re.sub(r"[*`]", "", text)
        run = p.add_run(clean)
        run.font.name = SANS_FONT
        run.font.size = Pt(sizes.get(level, 11))
        run.font.bold = True
        run.font.color.rgb = DEEP if level == 2 else INK
        # An outline level makes the heading show up in Word's navigation pane
        # and lets the table of contents field find it.
        ppr = p._p.get_or_add_pPr()
        outline = OxmlElement("w:outlineLvl")
        outline.set(qn("w:val"), str(level - 2))
        ppr.append(outline)
        if level == 2:
            para_border(p, bottom=RULE, size=8)
        return p

    def quote(self, lines: list[str]):
        p = self.doc.add_paragraph()
        p.paragraph_format.left_indent = Inches(0.28)
        p.paragraph_format.space_before = Pt(8)
        p.paragraph_format.space_after = Pt(10)
        p.paragraph_format.line_spacing = 1.18
        para_border(p, left="C3C2B7", size=12)
        write_inline(p, " ".join(lines), size=self.body, colour=INK_2)

    def code(self, lines: list[str]):
        p = self.doc.add_paragraph()
        p.paragraph_format.left_indent = Inches(0.14)
        p.paragraph_format.space_before = Pt(7)
        p.paragraph_format.space_after = Pt(9)
        p.paragraph_format.line_spacing = 1.06
        para_shade(p, HEAD_FILL)
        run = p.add_run("\n".join(lines))
        run.font.name = MONO_FONT
        run.font.size = Pt(8.5)
        run.font.color.rgb = INK

    def figure(self, alt: str, rel_path: str):
        path = (ROOT / "docs" / rel_path).resolve()
        if not path.is_file():
            path = (ROOT / rel_path.lstrip("./")).resolve()
        if not path.is_file():
            self.missing_images.append(rel_path)
            self.paragraph(f"[missing figure: {rel_path}]", size=Pt(9), colour=INK_3,
                           italic=True)
            return
        self.figures += 1
        p = self.doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_before = Pt(10)
        p.paragraph_format.space_after = Pt(3)
        p.paragraph_format.keep_with_next = True
        p.add_run().add_picture(str(path), width=Inches(MAX_IMAGE_IN))
        cap = self.doc.add_paragraph()
        cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
        cap.paragraph_format.space_after = Pt(12)
        run = cap.add_run(f"Figure {self.figures}. {alt}")
        run.font.name = SANS_FONT
        run.font.size = Pt(8.5)
        run.font.color.rgb = INK_3

    def table(self, rows: list[list[str]]):
        if not rows:
            return
        self.tables += 1
        cols = max(len(r) for r in rows)
        rows = [r + [""] * (cols - len(r)) for r in rows]
        # Wide tables only fit if the type shrinks.
        pt = 8.5 if cols <= 5 else 7.5 if cols <= 8 else 6.5 if cols <= 12 else 5.8
        table = self.doc.add_table(rows=len(rows), cols=cols)
        table.alignment = WD_TABLE_ALIGNMENT.CENTER
        table.autofit = True
        table_borders(table)
        numeric = re.compile(r"^[−\-+]?[\d,.]+%?$|^[−\-+]?[\d,.]+\s*(kW|kWh|°C|h)$")
        for i, row in enumerate(rows):
            for j, text in enumerate(row):
                cell = table.cell(i, j)
                cell.text = ""
                p = cell.paragraphs[0]
                p.paragraph_format.space_before = Pt(1.5)
                p.paragraph_format.space_after = Pt(1.5)
                p.paragraph_format.line_spacing = 1.0
                stripped = text.strip()
                if i > 0 and numeric.match(re.sub(r"[*`]", "", stripped)):
                    p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
                write_inline(p, stripped, size=Pt(pt),
                             colour=INK_2 if i == 0 else INK,
                             base_bold=(i == 0),
                             font=SANS_FONT if i == 0 else BODY_FONT)
                if i == 0:
                    cell_shade(cell, HEAD_FILL)
        repeat_header(table.rows[0])
        self.doc.add_paragraph().paragraph_format.space_after = Pt(4)

    # -- the driver ------------------------------------------------------
    def render(self, text: str) -> None:
        # The report carries <!-- BEGIN:block --> markers for the generated
        # sections. They are scaffolding, not content.
        text = re.sub(r"<!--.*?-->", "", text, flags=re.DOTALL)
        lines = text.split("\n")
        i, n = 0, len(lines)
        buf: list[str] = []

        def flush():
            nonlocal buf
            if buf:
                self.paragraph(" ".join(buf))
                buf = []

        while i < n:
            line = lines[i]
            stripped = line.strip()

            if not stripped:
                flush()
                i += 1
                continue

            if stripped.startswith("```"):
                flush()
                i += 1
                block = []
                while i < n and not lines[i].strip().startswith("```"):
                    block.append(lines[i])
                    i += 1
                self.code(block)
                i += 1
                continue

            m = re.match(r"^(#{1,6})\s+(.*)$", stripped)
            if m:
                flush()
                level, title = len(m.group(1)), m.group(2)
                if level == 1:
                    if self.skip_h1:
                        i += 1      # already shown on the cover page
                        continue
                    self.title(title)
                    i += 1
                    continue
                self.heading(level, title)
                i += 1
                continue

            if stripped in {"---", "***", "___"}:
                flush()
                i += 1
                continue

            m = re.match(r"^!\[(.*?)\]\((.+?)\)$", stripped)
            if m:
                flush()
                alt, path = m.group(1), m.group(2)
                self.figure(alt, path)
                # A generated figure is followed by its italic takeaway.
                j = i + 1
                while j < n and not lines[j].strip():
                    j += 1
                if j < n and lines[j].strip().startswith("*") and \
                        not lines[j].strip().startswith("**"):
                    cap = []
                    while j < n and lines[j].strip():
                        cap.append(lines[j].strip())
                        j += 1
                    body = " ".join(cap).strip()
                    if body.startswith("*") and body.endswith("*"):
                        body = body[1:-1]
                    self.paragraph(body, size=Pt(9.5), colour=INK_2, italic=True,
                                   space_after=12)
                    i = j
                    continue
                i += 1
                continue

            if stripped.startswith("> "):
                flush()
                block = []
                while i < n and lines[i].strip().startswith(">"):
                    block.append(lines[i].strip().lstrip("> ").rstrip())
                    i += 1
                self.quote(block)
                continue

            if stripped.startswith("|"):
                flush()
                raw = []
                while i < n and lines[i].strip().startswith("|"):
                    raw.append(lines[i].strip())
                    i += 1
                rows = []
                for r in raw:
                    cells = [c.strip() for c in r.strip("|").split("|")]
                    if all(re.fullmatch(r":?-{2,}:?", c or "-") for c in cells):
                        continue        # the |---|---| separator
                    rows.append(cells)
                self.table(rows)
                continue

            m = re.match(r"^([-*+]|\d+\.)\s+(.*)$", stripped)
            if m:
                flush()
                ordered = bool(re.match(r"^\d+\.", m.group(1)))
                while i < n:
                    cur = lines[i].strip()
                    mm = re.match(r"^([-*+]|\d+\.)\s+(.*)$", cur)
                    if not mm:
                        if cur and lines[i].startswith(("  ", "\t")):
                            item[-1] += " " + cur          # continuation line
                            i += 1
                            continue
                        break
                    item = [mm.group(2)]
                    i += 1
                    while i < n and lines[i].strip() and \
                            lines[i].startswith(("   ", "\t")) and \
                            not re.match(r"^\s*([-*+]|\d+\.)\s+", lines[i]):
                        item[-1] += " " + lines[i].strip()
                        i += 1
                    p = self.doc.add_paragraph(
                        style="List Number" if ordered else "List Bullet")
                    p.paragraph_format.space_after = Pt(3)
                    p.paragraph_format.line_spacing = 1.15
                    write_inline(p, " ".join(item), size=self.body)
                continue

            buf.append(stripped)
            i += 1

        flush()


# --------------------------------------------------------------------------
# Document shell
# --------------------------------------------------------------------------
def style_document(doc: Document) -> None:
    normal = doc.styles["Normal"]
    normal.font.name = BODY_FONT
    normal.font.size = Pt(10.5)
    normal.font.color.rgb = INK
    for section in doc.sections:
        section.top_margin = Inches(0.9)
        section.bottom_margin = Inches(0.9)
        section.left_margin = Inches(1.0)
        section.right_margin = Inches(1.0)


def cover(doc: Document, *, title: str, subtitle: str, meta: list[tuple[str, str]],
          team: list[tuple[str, str]], links: list[tuple[str, str]]) -> None:
    for _ in range(3):
        doc.add_paragraph()

    p = doc.add_paragraph()
    p.paragraph_format.space_after = Pt(2)
    run = p.add_run(title)
    run.font.name = SANS_FONT
    run.font.size = Pt(34)
    run.font.bold = True
    run.font.color.rgb = DEEP

    p = doc.add_paragraph()
    p.paragraph_format.space_after = Pt(22)
    run = p.add_run(subtitle)
    run.font.name = SANS_FONT
    run.font.size = Pt(13)
    run.font.color.rgb = INK_2
    para_border(p, bottom=RULE, size=8)

    for label, value in meta:
        p = doc.add_paragraph()
        p.paragraph_format.space_after = Pt(3)
        r = p.add_run(f"{label}  ")
        r.font.name = SANS_FONT
        r.font.size = Pt(9)
        r.font.bold = True
        r.font.color.rgb = INK_3
        r = p.add_run(value)
        r.font.name = BODY_FONT
        r.font.size = Pt(10.5)

    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(18)
    p.paragraph_format.space_after = Pt(6)
    r = p.add_run("Team — Div CS-K, Batch K1, Group 03")
    r.font.name = SANS_FONT
    r.font.size = Pt(10)
    r.font.bold = True

    table = doc.add_table(rows=len(team) + 1, cols=4)
    table.autofit = True
    table_borders(table)
    for j, head in enumerate(("Sr.", "Roll", "Name", "PRN")):
        cell = table.cell(0, j)
        cell.text = ""
        r = cell.paragraphs[0].add_run(head)
        r.font.name = SANS_FONT
        r.font.size = Pt(8.5)
        r.font.bold = True
        r.font.color.rgb = INK_2
        cell_shade(cell, HEAD_FILL)
    for i, member in enumerate(team, start=1):
        for j, value in enumerate(member):
            cell = table.cell(i, j)
            cell.text = ""
            r = cell.paragraphs[0].add_run(value)
            r.font.name = BODY_FONT
            r.font.size = Pt(9.5)

    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(20)
    for label, url in links:
        q = doc.add_paragraph()
        q.paragraph_format.space_after = Pt(2)
        r = q.add_run(f"{label}  ")
        r.font.name = SANS_FONT
        r.font.size = Pt(9)
        r.font.color.rgb = INK_3
        add_hyperlink(q, url, url, Pt(9))

    # Contents
    doc.add_paragraph().add_run().add_break(WD_BREAK.PAGE)
    p = doc.add_paragraph()
    p.paragraph_format.space_after = Pt(4)
    r = p.add_run("Contents")
    r.font.name = SANS_FONT
    r.font.size = Pt(17)
    r.font.bold = True
    r.font.color.rgb = DEEP
    para_border(p, bottom=RULE, size=8)
    p = doc.add_paragraph()
    r = p.add_run("The table of contents is a Word field. Open the document, select "
                  "it and press F9 (or right-click → Update Field) to populate it.")
    r.font.name = SANS_FONT
    r.font.size = Pt(8.5)
    r.font.italic = True
    r.font.color.rgb = INK_3
    add_field(doc.add_paragraph(), r'TOC \o "1-3" \h \z \u')


def footer_page_numbers(doc: Document, label: str) -> None:
    for section in doc.sections:
        p = section.footer.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        r = p.add_run(f"{label}   ·   ")
        r.font.name = SANS_FONT
        r.font.size = Pt(8)
        r.font.color.rgb = INK_3
        add_field(p, "PAGE")
        for run in p.runs:
            run.font.name = SANS_FONT
            run.font.size = Pt(8)
            run.font.color.rgb = INK_3


def build(source: Path, dest: Path, *, title: str, subtitle: str,
          meta: list[tuple[str, str]], links: list[tuple[str, str]],
          footer: str, cover_page: bool = True) -> Renderer:
    doc = Document()
    style_document(doc)
    if cover_page:
        cover(doc, title=title, subtitle=subtitle, meta=meta,
              team=[("1", "12", "Gaurav Shende", "12410593"),
                    ("2", "13", "Rivan Shetty", "12411956"),
                    ("3", "17", "Gandharv Shinde", "12411105"),
                    ("4", "18", "Rajwardhan Shinde", "12414561")],
              links=links)
    renderer = Renderer(doc, skip_h1=cover_page)
    renderer.render(source.read_text(encoding="utf-8"))
    footer_page_numbers(doc, footer)
    dest.parent.mkdir(parents=True, exist_ok=True)
    doc.save(dest)
    return renderer


REPORT = dict(
    source=ROOT / "docs/PROJECT_REPORT.md",
    dest=ROOT / "docs/SMARTGRID-X-Report.docx",
    title="SMARTGRID-X",
    subtitle="Occupancy-aware energy-waste and anomaly analysis of the "
             "I-BLEND campus dataset",
    footer="SMARTGRID-X · Project report",
)
CONTRIBUTIONS = dict(
    source=ROOT / "docs/CONTRIBUTIONS.md",
    dest=ROOT / "docs/SMARTGRID-X-Contributions.docx",
    title="Individual Contributions",
    subtitle="SMARTGRID-X — who did what, and what it produced",
    footer="SMARTGRID-X · Individual contributions",
    cover_page=False,          # one page; a cover and a TOC would swamp it
)
STUDY = dict(
    source=ROOT / "docs/PRESENTATION_STUDY_GUIDE.md",
    dest=ROOT / "docs/SMARTGRID-X-Study-Guide.docx",
    title="Viva Notes",
    subtitle="SMARTGRID-X — revision notes for the project presentation",
    footer="SMARTGRID-X · Study guide",
)
META = [("Course", "MD3135 — Data Science"),
        ("Programme", "T.Y. B.Tech, Vishwakarma Institute of Technology, Pune"),
        ("Academic year", "2025–26"),
        ("Guide", "Prof Fatima Inamdar"),
        ("Dataset", "I-BLEND (IIIT Delhi, Feb 2014 – Nov 2017)")]
LINKS = [("Repository", "https://github.com/rajshinde0/Smartgrid"),
         ("Notebooks", "https://colab.research.google.com/github/rajshinde0/"
                       "Smartgrid/blob/main/colab/SMARTGRID_X.ipynb")]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--study", action="store_true", help="convert the study guide")
    ap.add_argument("--contributions", action="store_true",
                    help="convert the individual-contributions note")
    ap.add_argument("--plain", action="store_true",
                    help="no cover page or table of contents")
    ap.add_argument("--in", dest="src", type=Path, help="any Markdown file")
    ap.add_argument("--out", dest="out", type=Path, help="destination .docx")
    args = ap.parse_args(argv)

    spec = dict(CONTRIBUTIONS if args.contributions else STUDY if args.study else REPORT)
    if args.plain:
        spec["cover_page"] = False
    if args.src:
        spec["source"] = args.src
        spec["dest"] = args.out or args.src.with_suffix(".docx")
        spec["title"] = args.src.stem

    source, dest = Path(spec.pop("source")), Path(spec.pop("dest"))
    if not source.is_file():
        print(f"make_docx: no such file: {source}", file=sys.stderr)
        return 1

    renderer = build(source, dest, meta=META, links=LINKS, **spec)
    size_kb = dest.stat().st_size / 1024
    print(f"  {source.name} -> {dest.relative_to(ROOT)}")
    print(f"  {len(source.read_text(encoding='utf-8').split()):,} words, "
          f"{renderer.figures} figures, {renderer.tables} tables, {size_kb:,.0f} KB")
    if renderer.missing_images:
        print(f"  WARNING missing figures: {renderer.missing_images}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
