"""Read-only document and evaluation views in the local evidence assistant."""
import csv
import html
from pathlib import Path

from documents import source_view
from evidence import ROOT

RESULTS=ROOT/"outputs/rag-comparison"
MODEL_TABLES = {
    "T15_model_comparison.csv": "Scores by model, outcome and metric",
    "T15b_model_comparison_folds.csv": "Scores in each of the five test folds",
    "T15c_fold_provenance.csv": "Test households, survey clusters and split checks",
    "T15e_oof_calibration.csv": "Observed and predicted purchase rates by risk decile",
    "T15f_oof_subgroups.csv": "Purchase-rate and spending errors by household group",
}
EXPORTS={"document_link_ablation.csv","comparison.csv","retrieval_by_question.csv","retrieval_by_task.csv","groq_pilot_by_question.csv"}
def page(title,body):
    return ('''<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>'''+html.escape(title)+'''</title><style>
*{box-sizing:border-box}body{background:#f6f6f2;color:#182d29;font:16px/1.55 system-ui;margin:0}main{max-width:1020px;margin:auto;padding:30px 22px 60px}h1{font-size:clamp(30px,4vw,46px);line-height:1.12;letter-spacing:-.045em;margin:16px 0}h2{margin:25px 0 8px;font-size:22px}p{margin:8px 0}a{color:#185e50}section{background:white;padding:16px 19px;margin:12px 0;border:1px solid #c8d6cf;border-radius:8px}.scroll{overflow:auto}table{border-collapse:collapse;min-width:560px;width:100%}td,th{text-align:right;border-bottom:1px solid #d6dfd9;padding:8px}th:first-child,td:first-child{text-align:left}th{font-size:14px}tbody tr:last-child{background:#eff5f1}small{color:#485d56}li{margin:6px 0}summary{cursor:pointer;color:#195f51}a:focus-visible,summary:focus-visible{outline:3px solid #337eab}nav{display:flex;gap:18px;flex-wrap:wrap}</style></head><body><main><h1>'''+html.escape(title)+'</h1>'+body+'</main></body></html>').encode()
def library(records):
    groups={}
    for r in records:
        if r["kind"] != "benchmark":  # Model results have their own source section below.
            groups.setdefault(r["source"],[]).append(r)
    parts=['<p>Open a survey page, a methods passage, a publication or a complete results table. Each answer links back to its own evidence.</p>']
    parts.append('<section id="model-evidence"><h2>Evidence for model predictions</h2>'
                 '<p>Each household was scored once while its survey cluster was held out. '
                 'The tables use household weights. <a href="/#scenario/pipeline/calibration">'
                 'Compare predicted purchase rates with observed rates</a>.</p><ul>')
    for filename, label in MODEL_TABLES.items():
        parts.append(f'<li><a href="/table/{filename}">{label} (CSV)</a></li>')
    parts.append('</ul></section>')
    for source,rows in groups.items():
        first=rows[0];view=source_view(first)
        link=html.escape(view["original"],quote=True)
        parts.append('<section><strong>'+html.escape(source)+'</strong><p><small>'+html.escape(view["type"])+' · '+str(len(rows))+' indexed evidence '+('statement' if len(rows)==1 else 'statements')+'</small></p>')
        if first["kind"]=="paper": parts.append('<p>'+html.escape(first["text"])+'</p>')
        elif first["kind"] in ("method","scope","passage"):
            for r in rows:
                parts.append('<details><summary>'+html.escape(r["title"]+' · '+r['locator'])+'</summary><p>'+html.escape(r.get("excerpt",r["text"]))+'</p></details>')
        parts.append('<p><a href="'+link+'">Open original source</a></p></section>')
    return page("Source documents","".join(parts))

