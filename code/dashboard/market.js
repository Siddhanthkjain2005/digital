/* State market planner and survey category profiles. */
(function () {
  'use strict';

  const { node, text, intro, section, button, input, tiles, table, money, number, pct } = window.DigitalLab;
  const { tables, geography } = window.DASHBOARD_DATA;
  const states = tables.T05_states;
  const positions = {
    'Andaman & Nicobar Islands': [92.75, 11.66], 'Andhra Pradesh': [80.65, 16.50],
    'Arunachal Pradesh': [95.04, 28.10], Assam: [92.92, 26.32], Bihar: [85.13, 25.60],
    Chandigarh: [76.78, 30.73], Chhattisgarh: [81.63, 21.25],
    'Dadra & Nagar Haveli and Daman & Diu': [72.84, 20.39], Delhi: [77.20, 28.61],
    Goa: [73.83, 15.49], Gujarat: [71.70, 23.14], Haryana: [76.19, 29.17],
    'Himachal Pradesh': [77.59, 31.67], 'Jammu & Kashmir': [74.80, 34.08],
    Jharkhand: [85.31, 23.34], Karnataka: [76.30, 14.50], Kerala: [76.28, 10.49],
    Ladakh: [77.58, 34.15], Lakshadweep: [72.64, 10.56],
    'Madhya Pradesh': [78.45, 23.54], Maharashtra: [75.73, 19.85], Manipur: [93.94, 24.81],
    Meghalaya: [91.89, 25.58], Mizoram: [92.72, 23.73], Nagaland: [94.11, 25.67],
    Odisha: [84.99, 20.47], Puducherry: [79.80, 11.94], Punjab: [75.37, 30.96],
    Rajasthan: [73.85, 26.71], Sikkim: [88.61, 27.34], 'Tamil Nadu': [78.42, 11.25],
    Telangana: [79.00, 17.68], Tripura: [91.28, 23.83], 'Uttar Pradesh': [80.95, 27.05],
    Uttarakhand: [79.27, 30.12], 'West Bengal': [87.84, 23.59]
  };
  const crore = n => (n < 0 ? '−' : '') + '₹' + (Math.abs(n) / 1e7).toLocaleString('en-IN', {maximumFractionDigits: 2}) + ' cr';
  const interval = (lo, hi, format) => format(lo) + '–' + format(hi);
  const aboutSource = 'HCES 2022–23 state aggregates. Projected numbers apply your assumptions to the historical survey-period annual market; company capture is a planning assumption. National shipment benchmarks appear separately below.';
  const categoryNames = { mobile: 'Mobile handsets', computer: 'Computers & tablets', audio: 'Personal audio' };
  const people = r => r.est_households_mn * 1e6;
  const volume = r => people(r) * r.participation_pct / 100;
  const market = r => people(r) * r.mean_A_all_hh;
  const repair = r => people(r) * r.repair_incidence_pct / 100;
  const finance = r => r.hire_purchase_pct_of_new_buyers / 100;
  const asRate = n => pct(n / 100);

  window.buildDigitalMarket = function (panel) {
    intro(panel, 'Samsung India market planner', 'Choose a state, test a retail or service expansion, and compare device categories using the household survey.');
    const assumptions = section('Plan assumptions', aboutSource);
    const fields = node('div', { class: 'digital-form' });
    const reach = input('Households within distribution reach (%)', null, 20, { type: 'number', min: 0, max: 100, step: 'any', required: '' });
    const share = input('Capture of reachable basket spend (%)', null, 2, { type: 'number', min: 0, max: 100, step: 'any', required: '' });
    const margin = input('Gross margin on captured spend (%)', null, 18, { type: 'number', min: 0, max: 100, step: 'any', required: '' });
    const cost = input('Annual operating cost per state (₹ crore)', null, 2, { type: 'number', min: 0, max: 10000, step: 'any', required: '' });
    fields.append(...[reach, share, margin, cost].map(f => f.label));
    assumptions.append(fields);
    const warning = node('p', { class: 'digital-note', role: 'status' });
    assumptions.append(warning);

    const geographyCard = section('Market opportunity map', 'Choose what each marker represents. Select a state to see its annual acquisition, service and channel opportunities. Scroll or use +/− to zoom and drag to pan.');
    const layers = {
      contribution: { label: 'Scenario contribution', measure: r => plan(r).net, fmt: crore, diverging: true },
      captured: { label: 'Captured spend scenario', measure: r => plan(r).sales, fmt: crore },
      market: { label: 'Observed acquisition expenditure', measure: market, fmt: crore },
      buying: { label: 'Households buying a device', measure: volume, fmt: number },
      rate: { label: 'Share of households buying', measure: r => r.participation_pct, fmt: asRate },
      repair: { label: 'Households reporting repairs', measure: repair, fmt: number },
      financing: { label: 'Instalment use among new buyers', measure: finance, fmt: pct }
    };
    const layerPicker = input('Map layer', Object.entries(layers).map(([id, layer]) => [id, layer.label]), 'buying');
    const statePicker = input('State or Union Territory', states.map(r => r.group), 'Karnataka');
    const mapControls = node('div', { class: 'digital-form market-controls' }, layerPicker.label, statePicker.label);
    geographyCard.append(mapControls);
    const workspace = node('div', { class: 'market-layout' });
    const mapOuter = node('div', { class: 'market-map' });
    const mapFooter = node('div', { class: 'market-footer' });
    const detail = node('div', { class: 'market-detail', 'aria-live': 'polite' });
    const legend = node('div', { class: 'market-legend', 'aria-label': 'Map legend' });
    const mapControl = node('div', { class: 'market-zoom' });
    const street = node('a', { target: '_blank', rel: 'noopener', text: 'Open street map for selection' });
    const naturalEarth = node('a', { href: 'https://www.naturalearthdata.com/downloads/50m-cultural-vectors/', target: '_blank', rel: 'noopener', text: 'Natural Earth' });
    mapFooter.append(node('span', {}, 'Map geometry from ', naturalEarth, ' (public domain) · Indicative boundaries and marker locations'), street);

    const svg = d3.create('svg').attr('viewBox', '0 0 700 525')
      .attr('role', 'group').attr('aria-label', 'Interactive geographic map of Indian state-level survey estimates');
    const map = svg.append('g');
    const outline = map.append('g');
    const markers = map.append('g');
    const geo = d3.geoMercator().center([82.1, 22.15]).scale(830).translate([350, 253]);
    const path = d3.geoPath(geo);
    const zoom = d3.zoom().scaleExtent([1, 7]).extent([[0, 0], [700, 525]])
      .translateExtent([[-85, -85], [785, 610]])
      .on('zoom', event => {
        map.attr('transform', event.transform);
        markers.selectAll('g.market-marker').select('g').attr('transform', 'scale(' + 1 / event.transform.k + ')');
      });
    svg.call(zoom);
    const borders = geography.features.filter(f => f.geometry.coordinates.length);
    outline.selectAll('path').data(borders).join('path').attr('d', path)
      .attr('class', f => f.properties.id === 'IND' ? 'map-india' : 'map-land').attr('vector-effect', 'non-scaling-stroke');
    const cities = [
      ['Arabian Sea', 66.7, 14.3], ['Bay of Bengal', 88, 15.1], ['Indian Ocean', 80.6, 5.1],
      ['Nepal', 84.4, 29.2], ['Sri Lanka', 80.6, 7]
    ];
    outline.selectAll('text').data(cities).join('text').attr('x', d => geo(d.slice(1))[0]).attr('y', d => geo(d.slice(1))[1])
      .attr('class', 'map-place').text(d => d[0]);
    const mapTip = text('output', '', 'market-hover');
    mapTip.hidden = true;
    const dot = markers.selectAll('g.market-marker').data(states.slice().sort((a,b) => volume(b)-volume(a))).join('g')
      .attr('class', 'market-marker').attr('tabindex', 0).attr('role', 'button')
      .attr('transform', d => 'translate(' + geo(positions[d.group]).join(',') + ')')
      .on('click', (_, r) => selectState(r.group))
      .on('keydown', (event, r) => {
        if (event.key === 'Enter' || event.key === ' ') {
          event.preventDefault();
          selectState(r.group);
        }
      }).on('mouseenter focus', (_, r) => {
        const layer = layers[layerPicker.control.value];
        mapTip.textContent = r.group + ' · ' + layer.fmt(layer.measure(r));
        mapTip.hidden = false;
      }).on('mouseleave blur', () => { mapTip.hidden = true; });
    const dots = dot.append('g');
    dots.append('circle').attr('class', 'map-marker-hit').attr('r', 13);
    dots.append('circle').attr('class', 'map-marker-data');
    const markerTitle = dot.append('title');
    mapControl.append(
      button('+', () => svg.call(zoom.scaleBy, 1.5)),
      button('−', () => svg.call(zoom.scaleBy, 1 / 1.5)),
      button('Reset map', () => svg.call(zoom.transform, d3.zoomIdentity))
    );
    const zoomButtons = mapControl.querySelectorAll('button');
    zoomButtons[0].setAttribute('aria-label', 'Zoom in');
    zoomButtons[1].setAttribute('aria-label', 'Zoom out');
    mapOuter.append(svg.node(), mapControl, mapTip);
    workspace.append(node('div', { class: 'market-map-column' }, mapOuter, legend, mapFooter), detail);
    geographyCard.append(workspace);

    const list = section('State comparison', 'The selected map layer determines the ranking. Select one of the leading states or use the state picker above.');
    const leaderboard = node('div');
    list.append(leaderboard);
    const categories = section('Category assortment by customer segment', 'Choose a survey sector and spending group. Confidence intervals and buyer counts help identify categories that warrant a pilot.');
    const sector = input('Customer segment area', ['All India', 'Rural', 'Urban'], 'All India');
    const quintile = input('Adjusted consumption group', ['All', ...tables.E05_quintile_cutoffs.map(r => r.group)], 'All');
    const pilot = input('Households in the test market', null, 100000, { type: 'number', min: 1, max: 300000000, step: 1, required: '' });
    const categorySettings = node('div', { class: 'digital-form market-controls' }, sector.label, quintile.label, pilot.label);
    const categoryStatus = node('p', { class: 'digital-note', role: 'status' });
    const compare = node('div');
    const categoryBars = node('div', { class: 'market-category-bars' });
    categories.append(categorySettings, categoryStatus, categoryBars, compare,
      text('p', 'One household can buy in several categories. Use each row for assortment and inventory planning without summing the buyer counts across rows.', 'digital-note'));
    const planningSections = node('div', { class: 'digital-stack' }, assumptions, geographyCard, list, categories);
    panel.append(planningSections);
    const setSurveyPopulation = window.deviceEvidence.vendorCard(planningSections);
    let args = { reach: 0.2, share: 0.02, margin: 0.18, cost: 2e7 };

    function plan(row) {
      const m = market(row), reached = m * args.reach, sales = reached * args.share;
      const gross = sales * args.margin;
      return { reached, sales, gross, net: gross - args.cost,
        breakEven: (reached * args.margin) > 0 ? args.cost / (reached * args.margin) : null };
    }

    function selectState(name) {
      statePicker.control.value = name;
      renderMarket();
    }

    function renderMarket() {
      const layer = layers[layerPicker.control.value];
      const state = states.find(r => r.group === statePicker.control.value);
      const p = plan(state);
      const values = states.map(layer.measure);
      const min = d3.min(values), max = d3.max(values);
      const scale = d3.scaleSqrt().domain([0, d3.max(values, Math.abs) || 1]).range([4, 17]);
      const color = layer.diverging
        ? (value => value < 0 ? 'var(--div-neg)' : 'var(--s3)')
        : d3.scaleSequential().domain([min, max === min ? max + 1 : max]).interpolator(d3.interpolateBlues);
      dots.select('.map-marker-data').attr('r', r => scale(Math.abs(layer.measure(r))))
        .attr('fill', r => color(layer.measure(r)));
      dot.classed('selected', r => r === state).attr('aria-pressed', r => String(r === state))
        .attr('aria-label', r => r.group + ', ' + layer.fmt(layer.measure(r)));
      markerTitle.text(r => r.group + ' · ' + layer.fmt(layer.measure(r)));
      dot.filter(r => r === state).raise();
      legend.replaceChildren(text('strong', layer.label), text('span', 'Low ' + layer.fmt(min)),
        node('span', { class: layer.diverging ? 'market-ramp diverging' : 'market-ramp', 'aria-hidden': 'true' }),
        text('span', 'High ' + layer.fmt(max)));
      const [lon, lat] = positions[state.group];
      street.href = 'https://www.openstreetmap.org/#map=11/' + lat + '/' + lon;
      const stateTiles = node('div', { class: 'digital-kpis market-kpis' });
      tiles(stateTiles, [
        ['Reachable buying households', number(volume(state) * args.reach), 'At selected distribution reach'],
        ['Captured spend', crore(p.sales), 'Reachable spend × assumed capture'],
        ['Contribution after operating cost', crore(p.net), crore(p.gross) + ' gross profit'],
        ['Break-even capture', p.breakEven === null ? '—' : pct(p.breakEven),
          p.breakEven === null ? 'Requires positive reach and margin' : p.breakEven > 1 ? 'Above the reachable market' : 'Of reachable category expenditure']
      ]);
      const observed = table(['Survey measure', 'Estimate'], [
        ['Purchase participation (95% CI)', asRate(state.participation_pct) + ' · ' + interval(state.participation_pct_lo, state.participation_pct_hi, asRate)],
        ['Annual spend per buyer (95% CI)', money(state.mean_A_buyers) + ' · ' + interval(state.mean_A_buyers_lo, state.mean_A_buyers_hi, money)],
        ['Annual acquisition expenditure', crore(market(state))],
        ['Repair-reporting households in reach', number(repair(state) * args.reach)],
        ['New buyers using instalments', pct(finance(state))],
        ['Second-hand share of all device expenditure', asRate(state.share_second_pct)],
        ['Unweighted sample households / buyers', number(state.n_households) + ' / ' + number(state.n_buyers)]
      ]);
      detail.replaceChildren(text('h4', state.group), text('p', state.typology, 'digital-note'), stateTiles, observed);
      if (state.small_cell_flag) detail.append(text('p', 'Fewer than 100 sampled buyers. Inspect the intervals and sample count before planning.', 'digital-callout'));
      const ranked = states.slice().sort((a,b) => layer.measure(b) - layer.measure(a)).slice(0, 8);
      const leading = node('ol', { class: 'market-ranking' }, ...ranked.map(r => node('li', {}, button(r.group, () => selectState(r.group)), text('span', layer.fmt(layer.measure(r))))));
      leaderboard.replaceChildren(leading);
    }

    function renderCategories() {
      setSurveyPopulation(sector.control.value);
      const rows = tables.E08_category_profiles.filter(r => r.sector === sector.control.value && r.group === quintile.control.value);
      const maximum = Math.max(...rows.map(r => r.participation_pct_hi), 1);
      categoryBars.replaceChildren(...rows.map(r => {
        const bar = node('span', { class: 'market-category-bar', 'aria-hidden': 'true' });
        bar.style.setProperty('--reach', 100 * r.participation_pct / maximum + '%');
        return node('div', { class: 'digital-effect-row' }, text('span', categoryNames[r.category]), bar, text('strong', asRate(r.participation_pct)));
      }));
      const valid = pilot.control.validity.valid;
      const testHouseholds = valid ? +pilot.control.value : 0;
      categoryStatus.textContent = valid
        ? 'Pilot estimates assume that the households in reach resemble the selected segment and apply your spend capture assumption.'
        : 'Enter a test market size between 1 and 300 million households.';
      compare.replaceChildren(table(['Category', 'Purchase share (95% CI)', 'Spend / buyer (95% CI)', 'Reachable buying households', 'Captured spend scenario', 'Repair share of expenditure', 'Sample buyers'], rows.map(r => [
        categoryNames[r.category],
        asRate(r.participation_pct) + ' · ' + interval(r.participation_pct_lo, r.participation_pct_hi, asRate),
        money(r.mean_A_buyers) + ' · ' + interval(r.mean_A_buyers_lo, r.mean_A_buyers_hi, money),
        valid ? number(testHouseholds * args.reach * r.participation_pct / 100) : '—',
        valid ? money(testHouseholds * args.reach * r.participation_pct / 100 * r.mean_A_buyers * args.share) : '—',
        asRate(r.share_repair_pct), number(r.n_buyers) + (r.small_cell_flag ? ' · small sample' : '')
      ])));
    }

    fields.addEventListener('input', () => {
      if ([reach, share, margin, cost].some(f => !f.control.validity.valid)) {
        warning.textContent = 'Enter valid assumptions. The map displays the most recent valid values.';
        return;
      }
      warning.textContent = '';
      args = { reach: +reach.control.value / 100, share: +share.control.value / 100,
        margin: +margin.control.value / 100, cost: +cost.control.value * 1e7 };
      renderMarket();
      renderCategories();
    });
    pilot.control.addEventListener('input', renderCategories);
    for (const picker of [statePicker, layerPicker]) picker.control.addEventListener('change', renderMarket);
    for (const picker of [sector, quintile]) picker.control.addEventListener('change', renderCategories);
    renderMarket();
    renderCategories();
    return [];
  };
})();
