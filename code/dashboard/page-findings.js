/* Presentation notes draw their figures from the same rows as the charts. */
(() => {
  'use strict';
  const data = window.DASHBOARD_DATA;
  const tables = data.tables;
  const shipments = data.brandMarket.observations;
  const format = (value, digits = 0) => Number(value).toLocaleString('en-IN', {
    minimumFractionDigits: digits, maximumFractionDigits: digits
  });
  const rupees = value => '₹' + format(value);
  const percentage = (value, digits = 1) => format(value, digits) + '%';
  const gap = category => tables.T15_spending_gap.find(row => row.category === category && row.pair === 'sector');
  const portion = (row, key) => percentage(100 * row[key] / row.gap);
  const phone = gap('mobile'), pc = gap('computer'), basket = gap('basket');
  const samsung = shipments.find(r => r.brand === 'Samsung' && r.hces_category === 'mobile' && r.quarter === '2023Q2');
  const samsungQ1 = shipments.find(r => r.brand === 'Samsung' && r.hces_category === 'mobile' && r.quarter === '2023Q1');
  const elasticity = tables.T09_two_part_effects.find(r => r.effect === 'MPCE elasticity of E(A) - overall');
  const refs = {
    durables: ['Ravi & Penumarty · EAC-PM, 2025', 'https://eacpm.gov.in/wp-content/uploads/2025/11/Final_Durables-Consumption-Paper.pdf'],
    pawde: ['Pawde · NIBM, 2025, Table 1', data.research.studies.find(s => s.project === 'mobile_participation').url],
    brown: ['Brown et al. · Journal of Money, Credit and Banking, Table 3', 'https://doi.org/10.1111/jmcb.13063'],
    kurz: ['Kurz · BMC Medical Research Methodology, 2017', 'https://doi.org/10.1186/s12874-017-0445-y'],
    mpce: ['Bhardwaj · IAOS conference abstract, 2026', data.research.benchmarks.find(s => s.study.startsWith('Bhardwaj')).url],
    shipments: ['Counterpoint Research · Indian smartphone shipments', data.brandMarket.sources[samsung.source_id].url],
    earbuds: ['Counterpoint Research · Q1 2023 earbud tracker', data.brandMarket.sources['cp-tws-q1'].url],
    rag: ['Lewis et al. · NeurIPS, 2020', 'https://arxiv.org/abs/2005.11401']
  };

  function spendingRanking(target, metric) {
    const rows = (tables.T15_model_comparison || []).filter(row =>
      row.target === target && row.metric === metric && Number.isFinite(row.value)
    ).sort((a, b) => a.value - b.value);
    const selected = rows.find(row => row.model === 'logit_gamma');
    const rivals = rows.filter(row => row.model !== 'logit_gamma');
    return {rows, selected, rivals, wins: rivals.filter(row => selected && row.value > selected.value).length};
  }

  const buyerMae = spendingRanking('positive_spending', 'mae');
  const householdMae = spendingRanking('expected_spending', 'mae');
  const householdRmse = spendingRanking('expected_spending', 'rmse');
  const labels = new Map((tables.T15d_model_specs || []).map(row => [row.model, row.label]));
  labels.set('gradient_boosted_two_part', 'Two-part gradient boosting');
  const modelName = row => labels.get(row.model) || row.model.replaceAll('_', ' ');

  function modelComparison() {
    const baseline = householdMae.rows.find(row => row.model === 'intercept_only');
    if (!(buyerMae.selected && householdMae.selected && baseline)) {
      return 'Open the validation tables to see which outcomes have recorded scores.';
    }
    const rank = 1 + buyerMae.rows.filter(row => row.value < buyerMae.selected.value).length;
    return `For spending among buyers, Logit + Gamma ranked ${rank} of ${buyerMae.rows.length} on mean absolute error (${rupees(buyerMae.selected.value)} per buyer per year). Across all households its error was ${rupees(householdMae.selected.value)}, ${percentage(100 * (1 - householdMae.selected.value / baseline.value))} lower than the constant baseline. ${modelName(householdMae.rows[0])} had the lowest all-household error at ${rupees(householdMae.rows[0].value)}.`;
  }

  const findings = {
    overview: {
      title: 'Why do urban households spend more on devices?',
      result: `The urban–rural gap was ${rupees(basket.gap)} per household over one year. Spending per buyer accounted for ${rupees(basket.outlay)} of it. Differences in how many households bought accounted for ${rupees(basket.participation)}.`,
      publication: 'Ravi and Penumarty document changes in durable ownership and expenditure between 2011–12 and 2023–24.',
      addition: 'We explain the 2022–23 gap for three device categories. The split tells a retailer whether to investigate purchase reach or budgets among existing buyers.',
      source: 'durables', table: 'T15_spending_gap'
    },
    eda: {
      title: 'What do we know about the brand data?',
      result: `Of ${shipments.length} national vendor observations, ${shipments.filter(r => r.shipment_share_pct !== '').length} give a shipment share. The Q1 earbud tracker gives boAt’s rank only. Its percentage stays missing in every chart.`,
      publication: 'Counterpoint’s Q1 earbud overview identifies boAt as the leader and reports a share for Boult Audio.',
      addition: 'We keep ranks and shares in separate fields. Each vendor is counted once per market and quarter, even when the national figures appear on many household records.',
      source: 'earbuds', table: 'india_brand_shipments_2023'
    },
    who: {
      title: 'How many rural and urban households bought a handset?',
      result: `Across all purchase channels, ${percentage(100 * phone.g0_p, 2)} of rural households and ${percentage(100 * phone.g1_p, 2)} of urban households bought a handset in the previous year.`,
      publication: 'For the same wave, Pawde reports online handset purchase or payment for 1.00% of rural households and 3.79% of urban households.',
      addition: `For a retailer serving several channels, we also show mean annual spending among buyers, ${rupees(phone.g0_m)} in rural areas and ${rupees(phone.g1_m)} in urban areas. The channel definitions differ, so the percentages should not be subtracted to estimate offline buying.`,
      source: 'pawde', table: 'T15_spending_gap'
    },
    what: {
      title: 'Phones and computers have different spending gaps',
      result: `For handsets, spending per buyer accounted for ${portion(phone, 'outlay')} of the urban–rural gap. For computers and related goods, the share of households buying accounted for ${portion(pc, 'participation')} of the gap.`,
      publication: 'Ravi and Penumarty show that mobile ownership became widespread while laptop and PC ownership remained much less common.',
      addition: 'Ownership tells us what households already have. Our annual purchase figures identify which part of spending differs by product. The vendor links show the national shipment leaders for the overlapping markets.',
      source: 'durables', table: 'T15_spending_gap'
    },
    states: {
      title: 'Does the computer result depend on one state?',
      result: `We left out one state or union territory at a time. Across ${pc.omissions_valid} valid checks, differences in the share buying accounted for ${percentage(100 * pc.omission_part_share_min, 0)} to ${percentage(100 * pc.omission_part_share_max, 0)} of the remaining urban–rural computer spending gap.`,
      publication: 'Ravi and Penumarty compare ownership by state and rural or urban residence across two survey years.',
      addition: 'Our check tests the geographic sensitivity of a national finding. A contribution above 100% means that spending per buyer offset part of the purchase-rate gap. This range describes the omission checks, not a confidence interval.',
      source: 'durables', table: 'T15_spending_gap'
    },
    model: {
      title: 'Does spending rise because more people buy, or because buyers spend more?',
      result: `A 1% difference in monthly consumption per person was associated with about ${percentage(elasticity.est, 2)} higher expected device spending. The chart splits that association into purchase probability and spending among buyers.`,
      publication: 'Brown and colleagues examine both electronics purchases and amounts spent using British household panel data.',
      addition: `We apply that distinction to Indian households and check it against an observed rupee gap. For handsets, the buyer-spending component was ${rupees(phone.outlay)} per household per year. The model measures an association in one survey wave.`,
      source: 'brown', table: 'T09_two_part_effects'
    },
    brief: {
      title: 'What does a brand’s shipment share tell a retailer?',
      result: `Samsung accounted for ${samsungQ1.shipment_share_pct}% of Indian smartphone shipments in Q1 2023 and ${samsung.shipment_share_pct}% in Q2. This describes units shipped nationally. HCES shows how many households bought handsets and how much buyers spent.`,
      publication: 'Counterpoint reports quarterly vendor shares for India’s smartphone market.',
      addition: `For assortment planning, set that national context beside the ${rupees(phone.g1_m)} that an urban handset-buying household spent on average over a year. HCES includes feature phones and can include multiple purchases. The amount is not a handset price.`,
      source: 'shipments', table: 'india_brand_shipments_2023'
    },
    about: {
      title: 'Can a reader trace a claim back to its sources?',
      result: 'For each team-written brand question, we recorded which sources an answer required. A retrieval method gets credit only when its first four results contain every required source.',
      publication: 'Lewis and colleagues retrieved Wikipedia passages to support open-domain answers.',
      addition: 'Our graph follows a shipment observation to its publisher and a device category to its HCES row. The three methods above were compared on our project questions. The original RAG paper used different tasks.',
      source: 'rag', table: 'brand_graph_benchmark'
    },
    compare: {
      title: 'Which model predicts annual spending more accurately?',
      result: modelComparison(),
      publication: 'Kurz compared two-part and Tweedie models on health costs. Tweedie had a slightly lower root mean squared error on that dataset.',
      addition: 'We compare model families on the same Indian households using a common error measure. The scenario tools use Logit + Gamma because it exposes purchase probability and spending per buyer. The held-out results above show how accuracy changes with the spending outcome.',
      source: 'kurz', table: 'T15_model_comparison'
    },
    scenario: {
      title: 'What would a household with this profile be expected to spend?',
      result: 'Choose rural or urban residence and change monthly consumption. Multiply the predicted chance of buying by expected spending among buyers to get annual spending per household. Compare that prediction with the observed sector average below.',
      publication: 'Brown and colleagues estimate the likelihood of buying electronics and the amount spent in British households.',
      addition: 'Our calculator shows both predictions for a chosen Indian profile alongside the HCES sector average. It estimates device-category spending. The survey records no brand for an individual buyer.',
      source: 'brown', table: 'T15_spending_gap'
    },
    surface: {
      title: 'How does predicted spending change as a household’s budget grows?',
      result: 'Select an outcome and inspect two points with the same household size. Change monthly consumption between them. The difference is a model prediction for that profile. The survey average beneath the chart gives a reference in the same units.',
      publication: 'Bhardwaj’s MPCE-Pred estimates monthly consumption across all items and reports validation on a second HCES wave.',
      addition: 'This surface lets a reader trace three outcomes for the device basket separately for the same household profile. The second-wave test in MPCE-Pred is an advantage of that study.',
      source: 'mpce', table: 'T15_spending_gap'
    },
    market: {
      title: 'How much of a state’s device spending could a company reach?',
      result: 'Choose a state, then change distribution reach or capture. The planner starts from observed household spending and shows the sales implied by your assumptions. National brand shares provide a separate reference.',
      publication: `Counterpoint puts Samsung at ${samsung.shipment_share_pct}% of Indian smartphone shipments in Q2 2023. The tracker does not measure Samsung’s share of any state’s household expenditure.`,
      addition: 'The planner lets a company test reach, margin and break-even capture against the selected state’s category spending. Those outputs are scenarios for a pilot, not observed sales.',
      source: 'shipments', table: 'T05_states'
    }
  };

  function textElement(tag, text) {
    const element = document.createElement(tag);
    element.textContent = text;
    return element;
  }

  function evidenceFor(key) {
    const bar = (label, value, display, selected = false) => ({label, value, display, selected});
    const fraction = (label, value, total) =>
      bar(label, total ? value / total : null, format(value) + ' of ' + format(total));
    const ranked = row => bar(modelName(row), row.value, rupees(row.value), row.model === 'logit_gamma');
    switch (key) {
      case 'overview': {
        return {
          title: 'Contributions to the annual urban–rural spending gap',
          bars: [bar('Spend per buyer', basket.outlay, rupees(basket.outlay)),
            bar('Share buying', basket.participation, rupees(basket.participation))],
          table: 'T15_spending_gap', origin: 'HCES gap decomposition',
          note: 'Logit + Gamma estimates the same two quantities for a household profile. Their product gives its expected annual device spending.',
          stage: 'model', action: 'See how Logit + Gamma works'
        };
      }
      case 'eda': {
        const included = tables.T01_sample_flow;
        const sample = included.find(r => r.step.startsWith('Valid adjusted MPCE')).households;
        const model = included.find(r => r.step.startsWith('Complete covariates')).households;
        const buyers = included.find(r => r.step.startsWith('Buyers in model sample')).households;
        return {
          title: 'How many households enter each part of the fit?',
          bars: [bar('Survey analysis', sample, format(sample)), bar('Purchase model', model, format(model)),
            bar('Buyer spending model', buyers, format(buyers))],
          table: 'T01_sample_flow', origin: 'HCES sample flow',
          note: 'The purchase model uses households with complete inputs, including those with zero spending. The Gamma model uses buyers. National brand shares supply market context only.',
          stage: 'process', action: 'Trace the model sample'
        };
      }
      case 'who': {
        const audit = (tables.T15f_oof_subgroups || []).filter(r => r.dimension === 'sector');
        if (audit.length) {
          return {
            title: 'Buying any device in held-out households', maximum: 100,
            bars: audit.flatMap(r => [bar(r.group + ' · observed', 100 * r.observed_rate, percentage(100 * r.observed_rate, 2)),
              bar(r.group + ' · predicted', 100 * r.predicted_rate, percentage(100 * r.predicted_rate, 2), true)]),
            table: 'T15f_oof_subgroups', origin: 'Logit + Gamma sector audit',
            note: 'The handset figures above cover one category. These survey-weighted rates check whether the core model predicts the share buying any of the three devices in each area.',
            stage: 'calibration', action: 'Inspect probability calibration'
          };
        }
        return {
          title: 'Annual handset purchase participation', maximum: 100,
          bars: [bar('Rural', 100 * phone.g0_p, percentage(100 * phone.g0_p, 2)),
            bar('Urban', 100 * phone.g1_p, percentage(100 * phone.g1_p, 2))],
          table: 'T15_spending_gap', origin: 'HCES handset purchases',
          note: 'These are observed rates. Calibration checks how closely predicted probabilities track observed purchases in the full device basket.',
          stage: 'calibration', action: 'Inspect probability calibration'
        };
      }
      case 'what': {
        const products = [['Handsets', phone], ['Computers and tablets', pc], ['Audio devices', gap('audio')]];
        return {
          title: 'Share of each spending gap explained by purchase participation', maximum: 100,
          bars: products.map(([name, r]) => bar(name, 100 * r.participation / r.gap, portion(r, 'participation'))),
          table: 'T15_spending_gap', origin: 'HCES product gap decomposition',
          note: 'A larger share means differences in how many households bought contributed more to the urban–rural rupee gap for that product. Model-comparison scores apply to the combined basket.',
          stage: 'model', action: 'Check the model’s spending target'
        };
      }
      case 'states': {
        const states = (tables.T15f_oof_subgroups || []).filter(r => r.dimension === 'state')
          .sort((a, b) => b.n_households - a.n_households).slice(0, 2);
        if (states.length) {
          return {
            title: 'Prediction error in the two largest state samples',
            bars: states.map(r => bar(r.group, r.spend_mae, rupees(r.spend_mae))),
            table: 'T15f_oof_subgroups', origin: 'Held-out state audit',
            note: 'Each bar is mean absolute error per household per year for the same national Logit + Gamma model. Open the audit for signed errors, sample sizes and other states.',
            stage: 'bias', action: 'Compare errors by subgroup'
          };
        }
        return {
          title: 'Computer gap due to participation after omitting one state or UT',
          bars: [bar('Lowest share', pc.omission_part_share_min, percentage(100 * pc.omission_part_share_min)),
            bar('Highest share', pc.omission_part_share_max, percentage(100 * pc.omission_part_share_max))],
          table: 'T15_spending_gap', origin: 'HCES geographic sensitivity checks',
          note: 'The state map describes observed spending. The error audit asks a separate question about the accuracy of the national model for different groups.',
          stage: 'bias', action: 'Compare errors by subgroup'
        };
      }
      case 'model': {
        const part = id => tables.T09_two_part_effects.find(r => r.effect.endsWith(' - ' + id)).est;
        return {
          title: 'Predicted change associated with 1% higher adjusted consumption',
          bars: [bar('Purchase probability', part('participation'), percentage(part('participation'), 2)),
            bar('Spend per buyer', part('intensity'), percentage(part('intensity'), 2))],
          table: 'T09_two_part_effects', origin: 'Logit + Gamma elasticities',
          note: 'These are percentage changes in each outcome. The two elasticities add to the total spending elasticity. A Shapley explanation answers how selected inputs account for one profile’s difference from a reference.',
          stage: 'shapley', action: 'Explain one household profile'
        };
      }
      case 'brief':
        return {
          title: 'Annual handset spending among buyers',
          bars: [bar('Rural buyers', phone.g0_m, rupees(phone.g0_m)), bar('Urban buyers', phone.g1_m, rupees(phone.g1_m))],
          table: 'T15_spending_gap', origin: 'HCES handset purchases',
          note: 'Use these budgets to discuss assortment alongside shipment shares. The Gamma stage estimates spending for a device-buying household. Brand choice and per-unit prices require different data.',
          stage: 'model', action: 'Check what the spending model estimates'
        };
      case 'about': {
        const retrieval = data.brandMarket.retrieval;
        return {
          title: 'Brand questions with complete sources in the first four results', maximum: 1,
          bars: ['Brand graph', 'Dense MiniLM', 'BM25'].map(name => {
            const runs = retrieval.filter(r => r.method === name);
            return fraction(name, runs.filter(r => r.complete === 1).length, runs.length);
          }),
          table: 'brand_graph_benchmark', origin: 'Project retrieval benchmark',
          note: 'Each retrieval run can be checked against its expected sources. The spending benchmark has its own audit trail showing which survey clusters were held out.',
          stage: 'process', action: 'Trace the spending benchmark'
        };
      }
      case 'compare': {
        const targets = [['Buyer MAE', buyerMae], ['All-household MAE', householdMae], ['All-household RMSE', householdRmse]];
        return {
          title: 'How many alternatives did Logit + Gamma beat?', maximum: 1,
          bars: targets.filter(([, r]) => r.selected && r.rivals.length)
            .map(([name, r]) => fraction(name, r.wins, r.rivals.length)),
          table: 'T15_model_comparison', origin: 'Five held-out folds',
          note: 'Each bar counts rivals with a higher error on that outcome. Tweedie only predicts spending across all households, so it enters the two all-household comparisons.',
          stage: 'model', action: 'Trace the two model stages'
        };
      }
      case 'scenario': {
        return {
          title: 'Buyer spending error for the two closest models',
          bars: buyerMae.rows.slice(0, 2).map(ranked), table: 'T15_model_comparison', origin: 'Held-out buyer MAE',
          note: 'Lower error is better. This benchmark covers the core household model. Choose a purchase-probability threshold to see which household budget reaches it in the fitted model.',
          stage: 'recourse', action: 'Explore a purchase-probability threshold'
        };
      }
      case 'surface': {
        const fit = tables.T09c_engel_curve.filter(r => r.quantity === 'expected_A' && r.sector === 'Rural')
          .sort((a, b) => a.mpce_adj - b.mpce_adj);
        const points = [fit[0], fit[Math.floor(fit.length / 2)], fit.at(-1)].filter(Boolean);
        return {
          title: 'Predicted annual device spend at three rural monthly budgets',
          bars: points.map(r => bar(rupees(r.mpce_adj) + ' per person', r.est, rupees(r.est))),
          table: 'T09c_engel_curve', origin: 'Logit + Gamma consumption curve',
          note: 'Each estimate averages predictions across rural survey profiles at the stated budget. The interactive surface below holds one profile fixed so you can isolate a change in its inputs.',
          stage: 'shapley', action: 'Attribute a profile’s predicted change'
        };
      }
      case 'market': {
        const totals = tables.T06_market_size.filter(r => r.category === 'all' && r.component !== 'Total');
        return {
          title: 'Annual household device expenditure in India',
          bars: totals.map(r => bar(r.component, r.total_rs_crore, rupees(r.total_rs_crore) + ' crore')),
          table: 'T06_market_size', origin: 'HCES national expenditure totals',
          note: 'First- and second-hand purchases form the planner’s acquisition market. Repairs are a separate service opportunity. State sales estimates also depend on your reach and capture assumptions.',
          stage: 'process', action: 'See how spending is defined'
        };
      }
    }
  }

  const csvLinks = new Map();
  function sourceDownload(table, title) {
    if (!csvLinks.has(table)) {
      const rows = table === 'india_brand_shipments_2023' ? shipments :
        table === 'brand_graph_benchmark' ? data.brandMarket.retrieval : tables[table];
      if (!rows?.length) return null;
      csvLinks.set(table, URL.createObjectURL(new Blob([d3.csvFormat(rows)], {type: 'text/csv;charset=utf-8'})));
    }
    const link = textElement('a', title);
    link.href = csvLinks.get(table);
    link.download = table + '.csv';
    return link;
  }

  function evidenceFigure(key) {
    const view = evidenceFor(key);
    const strip = document.createElement('div');
    strip.className = 'finding-evidence';
    const chart = document.createElement('figure');
    chart.append(textElement('figcaption', view.title));
    const bars = view.bars.filter(r => Number.isFinite(r.value) && r.value >= 0);
    const maximum = view.maximum || Math.max(...bars.map(r => r.value), 0);
    for (const row of bars) {
      const line = document.createElement('div');
      line.className = 'finding-bar';
      if (row.selected) line.classList.add('finding-bar-selected');
      const track = document.createElement('span');
      track.className = 'finding-track';
      track.setAttribute('aria-hidden', 'true');
      const fill = document.createElement('span');
      fill.style.width = (maximum ? (100 * row.value / maximum) : 0) + '%';
      track.append(fill);
      line.append(textElement('span', row.label), track, textElement('strong', row.display));
      chart.append(line);
    }
    if (!bars.length) chart.append(textElement('p', 'No comparable held-out scores are available in this build.'));
    const source = sourceDownload(view.table, view.origin + ' (CSV)');
    if (source) chart.append(source);
    const context = document.createElement('div');
    context.className = 'finding-evidence-note';
    const action = textElement('button', view.action);
    action.type = 'button';
    action.dataset.evidenceStage = view.stage;
    context.append(textElement('p', view.note), action);
    strip.append(chart, context);
    return strip;
  }

  function render(panel, key) {
    const finding = findings[key];
    const header = document.createElement('div');
    header.className = 'page-finding';
    header.append(textElement('h2', finding.title), textElement('p', finding.result), evidenceFigure(key));
    const comparison = document.createElement('details');
    comparison.className = 'finding-comparison';
    comparison.append(textElement('summary', 'Compare with published research'));
    const pair = document.createElement('div');
    pair.className = 'finding-pair';
    const reference = refs[finding.source];
    const published = document.createElement('div');
    const article = textElement('a', reference[0]);
    article.href = reference[1]; article.target = '_blank'; article.rel = 'noopener';
    published.append(textElement('h3', 'Published research'), textElement('p', finding.publication), article);
    const project = document.createElement('div');
    project.append(textElement('h3', 'What our study adds'), textElement('p', finding.addition));
    const file = sourceDownload(finding.table, 'Download the project evidence (CSV)');
    if (file) project.append(file);
    pair.append(published, project); comparison.append(pair); header.append(comparison);
    panel.append(header);
  }

  function sectorReference(sector, outcome) {
    const rural = sector === 'Rural';
    const rate = rural ? basket.g0_p : basket.g1_p;
    const spend = rural ? basket.g0_m : basket.g1_m;
    if (outcome === 'p') return `HCES reference · ${percentage(100 * rate)} of ${sector.toLowerCase()} households bought a device in the previous year.`;
    if (outcome === 'mu') return `HCES reference · ${sector.toLowerCase()} buyers spent ${rupees(spend)} on average over the previous year.`;
    return `HCES reference · annual device spending averaged ${rupees(rate * spend)} across all ${sector.toLowerCase()} households, including households with no purchases.`;
  }

  window.dashboardFindings = {render, sectorReference, sourceDownload};
})();
