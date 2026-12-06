/* Evidence for the core spending model. All diagnostic estimates use held-out households. */
(() => {
  'use strict';
  const tables = window.DASHBOARD_DATA.tables;
  const stages = {
    process: 'Process', model: 'Model', calibration: 'Calibration',
    shapley: 'Shapley explanation', recourse: 'Recourse scenario', bias: 'Subgroup bias'
  };
  const fmt = (n, d = 0) => n.toLocaleString('en-IN', { minimumFractionDigits: d, maximumFractionDigits: d });
  const money = n => '₹' + fmt(n);
  const rate = n => fmt(100 * n, 1) + '%';
  const signed = (n, unit) => (n > 0 ? '+' : n < 0 ? '−' : '') + (unit === '₹' ? '₹' + fmt(Math.abs(n), 2) : fmt(Math.abs(n), 2) + ' pp');

  function el(tag, text, cls) {
    const element = document.createElement(tag);
    if (text !== undefined) element.textContent = text;
    if (cls) element.className = cls;
    return element;
  }
  function choose(label, entries, callback) {
    const field = el('label', undefined, 'digital-field');
    const select = el('select');
    entries.forEach(([value, name]) => select.add(new Option(name, value)));
    select.addEventListener('change', () => callback(select.value));
    field.append(el('span', label), select);
    return { field, select };
  }
  function button(label, handler) {
    const b = el('button', label, 'btn');
    b.type = 'button';
    b.addEventListener('click', handler);
    return b;
  }
  function tableDisclosure(label, columns, rows) {
    const details = el('details', undefined, 'audit-disclosure');
    const scroll = el('div', undefined, 'digital-scroll');
    const table = el('table', undefined, 'data digital-table');
    const header = table.createTHead().insertRow();
    columns.forEach(name => { const th = el('th', name); th.scope = 'col'; header.append(th); });
    const body = table.createTBody();
    rows.forEach(values => {
      const row = body.insertRow();
      values.forEach((value, i) => {
        const cell = el(i ? 'td' : 'th', value);
        if (!i) cell.scope = 'row';
        row.append(cell);
      });
    });
    scroll.append(table);
    details.append(el('summary', label), scroll);
    return details;
  }
  function reliabilityPlot(rows) {
    const figure = el('figure', undefined, 'audit-plot');
    const svg = d3.select(figure).append('svg').attr('viewBox', '0 0 470 182').attr('role', 'img')
      .attr('aria-label', 'Predicted and observed purchase rates by risk decile. Exact values are available in the table below.');
    const x = d3.scaleLinear().domain([1, 10]).range([48, 445]);
    const top = Math.ceil(10 * d3.max(rows, r => Math.max(r.predicted_rate, r.observed_rate))) / 10;
    const y = d3.scaleLinear().domain([0, top]).range([145, 16]);
    const axis = (a, b, c, d) => svg.append('line').attr('x1', a).attr('y1', b).attr('x2', c).attr('y2', d).attr('stroke', 'var(--grid)');
    const label = (s, a, b, anchor) => svg.append('text').text(s).attr('x', a).attr('y', b).attr('text-anchor', anchor);
    y.ticks(4).forEach(v => { axis(48, y(v), 445, y(v)); label(fmt(v * 100) + '%', 40, y(v) + 4, 'end'); });
    rows.forEach(r => label(r.decile, x(r.decile), 163, 'middle'));
    [[ 'predicted_rate', 'var(--s1)', true ], [ 'observed_rate', 'var(--s2)', false ]].forEach(([key, color, dashed]) => {
      svg.append('path').attr('d', d3.line().x(r => x(r.decile)).y(r => y(r[key]))(rows))
        .attr('fill', 'none').attr('stroke', color).attr('stroke-width', 2.3).attr('stroke-dasharray', dashed ? '5 4' : null);
      svg.selectAll(null).data(rows).enter().append(dashed ? 'rect' : 'circle')
        .each(function(r) {
          const point = d3.select(this).attr('fill', dashed ? 'var(--surface)' : color).attr('stroke', color);
          if (dashed) point.attr('x', x(r.decile) - 3).attr('y', y(r[key]) - 3).attr('width', 6).attr('height', 6);
          else point.attr('cx', x(r.decile)).attr('cy', y(r[key])).attr('r', 2.7);
        });
    });
    figure.prepend(el('figcaption', 'Purchase rate by predicted risk decile · 1 is lowest'));
    const legend = el('div', undefined, 'audit-legend');
    legend.append(el('span', '□ Predicted', 'predicted'), el('span', '● Observed', 'observed'));
    figure.append(legend);
    return figure;
  }
  function calibration(body) {
    const rows = [...(tables.T15e_oof_calibration || [])].sort((a,b) => a.decile - b.decile);
    if (!rows.length) { body.append(el('p', 'Held-out calibration estimates are unavailable in this build.')); return; }
    const worst = rows.reduce((a,b) => Math.abs(a.gap_pp) > Math.abs(b.gap_pp) ? a : b);
    const error = d3.sum(rows, r => r.weight_share * Math.abs(r.gap_pp));
    body.append(el('h4', 'Do predicted purchase rates match observed buying?'),
      el('p', 'Each group contains about a tenth of the survey weight, ordered by held-out purchase probability. A well-calibrated model gives rates close to the observed shares.'),
      reliabilityPlot(rows),
      el('p', 'The weighted average absolute gap is ' + fmt(error, 2) + ' percentage points. The largest gap is in decile ' + worst.decile + ', with ' + rate(worst.predicted_rate) + ' predicted and ' + rate(worst.observed_rate) + ' observed.'),
      tableDisclosure('Inspect all ten deciles', ['Risk decile', 'Households', 'Predicted', 'Observed', 'Predicted − observed'],
        rows.map(r => [r.decile, fmt(r.n_households), rate(r.predicted_rate), rate(r.observed_rate), signed(r.gap_pp, 'pp')])),
      el('p', 'Source · T15e held-out calibration. This check evaluates the original probabilities. No recalibration was fitted.', 'digital-note'),
      window.dashboardFindings.sourceDownload('T15e_oof_calibration', 'Download calibration data (CSV)'));
  }
  function bias(body) {
    const rows = tables.T15f_oof_subgroups || [];
    if (!rows.length) { body.append(el('p', 'Held-out subgroup estimates are unavailable in this build.')); return; }
    const dimensions = [['sector','Rural and urban'], ['quintile','Consumption fifth'], ['head_sex','Sex of household head'], ['state','State or union territory']];
    const form = el('div', undefined, 'audit-filters');
    const result = el('div');
    const groupBy = choose('Compare groups', dimensions, draw);
    const metric = choose('Measure', [['gap_pp','Purchase-rate error'],['spend_bias','Annual spending error']], draw);
    const stateRows = rows.filter(r => r.dimension === 'state').sort((a,b) => a.group.localeCompare(b.group));
    const place = choose('State or union territory', stateRows.map(r => [r.group,r.group]), draw);
    function draw() {
      const state = groupBy.select.value === 'state';
      place.field.hidden = !state;
      const field = metric.select.value, rupees = field === 'spend_bias';
      const unit = rupees ? '₹' : 'pp';
      const subset = rows.filter(r => r.dimension === groupBy.select.value);
      const shown = state ? subset.filter(r => r.group === place.select.value) : subset;
      const national = rows.find(r => r.dimension === 'all');
      const plotted = national ? [...shown, national] : shown;
      const limit = d3.max([...subset, ...(national ? [national] : [])], r => Math.abs(r[field])) || 1;
      const plot = el('div', undefined, 'audit-bars');
      plotted.forEach(r => {
        const row = el('div', undefined, 'audit-bar-row');
        const track = el('div', undefined, 'audit-track');
        track.setAttribute('aria-hidden', 'true');
        const bar = el('i', undefined, r[field] >= 0 ? 'over' : 'under');
        bar.style.width = (50 * Math.abs(r[field]) / limit) + '%';
        track.append(bar);
        row.append(el('span', r.group), track, el('strong', signed(r[field], unit)));
        plot.append(row);
      });
      const pred = rupees ? 'predicted_spend' : 'predicted_rate', obs = rupees ? 'observed_spend' : 'observed_rate';
      const format = rupees ? n => '₹' + fmt(n, 2) : rate;
      result.replaceChildren(el('p', rupees ? 'Mean predicted minus observed annual spending per household. Positive values mean the model overestimates spending.' :
        'Predicted minus observed purchase rate, in percentage points. Positive values mean the model overestimates participation.'), plot,
        tableDisclosure('Inspect group estimates and sample sizes', ['Group', 'Households', 'Survey clusters', 'Predicted', 'Observed', 'Difference'],
          plotted.map(r => [r.group, fmt(r.n_households), fmt(r.n_psus), format(r[pred]), format(r[obs]), signed(r[field], unit)])));
    }
    form.append(groupBy.field, metric.field, place.field);
    body.append(el('h4', 'Does the model systematically overestimate or underestimate a group?'), form, result,
      el('p', 'Source · T15f held-out subgroup estimates. National averages can hide errors of opposite signs. Small groups can have unstable estimates. These differences alone cannot establish discrimination.', 'digital-note'),
      window.dashboardFindings.sourceDownload('T15f_oof_subgroups', 'Download subgroup estimates (CSV)'));
    draw();
  }
  window.createModelPipeline = function(openScenarioTool) {
    const card = el('section', undefined, 'digital-card model-pipeline');
    const body = el('div', undefined, 'audit-stage');
    const picker = choose('Pipeline stage', Object.entries(stages), render);
    picker.select.id = 'model-pipeline-stage';
    function render(key) {
      body.replaceChildren();
      if (key === 'calibration') calibration(body);
      if (key === 'bias') bias(body);
      if (key === 'process') {
        const folds = tables.T15c_fold_provenance || [];
        body.append(el('h4','Which households enter the test?'),
          el('p','Join the survey questionnaires by household. Add new and second-hand purchases for items 623, 622 and 035 over 365 days. Exclude repairs and remove device acquisition from monthly consumption per person before using it as a predictor.'));
        if (folds.length) body.append(el('p', fmt(d3.sum(folds, r => r.test_households)) + ' eligible households were tested once each. Every village or urban sampling block stayed in one fold. Training households supplied the model coefficients and the centring values.'),
          tableDisclosure('Inspect the held-out folds', ['Fold','Test households','Test buyers','Test clusters','Clusters also in training'],
            folds.map(r=>[r.fold,fmt(r.test_households),fmt(r.test_buyers),fmt(r.test_psus),fmt(r.overlapping_psus)])),
          el('p','Source · T15c fold provenance. Survey weights account for how many households each sampled household represents.', 'digital-note'),
          window.dashboardFindings.sourceDownload('T15c_fold_provenance', 'Download fold details (CSV)'));
      }
      if (key === 'model') {
        body.append(el('h4','How much will a household spend on the device basket?'),
          el('p','Logit estimates the probability of any purchase. Gamma estimates annual rupees among buyers. Multiplying them gives expected annual rupees per household, including households that spend zero.'),
          el('p','Use buyer-only mean absolute error to judge the size of a purchase. Use all-household error to judge a forecast across a whole market. The ranking changes with the business question.'),
          button('Compare held-out model scores', () => window.openModelComparison()));
      }
      if (key === 'shapley') body.append(el('h4','Which inputs explain the change for this household?'),
        el('p','Start with the reference household and change one or more inputs. The Shapley calculation averages each input’s contribution over every order of changes. The signed contributions add up to the difference between the two predictions.'),
        el('p','Use the current profile or try the worked example with monthly consumption per person rising from ₹4,500 to ₹6,000 and household size rising from four to five.'),
        button('Explain my profile', () => openScenarioTool('shapley')), button('Try the two-input example', () => openScenarioTool('example')));
      if (key === 'recourse') body.append(el('h4','Which profiles reach a chosen purchase probability?'),
        el('p','Set a probability target for the current profile. The search varies adjusted monthly consumption per person within the survey’s central range and holds all other inputs fixed. A retailer can use the result to define a segment for a pilot.'),
        el('p','Changing a value in the model gives a hypothetical threshold. Estimating the effect of a discount or credit offer would require a separate study.'),
        button('Try a probability target', () => openScenarioTool('recourse')));
    }
    card.append(el('h3','Model pipeline'), el('p','Follow the household survey from reported purchases to predictions and checks. Validation covers the core Logit + Gamma specification.', 'digital-note'),
      picker.field, body);
    render('process');
    return card;
  };
})();
