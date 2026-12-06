"""Provenance for the survey schedule, project methods and original table rows."""
import csv
import html
from functools import lru_cache
from urllib.parse import quote
from xml.etree import ElementTree as ET
from zipfile import ZipFile

from evidence import ROOT, TABLES

SURVEY = ROOT / "data/sources/HCES Report 591.pdf"
MANUSCRIPT = ROOT / "paper/journal/Manuscript (anonymised).docx"
SCHEDULE = "Q14.1 What is the quantity and value of the items procured by the household for personal use during last 365 days?"
METHODS = {
    "method-mpce": ("Consumption level and covariates", "Because device spending", 3,
        "Households are grouped by monthly consumption per person after removing the study basket’s own contribution."),
    "method-variance": ("Design-based estimation", "Population shares and means", 4,
        "The estimates use household weights and Taylor linearisation, with first-stage units clustered within survey strata."),
    "method-model": ("Two-part model", "Participation is modelled", 4,
        "The two-part model fits a survey-weighted logit for purchase participation and a Gamma model with a log link for positive expenditure."),
}
@lru_cache(maxsize=1)
def manuscript_paragraphs():
    with ZipFile(MANUSCRIPT) as archive:
        tree = ET.fromstring(archive.read("word/document.xml"))
    ns = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
    return ["".join(n.text or "" for n in p.iter(ns+"t")) for p in tree.find(ns+"body").findall(ns+"p")]

@lru_cache(maxsize=1)
def passages():
    paras = manuscript_paragraphs()
    result = {}
    for key, (title, prefix, length, summary) in METHODS.items():
        i = next(i for i, p in enumerate(paras) if p.startswith(prefix))
        result[key] = dict(id=key, kind="method", title=title, text=summary, fields={},
                           source=MANUSCRIPT.name, locator=f"Body paragraphs {i+1}–{i+length}",
                           excerpt="\n".join(paras[i:i+length]), url="/document/manuscript")
    return result

def add_documents(records):
    for card in records:
        if card["id"]=="scope":
            card.update(source=SURVEY.name, locator="Questionnaire §14.1 · printed D47 · PDF page 219",
                        excerpt=SCHEDULE, url="/document/survey#page=219")
        elif card["kind"]=="paper":
            card["source"]=card["title"]
            card["locator"]="Project’s literature note linked to original article"
    return [*records,*passages().values()]

def linked_methods(card):
    """Typed links between an estimate and its measurement/design sources."""
    if card["kind"] in ("paper","method","scope","passage","market","benchmark"): return []
    links=["scope","method-variance"]
    if (card.get("pair")=="quintiles" or card.get("group","").startswith("Q")
        or card["kind"]=="elasticity"):
        links.append("method-mpce")
    if card["kind"]=="elasticity":links.append("method-model")
    return links

@lru_cache(maxsize=16)
def table_rows(name):
    with (TABLES/name).open() as f:
        return list(csv.DictReader(f))

def source_view(card):
    table=card["url"].startswith("/table/")
    excerpt=card.get("excerpt","")
    if card["kind"] == "benchmark":
        return {"type": "Held-out model results", "title": card["source"], "locator": card["locator"],
                "excerpt": card["text"], "url": card["url"], "original": card["url"]}
    if table:
        line=int(card["locator"].removeprefix("CSV line "))
        row=table_rows(card["source"])[line-2]
        if any(row.get(k)!=str(v) for k,v in card["fields"].items()):
            raise ValueError("Source table changed. Restart the assistant to re-index.")
        return {"type":"Original results table","title":card["source"],"locator":card["locator"],
                "fields":card["fields"],"url":"/row/"+quote(card["id"],safe=""),"original":card["url"]}
    return {"type":"Market research publication" if card["kind"]=="market" else "Published article" if card["kind"]=="paper" else "Source document",
            "title":card["source"],"locator":card["locator"],"excerpt":excerpt or card["text"],
            "url":card["url"],"original":card["url"]}

def render_row(card):
    row=table_rows(card["source"])[int(card["locator"].split()[-1])-2]
    esc=html.escape
    trs="".join(f'<tr><th scope="row">{esc(k)}</th><td>{esc(v)}</td></tr>' for k,v in row.items())
    return f'''<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>{esc(card["source"])}</title>
    <style>body{{font:16px/1.5 system-ui;max-width:850px;margin:3% auto;padding:15px;color:#163a31}}table{{border-collapse:collapse}}td,th{{text-align:left;padding:5px 14px;border-bottom:1px solid #ddd;overflow-wrap:anywhere}}th{{font-weight:550}}</style>
    </head><body><main><h1>{esc(card["source"])}</h1><p>{esc(card["locator"])} · {esc(card["title"])}</p>
    <p><a href="{esc(card["url"])}">Download complete CSV</a></p><table><thead><tr><th>Original field</th><th>Recorded value</th></tr></thead><tbody>{trs}</tbody></table></main></body></html>'''.encode()
