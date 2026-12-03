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

  function modelComparison() {
    const scores = (tables.T15_model_comparison || []).filter(row =>
      row.target === 'expected_spending' && row.metric === 'mae' && Number.isFinite(row.value));
    const error = model => scores.find(row => row.model === model)?.value;
    const baseline = error('intercept_only'), gamma = error('logit_gamma'), boosted = error('gradient_boosted_two_part');
    if (![baseline, gamma, boosted].every(Number.isFinite)) {
      return 'The expanded comparison needs all three held-out scores. The diagnostics below use the available model results.';
    }
    return `Average absolute error per household per year was ${rupees(baseline)} for the constant baseline, ${rupees(gamma)} for Logit + Gamma and ${rupees(boosted)} for gradient boosting. Logit + Gamma cut average error by ${percentage(100 * (1 - gamma / baseline))} against the baseline on the same held-out households.`;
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
      result: (() => {
        const checks = data.brandMarket.retrieval;
        const tally = name => checks.filter(row => row.method === name && row.complete === 1).length;
        const total = checks.filter(row => row.method === 'Brand graph').length;
        return `On ${total} team-written brand questions, the graph found every required source in the first four results for ${tally('Brand graph')}. Dense MiniLM did so for ${tally('Dense MiniLM')}, and keyword retrieval (BM25) for ${tally('BM25')}.`;
      })(),
      publication: 'Lewis and colleagues retrieved Wikipedia passages to support open-domain answers.',
      addition: 'Our graph follows a shipment observation to its publisher and a device category to its HCES row. The three methods above were compared on our project questions. The original RAG paper used different tasks.',
      source: 'rag', table: 'brand_graph_benchmark'
    },
    compare: {
      title: 'Which model predicts annual spending more accurately?',
      result: modelComparison(),
      publication: 'Kurz compared two-part and Tweedie models on health costs. Tweedie had a slightly lower root mean squared error on that dataset.',
      addition: 'We compare model families on the same Indian households using a common error measure. The scenario tools use Logit + Gamma because it exposes purchase probability and spending per buyer. Gradient boosting achieved lower average absolute error here.',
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
      result: 'Select an outcome and inspect two points with the same household size. Change monthly consumption between them. The difference is a model prediction for that profile; the survey average beneath the chart gives a reference in the same units.',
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

  function render(panel, key) {
    const finding = findings[key];
    const header = document.createElement('div');
    header.className = 'page-finding';
    header.append(textElement('h2', finding.title), textElement('p', finding.result));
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
    const rows = finding.table === 'india_brand_shipments_2023' ? shipments :
      finding.table === 'brand_graph_benchmark' ? data.brandMarket.retrieval : tables[finding.table];
    if (rows?.length) {
      const file = textElement('a', 'Download the project evidence (CSV)');
      file.download = finding.table + '.csv';
      file.href = URL.createObjectURL(new Blob([d3.csvFormat(rows)], {type:'text/csv;charset=utf-8'}));
      project.append(file);
    }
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

  window.dashboardFindings = {render, sectorReference};
})();
