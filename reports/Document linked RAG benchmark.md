# Can a research assistant find both the number and its definition?

**Team 16 · PoME Phase II · Digital device expenditure in India**

A retailer reading the computer result needs to know two things. How much of the urban–rural spending gap comes from the share of households buying? Which goods count as a “computer” in the underlying survey? The assistant can retrieve the spending row and the original questionnaire together. In our matched benchmark, it retrieved all required evidence for **25 of 28** answerable questions. A dense MiniLM retriever achieved **16 of 28**.

[Open the research assistant](http://127.0.0.1:18746/assistant) · [Browse the source documents](http://127.0.0.1:18746/library) · [Explore the benchmark tables](http://127.0.0.1:18746/study)

## What the method contributes

| Feature | How it works | Why it matters for this paper |
|---|---|---|
| Retrieval by measure and population | The assistant identifies the product, household group, geography and outcome. It ranks matching evidence with BM25 and semantic MiniLM embeddings using reciprocal rank fusion. | Ownership, purchases in the last year, and spending among buyers have different denominators. Their vocabulary often overlaps. |
| Explicit links from statistics to documents | Survey results link to the instrument defining the product basket, the survey variance estimator, the construction of adjusted consumption fifths or the two-part model, as applicable. A request for the definition can bring the linked passage into the model context. | Readers can see which item code or economic definition supports a comparison. |
| Visible original sources | A source card shows the CSV and line, the complete original row, the questionnaire PDF page, a manuscript passage, or a literature note with the original publisher link. Material shown only as further reading is labelled separately. | A reviewer can audit the statistic and distinguish a project estimate from an official survey question, a published finding or a proposed pilot. |
| Constrained Groq output | Groq receives the question and at most three short evidence statements. It selects citation IDs. The server validates the IDs and renders the evidence wording from the project. A local arithmetic check handles percentage claims using unrounded values. | The model cannot rewrite a table value in the rendered result. It can still omit evidence or choose an irrelevant statement, so its selections are evaluated separately. |

The project contribution is this application of document-linked numerical retrieval to HCES. The underlying methods have established precedents. The economics contribution remains the decomposition of device spending into purchase participation and buyer outlay. [Lewis et al. on RAG](https://proceedings.neurips.cc/paper/2020/hash/6b493230205f780e1bc26945df7481e5-Abstract.html) · [MiniLM model card](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2) · [Groq model documentation](https://console.groq.com/docs/model/openai/gpt-oss-20b)

## Matched comparison

The five methods searched the same **247 evidence statements** and had a maximum context of **three statements** for every question. The 34 new, developer-authored questions and expected evidence IDs were fixed before scoring. Of these, 28 were answerable and six were outside scope. The existing 38 assistant regression checks were separate. Each retrieval system saw the question without the answer key.

| Retrieval method | Mean recall at 3 | Questions with all required evidence | Mean reciprocal rank at 3 |
|---|---:|---:|---:|
| Keyword search, BM25 | 53.6% | 14/28 | 0.494 |
| Dense search, MiniLM | 66.1% | 16/28 | 0.589 |
| Hybrid search, reciprocal rank fusion | 60.7% | 14/28 | 0.607 |
| Earlier project assistant, scope filters and BM25 | 66.1% | 16/28 | 0.750 |
| **Document-linked RAG** | **89.3%** | **25/28** | **0.893** |

Mean recall is the average share of each question’s required evidence that appeared in the first three results. Mean reciprocal rank rewards finding a relevant statement earlier. Against dense search, the new method gained the complete evidence set on ten questions, lost it on one and tied on seventeen. The net improvement was nine questions, or **32.1 percentage points** in complete-evidence coverage. [Results for every question](../outputs/rag-comparison/retrieval_by_question.csv)

| Questions with the complete evidence set | Single lookup (10) | Group or product comparison (7) | Questions needing linked evidence (6) | Document questions (5) |
|---|---:|---:|---:|---:|
| BM25 | 8 | 3 | 1 | 2 |
| Dense MiniLM | 8 | 5 | 1 | 2 |
| Hybrid fusion | 8 | 3 | 1 | 2 |
| Earlier assistant | 7 | 6 | 1 | 2 |
| **Document-linked RAG** | **8** | **7** | **6** | **4** |

The difference is concentrated in comparisons and linked questions. For simple lookups the new method tied all three general-purpose baselines. The links and domain routing also encode project-specific knowledge that the general-purpose baselines do not have. The comparison above measures those features together. [Task-level results](../outputs/rag-comparison/retrieval_by_task.csv)

## What the document links contribute

We repeated retrieval with one feature switched off: the step that follows a statistical result to a requested survey or methods passage. Query routing, ranking, the documents and the three-result limit stayed fixed.

| Questions with complete evidence | Links off | Links on |
|---|---:|---:|
| All answerable questions | 20/28 | **25/28** |
| Questions needing linked evidence | 1/6 | **6/6** |
| Other answerable questions | 19/22 | 19/22 |

The links supplied the missing source on five questions. No question lost complete coverage. This check isolates their incremental effect on this fixed question set. [Paired evidence IDs for each question](../outputs/rag-comparison/document_link_ablation.csv)

## Groq citation-selection pilot

Ten questions were selected by fixed positions, two from each task type including outside-scope requests. Every method used the same Groq model, system prompt, temperature 0, seed 42, low reasoning effort, 512 maximum completion tokens and three-statement cap. Identical requests reused the same successful response across methods. Transient rate limits and response-format failures were retried. Exact match requires all expected evidence IDs and zero extra IDs. A correct abstention requires an empty selection.

| Retrieval feeding Groq | Exact citation sets | Exact answers on supported questions | Correct abstentions |
|---|---:|---:|---:|
| BM25 | 6/10 | 4/8 | 2/2 |
| Dense MiniLM | 7/10 | 5/8 | 2/2 |
| Hybrid fusion | 6/10 | 4/8 | 2/2 |
| Earlier assistant | 7/10 | 5/8 | 2/2 |
| **Document-linked RAG** | **8/10** | **6/8** | **2/2** |

**Two failures are instructive.** On the computer-gap question, the new retriever supplied both the result and the survey definition, but Groq selected only the result. On a question about removing device purchases from monthly per capita consumption expenditure (MPCE), the retriever returned a participation statistic and Groq selected nothing. A third retrieval weakness outside the ten-question pilot was interpreting “middle consumption fifth”. The per-question CSVs include the failures. [Groq inputs and selected evidence IDs](../outputs/rag-comparison/groq_pilot_by_question.csv)

**Claim the team can defend.** On this project’s fixed question set, document-linked retrieval improved complete-evidence coverage, especially for questions requiring a number and its definition. The one-question advantage over dense retrieval in the ten-question Groq pilot is preliminary. Independent assessors, new questions and a timed user study would be needed to generalise to other researchers or business decisions.

## Reproduction

The matched baselines use BM25 with k1 = 1.2 and b = 0.75, normalized 384-dimensional MiniLM embeddings and cosine similarity, and reciprocal rank fusion with constant 60. All use the same card title and evidence text. The earlier assistant uses its existing filters and ranking on the common corpus. The linked variant adds document relationships, query routing and hybrid candidate ordering. The pinned model revision and pooling code are in the project. [Model and tokenizer](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2/tree/1110a243fdf4706b3f48f1d95db1a4f5529b4d41) · [Frozen questions and expected IDs](../code/assistant/study/questions.tsv)

From the Phase II folder, run `python3 code/assistant/study/compare.py` for retrieval and add `--groq-pilot` for the citation experiment. Use `--response-cache /tmp/pome-new-responses.json` with a previously unused path for fresh provider calls. The selected model is `openai/gpt-oss-20b` on Groq. Network availability, quotas and provider changes may affect a new run. The saved CSVs reproduce the reported tables without a network connection. [Full numeric summary](../outputs/rag-comparison/comparison.csv)
