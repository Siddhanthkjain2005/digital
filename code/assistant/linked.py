"""Domain routing followed by typed result-to-method expansion and hybrid ranking."""
import re
from functools import lru_cache
from documents import add_documents, linked_methods
from evidence import facts
from retrieve import Index, UNAVAILABLE

METHOD_TAGS = {
    "scope": r"questionnaire|recall (?:period|window)|reference period|what.*item code|which goods|item definition|survey wording|item codes?|basket definition",
    "method-mpce": r"(?:why|how|defin\w*|calculat\w*|construct\w*|remov\w*).*?(?:mpce|adjusted consumption|consumption fifths)|(?:mpce|adjusted consumption).*?(?:defin|construct|remov|calculat)",
    "method-variance": r"standard errors?|taylor|sampling variance|computed.*interval|how.*confidence intervals",
    "method-model": r"two (?:part|models)|two-part|which .*models?|model specification|zero (?:purchases|expenditure|spending)|no (?:device )?spending",
}
K=3
METHOD_NAMES=("BM25","Dense MiniLM","Hybrid RRF","Earlier assistant","Document-linked RAG")

class Linked:
    def __init__(self,dense=True):
        self.records=add_documents(facts())
        self.by_id={r["id"]:r for r in self.records}
        self.base=Index(self.records)
        self.dense=None
        if dense:
            try:
                from semantic import Dense
                self.dense=Dense([r["title"]+" "+r["text"] for r in self.records])
            except (ImportError,OSError,RuntimeError) as err:
                import warnings
                warnings.warn(f"Dense retrieval unavailable ({type(err).__name__}); lexical ranking is active.")
            except Exception as err:
                if not type(err).__module__.startswith("onnxruntime"):raise
                import warnings
                warnings.warn("Dense model could not be loaded; lexical ranking is active.")
    @lru_cache(maxsize=80)
    def rankings(self,q):
        lex=[r["id"] for r in self.base.rank(q,self.records)]
        if self.dense is None:return lex,[],lex
        dense=[self.records[i]["id"] for i in self.dense.order(q)]
        score={}
        for ranking in (lex,dense):
            for n,key in enumerate(ranking,1): score[key]=score.get(key,0)+1/(60+n)
        return lex,dense,sorted(lex,key=score.get,reverse=True)
    def route(self,q,*,follow_links=True):
        if re.search(UNAVAILABLE,q,re.I):return self.base.search(q)
        # Keep product, geography and measure on the numeric clause when a second clause asks about its definition.
        first=re.split(r"[,;]?\s+(?:and|plus)\s+(?=(?:what (?:wording|definition)|how (?:are|is|was|were)|which (?:goods|items|models|two)|what survey (?:definition|wording)))|,\s*(?=show (?:the )?definition)",q,1,flags=re.I)[0]
        tags=[key for key,pat in METHOD_TAGS.items() if re.search(pat,q,re.I)]
        # A topical result alone does not imply a request for all of its documentation.
        num=first.lower()
        num=re.sub(r"\bpc\b","computer",num)
        num=re.sub(r"\bpossessed\b","ownership",num)
        num=re.sub(r"\b(?:participation|purchase) frequency\b","purchase rate",num)
        num=re.sub(r"\b(sample of households|household sample|households in the sample)\b","sample size",num)
        num=re.sub(r"\b(?:is|was) left out\b","omitted",num)
        cards,notice=self.base.search(num)
        if tags and (notice or not cards or all(r["kind"] in ("scope","method") for r in cards)):
            return [self.by_id[t] for t in tags],None
        if notice:return cards,notice
        anchors={tag for c in cards for tag in linked_methods(c)}
        expansion=[self.by_id[tag] for tag in tags if follow_links and tag in anchors]
        # Spread the context across numeric answers and requested measurement sources.
        _,_,order=self.rankings(q)
        lookup={key:i for i,key in enumerate(order)}
        cards=sorted(cards,key=lambda c:lookup[c["id"]])
        if expansion:cards=cards[:max(1,K-len(expansion))]+expansion
        return cards,None
    def search(self,q,*,follow_links=True):
        result,notice=self.route(q,follow_links=follow_links)
        return result[:K],notice
    def retrieve(self,q,method):
        if method==METHOD_NAMES[-1]:
            rows,notice=self.search(q)
            return [] if notice else rows
        if method==METHOD_NAMES[-2]:
            rows,notice=self.base.search(q)
            return [] if notice else rows[:K]
        keys=self.rankings(q)[METHOD_NAMES.index(method)][:K]
        return [self.by_id[k] for k in keys]
