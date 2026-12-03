# Where India’s digital device spending gap comes from

**PoME Phase II · Team 16 · Rajath V Shanbhogue and Siddhanth K Jain**

The most persuasive result for the faculty review is that the urban–rural spending gap takes different forms across products. For mobile handsets, urban households that bought spent appreciably more over the year. For computers and related goods, the main difference was how rarely households made a purchase, especially in rural areas. A retailer investigating these markets would ask different questions about phones and computers.

[Open the offline spending gap explorer](../dashboard/Device%20Spending%20Gap%20Explorer.html) · [Open the estimates and confidence intervals](../outputs/tables/T15_spending_gap.csv)

## What the household data show

The table gives the difference in annual acquisition spending between urban and rural India. Each amount is in 2022–23 rupees **per household**, with households making zero purchases included. Spending covers new and second-hand acquisitions over 365 days. The survey records repairs separately. The estimates use MoSPI’s household survey weights. [HCES 2022–23](https://microdata.gov.in/NADA/index.php/catalog/224)

| Device category | Urban minus rural spending per household | Part due to the share buying | Part due to spending per buying household |
|---|---:|---:|---:|
| All three categories | ₹1,042 | ₹387 (37%) | ₹655 (63%) |
| Mobile handsets | ₹754 | ₹185 (25%) | ₹569 (75%) |
| PCs, laptops, tablets, peripherals and software | ₹166 | ₹163 (99%) | ₹2 (1%) |
| Audio and Bluetooth devices | ₹122 | ₹44 (36%) | ₹78 (64%) |

Amounts are rounded separately. Category spending gaps add to the basket gap before rounding. The two component columns are calculated separately for each row. A household buying in multiple categories counts once when calculating basket participation.

**Handsets.** About 12.4% of urban households and 10.8% of rural households bought a handset. Among buyers, mean annual expenditure was ₹14,453 in urban areas and ₹9,552 in rural areas. The difference in buyer spending accounts for ₹569 of the gap, with an approximate 95% confidence interval of ₹491 to ₹648. Annual household outlay can reflect how many handsets were bought and which products were chosen. A handset retailer could examine unit counts and price bands in its own sales records to distinguish these possibilities.

**Computers and related goods.** About 0.68% of urban households and 0.19% of rural households bought from this category. The estimated participation contribution was ₹163 per household (95% interval ₹119 to ₹208). The buyer-spending contribution was ₹2, with an interval from −₹46 to ₹51. A retailer or distributor could test an order-and-collect service in comparable rural outlets and measure incremental completed purchases and fulfilment cost. HCES alone cannot identify whether credit, distance, distribution, existing ownership or product preferences explain low annual purchasing.

**Economic position.** Across all three categories, the top and bottom consumption fifths differed by ₹2,802 per household. The participation component was ₹981 and the buyer-spending component was ₹1,820. The fifths use household-weighted monthly expenditure per person after removing the device basket. These groups measure living standards through consumption. Only eight sampled households in the bottom fifth bought a computer-category item, so the explorer withholds this specific comparison.

## How to defend the finding

Mean household acquisition spending equals the share of households buying multiplied by buyers’ mean annual outlay. To see why the urban and rural means differ, change each factor in turn, calculate the contributions, then reverse the order and average the two calculations. This splits the interaction equally, avoids choosing one group as the reference for both effects and reproduces the observed rupee gap exactly. This established style of symmetric accounting gives the project a transparent economic interpretation. The contribution to the literature is the comparison across devices in India. [Kitagawa, methodological precedent](https://doi.org/10.1080/01621459.1955.10501299)

- **Source check.** For all 261,746 households, the three category acquisition amounts, urban/rural identifier and survey multiplier were matched to the original survey CSVs. The item check scanned 4,500,902 durable-goods records. The group inputs were also matched against the existing Phase II tables T03 and T04.
- **Uncertainty.** The confidence intervals use the project’s stratified, clustered survey design and account jointly for the two estimated components. For computers, participation exceeded the buyer-spending contribution by ₹161 per household (95% interval ₹85 to ₹238). For handsets, buyer spending exceeded participation by ₹384 (₹259 to ₹510).
- **Geographic sensitivity.** The same ordering held after omitting each of the 36 states or union territories in turn. For handsets, the participation contribution ranged from 21.4% to 30.9% of the gap. For computers, it ranged from 87.1% to 108.5%. A share above 100% is possible when the other component offsets part of the gap. These ranges describe sensitivity to geography.
- **Interpretation.** The comparisons describe household groups as observed in 2022–23. The existing regression asks a different question about households with similar measured characteristics. The estimates cannot establish the causal effect of location, current brand sales, or the return on a proposed retail investment.

## Why the proposed journal fits

The Phase II journal form identifies **IIMS Journal of Management Science**, published by Sage for IIM Shillong. Its stated scope encourages research with implications across management functions. IIM Shillong states that there are no publication charges. The journal uses double-anonymised peer review. [Journal scope](https://journals.sagepub.com/home/ims) · [Institute fee statement](https://www.iimshillong.ac.in/iim-journal-of-management/) · [Sage author guidelines](https://journals.sagepub.com/author-instructions/IMS)

| Paper published in IIMS Journal of Management Science | What the authors examined | How it informs this project |
|---|---|---|
| Thakur and Hundal, *Psychographics of Rural-Urban Purchase Behaviour towards Consumer Durables in Punjab* (2012) | Compared reported buying influences among 299 rural and 297 urban respondents in Punjab. The groups differed on several factors, including the importance of reference groups. | Geography and durable-goods marketing are established topics for this journal. The present paper measures reported rupee outlays across India and cannot establish buyers’ motives. [Full paper](https://journal.iimshillong.ac.in/doi/pdf/10.5958/ims.2012.3.1.22.pdf) |
| Chakravarty and Sarma, *Empirical Evidence on Extent of Influence of Non-advertising Sources on Purchase of Durable Goods* (2021 issue) | Used two-way ANOVA on a convenience sample of 329 respondents. Their findings differed between cars and mobile phones. | Their product-specific comparison is a reason to show the handset and computer estimates separately. Our outcome is annual household expenditure. [Journal abstract](https://journal.iimshillong.ac.in/pages/table-of-contents/abstract/?id=292&title=Empirical+Evidence+on+Extent+of+Influence+of+Non-advertising+Sources+on+Purchase+of+Durable+Goods) |
| Jyoti and Mor, *Understanding Regional Variations in Electric Vehicle Adoption in India* (2026) | Analysed 29 states and union territories using robust regression. Population density was positively associated with EV adoption across specifications. | The journal publishes geographic analyses that connect data to a realistic decision. Our household data allow a finer distinction between the reach of purchases and buyer expenditure. [Full paper](https://journals.sagepub.com/doi/full/10.1177/0976030X261487053) |
| Murugesan, *Sentiment Analysis of Celebrity-endorsed Advertisements* (2023) | Analysed consumer reactions to four advertisements using sentimentr. Brand-congruent and frequently appearing endorsers received higher sentiment scores in the study. | A language tool serves a defined marketing decision. In this project, the decision is which part of a spending gap deserves investigation. [Full paper](https://journals.sagepub.com/doi/full/10.1177/0976030X231163380) |
| Rathee and Kumari, *Impact of Virtual Try-On Technology on Customer’s Mental Imagery During COVID-19* (2022) | Studied 142 online customers in Delhi NCR and measured three aspects of product imagery. | The authors evaluate a retail technology through an observable user outcome. A comparable test for this assistant would measure how well a reader identifies the contributing spending margin and cites its source. [Full paper](https://doi.org/10.1177/0976030X211051095) |

**Closest Indian benchmark outside the journal.** Ravi and Penumarty’s 2025 EAC-PM working paper compares 2011–12 and 2023–24 durable spending and ownership, including mobile handsets and laptops/PCs. Geographic differences in Indian device ownership are already documented. The present analysis adds to that work by quantifying how much of the annual purchase-spending gap comes from participation and buyer outlay, comparing the split across products and testing its geographic sensitivity. [EAC-PM working paper](https://eacpm.gov.in/reports/changes-in-durable-goods-ownership-in-india/)

## A live evidence assistant for the viva

Open the Mac launcher in the dashboard folder. The evidence assistant retrieves project table rows and selected published-paper summaries, then uses Groq to select supporting statements from up to three retrieved sources. Each numerical answer exposes the underlying fields, table and row. A separate percentage checker compares a proposed figure to the unrounded estimate. These functions allow a reviewer to challenge both the economic interpretation and its source. [Open the running assistant](http://127.0.0.1:18746/) · [Mac launcher](../dashboard/Start%20Evidence%20Assistant.command)

| Ask during the demonstration | What to inspect |
|---|---|
| How do the urban–rural spending gaps differ for phones and computers? | Handset spending per buyer accounts for 75.5% of its gap. Computer purchase participation accounts for 98.6% of its gap. Open the two T15 rows and distinguish those denominators. |
| Is 90% of the handset gap due to spending per buyer? | Select **Check a percentage**. Dividing the buyer-spending contribution by the total handset gap gives 75.48%. The checker flags the discrepancy. |
| Which computer distribution pilot fits this finding? | The tool pairs the computer result with a proposed order-and-collect trial. A distributor would need order completions and fulfilment costs to evaluate the intervention. |
| Which brand sold the most laptops in Karnataka? | The assistant explains the survey’s brand limitation. HCES identifies product categories. |

**What was tested.** A reproducible, developer-authored set includes 22 source-retrieval questions, nine questions outside the indexed evidence and seven percentage claims. All 38 produced the expected result. This measures performance on specified cases and provides a regression check. User accuracy and time savings remain unmeasured. [Evaluation questions and outcomes](../outputs/tables/Assistant_evaluation.csv)

**Research extension before submission.** Ask readers unfamiliar with the tool to solve matched questions with the dashboard alone and with the assistant. Alternate which interface they use first and use different, comparable questions in the two conditions. Score the numerical answer, correct source row and appropriate refusal of an unsupported claim. Record completion time and report errors as well as correct answers. This would test whether the AI helps people interpret the research. The proposed second-wave HCES replication below tests whether the economic finding holds.

The document-linked update connects a statistical row to the survey questionnaire or the project manuscript passage that explains it. The local interface shows the row, original file and linked page or paragraph. A matched comparison on 28 answerable questions retrieved all required sources for 25 questions, versus 16 for dense search alone. Groq selected the exact citation set for 8 of 10 pilot questions. [Benchmark and methods](Document%20linked%20RAG%20benchmark.md) · [Source document viewer](http://127.0.0.1:18746/library)


## What to show in the review

1. **Data analysis and results.** Open the explorer on “Urban and rural households”. Select mobile handsets, then computers. Explain the difference between spending per household and spending per buyer. Show the interval for the computer buyer-spending component.
2. **Discussion and managerial implications.** Connect the handset result to a product-mix investigation and the computer result to a distribution pilot. Explain what additional company data would identify a useful intervention. Each team member should be able to explain both decisions.
3. **Annexures and journal identification.** Show the trace from MoSPI’s item codes to the inputs and result table. Keep the prescribed section order. The rubric assigns 12/50 marks to analytical tools, 8/50 to interpretation and 10/50 to data authenticity. Phase II requires identifying a venue and securing guide approval. The schedule still lists Team 16 under the previous phishing topic, so bring the guide’s topic-change approval or have the electronics title confirmed.

**Best addition before submission.** Before inspecting HCES 2023–24, record the expectation that handset gaps will be larger on the buyer-spending margin and computer gaps on the participation margin. Check item definitions, the 365-day window, the treatment of second-hand purchases and sampling weights, then repeat the analysis for that survey round. Publish the confidence interval for the difference between the two components in each category, even if the ordering changes. Compare within-wave shares first and use a documented price adjustment for comparisons of absolute rupee gaps across years. This second-wave check remains proposed. [Official 2023–24 data dictionary](https://microdata.gov.in/NADA/index.php/catalog/237/data-dictionary)
