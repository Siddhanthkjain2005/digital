"""Scope-constrained retrieval with BM25 ranking on the aggregate evidence cards."""
from collections import Counter
import itertools
import math
import re

from evidence import facts

PRODUCTS = {"mobile": r"\b(phone[s]?|mobile[s]?|handsets?|smartphones?)\b",
            "computer": r"\b(computers?|laptops?|tablets?|peripherals?|pcs?)\b",
            "audio": r"\b(audio|bluetooth|speakers?|earbuds?|headphones?|earphones?)\b"}
UNAVAILABLE = (r"\b(apple|iphone|samsung|xiaomi|dell|hp|lenovo|sony|boat|brands?|manufacturer|sellers?|"
               r"warrant(?:y|ies)|profits?|forecast\w*|districts?|cities|city|caus(?:al|e|ed|ation|es)|"
               r"loans?|financing|subsid(?:y|ies)|second.hand share|resale share|discounts?|online|offline|amazon|flipkart|market share|gender|women|men|employment|"
               r"price elasticity|unit price|purchase price|selling price|shipments|today|current|future|latest|next year|"
               r"televisions?|tvs?|fridges?|fridges|washing machines?|smartwatches?|cameras?|bengaluru|mumbai|chennai|hyderabad)\b"
               r"|\b20(?:0\d|1\d|2[014-9]|[3-9]\d)\b|\b(?:2023|23)\s*[-–/]\s*(?:20)?24\b")
GENERIC = "Ask about a device spending gap, household purchase or ownership rate, repair share, consumption elasticity, sample size, or a published comparison. This question falls outside the indexed evidence."
def tokens(s): return re.findall(r"[a-z0-9]+",s.lower())
def norm(s): return " ".join(tokens(s.replace("&"," and ")))

