"""Create the standalone interactive graph from the same data and template as /market."""
import json
from pathlib import Path

from evidence import ROOT
from linked import Linked
from market_graph import BrandGraph
from site_ui import page_with_nav
from retail_prices import build as build_prices


def main():
    graph = BrandGraph(Linked(dense=False)).export()
    payload = json.dumps(graph, ensure_ascii=False).replace("<", "\\u003c")
    template = Path(__file__).with_name("market.html").read_text()
    page = ROOT / "dashboard" / "Brand evidence graph.html"
    page.write_text(page_with_nav(template.replace("__GRAPH_DATA__", payload), "brands", standalone=True))
    print(page)
    build_prices()


if __name__ == "__main__":
    main()
