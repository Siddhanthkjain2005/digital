"""Build the IIMS Journal of Management Science (Sage) submission files from the same text and
results as the IEEE draft:

  journal/Manuscript (anonymised).docx       main document for double-anonymised review
  journal/Title page and declarations.docx   names, affiliations, corresponding author, declarations
  journal/Cover letter (draft).docx          letter to the editor

The prose comes from build_paper.py and results_text.py (numbers read from outputs/tables); this
script only changes the presentation (sage_docx.py) and the few sentences that refer to IEEE
section numbers or to the course. Placeholders the authors must complete are highlighted [in yellow].

Usage:  python build_journal.py
"""
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import build_paper as bp          # noqa: E402  (reuses its text; does not rebuild the IEEE file)
import results_text as rt         # noqa: E402
from references_apa import CITES, REFS_APA   # noqa: E402
from sage_docx import SagePaper, _font, _spacing, british   # noqa: E402

from docx import Document          # noqa: E402
from docx.enum.text import WD_ALIGN_PARAGRAPH   # noqa: E402
from docx.shared import Cm, Pt     # noqa: E402

OUT = HERE / "journal"
OUT.mkdir(exist_ok=True)
JOURNAL = "IIMS Journal of Management Science"
TITLE = ("Geographic and Socioeconomic Patterns in Digital Device Expenditure in India: "
         "Evidence from HCES 2022–23 Using Survey-Weighted Two-Part Models")

# single-column versions of the two figures drawn for an IEEE column; Arabic table numbers
rt.FIG_FILES.update({"categories": "fig4_category_participation.png", "predictions": "fig8_two_part_predictions.png"})
rt.fig = lambda key: f"Figure {rt.FIG_NO[key]}"
rt.tab = lambda key: f"Table {rt.TAB_KEYS.index(key) + 1}"

# sentences that point to IEEE section numbers or to the course
REPLACE = {
    "Section II reviews related work, Section III describes the data, Section IV the methods, "
    "Section V the results, Section VI discusses implications and limitations, and Section VII concludes.":
        "The rest of the article reviews related work, describes the data and methods, reports the results, "
        "discusses implications and limitations, and concludes.",
    "Section V-A reports the comparison.": "The Results section reports the comparison.",
    "The study applies core PoME concepts:": "The study applies core concepts of managerial economics:",
}


def structured_abstract(R):
    G, C, E, K, M = R["G"], R["C"], R["E"], R["K"], R["M"]
    el = E.loc[rt.ELAST + "overall"]
    f1, f2 = rt.n1, rt.n2
    return [
        ("Purpose", "To measure how household spending on digital devices in India varies with living standards, "
                    "geography and household characteristics, separating the decision to buy from the amount spent "
                    "and from repair spending."),
        ("Design/methodology/approach",
         f"Unit-level data on {rt.n0(R['F']['Households in LEVEL 01'])} households from the Household Consumption "
         "Expenditure Survey 2022–23 are processed by a pipeline that reproduces the official consumption estimates. "
         "Survey-weighted estimates with design-based confidence intervals are combined with a two-part model "
         "(logit and Gamma GLM) for mobile handsets, computers and audio devices."),
        ("Findings",
         f"In the 365-day reference period, {f1(G.loc['All India', 'participation_pct'])}% of households bought a device: "
         f"{f1(C['audio'].loc['All India', 'participation_pct'])}% audio accessories, "
         f"{f1(C['mobile'].loc['All India', 'participation_pct'])}% a mobile handset and "
         f"{f2(C['computer'].loc['All India', 'participation_pct'])}% a computer. Expected device spending has a "
         f"consumption elasticity of {f2(el['est'])} (95% CI {rt.ci2(el['lo'], el['hi'])}), "
         f"{f2(E.loc[rt.ELAST + 'participation', 'est'])} from more households buying and "
         f"{f2(E.loc[rt.ELAST + 'intensity', 'est'])} from buyers spending more; computers are the most elastic "
         f"category ({f2(M.loc['computer (all households)', 'elast_overall'])}). Device spending is far more "
         f"concentrated than consumption (concentration index {f2(K.loc['Device acquisition A (all)', 'concentration_index'])} "
         f"versus {f2(K.loc['Adjusted MPCE x size (total consumption)', 'concentration_index'])}), and repairs take "
         f"{rt.n0(G.loc['Q1 (poorest)', 'share_repair_pct'])}% of the poorest households' device spending. The urban–rural "
         "gap in purchasing disappears once consumption and household characteristics are controlled for, whereas "
         "State differences persist."),
        ("Practical implications", "Segmentation by consumption level and State, consumer financing and repair "
                                   "services are the main levers for device makers, retailers and service providers."),
        ("Originality/value", "To our knowledge, no earlier study combines purchase participation, spending among "
                              "buyers and the split between new, second-hand and repair spending on digital devices "
                              "in a nationally representative, design-based analysis for India."),
    ]


