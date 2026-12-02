"""Minimal IEEE-conference-style Word writer (python-docx), A4 two-column layout.

Approximates the IEEE A4 conference template: Times New Roman 10 pt body, 24 pt title,
single-column title block followed by two 88.6 mm columns, small-caps Roman-numbered
section heads, 8 pt captions and references. Citations are written as [@key] and numbered
in order of first appearance.
"""
import re
from pathlib import Path

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Mm, Pt, RGBColor

ROMAN = ["I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X", "XI", "XII"]
FONT = "Times New Roman"


def _set_cols(section, num, space_mm=4.3):
    sectPr = section._sectPr
    cols = sectPr.find(qn("w:cols"))
    if cols is None:
        cols = OxmlElement("w:cols")
        sectPr.append(cols)
    cols.set(qn("w:num"), str(num))
    cols.set(qn("w:space"), str(int(space_mm / 25.4 * 1440)))


def _font(run, size, bold=False, italic=False, smallcaps=False, color=None):
    run.font.name = FONT
    run._element.rPr.rFonts.set(qn("w:eastAsia"), FONT)
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.italic = italic
    run.font.small_caps = smallcaps
    if color:
        run.font.color.rgb = RGBColor.from_string(color)


class Paper:
    def __init__(self, refs):
        self.refs = refs
        self.order = []
        self.doc = Document()
        st = self.doc.styles["Normal"]
        st.font.name = FONT
        st.element.rPr.rFonts.set(qn("w:eastAsia"), FONT)
        st.font.size = Pt(10)
        pf = st.paragraph_format
        pf.space_before = Pt(0)
        pf.space_after = Pt(0)
        pf.line_spacing = 1.0
        s = self.doc.sections[0]
        s.page_width, s.page_height = Mm(210), Mm(297)
        s.top_margin, s.bottom_margin = Mm(19), Mm(25)
        s.left_margin = s.right_margin = Mm(14.3)
        s.header_distance = s.footer_distance = Mm(10)
        _set_cols(s, 1)
        self.h1n = 0
        self.h2n = 0
        self.fign = 0
        self.tabn = 0

    # ------------------------------------------------------------------ citations
    def cite(self, text):
        def rep(m):
            body = m.group(1)
            if ";" not in body and "," in body:          # single key with a locator, e.g. p. D47
                key, loc = body.split(",", 1)
                key = key.strip().lstrip("@")
                if key not in self.refs:
                    raise KeyError(f"unknown reference key {key}")
                if key not in self.order:
                    self.order.append(key)
                return f"[{self.order.index(key) + 1},{loc}]"
            keys = [k.strip().lstrip("@") for k in body.split(";")]
            nums = []
            for k in keys:
                if k not in self.refs:
                    raise KeyError(f"unknown reference key {k}")
                if k not in self.order:
                    self.order.append(k)
                nums.append(self.order.index(k) + 1)
            nums = sorted(set(nums))
            parts, i = [], 0
            while i < len(nums):
                j = i
                while j + 1 < len(nums) and nums[j + 1] == nums[j] + 1:
                    j += 1
                parts.append(f"[{nums[i]}]" if j == i else
                             (f"[{nums[i]}], [{nums[j]}]" if j == i + 1 else f"[{nums[i]}]–[{nums[j]}]"))
                i = j + 1
            return ", ".join(parts)
        return re.sub(r"\[(@[^\]]+)\]", rep, text)

    def _runs(self, p, text, size=10, base_italic=False):
        """Supports *italic*, **bold** and ⟦pending⟧ (highlighted placeholder) markup."""
        text = self.cite(text)
        for tok in re.split(r"(\*\*[^*]+\*\*|\*[^*]+\*|⟦[^⟧]+⟧)", text):
            if not tok:
                continue
            if tok.startswith("⟦"):
                _font(p.add_run("[" + tok[1:-1] + "]"), size, italic=True, color="B45309")
            elif tok.startswith("**"):
                _font(p.add_run(tok[2:-2]), size, bold=True, italic=base_italic)
            elif tok.startswith("*"):
                _font(p.add_run(tok[1:-1]), size, italic=not base_italic)
            else:
                _font(p.add_run(tok), size, italic=base_italic)

    # ------------------------------------------------------------------ front matter
    def title(self, text, subtitle=None):
        p = self.doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_after = Pt(6)
        _font(p.add_run(text), 22)
        if subtitle:
            p2 = self.doc.add_paragraph()
            p2.alignment = WD_ALIGN_PARAGRAPH.CENTER
            p2.paragraph_format.space_after = Pt(8)
            _font(p2.add_run(subtitle), 13)

    def authors(self, people):
        """people: list of (name, line2, line3, line4)"""
        t = self.doc.add_table(rows=1, cols=len(people))
        t.alignment = WD_TABLE_ALIGNMENT.CENTER
        for cell, person in zip(t.rows[0].cells, people):
            cell.paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.CENTER
            _font(cell.paragraphs[0].add_run(person[0]), 11)
            for k, line in enumerate(person[1:]):
                q = cell.add_paragraph()
                q.alignment = WD_ALIGN_PARAGRAPH.CENTER
                _font(q.add_run(line), 9, italic=(k < 2))
        sp = self.doc.add_paragraph()
        sp.paragraph_format.space_after = Pt(6)
        # switch to two columns
        new = self.doc.add_section(WD_SECTION.CONTINUOUS)
        _set_cols(new, 2)

    def abstract(self, text, keywords):
        p = self.doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        p.paragraph_format.first_line_indent = Mm(3.5)
        _font(p.add_run("Abstract—"), 9, bold=True, italic=True)
        self._runs(p, text, 9)
        for r in p.runs[1:]:
            r.font.bold = True
        p2 = self.doc.add_paragraph()
        p2.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        p2.paragraph_format.first_line_indent = Mm(3.5)
        p2.paragraph_format.space_before = Pt(6)
        p2.paragraph_format.space_after = Pt(4)
        _font(p2.add_run("Index Terms—"), 9, bold=True, italic=True)
        _font(p2.add_run(keywords), 9, bold=True)

    # ------------------------------------------------------------------ body
    def h1(self, text):
        p = self.doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_before = Pt(8)
        p.paragraph_format.space_after = Pt(4)
        p.paragraph_format.keep_with_next = True
        label = ROMAN[self.h1n] + ". " if text.upper() not in ("ACKNOWLEDGMENT", "REFERENCES") else ""
        if label:
            self.h1n += 1
        self.h2n = 0
        _font(p.add_run(label + text), 10, smallcaps=True)

    def h2(self, text):
        p = self.doc.add_paragraph()
        p.paragraph_format.space_before = Pt(5)
        p.paragraph_format.space_after = Pt(2)
        p.paragraph_format.keep_with_next = True
        _font(p.add_run(f"{chr(65 + self.h2n)}. {text}"), 10, italic=True)
        self.h2n += 1

    def para(self, text, indent=True, size=10):
        p = self.doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        if indent:
            p.paragraph_format.first_line_indent = Mm(3.5)
        self._runs(p, text, size)
        return p

    def bullets(self, items):
        for it in items:
            p = self.doc.add_paragraph()
            p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
            p.paragraph_format.left_indent = Mm(5)
            p.paragraph_format.first_line_indent = Mm(-3)
            self._runs(p, "• " + it)

    def equation(self, text, number=True):
        """Centred equation set in italics with a right-aligned number."""
        p = self.doc.add_paragraph()
        p.paragraph_format.space_before = Pt(3)
        p.paragraph_format.space_after = Pt(3)
        tabs = p.paragraph_format.tab_stops
        tabs.add_tab_stop(Mm(44), alignment=1)        # centre of an 88.6 mm column
        tabs.add_tab_stop(Mm(88), alignment=2)        # right edge
        self.eqn = getattr(self, "eqn", 0) + (1 if number else 0)
        _font(p.add_run("\t" + text), 10, italic=True)
        if number:
            _font(p.add_run(f"\t({self.eqn})"), 10)

    def table(self, header, rows, caption, widths_mm=None, size=7.5, note=None):
        self.tabn += 1
        cap = self.doc.add_paragraph()
        cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
        cap.paragraph_format.space_before = Pt(6)
        cap.paragraph_format.keep_with_next = True
        _font(cap.add_run(f"TABLE {ROMAN[self.tabn - 1]}"), 8)
        cap2 = self.doc.add_paragraph()
        cap2.alignment = WD_ALIGN_PARAGRAPH.CENTER
        cap2.paragraph_format.space_after = Pt(3)
        cap2.paragraph_format.keep_with_next = True
        _font(cap2.add_run(caption), 8, smallcaps=True)
        t = self.doc.add_table(rows=1 + len(rows), cols=len(header))
        t.alignment = WD_TABLE_ALIGNMENT.CENTER
        t.autofit = False
        if widths_mm:
            self._fix_widths(t, widths_mm)
        for i, row in enumerate([header] + rows):
            for j, val in enumerate(row):
                c = t.rows[i].cells[j]
                c.paragraphs[0].alignment = (WD_ALIGN_PARAGRAPH.LEFT if j == 0
                                             else WD_ALIGN_PARAGRAPH.CENTER)
                self._runs(c.paragraphs[0], str(val), size)
                if i == 0:
                    for r in c.paragraphs[0].runs:
                        r.font.bold = True
                if widths_mm:
                    c.width = Mm(widths_mm[j])
        self._borders(t)
        if note:
            q = self.doc.add_paragraph()
            q.paragraph_format.space_before = Pt(2)
            self._runs(q, note, 7)
        spacer = self.doc.add_paragraph()
        spacer.paragraph_format.space_after = Pt(2)
        return t

    def _fix_widths(self, t, widths_mm):
        tblPr = t._tbl.tblPr
        lay = OxmlElement("w:tblLayout")
        lay.set(qn("w:type"), "fixed")
        tblPr.append(lay)
        tw = tblPr.find(qn("w:tblW"))
        if tw is None:
            tw = OxmlElement("w:tblW")
            tblPr.append(tw)
        tw.set(qn("w:w"), str(int(sum(widths_mm) / 25.4 * 1440)))
        tw.set(qn("w:type"), "dxa")
        for j, w in enumerate(widths_mm):
            t.columns[j].width = Mm(w)

    def _borders(self, t):
        tbl = t._tbl
        tblPr = tbl.tblPr
        b = OxmlElement("w:tblBorders")
        for edge, val in (("top", "single"), ("bottom", "single"), ("insideH", "nil"),
                          ("left", "nil"), ("right", "nil"), ("insideV", "nil")):
            e = OxmlElement(f"w:{edge}")
            e.set(qn("w:val"), val)
            e.set(qn("w:sz"), "6")
            e.set(qn("w:color"), "000000")
            b.append(e)
        tblPr.append(b)
        # rule under the header row
        for c in t.rows[0].cells:
            tcPr = c._tc.get_or_add_tcPr()
            tb = OxmlElement("w:tcBorders")
            e = OxmlElement("w:bottom")
            e.set(qn("w:val"), "single")
            e.set(qn("w:sz"), "4")
            e.set(qn("w:color"), "000000")
            tb.append(e)
            tcPr.append(tb)

    def figure(self, path, caption, width_mm=86):
        self.fign += 1
        p = self.doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_before = Pt(4)
        p.paragraph_format.keep_with_next = True
        if Path(path).exists():
            p.add_run().add_picture(str(path), width=Mm(width_mm))
        else:
            _font(p.add_run(f"[Figure pending: {Path(path).name}]"), 8, italic=True, color="9A3412")
        c = self.doc.add_paragraph()
        c.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        c.paragraph_format.space_after = Pt(6)
        _font(c.add_run(f"Fig. {self.fign}. "), 8)
        self._runs(c, caption, 8)
        return self.fign

    def references(self):
        self.h1("REFERENCES")
        for i, k in enumerate(self.order, 1):
            p = self.doc.add_paragraph()
            p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
            p.paragraph_format.left_indent = Mm(6)
            p.paragraph_format.first_line_indent = Mm(-6)
            p.paragraph_format.space_after = Pt(1)
            p.paragraph_format.tab_stops.add_tab_stop(Mm(6))
            _font(p.add_run(f"[{i}]\t"), 8)
            for tok in re.split(r"(\*[^*]+\*)", self.refs[k]):
                if tok:
                    _font(p.add_run(tok.strip("*")), 8, italic=tok.startswith("*"))

    def page_break(self):
        self.doc.add_paragraph().add_run().add_break(WD_BREAK.PAGE)

    def save(self, path):
        self.doc.save(str(path))
