"""Shared navigation and appearance for the local website and its standalone explorers."""
import csv
import math
from html import escape
from pathlib import Path

ASSETS = Path(__file__).resolve().parents[1] / "dashboard"
BASE = "http://127.0.0.1:18746"
PAGES = (
    ("home", "Dashboard", "/", "Digital Device Spending Dashboard.html"),
    ("gaps", "Spending gaps", "/gaps", "Device Spending Gap Explorer.html"),
    ("brands", "Brand graph", "/market#evidence-graph", "Brand evidence graph.html#evidence-graph"),
    ("prices", "Prices & demand", "/prices", "Retail prices and household demand.html"),
    ("assistant", "Ask AI", "/assistant", None),
    ("library", "Sources", "/library", None),
    ("study", "RAG evaluation", "/study", None),
)
START = "<!-- digital-site-nav -->"
END = "<!-- /digital-site-nav -->"


def buyer_result_link(home):
    scores = ASSETS.parents[1] / "outputs/tables/T15_model_comparison.csv"
    if not scores.is_file():
        return ""
    with scores.open(encoding="utf-8") as stream:
        values = {row["model"]: float(row["value"]) for row in csv.DictReader(stream)
                  if row["target"] == "positive_spending" and row["metric"] == "mae" and row["value"]}
    values = {model: v for model, v in values.items() if math.isfinite(v)}
    selected = values.get("logit_gamma")
    if selected is None or len(values) < 2:
        return ""
    rank = 1 + sum(v < selected - 1e-10 for v in values.values())
    tied = sum(abs(v - selected) <= 1e-10 for v in values.values()) > 1
    if rank == 1 and not tied:
        position = f"had the lowest mean absolute error among {len(values)} tested models"
    else:
        position = f"{'tied at rank' if tied else 'ranked'} {rank} of {len(values)} on mean absolute error"
    return (f'<div class="project-result"><span><strong>Logit + Gamma</strong> {position} for spending among buyers '
            f'(₹{selected:,.2f} per buying household).</span> '
            f'<a href="{escape(home, quote=True)}#compare/validation/buyer-mae">Compare held-out scores</a></div>')


def navigation(active, standalone):
    links = []
    for key, label, route, filename in PAGES:
        url = (filename or BASE + route) if standalone else route
        current = ' aria-current="page"' if key == active else ""
        links.append(f'<a data-page="{key}" href="{escape(url, quote=True)}"{current}>{label}</a>')
    home = PAGES[0][3] if standalone else "/"
    theme = "" if active == "home" else '<button type="button" class="site-theme" data-theme-control>Dark mode</button>'
    hint = ('<div class="offline-help">To use Ask AI, Sources and RAG evaluation, start the local website '
            'with <strong>Start Evidence Assistant.command</strong> in the dashboard folder.</div>') if standalone else ""
    return (START + '<div class="project-bar"><div class="project-row">'
            f'<a class="project-id" href="{home}"><svg aria-hidden="true" viewBox="0 0 24 24" fill="none">'
            '<rect x="1" y="1" width="22" height="22" rx="6" fill="currentColor"/>'
            '<path d="M6 17v-4m6 4V7m6 10v-7" stroke="white" stroke-width="2.3" stroke-linecap="round"/></svg>'
            'Device Spending in India</a><nav class="project-links" aria-label="Project navigation">'
            + "".join(links) + '</nav>' + theme + '</div>' + buyer_result_link(home) + '</div>' + hint + END)


def page_with_nav(page, active, standalone=False):
    """Resolve project navigation and marked dashboard links for file or HTTP use."""
    online, local = "/", PAGES[0][3]
    before, after = (online, local) if standalone else (local, online)
    page = page.replace(f'data-dashboard-link href="{before}#', f'data-dashboard-link href="{after}#')
    nav = navigation(active, standalone)
    if START in page:
        start = page.index(START)
        end = page.index(END, start) + len(END)
        return page[:start] + nav + page[end:]
    assets = "" if active == "home" else (ASSETS / "theme.css").read_text()
    assets += (ASSETS / "site.css").read_text()
    script = "" if active == "home" else "<script>" + (ASSETS / "site-theme.js").read_text() + "</script>"
    page = page.replace('<html lang="en"', f'<html data-site-area="{active}" lang="en"', 1)
    page = page.replace("</head>", f"<style>{assets}</style></head>", 1)
    return page.replace("<body>", "<body>" + nav, 1).replace("</body>", script + "</body>", 1)
