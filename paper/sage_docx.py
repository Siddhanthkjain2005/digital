"""Manuscript writer for the IIMS Journal of Management Science (Sage) version of the paper.

Same interface as ieee_docx.Paper, so the text in build_paper.py and results_text.py is reused.
What changes is the presentation the journal asks for (Sage author instructions, IMS):
  * single column, A4, Times New Roman 12 pt, double spacing, page numbers, Word file;
  * unnumbered headings; 'Table 1' / 'Figure 1' labels with Title Case titles;
  * APA 7 author-date citations, written from the same [@key] markers, and an APA reference list;
  * British (UK) spelling with -ise endings in the body text (reference titles are left as published);
  * anonymised: no names, affiliations or acknowledgements in the file or its properties
    (those go on the separate title page).
"""
import re
from pathlib import Path

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK, WD_COLOR_INDEX
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt

FONT = "Times New Roman"
TEXT_CM = 16.0                                  # A4 (21 cm) minus 2.5 cm margins

# --------------------------------------------------------------------------- British spelling
US_UK = {
    "anonymized": "anonymised", "anonymize": "anonymise", "generalized": "generalised",
    "linearization": "linearisation", "linearized": "linearised", "summarized": "summarised",
    "summarizes": "summarises", "summarize": "summarise", "winsorize": "winsorise",
    "winsorized": "winsorised", "immunization": "immunisation", "organization": "organisation",
    "organizations": "organisations", "organized": "organised", "characterize": "characterise",
    "characterized": "characterised", "recognize": "recognise", "recognized": "recognised",
    "emphasize": "emphasise", "minimize": "minimise", "maximize": "maximise", "prioritize": "prioritise",
    "standardized": "standardised", "normalized": "normalised", "randomized": "randomised",
    "categorized": "categorised", "utilize": "utilise", "utilization": "utilisation",
    "specialized": "specialised", "realized": "realised", "behavior": "behaviour",
    "behaviors": "behaviours", "behavioral": "behavioural", "modeling": "modelling", "modeled": "modelled",
    "center": "centre", "centers": "centres", "favor": "favour", "favors": "favours", "labor": "labour",
    "analyze": "analyse", "analyzed": "analysed", "analyzes": "analyses", "color": "colour",
    "colors": "colours", "visualize": "visualise", "stabilize": "stabilise",
}
_US = re.compile(r"\b(" + "|".join(sorted(US_UK, key=len, reverse=True)) + r")\b", re.IGNORECASE)


def british(text):
    def rep(m):
        w = m.group(0)
        uk = US_UK[w.lower()]
        return uk[0].upper() + uk[1:] if w[0].isupper() else uk
    return _US.sub(rep, text)


SMALL = {"a", "an", "the", "and", "or", "but", "of", "in", "on", "by", "for", "to", "with", "at",
         "from", "vs", "vs.", "per", "as", "into", "over", "via", "than"}


def title_case(s):
    out = []
    for i, w in enumerate(s.split(" ")):
        core = w.lstrip("(“\"'")
        if not core or not core[0].islower() or (i > 0 and core.lower() in SMALL):
            out.append(w)
        else:
            k = len(w) - len(core)
            out.append(w[:k] + core[0].upper() + core[1:])
    return " ".join(out)


def split_caption(caption):
    """First sentence = title; the rest = note."""
    m = re.search(r"(?<!e\.g)(?<!i\.e)(?<!\bvs)(?<!\bNo)\.\s+(?=[A-Z0-9*])", caption)
    if not m:
        return caption.rstrip("."), ""
    return caption[:m.start()], caption[m.end():].strip()


def _font(run, size=12, bold=False, italic=False, highlight=False):
    run.font.name = FONT
    run._element.get_or_add_rPr()
    rf = run._element.rPr.find(qn("w:rFonts"))
    if rf is None:
        rf = OxmlElement("w:rFonts"); run._element.rPr.append(rf)
    for a in ("w:ascii", "w:hAnsi", "w:eastAsia", "w:cs"):
        rf.set(qn(a), FONT)
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.italic = italic
    if highlight:
        run.font.highlight_color = WD_COLOR_INDEX.YELLOW


def _spacing(p, line=2.0, before=0, after=0, keep=False):
    pf = p.paragraph_format
    pf.line_spacing = line
    pf.space_before = Pt(before)
    pf.space_after = Pt(after)
    if keep:
        pf.keep_with_next = True