DECLARATIONS = [
    ("Ethical considerations", "Not applicable. The study uses anonymised unit-level survey data released publicly "
                               "by the Government of India and involved no contact with human participants."),
    ("Consent to participate", "Not applicable."),
    ("Consent for publication", "Not applicable."),
    ("Declaration of conflicting interest", "The authors declared no potential conflicts of interest with respect to "
                                            "the research, authorship and/or publication of this article."),
    ("Funding statement", "The authors received no financial support for the research, authorship and/or "
                          "publication of this article."),
    ("Data availability statement", "The HCES 2022–23 unit-level data are publicly available from the National Data "
                                    "Archive of the Ministry of Statistics and Programme Implementation "
                                    "(https://microdata.gov.in, catalogue 224). The analysis code and derived tables "
                                    "are available from the corresponding author on request."),
    ("Use of artificial intelligence", "⟦Describe how generative AI tools were used in the research and in "
                                       "preparing this manuscript, as Sage's AI policy requires, consistent with "
                                       "your AI-use declaration⟧"),
]


def build_manuscript():
    R = rt.load(bp.TABLES)
    holder = {}

    def factory(_refs):
        pp = SagePaper(REFS_APA, CITES, structured_abstract=structured_abstract(R), replace=REPLACE)
        pp.decl = DECLARATIONS
        holder["pp"] = pp
        return pp

    bp.Paper = factory
    bp.OUT_READY = OUT / "Manuscript (anonymised).docx"
    bp.build()
    pp = holder["pp"]
    text = "\n".join(p.text for p in pp.doc.paragraphs)
    for t in pp.doc.tables:
        text += "\n" + "\n".join(c.text for r in t.rows for c in r.cells)
    for word in ("Rajath", "Siddhanth", "Nandini", "RV College", "Bengaluru", "1RV24", "PoME", "[@", "Section V",
                 "Fig. ", "TABLE "):
        assert word not in text, f"manuscript still contains {word!r}"
    return pp


