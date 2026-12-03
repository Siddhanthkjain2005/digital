"""Paired comparison: identical evidence, question IDs, context budget and (for the pilot) generator."""
import argparse
import csv
import hashlib
import json
import os
from pathlib import Path
import statistics
import sys
import time

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from evidence import ROOT
from linked import Linked,K,METHOD_NAMES
from groq_model import choose,credential,MODEL,ProviderError

OUT=ROOT/"outputs"/"rag-comparison"
QUESTIONS=HERE/"questions.tsv"
FROZEN="b8c674f052f86ab2d3fbcc5ac00bf5ccc34569753b7d2947b2633f69c9925039"
# Fixed positions within the five task strata. No system results inform selection.
PILOT={"lookup":(1,6),"comparison":(0,4),"multi-hop":(1,3),"document":(0,3),"outside":(0,3)}

def write(name,rows):
    target=OUT/name
    temp=target.with_suffix(".tmp")
    with temp.open("w",newline="") as f:
        writer=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n');writer.writeheader();writer.writerows(rows)
    os.replace(temp,target)

def measure(ids,gold):
    actual=set(ids); correct=actual & gold
    order=next((i for i,k in enumerate(ids,1) if k in gold),None)
    return dict(recall=len(correct)/len(gold) if gold else "",rr=1/order if order else 0,
                full=int(gold<=actual) if gold else "", exact=int(actual==gold))

def run(pilot,response_cache=None):
    assert hashlib.sha256(QUESTIONS.read_bytes()).hexdigest()==FROZEN
    OUT.mkdir(parents=True,exist_ok=True)
    with QUESTIONS.open() as f: questions=list(csv.DictReader(f,delimiter="\t"))
    engine=Linked()
    if engine.dense is None:raise RuntimeError("The dense comparator requires the pinned MiniLM model.")
    ids=set(engine.by_id); traces=[]; pilot_traces=[]; group_counts={};key=credential() if pilot else None
    if pilot and not key:raise RuntimeError("Set a Groq credential before running the generation pilot.")
    cache={}
    cache_path=response_cache or OUT/"groq_responses.json"
    cache_path.parent.mkdir(parents=True,exist_ok=True)
    if cache_path.exists():cache=json.loads(cache_path.read_text())
    for i,test in enumerate(questions,1):
        group=test["type"]; pos=group_counts.get(group,0); group_counts[group]=pos+1
        q=test["question"];gold=set(filter(None,test["evidence"].split("|")));assert gold<=ids
        for method in METHOD_NAMES:
            docs=engine.retrieve(q,method); retrieved=[r["id"] for r in docs]
            row=dict(id=i,task=group,method=method,question=q,gold=test["evidence"],retrieved="|".join(retrieved),**measure(retrieved,gold))
            traces.append(row)
            if not pilot or pos not in PILOT[group]:continue
            signature=hashlib.sha256(json.dumps([MODEL,q,[(c['id'],c['title'],c['text']) for c in docs]],ensure_ascii=False).encode()).hexdigest()
            if signature not in cache:
                for attempt in range(5):
                    try:
                        chosen=choose(q,docs,key)
                        break
                    except ProviderError as e:
                        print("Provider retry",i,method,attempt+1,str(e),flush=True)
                        if attempt==4:raise
                        if "429" in str(e):time.sleep(15*(attempt+1))
                        elif "json_validate_failed" in str(e) or "response format" in str(e):time.sleep(1)
                        else:raise
                cache[signature]=chosen
                temp=cache_path.with_suffix(".tmp");temp.write_text(json.dumps(cache));temp.replace(cache_path)
            selected=[retrieved[j] for j in cache[signature]]
            pilot_traces.append(dict(id=i,task=group,method=method,question=q,gold=test["evidence"],context=row["retrieved"],
                        cited="|".join(selected),**measure(selected,gold)))
    summaries=[];detail=[]
    for method in METHOD_NAMES:
        a=[r for r in traces if r["method"]==method and r["gold"]]
        p=[r for r in pilot_traces if r["method"]==method]
        summary=dict(method=method,k=K,n_answerable=len(a),recall_at_3=round(statistics.mean(r['recall'] for r in a),4),
                     full_at_3=sum(r["full"] for r in a),mrr_at_3=round(statistics.mean(r['rr'] for r in a),4))
        if p:
            supported=[r for r in p if r['gold']];outside=[r for r in p if not r['gold']]
            summary.update(pilot_n=len(p),pilot_exact=sum(r['exact'] for r in p),pilot_supported_exact=sum(r['exact'] for r in supported),
                           pilot_supported_n=len(supported),pilot_outside_correct=sum(r['exact'] for r in outside),pilot_outside_n=len(outside))
        summaries.append(summary)
        for group in group_counts:
            subset=[r for r in a if r["task"]==group]
            if subset:detail.append(dict(method=method,task=group,n=len(subset),full_at_3=sum(r["full"] for r in subset),recall_at_3=round(statistics.mean(r["recall"] for r in subset),4)))
    # Paired component check. Keep routing, dense ranking and the evidence budget
    # fixed. Disable only expansion from a result to a requested document passage.
    ablation=[]
    for row in traces:
        if row["method"]!=METHOD_NAMES[-1] or not row["gold"]:
            continue
        docs,notice=engine.search(row["question"],follow_links=False)
        without_ids=[] if notice else [r["id"] for r in docs]
        without=measure(without_ids,set(row["gold"].split("|")))
        ablation.append(dict(id=row["id"],task=row["task"],gold=row["gold"],
            with_links=row["retrieved"],without_links="|".join(without_ids),
            full_with=row["full"],full_without=without["full"]))
    write("document_link_ablation.csv",ablation)
    write("retrieval_by_question.csv",traces);write("retrieval_by_task.csv",detail)
    if pilot:write("groq_pilot_by_question.csv",pilot_traces)
    # Avoid replacing a completed pilot report when running retrieval only.
    if pilot or not (OUT/"comparison.csv").exists():write("comparison.csv",summaries)
    comparison=summaries
    print(json.dumps(comparison,indent=1),flush=True)
    return comparison

if __name__=="__main__":
    parser=argparse.ArgumentParser();parser.add_argument("--groq-pilot",action="store_true")
    parser.add_argument("--response-cache",type=Path,help="Use a separate response cache for a fresh provider run.")
    args=parser.parse_args();run(args.groq_pilot,args.response_cache)