def comparison():
    content='''<p>This benchmark evaluates the original three-result retriever and citation selector. The live assistant also searches additional manuscript passages and explains related questions. Its expanded answers have a separate set of functional checks.</p>
<p>Retrieval scores here measure whether the assistant found the right sources. To assess household purchase and spending predictions, <a href="/#compare/validation">compare Logit + Gamma with the other spending models</a>.</p>
<section><h2>How document-linked retrieval works</h2>
<ol><li><strong>Identify the measure and group.</strong> Separate buying, owning, spending per buyer and repair share. Track device, geography and consumption fifth.</li>
<li><strong>Find the statistical evidence.</strong> Search aggregate rows with keyword and semantic ranking. Reciprocal rank fusion combines BM25 and MiniLM rankings. Domain filters narrow the eligible rows.</li>
<li><strong>Follow a documented relationship.</strong> A spending row can lead to the survey question, the estimator, or the definition of a consumption fifth. Include a linked passage in the model context when the question asks for it.</li>
<li><strong>Verify the answer.</strong> Groq selects from supplied evidence IDs. Numbers are rendered from the selected statements. Percentage claims use unrounded values and can be checked without a model call. The source panel distinguishes model context from related documents.</li></ol>
<p>The contribution is the link between a measured result and the document that defines it. BM25, embeddings, rank fusion and language generation are established methods.</p></section>'''
    file=RESULTS/"comparison.csv"
    if not file.exists():return page("Features and comparison",content+"<p>The comparison has not been run.</p>")
    with file.open() as f:rows=list(csv.DictReader(f))
    def table(head,body):
        return '<div class="scroll"><table><thead><tr>'+''.join('<th scope="col">'+html.escape(s)+'</th>' for s in head)+'</tr></thead><tbody>'+''.join('<tr>'+''.join('<td>'+html.escape(str(cell))+'</td>' for cell in row)+'</tr>' for row in body)+'</tbody></table></div>'
    n=int(rows[0]['n_answerable'])
    content+='<h2>Evidence retrieval</h2><p>Same corpus, same '+str(n)+' answerable questions and the same maximum of three statements per question. The six out-of-scope questions are excluded from recall.</p>'
    content+=table(["Method","Recall@3","All required evidence","MRR@3"],[
        [r['method'],f"{float(r['recall_at_3']):.1%}",f"{r['full_at_3']} / {n}",f"{float(r['mrr_at_3']):.3f}"] for r in rows])
    content+='<p><small>Recall is the average fraction of required evidence retrieved. “All required evidence” counts questions with every labelled source. Reciprocal rank rewards finding a relevant result early.</small></p>'
    by_task=RESULTS/"retrieval_by_task.csv"
    if by_task.exists():
        with by_task.open() as f: strata=list(csv.DictReader(f))
        totals={(r["method"],r["task"]):f'{r["full_at_3"]} / {r["n"]}' for r in strata}
        content+='<h2>Where the difference appeared</h2><p>Questions for which all required sources were found within the three-result budget.</p>'
        content+=table(["Method","Single lookup","Comparison","Linked evidence","Documents"],[[r["method"]]+[totals[r["method"],task] for task in ("lookup","comparison","multi-hop","document")] for r in rows])
    ablation=RESULTS/"document_link_ablation.csv"
    if ablation.is_file():
        with ablation.open() as f: paired=list(csv.DictReader(f))
        tests=[("All answerable questions",paired),("Questions needing linked evidence",[r for r in paired if r["task"]=="multi-hop"])]
        content+='<h2>What the document links add</h2><p>Only the step that follows a result to a requested source passage was switched off. Routing, ranking and the three-statement limit stayed the same. The entries count questions with complete evidence.</p>'
        content+=table(["Question set","Links off","Links on"],[[name]+[f'{sum(int(r[col]) for r in group)} / {len(group)}' for col in ("full_without","full_with")] for name,group in tests])
    if 'pilot_n' in rows[0]:
        content+='<h2>Citations selected by Groq</h2><p>Ten fixed questions across five task types. Every method uses the same model, prompt, temperature, seed and context cap. An exact match requires every expected evidence ID and no extras. Correct abstention requires an empty selection.</p>'
        content+=table(["Method","Exact citation sets","Answerable","Correct abstentions"],[
          [r['method'],f"{r['pilot_exact']} / {r['pilot_n']}",f"{r['pilot_supported_exact']} / {r['pilot_supported_n']}",f"{r['pilot_outside_correct']} / {r['pilot_outside_n']}"] for r in rows])
    content+='<h2>Reproduce the comparison</h2><p>This is a developer-authored project benchmark with labels fixed before scoring. It measures retrieval and citation selection on this corpus. Independent reader accuracy and general-purpose RAG quality remain unmeasured.</p><p>'
    content+=' · '.join('<a href="/study/'+n+'">'+label+'</a>' for n,label in [('comparison.csv','Summary CSV'),('retrieval_by_task.csv','By question type'),('retrieval_by_question.csv','Every retrieval result'),('document_link_ablation.csv','Document links on and off'),('groq_pilot_by_question.csv','Every Groq result')] if (RESULTS/n).is_file())+'</p>'
    return page("Features and comparison",content)
