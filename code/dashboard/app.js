/* Digital Device Spending dashboard - page logic.
   Every number shown comes from window.DASHBOARD_DATA, which code/07_dashboard.py fills from the
   CSV files in outputs/tables. Charts are drawn with D3 (scales, axes, shapes). Text from the data
   is always inserted with textContent, never as HTML. */
(function () {
  'use strict';
  const DATA = window.DASHBOARD_DATA;
  const T = DATA.tables;

  // ======================================================================= formatting
  const isNum = v => typeof v === 'number' && isFinite(v);
  const nf = (v, d = 0) => isNum(v) ? v.toLocaleString('en-IN', { minimumFractionDigits: d, maximumFractionDigits: d }) : '–';
  const pct = (v, d = 1) => isNum(v) ? nf(v, d) + '%' : '–';
  const rs = (v, d = 0) => isNum(v) ? '₹' + nf(v, d) : '–';
  const rsTick = v => v >= 1e5 ? '₹' + nf(v / 1e5, v % 1e5 ? 1 : 0) + ' lakh' : '₹' + nf(v, 0);
  const binLabel = r => r.bin_hi === null ? `${rsTick(r.bin_lo)} and more` : (r.bin_lo === 0 ? `Under ${rsTick(r.bin_hi)}` : `${rsTick(r.bin_lo)} to ${nf(r.bin_hi)}`);
  const crore = mn => nf(mn / 10, 1) + ' crore';           // million -> crore (1 crore = 10 million)
  const range = (lo, hi, f) => (isNum(lo) && isNum(hi)) ? `${f(lo)} to ${f(hi)}` : '';
  const signed = (v, d = 1) => isNum(v) ? (v > 0 ? '+' : v < 0 ? '−' : '') + nf(Math.abs(v), d) : '–';
  const by = (arr, key) => Object.fromEntries(arr.map(r => [r[key], r]));
  const QL = ['Q1 (poorest)', 'Q2', 'Q3', 'Q4', 'Q5 (richest)'];
  const QSHORT = ['Poorest 20%', 'Second', 'Middle', 'Fourth', 'Richest 20%'];
  const CAT_NAME = { mobile: 'Mobile phones', computer: 'Computers & tablets', audio: 'Earphones & speakers', all: 'All devices' };
  const SECTOR_NAME = { 'All India': 'All India', Rural: 'Villages (rural)', Urban: 'Towns & cities (urban)' };

  // ======================================================================= DOM helpers
  function h(tag, attrs, ...kids) {
    const e = document.createElement(tag);
    for (const [k, v] of Object.entries(attrs || {})) {
      if (v === null || v === undefined || v === false) continue;
      if (k === 'class') e.className = v;
      else if (k === 'text') e.textContent = v;
      else if (k === 'style') e.setAttribute('style', v);
      else if (k.startsWith('on') && typeof v === 'function') e.addEventListener(k.slice(2), v);
      else e.setAttribute(k, v === true ? '' : String(v));
    }
    for (const kid of kids.flat(Infinity)) {
      if (kid === null || kid === undefined || kid === false) continue;
      e.append(kid instanceof Node ? kid : document.createTextNode(String(kid)));
    }
    return e;
  }
  const css = name => getComputedStyle(document.documentElement).getPropertyValue(name).trim();
  function palette() {
    return {
      ink: css('--ink'), ink2: css('--ink-2'), muted: css('--muted'), grid: css('--grid'), axis: css('--axis'),
      surface: css('--surface'), s1: css('--s1'), s2: css('--s2'), s3: css('--s3'), gray: css('--gray-mark'),
      seq: [1, 2, 3, 4, 5, 6].map(i => css('--seq-' + i)),
      divNeg: css('--div-neg'), divMid: css('--div-mid'), divPos: css('--div-pos')
    };
  }
  function luminance(col) {
    const c = d3.color(col);
    if (!c) return 1;
    const { r, g, b } = c.rgb();
    const f = v => { v /= 255; return v <= 0.03928 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4); };
    return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b);
  }
  const inkOn = fill => (luminance(fill) > 0.32 ? '#0b0b0b' : '#ffffff');
  const measureCtx = document.createElement('canvas').getContext('2d');
  function textWidth(s, size = 11.5, weight = 400) {
    measureCtx.font = `${weight} ${size}px system-ui, -apple-system, "Segoe UI", Roboto, Arial, sans-serif`;
    return measureCtx.measureText(String(s)).width;
  }

  // ======================================================================= tooltip
  const tip = document.getElementById('tooltip');
  function showTip(anchor, content) {
    tip.replaceChildren();
    if (content.title) tip.append(h('div', { class: 'tt-title', text: content.title }));
    for (const r of content.rows || []) {
      tip.append(h('div', { class: 'tt-row' },
        r.color ? h('span', { class: 'tt-key', style: `background:${r.color}` }) : null,
        h('strong', { text: r.value }), r.label ? h('span', { class: 'tt-label', text: r.label }) : null));
    }
    if (content.note) tip.append(h('div', { class: 'tt-note', text: content.note }));
    tip.hidden = false;
    let x, y;
    if (anchor && anchor.clientX !== undefined) { x = anchor.clientX; y = anchor.clientY; }
    else { const b = anchor.getBoundingClientRect(); x = b.left + b.width / 2; y = b.top; }
    const w = tip.offsetWidth, ht = tip.offsetHeight, pad = 14;
    let left = x + pad, topY = y - ht - pad;
    if (left + w > window.innerWidth - 8) left = x - w - pad;
    if (left < 8) left = 8;
    if (topY < 8) topY = y + pad;
    tip.style.left = left + 'px';
    tip.style.top = topY + 'px';
  }
  function hideTip() { tip.hidden = true; }
  function bindTip(sel, fn, onHover) {
    sel.attr('tabindex', 0)
      .on('pointerenter pointermove', function (e, d) { showTip(e, fn(d)); if (onHover) onHover(this, d, true); })
      .on('pointerleave', function (e, d) { hideTip(); if (onHover) onHover(this, d, false); })
      .on('focus', function (e, d) { showTip(this, fn(d)); if (onHover) onHover(this, d, true); })
      .on('blur', function (e, d) { hideTip(); if (onHover) onHover(this, d, false); });
  }
  window.addEventListener('scroll', hideTip, { passive: true });

  // ======================================================================= cards and tables
  function makeTable(spec) {
    if (!spec) return h('p', { class: 'note', text: 'No table for this view.' });
    const textCols = spec.textCols || [0];
    const t = h('table', { class: 'data', style: spec.minWidth ? `min-width:${spec.minWidth}px` : null });
    t.append(h('thead', {}, h('tr', {}, spec.columns.map((c, i) => h('th', { scope: 'col', class: textCols.includes(i) ? 'text' : null, text: c })))));
    t.append(h('tbody', {}, spec.rows.map(r => h('tr', { class: r.highlight ? 'highlight' : null },
      (r.cells || r).map((v, i) => h('td', { class: textCols.includes(i) ? 'text' : null, text: v === null || v === undefined ? '–' : String(v) }))))));
    return h('div', { class: 'table-scroll' }, t);   // wide tables scroll inside their card on phones
  }
  function card(parent, o) {
    const c = h('article', { class: 'card' + (o.wide ? ' wide' : '') + (o.cls ? ' ' + o.cls : '') });
    const titles = h('div', { class: 'card-titles' }, h('h3', { text: o.title }), h('p', { class: 'sub', text: o.subtitle || '' }));
    const actions = h('div', { class: 'card-actions' });
    const body = h('div', { class: 'card-body' });
    c.append(h('div', { class: 'card-head' }, titles, actions), body);
    const note = o.note ? h('p', { class: 'note', text: o.note }) : null;
    if (note) c.append(note);
    parent.append(c);
    return { el: c, titles, actions, body, note, sub: titles.querySelector('.sub'), h3: titles.querySelector('h3') };
  }
  // A card holding one chart and its table twin. draw(box, width) draws and returns {columns, rows}.
  function chartCard(parent, o, draw) {
    const c = card(parent, o);
    const btn = h('button', { class: 'btn small', type: 'button', 'aria-pressed': 'false', text: 'Table' });
    c.actions.append(btn);
    const legend = h('div', { class: 'legend', hidden: true });
    const box = h('div', { class: 'chart' });
    const tbox = h('div', { class: 'table-box', hidden: true });
    c.body.append(legend, box, tbox);
    let spec = null;
    const entry = {
      card: c, legend,
      render() {
        if (!box.hidden) {
          const w = Math.max(280, Math.floor(c.body.clientWidth || 600));
          box.replaceChildren();
          legend.replaceChildren();
          spec = draw(box, w, entry) || spec;
          legend.hidden = !legend.childNodes.length;
        } else if (!spec) {
          spec = draw(h('div'), 600, entry);
        }
        if (!tbox.hidden) tbox.replaceChildren(makeTable(spec));
      }
    };
    btn.addEventListener('click', () => {
      const toTable = tbox.hidden;
      tbox.hidden = !toTable; box.hidden = toTable; legend.hidden = toTable || !legend.childNodes.length;
      btn.setAttribute('aria-pressed', String(toTable));
      btn.textContent = toTable ? 'Chart' : 'Table';
      entry.render();
    });
    return entry;
  }
  function legendItems(entry, items) {
    for (const it of items) {
      entry.legend.append(h('span', {}, h('i', { class: it.shape || '', style: it.shape === 'dash' ? '' : `background:${it.color}` }), it.name));
    }
  }
  function tile(parent, label, value, sub) {
    const t = h('div', { class: 'tile' }, h('p', { class: 'tile-label', text: label }), h('p', { class: 'tile-value', text: value }),
      sub ? h('p', { class: 'tile-sub', text: sub }) : null);
    parent.append(t);
    return t;
  }
  function segmented(label, options, value, onChange) {
    const wrap = h('div', { class: 'filter' }, h('span', { class: 'filter-label', text: label }));
    const seg = h('div', { class: 'seg', role: 'group', 'aria-label': label });
    const buttons = options.map(([v, name]) => {
      const b = h('button', { type: 'button', 'aria-pressed': String(v === value), text: name });
      b.addEventListener('click', () => {
        buttons.forEach(x => x.setAttribute('aria-pressed', String(x === b)));
        onChange(v);
      });
      seg.append(b);
      return b;
    });
    wrap.append(seg);
    return wrap;
  }
  function selectBox(label, options, value, onChange) {
    const id = 'sel-' + Math.random().toString(36).slice(2, 8);
    const s = h('select', { id }, options.map(([v, name]) => h('option', { value: v, selected: v === value ? true : null, text: name })));
    s.addEventListener('change', () => onChange(s.value));
    return h('div', { class: 'filter' }, h('label', { class: 'filter-label', for: id, text: label }), s);
  }
  function section(parent, title, intro) {
    const s = h('div', { class: 'block' });
    if (title) s.append(h('h2', { class: 'section-title', text: title }));
    if (intro) s.append(h('p', { class: 'section-intro', text: intro }));
    parent.append(s);
    return s;
  }

  function foldCards(parent, label, children) {
    if (!children.length) return;
    const extra = h('details', { class: 'extra-analysis' });
    const grid = h('div', { class: 'grid' }, ...children);
    extra.append(h('summary', { text: label }), grid);
    parent.append(extra);
    extra.addEventListener('toggle', () => {
      if (extra.open) renderPanel(current);
    });
  }

  // ======================================================================= chart primitives
  function frame(box, width, height, m, label) {
    const svg = d3.select(box).append('svg')
      .attr('viewBox', `0 0 ${width} ${height}`).attr('width', width).attr('height', height)
      .attr('role', 'img').attr('aria-label', label || '');
    const g = svg.append('g').attr('transform', `translate(${m.l},${m.t})`);
    return { svg, g, iw: width - m.l - m.r, ih: height - m.t - m.b };
  }
  function colPath(x, y, w, hgt, r = 4) {           // column: rounded top, square at the baseline
    if (!(hgt > 0) || !(w > 0)) return '';
    r = Math.min(r, w / 2, hgt);
    return `M${x},${y + hgt}V${y + r}Q${x},${y} ${x + r},${y}H${x + w - r}Q${x + w},${y} ${x + w},${y + r}V${y + hgt}Z`;
  }
  function barPath(x, y, w, hgt, r = 4) {           // bar: rounded right end, square at the baseline
    if (!(hgt > 0) || !(w > 0)) return '';
    r = Math.min(r, hgt / 2, w);
    return `M${x},${y}H${x + w - r}Q${x + w},${y} ${x + w},${y + r}V${y + hgt - r}Q${x + w},${y + hgt} ${x + w - r},${y + hgt}H${x}Z`;
  }
  function hgrid(g, y, iw, ticks, fmt, P, labels = true) {
    g.append('g').selectAll('line').data(ticks).join('line')
      .attr('x1', 0).attr('x2', iw).attr('y1', d => Math.round(y(d)) + 0.5).attr('y2', d => Math.round(y(d)) + 0.5)
      .attr('stroke', P.grid);
    if (labels) g.append('g').selectAll('text').data(ticks).join('text')
      .attr('x', -8).attr('y', d => y(d)).attr('dy', '0.32em').attr('text-anchor', 'end').text(fmt);
  }
  function vgrid(g, x, ih, ticks, fmt, P, at = 'bottom') {
    let lastRight = -Infinity;
    ticks = ticks.filter(t => {
      const w = textWidth(String(fmt(t)), 11.5), cx = x(t);
      if (cx - w / 2 < lastRight + 8) return false;
      lastRight = cx + w / 2;
      return true;
    });
    g.append('g').selectAll('line').data(ticks).join('line')
      .attr('y1', 0).attr('y2', ih).attr('x1', d => Math.round(x(d)) + 0.5).attr('x2', d => Math.round(x(d)) + 0.5)
      .attr('stroke', P.grid);
    g.append('g').selectAll('text').data(ticks).join('text')
      .attr('x', d => x(d)).attr('y', at === 'bottom' ? ih + 16 : -8).attr('text-anchor', 'middle').text(fmt);
  }
  function hline(g, x1, x2, y, color) {
    g.append('line').attr('x1', x1).attr('x2', x2).attr('y1', Math.round(y) + 0.5).attr('y2', Math.round(y) + 0.5).attr('stroke', color);
  }
  function fit(str, maxW, size = 12, weight = 400) {   // shorten a label with an ellipsis so it fits maxW pixels
    str = String(str);
    if (textWidth(str, size, weight) <= maxW) return str;
    let t = str;
    while (t.length > 3 && textWidth(t + '…', size, weight) > maxW) t = t.slice(0, -1);
    return t.trimEnd() + '…';
  }
  // A right-aligned row label: one line if it fits, else two lines when the row is tall enough, else an ellipsis.
  function rowLabel(g, str, x, yMid, maxW, rowH, cls, size = 12, weight = 400) {
    str = String(str);
    const t = g.append('text').attr('x', x).attr('y', yMid).attr('text-anchor', 'end').attr('class', cls).style('font-size', size + 'px');
    if (textWidth(str, size, weight) <= maxW) return t.attr('dy', '0.32em').text(str);
    const lh = size + 1, words = str.split(' ');
    if (rowH >= 2 * lh + 2) {
      for (let i = words.length - 1; i > 0; i--) {
        const a = words.slice(0, i).join(' ');
        if (textWidth(a, size, weight) <= maxW) {
          t.append('tspan').attr('x', x).attr('y', yMid - lh / 2).attr('dy', '0.32em').text(a);
          t.append('tspan').attr('x', x).attr('y', yMid + lh / 2).attr('dy', '0.32em').text(fit(words.slice(i).join(' '), maxW, size, weight));
          return t;
        }
      }
    }
    return t.attr('dy', '0.32em').text(fit(str, maxW, size, weight));
  }
  function wrapText(textSel, width) {
    textSel.each(function () {
      const t = d3.select(this), words = t.text().split(/\s+/).filter(Boolean), x = t.attr('x'), y = t.attr('y');
      const lines = []; let line = [];
      for (const w of words) {
        line.push(w);
        if (textWidth(line.join(' ')) > width && line.length > 1) { line.pop(); lines.push(line.join(' ')); line = [w]; }
      }
      lines.push(line.join(' '));
      t.text(null);
      lines.slice(0, 3).forEach((l, i) => t.append('tspan').attr('x', x).attr('y', y).attr('dy', `${i * 1.15}em`).text(l));
    });
  }
  function whisker(g, x, y1, y2, cap, color, vertical = true) {
    const p = vertical ? `M${x},${y1}V${y2}M${x - cap},${y1}H${x + cap}M${x - cap},${y2}H${x + cap}`
      : `M${y1},${x}H${y2}M${y1},${x - cap}V${x + cap}M${y2},${x - cap}V${x + cap}`;
    return g.append('path').attr('d', p).attr('stroke', color).attr('stroke-width', 1.25).attr('fill', 'none');
  }

  // ---------------------------------------------------------------- vertical columns with optional CIs
  function columns(box, width, o) {
    const P = palette();
    const data = o.data.map((d, i) => ({ ...d, i }));
    const H = o.height || 280;
    const m = { t: 22, r: 10, b: o.bottom || 44, l: o.left || 54 };
    const f = frame(box, width, H, m, o.label);
    const x = d3.scaleBand().domain(data.map(d => d.i)).range([0, f.iw]).padding(0.25);
    const maxV = d3.max(data, d => Math.max(isNum(d.hi) ? d.hi : d.value, d.value)) || 1;
    const y = d3.scaleLinear().domain([0, Math.max(maxV, o.ref ? o.ref.value : 0) * 1.12]).nice(4).range([f.ih, 0]);
    hgrid(f.g, y, f.iw, y.ticks(4), o.axisFmt || o.fmt, P);
    const bw = Math.min(o.barMax || 24, x.bandwidth());
    const bx = d => x(d.i) + (x.bandwidth() - bw) / 2;
    const bars = f.g.append('g').selectAll('path').data(data).join('path')
      .attr('d', d => colPath(bx(d), y(d.value), bw, f.ih - y(d.value))).attr('fill', d => d.color || P.s1);
    data.filter(d => isNum(d.lo) && isNum(d.hi)).forEach(d => whisker(f.g, bx(d) + bw / 2, y(d.lo), y(d.hi), 3, P.ink2).attr('opacity', 0.85));
    if (o.ref && isNum(o.ref.value)) {
      const yr = y(o.ref.value);
      f.g.append('line').attr('x1', 0).attr('x2', f.iw).attr('y1', yr).attr('y2', yr)
        .attr('stroke', P.ink2).attr('stroke-dasharray', '4 4').attr('stroke-width', 1.25);
      f.g.append('text').attr('x', 2).attr('y', yr - 6).attr('class', 't-small halo').text(o.ref.label);
    }
    if (o.showValues !== false) {
      f.g.append('g').selectAll('text').data(data).join('text')
        .attr('x', d => bx(d) + bw / 2).attr('y', d => y(Math.max(d.value, isNum(d.hi) ? d.hi : d.value)) - 6)
        .attr('text-anchor', 'middle').attr('class', d => (d.strong ? 't-strong' : 't-ink') + ' halo').text(d => o.fmt(d.value));
    }
    const labels = f.g.append('g').selectAll('text').data(data).join('text')
      .attr('x', d => x(d.i) + x.bandwidth() / 2).attr('y', f.ih + 16).attr('text-anchor', 'middle').text(d => d.label);
    wrapText(labels, Math.max(40, x.step() - 4));
    hline(f.g, 0, f.iw, f.ih, P.axis);
    const hit = f.g.append('g').selectAll('rect').data(data).join('rect').attr('class', 'hit')
      .attr('x', d => x(d.i) - x.step() * x.paddingInner() / 2).attr('width', x.step()).attr('y', 0).attr('height', f.ih)
      .attr('aria-label', d => `${d.label}: ${o.fmt(d.value)}`);
    bindTip(hit, d => o.tip ? o.tip(d) : { title: d.label, rows: [{ value: o.fmt(d.value), label: o.valueName || '' }] },
      (el, d, on) => bars.filter(b => b.i === d.i).attr('opacity', on ? 0.78 : 1));
    return f;
  }

  // ---------------------------------------------------------------- horizontal bars (ranked list)
  function hbars(box, width, o) {
    const P = palette();
    const data = o.data.map((d, i) => ({ ...d, i }));
    const labelW = Math.min(width * 0.42, d3.max(data, d => textWidth(d.label, 12)) + 14);
    const valW = d3.max(data, d => textWidth(o.fmt(d.value), 11.5)) + 12;
    const rowH = o.rowH || 22;
    const m = { t: o.ref ? 30 : 10, r: valW, b: 26, l: labelW };
    const H = m.t + m.b + rowH * data.length;
    const f = frame(box, width, H, m, o.label);
    const maxV = d3.max(data, d => Math.max(isNum(d.hi) ? d.hi : d.value, d.value)) || 1;
    const x = d3.scaleLinear().domain([0, Math.max(maxV, o.ref ? o.ref.value : 0) * 1.04]).nice(4).range([0, f.iw]);
    vgrid(f.g, x, data.length * rowH, x.ticks(4), o.axisFmt || o.fmt, P);
    const bh = Math.min(o.barH || 12, rowH - 6);
    const yb = d => d.i * rowH + (rowH - bh) / 2;
    const anyHi = data.some(d => d.highlight);
    const bars = f.g.append('g').selectAll('path').data(data).join('path')
      .attr('d', d => barPath(0, yb(d), x(d.value), bh)).attr('fill', d => d.color || (anyHi ? (d.highlight ? P.s1 : P.gray) : P.s1));
    data.filter(d => isNum(d.lo) && isNum(d.hi)).forEach(d => whisker(f.g, yb(d) + bh / 2, x(d.lo), x(d.hi), 3, P.ink2, false).attr('opacity', 0.8));
    f.g.append('g').selectAll('text').data(data).join('text')
      .attr('x', -8).attr('y', d => yb(d) + bh / 2).attr('dy', '0.32em').attr('text-anchor', 'end')
      .attr('class', d => d.highlight ? 't-strong' : 't-ink').style('font-size', '12px').text(d => fit(d.label, labelW - 12, 12, d.highlight ? 600 : 400));
    f.g.append('g').selectAll('text').data(data).join('text')
      .attr('x', d => x(Math.max(d.value, isNum(d.hi) ? d.hi : d.value)) + 6).attr('y', d => yb(d) + bh / 2).attr('dy', '0.32em')
      .attr('class', d => d.highlight ? 't-strong' : null).text(d => o.fmt(d.value));
    if (o.ref && isNum(o.ref.value)) {
      const xr = Math.round(x(o.ref.value)) + 0.5;
      f.g.append('line').attr('x1', xr).attr('x2', xr).attr('y1', -6).attr('y2', data.length * rowH)
        .attr('stroke', P.ink2).attr('stroke-dasharray', '4 4').attr('stroke-width', 1.25);
      f.g.append('text').attr('x', xr).attr('y', -12).attr('text-anchor', xr > f.iw * 0.7 ? 'end' : 'middle').attr('class', 't-small').text(o.ref.label);
    }
    const hit = f.g.append('g').selectAll('rect').data(data).join('rect').attr('class', 'hit')
      .attr('x', -labelW).attr('width', width).attr('y', d => d.i * rowH).attr('height', rowH)
      .attr('aria-label', d => `${d.label}: ${o.fmt(d.value)}`);
    bindTip(hit, d => o.tip ? o.tip(d) : { title: d.label, rows: [{ value: o.fmt(d.value), label: o.valueName || '' }] },
      (el, d, on) => bars.filter(b => b.i === d.i).attr('opacity', on ? 0.78 : 1));
    if (o.onClick) hit.style('cursor', 'pointer').on('click', (e, d) => o.onClick(d)).on('keydown', (e, d) => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); o.onClick(d); } });
    return f;
  }

  // ---------------------------------------------------------------- lines over categories, with CI bands
  function lines(box, width, o, entry) {
    const P = palette();
    const n = o.xLabels.length;
    const H = o.height || 280;
    const endW = o.endLabels === false ? 12 : 52;
    const m = { t: 16, r: endW, b: 44, l: o.left || 54 };
    const f = frame(box, width, H, m, o.label);
    const x = d3.scalePoint().domain(d3.range(n)).range([0, f.iw]).padding(0.25);
    const all = o.series.flatMap(s => s.values.flatMap(v => [v.y, isNum(v.hi) ? v.hi : v.y]));
    const y = d3.scaleLinear().domain([o.yMin ?? 0, (o.yMax ?? d3.max(all)) * 1.08]).nice(4).range([f.ih, 0]);
    hgrid(f.g, y, f.iw, y.ticks(4), o.axisFmt || o.fmt, P);
    hline(f.g, 0, f.iw, f.ih, P.axis);
    const xl = f.g.append('g').selectAll('text').data(o.xLabels).join('text')
      .attr('x', (d, i) => x(i)).attr('y', f.ih + 16).attr('text-anchor', 'middle').text(d => d);
    wrapText(xl, Math.max(40, x.step() - 6));
    for (const s of o.series) {
      const band = d3.area().x((v, i) => x(i)).y0(v => y(v.lo)).y1(v => y(v.hi));
      if (s.values.every(v => isNum(v.lo) && isNum(v.hi))) f.g.append('path').attr('d', band(s.values)).attr('fill', s.color).attr('opacity', 0.12);
      f.g.append('path').attr('d', d3.line().x((v, i) => x(i)).y(v => y(v.y))(s.values))
        .attr('fill', 'none').attr('stroke', s.color).attr('stroke-width', 2).attr('stroke-linejoin', 'round').attr('stroke-linecap', 'round');
      f.g.append('g').selectAll('circle').data(s.values).join('circle')
        .attr('cx', (v, i) => x(i)).attr('cy', v => y(v.y)).attr('r', 4).attr('fill', s.color).attr('stroke', P.surface).attr('stroke-width', 2);
    }
    if (o.endLabels !== false) {                       // value at each line's end, nudged apart if close
      const ends = o.series.map(s => ({ s, v: s.values[n - 1], py: y(s.values[n - 1].y) })).sort((a, b) => a.py - b.py);
      for (let i = 1; i < ends.length; i++) if (ends[i].py - ends[i - 1].py < 13) { const mid = (ends[i].py + ends[i - 1].py) / 2; ends[i - 1].py = mid - 6.5; ends[i].py = mid + 6.5; }
      ends.forEach(e => f.g.append('text').attr('x', x(n - 1) + 9).attr('y', e.py).attr('dy', '0.32em').attr('class', 't-ink').text(o.fmt(e.v.y)));
    }
    if (entry) legendItems(entry, o.series.map(s => ({ name: s.name, color: s.color, shape: 'line' })));
    // crosshair: snaps to the nearest category and lists every series there
    const cross = f.g.append('line').attr('y1', 0).attr('y2', f.ih).attr('stroke', P.ink2).attr('stroke-width', 1).attr('opacity', 0);
    const overlay = f.g.append('rect').attr('class', 'hit').attr('width', f.iw).attr('height', f.ih).attr('tabindex', 0)
      .attr('aria-label', o.label || 'chart');
    let cur = -1;
    const show = (i, anchor) => {
      cur = i;
      cross.attr('x1', x(i)).attr('x2', x(i)).attr('opacity', 0.6);
      showTip(anchor, {
        title: o.xLabels[i], rows: o.series.map(s => ({ color: s.color, value: o.fmt(s.values[i].y), label: s.name })),
        note: o.tipNote ? o.tipNote(i) : (o.series[0].values[i].lo !== undefined ? '95% confidence band shaded' : null)
      });
    };
    overlay.on('pointermove pointerenter', e => { const [px] = d3.pointer(e); const i = d3.minIndex(d3.range(n), k => Math.abs(x(k) - px)); show(i, e); })
      .on('pointerleave', () => { cross.attr('opacity', 0); hideTip(); })
      .on('focus', function () { show(cur < 0 ? 0 : cur, this); })
      .on('blur', () => { cross.attr('opacity', 0); hideTip(); })
      .on('keydown', function (e) {
        if (e.key === 'ArrowRight' || e.key === 'ArrowLeft') { e.preventDefault(); show(Math.max(0, Math.min(n - 1, (cur < 0 ? 0 : cur) + (e.key === 'ArrowRight' ? 1 : -1))), this); }
      });
    return f;
  }

  // ---------------------------------------------------------------- curves over a numeric (log) axis
  function curves(box, width, o, entry) {
    const P = palette();
    const H = o.height || 240;
    const m = { t: 14, r: 16, b: 40, l: o.left || 58 };
    const f = frame(box, width, H, m, o.label);
    const xs = o.series.flatMap(s => s.points.map(p => p.x));
    const x = (o.xLog ? d3.scaleLog() : d3.scaleLinear()).domain(o.xDomain || d3.extent(xs)).range([0, f.iw]);
    const ys = o.series.flatMap(s => s.points.flatMap(p => [p.y, isNum(p.hi) ? p.hi : p.y]));
    const y = d3.scaleLinear().domain([o.yMin ?? 0, (o.yMax ?? d3.max(ys)) * (o.yMax ? 1 : 1.08)]).nice(4).range([f.ih, 0]);
    hgrid(f.g, y, f.iw, y.ticks(4), o.axisFmt || o.fmt, P);
    const xt = o.xTicks || x.ticks(5);
    f.g.append('g').selectAll('text').data(xt).join('text').attr('x', d => x(d)).attr('y', f.ih + 16).attr('text-anchor', 'middle').text(o.xFmt);
    if (o.xTitle) f.g.append('text').attr('x', f.iw / 2).attr('y', f.ih + 34).attr('text-anchor', 'middle').attr('class', 't-small').text(o.xTitle);
    hline(f.g, 0, f.iw, f.ih, P.axis);
    if (o.diagonal) f.g.append('line').attr('x1', x(x.domain()[0])).attr('y1', y(y.domain()[0])).attr('x2', x(x.domain()[1])).attr('y2', y(Math.min(y.domain()[1], x.domain()[1])))
      .attr('stroke', P.ink2).attr('stroke-dasharray', '4 4').attr('stroke-width', 1.25);
    for (const s of o.series) {
      if (s.points.every(p => isNum(p.lo) && isNum(p.hi))) f.g.append('path')
        .attr('d', d3.area().x(p => x(p.x)).y0(p => y(p.lo)).y1(p => y(p.hi))(s.points)).attr('fill', s.color).attr('opacity', 0.12);
      if (!s.dotsOnly) f.g.append('path').attr('d', d3.line().x(p => x(p.x)).y(p => y(p.y))(s.points))
        .attr('fill', 'none').attr('stroke', s.color).attr('stroke-width', s.width || 2).attr('stroke-dasharray', s.dash || null)
        .attr('stroke-linejoin', 'round').attr('stroke-linecap', 'round');
      if (s.dots || s.dotsOnly) f.g.append('g').selectAll('circle').data(s.points).join('circle').attr('cx', p => x(p.x)).attr('cy', p => y(p.y))
        .attr('r', 4.5).attr('fill', s.color).attr('stroke', P.surface).attr('stroke-width', 2);
    }
    if (entry && o.legend !== false) legendItems(entry, o.series.filter(s => !s.noLegend).map(s => ({ name: s.name, color: s.color, shape: s.dotsOnly ? 'dot' : 'line' })));
    const marker = f.g.append('g');
    function setMarker(xv) {
      marker.selectAll('*').remove();
      if (!isNum(xv)) return;
      marker.append('line').attr('x1', x(xv)).attr('x2', x(xv)).attr('y1', 0).attr('y2', f.ih).attr('stroke', P.ink2).attr('stroke-width', 1);
      for (const s of o.series) {
        const yv = interp(s.points, xv, o.xLog);
        if (isNum(yv)) marker.append('circle').attr('cx', x(xv)).attr('cy', y(yv)).attr('r', 4.5).attr('fill', s.color).attr('stroke', P.surface).attr('stroke-width', 2);
      }
    }
    setMarker(o.marker);
    const cross = f.g.append('line').attr('y1', 0).attr('y2', f.ih).attr('stroke', P.ink2).attr('opacity', 0);
    const overlay = f.g.append('rect').attr('class', 'hit').attr('width', f.iw).attr('height', f.ih).attr('tabindex', 0).attr('aria-label', o.label || 'chart');
    const showAt = (xv, anchor) => {
      cross.attr('x1', x(xv)).attr('x2', x(xv)).attr('opacity', 0.5);
      showTip(anchor, { title: o.xFmtLong ? o.xFmtLong(xv) : o.xFmt(xv), rows: o.series.filter(s => !s.noLegend).map(s => ({ color: s.color, value: o.fmt(interp(s.points, xv, o.xLog)), label: s.name })) });
    };
    overlay.on('pointermove pointerenter', e => { const [px] = d3.pointer(e); showAt(x.invert(Math.max(0, Math.min(f.iw, px))), e); })
      .on('pointerleave', () => { cross.attr('opacity', 0); hideTip(); })
      .on('focus', function () { showAt(o.marker || x.domain()[0], this); })
      .on('blur', () => { cross.attr('opacity', 0); hideTip(); });
    return { ...f, x, y, setMarker };
  }
  function interp(points, xv, log) {
    const p = points.slice().sort((a, b) => a.x - b.x);
    if (xv <= p[0].x) return p[0].y;
    if (xv >= p[p.length - 1].x) return p[p.length - 1].y;
    for (let i = 1; i < p.length; i++) {
      if (xv <= p[i].x) {
        const a = log ? Math.log(p[i - 1].x) : p[i - 1].x, b = log ? Math.log(p[i].x) : p[i].x, t = ((log ? Math.log(xv) : xv) - a) / (b - a);
        return p[i - 1].y + t * (p[i].y - p[i - 1].y);
      }
    }
    return NaN;
  }

  // ---------------------------------------------------------------- stacked horizontal bars (parts of a whole)
  function stacked(box, width, o, entry) {
    const P = palette();
    const rows = o.rows.map((r, i) => ({ ...r, i }));
    const labelW = Math.min(width * 0.36, d3.max(rows, r => textWidth(r.label, 12, r.strong ? 600 : 400)) + 14);
    const rowH = o.rowH || 34, bh = Math.min(24, rowH - 8);
    const m = { t: 6, r: o.mode === 'abs' ? 70 : 12, b: 24, l: labelW };
    const H = m.t + m.b + rowH * rows.length;
    const f = frame(box, width, H, m, o.label);
    const totals = rows.map(r => d3.sum(o.keys, k => r.parts[k.key] || 0));
    const x = d3.scaleLinear().domain([0, o.mode === 'abs' ? d3.max(totals) * 1.02 : 100]).nice(o.mode === 'abs' ? 4 : 5).range([0, f.iw]);
    vgrid(f.g, x, rows.length * rowH, x.ticks(o.mode === 'abs' ? 4 : 5), o.axisFmt || (v => v + '%'), P);
    rows.forEach((r, ri) => {
      const tot = totals[ri];
      let acc = 0;
      const y0 = ri * rowH + (rowH - bh) / 2;
      o.keys.forEach((k, ki) => {
        const v = r.parts[k.key] || 0;
        const share = o.mode === 'abs' ? v : (tot > 0 ? v / tot * 100 : 0);
        const x0 = x(acc), x1 = x(acc + share);
        acc += share;
        const wpx = Math.max(0, x1 - x0 - (ki < o.keys.length - 1 ? 2 : 0));
        if (wpx <= 0) return;
        const last = ki === o.keys.length - 1 || o.keys.slice(ki + 1).every(kk => !(r.parts[kk.key] > 0));
        const seg = f.g.append('path').attr('d', last ? barPath(x0, y0, wpx, bh) : `M${x0},${y0}h${wpx}v${bh}h${-wpx}Z`).attr('fill', k.color);
        const label = o.mode === 'abs' ? o.fmt(v) : pct(share, share < 10 ? 1 : 0);
        if (textWidth(label, 11.5) + 10 < wpx) f.g.append('text').attr('x', x0 + 6).attr('y', y0 + bh / 2).attr('dy', '0.32em')
          .style('fill', inkOn(k.color)).style('font-size', '11.5px').attr('pointer-events', 'none').text(label);
        const hit = f.g.append('rect').attr('class', 'hit').attr('x', x0).attr('width', Math.max(wpx, 6)).attr('y', y0 - 3).attr('height', bh + 6).datum({ r, k, v, share });
        bindTip(hit, d => ({ title: d.r.label, rows: [{ color: d.k.color, value: o.mode === 'abs' ? o.fmt(d.v) : pct(d.share), label: d.k.name }] }),
          (el, d, on) => seg.attr('opacity', on ? 0.8 : 1));
      });
      if (o.mode === 'abs') f.g.append('text').attr('x', x(tot) + 6).attr('y', y0 + bh / 2).attr('dy', '0.32em').attr('class', 't-ink').text(o.fmt(tot));
    });
    const lg = f.g.append('g');
    rows.forEach(r => rowLabel(lg, r.label, -8, r.i * rowH + rowH / 2, labelW - 12, rowH, r.strong ? 't-strong' : 't-ink', 12, r.strong ? 600 : 400));
    if (entry) legendItems(entry, o.keys.map(k => ({ name: k.name, color: k.color })));
    return f;
  }

  // ---------------------------------------------------------------- grouped columns (2-3 series per category)
  function grouped(box, width, o, entry) {
    const P = palette();
    const H = o.height || 280;
    const m = { t: 18, r: 10, b: o.bottom || 44, l: o.left || 52 };
    const f = frame(box, width, H, m, o.label);
    const x0 = d3.scaleBand().domain(o.categories.map((c, i) => i)).range([0, f.iw]).padding(0.22);
    const maxV = d3.max(o.categories, c => d3.max(o.keys, k => Math.max(c.values[k.key] ?? 0, c.hi ? c.hi[k.key] ?? 0 : 0))) || 1;
    const y = d3.scaleLinear().domain([0, Math.min(o.yCap || Infinity, maxV * 1.1)]).nice(4).range([f.ih, 0]);
    hgrid(f.g, y, f.iw, y.ticks(4), o.axisFmt || o.fmt, P);
    const nk = o.keys.length;
    const bw = Math.max(3, Math.min(o.barMax || 20, (x0.bandwidth() - 2 * (nk - 1)) / nk));
    const groupW = bw * nk + 2 * (nk - 1);
    o.categories.forEach((c, ci) => {
      const gx = x0(ci) + (x0.bandwidth() - groupW) / 2;
      o.keys.forEach((k, ki) => {
        const v = c.values[k.key];
        if (!isNum(v)) return;
        const bx = gx + ki * (bw + 2);
        const bar = f.g.append('path').attr('d', colPath(bx, y(v), bw, f.ih - y(v))).attr('fill', k.color);
        if (c.lo && c.hi && isNum(c.lo[k.key])) whisker(f.g, bx + bw / 2, y(c.lo[k.key]), y(c.hi[k.key]), 2, P.ink2).attr('opacity', 0.8);
        const hit = f.g.append('rect').attr('class', 'hit').attr('x', bx - 1).attr('width', bw + 2).attr('y', 0).attr('height', f.ih).datum({ c, k, v });
        bindTip(hit, d => ({ title: d.c.label, rows: [{ color: d.k.color, value: o.fmt(d.v), label: d.k.name }] }), (el, d, on) => bar.attr('opacity', on ? 0.78 : 1));
      });
    });
    const labels = f.g.append('g').selectAll('text').data(o.categories).join('text')
      .attr('x', (c, i) => x0(i) + x0.bandwidth() / 2).attr('y', f.ih + 16).attr('text-anchor', 'middle').text(c => c.label);
    wrapText(labels, Math.max(36, x0.step() - 4));
    hline(f.g, 0, f.iw, f.ih, P.axis);
    if (entry) legendItems(entry, o.keys.map(k => ({ name: k.name, color: k.color })));
    return f;
  }

  // ---------------------------------------------------------------- grouped horizontal bars
  function groupedH(box, width, o, entry) {
    const P = palette();
    const nk = o.keys.length, bh = o.barH || 7, gap = 2;
    const rowH = nk * bh + (nk - 1) * gap + 14;
    const labelW = Math.min(width * 0.36, d3.max(o.rows, r => textWidth(r.label, 12)) + 14);
    const m = { t: 6, r: 44, b: 26, l: labelW };
    const H = m.t + m.b + rowH * o.rows.length;
    const f = frame(box, width, H, m, o.label);
    const maxV = d3.max(o.rows, r => d3.max(o.keys, k => r.values[k.key] ?? 0));
    const x = d3.scaleLinear().domain([0, maxV * 1.05]).nice(6).range([0, f.iw]);
    vgrid(f.g, x, o.rows.length * rowH, x.ticks(6), o.axisFmt || o.fmt, P);
    o.rows.forEach((r, ri) => {
      const y0 = ri * rowH + 7;
      o.keys.forEach((k, ki) => {
        const v = r.values[k.key];
        if (!isNum(v)) return;
        const yy = y0 + ki * (bh + gap);
        const bar = f.g.append('path').attr('d', barPath(0, yy, x(v), bh, 3)).attr('fill', k.color);
        const hit = f.g.append('rect').attr('class', 'hit').attr('x', 0).attr('width', Math.max(x(v), 8)).attr('y', yy - 1).attr('height', bh + 2).datum({ r, k, v });
        bindTip(hit, d => ({ title: d.r.label, rows: o.keys.map(kk => ({ color: kk.color, value: o.fmt(d.r.values[kk.key]), label: kk.name })) }), (el, d, on) => bar.attr('opacity', on ? 0.78 : 1));
      });
      rowLabel(f.g, r.label, -8, y0 + (nk * bh + (nk - 1) * gap) / 2, labelW - 12, rowH, 't-ink');
    });
    if (entry) legendItems(entry, o.keys.map(k => ({ name: k.name, color: k.color })));
    return f;
  }

  // ---------------------------------------------------------------- dot + whisker rows (estimates with CIs)
  function dots(box, width, o) {
    const P = palette();
    const data = o.data.map((d, i) => ({ ...d, i }));
    const labelW = Math.min(width * 0.46, d3.max(data, d => textWidth(d.label, 12, d.strong ? 600 : 400)) + 14);
    const long = data.some(d => textWidth(d.label, 12, d.strong ? 600 : 400) > labelW - 12);
    const rowH = long ? Math.max(o.rowH || 26, 32) : (o.rowH || 26);
    const m = { t: 8, r: 18, b: o.xTitle ? 42 : 28, l: labelW };
    const H = m.t + m.b + rowH * data.length;
    const f = frame(box, width, H, m, o.label);
    const lo = d3.min(data, d => isNum(d.lo) ? d.lo : d.est), hi = d3.max(data, d => isNum(d.hi) ? d.hi : d.est);
    let x;
    if (o.log) {
      const a = Math.min(lo, o.ref ?? 1) * 0.92, b = Math.max(hi, o.ref ?? 1) * 1.08;
      x = d3.scaleLog().domain([a, b]).range([0, f.iw]);
    } else {
      const pad = (hi - lo) * 0.08 || 0.1;
      x = d3.scaleLinear().domain([Math.min(lo - pad, o.ref ?? lo), Math.max(hi + pad, o.ref ?? hi)]).nice(5).range([0, f.iw]);
    }
    const dom = x.domain();
    const ticks = o.ticks || (o.log ? [0.25, 0.5, 0.75, 1, 1.25, 1.5, 2, 3, 4].filter(t => t >= dom[0] && t <= dom[1]) : x.ticks(5));
    vgrid(f.g, x, data.length * rowH, ticks, o.axisFmt || (v => nf(v, 2)), P);
    if (o.xTitle) f.g.append('text').attr('x', f.iw / 2).attr('y', data.length * rowH + 34).attr('text-anchor', 'middle').attr('class', 't-small').text(o.xTitle);
    if (isNum(o.ref)) {
      const xr = Math.round(x(o.ref)) + 0.5;
      f.g.append('line').attr('x1', xr).attr('x2', xr).attr('y1', 0).attr('y2', data.length * rowH).attr('stroke', P.ink2).attr('stroke-width', 1.25);
    }
    data.forEach(d => {
      const cy = d.i * rowH + rowH / 2;
      const sig = isNum(d.lo) && isNum(d.hi) && isNum(o.ref) ? (d.lo > o.ref || d.hi < o.ref) : true;
      const col = d.color || (sig ? P.s1 : P.muted);
      if (isNum(d.lo) && isNum(d.hi)) f.g.append('line').attr('x1', x(d.lo)).attr('x2', x(d.hi)).attr('y1', cy).attr('y2', cy).attr('stroke', col).attr('stroke-width', 2).attr('stroke-linecap', 'round');
      f.g.append('circle').attr('cx', x(d.est)).attr('cy', cy).attr('r', 5).attr('fill', col).attr('stroke', P.surface).attr('stroke-width', 2);
    });
    const lg = f.g.append('g');
    data.forEach(d => rowLabel(lg, d.label, -8, d.i * rowH + rowH / 2, labelW - 12, rowH, d.strong ? 't-strong' : 't-ink', 12, d.strong ? 600 : 400));
    const hit = f.g.append('g').selectAll('rect').data(data).join('rect').attr('class', 'hit').attr('x', -labelW).attr('width', width)
      .attr('y', d => d.i * rowH).attr('height', rowH).attr('aria-label', d => `${d.label}: ${o.fmt(d.est)}`);
    bindTip(hit, d => ({ title: d.label, rows: [{ value: o.fmt(d.est), label: o.valueName || '' }], note: isNum(d.lo) ? `95% CI ${o.fmt(d.lo)} to ${o.fmt(d.hi)}` : null }));
    return f;
  }

  // ---------------------------------------------------------------- box plot on a log scale
  function boxes(box, width, o, entry) {
    const P = palette();
    const data = o.data.map((d, i) => ({ ...d, i }));
    const H = o.height || 300;
    const m = { t: 16, r: 12, b: 44, l: 62 };
    const f = frame(box, width, H, m, o.label);
    const x = d3.scaleBand().domain(data.map(d => d.i)).range([0, f.iw]).padding(0.35);
    const y = d3.scaleLog().domain([Math.max(10, d3.min(data, d => d.p10) * 0.7), d3.max(data, d => d.p90) * 1.6]).range([f.ih, 0]);
    const ticks = [10, 30, 100, 300, 1000, 3000, 10000, 30000, 100000, 300000].filter(t => t >= y.domain()[0] && t <= y.domain()[1]);
    hgrid(f.g, y, f.iw, ticks, rsTick, P);
    const bw = Math.min(28, x.bandwidth());
    data.forEach(d => {
      const cx = x(d.i) + x.bandwidth() / 2;
      f.g.append('line').attr('x1', cx).attr('x2', cx).attr('y1', y(d.p10)).attr('y2', y(d.p90)).attr('stroke', P.ink2).attr('stroke-width', 1.25);
      [d.p10, d.p90].forEach(v => f.g.append('line').attr('x1', cx - 6).attr('x2', cx + 6).attr('y1', y(v)).attr('y2', y(v)).attr('stroke', P.ink2).attr('stroke-width', 1.25));
      f.g.append('rect').attr('x', cx - bw / 2).attr('width', bw).attr('y', y(d.p75)).attr('height', Math.max(1, y(d.p25) - y(d.p75))).attr('rx', 4).attr('fill', P.s1).attr('opacity', 0.28);
      f.g.append('line').attr('x1', cx - bw / 2).attr('x2', cx + bw / 2).attr('y1', y(d.p50)).attr('y2', y(d.p50)).attr('stroke', P.s1).attr('stroke-width', 2.5);
      f.g.append('circle').attr('cx', cx).attr('cy', y(d.mean)).attr('r', 4.5).attr('fill', P.s2).attr('stroke', P.surface).attr('stroke-width', 2);
    });
    const labels = f.g.append('g').selectAll('text').data(data).join('text').attr('x', d => x(d.i) + x.bandwidth() / 2).attr('y', f.ih + 16).attr('text-anchor', 'middle').text(d => d.label);
    wrapText(labels, Math.max(40, x.step() - 4));
    hline(f.g, 0, f.iw, f.ih, P.axis);
    const hit = f.g.append('g').selectAll('rect').data(data).join('rect').attr('class', 'hit')
      .attr('x', d => x(d.i) - x.step() * x.paddingInner() / 2).attr('width', x.step()).attr('y', 0).attr('height', f.ih)
      .attr('aria-label', d => `${d.label}: median ${rs(d.p50)}`);
    bindTip(hit, d => ({
      title: d.label, rows: [{ value: rs(d.p50), label: 'median' }, { value: `${rs(d.p25)} to ${rs(d.p75)}`, label: 'middle half' },
        { value: `${rs(d.p10)} to ${rs(d.p90)}`, label: '10th to 90th percentile' }, { value: rs(d.mean), label: 'average', color: P.s2 }],
      note: d.small ? 'Fewer than 100 buyers in the sample: treat with caution' : `${nf(d.n)} buying households in the sample`
    }));
    if (entry) legendItems(entry, [{ name: 'Middle half of buyers', color: P.s1 + '55' }, { name: 'Median', color: P.s1, shape: 'line' }, { name: 'Average', color: P.s2, shape: 'dot' }]);
    return f;
  }

  // ---------------------------------------------------------------- correlation heatmap (lower triangle)
  function heatmap(box, width, o) {
    const P = palette();
    const labels = o.labels, n = labels.length - 1;   // rows 2..N against columns 1..N-1
    const rowLabels = labels.slice(1), colLabels = labels.slice(0, -1);
    const labelW = Math.min(width * 0.34, d3.max(rowLabels, l => textWidth(l, 12)) + 12);
    const cell = Math.max(18, Math.min(46, (width - labelW - 16) / n));
    const bottom = Math.min(150, d3.max(colLabels, l => textWidth(l, 11.5)) * 0.72 + 24);
    const m = { t: 8, r: 8, b: bottom, l: labelW };
    const W = m.l + m.r + cell * n, H = m.t + m.b + cell * n;
    const f = frame(box, Math.max(width, W), H, m, o.label);
    const color = d3.scaleLinear().domain([-1, 0, 1]).range([P.divNeg, P.divMid, P.divPos]).interpolate(d3.interpolateRgb).clamp(true);
    const cells = o.cells.filter(c => c.j < c.i);       // lower triangle; the diagonal is always 1
    const g = f.g.append('g');
    g.selectAll('rect').data(cells).join('rect').attr('x', c => c.j * cell + 1).attr('y', c => (c.i - 1) * cell + 1)
      .attr('width', cell - 2).attr('height', cell - 2).attr('rx', 3).attr('fill', c => color(c.r));
    if (cell >= 30) g.selectAll('text').data(cells).join('text').attr('x', c => c.j * cell + cell / 2).attr('y', c => (c.i - 1) * cell + cell / 2)
      .attr('dy', '0.32em').attr('text-anchor', 'middle').style('font-size', '10.5px').style('fill', c => inkOn(color(c.r)))
      .attr('pointer-events', 'none').text(c => nf(c.r, 2).replace('-', '−'));
    f.g.append('g').selectAll('text').data(rowLabels).join('text').attr('x', -8).attr('y', (l, i) => i * cell + cell / 2).attr('dy', '0.32em')
      .attr('text-anchor', 'end').attr('class', 't-ink').style('font-size', '12px').text(l => l);
    f.g.append('g').selectAll('text').data(colLabels).join('text')
      .attr('transform', (l, i) => `translate(${i * cell + cell / 2},${n * cell + 8}) rotate(-40)`).attr('text-anchor', 'end').text(l => l);
    const hit = g.append('g').selectAll('rect').data(cells).join('rect').attr('class', 'hit').attr('x', c => c.j * cell).attr('y', c => (c.i - 1) * cell).attr('width', cell).attr('height', cell);
    bindTip(hit, c => ({ title: `${labels[c.i]} and ${labels[c.j]}`, rows: [{ value: nf(c.r, 2).replace('-', '−'), label: 'correlation' }], note: c.r > 0.3 ? 'Tend to rise together' : c.r < -0.3 ? 'Tend to move in opposite directions' : 'Weak relationship' }));
    return f;
  }

  // ======================================================================= State tile map
  const STATE_CODES = {
    'Andaman & Nicobar Islands': 'AN', 'Andhra Pradesh': 'AP', 'Arunachal Pradesh': 'AR', 'Assam': 'AS', 'Bihar': 'BR',
    'Chandigarh': 'CH', 'Chhattisgarh': 'CG', 'Dadra & Nagar Haveli and Daman & Diu': 'DD', 'Delhi': 'DL', 'Goa': 'GA',
    'Gujarat': 'GJ', 'Haryana': 'HR', 'Himachal Pradesh': 'HP', 'Jammu & Kashmir': 'JK', 'Jharkhand': 'JH', 'Karnataka': 'KA',
    'Kerala': 'KL', 'Ladakh': 'LA', 'Lakshadweep': 'LD', 'Madhya Pradesh': 'MP', 'Maharashtra': 'MH', 'Manipur': 'MN',
    'Meghalaya': 'ML', 'Mizoram': 'MZ', 'Nagaland': 'NL', 'Odisha': 'OD', 'Puducherry': 'PY', 'Punjab': 'PB', 'Rajasthan': 'RJ',
    'Sikkim': 'SK', 'Tamil Nadu': 'TN', 'Telangana': 'TG', 'Tripura': 'TR', 'Uttar Pradesh': 'UP', 'Uttarakhand': 'UK', 'West Bengal': 'WB'
  };
  // approximate geographic positions on a 9 x 7 grid (column, row)
  const TILE_POS = {
    JK: [2, 0], LA: [3, 0], PB: [1, 1], HP: [2, 1], UK: [3, 1], SK: [5, 1], AR: [8, 1],
    CH: [1, 2], HR: [2, 2], DL: [3, 2], UP: [4, 2], BR: [5, 2], AS: [7, 2], NL: [8, 2],
    GJ: [0, 3], RJ: [1, 3], MP: [2, 3], CG: [3, 3], JH: [4, 3], WB: [5, 3], ML: [7, 3], MN: [8, 3],
    DD: [1, 4], MH: [2, 4], TG: [3, 4], OD: [4, 4], TR: [7, 4], MZ: [8, 4],
    GA: [1, 5], KA: [2, 5], AP: [3, 5], LD: [0, 6], KL: [2, 6], TN: [3, 6], PY: [4, 6], AN: [6, 6]
  };
  function tileMap(box, width, o) {
    const P = palette();
    const cols = 9, rows = 7, gap = 4;
    const size = Math.max(30, Math.min(64, (width - gap * (cols - 1)) / cols));
    const W = cols * size + (cols - 1) * gap, legendH = 60, H = rows * size + (rows - 1) * gap + legendH;
    const svg = d3.select(box).append('svg').attr('viewBox', `0 0 ${W} ${H}`).attr('width', W).attr('height', H)
      .attr('role', 'img').attr('aria-label', o.label).style('max-width', W + 'px');
    const vals = o.data.map(d => d.value).filter(isNum);
    const q = d3.scaleQuantize().domain(d3.extent(vals)).range(P.seq);
    const g = svg.append('g');
    const tiles = g.selectAll('g').data(o.data.filter(d => TILE_POS[d.code])).join('g').attr('class', 'tile-g')
      .attr('transform', d => `translate(${TILE_POS[d.code][0] * (size + gap)},${TILE_POS[d.code][1] * (size + gap)})`)
      .attr('role', 'button').attr('aria-label', d => `${d.name}: ${o.fmt(d.value)}`);
    tiles.append('rect').attr('width', size).attr('height', size).attr('rx', 6).attr('fill', d => isNum(d.value) ? q(d.value) : P.gray)
      .attr('stroke', d => d.name === o.selected ? P.ink : 'none').attr('stroke-width', d => d.name === o.selected ? 3 : 0);
    tiles.append('text').attr('x', size / 2).attr('y', size / 2 - (size > 44 ? 6 : 0)).attr('dy', '0.32em').attr('text-anchor', 'middle')
      .style('font-size', size > 44 ? '13px' : '11px').style('font-weight', 650).style('fill', d => inkOn(q(d.value))).attr('pointer-events', 'none').text(d => d.code);
    if (size > 44) tiles.append('text').attr('x', size / 2).attr('y', size / 2 + 11).attr('dy', '0.32em').attr('text-anchor', 'middle')
      .style('font-size', '10.5px').style('fill', d => inkOn(q(d.value))).attr('pointer-events', 'none').text(d => o.short(d.value));
    bindTip(tiles, d => ({ title: d.name, rows: [{ value: o.fmt(d.value), label: o.metricName }], note: d.small ? 'Small sample: fewer than 100 buying households' : (isNum(d.lo) ? `95% CI ${o.fmt(d.lo)} to ${o.fmt(d.hi)}` : null) }));
    tiles.on('click', (e, d) => o.onClick(d.name)).on('keydown', (e, d) => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); o.onClick(d.name); } });
    // scale legend
    const lg = svg.append('g').attr('transform', `translate(0,${rows * size + (rows - 1) * gap + 14})`);
    lg.append('text').attr('x', 0).attr('y', 10).attr('class', 't-small').text(o.metricName);
    const lw = Math.min(W, 360) / P.seq.length;
    P.seq.forEach((c, i) => {
      lg.append('rect').attr('x', i * lw).attr('y', 18).attr('width', lw - 2).attr('height', 10).attr('rx', 2).attr('fill', c);
      const [a] = q.invertExtent(c);
      lg.append('text').attr('x', i * lw).attr('y', 42).attr('class', 't-small').text(o.short(a));
    });
    return svg;
  }

  // ======================================================================= data shortcuts
  const G = by(T.T03_groups, 'group');
  const CATS = {};
  for (const r of T.T04_categories) (CATS[r.category] = CATS[r.category] || {})[r.group] = r;
  const EFF = by(T.T09_two_part_effects, 'effect');
  const CATM = by(T.T09b_category_models, 'model');
  const DIAG = by(T.T10_diagnostics, 'diagnostic');
  const SENS = T.T11_sensitivity;
  const CONC = by(T.T13_concentration, 'outcome');
  const OWN = by(T.T14_possession, 'group');
  const SAMPLE = by(T.E10_sample, 'metric');
  const VAL = by(T.T02_validation_national, 'check');
  const STATES = T.T05_states.map(s => ({ ...s, code: STATE_CODES[s.group] || s.group.slice(0, 2).toUpperCase() }));
  const nat = G['All India'];
  const elast = EFF['MPCE elasticity of E(A) - overall'];
  const diag = k => { const v = DIAG[k] ? Number(DIAG[k].value) : NaN; return isFinite(v) ? v : NaN; };
  const segQ = q => ['Rural', 'Urban'].reduce((acc, s) => acc + (by(T.T12_segments, 'group')[`${s} ${q}`] || {}).value_share_pct, 0);

  // ======================================================================= Overview
  function buildOverview(panel) {
    window.dashboardFindings.render(panel, 'overview');
    const P = palette();
    const entries = [];
    document.getElementById('lede').textContent =
      `Who buys mobile phones, computers and audio devices, how much they spend, and what drives it. ` +
      `${nf(SAMPLE.households.value)} households surveyed, representing ${crore(SAMPLE.est_households_mn.value)} households.`;
    const hero = h('div', { class: 'hero' });
    const hc = h('div', { class: 'card hero-card' },
      h('p', { class: 'tile-label', text: 'Households that bought a device in the last year' }),
      h('p', { class: 'hero-value', text: pct(nat.participation_pct) }),
      h('p', { class: 'hero-label', text: 'of Indian households bought a mobile phone, a computer or tablet, or earphones and speakers.' }),
      h('p', { class: 'hero-sub', text: `95% confidence interval ${range(nat.participation_pct_lo, nat.participation_pct_hi, v => pct(v))}. That is about ${crore(SAMPLE.est_households_mn.value * nat.participation_pct / 100)} households.` }));
    const tiles = h('div', { class: 'tiles t3' });
    hero.append(hc, tiles);
    panel.append(hero);
    tile(tiles, 'Average spent by a buying household', rs(nat.mean_A_buyers), 'on devices in the year');
    tile(tiles, 'Bought a mobile phone', pct(CATS.mobile['All India'].participation_pct), `average ${rs(CATS.mobile['All India'].mean_A_buyers)} per buyer`);
    tile(tiles, 'Bought a computer or tablet', pct(CATS.computer['All India'].participation_pct, 2), `about 1 in ${nf(Math.round(100 / CATS.computer['All India'].participation_pct / 10) * 10)} households`);
    tile(tiles, 'Bought earphones or speakers', pct(CATS.audio['All India'].participation_pct), `average ${rs(CATS.audio['All India'].mean_A_buyers)} per buyer`);
    tile(tiles, 'Repairs, share of device spending', pct(nat.share_repair_pct), `${pct(G['Q1 (poorest)'].share_repair_pct, 0)} for the poorest fifth`);
    tile(tiles, 'Consumption elasticity', nf(elast.est, 2), `10% more consumption → about ${nf(elast.est * 10, 0)}% more device spending`);

    const grid = h('div', { class: 'grid' });
    panel.append(grid);
    entries.push(chartCard(grid, { title: 'Richer households are more likely to buy', subtitle: '% of households that bought any device, by household spending level' }, (box, w, entry) => {
      const series = ['Rural', 'Urban'].map((s, k) => ({
        name: s === 'Rural' ? 'Villages' : 'Towns & cities', color: k ? P.s2 : P.s1,
        values: QL.map(q => { const r = G[`${s} ${q}`]; return { y: r.participation_pct, lo: r.participation_pct_lo, hi: r.participation_pct_hi }; })
      }));
      lines(box, w, { label: 'Share of households buying a device by spending level, villages and towns', xLabels: QSHORT, series, fmt: v => pct(v), axisFmt: v => v + '%' }, entry);
      return { columns: ['Spending level', 'Villages %', 'Towns & cities %'], rows: QL.map((q, i) => [QSHORT[i], pct(G[`Rural ${q}`].participation_pct), pct(G[`Urban ${q}`].participation_pct)]) };
    }));
    entries.push(chartCard(grid, { title: `The richest fifth makes ${nf(segQ('Q5 (richest)'), 0)}% of device spending`, subtitle: 'Share of all spending on buying devices, by household spending level', note: 'Dashed line: the 20% each group would have if spending were equal.' }, (box, w) => {
      const data = QL.map((q, i) => ({ label: QSHORT[i], value: segQ(q), color: i === 4 ? P.s1 : P.gray, strong: i === 4 }));
      columns(box, w, { label: 'Share of device spending by spending level', data, fmt: v => pct(v), axisFmt: v => v + '%', ref: { value: 20, label: 'Equal share: 20%' }, valueName: 'of all device spending' });
      return { columns: ['Spending level', 'Share of device spending'], rows: data.map(d => [d.label, pct(d.value)]) };
    }));
    const st = STATES.slice().sort((a, b) => a.participation_pct - b.participation_pct);
    const f = card(grid, { title: 'Key findings', wide: true });
    const own = OWN['All India'];
    f.body.append(h('ul', { class: 'findings' },
      h('li', { text: `Most purchases are small: ${pct(CATS.audio['All India'].participation_pct)} of households bought earphones or speakers, ${pct(CATS.mobile['All India'].participation_pct)} bought a phone and only ${pct(CATS.computer['All India'].participation_pct, 2)} bought a computer.` }),
      h('li', { text: `Higher consumption is associated with higher device spending. A 10% difference in consumption corresponds to about ${nf(elast.est * 10, 0)}% higher expected spending (elasticity ${nf(elast.est, 2)}). For computers the response is the strongest (${nf(CATM['computer (all households)'].elast_overall, 2)}).` }),
      h('li', { text: `Town and city households buy more often (${pct(G.Urban.participation_pct)} against ${pct(G.Rural.participation_pct)} in villages), but households with the same spending and family profile buy at about the same rate in both.` }),
      h('li', { text: `States differ widely: from ${pct(st[0].participation_pct)} of households buying in ${st[0].group} to ${pct(st[st.length - 1].participation_pct)} in ${st[st.length - 1].group}, and the differences remain after allowing for household consumption.` }),
      h('li', { text: `Repairs matter most to poorer households: they take ${pct(G['Q1 (poorest)'].share_repair_pct, 0)} of the poorest fifth's device spending, against ${pct(G['Q5 (richest)'].share_repair_pct, 0)} for the richest. Buying second-hand is rare (${pct(nat.second_hand_incidence_pct)} of households).` }),
      h('li', { text: `Phones are nearly universal, computers are not: ${pct(own.owns_mobile_pct, 0)} of households own a mobile phone, but only ${pct(own.owns_laptop_pc_pct, 0)} own a laptop or desktop computer.` })));
    return entries;
  }

  // ======================================================================= Explore the data (EDA)
  function buildEDA(panel) {
    const P = palette();
    const entries = [];
    window.dashboardFindings.render(panel, 'eda');
    const tiles = h('div', { class: 'tiles' });
    panel.append(tiles);
    tile(tiles, 'Households surveyed (sample)', nf(SAMPLE.households.value), `${nf(SAMPLE.rural.value)} in villages, ${nf(SAMPLE.urban.value)} in towns and cities`);
    tile(tiles, 'Villages and urban blocks visited', nf(SAMPLE.psus.value), `in ${nf(SAMPLE.states.value)} States and UTs`);
    tile(tiles, 'Households that bought a device (sample)', nf(SAMPLE.buyers.value), 'in the 365 days before the interview');
    tile(tiles, 'Households that bought nothing', pct(SAMPLE.zero_spenders_pct.value), 'real zeros, so the model has two parts');
    tile(tiles, 'Households represented', crore(SAMPLE.est_households_mn.value), `${crore(SAMPLE.est_persons_mn.value)} people`);
    panel.append(h('div', { style: 'height:16px' }));
    const grid = h('div', { class: 'grid' });
    panel.append(grid);

    const cut = T.E05_quintile_cutoffs;
    entries.push(chartCard(grid, {
      title: 'How much do households spend each month?', subtitle: '% of households by monthly spending per person (devices excluded)',
      note: `Spending levels used throughout: poorest 20% up to ${rs(cut[0].mpce_max)} per person a month; second ${rs(cut[1].mpce_min)}–${rs(cut[1].mpce_max)}; middle ${rs(cut[2].mpce_min)}–${rs(cut[2].mpce_max)}; fourth ${rs(cut[3].mpce_min)}–${rs(cut[3].mpce_max)}; richest 20% above ${rs(cut[4].mpce_min)}.`
    }, (box, w, entry) => {
      const rows = T.E04_mpce_distribution;
      const bins = rows.filter(r => r.sector === 'Rural');
      const lab = binLabel;
      const cats = bins.map(b => ({ label: lab(b), values: { Rural: b.share_pct, Urban: rows.find(r => r.sector === 'Urban' && r.bin === b.bin).share_pct } }));
      grouped(box, w, { label: 'Households by monthly spending per person, villages and towns', categories: cats, keys: [{ key: 'Rural', name: 'Villages', color: P.s1 }, { key: 'Urban', name: 'Towns & cities', color: P.s2 }], fmt: v => pct(v), axisFmt: v => v + '%', bottom: 56, barMax: 14 }, entry);
      return { columns: ['Spending per person a month', 'Villages %', 'Towns & cities %', 'All India %'], rows: bins.map(b => [lab(b), pct(b.share_pct), pct(rows.find(r => r.sector === 'Urban' && r.bin === b.bin).share_pct), pct(rows.find(r => r.sector === 'All India' && r.bin === b.bin).share_pct)]) };
    }));

    const vc = card(grid, { title: 'Checked against official numbers', subtitle: 'Our code reproduces the government’s published estimates before any analysis' });
    const vrows = [['Average monthly spending per person, villages', 'Average MPCE (Rs) - Rural'], ['Average monthly spending per person, towns', 'Average MPCE (Rs) - Urban'],
      ['Durable goods per person a month, villages', 'Durable goods per person, 30 days (Rs) - Rural'], ['Durable goods per person a month, towns', 'Durable goods per person, 30 days (Rs) - Urban'],
      ['Households surveyed, villages', 'Households surveyed - Rural'], ['Households surveyed, towns', 'Households surveyed - Urban']];
    vc.body.append(makeTable({ columns: ['Check', 'Official', 'Ours', 'Difference'], rows: vrows.map(([lab, key]) => { const r = VAL[key]; const money = !key.startsWith('Households'); return [lab, money ? rs(r.published, 2) : nf(r.published), money ? rs(r.ours, 2) : nf(r.ours), pct(r.diff_pct, 3)]; }) }));
    const maxState = d3.max(T.T02b_validation_states, r => Math.abs(r.mpce_diff_pct));
    vc.body.append(h('p', { class: 'note', text: `All 72 State/UT × village/town averages match within ${nf(maxState, 3)}% (the report rounds them to the rupee). Imputed rent of owned homes is left out, as in the official method.` }));

    entries.push(chartCard(grid, { title: 'Which household traits move together?', subtitle: 'Weighted correlation between pairs of variables, from −1 to +1', note: 'Blue: tend to rise together. Red: one rises as the other falls. A correlation does not show cause and effect.' }, (box, w) => {
      const order = [...new Set(T.E07_correlations.map(r => r.label_x))];
      heatmap(box, w, { label: 'Correlation heatmap of household variables', labels: order, cells: T.E07_correlations.map(r => ({ i: r.i, j: r.j, r: r.r })) });
      return { columns: ['Variable', ...order], rows: order.map((l, i) => [l, ...order.map((_, j) => nf(T.E07_correlations.find(c => c.i === i && c.j === j).r, 2))]) };
    }));

    const dq = card(grid, { title: 'Data quality: what is missing?', subtitle: 'Missing values in the variables used for the analysis' });
    const miss = T.E01_missing_values;
    const missing = miss.filter(r => r.n_missing > 0);
    dq.body.append(makeTable({ columns: ['Variable', 'Used in', 'Missing', 'Share'], textCols: [0, 1], rows: missing.map(r => [r.description, r.used_in, nf(r.n_missing), pct(r.pct_missing, 2)]) }));
    dq.body.append(h('p', { class: 'note', text: `${miss.length - missing.length} other analysis variables are complete (no missing values), including spending, weights, State and household size.` }));
    missing.filter(r => r.note).forEach(r => dq.body.append(h('p', { class: 'note', text: `${r.description}: ${r.note}` })));
    dq.body.append(h('p', { class: 'note', text: `Data check: ${nf(SAMPLE.internet_share_over_1.value)} households (${pct(SAMPLE.internet_share_over_1.value / SAMPLE.households.value * 100, 2)}) list more internet users than members aged 5 and over, so a few young children were recorded as users. This affects only the extended model.` }));

    // ---- spending among buyers, scoped by the device filter
    foldCards(grid, 'Inspect validation, missing values and correlations', Array.from(grid.children).slice(1));
    const s2 = section(panel, 'Spending among buying households', 'Only households that bought something in the year. Choose a device type.');
    let cat = 'all';
    const filt = h('div', { class: 'filters' });
    s2.append(filt);
    const g2 = h('div', { class: 'grid' });
    s2.append(g2);
    const dist = chartCard(g2, { title: 'How much do buyers spend?', subtitle: '' }, (box, w) => {
      const q = T.E03_spend_quantiles.find(r => r.category === cat && r.group === 'All India');
      dist.card.sub.textContent = `% of buying households by amount spent in the year · median ${rs(q.p50)}, average ${rs(q.mean)} · ${nf(q.n_buyers)} buyers in the sample`;
      const rows = T.E02_spend_distribution.filter(r => r.category === cat);
      const lab = binLabel;
      const data = rows.map(r => ({ label: lab(r), value: r.share_pct, n: r.n_buyers }));
      columns(box, w, { label: `Distribution of spending among buyers, ${CAT_NAME[cat]}`, data, fmt: v => pct(v), axisFmt: v => v + '%', bottom: 56, valueName: 'of buying households', showValues: w > 520,
        tip: d => ({ title: d.label, rows: [{ value: pct(d.value), label: 'of buying households' }], note: `${nf(d.n)} buyers in the sample` }) });
      return { columns: ['Amount spent in the year', '% of buyers', 'Buyers in sample'], rows: data.map(d => [d.label, pct(d.value), nf(d.n)]) };
    });
    const spread = chartCard(g2, { title: 'Spending spreads out as households get richer', subtitle: 'Spending per buying household by spending level (log scale)', note: 'Box: middle half of buyers. Whiskers: 10th to 90th percentile. A log scale gives equal room to ₹100–1,000 and ₹1,000–10,000.' }, (box, w, entry) => {
      const data = QL.map((q, i) => { const r = T.E03_spend_quantiles.find(x => x.category === cat && x.group === q); return { label: QSHORT[i], ...r, small: r.small_cell_flag, n: r.n_buyers }; });
      boxes(box, w, { label: `Spread of spending among buyers by spending level, ${CAT_NAME[cat]}`, data }, entry);
      return { columns: ['Spending level', 'Buyers (sample)', '10th pct', '25th pct', 'Median', '75th pct', '90th pct', 'Average'], rows: data.map(d => [d.label, nf(d.n), rs(d.p10), rs(d.p25), rs(d.p50), rs(d.p75), rs(d.p90), rs(d.mean)]) };
    });
    filt.append(segmented('Device', [['all', 'All devices'], ['mobile', 'Mobile phones'], ['computer', 'Computers & tablets'], ['audio', 'Earphones & speakers']], cat, v => { cat = v; dist.render(); spread.render(); }));
    entries.push(dist, spread);
    return entries;
  }

  // ======================================================================= Who buys
  function buildWho(panel) {
    const P = palette();
    const entries = [];
    window.dashboardFindings.render(panel, 'who');
    const top = h('div', { class: 'grid' });
    panel.append(top);
    entries.push(chartCard(top, { title: 'The village–town gap shrinks at the same spending level', subtitle: 'Difference in % of households buying: towns and cities minus villages', wide: true, note: 'Lines are 95% confidence intervals. A line that crosses zero means no clear difference.' }, (box, w) => {
      const gaps = T.T03b_gaps.filter(r => r.indicator === 'Y');
      const rows = [['Urban - Rural', 'All households', true]].concat(QL.map((q, i) => [`Urban - Rural within ${q}`, `${QSHORT[i]} only`, false]));
      const data = rows.map(([k, label, strong]) => { const r = gaps.find(g => g.comparison === k); return { label, est: r.diff, lo: r.diff_lo, hi: r.diff_hi, p: r.p, strong }; });
      dots(box, w, { label: 'Urban minus rural gap in purchase participation, overall and within spending levels', data, ref: 0, fmt: v => signed(v) + ' points', axisFmt: v => signed(v, 0), xTitle: 'Percentage points (towns minus villages)', valueName: 'difference' });
      return { columns: ['Comparison', 'Gap (points)', '95% CI', 'p-value'], rows: data.map(d => [d.label, signed(d.est), range(d.lo, d.hi, v => signed(v)), nf(d.p, 3)]) };
    }));

    window.deviceEvidence.gapCard(panel);
    let char = 'quintile', sector = 'All India';
    const filt = h('div', { class: 'filters' });
    panel.append(filt);
    const insight = h('p', { class: 'section-intro' });
    panel.append(insight);
    const grid = h('div', { class: 'grid' });
    panel.append(grid);
    const prof = () => T.E06_group_profiles.filter(r => r.characteristic === char && r.sector === sector).sort((a, b) => a.order - b.order)
      .map(r => (r.characteristic === 'quintile' ? { ...r, level_label: QSHORT[r.order] } : r));
    const overall = () => G[sector];
    const cA = chartCard(grid, { title: '% of households that bought a device', subtitle: '' }, (box, w) => {
      const rows = prof();
      cA.card.sub.textContent = `${rows[0].characteristic_label} · ${SECTOR_NAME[sector]}`;
      const hiRow = rows.reduce((a, b) => (b.participation_pct > a.participation_pct ? b : a)), loRow = rows.reduce((a, b) => (b.participation_pct < a.participation_pct ? b : a));
      insight.textContent = `${rows[0].characteristic_label} (${SECTOR_NAME[sector]}): buying is highest for "${hiRow.level_label}" (${pct(hiRow.participation_pct)}) and lowest for "${loRow.level_label}" (${pct(loRow.participation_pct)}).`;
      columns(box, w, { label: `Share of households buying a device by ${rows[0].characteristic_label}`, data: rows.map(r => ({ label: r.level_label, value: r.participation_pct, lo: r.participation_pct_lo, hi: r.participation_pct_hi, r })),
        fmt: v => pct(v), axisFmt: v => v + '%', ref: { value: overall().participation_pct, label: `All: ${pct(overall().participation_pct)}` }, bottom: 52,
        tip: d => ({ title: d.label, rows: [{ value: pct(d.value), label: 'bought a device' }], note: `95% CI ${pct(d.lo)} to ${pct(d.hi)} · ${pct(d.r.households_share_pct)} of households` }) });
      return { columns: ['Group', '% buying', '95% CI', 'Share of households', 'Households in sample'], rows: rows.map(r => [r.level_label, pct(r.participation_pct), range(r.participation_pct_lo, r.participation_pct_hi, v => pct(v)), pct(r.households_share_pct), nf(r.n_households)]) };
    });
    const cB = chartCard(grid, { title: 'Average spent by a buying household', subtitle: '' }, (box, w) => {
      const rows = prof();
      cB.card.sub.textContent = `Rupees in the year · ${rows[0].characteristic_label} · ${SECTOR_NAME[sector]}`;
      columns(box, w, { label: `Average spending per buying household by ${rows[0].characteristic_label}`, data: rows.map(r => ({ label: r.level_label, value: r.mean_A_buyers, lo: r.mean_A_buyers_lo, hi: r.mean_A_buyers_hi, r })),
        fmt: v => rs(v), axisFmt: v => rsTick(v), ref: { value: overall().mean_A_buyers, label: `All: ${rs(overall().mean_A_buyers)}` }, bottom: 52, left: 62,
        tip: d => ({ title: d.label, rows: [{ value: rs(d.value), label: 'per buying household' }], note: `95% CI ${rs(d.lo)} to ${rs(d.hi)} · ${nf(d.r.n_buyers)} buyers in the sample` }) });
      return { columns: ['Group', 'Average spend', '95% CI', 'Buyers in sample', 'Repairs share'], rows: rows.map(r => [r.level_label, rs(r.mean_A_buyers), range(r.mean_A_buyers_lo, r.mean_A_buyers_hi, v => rs(v)), nf(r.n_buyers), pct(r.share_repair_pct)]) };
    });
    const chars = [...new Map(T.E06_group_profiles.map(r => [r.characteristic, r.characteristic_label])).entries()];
    filt.append(selectBox('Compare households by', chars, char, v => { char = v; cA.render(); cB.render(); }));
    filt.append(segmented('Area', [['All India', 'All India'], ['Rural', 'Villages'], ['Urban', 'Towns & cities']], sector, v => { sector = v; cA.render(); cB.render(); }));
    entries.push(cA, cB);
    return entries;
  }

  // ======================================================================= What they buy
  function buildWhat(panel) {
    const P = palette();
    const entries = [];
    window.dashboardFindings.render(panel, 'what');
    let sector = 'All India';
    const filt = h('div', { class: 'filters' });
    panel.append(filt);
    const catGrid = h('div', { class: 'grid three' });
    panel.append(catGrid);
    const catCards = {};
    for (const c of ['mobile', 'computer', 'audio']) {
      const cc = card(catGrid, { title: CAT_NAME[c] });
      catCards[c] = cc;
    }
    const catRender = {
      render() {
        for (const c of ['mobile', 'computer', 'audio']) {
          const e8 = T.E08_category_profiles.find(r => r.category === c && r.sector === sector && r.group === 'All');
          const t4 = CATS[c][sector];
          const body = catCards[c].body;
          body.replaceChildren();
          const tl = h('div', { class: 'tiles', style: 'grid-template-columns:repeat(2,minmax(0,1fr))' });
          tile(tl, 'Households buying', pct(e8.participation_pct, c === 'computer' ? 2 : 1));
          tile(tl, 'Average per buyer', rs(e8.mean_A_buyers));
          tile(tl, 'Share of device purchases', pct(t4.share_of_basket_A_pct, 1), 'of all money spent buying devices');
          tile(tl, 'Spent on repairs', pct(e8.share_repair_pct, 1), 'of this device type’s spending');
          body.append(tl);
          window.deviceEvidence.productComparison(body, c, sector);
          if (c === 'mobile') body.append(h('p', { class: 'note', text: `${pct(t4.hire_pct_of_new_buyers)} of households buying a new phone used hire purchase (instalments).` }));
          if (c === 'computer') body.append(h('p', { class: 'note', text: `Only ${nf(e8.n_buyers)} buying households in the sample, so these figures are less precise.` }));
          if (c === 'audio') body.append(h('p', { class: 'note', text: 'The survey records values but not quantities for audio items.' }));
        }
      }
    };
    entries.push(catRender);
    const grid = h('div', { class: 'grid' });
    panel.append(h('div', { style: 'height:16px' }), grid);
    entries.push(chartCard(grid, { title: 'Who buys each type of device', subtitle: '% of households buying, by spending level (each chart has its own scale)', wide: true }, (box, w) => {
      const ncol = w >= 720 ? 3 : 1;
      const cw = ncol === 3 ? Math.floor((w - 32) / 3) : w;
      const mGrid = h('div', { class: 'multi', style: `grid-template-columns:repeat(${ncol},minmax(0,1fr))` });
      box.append(mGrid);
      const out = [];
      for (const c of ['mobile', 'computer', 'audio']) {
        const cbox = h('div', { class: 'chart' });
        mGrid.append(h('div', {}, h('p', { class: 'filter-label', text: CAT_NAME[c] }), cbox));
        const rows = QL.map((q, i) => { const r = T.E08_category_profiles.find(x => x.category === c && x.sector === sector && x.group === q); return { label: QSHORT[i], value: r.participation_pct, lo: r.participation_pct_lo, hi: r.participation_pct_hi, n: r.n_buyers }; });
        const d2 = c === 'computer' ? 2 : 1;
        columns(cbox, Math.max(240, cw), { label: `${CAT_NAME[c]}: share buying by spending level`, data: rows, fmt: v => pct(v, d2), axisFmt: v => v + '%', height: 230, bottom: 50, showValues: true,
          tip: d => ({ title: `${CAT_NAME[c]} · ${d.label}`, rows: [{ value: pct(d.value, d2), label: 'bought' }], note: `95% CI ${pct(d.lo, d2)} to ${pct(d.hi, d2)} · ${nf(d.n)} buyers in the sample` }) });
        rows.forEach(r => out.push([CAT_NAME[c], r.label, pct(r.value, d2), range(r.lo, r.hi, v => pct(v, d2)), nf(r.n)]));
      }
      return { columns: ['Device', 'Spending level', '% buying', '95% CI', 'Buyers in sample'], textCols: [0, 1], rows: out };
    }));
    entries.push(chartCard(grid, { title: 'Where device money goes', subtitle: 'Split of device spending: new, second-hand and repairs', note: 'Poorer households spend a larger share on repairs; second-hand purchases are small everywhere.' }, (box, w, entry) => {
      const pre = sector === 'All India' ? '' : sector + ' ';
      const rows = [{ label: 'All households', key: sector, strong: true }].concat(QL.map((q, i) => ({ label: QSHORT[i], key: pre + q })));
      const data = rows.map(r => { const g = G[r.key]; return { label: r.label, strong: r.strong, parts: { n: g.share_new_pct, s: g.share_second_pct, r: g.share_repair_pct } }; });
      stacked(box, w, { label: 'Composition of device spending by spending level', rows: data, keys: [{ key: 'n', name: 'New purchases', color: P.s1 }, { key: 's', name: 'Second-hand', color: P.s2 }, { key: 'r', name: 'Repairs', color: P.s3 }] }, entry);
      return { columns: ['Group', 'New %', 'Second-hand %', 'Repairs %'], rows: data.map(d => [d.label, pct(d.parts.n), pct(d.parts.s), pct(d.parts.r)]) };
    }));
    entries.push(chartCard(grid, { title: 'Owning versus buying', subtitle: '% of households, by spending level', note: 'Owning is measured on the survey date; buying covers the past year.' }, (box, w, entry) => {
      const cats = QL.map((q, i) => {
        const o = T.E09_possession_profiles.find(r => r.sector === sector && r.group === q);
        const b = T.E08_category_profiles.find(r => r.category === 'mobile' && r.sector === sector && r.group === q);
        return { label: QSHORT[i], values: { own: o.owns_mobile_pct, buy: b.participation_pct, lap: o.owns_laptop_pc_pct } };
      });
      grouped(box, w, { label: 'Ownership of phones and computers versus buying a phone, by spending level', categories: cats, keys: [{ key: 'own', name: 'Owns a mobile phone', color: P.s1 }, { key: 'buy', name: 'Bought a phone this year', color: P.s2 }, { key: 'lap', name: 'Owns a laptop or PC', color: P.s3 }], fmt: v => pct(v), axisFmt: v => v + '%', barMax: 16, yCap: 100 }, entry);
      return { columns: ['Spending level', 'Owns a phone %', 'Bought a phone %', 'Owns a laptop/PC %'], rows: cats.map(c => [c.label, pct(c.values.own), pct(c.values.buy), pct(c.values.lap)]) };
    }));
    filt.append(segmented('Area', [['All India', 'All India'], ['Rural', 'Villages'], ['Urban', 'Towns & cities']], sector, v => { sector = v; entries.forEach(e => e.render()); }));
    return entries;
  }

  // ======================================================================= States
  function buildStates(panel) {
    const P = palette();
    const entries = [];
    window.dashboardFindings.render(panel, 'states');
    const top = h('div', { class: 'grid' });
    panel.append(top);
    entries.push(chartCard(top, { title: 'Four kinds of State markets', subtitle: 'Reach (% of households buying) against value (spend per buying household)', wide: true, note: 'Lines mark the national values. Bubble size shows the number of households. Hover over a bubble for its State.' }, (box, w) => {
      const Pp = palette();
      const H = Math.min(460, Math.max(320, w * 0.5));
      const m = { t: 14, r: 18, b: 44, l: 66 };
      const f = frame(box, w, H, m, 'State market typology');
      const x = d3.scaleLinear().domain([d3.min(STATES, s => s.participation_pct) - 3, d3.max(STATES, s => s.participation_pct) + 3]).range([0, f.iw]);
      const y = d3.scaleLinear().domain([0, d3.max(STATES, s => s.mean_A_buyers) * 1.08]).nice(5).range([f.ih, 0]);
      const r = d3.scaleSqrt().domain([0, d3.max(STATES, s => s.est_households_mn)]).range([0, Math.min(26, w / 32)]);
      hgrid(f.g, y, f.iw, y.ticks(5), rsTick, Pp);
      f.g.append('g').selectAll('text').data(x.ticks(6)).join('text').attr('x', d => x(d)).attr('y', f.ih + 16).attr('text-anchor', 'middle').text(d => d + '%');
      f.g.append('text').attr('x', f.iw / 2).attr('y', f.ih + 36).attr('text-anchor', 'middle').attr('class', 't-small').text('Households buying a device (%)');
      hline(f.g, 0, f.iw, f.ih, Pp.axis);
      const nx = x(nat.participation_pct), ny = y(nat.mean_A_buyers);
      f.g.append('line').attr('x1', nx).attr('x2', nx).attr('y1', 0).attr('y2', f.ih).attr('stroke', Pp.ink2).attr('stroke-dasharray', '4 4');
      f.g.append('line').attr('x1', 0).attr('x2', f.iw).attr('y1', ny).attr('y2', ny).attr('stroke', Pp.ink2).attr('stroke-dasharray', '4 4');
      const narrow = f.iw < 520;
      [[8, 14, 'start', 'Lower reach, high value', 1], [f.iw - 8, 14, 'end', 'High reach, high value', 1], [8, f.ih - 10, 'start', 'Lower reach, lower value', -1], [f.iw - 8, f.ih - 10, 'end', 'High reach, lower value', -1]]
        .forEach(([tx, ty, a, t, dir]) => {
          const el = f.g.append('text').attr('x', tx).attr('y', ty).attr('text-anchor', a).attr('class', 'halo').style('font-style', 'italic');
          if (!narrow) { el.text(t); return; }
          const [l1, l2] = t.split(', ');              // 'Lower reach,' over 'high value'
          const y1 = dir > 0 ? ty : ty - 14;
          el.append('tspan').attr('x', tx).attr('y', y1).text(l1 + ',');
          el.append('tspan').attr('x', tx).attr('y', y1 + 14).text(l2);
        });
      const data = STATES.slice().sort((a, b) => b.est_households_mn - a.est_households_mn);
      const dotsG = f.g.append('g');
      dotsG.selectAll('circle').data(data).join('circle').attr('cx', s => x(s.participation_pct)).attr('cy', s => y(s.mean_A_buyers)).attr('r', s => Math.max(3, r(s.est_households_mn)))
        .attr('fill', Pp.s1).attr('fill-opacity', 0.5).attr('stroke', Pp.surface).attr('stroke-width', 1);
      const placed = [];                               // label the larger States first, skip any that would overlap
      const labelled = data.filter(s => s.est_households_mn >= 2 || s.participation_pct > 55 || s.mean_A_buyers > 9000).filter(s => {
        const tw = textWidth(s.code, 10.5, 600), cx = x(s.participation_pct), cy = y(s.mean_A_buyers);
        const bb = [cx - tw / 2 - 2, cy - 7, cx + tw / 2 + 2, cy + 7];
        if (placed.some(p => !(bb[2] < p[0] || bb[0] > p[2] || bb[3] < p[1] || bb[1] > p[3]))) return false;
        placed.push(bb);
        return true;
      });
      dotsG.selectAll('text').data(labelled).join('text')
        .attr('x', s => x(s.participation_pct)).attr('y', s => y(s.mean_A_buyers)).attr('dy', '0.32em').attr('text-anchor', 'middle')
        .attr('class', 't-ink').style('font-size', '10.5px').style('font-weight', 600).attr('pointer-events', 'none').text(s => s.code);
      const hit = f.g.append('g').selectAll('circle').data(data).join('circle').attr('class', 'hit').attr('cx', s => x(s.participation_pct)).attr('cy', s => y(s.mean_A_buyers))
        .attr('r', s => Math.max(12, r(s.est_households_mn))).attr('aria-label', s => s.group);
      bindTip(hit, s => ({ title: s.group, rows: [{ value: pct(s.participation_pct), label: 'households buying' }, { value: rs(s.mean_A_buyers), label: 'per buying household' }, { value: crore(s.est_households_mn), label: 'households' }], note: s.typology }));
      return { columns: ['State/UT', 'Group', '% buying', 'Spend per buyer', 'Households'], textCols: [0, 1], rows: data.map(s => [s.group, s.typology, pct(s.participation_pct), rs(s.mean_A_buyers), crore(s.est_households_mn)]) };
    }));
    const quad = h('div', { class: 'quad' });
    panel.append(h('div', { style: 'height:12px' }), quad);
    const QUAD_TEXT = {
      'High reach, high value': 'Many households buy and they spend more: the most attractive markets.',
      'High reach, lower value': 'Many buyers but smaller budgets: volume and entry-level products.',
      'Lower reach, high value': 'Fewer buyers who spend more: premium products, room to widen reach.',
      'Lower reach, lower value': 'Few buyers, small budgets: affordability, financing and repair services.'
    };
    for (const [t, line] of Object.entries(QUAD_TEXT)) {
      const list = STATES.filter(s => s.typology === t).sort((a, b) => b.est_households_mn - a.est_households_mn);
      const c = card(quad, { title: `${t} (${list.length})` });
      c.body.append(h('p', { text: line }), h('p', { class: 'states-list', text: list.map(s => s.group).join(', ') }));
    }

    // ---- metric-driven map, ranking and detail
    const METRICS = [
      ['participation_pct', 'Households buying (%)', v => pct(v), v => nf(v, 0) + '%'],
      ['mean_A_buyers', 'Spend per buying household (₹)', v => rs(v), v => rsTick(Math.round(v / 100) * 100)],
      ['mean_A_all_hh', 'Spend per household, all (₹)', v => rs(v), v => rsTick(Math.round(v / 10) * 10)],
      ['share_repair_pct', 'Repairs share of device spending (%)', v => pct(v), v => nf(v, 0) + '%']
    ];
    let metric = 'participation_pct', selected = 'Uttar Pradesh';
    foldCards(quad, 'Read the four state market profiles', Array.from(quad.children));
    const sec = section(panel, 'Compare States on one measure', 'Pick a measure. Click a State on the map, or a row in the list, to see its details.');
    const filt = h('div', { class: 'filters' });
    sec.append(filt);
    const grid = h('div', { class: 'grid' });
    sec.append(grid);
    const M = () => METRICS.find(m => m[0] === metric);
    const detail = card(grid, { title: 'State details' });
    const mapCard = chartCard(grid, { title: 'Map of India (tile grid)', subtitle: '' }, (box, w) => {
      const [k, name, fmt, short] = M();
      mapCard.card.sub.textContent = `${name}. Each tile is one State/UT, placed roughly where it is on the map. Darker = higher.`;
      tileMap(box, w, { label: `Tile map of ${name}`, metricName: name, fmt, short, selected,
        data: STATES.map(s => ({ name: s.group, code: s.code, value: s[k], lo: s[k + '_lo'], hi: s[k + '_hi'], small: s.small_cell_flag })),
        onClick: nm => { selected = nm; refresh(); } });
      return { columns: ['State/UT', name], rows: STATES.slice().sort((a, b) => b[k] - a[k]).map(s => [s.group, fmt(s[k])]) };
    });
    const rank = chartCard(grid, { title: 'All States and UTs, ranked', subtitle: '', wide: true }, (box, w) => {
      const [k, name, fmt, short] = M();
      rank.card.sub.textContent = `${name}, highest first. Dashed line: all India.`;
      const data = STATES.slice().sort((a, b) => b[k] - a[k]).map(s => ({ label: s.group + (s.small_cell_flag ? ' *' : ''), value: s[k], lo: s[k + '_lo'], hi: s[k + '_hi'], highlight: s.group === selected, s }));
      hbars(box, w, { label: `States ranked by ${name}`, data, fmt, axisFmt: short, ref: { value: nat[k], label: `All India ${fmt(nat[k])}` }, rowH: 21,
        tip: d => ({ title: d.s.group, rows: [{ value: fmt(d.value), label: name }], note: d.s.small_cell_flag ? 'Small sample: fewer than 100 buying households' : `95% CI ${fmt(d.lo)} to ${fmt(d.hi)}` }),
        onClick: d => { selected = d.s.group; refresh(); } });
      return { columns: ['State/UT', name, '95% CI', 'Households in sample'], rows: data.map(d => ({ highlight: d.highlight, cells: [d.s.group, fmt(d.value), range(d.lo, d.hi, fmt), nf(d.s.n_households)] })) };
    });
    rank.card.el.append(h('p', { class: 'note', text: '* Fewer than 100 buying households in the sample: treat with caution.' }));
    function renderDetail() {
      const s = STATES.find(x => x.group === selected);
      detail.body.replaceChildren();
      const row = (label, v, natv, fmt) => [h('dt', { text: label }), h('dd', {}, fmt(v), h('div', { class: 'vs', text: `India ${fmt(natv)}` }))];
      detail.body.append(h('div', { class: 'state-detail' },
        h('h4', { text: s.group }), h('span', { class: 'pill', text: s.typology }),
        h('dl', {},
          row('Households buying a device', s.participation_pct, nat.participation_pct, v => pct(v)),
          row('Spend per buying household', s.mean_A_buyers, nat.mean_A_buyers, v => rs(v)),
          row('Spend per household (all)', s.mean_A_all_hh, nat.mean_A_all_hh, v => rs(v)),
          row('Repairs share of spending', s.share_repair_pct, nat.share_repair_pct, v => pct(v)),
          [h('dt', { text: 'Households in towns and cities' }), h('dd', { text: pct(s.urban_share_hh_pct) })],
          [h('dt', { text: 'Households (estimated)' }), h('dd', { text: crore(s.est_households_mn) })],
          [h('dt', { text: 'Households in the sample' }), h('dd', { text: nf(s.n_households) })]),
        s.small_cell_flag ? h('p', { class: 'note', text: 'Small sample: fewer than 100 buying households, so treat these figures with caution.' }) : null));
    }
    const refresh = () => { renderDetail(); mapCard.render(); rank.render(); };
    filt.append(segmented('Measure', METRICS.map(m => [m[0], m[1]]), metric, v => { metric = v; mapCard.render(); rank.render(); }));
    entries.push({ render: renderDetail }, mapCard, rank);
    return entries;
  }

  // ======================================================================= What drives spending (model)
  function buildModel(panel) {
    const P = palette();
    const entries = [];
    window.dashboardFindings.render(panel, 'model');
    const grid = h('div', { class: 'grid' });
    panel.append(grid);
    entries.push(chartCard(grid, { title: `Device spending grows faster than consumption (elasticity ${nf(elast.est, 2)})`, subtitle: 'Elasticity of expected device spending with respect to household consumption, split into its two parts', wide: true, note: 'Elasticity 1 (dashed line) means device spending rises in step with consumption; above 1, it rises faster. The two parts add up to the total. Whiskers: 95% CI of the total.' }, (box, w, entry) => {
      const Pp = palette();
      const rows = [['All households', EFF['MPCE elasticity of E(A) - overall'].est, EFF['MPCE elasticity of E(A) - participation'].est, EFF['MPCE elasticity of E(A) - intensity'].est, EFF['MPCE elasticity of E(A) - overall'].lo, EFF['MPCE elasticity of E(A) - overall'].hi, true]]
        .concat([['Villages', 'Rural households (basket)'], ['Towns & cities', 'Urban households (basket)'], ['Mobile phones', 'mobile (all households)'], ['Computers & tablets', 'computer (all households)'], ['Earphones & speakers', 'audio (all households)']]
          .map(([lab, k]) => { const r = CATM[k]; return [lab, r.elast_overall, r.elast_participation, r.elast_intensity, r.elast_overall_lo, r.elast_overall_hi, false]; }));
      const data = rows.map(r => ({ label: r[0], total: r[1], part: r[2], int: r[3], lo: r[4], hi: r[5], strong: r[6] }));
      const labelW = d3.max(data, d => textWidth(d.label, 12, d.strong ? 600 : 400)) + 14;
      const rowH = 34, bh = 18, m = { t: 8, r: 54, b: 30, l: labelW };
      const f = frame(box, w, m.t + m.b + rowH * data.length, m, 'Elasticity decomposition');
      const x = d3.scaleLinear().domain([0, d3.max(data, d => Math.max(d.hi, d.part + d.int)) * 1.05]).nice(5).range([0, f.iw]);
      vgrid(f.g, x, rowH * data.length, x.ticks(5), v => nf(v, 1), Pp);
      data.forEach((d, i) => {
        const y0 = i * rowH + (rowH - bh) / 2;
        f.g.append('path').attr('d', `M0,${y0}h${Math.max(0, x(d.part) - 2)}v${bh}h${-Math.max(0, x(d.part) - 2)}Z`).attr('fill', Pp.s1);
        f.g.append('path').attr('d', barPath(x(d.part), y0, x(d.part + d.int) - x(d.part), bh)).attr('fill', Pp.s2);
        whisker(f.g, y0 + bh / 2, x(d.lo), x(d.hi), 4, Pp.ink, false);
        f.g.append('text').attr('x', x(Math.max(d.hi, d.total)) + 8).attr('y', y0 + bh / 2).attr('dy', '0.32em').attr('class', 't-strong').text(nf(d.total, 2));
        f.g.append('text').attr('x', -8).attr('y', y0 + bh / 2).attr('dy', '0.32em').attr('text-anchor', 'end').attr('class', d.strong ? 't-strong' : 't-ink').style('font-size', '12px').text(d.label);
        const hit = f.g.append('rect').attr('class', 'hit').attr('x', -labelW).attr('width', w).attr('y', i * rowH).attr('height', rowH).datum(d);
        bindTip(hit, dd => ({ title: dd.label, rows: [{ value: nf(dd.total, 2), label: 'total elasticity' }, { color: Pp.s1, value: nf(dd.part, 2), label: 'more households buy' }, { color: Pp.s2, value: nf(dd.int, 2), label: 'buyers spend more' }], note: `95% CI ${nf(dd.lo, 2)} to ${nf(dd.hi, 2)}` }));
      });
      const x1 = Math.round(x(1)) + 0.5;
      f.g.append('line').attr('x1', x1).attr('x2', x1).attr('y1', 0).attr('y2', rowH * data.length).attr('stroke', Pp.ink2).attr('stroke-dasharray', '4 4').attr('stroke-width', 1.25);
      legendItems(entry, [{ name: 'More households buy (participation)', color: Pp.s1 }, { name: 'Buyers spend more (intensity)', color: Pp.s2 }]);
      return { columns: ['Group', 'Total elasticity', '95% CI', 'Participation part', 'Intensity part'], rows: data.map(d => [d.label, nf(d.total, 2), range(d.lo, d.hi, v => nf(v, 2)), nf(d.part, 2), nf(d.int, 2)]) };
    }));

    // ---- what-if simulator
    const sim = card(grid, { title: 'What if a household’s spending changes?', subtitle: 'Model predictions for village and town households as monthly spending per person changes', wide: true, note: 'Predictions average over the real households of each area, with their own size, State and family profile. Bands: 95% confidence intervals.' });
    const ec = T.T09c_engel_curve;
    const grid9 = [...new Set(ec.map(r => r.mpce_adj))].sort((a, b) => a - b);
    const lo9 = grid9[0], hi9 = grid9[grid9.length - 1];
    let mval = Math.round(Math.sqrt(lo9 * hi9) / 100) * 100;
    const slider = h('input', { type: 'range', min: Math.log(lo9), max: Math.log(hi9), step: 0.01, value: Math.log(mval), 'aria-label': 'Monthly spending per person in rupees' });
    const vOut = h('span', { class: 'whatif-value' });
    sim.body.append(h('div', { class: 'whatif-controls' }, h('label', { class: 'filter-label', text: 'Monthly spending per person' }), slider, vOut));
    const readouts = h('div', { class: 'readouts' });
    sim.body.append(readouts);
    const simGrid = h('div', { class: 'grid three' });
    sim.body.append(simGrid);
    const QTY = [['participation_pct', 'Chance of buying a device', v => pct(v)], ['mean_A_buyers', 'Spending if it buys (₹ a year)', v => rs(v)], ['expected_A', 'Expected spending (₹ a year)', v => rs(v)]];
    const series = (qty, sec) => ec.filter(r => r.quantity === qty && r.sector === sec).sort((a, b) => a.mpce_adj - b.mpce_adj).map(r => ({ x: r.mpce_adj, y: r.est, lo: r.lo, hi: r.hi }));
    const holders = QTY.map(() => { const d = h('div', {}); simGrid.append(d); return d; });
    let charts = [];
    function drawSim() {
      const Pp = palette();
      charts = QTY.map(([q, name, fmt], i) => {
        holders[i].replaceChildren(h('p', { class: 'filter-label', text: name }));
        const box = h('div', { class: 'chart' });
        holders[i].append(box);
        return curves(box, Math.max(240, holders[i].clientWidth || 300), { label: name, xLog: true, xDomain: [lo9, hi9], xTicks: [2000, 4000, 8000], xFmt: v => rsTick(v), xFmtLong: v => `${rs(Math.round(v / 10) * 10)} per person a month`,
          series: [{ name: 'Villages', color: Pp.s1, points: series(q, 'Rural') }, { name: 'Towns & cities', color: Pp.s2, points: series(q, 'Urban') }], fmt, axisFmt: q === 'participation_pct' ? (v => v + '%') : rsTick, height: 210, marker: mval, legend: false });
      });
      updateSim();
    }
    function updateSim() {
      const Pp = palette();
      vOut.textContent = rs(Math.round(mval / 10) * 10);
      readouts.replaceChildren(...QTY.map(([q, name, fmt]) => h('div', { class: 'readout' }, h('p', { class: 'r-label', text: name }),
        h('div', { class: 'r-vals' },
          h('span', {}, h('i', { style: `background:${Pp.s1}` }), h('strong', { text: fmt(interp(series(q, 'Rural'), mval, true)) }), 'villages'),
          h('span', {}, h('i', { style: `background:${Pp.s2}` }), h('strong', { text: fmt(interp(series(q, 'Urban'), mval, true)) }), 'towns')))));
      charts.forEach(c => c.setMarker(mval));
    }
    slider.addEventListener('input', () => { mval = Math.exp(Number(slider.value)); updateSim(); });
    // table twin: the model's prediction grid (T09c)
    const simBtn = h('button', { class: 'btn small', type: 'button', 'aria-pressed': 'false', text: 'Table' });
    sim.actions.append(simBtn);
    const simTable = h('div', { class: 'table-box', hidden: true });
    sim.body.append(simTable);
    const cell = (q, sec, m, fmt) => { const r = ec.find(x => x.quantity === q && x.sector === sec && x.mpce_adj === m); return r ? fmt(r.est) : '–'; };
    simBtn.addEventListener('click', () => {
      const toTable = simTable.hidden;
      simTable.hidden = !toTable; simGrid.hidden = toTable;
      simBtn.setAttribute('aria-pressed', String(toTable));
      simBtn.textContent = toTable ? 'Chart' : 'Table';
      if (toTable) simTable.replaceChildren(makeTable({ minWidth: 640,
        columns: ['Spending per person a month', 'Chance of buying: villages', 'towns', 'If it buys: villages', 'towns', 'Expected: villages', 'towns'],
        rows: grid9.map(m => [rs(Math.round(m / 10) * 10), cell('participation_pct', 'Rural', m, v => pct(v)), cell('participation_pct', 'Urban', m, v => pct(v)),
          cell('mean_A_buyers', 'Rural', m, rs), cell('mean_A_buyers', 'Urban', m, rs), cell('expected_A', 'Rural', m, rs), cell('expected_A', 'Urban', m, rs)]) }));
      else drawSim();
    });
    entries.push({ render() { if (!simGrid.hidden) drawSim(); else updateSim(); } });

    // ---- forest plots
    const TERMS = [['Urban', 'Lives in a town or city (vs village)'], ['ln household size', 'Household twice as large', true], ['Female head', 'Female head (vs male)'],
      ['head_age_grp: <35', 'Head under 35 (vs 35–49)'], ['head_age_grp: 50-64', 'Head 50–64'], ['head_age_grp: 65+', 'Head 65 or over'],
      ['head_edu_grp: Up to primary', 'Head schooled up to primary (vs not literate)'], ['head_edu_grp: Middle', 'Head: middle school'], ['head_edu_grp: Secondary', 'Head: secondary'],
      ['head_edu_grp: Higher secondary', 'Head: higher secondary'], ['head_edu_grp: Graduate & above', 'Head: graduate or above'],
      ['hh_type_grp: Regular wage/salary', 'Regular wage or salary (vs self-employed)'], ['hh_type_grp: Casual labour', 'Casual labour'], ['hh_type_grp: Others', 'Other household type'],
      ['social_grp: ST', 'Scheduled Tribe (vs others)'], ['social_grp: SC', 'Scheduled Caste'], ['social_grp: OBC', 'Other Backward Class']];
    const forest = (tbl, title, sub, valueName) => chartCard(grid, { title, subtitle: sub, note: 'Blue: clearly different from the comparison group (95% CI does not cross 1). Grey: no clear difference.' }, (box, w) => {
      const core = by(tbl.filter(r => r.model === 'Core'), 'term');
      const data = TERMS.filter(([t]) => core[t]).map(([t, label, dbl]) => {
        const r = core[t];
        const k = dbl ? Math.LN2 : 1;           // household size enters as a log: report a doubling
        return { label, est: Math.exp(r.coef * k), lo: Math.exp((r.coef - 1.959964 * r.se) * k), hi: Math.exp((r.coef + 1.959964 * r.se) * k) };
      });
      dots(box, w, { label: title, data, ref: 1, log: true, fmt: v => '×' + nf(v, 2), axisFmt: v => '×' + nf(v, 2), xTitle: valueName, valueName, rowH: 24 });
      return { columns: ['Factor', 'Ratio', '95% CI'], rows: data.map(d => [d.label, nf(d.est, 2), range(d.lo, d.hi, v => nf(v, 2))]) };
    });
    entries.push(forest(T.T07_logit, 'What changes the chance of buying?', 'Odds ratios from the participation model (×1 = no effect)', 'Odds of buying (ratio)'));
    entries.push(forest(T.T08_gamma, 'What changes how much buyers spend?', 'Spending ratios from the spending model (×1 = no effect)', 'Spending if buying (ratio)'));

    // ---- model checks
    entries.push(chartCard(grid, { title: 'Does the model predict well?', subtitle: 'Observed against predicted % buying, households grouped into ten bands of predicted chance', note: `Points near the dashed line mean good calibration. Discrimination (AUC) ${nf(diag('in_sample_auc'), 3)}; ${nf(diag('cv_auc'), 3)} when tested on held-out villages and blocks.` }, (box, w, entry) => {
      const Pp = palette();
      const pts = T.T10b_calibration.map(r => ({ x: r.predicted_pct, y: r.observed_pct }));
      const top = Math.ceil(d3.max(pts, p => Math.max(p.x, p.y)) / 10) * 10;
      curves(box, w, { label: 'Calibration of the participation model', series: [{ name: 'Decile of predicted chance', color: Pp.s1, points: pts, dotsOnly: true }], xDomain: [0, top], yMax: top, yMin: 0, diagonal: true,
        xTicks: d3.range(0, top + 1, 10), xFmt: v => v + '%', xFmtLong: v => `Predicted ${pct(v)}`, xTitle: 'Predicted % buying', fmt: v => pct(v), axisFmt: v => v + '%', height: 280 }, entry);
      return { columns: ['Band', 'Predicted %', 'Observed %'], rows: T.T10b_calibration.map(r => [r.decile, pct(r.predicted_pct), pct(r.observed_pct)]) };
    }));
    entries.push(chartCard(grid, { title: 'Are the results robust?', subtitle: 'The main elasticity under different modelling choices', note: 'Every reasonable choice gives an elasticity well above 1. Only unadjusted MPCE, which counts device spending on both sides, is higher.' }, (box, w) => {
      const NAMES = { 'Main: acquisition A, Gamma, adjusted MPCE': 'Main model', 'Outcome includes repairs (D = A + R)': 'Include repairs', 'Excluding households that received a free device': 'Drop free-device households', 'Log-normal positive part (WLS on ln A)': 'Log-normal spending model', 'Unadjusted MPCE': 'Unadjusted MPCE', 'Extended covariates (internet use, members 15-29)': 'Add internet use, young members', 'Quadratic in ln MPCE (average elasticity)': 'Curved (quadratic) MPCE term' };
      const data = SENS.map(s => ({ label: NAMES[s.scenario] || (s.scenario.startsWith('A winsorised') ? 'Cap extreme spending (99th pct)' : s.scenario), est: s.elasticity, lo: s.elasticity_lo, hi: s.elasticity_hi, strong: s.scenario.startsWith('Main') }));
      dots(box, w, { label: 'Sensitivity of the elasticity', data, ref: 1, fmt: v => nf(v, 2), axisFmt: v => nf(v, 1), xTitle: 'Elasticity', valueName: 'elasticity', rowH: 26 });
      return { columns: ['Model choice', 'Elasticity', '95% CI'], rows: data.map(d => [d.label, nf(d.est, 2), range(d.lo, d.hi, v => nf(v, 2))]) };
    }));
    foldCards(grid, 'Inspect model coefficients, calibration and sensitivity', Array.from(grid.children).slice(2));
    return entries;
  }

  // ======================================================================= Market brief
  const SEG_LEVEL = ['poorest 20%', 'second 20%', 'middle 20%', 'fourth 20%', 'richest 20%'];
  function segLabel(group) {                 // 'Rural Q1 (poorest)' -> 'Villages, poorest 20%'
    const sp = group.indexOf(' ');
    const sec = group.slice(0, sp), q = QL.indexOf(group.slice(sp + 1));
    return `${sec === 'Rural' ? 'Villages' : 'Towns'}, ${q >= 0 ? SEG_LEVEL[q] : group.slice(sp + 1)}`;
  }
  function buildBrief(panel) {
    const P = palette();
    const entries = [];
    window.dashboardFindings.render(panel, 'brief');
    window.deviceEvidence.vendorCard(panel);
    const grid = h('div', { class: 'grid' });
    panel.append(grid);
    const SEG = T.T12_segments;
    entries.push(chartCard(grid, { title: 'Where the buyers and the money are', subtitle: 'Share of households, of buying households and of device spending, for ten market segments', wide: true, note: 'Segments: villages and towns, each split by the five all-India spending levels (so most of the poorest 20% live in villages and most of the richest 20% in towns). A segment whose spending share is above its household share is a high-value segment.' }, (box, w, entry) => {
      const Pp = palette();
      const rows = SEG.map(s => ({ label: segLabel(s.group), values: { hh: s.households_share_pct, buy: s.buyers_share_pct, val: s.value_share_pct } }));
      groupedH(box, w, { label: 'Market segments: shares of households, buyers and spending', rows, keys: [{ key: 'hh', name: 'Households', color: Pp.gray }, { key: 'buy', name: 'Buying households', color: Pp.s1 }, { key: 'val', name: 'Device spending', color: Pp.s2 }], fmt: v => pct(v), axisFmt: v => v + '%', barH: 7 }, entry);
      return { columns: ['Segment', '% of households', '% of buyers', '% of spending', 'Spend per buyer'], rows: SEG.map((s, i) => [rows[i].label, pct(s.households_share_pct), pct(s.buyers_share_pct), pct(s.value_share_pct), rs(s.mean_A_buyers)]) };
    }));
    const TYP = [
      ['High reach, high value', 'Lead markets: full range, newer models and upgrades'],
      ['High reach, lower value', 'Volume markets: entry and mid-range phones, instalment plans'],
      ['Lower reach, high value', 'Premium buyers but fewer of them: widen reach through more outlets and financing'],
      ['Lower reach, lower value', 'Affordable models, repair and spare-part networks']
    ];
    const totHH = d3.sum(STATES, s => s.est_households_mn), totVal = d3.sum(STATES, s => s.est_households_mn * s.mean_A_all_hh);
    const reg = card(grid, { title: 'Regional strategy', subtitle: 'The four groups of States from the States tab: their size and their share of device buying', wide: true,
      note: 'Spending share = share of all money households spent buying devices (new and second-hand). Shares are of the 36 State/UT estimates, which leave out a small special stratum (34 sample households) counted only in the all-India figures.' });
    reg.body.append(makeTable({ columns: ['Group of States', 'States', 'Households', '% of households', '% of device spending', 'Largest States', 'Possible response'], textCols: [0, 5, 6], minWidth: 760,
      rows: TYP.map(([t, resp]) => {
        const list = STATES.filter(s => s.typology === t).sort((a, b) => b.est_households_mn - a.est_households_mn);
        const hh = d3.sum(list, s => s.est_households_mn), val = d3.sum(list, s => s.est_households_mn * s.mean_A_all_hh);
        return [t, nf(list.length), crore(hh), pct(hh / totHH * 100), pct(val / totVal * 100), list.slice(0, 3).map(s => s.group).join(', '), resp];
      }) }));
    const MK = T.T06_market_size;
    const tot = MK.find(r => r.category === 'all' && r.component === 'Total');
    entries.push(chartCard(grid, { title: `Household spending on devices: about ₹${nf(tot.total_rs_crore)} crore a year`, subtitle: 'By device type and kind of spending, ₹ crore', wide: true, note: `95% CI ₹${nf(tot.lo)}–${nf(tot.hi)} crore. Built from households’ own reports, so it is likely to understate the market (recall over a year, fewer very rich households in surveys). Use it for patterns, not exact market size.` }, (box, w, entry) => {
      const Pp = palette();
      const comp = c => k => (MK.find(r => r.category === c && r.component === k) || {}).total_rs_crore || 0;
      const rows = ['mobile', 'computer', 'audio'].map(c => ({ label: CAT_NAME[c], parts: { n: comp(c)('First-hand purchases'), s: comp(c)('Second-hand purchases'), r: comp(c)('Repair & maintenance') } }));
      stacked(box, w, { label: 'Market size by device type', rows, mode: 'abs', keys: [{ key: 'n', name: 'New', color: Pp.s1 }, { key: 's', name: 'Second-hand', color: Pp.s2 }, { key: 'r', name: 'Repairs', color: Pp.s3 }], fmt: v => '₹' + nf(v), axisFmt: v => '₹' + nf(v), rowH: 40 }, entry);
      return { columns: ['Device', 'New ₹ cr', 'Second-hand ₹ cr', 'Repairs ₹ cr'], rows: rows.map(r => [r.label, nf(r.parts.n), nf(r.parts.s), nf(r.parts.r)]) };
    }));
    const imp = card(grid, { title: 'What firms can do', subtitle: 'Evidence from this study and possible responses', wide: true });
    const mob = CATS.mobile['All India'], com = CATS.computer['All India'], aud = CATS.audio['All India'];
    imp.body.append(makeTable({ columns: ['Segment', 'Evidence', 'Possible response'], textCols: [0, 1, 2], rows: [
      ['Earphones & speakers', `${pct(aud.participation_pct)} buy; ${rs(aud.mean_A_buyers)} per buyer; ${pct(CATS.audio['Q1 (poorest)'].participation_pct, 0)} even in the poorest fifth`, 'Wide distribution, low price points, bundles with phones'],
      ['Mobile phones', `${pct(mob.participation_pct)} buy; more households buy as income rises (participation elasticity ${nf(CATM['mobile (all households)'].elast_participation, 2)}); ${pct(mob.hire_pct_of_new_buyers, 0)} of new buyers use instalments`, 'Entry models and easy financing'],
      ['Computers & tablets', `${pct(com.participation_pct, 2)} buy; ${pct(CATS.computer['Q5 (richest)'].participation_pct, 2)} in the richest fifth; most income-sensitive (${nf(CATM['computer (all households)'].elast_overall, 2)})`, 'Target better-off households; affordability schemes to widen the market'],
      ['Repairs', `${pct(nat.share_repair_pct)} of device spending; ${pct(G['Q1 (poorest)'].share_repair_pct)} for the poorest fifth`, 'Repair networks and spare parts in poorer and rural areas'],
      ['Second-hand', `${pct(nat.share_second_pct)} of device spending; spread evenly across income groups`, 'Small recorded market; certified refurbished channels need checking'],
      ['Regions', 'Four groups of States by reach and value (see Regional strategy above)', 'Volume offers where many buy cheaply; premium ranges where buyers spend more']
    ] }));
    return entries;
  }

  // ======================================================================= About
  function buildAbout(panel) {
    const flow = by(T.T01_sample_flow, 'step');
    const p = h('div', { class: 'prose' });
    const add = (tag, text) => p.append(h(tag, { text }));
    window.dashboardFindings.render(panel, 'about');
    add('h3', 'Data');
    add('p', `Household Consumption Expenditure Survey (HCES) 2022–23, run by the National Statistics Office (Ministry of Statistics and Programme Implementation) from August 2022 to July 2023. The unit-level files cover ${nf(SAMPLE.households.value)} households in ${nf(SAMPLE.psus.value)} villages and urban blocks across ${nf(SAMPLE.states.value)} States and UTs. They are a free download from microdata.gov.in (catalogue 224).`);
    add('p', 'Devices studied: mobile handsets (item 623); PCs, laptops, tablets, peripherals and software (622); headphones, earphones, Bluetooth devices and speakers (035). For each, the survey records spending in the last 365 days on new purchases, second-hand purchases and repairs.');
    window.deviceEvidence.about(p);
    add('h3', 'Method in plain words');
    p.append(h('ul', {},
      h('li', { text: 'Survey weights: each surveyed household stands for many similar households, so all percentages and averages are weighted to represent all of India.' }),
      h('li', { text: 'Confidence intervals: the range in which the true value probably lies (95%), allowing for the survey’s design (strata and clusters).' }),
      h('li', { text: 'Spending levels: households are ranked by monthly spending per person (MPCE, with device spending removed) and split into five equal groups.' }),
      h('li', { text: 'Two-part model: a logistic regression for whether a household buys, and a Gamma regression for how much buyers spend.' }),
      h('li', { text: 'Elasticity: the % change in expected device spending for a 1% change in household consumption.' }),
      h('li', { text: 'Concentration index: how much spending is concentrated among richer households (0 = spread evenly).' })));
    add('h3', 'Checks');
    add('p', `Before any analysis, the code reproduces the official average MPCE (Rs ${nf(VAL['Average MPCE (Rs) - Rural'].published, 2)} rural, Rs ${nf(VAL['Average MPCE (Rs) - Urban'].published, 2)} urban) to the paisa, and all State/UT averages within ${nf(d3.max(T.T02b_validation_states, r => Math.abs(r.mpce_diff_pct)), 3)}%. The model sample has ${nf(flow['Complete covariates (model sample)'].households)} households; ${nf(flow['Households in LEVEL 01'].households - flow['Complete covariates (model sample)'].households)} are left out because their social group was not reported.`);
    add('h3', 'Limitations');
    p.append(h('ul', {},
      h('li', { text: 'One survey year: the results show associations, not causes.' }),
      h('li', { text: 'Item codes combine products: no brands, models or shops; no quantities for audio items.' }),
      h('li', { text: 'Second-hand purchases cannot be separated from certified refurbished devices.' }),
      h('li', { text: 'A household that bought nothing may still own devices; rupee amounts are not adjusted for regional prices.' }),
      h('li', { text: 'Market totals come from household reports and are likely to understate industry sales.' })));
    add('h3', 'How to reproduce');
    add('p', 'Run these commands from the code folder with Python, NumPy, pandas and matplotlib.');
    p.append(h('pre', { class: 'cmd', text: 'python run_all.py              # all steps, raw data to dashboard\npython 07_dashboard.py --build  # rebuild this page from outputs/tables' }));
    add('p', `Survey results come from the CSV files in outputs/tables (${DATA.meta.tables.length} tables). Page built on ${DATA.meta.built}.`);
    add('h3', 'Project');
    add('p', 'Geographic and Socioeconomic Patterns in Digital Device Expenditure in India. Experiential Learning, Principles of Management and Economics (HS25ITA), V Semester CS-CD, RV College of Engineering, 2026-27. Team: Rajath V Shanbhogue (1RV24CD039) and Siddhanth K Jain (1RV24CD051). Faculty: Prof. Nandini B.');
    add('p', 'Built with Python (pandas, NumPy) and D3.js. AI assistance used in this project is described in the team’s AI-use declaration.');
    for (const heading of Array.from(p.querySelectorAll('h3'))) {
      const group = h('details', { class: 'method-group', open: heading.textContent === 'Data' });
      heading.before(group); group.append(h('summary', { text: heading.textContent }));
      while (heading.nextElementSibling && heading.nextElementSibling.tagName !== 'H3') group.append(heading.nextElementSibling);
      heading.remove();
    }
    panel.append(p);
    return [];
  }

  // ======================================================================= tabs, theme, resize
  const PANELS = [['overview', buildOverview], ['eda', buildEDA], ['who', buildWho], ['what', buildWhat], ['states', buildStates], ['model', buildModel], ['brief', buildBrief], ['about', buildAbout],
    ['compare', panel => { window.buildDigitalComparison(panel); return []; }], ['scenario', window.buildDigitalScenario],
    ['surface', window.buildDigitalSurface], ['market', window.buildDigitalMarket]];
  const built = {};
  let current = null;
  function renderPanel(id) { (built[id] || []).forEach(e => e.render()); }
  function showPanel(id, focus, syncHash = true) {
    if (!PANELS.some(p => p[0] === id)) id = 'overview';
    current = id;
    document.documentElement.dataset.dashboardSection = id;
    sectionPicker.value = id;
    for (const [pid] of PANELS) {
      const on = pid === id;
      const tab = document.getElementById('tab-' + pid);
      tab.setAttribute('aria-selected', String(on));
      tab.tabIndex = on ? 0 : -1;
      document.getElementById('panel-' + pid).hidden = !on;
    }
    hideTip();
    if (!built[id]) built[id] = PANELS.find(p => p[0] === id)[1](document.getElementById('panel-' + id));
    renderPanel(id);
    if (syncHash) writeHash('#' + id);
    const activeTab = document.getElementById('tab-' + id);
    if (focus) activeTab.focus();
    const nav = activeTab.parentNode;
    const tabBox = activeTab.getBoundingClientRect(), navBox = nav.getBoundingClientRect();
    if (tabBox.right > navBox.right) nav.scrollLeft += tabBox.right - navBox.right;
    if (tabBox.left < navBox.left) nav.scrollLeft -= navBox.left - tabBox.left;
  }
  const tabs = PANELS.map(p => document.getElementById('tab-' + p[0]));
  const sectionPicker = document.getElementById('section-picker');
  tabs.forEach((tab, index) => sectionPicker.add(new Option(tab.textContent, PANELS[index][0])));
  sectionPicker.addEventListener('change', () => showPanel(sectionPicker.value));
  tabs.forEach((t, i) => {
    t.addEventListener('click', () => showPanel(PANELS[i][0]));
    t.addEventListener('keydown', e => {
      let j = null;
      if (e.key === 'ArrowRight') j = (i + 1) % tabs.length;
      if (e.key === 'ArrowLeft') j = (i - 1 + tabs.length) % tabs.length;
      if (e.key === 'Home') j = 0;
      if (e.key === 'End') j = tabs.length - 1;
      if (j !== null) { e.preventDefault(); showPanel(PANELS[j][0], true); }
    });
  });
  const root = document.documentElement;
  const mq = window.matchMedia ? window.matchMedia('(prefers-color-scheme: dark)') : { matches: false, addEventListener() {} };
  const themeBtn = document.getElementById('theme-toggle');
  const theme = () => root.dataset.theme || (mq.matches ? 'dark' : 'light');
  const applyTheme = () => { root.dataset.color = theme(); };
  function syncThemeButton() { applyTheme(); const dark = theme() === 'dark'; themeBtn.textContent = dark ? 'Light mode' : 'Dark mode'; themeBtn.setAttribute('aria-pressed', String(dark)); }
  try { const saved = localStorage.getItem('dds-theme'); if (saved === 'light' || saved === 'dark') root.dataset.theme = saved; } catch (e) { /* storage blocked */ }
  syncThemeButton();
  themeBtn.addEventListener('click', () => {
    root.dataset.theme = theme() === 'dark' ? 'light' : 'dark';
    try { localStorage.setItem('dds-theme', root.dataset.theme); } catch (e) { /* storage blocked */ }
    syncThemeButton();
    renderPanel(current);
  });
  if (mq.addEventListener) mq.addEventListener('change', () => { if (!root.dataset.theme) { syncThemeButton(); renderPanel(current); } });
  document.getElementById('print-btn').addEventListener('click', () => window.print());
  let rt = null, lastW = window.innerWidth;
  window.addEventListener('resize', () => {
    if (Math.abs(window.innerWidth - lastW) < 8) return;
    lastW = window.innerWidth;
    clearTimeout(rt);
    rt = setTimeout(() => renderPanel(current), 160);
  });
  window.addEventListener('beforeprint', () => renderPanel(current));
  function openQuestionBookmark() {
    if (location.pathname !== '/' || location.hash !== '#question') return false;
    location.replace('/assistant#question');
    return true;
  }
  const stageNames = ['process', 'model', 'calibration', 'shapley', 'recourse', 'bias'];
  function stageHash(stage) { return '#scenario/pipeline/' + stage; }
  function writeHash(hash, push = false) {
    if (location.hash === hash) return;
    try { history[push ? 'pushState' : 'replaceState'](null, '', hash); } catch (e) { /* offline history can be unavailable */ }
  }
  function openPipeline(stage, focus = false) {
    if (!stageNames.includes(stage)) return;
    if (focus) writeHash(stageHash(stage), true);
    showPanel('scenario', false, false);
    const picker = document.getElementById('model-pipeline-stage');
    picker.value = stage;
    document.getElementById('household-lab-tab-1').click();
    picker.dispatchEvent(new Event('change', { bubbles: true }));
    if (focus) picker.focus();
  }
  window.openModelComparison = function() {
    writeHash('#compare/validation', true);
    showPanel('compare', false, false);
    document.getElementById('dc-tab-validation').click();
    const scores = document.getElementById('decision-metric-scores');
    if (scores) {
      scores.tabIndex = -1;
      scores.focus();
    }
  };
  document.addEventListener('click', event => {
    const action = event.target.closest('[data-evidence-stage]');
    if (action) { event.preventDefault(); openPipeline(action.dataset.evidenceStage, true); return; }
  });
  document.addEventListener('scenario-view-changed', event => {
    const index = event.detail;
    writeHash(index === 1 ? stageHash(document.getElementById('model-pipeline-stage').value)
      : ['#scenario', '', '#scenario/explain', '#scenario/threshold'][index]);
  });
  document.addEventListener('change', event => {
    if (event.target.id === 'model-pipeline-stage') writeHash(stageHash(event.target.value));
  });
  function visitBookmark() {
    if (openQuestionBookmark()) return;
    const [panel, view, stage] = location.hash.slice(1).split('/');
    if (panel === 'compare' && view) {
      const preview = stage === 'test' || new URLSearchParams(location.search).get('test-scores') === '1';
      if (preview !== window.digitalComparisonPreview) { location.reload(); return; }
    }
    if (panel && !PANELS.some(([id]) => id === panel)) return;
    if (panel === 'scenario' && view === 'pipeline' && stageNames.includes(stage)) {
      openPipeline(stage);
      document.querySelector('.model-pipeline').scrollIntoView({ block: 'start' });
      return;
    }
    showPanel(panel || 'overview', false, !view);
    if (panel === 'compare' && view) {
      const tab = document.getElementById('dc-tab-' + view);
      tab?.click();
      if (view === 'validation' && stage === 'buyer-mae') {
        const metric = document.getElementById('dc-decision-metric');
        if (metric && Array.from(metric.options).some(option => option.value === 'positive_spending.mae')) {
          metric.value = 'positive_spending.mae';
          metric.dispatchEvent(new Event('change'));
        }
      }
      if (view === 'validation' && stage === 'spending-tables') {
        const card = document.getElementById('dc-scores-expected_spending');
        if (card) {
          card.closest('details').open = true;
          card.scrollIntoView({ block: 'start' });
          writeHash('#compare/validation/spending-tables');
          return;
        }
      }
      if (tab) (view === 'validation' ? document.getElementById('decision-metric-scores') || tab : tab).scrollIntoView({ block: 'start' });
    }
    if (panel === 'scenario' && (view === 'explain' || view === 'threshold')) {
      document.getElementById('household-lab-tab-' + (view === 'explain' ? 2 : 3)).click();
    }
  }
  window.addEventListener('hashchange', visitBookmark);
  if (!location.hash || PANELS.some(([id]) => id === location.hash.slice(1).split('/')[0]) || location.hash === '#question') {
    visitBookmark();
  } else {
    showPanel('overview');
  }
})();
