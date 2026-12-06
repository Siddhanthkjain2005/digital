"""Localhost-only evidence assistant. Run this file or use the dashboard launcher."""
import json
import re
import subprocess
import sys
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.request import urlopen
from urllib.parse import parse_qs, urlsplit, unquote

from evidence import TABLES, ROOT
from retail_prices import PriceBook, LISTINGS, GROUPS
from site_ui import page_with_nav
from linked import Linked
from documents import SURVEY, MANUSCRIPT, source_view, linked_methods, render_row
from groq_model import credential, MODEL
from discussion import Discussion, followup
from market_graph import BrandGraph, SOURCE_DIR
from pages import comparison, library, EXPORTS, MODEL_TABLES, RESULTS
HERE = Path(__file__).resolve().parent
PORT = 18746
URL = f"http://127.0.0.1:{PORT}"
GENERATOR = HERE / "answer-macos-arm64"
INDEX = Linked()
DISCUSSION = Discussion(INDEX)
MARKET = BrandGraph(INDEX)
PRICES = PriceBook()
GROQ_KEY = credential()
FILES = {r["source"] for r in INDEX.records if r["url"].startswith("/table/")} | set(MODEL_TABLES) | {GROUPS.name}
SLOT = threading.BoundedSemaphore(1)

def has_model():
    try:
        return subprocess.run([GENERATOR, "--status"], capture_output=True, timeout=8).returncode==0
    except (OSError, subprocess.TimeoutExpired):
        return False

def check_claim(question, records):
    if re.search(r"\b(not|never|over|under|more than|less than|at least|at most|roughly between)\b|[<>]",question,re.I):
        return {"label":"Exact percentage needed","detail":"Enter a single positive point estimate. Inequality and negated claims are outside this checker."}
    values=re.findall(r"(?<![\d.])(-?\d+(?:\.\d+)?)\s*(?:%|percent\b|per cent\b)",question,re.I)
    if len(values)!=1 or len(records)!=1 or records[0]["kind"]!="gap":
        return {"label":"More detail needed","detail":"Give one percentage, one spending gap and one contribution, such as the share buying or spending per buyer."}
    row=records[0]["fields"]
    if "gap" not in row:
        return {"label":"Estimate withheld","detail":"There are too few sampled buyers in this comparison to check the percentage."}
    part=bool(re.search(r"participation|share (?:of households )?(?:buying|who buy)|how many (?:households )?buy|fraction buying",question,re.I))
    out=bool(re.search(r"per buyer|among buyers|buyers? spend|outlay per buying household|intensity|per buying household",question,re.I))
    if part==out:
        return {"label":"Choose one contribution","detail":"Specify either purchase participation or spending per buyer."}
    estimate=100*float(row["participation" if part else "outlay"])/float(row["gap"])
    given=values[0]; decimals=len(given.partition(".")[2])
    consistent=abs(float(given)-estimate)<=0.5*10**(-decimals)+1e-10
    return {"label":"Matches the table" if consistent else "Different from the table",
            "detail":f"The claim gives {given}%. The calculated share is {estimate:.2f}% for "+("purchase participation." if part else "spending per buying household.")+" This check compares point estimates at the precision of the claim."}

def respond(question, mode, model, groq_key=None):
    if mode=="ask":
        graph_answer=MARKET.answer(question)
        if graph_answer is not None:
            return MARKET.explain(question,graph_answer,groq_key)
        answer=DISCUSSION.answer(question,groq_key)
        if not groq_key and model and answer["mode"]=="direct" and SLOT.acquire(timeout=1):
            try:
                cards=answer["items"]
                payload={"question":question,"facts":[r["title"]+". "+r["text"] for r in cards]}
                raw=subprocess.run([GENERATOR],input=json.dumps(payload),capture_output=True,text=True,timeout=40,check=True)
                picked=json.loads(raw.stdout).get("ids",[])
                order=list(dict.fromkeys(cards[i-1]["id"] for i in picked if type(i) is int and 1<=i<=len(cards)))
                answer["paragraphs"].sort(key=lambda p:next((i for i,k in enumerate(order) if k in p["refs"]),len(order)))
            except (OSError,ValueError,TypeError,subprocess.SubprocessError):
                pass
            finally:
                SLOT.release()
        return answer
    cards,limit=INDEX.search(question)
    if limit:
        return dict(mode="check",check={"label":"A specific percentage is needed",
            "detail":"Give the percentage, the product and the contribution to compare. For broader questions, use Ask a question."},items=[])
    return dict(mode="check",check=check_claim(question,cards),items=cards)

def with_sources(answer):
    cards=answer.get("context",answer["items"])
    selected={r["id"] for r in answer["items"]}
    cards=sorted(cards,key=lambda r:r["id"] not in selected)
    answer["sources"]=[dict(id=r["id"],used=r["id"] in selected,**source_view(r)) for r in cards]
    answer["related"]=[]
    linked=set(r["id"] for r in cards)
    for r in cards:
        for key in linked_methods(r):
            if key not in linked:
                answer["related"].append(source_view(INDEX.by_id[key]));linked.add(key)
    answer.pop("context",None)
    return answer