class SagePaper:
    def __init__(self, refs, cites, structured_abstract=None, replace=None, figure_cm=15.5):
        self.refs, self.cites = refs, cites
        self.structured_abstract = structured_abstract
        self.replace = replace or {}
        self.figure_cm = figure_cm
        self.used = set()
        self.fign = self.tabn = self.eqn = 0
        self.body_words = 0
        self.diverted = []
        self._divert = False
        self.doc = Document()
        st = self.doc.styles["Normal"]
        st.font.name = FONT
        st.font.size = Pt(12)
        st.element.rPr.rFonts.set(qn("w:eastAsia"), FONT)
        for s in self.doc.sections:
            s.page_height, s.page_width = Cm(29.7), Cm(21.0)
            s.left_margin = s.right_margin = s.top_margin = s.bottom_margin = Cm(2.5)
            self._page_numbers(s)
        cp = self.doc.core_properties                 # anonymised file properties
        cp.author = ""
        cp.last_modified_by = ""
        cp.comments = ""
        cp.title = ""

    # ------------------------------------------------------------------ helpers
    def _page_numbers(self, section):
        p = section.footer.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        r = p.add_run()
        for tag, attr in (("w:fldChar", {"w:fldCharType": "begin"}), ("w:instrText", None),
                          ("w:fldChar", {"w:fldCharType": "end"})):
            el = OxmlElement(tag)
            if attr:
                for k, v in attr.items():
                    el.set(qn(k), v)
            else:
                el.set(qn("xml:space"), "preserve"); el.text = "PAGE"
            r._element.append(el)
        _font(r, 11)

    def _refs_fix(self, text):
        text = re.sub(r"\bFigs\. (\d+)(?:–(\d+))?", lambda m: "Figures " + m.group(1) + ("–" + m.group(2) if m.group(2) else ""), text)
        text = re.sub(r"\bFig\. (\d+)", r"Figure \1", text)
        roman = {r: i + 1 for i, r in enumerate(["I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X", "XI", "XII"])}
        text = re.sub(r"\bTables? ([IVX]+)\b", lambda m: m.group(0).split(" ")[0] + " " + str(roman.get(m.group(1), m.group(1))), text)
        text = re.sub(r"\*et al\.\*", "et al.", text)
        return text

    def _prep(self, text):
        for a, b in self.replace.items():
            text = text.replace(a, b)
        return self.cite(british(self._refs_fix(text)))

    def cite(self, text):
        """[@a; @b] -> (A, 2021; B, 2024); a single citation whose author is named just before it in the
        same sentence becomes narrative: 'Guha and Mukerji relate ... [@guha2021]' -> 'Guha and Mukerji (2021) relate ...'."""
        out, pos = [], 0
        for m in re.finditer(r"\s?\[(@[^\]]+)\]", text):
            pre = text[pos:m.start()]
            body = m.group(1)
            items = []
            for part in body.split(";"):
                part = part.strip()
                if "," in part:
                    k, loc = part.split(",", 1)
                    items.append((k.strip().lstrip("@"), loc.strip()))
                else:
                    items.append((part.lstrip("@"), None))
            for k, _ in items:
                if k not in self.refs:
                    raise KeyError(f"unknown reference key {k}")
                self.used.add(k)
            done = False
            if len(items) == 1 and items[0][1] is None:
                k = items[0][0]
                narr, _, year = self.cites[k]
                surname = narr.split(" ")[0]
                ends = [m2.end() for m2 in re.finditer(r"(?<!\bal)(?<!e\.g)(?<!i\.e)[.;:]\s", pre)]
                sent_start = ends[-1] if ends else 0
                pat = re.compile(r"\b" + re.escape(surname) + r"(?:'s)?(?: et al\.| and [A-Z][\w-]+)?")
                hits = list(pat.finditer(pre, sent_start))
                if hits and surname not in ("National", "Ministry"):
                    h = hits[-1]
                    pre = pre[:h.end()] + f" ({year})" + pre[h.end():]
                    done = True
            if not done:
                parts = []
                for k, loc in sorted(items, key=lambda kl: self.cites[kl[0]][1]):
                    _, par, year = self.cites[k]
                    loc = {"App. B": "Appendix B"}.get(loc, loc)
                    parts.append(f"{par}, {year}" + (f", {loc}" if loc else ""))
                pre = pre + " (" + "; ".join(parts) + ")"
            out.append(pre)
            pos = m.end()
        out.append(text[pos:])
        return "".join(out)

    def _runs(self, p, text, size=12, base_italic=False, prepared=False):
        if not prepared:
            text = self._prep(text)
        for tok in re.split(r"(\*\*[^*]+\*\*|\*[^*]+\*|⟦[^⟧]+⟧)", text):
            if not tok:
                continue
            if tok.startswith("⟦"):
                _font(p.add_run("[" + tok[1:-1] + "]"), size, italic=True, highlight=True)
            elif tok.startswith("**"):
                _font(p.add_run(tok[2:-2]), size, bold=True, italic=base_italic)
            elif tok.startswith("*"):
                _font(p.add_run(tok[1:-1]), size, italic=not base_italic)
            else:
                _font(p.add_run(tok), size, italic=base_italic)

    def _count(self, text):
        if not self._divert:
            plain = re.sub(r"\[@[^\]]+\]|[*⟦⟧]", "", text)
            self.body_words += len(plain.split())

    # ------------------------------------------------------------------ front matter
    def title(self, text, subtitle=None):
        p = self.doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        _spacing(p, after=12)
        _font(p.add_run(text + (": " + subtitle if subtitle else "")), 14, bold=True)

    def authors(self, people):
        self.people = people                     # kept for the title page; not printed (anonymised)

    def abstract(self, text, keywords):
        p = self.doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        _spacing(p, keep=True)
        _font(p.add_run("Abstract"), 12, bold=True)
        if self.structured_abstract:
            for label, body in self.structured_abstract:
                q = self.doc.add_paragraph()
                q.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
                _spacing(q)
                _font(q.add_run(label + ": "), 12, bold=True)
                self._runs(q, body)
        else:
            q = self.doc.add_paragraph()
            _spacing(q)
            self._runs(q, text)
        k = self.doc.add_paragraph()
        _spacing(k, before=6)
        _font(k.add_run("Keywords: "), 12, italic=True, bold=True)
        _font(k.add_run(keywords.replace(", ", "; ")), 12)
        k.add_run().add_break(WD_BREAK.PAGE)

    def abstract_words(self):
        return sum(len(b.split()) for _, b in (self.structured_abstract or []))

    # ------------------------------------------------------------------ body
    def h1(self, text):
        self._divert = text.strip().lower() in ("acknowledgment", "acknowledgement", "acknowledgments")
        if self._divert:
            return
        p = self.doc.add_paragraph()
        _spacing(p, before=12, keep=True)
        _font(p.add_run(text), 12, bold=True)

    def h2(self, text):
        if self._divert:
            return
        p = self.doc.add_paragraph()
        _spacing(p, before=6, keep=True)
        _font(p.add_run(british(text)), 12, bold=True, italic=True)

    def para(self, text, indent=True, size=12):
        if self._divert:
            self.diverted.append(text)
            return None
        self._count(text)
        p = self.doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        _spacing(p)
        if indent:
            p.paragraph_format.first_line_indent = Cm(1.27)
        self._runs(p, text, size)
        return p

    def bullets(self, items):
        for it in items:
            self._count(it)
            p = self.doc.add_paragraph()
            p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
            _spacing(p)
            p.paragraph_format.left_indent = Cm(1.27)
            p.paragraph_format.first_line_indent = Cm(-0.6)
            self._runs(p, "•  " + it)

    def equation(self, text, number=True):
        p = self.doc.add_paragraph()
        _spacing(p)
        tabs = p.paragraph_format.tab_stops
        tabs.add_tab_stop(Cm(TEXT_CM / 2), alignment=1)
        tabs.add_tab_stop(Cm(TEXT_CM), alignment=2)
        self.eqn += 1 if number else 0
        _font(p.add_run("\t" + text), 12, italic=True)
        if number:
            _font(p.add_run(f"\t({self.eqn})"), 12)

    def _label(self, label, title):
        a = self.doc.add_paragraph()
        _spacing(a, line=1.0, before=12, keep=True)
        _font(a.add_run(label), 12, bold=True)
        b = self.doc.add_paragraph()
        _spacing(b, line=1.0, before=2, after=6, keep=True)
        self._runs(b, title_case(self._prep(title)), 12, base_italic=True, prepared=True)

    def _note(self, note, size=10):
        if not note:
            return
        q = self.doc.add_paragraph()
        _spacing(q, line=1.0, before=4, after=6)
        _font(q.add_run("Note. "), size, italic=True)
        self._runs(q, note, size)

    def table(self, header, rows, caption, widths_mm=None, size=7.5, note=None):
        self.tabn += 1
        self._label(f"Table {self.tabn}", caption.rstrip("."))
        fs = 10 if len(header) <= 5 else 9
        t = self.doc.add_table(rows=1 + len(rows), cols=len(header))
        t.alignment = WD_TABLE_ALIGNMENT.CENTER
        t.autofit = False
        w = widths_mm or [1] * len(header)
        widths = [TEXT_CM * x / sum(w) for x in w]
        self._fixed(t, widths)
        for i, row in enumerate([header] + rows):
            for j, val in enumerate(row):
                c = t.rows[i].cells[j]
                c.width = Cm(widths[j])
                para = c.paragraphs[0]
                _spacing(para, line=1.0, before=1, after=1)
                para.alignment = WD_ALIGN_PARAGRAPH.LEFT if j == 0 else WD_ALIGN_PARAGRAPH.CENTER
                val = re.sub(r"^([A-Z][\w-]+) (\d{4}) \[@(\w+)\]$",
                             lambda m: f"{self.cites[m.group(3)][0]} ({self.cites[m.group(3)][2]})" if not self.used.add(m.group(3)) else "",
                             str(val))
                self._runs(para, val, fs)
                if i == 0:
                    for r in para.runs:
                        r.font.bold = True
        self._borders(t)
        self._note(note)
        return t

    def _fixed(self, t, widths):
        tblPr = t._tbl.tblPr
        lay = OxmlElement("w:tblLayout"); lay.set(qn("w:type"), "fixed"); tblPr.append(lay)
        tw = tblPr.find(qn("w:tblW"))
        if tw is None:
            tw = OxmlElement("w:tblW"); tblPr.append(tw)
        tw.set(qn("w:w"), str(int(sum(widths) / 2.54 * 1440))); tw.set(qn("w:type"), "dxa")
        for j, wd in enumerate(widths):
            t.columns[j].width = Cm(wd)

    def _borders(self, t):
        tblPr = t._tbl.tblPr
        b = OxmlElement("w:tblBorders")
        for edge, val in (("top", "single"), ("bottom", "single"), ("insideH", "nil"),
                          ("left", "nil"), ("right", "nil"), ("insideV", "nil")):
            e = OxmlElement(f"w:{edge}"); e.set(qn("w:val"), val); e.set(qn("w:sz"), "6"); e.set(qn("w:color"), "000000")
            b.append(e)
        tblPr.append(b)
        for c in t.rows[0].cells:
            tcPr = c._tc.get_or_add_tcPr()
            tb = OxmlElement("w:tcBorders"); e = OxmlElement("w:bottom")
            e.set(qn("w:val"), "single"); e.set(qn("w:sz"), "4"); e.set(qn("w:color"), "000000")
            tb.append(e); tcPr.append(tb)

    def figure(self, path, caption, width_mm=None):
        self.fign += 1
        title, note = split_caption(caption)
        self._label(f"Figure {self.fign}", title)
        p = self.doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        _spacing(p, line=1.0, keep=bool(note))
        if Path(path).exists():
            p.add_run().add_picture(str(path), width=Cm(self.figure_cm))
        else:
            _font(p.add_run(f"[Figure missing: {Path(path).name}]"), 11, italic=True, highlight=True)
        self._note(note)
        return self.fign

    # ------------------------------------------------------------------ end matter
    def declarations(self, items):
        p = self.doc.add_paragraph()
        _spacing(p, before=12, keep=True)
        _font(p.add_run("Statements and Declarations"), 12, bold=True)
        for head, body in items:
            q = self.doc.add_paragraph()
            q.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
            _spacing(q)
            _font(q.add_run(head + ". "), 12, bold=True, italic=True)
            self._runs(q, body)

    def references(self):
        self._divert = False
        if getattr(self, "decl", None):
            self.declarations(self.decl)
        p = self.doc.add_paragraph()
        _spacing(p, before=12, keep=True)
        p.add_run().add_break(WD_BREAK.PAGE)
        _font(p.add_run("References"), 12, bold=True)
        for k in sorted(self.used, key=lambda k: self.refs[k].lower()):
            q = self.doc.add_paragraph()
            q.alignment = WD_ALIGN_PARAGRAPH.LEFT
            _spacing(q)
            q.paragraph_format.left_indent = Cm(1.27)
            q.paragraph_format.first_line_indent = Cm(-1.27)
            for tok in re.split(r"(\*[^*]+\*)", self.refs[k]):
                if tok:
                    _font(q.add_run(tok.strip("*")), 12, italic=tok.startswith("*"))

    def page_break(self):
        self.doc.add_paragraph().add_run().add_break(WD_BREAK.PAGE)

    def save(self, path):
        self.doc.save(str(path))