class Index:
    def __init__(self, records=None):
        self.records = facts() if records is None else records
        self.docs = {r["id"]:Counter(tokens(r["title"]+" "+r["text"])) for r in self.records}
        self.df = Counter(term for doc in self.docs.values() for term in doc)
        self.avg = sum(sum(doc.values()) for doc in self.docs.values())/len(self.docs)
        self.states = sorted({r["group"] for r in self.records if r.get("state")},key=len,reverse=True)
        self.scope = next(r for r in self.records if r["id"]=="scope")

    def rank(self, query, records):
        terms=set(tokens(query))
        def score(r):
            doc=self.docs[r["id"]];length=sum(doc.values())
            result=0
            for term in terms & doc.keys():
                idf=math.log1p((len(self.docs)-self.df[term]+0.5)/(self.df[term]+0.5))
                f=doc[term]
                result+=idf*f*2.2/(f+1.2*(0.25+0.75*length/self.avg))
            return result
        return sorted(records,key=score,reverse=True)

    def search(self, question):
        q=question.lower().replace("’","'")
        match=lambda pattern: bool(re.search(pattern,q))
        normalized=" "+norm(q)+" "
        records=self.records
        if match(r"\b(papers?|journal|literature|murugesan|chakravarty|sarma|jyoti|rathee|kumari|virtual try.on|endorsements?|sentiment analysis)\b") and not match(r"publish.*free|fees?|charges?|acceptance rate|deadline|guarantee"):
            papers=[r for r in records if r["kind"]=="paper"]
            named=[r for r in papers if r["id"] in q or (r["id"]=="murugesan" and ("sentiment" in q or "endorse" in q)) or (r["id"]=="rathee" and ("try-on" in q or "kumari" in q)) or (r["id"]=="chakravarty" and "sarma" in q)]
            return self.rank(q,named or papers),None
        states=[s for s in self.states if " "+norm(s)+" " in normalized]
        if match(UNAVAILABLE):
            return [self.scope],"The indexed survey cannot establish the requested brand, market, time period or causal result. A matching source would be needed."
        if not states and not any(x in normalized.split() for x in ("india","rural","urban","villages","village","towns","item","codes")) and re.search(r"\bin\s+(?:the\s+)?(?!this\b|that\b|the\b|both\b|spending\b|purchas\w*\b|our\b|which\b|a\b|each\b|total\b|bottom\b|top\b|my\b|your\b|all\b|national\b|q[1-5]\b|hces\b|consumption\b|device\b|household\b|computer\b|handset\b|phone\b|repairs?\b)[a-z]+",q):
            return [],"Please specify a covered geography. National results and named Indian states are indexed."
        if match(r"\b(what devices|which devices|which goods|item codes?|basket contain|dataset cover|device categories|products included)\b"):
            return [self.scope],None
        cats=[name for name,pattern in PRODUCTS.items() if match(pattern)]
        pilot=match(r"\b(pilots?|retailers?|distributors?|managerial|business decision|retail test)\b")
        if pilot:
            if states or match(r"richest|poorest|fifths?|quintile") or any(c not in ("mobile","computer") for c in cats):
                return [],"The indexed retail proposals relate to the national urban–rural handset and computer comparisons."
            subset=[r for r in records if r["kind"] in ("pilot","gap") and r.get("pair")=="sector" and r.get("cat") in (cats or ["mobile","computer"])]
            return self.rank(q,subset),None
        is_quint=match(r"quintile|fifths?|richest|poorest|\btop\b|bottom|\bq[1-5]\b")
        rural=match(r"\b(rural|village[s]?)\b"); urban=match(r"\b(urban|cit(?:y|ies)|towns?)\b")
        if match(r"\b(rank|highest|lowest|best|worst)\b") and not is_quint:
            return [],"This assistant supports named group comparisons. A defensible ranking would require a separate comparison with uncertainty."
        if states and (cats or is_quint or rural or urban):
            return [],"The indexed state table covers the three-device basket across households. The requested state-by-subgroup or state-by-product breakdown is unavailable here."
        if is_quint and (rural or urban):
            return [],"The assistant indexes national consumption fifths and all-India residence comparisons separately. This combined subgroup is outside its index."
        if match(r"sample size|households surveyed|dataset size|households (?:were |are )?(?:surveyed|sampled|covered|included|analysed|analyzed|in (?:the|our|this) (?:sample|dataset|survey))") and not (states or cats or is_quint or rural or urban):
            return [r for r in records if r["kind"]=="sample"],None
        if match(r"elasticit|\bmpce\b") and not (is_quint or cats or states or rural or urban) and match(r"elasticit|responsive|expected spending"):
            return [r for r in records if r["kind"]=="elasticity"],None
        if match(r"elasticit|\bregression\b|predict|median|willingness|income|\bprice\b"):
            return [],"This question needs a measure beyond the indexed comparisons. The model card covers overall consumption elasticity."
        gap=match(r"gap|decompos|explains?|drives?|accounted|difference in spending|contribution|margin|leave.one|omit|robust|sensitivity|different patterns")
        own=match(r"\bown(?:s|ed|ing|ership)?\b|possess|already have")
        repair=match(r"repair|maintenance")
        buyer=match(r"per buyer|among buyers|buyers? (?:spend|spent)|buyer outlay|buying households spend|buyers pay|spent by buyers")
        buying=match(r"bought|who buys|buying|buy\b|purchas|participa|uptake|rate|how common|bought one")
        robust=match(r"leave.one|omit|robust|sensitivity|drop.*state|state.*removed")
        if gap and not (own or repair or states) and (rural==urban or is_quint):
            if is_quint and (match(r"\bq[234]\b|middle|second fifth|fourth fifth") or not (match(r"\bq1\b|bottom|poorest") and match(r"\bq5\b|\btop\b|richest"))):
                return [],"The indexed spending gap compares the top and bottom national fifths."
            pair="quintiles" if is_quint else "sector"
            kind="robust" if robust else "gap"
            result=[r for r in records if r["kind"]==kind and r.get("cat") in (cats or ["basket"]) and r.get("pair")==pair]
            if not result and robust:
                result=[r for r in records if r["kind"]=="gap" and r.get("cat") in cats and r.get("pair")==pair and "withholds" in r["text"]]
            return self.rank(q,result),None if result else GENERIC

        kinds=[]
        if own:kinds.append("owns")
        if repair:kinds.append("repair")
        if buyer:kinds.append("buyer")
        if buying and not(buyer or repair) and (not own or match(r"purchas|buying|bought|\bbuy\b")):kinds.append("purchase")
        if not kinds: return [],GENERIC
        groups=states or ([g for ok,g in [(urban,"Urban"),(rural,"Rural")] if ok])
        if is_quint:
            groups=[name for pattern,name in [(r"bottom|poor|\bq1\b","Q1 (poorest)"),(r"\bq2\b","Q2"),(r"\bq3\b","Q3"),(r"\bq4\b","Q4"),(r"\btop\b|rich|\bq5\b","Q5 (richest)")] if match(pattern)]
            if not groups:return [],"Please name the consumption fifth, for example the top or bottom fifth."
        selected=[]
        for kind,cat,g in itertools.product(kinds,cats or ["basket"],groups or ["All India"]):
            exact=[r for r in records if r["kind"]==kind and r.get("cat")==cat and r.get("group")==g and bool(r.get("state"))==bool(states)]
            if not exact:return [],"The index does not provide that measure for the requested device and household group."
            selected.extend(exact)
        if len(selected)>6:return [],"Please compare fewer groups or measures at a time so each answer can show its evidence."
        return self.rank(q,selected),None
