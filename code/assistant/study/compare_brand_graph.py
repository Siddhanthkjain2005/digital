"""Compare three retrieval methods on fixed, project-authored brand-market questions."""
import csv
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from linked import Linked
from market_graph import BrandGraph
from retrieve import Index
from semantic import Dense
from evidence import ROOT

def main():
    base=Linked(dense=False)
    graph=BrandGraph(base)
    corpus=[*base.records,*graph.cards.values()]
    lexical=Index(corpus)
    dense=Dense([r['title']+' '+r['text'] for r in corpus])
    with (HERE/'brand_questions.tsv').open() as f:questions=list(csv.DictReader(f,delimiter='\t'))
    rows=[]
    for case in questions:
        q=case['question'];expected=set(case['required'].split('|'))
        answer=graph.answer(q)
        results={'BM25':[r['id'] for r in lexical.rank(q,corpus)[:4]],
                 'Dense MiniLM':[corpus[i]['id'] for i in dense.order(q)[:4]],
                 'Brand graph':list(dict.fromkeys(k for p in answer['paragraphs'] for k in p['refs']))[:4] if answer else []}
        for method,got in results.items():
            rows.append(dict(method=method,question=q,gold='|'.join(sorted(expected)),retrieved='|'.join(got),complete=int(expected<=set(got)),recall=len(expected.intersection(got))/len(expected)))
    target=ROOT/'outputs/rag-comparison/brand_graph_benchmark.csv'
    with target.open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=rows[0],lineterminator='\n');w.writeheader();w.writerows(rows)
    for method in results:
        group=[r for r in rows if r['method']==method]
        print(method,sum(r['complete'] for r in group),'/',len(group),round(sum(r['recall'] for r in group)/len(group),3))

if __name__=='__main__':main()