def build_title_page(pp):
    d = Document()
    st = d.styles["Normal"]; st.font.name = "Times New Roman"; st.font.size = Pt(12)
    for s in d.sections:
        s.page_height, s.page_width = Cm(29.7), Cm(21.0)
        s.left_margin = s.right_margin = s.top_margin = s.bottom_margin = Cm(2.5)

    def para(text="", bold=False, italic=False, center=False, size=12, after=6):
        p = d.add_paragraph()
        if center:
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        _spacing(p, line=1.5, after=after)
        for tok in re.split(r"(⟦[^⟧]+⟧)", text):
            if tok:
                hl = tok.startswith("⟦")
                _font(p.add_run(("[" + tok[1:-1] + "]") if hl else tok), size, bold=bold, italic=italic or hl, highlight=hl)
        return p

    para("Title Page", bold=True, center=True, size=14, after=12)
    para(TITLE, bold=True, center=True, after=12)
    para("Article type: Original article")
    para("Authors", bold=True, after=2)
    para("Rajath V Shanbhogue¹, Siddhanth K Jain¹ and Nandini B²")
    para("¹ Department of Computer Science and Engineering (Data Science), RV College of Engineering, Bengaluru, India", size=11, after=2)
    para("² Department of Industrial Engineering and Management, RV College of Engineering, Bengaluru, India", size=11)
    para("Corresponding author", bold=True, after=2)
    para("⟦Name, degrees and qualifications, institutional postal address, telephone and e-mail of the corresponding author⟧")
    para("Author e-mail addresses: ⟦one per author⟧")
    para("Counts", bold=True, after=2)
    para(f"Main text: about {round(pp.body_words, -1):,} words (excluding abstract, tables, figure captions, declarations "
         f"and references); abstract: {pp.abstract_words()} words; tables: {pp.tabn}; figures: {pp.fign}.")
    para("Keywords: consumer durables; digital divide; household consumption expenditure survey; India; market "
         "segmentation; survey-weighted estimation; two-part model")
    para("Statements and Declarations", bold=True, after=2)
    para("Acknowledgements. The authors thank the National Statistical Office, Ministry of Statistics and Programme "
         "Implementation, for the HCES 2022–23 unit-level data, and the Department of Industrial Engineering and "
         "Management, RV College of Engineering, for guidance.")
    for head, body in DECLARATIONS:
        para(f"{head}. {british(body)}")
    d.core_properties.author = ""
    d.save(str(OUT / "Title page and declarations.docx"))


def build_cover_letter():
    d = Document()
    st = d.styles["Normal"]; st.font.name = "Times New Roman"; st.font.size = Pt(12)
    for s in d.sections:
        s.left_margin = s.right_margin = s.top_margin = s.bottom_margin = Cm(2.5)

    def para(text, after=8, bold=False):
        p = d.add_paragraph()
        _spacing(p, line=1.15, after=after)
        for tok in re.split(r"(⟦[^⟧]+⟧)", text):
            if tok:
                hl = tok.startswith("⟦")
                _font(p.add_run(("[" + tok[1:-1] + "]") if hl else tok), 12, bold=bold, italic=hl, highlight=hl)

    para("⟦Date⟧")
    para("Dr Neelam Rani\nEditor-in-Chief, " + JOURNAL + "\nIndian Institute of Management Shillong")
    para("Dear Dr Rani,")
    para(f"We submit the manuscript “{TITLE}” for consideration as an original article in {JOURNAL}.")
    para("Using unit-level data on 261,746 households from India's Household Consumption Expenditure Survey 2022–23, "
         "the study measures who buys mobile handsets, computers and audio devices, how much buyers spend, and how "
         "spending divides between new purchases, second-hand purchases and repairs. A survey-weighted two-part model "
         "estimates how device spending responds to household consumption and separates the decision to buy from the "
         "amount spent. The results translate into consumer segments and State-level market types that device makers, "
         "retailers and repair providers can use.")
    para("We believe the paper suits the journal because it combines rigorous quantitative methods with cross-functional "
         "managerial implications for marketing, strategy and public policy in a large emerging market.")
    para("The manuscript is original, has not been published elsewhere and is not under consideration by another "
         "journal. All authors have approved the submission and declare no conflicts of interest. The use of generative "
         "AI tools is disclosed in the manuscript as Sage's policy requires. The data are publicly available from the "
         "Ministry of Statistics and Programme Implementation.")
    para("Yours sincerely,", after=2)
    para("⟦Corresponding author's name, affiliation and e-mail⟧\non behalf of all authors")
    d.core_properties.author = ""
    d.save(str(OUT / "Cover letter (draft).docx"))


if __name__ == "__main__":
    pp = build_manuscript()
    build_title_page(pp)
    build_cover_letter()
    print(f"Written to {OUT}: manuscript ({pp.body_words} words in main text, {pp.tabn} tables, {pp.fign} figures, "
          f"{len(pp.used)} references), title page, cover letter")
