# Digital Device Expenditure in India

Phase II of the Principles of Management and Economics project at RV College of Engineering. Using India's Household Consumption Expenditure Survey (HCES) 2022–23, the study examines which households buy mobile phones, computers or tablets, and audio accessories, how much they spend, and how these patterns vary across household spending groups and states.

## Open the website

From the repository root, run `python3 code/assistant/serve.py --open` or double-click `dashboard/Start Evidence Assistant.command` on macOS. The [local website](http://127.0.0.1:18746/) includes the dashboard, spending-gap explorer, brand evidence graph, [AI question box](http://127.0.0.1:18746/assistant), source library and RAG evaluation. The checked-in results are sufficient to start the site.

Use **Market brief** or **Company planner** to compare published Indian shipment shares in Q1 and Q2 2023. Select a vendor to trace the figure to its publication and the corresponding HCES item. **What they buy** shows national brand context alongside each household category. **Who buys** breaks annual spending differences into purchase participation and spending per buyer. The planner keeps its capture assumptions independent of the external national market shares.

The dashboard, gap explorer and graph also open as standalone HTML files in the `dashboard` folder. AI answers and the source library use the local server. Set the server-side `GROQ_API_KEY` for Groq answers. Without a key the assistant retrieves and cites local evidence. The optional dense retrieval setup and matched evaluations are documented in [the research brief](reports/Document%20linked%20RAG%20benchmark.md).

**[Prices & demand](http://127.0.0.1:18746/prices)** pairs selected Indian retail listings with 2022–23 household purchase rates for the corresponding HCES category. Select a product to check its listed INR price and availability. Participating storefronts are checked by variant ID and SKU, and successful checks are reused for ten minutes. Each listing links to the retailer. A saved price retains its original timestamp. Mivi currently has a retailer link only. The offline explorer displays the checked-in snapshot.

Use **Compare spending at this price** to see how many households reported at least that much annual spending across the category. The group table includes the saved product prices as thresholds. If a live price changes to a value between published thresholds, the page shows bounds. The rates are survey-weighted, use nominal survey-year rupees and cover all brands. Consumption fifths are based on adjusted monthly expenditure per person. The [retailer register](data/sources/retail_product_listings.csv) maps examples to brands in the 2023 shipment series. Run `python3 code/11_category_demand.py` with the processed household file to rebuild the group estimates, or `python3 code/assistant/retail_prices.py --snapshot --build` to update the archived price listings.

## Start here

1. **Get the project overview.** Download the [Phase II presentation](presentation/Digital%20Device%20Expenditure%20-%20Phase%20II%20Presentation.pptx) for the research question, methods and findings.
2. **Try the interactive dashboard.** Open the [dashboard file on GitHub](dashboard/Digital%20Device%20Spending%20Dashboard.html), click **Download raw file**, and open the downloaded `.html` file in a browser. You can also download the whole repository using **Code → Download ZIP**. The dashboard runs offline without Python or survey files.
3. **Read the analysis.** See the [IEEE paper draft](paper/Digital%20Device%20Expenditure%20in%20India%20-%20IEEE%20Paper%20Draft.docx) or the [anonymised journal manuscript draft](paper/journal/Manuscript%20%28anonymised%29.docx) for methods, results and limitations.

## What to look for

- **Overview.** The survey includes 261,746 households. An estimated **34.6%** bought at least one device in the study basket during the previous 365 days. Buyers spent **₹4,412** on average.
- **Who buys.** Compare the lowest and highest fifths by monthly spending per person, excluding device spending. Purchase rates were **24.2% and 44.3%**, respectively. Select **Villages** or **Towns & cities** to explore the area breakdown. To see the underlying estimates, set the filter and then click **Table**. Reopen the table after changing a filter to refresh its values.
- **States.** Click **KA** on the tile map. Karnataka's purchase rate was **34.5%** and its buyers spent **₹4,751** on average. The State details card shows the national benchmarks alongside both measures.
- **What drives spending.** Move the slider to see how the model's estimates of purchase probability and spending among buyers change with monthly household consumption per person. The overall elasticity was **1.74**. A 10% difference in consumption corresponds to roughly a 17% difference in expected purchase spending in the model. These are associations from one survey year.

![Survey-weighted device purchase participation by household spending quintile](outputs/figures/fig1_participation_by_quintile.png)

- **[Model comparison](http://127.0.0.1:18746/#compare/validation).** Select the prediction task to compare all eligible models on the same five held-out folds. Logit + Gamma had the lowest buyer-only MAE (₹5,141.76), leading gradient boosting by ₹5.86 per buyer. Boosting had the lowest all-household MAE. Each score retains its original model and population.
- **[Model pipeline](http://127.0.0.1:18746/#scenario/pipeline/process).** Follow survey preparation, the two-part prediction, held-out calibration, a worked Shapley example, a purchase-probability threshold and subgroup errors. The calibration and bias checks use core-model predictions for survey clusters excluded from training. The household and 3D tools use the full-sample coefficients for scenarios.
- To reproduce the model audit from the processed household file and archived benchmark, run `python3 code/10_model_audit.py`, then `python3 code/07_dashboard.py --build`. To refit all comparison models and rebuild from raw data, run `python3 code/run_all.py --with-validation` with scikit-learn available. The audit exports aggregate deciles and group errors to [T15e](outputs/tables/T15e_oof_calibration.csv) and [T15f](outputs/tables/T15f_oof_subgroups.csv).
- **Company planner.** Use the Samsung India planning example to compare states and device categories, and test reach, capture, margin and operating cost against the survey-period market.

## Files and methods

| What you need | Where to find it |
| --- | --- |
| Aggregate result tables and figure files | [Tables](outputs/tables) and [figures](outputs/figures) |
| Data preparation, survey weighting and model code | [Python analysis pipeline](code) |
| Variable definitions | [Household dataset codebook](data/processed/codebook.csv) |
| Check against official survey estimates | [Validation results](outputs/logs/validation.md) and [NSS Report 591](data/sources/HCES%20Report%20591.pdf) |
| Data processing and model diagnostics | [Cleaning log](outputs/logs/cleaning_log.md) and [model summary](outputs/logs/models_summary.md) |

The estimates use official household survey weights. Confidence intervals account for the survey's clustered and stratified design. The two-part model uses logistic regression for the chance of buying and a Gamma regression for spending among buyers. Purchase spending includes new and second-hand purchases. Repair spending is reported separately.

## Reproduce the dashboard or the full analysis

From the repository root, install the Python dependencies and rebuild the dashboard using the included aggregate tables.

```sh
python -m pip install numpy pandas matplotlib
python code/07_dashboard.py --build
```

To rebuild the results from scratch, sign in to the [official MoSPI survey catalogue](https://microdata.gov.in/NADA/index.php/catalog/224/get-microdata) and download the files for levels 01, 02, 03, 11, 13, 14 and 15. Keep the original files or the survey ZIP in `data/raw/`, then run `python code/run_all.py`. The script generates the cleaned household dataset, analysis tables, figures and dashboard. The official raw files and the derived household-level dataset are kept outside this repository.

With the processed household file available, train and compare the expanded candidate set and refresh the dashboard:

```sh
python -m pip install scikit-learn
python code/08_model_comparison.py
python code/10_model_audit.py
python code/07_dashboard.py --build
```

The expanded comparison uses shared survey-cluster folds. Its tables appear after the comparison run completes.

The [brand observations](data/sources/india_brand_shipments_2023.csv) and [source register](data/sources/india_brand_sources.json) give the quarter, tracker and publication for each figure. Rebuild the two offline explorers using `python code/08_spending_gap.py --build` and `python code/assistant/export_graph.py`. After recreating the household file, `python code/09_brand_context.py` adds the national benchmarks and category links.

**Project team** · Rajath V Shanbhogue and Siddhanth K Jain, with faculty guidance from Prof. Nandini B.
