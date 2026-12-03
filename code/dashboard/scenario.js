/* Household scenario, model explanations and the response surface. */
(function () {
  'use strict';

  const data = window.DASHBOARD_DATA;
  const tables = data.tables;
  const coefficients = {
    Core: [tables.T07_logit, tables.T08_gamma].map(table => Object.fromEntries(table.filter(r => r.model === 'Core').map(r => [r.term, r.coef]))),
    Extended: [tables.T07_logit, tables.T08_gamma].map(table => Object.fromEntries(table.filter(r => r.model === 'Extended').map(r => [r.term, r.coef])))
  };
  const years = new Intl.NumberFormat('en-IN', {maximumFractionDigits: 0});
  const money = n => Number.isFinite(n) ? '₹' + years.format(n) : '—';
  const number = n => Number.isFinite(n) ? years.format(n) : '—';
  const pct = n => Number.isFinite(n) ? (n * 100).toFixed(1) + '%' : '—';
  const points = (n, digits = 1) => (n < 0 ? '−' : n > 0 ? '+' : '') + Math.abs(n).toFixed(digits);
  const keys = [['p', 'Purchase probability', pct], ['mu', 'Spend per buying household', money], ['ea', 'Spend per household', money]];
  const curve = tables.T09c_engel_curve;
  const minCurve = curve[0].mpce_adj;
  const maxCurve = Math.max(...curve.map(r => r.mpce_adj));
  const feature = [
    ['mpce', 'Adjusted monthly consumption per person'],
    ['size', 'Household size'],
    ['sector', 'Area'],
    ['state', 'State or Union Territory', 'State: '],
    ['age', 'Household head age', 'head_age_grp: '],
    ['sex', 'Household head sex'],
    ['education', 'Household head education', 'head_edu_grp: '],
    ['work', 'Household type', 'hh_type_grp: '],
    ['social', 'Social group', 'social_grp: '],
    ['internet', 'Internet-use ratio'],
    ['youth', 'Members aged 15–29']
  ];
  const reference = Object.freeze({
    mpce: 4500, size: 4, sector: 'Rural', state: 'Uttar Pradesh', age: '35-49',
    sex: 'Male', education: 'Not literate', work: 'Self-employed', social: 'Others',
    internet: 0, youth: 0, model: 'Core'
  });
  let selected = { ...reference };
  const categoryRefs = { age: '35-49', education: 'Not literate', work: 'Self-employed', social: 'Others' };

  function node(tag, attrs = {}, ...children) {
    const element = document.createElement(tag);
    for (const [key, value] of Object.entries(attrs)) {
      if (key === 'class') element.className = value;
      else if (key === 'text') element.textContent = value;
      else element.setAttribute(key, value);
    }
    element.append(...children);
    return element;
  }

  function text(tag, value, className) {
    return node(tag, { text: value, ...(className ? { class: className } : {}) });
  }

  function intro(panel, key) {
    panel.classList.add('digital-lab');
    window.dashboardFindings.render(panel, key);
  }

  function section(title, description) {
    return node('section', { class: 'digital-card' }, text('h3', title),
      ...(description ? [text('p', description, 'digital-note')] : []));
  }

  function button(label, handler) {
    const el = node('button', { type: 'button', class: 'btn', text: label });
    el.addEventListener('click', handler);
    return el;
  }

  function input(label, values, initial, attrs = {}) {
    let control;
    if (values) {
      control = node('select', attrs);
      for (const option of values) {
        const [value, name] = Array.isArray(option) ? option : [option, option];
        control.append(node('option', { value, text: name }));
      }
    } else {
      control = node('input', attrs);
    }
    control.value = initial;
    return { label: node('label', { class: 'digital-field' }, text('span', label), control), control };
  }

  function tiles(box, items) {
    box.replaceChildren(...items.map(([label, value, detail]) => node('div', { class: 'digital-kpi' },
      text('span', label), text('strong', value), ...(detail ? [text('small', detail)] : []))));
  }

  function table(columns, rows) {
    return node('div', { class: 'digital-scroll' }, node('table', { class: 'data digital-table' },
      node('thead', {}, node('tr', {}, ...columns.map(c => node('th', {scope: 'col', text: c})))),
      node('tbody', {}, ...rows.map(row => node('tr', {}, ...row.map((c, i) =>
        node(i ? 'td' : 'th', { ...(i ? {} : {scope: 'row'}), text: c })))))));
  }

  function addSubtabs(panel, prefix, entries) {
    const nav = node('div', { class: 'digital-subtabs', role: 'tablist', 'aria-label': 'Scenario views' });
    const host = node('div');
    const tabs = entries.map(([label, el], index) => {
      el.id = prefix + '-view-' + index;
      el.setAttribute('role', 'tabpanel');
      el.setAttribute('aria-labelledby', prefix + '-tab-' + index);
      el.tabIndex = 0;
      const tab = node('button', { type: 'button', role: 'tab', text: label, id: prefix + '-tab-' + index, 'aria-controls': el.id });
      host.append(el);
      nav.append(tab);
      return tab;
    });
    function pick(index, focus) {
      tabs.forEach((tab, i) => {
        tab.setAttribute('aria-selected', i === index);
        tab.tabIndex = i === index ? 0 : -1;
        entries[i][1].hidden = i !== index;
      });
      if (focus) tabs[index].focus();
    }
    tabs.forEach((tab, i) => {
      tab.addEventListener('click', () => pick(i, false));
      tab.addEventListener('keydown', event => {
        const next = { ArrowLeft: (i - 1 + tabs.length) % tabs.length, ArrowRight: (i + 1) % tabs.length, Home: 0, End: tabs.length - 1 }[event.key];
        if (next !== undefined) {
          event.preventDefault();
          pick(next, true);
        }
      });
    });
    pick(0, false);
    panel.append(nav, host);
  }

  const logit = p => Math.log(p / (1 - p));
  const sigmoid = x => 1 / (1 + Math.exp(-x));
  function interpolate(sector, quantity, mpce) {
    const rows = curve.filter(r => r.sector === sector && r.quantity === quantity).sort((a, b) => a.mpce_adj - b.mpce_adj);
    const upper = rows.findIndex(r => r.mpce_adj >= mpce);
    if (upper === 0) return rows[0].est;
    if (upper < 0) return rows.at(-1).est;
    const a = rows[upper - 1], b = rows[upper];
    const fraction = Math.log(mpce / a.mpce_adj) / Math.log(b.mpce_adj / a.mpce_adj);
    return a.est + fraction * (b.est - a.est);
  }
  const surveyAnchor = [
    logit(interpolate(reference.sector, 'participation_pct', reference.mpce) / 100),
    Math.log(interpolate(reference.sector, 'mean_A_buyers', reference.mpce))
  ];

  function contribution(name, value, baseline, coefs) {
    switch (name) {
      case 'mpce': return (coefs['ln adjusted MPCE'] || 0) * Math.log(value / baseline);
      case 'size': return (coefs['ln household size'] || 0) * Math.log(value / baseline);
      case 'sector': return (coefs.Urban || 0) * ((value === 'Urban') - (baseline === 'Urban'));
      case 'sex': return (coefs['Female head'] || 0) * ((value === 'Female') - (baseline === 'Female'));
      case 'internet': return (coefs['Share of members using internet'] || 0) * (value - baseline);
      case 'youth': return (coefs['Members aged 15-29'] || 0) * (value - baseline);
      default: {
        const prefix = feature.find(item => item[0] === name)[2];
        return (coefs[prefix + value] || 0) - (coefs[prefix + baseline] || 0);
      }
    }
  }

  function active(profile) {
    return profile.model === 'Extended' ? feature : feature.slice(0, -2);
  }

  function intercepts(profile) {
    const center = data.scoring?.[profile.model];
    if (!center) return surveyAnchor;
    return coefficients[profile.model].map(c => c.Intercept
      + c['ln adjusted MPCE'] * (Math.log(reference.mpce) - center.m)
      + c['ln household size'] * (Math.log(reference.size) - center.s)
      - (c['Members aged 15-29'] || 0) * (center.y || 0));
  }

  function parts(profile) {
    return active(profile).map(([id, label]) => ({
      id, label, shift: coefficients[profile.model].map(c => contribution(id, profile[id], reference[id], c))
    }));
  }

  function result(eta, logMu) {
    const p = sigmoid(eta), mu = Math.exp(logMu);
    return { p, mu, ea: p * mu };
  }

  function predict(profile) {
    const [eta, logMu] = parts(profile).reduce(([a, b], row) => [a + row.shift[0], b + row.shift[1]], intercepts(profile));
    return result(eta, logMu);
  }

  function exactShapley(profile, measure) {
    const factors = parts(profile).filter(({ shift }) => shift.some(Boolean));
    const baseline = intercepts(profile);
    const count = factors.length;
    const values = Array.from({ length: 2 ** count }, (_, mask) => {
      let [eta, logMu] = baseline;
      factors.forEach(({ shift }, i) => {
        if (mask & (1 << i)) { eta += shift[0]; logMu += shift[1]; }
      });
      return result(eta, logMu)[measure];
    });
    const weight = [1 / (count || 1)];
    for (let k = 1; k < count; k++) weight[k] = weight[k - 1] * k / (count - k);
    return factors.map(({ label }, i) => {
      let contribution = 0;
      for (let mask = 0; mask < values.length; mask++) {
        if (mask & (1 << i)) continue;
        let k = 0;
        for (let bits = mask; bits; bits &= bits - 1) k++;
        contribution += weight[k] * (values[mask | (1 << i)] - values[mask]);
      }
      return { label, contribution };
    }).sort((a, b) => Math.abs(b.contribution) - Math.abs(a.contribution));
  }

  function buildScenario(panel) {
    intro(panel, 'scenario');
    const editor = section('Household profile', 'Adjusted consumption is monthly household spending per person, after removing the device-acquisition amount. Fields use the original survey groupings.');
    const form = node('form', { class: 'digital-form' });
    const extended = node('div', { class: 'digital-form' });
    const fields = {};
    function add(id, name, values, options) {
      const defaultValue = selected[id];
      const field = input(name, values, defaultValue, { name: id, ...options });
      fields[id] = field.control;
      (id === 'internet' || id === 'youth' ? extended : form).append(field.label);
    }
    add('model', 'Specification', [['Core', 'Core'], ['Extended', 'Extended · adds internet and age 15–29']]);
    for (const [id, label, prefix] of feature) {
      if (id === 'mpce') add(id, label + ' (₹)', null, { type: 'number', min: 100, max: 265359, step: 'any', required: '' });
      else if (id === 'size') add(id, label, null, { type: 'number', min: 1, max: 100, required: '' });
      else if (id === 'internet') add(id, label + ' (users ÷ members aged 5+)', null, { type: 'number', min: 0, max: 100, step: 'any', required: '' });
      else if (id === 'youth') add(id, label, null, { type: 'number', min: 0, max: selected.size, required: '' });
      else if (id === 'sector') add(id, label, ['Rural', 'Urban']);
      else if (id === 'sex') add(id, label, ['Male', 'Female']);
      else if (id === 'state') add(id, label, tables.T05_states.map(r => r.group));
      else add(id, label, [categoryRefs[id], ...Object.keys(coefficients.Core[0]).filter(k => k.startsWith(prefix)).map(k => k.slice(prefix.length))]);
    }
    const advanced = node('details', { class: 'profile-options' });
    const extraFields = node('div', { class: 'digital-form' });
    for (const [key, field] of Object.entries(fields)) {
      if (!['mpce', 'size', 'sector', 'state', 'internet', 'youth'].includes(key)) extraFields.append(field.closest('label'));
    }
    extraFields.append(extended);
    advanced.append(text('summary', 'More household characteristics and model choices'), extraFields);
    form.append(advanced);
    editor.append(form);
    const scoreNote = text('p', '', 'digital-callout');
    const support = node('p', { class: 'digital-note', role: 'status' });
    const summary = node('div', { class: 'digital-kpis', 'aria-live': 'polite' });
    const scenarios = node('div');
    const reset = button('Reset to reference household', () => {
      selected = { ...reference };
      for (const [key, field] of Object.entries(fields)) field.value = selected[key];
      update();
    });
    form.addEventListener('submit', event => event.preventDefault());
    form.addEventListener('input', update);

    const score = section('12-month acquisition scenario', 'The basket includes new and second-hand handset, computer/tablet and personal audio purchases.');
    const observed = text('p', '', 'sector-context');
    score.append(summary, observed, scoreNote, support, scenarios);
    const explanation = section('Why the estimate changes', 'Exact single-reference Shapley decomposition. Each row averages that feature’s contribution over all orders of switching from the reference household to your profile.');
    const explainMeasure = input('Explain', keys.map(([key, label]) => [key, label]), 'ea');
    const explanationNote = text('p', '', 'digital-note');
    const explanationChart = node('div', { class: 'digital-explanation' });
    explanation.append(explainMeasure.label, explanationNote, explanationChart);
    explainMeasure.control.addEventListener('change', explain);

    const pipeline = section('Inspect the pipeline');
    const stages = [
      ['01 · Assemble', 'Join HCES questionnaire levels on first-stage unit, second-stage stratum and household number. Preserve sampling weights and state/UT labels.'],
      ['02 · Construct', 'Combine items 623, 622 and 035. Sum first-hand and second-hand acquisition expenditure over 365 days. Exclude repairs from the core outcome. Remove acquisition spending from monthly per-person consumption.'],
      ['03 · Encode', 'Take natural logs of adjusted consumption and household size. Centre both at survey-weighted means before fitting. Encode the remaining features with reference categories. The extended model also centres the count aged 15–29.'],
      ['04 · Estimate', 'Fit weighted logistic regression to all complete cases and a weighted Gamma GLM with log link to positive spenders. Multiply the estimated purchase probability by the conditional mean.'],
      ['05 · Validate', 'Five folds hold out full survey sampling units. Compare positive-spend errors against weighted log-normal regression and overall errors against state/sector/quintile cell means.'],
      ['06 · Explain', 'Explain a profile with the logged coefficients and Shapley contributions relative to the default household. Explore supported scenarios over the survey’s central consumption range.']
    ];
    const stage = input('Pipeline stage', stages.map(([label], i) => [String(i), label]), '0');
    const stageBody = text('p', stages[0][1]);
    stage.control.addEventListener('change', () => { stageBody.textContent = stages[Number(stage.control.value)][1]; });
    pipeline.append(stage.label, stageBody);
    const recourse = section('Threshold search', 'Find the adjusted consumption level at which a prospective segment meets a purchase-probability hurdle, keeping the other inputs fixed. Use this to define a segment for a pilot.');
    const target = input('Purchase probability hurdle (%)', null, 40, { type: 'number', min: 1, max: 99, step: 'any' });
    const threshold = node('p', { class: 'digital-callout', role: 'status' });
    recourse.append(target.label, threshold, text('p', 'A profile-level scenario can guide segmentation. It does not estimate the effect of a price change, advertising campaign, credit approval or change to a household characteristic.', 'digital-note'));
    target.control.addEventListener('input', search);

    function search() {
      const p = Number(target.control.value) / 100;
      const co = coefficients[selected.model][0]['ln adjusted MPCE'];
      if (!(p >= 0.01 && p <= 0.99) || !co) {
        threshold.textContent = 'Enter a hurdle between 1% and 99%.';
        return;
      }
      const value = selected.mpce * Math.exp((logit(p) - logit(predict(selected).p)) / co);
      if (value > maxCurve || value < minCurve) {
        threshold.textContent = value > maxCurve ? 'The hurdle is above the model’s central survey range.' : 'Profiles throughout the central survey range already clear this hurdle.';
      } else {
        const atHurdle = predict({ ...selected, mpce: value });
        threshold.textContent = 'The scenario reaches ' + pct(p) + ' at about ' + money(value) + ' per person per month, with expected annual basket spend of ' + money(atHurdle.ea) + ' per household.';
      }
    }

    function explain() {
      const measure = explainMeasure.control.value;
      const fmt = keys.find(([key]) => key === measure)[2];
      const base = predict({ ...reference, model: selected.model })[measure];
      const current = predict(selected)[measure];
      const describe = x => measure === 'p' ? points(x * 100) + ' pp' : (x < 0 ? '−' : '+') + money(Math.abs(x));
      explanationNote.textContent = 'Reference ' + fmt(base) + '  →  selected profile ' + fmt(current);
      const rows = exactShapley(selected, measure);
      const scale = Math.max(...rows.map(r => Math.abs(r.contribution)), 1e-8);
      explanationChart.replaceChildren(...(rows.length ? rows.map(r => {
        const mark = node('span', { class: 'digital-effect-mark', 'aria-hidden': 'true' });
        mark.style.setProperty('--effect', 100 * Math.abs(r.contribution) / scale + '%');
        mark.dataset.sign = r.contribution >= 0 ? 'positive' : 'negative';
        return node('div', { class: 'digital-effect-row' }, text('span', r.label), mark, text('strong', describe(r.contribution)));
      }) : [text('p', 'Change a profile field to see its contribution.', 'digital-note')]));
    }

    function update() {
      const model = fields.model.value;
      extended.hidden = model !== 'Extended';
      fields.internet.disabled = fields.youth.disabled = model !== 'Extended';
      fields.youth.max = fields.size.value;
      if (!form.checkValidity()) {
        support.textContent = 'Check the input ranges. The number aged 15–29 cannot exceed household size.';
        return;
      }
      selected = Object.fromEntries(Object.entries(fields).map(([k, field]) => [k, field.type === 'number' ? Number(field.value) : field.value]));
      if (model === 'Core') { selected.youth = 0; selected.internet = 0; }
      observed.textContent = window.dashboardFindings.sectorReference(selected.sector, 'ea');
      const prediction = predict(selected);
      const base = predict({ ...reference, model });
      const curveSupport = selected.mpce < minCurve || selected.mpce > maxCurve;
      const isFull = Boolean(data.scoring?.[model]);
      scoreNote.textContent = isFull
        ? 'Fitted model score using the survey-weighted training centres.'
        : 'Survey-anchored scenario. The default is anchored to the rural Engel curve at ₹4,500. Profile-to-profile shifts on log odds and log spend come directly from the fitted coefficients. The original log-covariate centres are required for an exact absolute household score.';
      tiles(summary, [
        ['Chance of any purchase', pct(prediction.p), points(100 * (prediction.p - base.p)) + ' percentage points vs reference'],
        ['Purchase odds ratio', Math.exp(logit(prediction.p) - logit(base.p)).toFixed(2) + '×', 'Relative to the reference household'],
        ['Spend per buyer', money(prediction.mu), (prediction.mu / base.mu).toFixed(2) + '× reference'],
        ['Expected spend per household', money(prediction.ea), (prediction.ea / base.ea).toFixed(2) + '× reference'],
        ['Buying households per 1,000 screened', number(1000 * prediction.p), 'If each household matches this profile']
      ]);
      support.textContent = curveSupport ? 'Extrapolation outside the central survey consumption range of ' + money(minCurve) + '–' + money(maxCurve) + ' per month.' : 'Rupees at survey-period prices. Portfolio estimates for a sample of similar households, with no brand or channel adjustment.';
      const mpce = selected.mpce;
      const rows = [-0.1, -0.05, 0, 0.05, 0.1].map(delta => {
        const values = predict({ ...selected, mpce: mpce * (1 + delta) });
        return [points(delta * 100, 0) + '%', money(mpce * (1 + delta)), pct(values.p), money(values.mu), money(values.ea)];
      });
      scenarios.replaceChildren(table(['Consumption change', 'Monthly consumption', 'Purchase probability', 'Spend per buyer', 'Spend per household'], rows));
      explain();
      search();
    }

    const home = node('div', { class: 'digital-stack' }, editor, score);
    editor.append(reset);
    addSubtabs(panel, 'household-lab', [['Profile & predictions', home], ['Pipeline', pipeline], ['Shapley explanations', explanation], ['Threshold search', recourse]]);
    update();
    return [];
  }

  function buildSurface(panel) {
    intro(panel, 'surface');
    const card = section('Household response surface');
    const toolbar = node('div', { class: 'digital-form digital-surface-controls' });
    const measure = input('Outcome axis', keys.map(([id, label]) => [id, label]), 'ea');
    const rotation = input('Rotation', null, -38, { type: 'range', min: -180, max: 180, step: 1 });
    const tilt = input('Tilt', null, 29, { type: 'range', min: 8, max: 70, step: 1 });
    const source = input('Hold other fields at', [['selected', 'Current household scenario'], ['reference', 'Default reference household']], 'selected');
    const probeMpce = input('Probe adjusted consumption (₹)', null, selected.mpce, { type: 'number', min: 100, max: 265359, step: 'any' });
    const probeSize = input('Probe household size', null, Math.min(8, selected.size), { type: 'number', min: 1, max: 8, step: 1 });
    const details = node('div', { class: 'digital-kpis', 'aria-live': 'polite' });
    const caption = text('p', '', 'digital-note');
    const svg = d3.create('svg').attr('viewBox', '0 0 760 445').attr('role', 'img')
      .attr('aria-label', 'Rotatable model surface. Use the rotation and tilt controls to change the view.');
    svg.classed('digital-surface', true);
    const scene = svg.append('g');
    toolbar.append(...[measure, source, rotation, tilt, probeMpce, probeSize].map(f => f.label),
      button('Reset view', () => { rotation.control.value = -38; tilt.control.value = 29; render(); }));
    toolbar.addEventListener('input', render);
    const observed = text('p', '', 'sector-context');
    card.append(toolbar, svg.node(), caption, details, observed);
    panel.append(card);
    let drag = null;
    let lastProfile = null;
    svg.on('pointerdown', event => {
      if (event.button !== 0) return;
      drag = { x: event.clientX, y: event.clientY, moved: false, rotation: +rotation.control.value, tilt: +tilt.control.value };
      svg.node().setPointerCapture(event.pointerId);
    }).on('pointermove', event => {
      if (!drag) return;
      const dx = event.clientX - drag.x, dy = event.clientY - drag.y;
      if (Math.abs(dx) + Math.abs(dy) < 5 && !drag.moved) return;
      drag.moved = true;
      rotation.control.value = (((drag.rotation + dx / 1.8 + 180) % 360 + 360) % 360) - 180;
      tilt.control.value = Math.max(8, Math.min(70, drag.tilt - dy / 2));
      render();
    }).on('pointerup', event => {
      if (drag && !drag.moved) {
        const [x, y] = d3.pointer(event, svg.node());
        const near = scene.selectAll('polygon').data().reduce((best, cell) => {
          const distance = Math.hypot(cell.mid[0] - x, cell.mid[1] - y);
          return distance < best.distance ? {cell, distance} : best;
        }, {distance: 34});
        if (near.cell) {
          probeMpce.control.value = Math.round(near.cell.mpce);
          probeSize.control.value = near.cell.size;
          render();
        }
      }
      drag = null;
    }).on('pointercancel', () => { drag = null; });

    function render() {
      const profile = source.control.value === 'selected' ? selected : reference;
      const outcome = measure.control.value;
      observed.textContent = window.dashboardFindings.sectorReference(profile.sector, outcome);
      const [ , title, fmt] = keys.find(([id]) => id === outcome);
      const nx = 18, ny = 8;
      const minSize = Math.max(1, profile.youth);
      const maxSize = Math.max(minSize + ny - 1, profile.size);
      const sizes = d3.range(ny).map(j => Math.round(minSize + j / (ny - 1) * (maxSize - minSize)));
      const sizeAxis = d3.scaleLinear().domain([minSize, maxSize]).range([0, 1]);
      probeSize.control.min = minSize;
      probeSize.control.max = maxSize;
      if (lastProfile !== profile) {
        probeMpce.control.value = profile.mpce;
        probeSize.control.value = profile.size;
        lastProfile = profile;
      }
      const px = d3.scaleLog().domain([minCurve, maxCurve]).range([0, 1]);
      const dataAt = (x, size) => predict({ ...profile, mpce: px.invert(x), size })[outcome];
      const grid = Array.from({length: nx + 1}, (_, i) => Array.from({length: ny}, (_, j) => dataAt(i / nx, sizes[j])));
      const max = d3.max(grid.flat());
      const color = d3.scaleSequential(d3.interpolateCividis).domain([0, max]);
      const az = +rotation.control.value * Math.PI / 180, el = +tilt.control.value * Math.PI / 180;
      function project(x, y, z) {
        const xx = 345 * (x - 0.5), yy = 250 * (y - 0.5);
        const lateral = Math.cos(az) * xx - Math.sin(az) * yy;
        const away = Math.sin(az) * xx + Math.cos(az) * yy;
        const h = 208 * z;
        return [380 + lateral, 302 + away * Math.sin(el) - h * Math.cos(el), away * Math.cos(el) + h * Math.sin(el)];
      }
      const cells = [];
      for (let i = 0; i < nx; i++) {
        for (let j = 0; j < ny - 1; j++) {
          const corners = [[i,j], [i+1,j], [i+1,j+1], [i,j+1]];
          const xyz = corners.map(([u,v]) => project(u/nx, sizeAxis(sizes[v]), grid[u][v]/max));
          const value = d3.mean(corners, ([u,v]) => grid[u][v]);
          cells.push({ xyz, value, depth: d3.mean(xyz, d => d[2]),
            mid: [d3.mean(xyz, d => d[0]), d3.mean(xyz, d => d[1])], mpce: px.invert((i + 0.5)/nx), size: sizes[j] });
        }
      }
      scene.selectAll('*').remove();
      const axes = scene.append('g').attr('class', 'surface-grid');
      function line(layer, a, b) {
        layer.append('line').attr('x1', a[0]).attr('y1', a[1]).attr('x2', b[0]).attr('y2', b[1]);
      }
      function label(layer, position, value, dx, dy) {
        layer.append('text').attr('x', position[0] + dx).attr('y', position[1] + dy).text(value);
      }
      const ticksX = [minCurve, 3000, 4500, 6500, maxCurve].filter((v, i, a) => v >= a[0] && v <= a.at(-1));
      for (const v of ticksX) line(axes, project(px(v), 0, 0), project(px(v), 1, 0));
      for (const v of [0, 2/7, 4/7, 1]) line(axes, project(0, v, 0), project(1, v, 0));
      scene.append('g').selectAll('polygon').data(cells.sort((a, b) => a.depth - b.depth)).join('polygon')
        .attr('points', d => d.xyz.map(p => p.slice(0, 2).join(',')).join(' '))
        .attr('fill', d => color(d.value)).attr('stroke', 'rgba(255,255,255,.32)').attr('stroke-width', .65);
      const axis = scene.append('g').attr('class', 'surface-axis');
      line(axis, project(0, 0, 0), project(1, 0, 0));
      line(axis, project(1, 0, 0), project(1, 1, 0));
      line(axis, project(0, 0, 0), project(0, 0, 1));
      const sparseTicks = ticksX.filter((_, i) => i % 2 === 0 || i === ticksX.length - 1);
      for (const v of sparseTicks) label(axis, project(px(v), 0, 0), money(v), 0, 17);
      for (const v of [sizes[2], sizes[4], maxSize]) label(axis, project(1, sizeAxis(v), 0), String(v), 12, 10);
      for (const v of [0, 0.5, 1]) label(axis, project(0, 0, v), fmt(v * max), -38, 0);
      label(axis, project(.5, 0, 0), 'Adjusted consumption', 0, 35);
      label(axis, project(1, .7, 0), 'Household size', 37, 28);
      if (probeMpce.control.validity.valid && probeSize.control.validity.valid && probeMpce.control.value && probeSize.control.value) {
        const mpce = +probeMpce.control.value, size = +probeSize.control.value;
        const point = predict({ ...profile, mpce, size });
        if (mpce >= minCurve && mpce <= maxCurve) {
          const p = project(px(mpce), sizeAxis(size), point[outcome]/max);
          scene.append('circle').attr('cx', p[0]).attr('cy', p[1]).attr('r', 6).attr('class', 'surface-probe');
        }
        tiles(details, keys.map(([key, label, format]) => [label, format(point[key]),
          mpce < minCurve || mpce > maxCurve ? 'Probe outside the plotted consumption range' : null]));
      } else {
        details.replaceChildren(text('p', 'Enter a valid consumption and household size to inspect the surface.', 'digital-note'));
      }
      caption.textContent = title + ' · ' + profile.model + ' · ' + profile.state + ', ' + profile.sector
        + ' · ' + (data.scoring?.[profile.model] ? 'fitted score' : 'survey-anchored score')
        + '. Plot spans the central survey consumption range. Drag to rotate or select a surface cell to inspect it.';
    }

    render();
    return [{ render }];
  }

  window.DigitalLab = { node, text, intro, section, button, input, tiles, table, money, number, pct };
  window.buildDigitalScenario = buildScenario;
  window.buildDigitalSurface = buildSurface;
})();