class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args): pass
    def reply(self,status,kind,content):
        self.send_response(status)
        self.send_header("Content-Type",kind)
        self.send_header("X-Content-Type-Options","nosniff")
        self.send_header("Cache-Control","no-store")
        self.send_header("Content-Length",str(len(content)))
        self.end_headers()
        try: self.wfile.write(content)
        except (BrokenPipeError,ConnectionResetError): pass
    def send_json(self,data,status=200):
        self.reply(status,"application/json; charset=utf-8",json.dumps(data,ensure_ascii=False).encode())
    def valid_host(self):
        return self.headers.get("Host") in (f"localhost:{PORT}",f"127.0.0.1:{PORT}")
    def site_page(self, active, content):
        if isinstance(content, bytes):
            content = content.decode("utf-8")
        self.reply(200, "text/html; charset=utf-8", page_with_nav(content, active).encode())

    def do_GET(self):
        if not self.valid_host(): return self.send_json({},403)
        path=urlsplit(self.path).path
        if path in ("/", "/dashboard", "/gaps"):
            area, filename = ("gaps", "Device Spending Gap Explorer.html") if path == "/gaps" else ("home", "Digital Device Spending Dashboard.html")
            return self.site_page(area, (ROOT / "dashboard" / filename).read_text())
        if path == "/prices":
            return self.reply(200, "text/html; charset=utf-8", PRICES.page().encode())
        if path == "/prices/quotes":
            product = parse_qs(urlsplit(self.path).query).get("product", [""])[0]
            if product not in PRICES.products:
                return self.send_json({"error": "Unknown catalogue product"}, 404)
            return self.send_json({"product": product, "offers": PRICES.offers(product)})
        if path == "/prices/listings.csv":
            return self.reply(200, "text/csv; charset=utf-8", LISTINGS.read_bytes())
        if path=="/assistant":
            return self.site_page("assistant", (HERE / "index.html").read_text())
        if path=="/status":
            return self.send_json(dict(app="pome-evidence",model=self.server.model,cards=len(DISCUSSION.by_id)+len(MARKET.cards),groq=bool(GROQ_KEY),provider=MODEL,semantic=bool(INDEX.dense)))
        if path=="/library":return self.site_page("library",library([*DISCUSSION.by_id.values(),*MARKET.cards.values()]))
        if path=="/market":
            content=(HERE/"market.html").read_text().replace("__GRAPH_DATA__",json.dumps(MARKET.export(),ensure_ascii=False).replace("<","\\u003c"))
            return self.site_page("brands",content)
        if path=="/market/observations.csv":
            return self.reply(200,"text/csv; charset=utf-8",(SOURCE_DIR/"india_brand_shipments_2023.csv").read_bytes())
        if path=="/market/figure.png":
            return self.reply(200,"image/png",(TABLES.parent/"figures/India brand shipment comparison.png").read_bytes())
        if path=="/market/graph.json":
            return self.send_json(MARKET.export())
        if path=="/market/benchmark.csv":
            return self.reply(200,"text/csv; charset=utf-8",(RESULTS/"brand_graph_benchmark.csv").read_bytes())
        if path=="/study":return self.site_page("study",comparison())
        if path.startswith("/study/") and path[7:] in EXPORTS and (RESULTS/path[7:]).is_file():
            return self.reply(200,"text/csv; charset=utf-8",(RESULTS/path[7:]).read_bytes())
        if path=="/document/survey":return self.reply(200,"application/pdf",SURVEY.read_bytes())
        if path=="/document/manuscript":
            return self.reply(200,"application/vnd.openxmlformats-officedocument.wordprocessingml.document",MANUSCRIPT.read_bytes())
        if path.startswith("/row/"):
            card=INDEX.by_id.get(unquote(path[5:]))
            if card and card["url"].startswith("/table/"):
                return self.site_page("row",render_row(card))
        if path.startswith("/table/") and path[7:] in FILES:
            return self.reply(200,"text/csv; charset=utf-8",(TABLES/path[7:]).read_bytes())
        self.send_json({},404)
    def do_POST(self):
        if not self.valid_host() or self.path!="/ask":return self.send_json({},403)
        if self.headers.get("Origin") not in (None,URL,f"http://localhost:{PORT}"): return self.send_json({},403)
        if self.headers.get_content_type()!="application/json":return self.send_json({},415)
        try:
            n=int(self.headers.get("Content-Length","0"))
            if not 0<n<=5000: return self.send_json({},413)
            req=json.loads(self.rfile.read(n))
            q=req["question"].strip(); mode=req.get("mode","ask")
            previous=req.get("previous","")
            if not isinstance(previous,str) or len(previous)>450:return self.send_json({},400)
            if not 2<=len(q)<=450 or mode not in ("ask","check"):return self.send_json({},400)
        except (KeyError,AttributeError,ValueError,TypeError):return self.send_json({},400)
        if re.search(r"\bgsk_[a-zA-Z0-9]+",q+" "+previous):return self.send_json({"error":"Enter a research question without credentials."},400)
        self.send_json(with_sources(respond(followup(q,previous) if mode=="ask" else q,mode,self.server.model,GROQ_KEY)))

if __name__=="__main__":
    launch="--open" in sys.argv
    try:
        httpd=ThreadingHTTPServer(("127.0.0.1",PORT),Handler)
    except OSError:
        try:
            with urlopen(URL+"/status",timeout=2) as response:
                existing=json.load(response)
        except (OSError,ValueError): existing={}
        if existing.get("app")!="pome-evidence": sys.exit("The local research port is being used by another application.")
        if launch:webbrowser.open(URL)
        print("The project assistant is already running at "+URL)
        sys.exit(0)
    httpd.model=has_model()
    print("Device Spending Evidence Assistant · "+URL,flush=True)
    if launch:webbrowser.open(URL)
    try:httpd.serve_forever()
    except KeyboardInterrupt:pass
    finally:httpd.server_close()
