(() => {
  'use strict';

  const data = window.DASHBOARD_DATA;
  const tables = data.tables;
  const diagnostics = new Map((tables.T10_diagnostics || []).map(row => [row.diagnostic, row.value]));
  const legacy = [
    ['logit_gamma', 'participation', 'auc', 'cv_auc'],
    ['logit_gamma', 'participation', 'brier', 'cv_brier'],
    ['logit_lognormal', 'participation', 'auc', 'cv_auc'],
    ['logit_lognormal', 'participation', 'brier', 'cv_brier'],
    ['logit_gamma', 'positive_spending', 'rmse', 'cv_rmse_positive_gamma'],
    ['logit_lognormal', 'positive_spending', 'rmse', 'cv_rmse_positive_lognormal'],
    ['logit_gamma', 'positive_spending', 'mae', 'cv_mae_positive_gamma'],
    ['logit_lognormal', 'positive_spending', 'mae', 'cv_mae_positive_lognormal'],
    ['logit_gamma', 'expected_spending', 'rmse', 'cv_rmse_EA_two_part'],
    ['cell_means', 'expected_spending', 'rmse', 'cv_rmse_EA_cell_means'],
    ['logit_gamma', 'expected_spending', 'mae', 'cv_mae_EA_two_part'],
    ['cell_means', 'expected_spending', 'mae', 'cv_mae_EA_cell_means']
  ].map(([model, target, metric, key]) => ({ model, target, metric, value: number(diagnostics.get(key)) }))
    .filter(row => row.value !== null);
  const fresh = (tables.T15_model_comparison || []).filter(row => number(row.value) !== null);
  const folds = tables.T15b_model_comparison_folds || [];
  const split = tables.T15c_fold_provenance || [];
  const specs = new Map((tables.T15d_model_specs || []).map(row => [row.model, row]));
  const sensitivity = tables.T11_sensitivity || [];

  const targets = {
    expected_spending: ['All households', 'Annual spending on device acquisitions, including households with zero spending.'],
    positive_spending: ['Buyers only', 'Annual spending on device acquisitions among households with positive spending.'],
    participation: ['Purchase participation', 'The probability that a household spent anything on device acquisitions.']
  };
  const metrics = {
    rmse: ['RMSE', 'Root mean squared error, in ₹ per household per year. Larger errors carry more weight. Lower is better.'],
    mae: ['MAE', 'Mean absolute error, in ₹ per household per year. Lower is better.'],
    mean_error: ['Mean error', 'Average predicted minus observed spending, in ₹ per household per year. Values closer to zero indicate less average bias.'],
    auc: ['AUC', 'Ability to rank buyers above non-buyers. 0.5 is chance and 1 is perfect ranking. Higher is better.'],
    brier: ['Brier score', 'Mean squared error of purchase probabilities. Lower is better.'],
    log_loss: ['Log loss', 'Error in purchase probabilities that penalises confident wrong predictions. Lower is better.'],
    average_precision: ['Average precision', 'Precision averaged over increases in recall. Higher is better.'],
    f1: ['F1', 'Harmonic mean of precision and recall at a 0.50 probability threshold.'],
    precision: ['Precision', 'Share of predicted buyers who bought, at 0.50.'],
    recall: ['Recall', 'Share of actual buyers identified, at 0.50.'],
    specificity: ['Specificity', 'Share of actual non-buyers identified, at 0.50.'],
    accuracy: ['Accuracy', 'Share correctly classified, at 0.50.'],
    r2: ['R²', 'Explained variation relative to the weighted test-sample mean. Higher is better.'],
    mape: ['MAPE', 'Mean absolute percentage error among actual buyers. Lower is better.']
  };
  const models = {
    logit_gamma: {
      name: 'Logit + Gamma',
      participation: 'Weighted logistic regression for positive acquisition spending.',
      amount: 'Weighted Gamma regression with a log link for spending among buyers.',
      combination: 'Multiply purchase probability by predicted spending among buyers.'
    },
    logit_lognormal: {
      name: 'Logit + log-normal',
      participation: 'Weighted logistic regression for positive acquisition spending.',
      amount: 'Weighted least squares on log spending among buyers. A training-set smearing factor converts predictions back to rupees.',
      combination: 'Multiply purchase probability by the retransformed spending prediction.'
    },
    logit_gamma_quadratic: {
      name: 'Logit + Gamma with quadratic MPCE',
      participation: 'Weighted logistic regression with a squared log adjusted MPCE term.',
      amount: 'Weighted Gamma regression with a log link and a squared log adjusted MPCE term.',
      combination: 'Multiply purchase probability by predicted spending among buyers.'
    },
    intercept_only: {
      name: 'Intercept only',
      participation: 'Survey-weighted purchase rate among training households.',
      amount: 'Survey-weighted mean spending among training buyers.',
      combination: 'Multiply the training purchase rate by the training buyer mean.'
    },
    cell_means: {
      name: 'State × sector × quintile means',
      participation: 'The expanded run estimates a survey-weighted purchase rate within each training cell.',
      amount: 'The expanded run estimates the survey-weighted mean among buyers within each training cell. T10 scores the overall cell mean.',
      combination: 'Cells combine State or Union Territory, rural or urban sector, and MPCE quintile. The expanded run learns quintile cutoffs on the training fold.'
    },
    gradient_boosted_two_part: {
      name: 'Gradient-boosted two-part model',
      participation: 'Survey-weighted gradient-boosted classification.',
      amount: 'Survey-weighted gradient-boosted regression among buyers.',
      combination: 'Multiply purchase probability by predicted spending among buyers.'
    },
    tweedie: {
      name: 'Tweedie regression',
      participation: 'Models spending directly across households with zero and positive amounts.',
      amount: 'A Tweedie mean model with a log link estimates annual spending.',
      combination: 'Return the model’s predicted mean across all households.'
    }
  };

  function number(value) {
    if (value === null || value === undefined || value === '' || typeof value === 'boolean') return null;
    const parsed = Number(value);
    return Number.isFinite(parsed) ? parsed : null;
  }

  function format(value, digits = 2) {
    const parsed = number(value);
    return parsed === null ? '—' : new Intl.NumberFormat('en-IN', {
      minimumFractionDigits: digits,
      maximumFractionDigits: digits
    }).format(parsed);
  }

  function node(tag, content, attributes = {}) {
    const element = document.createElement(tag);
    if (content !== null) element.textContent = content;
    Object.entries(attributes).forEach(([key, value]) => element.setAttribute(key, value));
    return element;
  }

  function text(tag, value, className) {
    return node(tag, value, className ? { class: className } : {});
  }

  function card(title, description) {
    const element = text('article', null, 'dc-card');
    element.append(text('h3', title));
    if (description) element.append(text('p', description, 'dc-description'));
    return element;
  }

  function table(title, headings, rows, selected = -1, isBest = () => false) {
    const wrapper = node('div', null, { class: 'dc-table-wrap', tabindex: '0', role: 'region', 'aria-label': title });
    const element = text('table', null, 'dc-table');
    const thead = node('thead', null);
    const headerRow = node('tr', null);
    const tbody = node('tbody', null);
    headings.forEach(heading => headerRow.append(node('th', heading, { scope: 'col',
      ...(heading.endsWith('· Selected') ? { class: 'dc-chosen-column' } : {}) })));
    thead.append(headerRow);
    rows.forEach((dataRow, rowIndex) => {
      const row = node('tr', null, rowIndex === selected ? { class: 'dc-chosen-row' } : {});
      dataRow.forEach((value, index) => {
        const cell = index ? node('td', null) : node('th', null, { scope: 'row' });
        if (value instanceof Node) cell.append(value);
        else cell.textContent = value;
        if (headings[index].endsWith('· Selected')) cell.classList.add('dc-chosen-column');
        if (isBest(rowIndex, index)) {
          cell.classList.add('dc-best-score');
          cell.append(text('span', 'Best', 'dc-best-label'));
        }
        row.append(cell);
      });
      tbody.append(row);
    });
    element.append(text('caption', title), thead, tbody);
    wrapper.append(element);
    return wrapper;
  }

  const chosen = 'logit_gamma';
  const selectedLabel = 'Logit + Gamma · Selected';

  function scoreFormat(value, metric) {
    const parsed = number(value);
    if (parsed === null) return '—';
    if (metric === 'mape') return format(parsed, 2) + '%';
    if (['rmse', 'mae', 'mean_error'].includes(metric)) return '₹' + format(parsed, 2);
    return format(parsed, 4);
  }

  function modelStatus(key) {
    if (fresh.some(r => r.model === key)) return 'Expanded run';
    if (legacy.some(r => r.model === key)) return 'Saved validation';
    if (key === 'logit_gamma_quadratic') return 'Fitted for sensitivity';
    return 'Candidate awaiting data';
  }

  function metricLoss(metric, score) {
    if (metric === 'mean_error') return Math.abs(score);
    const higher = ['auc', 'average_precision', 'f1', 'precision', 'recall', 'specificity', 'accuracy', 'r2'];
    return higher.includes(metric) ? -score : score;
  }

  const testScores = new URLSearchParams(location.search).get('test-scores') === '1'
    || /^#compare\/[^/]+\/test$/.test(location.hash) ? data.comparisonTestScores : null;

  window.digitalComparisonPreview = Boolean(testScores);
  const decisionMetrics = [
    ['positive_spending', 'mae', 'Buyer spending · average absolute error', 'How far is a buyer’s predicted annual spend from the amount they reported, on average?'],
    ['expected_spending', 'mae', 'All households · average absolute error', 'How far is the annual spending estimate from the reported amount across all households, including those who bought nothing?'],
    ['expected_spending', 'rmse', 'All households · large-error penalty', 'Which model makes smaller errors when unusually large misses receive more weight?'],
    ['positive_spending', 'rmse', 'Buyer spending · large-error penalty', 'Among buyers, which model best limits large errors in annual spending?'],
    ['participation', 'auc', 'Purchase participation · ranking buyers', 'How well does the model rank a household that bought a device above one that did not?'],
    ['participation', 'brier', 'Purchase participation · probability error', 'How close are predicted purchase probabilities to the recorded yes-or-no outcomes?']
  ];

  function decisionChart() {
    const element = card('Which model works best for your question?');
    element.id = 'decision-metric-scores';
    element.tabIndex = -1;
    const label = node('label', 'Comparison metric', {for: 'dc-decision-metric'});
    const select = node('select', null, {id: 'dc-decision-metric'});
    const control = text('div', null, 'dc-metric-control');
    const result = node('div', null, {'aria-live': 'polite', 'aria-atomic': 'true'});
    const available = decisionMetrics.filter(([target, metric]) =>
      fresh.some(row => row.target === target && row.metric === metric && row.model === chosen));
    for (const [target, metric, title] of available) {
      select.append(node('option', title, {value: target + '.' + metric}));
    }
    function draw() {
      const [target, metric, , question] = available[select.selectedIndex];
      const ranks = fresh.filter(row => row.target === target && row.metric === metric)
        .map(row => ({model: row.model, value: number(row.value), loss: metricLoss(metric, Number(row.value))}))
        .sort((a, b) => a.loss - b.loss);
      const selected = ranks.find(row => row.model === chosen);
      const rankOf = row => 1 + ranks.filter(r => r.loss < row.loss - 1e-10).length;
      const place = rankOf(selected);
      const wins = ranks.filter(row => row.loss > selected.loss + 1e-10).length;
      const ties = ranks.filter(row => row.model !== chosen && Math.abs(row.loss - selected.loss) <= 1e-10).length;
      const higher = metric === 'auc';
      const direction = higher ? 'higher' : 'lower';
      const leader = ranks[0];
      const next = ranks.find(row => row.loss > selected.loss + 1e-10);
      const other = place === 1 ? next : leader;
      const gap = other ? Math.abs(selected.loss - other.loss) : null;
      const summary = 'Logit + Gamma ranks ' + place + ' of ' + ranks.length + (ties ? ' (tied)' : '')
        + '. Its ' + metrics[metric][0] + ' is ' + direction + ' than ' + wins + ' of the other ' + (ranks.length - 1)
        + ' models' + (ties ? ' and matches ' + ties : '') + '.';
      const summaryLine = text('p', null, 'dc-rank-summary');
      summaryLine.append(text('strong', summary));
      if (other && Number.isFinite(gap)) {
        const difference = scoreFormat(gap, metric);
        const name = models[other.model]?.name || other.model;
        summaryLine.append(document.createTextNode(place === 1
          ? ' The next score is ' + difference + ' away (' + name + ').'
          : ' ' + name + ' leads Logit + Gamma by ' + difference + '.'));
      }
      const list = node('ol', null, {class: 'dc-ranked-scores', role: 'list', 'aria-label': targets[target][0] + ', ranked by ' + metrics[metric][0]});
      const max = target === 'participation' ? 1 : Math.max(...ranks.map(row => row.value));
      for (const row of ranks) {
        const place = rankOf(row);
        const item = node('li', null, {class: 'dc-rank-row' + (row.model === chosen ? ' dc-rank-selected' : '')});
        const name = text('span', models[row.model]?.name || row.model, 'dc-rank-name');
        if (row.model === chosen) name.append(' ', text('span', 'Selected', 'dc-rank-label'));
        if (place === 1) name.append(' ', text('span', 'Best', 'dc-rank-label dc-rank-best'));
        const track = node('span', null, {class: 'dc-rank-track', 'aria-hidden': 'true'});
        const bar = text('span', null);
        bar.style.width = (max ? 100 * row.value / max : 0) + '%';
        track.append(bar);
        item.append(text('span', '#' + place, 'dc-rank-place'), name, track, text('strong', scoreFormat(row.value, metric), 'dc-rank-value'));
        list.append(item);
      }
      const foldScores = folds.filter(row => row.target === target && row.metric === metric && number(row.value) !== null);
      const completeFolds = [...new Set(foldScores.map(row => row.fold))].map(id =>
        foldScores.filter(row => row.fold === id)).filter(group => ranks.every(row => group.some(r => r.model === row.model)));
      const foldWins = completeFolds.filter(group => {
        const ourLoss = metricLoss(metric, Number(group.find(r => r.model === chosen).value));
        return group.every(r => ourLoss <= metricLoss(metric, Number(r.value)) + 1e-10);
      }).length;
      const details = [metrics[metric][0] + ' · ' + direction[0].toUpperCase() + direction.slice(1) + ' is better. Bars start at zero.'];
      if (target !== 'expected_spending' && !ranks.some(row => row.model === 'tweedie')) {
        details.push('Direct Tweedie regression supplies only an all-household spending estimate.');
      }
      if (completeFolds.length) {
        details.push('Logit + Gamma had the best score, counting ties, in ' + foldWins + ' of ' + completeFolds.length + ' individual folds.');
      }
      const subjects = target === 'positive_spending' ? 'buyers' : 'households';
      const sample = d3.sum(split, row => target === 'positive_spending' ? row.test_buyers : row.test_households);
      const provenance = 'Source · HCES 2022–23, tables T15 and T15b. '
        + (sample ? 'Pooled survey-weighted scores for ' + format(sample, 0) + ' held-out ' + subjects + '. ' : '')
        + 'No confidence interval was estimated for differences between models.';
      result.replaceChildren(text('p', question, 'dc-description'), summaryLine, list,
        text('p', details.join(' '), 'dc-source'), text('p', provenance, 'dc-source'));
    }
    if (!available.length) return null;
    select.addEventListener('change', draw);
    control.append(label, select);
    element.append(control, result);
    draw();
    return element;
  }

  function expandedLeaders() {
    if (!fresh.length) return null;
    const element = card('Best scores on the common HCES holdout',
      'All candidates for each target use the same held-out households and survey weights.');
    const measures = [
      ['All households', 'expected_spending', 'rmse'], ['All households', 'expected_spending', 'mae'],
      ['Buyers only', 'positive_spending', 'rmse'], ['Buyers only', 'positive_spending', 'mae'],
      ['Purchase participation', 'participation', 'auc'], ['Purchase participation', 'participation', 'brier']
    ];
    const rows = measures.flatMap(([label, target, metric]) => {
      const scores = fresh.filter(r => r.target === target && r.metric === metric && number(r.value) !== null);
      if (!scores.length) return [];
      const reference = scores.find(r => r.model === chosen);
      const best = Math.min(...scores.map(r => metricLoss(metric, r.value)));
      const leaders = scores.filter(r => Math.abs(metricLoss(metric, r.value) - best) < 1e-10);
      const winner = leaders[0];
      const gap = reference ? metricLoss(metric, reference.value) - best : null;
      const unit = metric === 'rmse' || metric === 'mae' ? ' lower' : metric === 'auc' ? ' higher' : ' lower';
      const relative = gap !== null && reference.value > 0 && (metric === 'rmse' || metric === 'mae') && gap > 1e-10
        ? ' (' + format(100 * gap / reference.value, 2) + '%)' : '';
      return [[label, metrics[metric][0],
        leaders.map(r => r.model === chosen ? selectedLabel : models[r.model]?.name || r.model).join(' / '),
        scoreFormat(winner.value, metric), scoreFormat(reference?.value, metric),
        gap === null ? '—' : gap < 1e-10 ? (leaders.length > 1 ? 'Tied for best' : 'Leads this metric') : scoreFormat(gap, metric) + unit + relative]];
    });
    element.append(table('Holdout leaders by target and metric',
      ['Target', 'Metric', 'Best candidate', 'Best score', 'Logit + Gamma · Selected', 'Best score versus Logit + Gamma'], rows));
    if (split.length) {
      const households = d3.sum(split, row => row.test_households);
      const buyers = d3.sum(split, row => row.test_buyers);
      element.append(text('p', format(households, 0) + ' held-out household predictions (' + format(buyers, 0)
        + ' buyers) pooled across ' + split.length + ' folds. Fold-specific scores appear in Validation.', 'dc-source'));
      element.append(text('p', 'The scenario and 3D tabs use the fitted Logit + Gamma coefficients so the inputs and elasticity explanations correspond to the original specification.', 'dc-source'));
    }
    return element;
  }

  function scoreTable(title, target, keys, value) {
    const candidates = Object.keys(models);
    const leaders = keys.map(metric => {
      const values = candidates.map(key => number(value(key, target, metric)));
      const known = values.filter(v => v !== null);
      if (known.length < 2 || (target === 'participation' && !fresh.length)) return [];
      const best = Math.min(...known.map(v => metricLoss(metric, v)));
      return values.map(v => v !== null && Math.abs(metricLoss(metric, v) - best) < 1e-10);
    });
    const rows = candidates.map(key => [key === chosen ? selectedLabel : models[key].name, ...keys.map(metric => {
      const score = value(key, target, metric);
      return key === 'tweedie' && target !== 'expected_spending' && number(score) === null ? 'N/A' : scoreFormat(score, metric);
    })]);
    return table(title, ['Model', ...keys.map(key => metrics[key][0])], rows, 0,
      (row, col) => Boolean(leaders[col - 1]?.[row]));
  }

  function spendingTableNote(target) {
    const scores = fresh.filter(row => row.target === target && row.metric === 'mae')
      .sort((a, b) => a.value - b.value);
    const selected = scores.find(row => row.model === chosen);
    if (!selected || scores.length < 2) return null;
    const best = scores[0];
    const wins = scores.filter(row => row.value > selected.value + 1e-10).length;
    const leaders = scores.filter(row => Math.abs(best.value - row.value) <= 1e-10);
    const bestNames = leaders.map(row => models[row.model]?.name || row.model).join(' and ');
    const lead = leaders.length > 1 ? bestNames + ' tie for the lowest' : bestNames + ' has the lowest';
    const population = target === 'positive_spending' ? 'among buyers' : 'across all households';
    const note = text('p', null, 'dc-selection');
    if (!leaders.includes(selected)) {
      note.append(text('strong', 'Logit + Gamma has lower mean absolute error than ' + wins + ' of '
        + (scores.length - 1) + ' alternatives ' + population + ' (' + scoreFormat(selected.value, 'mae') + ').'),
        ' ' + lead + ' error at ' + scoreFormat(best.value, 'mae') + '.');
      return note;
    }
    note.append(text('strong', lead + ' mean absolute error ' + population + ' at ' + scoreFormat(best.value, 'mae') + '.'));
    if (leaders.length === 1) {
      const next = scores[1];
      note.append(' Its average error is ' + scoreFormat(next.value - best.value, 'mae') + ' below the next model, '
        + (models[next.model]?.name || next.model) + '.');
    }
    return note;
  }

  function validation(panel) {
    const useFresh = fresh.length > 0;
    const rows = useFresh ? fresh : legacy;
    const value = (model, target, metric) => rows.find(r => r.model === model && r.target === target && r.metric === metric)?.value;
    const rationale = card('Why the household scenarios use Logit + Gamma',
      'Logit estimates whether a household buys. Gamma estimates annual spending among buyers. Multiplying the two estimates gives expected spending across all households, which lets a business distinguish customer reach from spending per buyer.');
    if (!useFresh) {
      const comparisons = [
        ['All households', 'State × sector × quintile means', 'expected_spending', 'cell_means'],
        ['Buyers only', 'Log-normal spending model', 'positive_spending', 'logit_lognormal']
      ].map(([targetLabel, alternativeLabel, target, alternative]) => {
        const reduction = metric => {
          const a = value(chosen, target, metric), b = value(alternative, target, metric);
          return Number.isFinite(a) && b > 0 ? format(100 * (b - a) / b, 1) + '%' : '—';
        };
        return [targetLabel, alternativeLabel, reduction('rmse'), reduction('mae')];
      });
      rationale.append(table('Error reductions against the saved alternatives',
        ['Target', 'Comparator', 'RMSE reduction', 'MAE reduction'], comparisons));
    }

    function measured(target, keys) {
      return useFresh ? keys : keys.filter(metric => rows.some(r => r.target === target && r.metric === metric));
    }
    const grid = text('div', null, 'dc-grid');
    for (const [target, [label, description]] of Object.entries(targets)) {
      const keys = target === 'participation' ? ['auc', 'average_precision', 'brier', 'log_loss']
        : ['rmse', 'mae', 'mean_error', 'r2', ...(target === 'positive_spending' ? ['mape'] : [])];
      const element = card(label, description);
      element.id = 'dc-scores-' + target;
      if (target !== 'participation') {
        const note = spendingTableNote(target);
        if (note) element.append(note);
      }
      element.append(scoreTable(label + ' · held-out scores', target, measured(target, keys), value));
      grid.append(element);
    }
    const threshold = card('Classification at 0.50',
      'The expanded runner uses the same probability threshold for each classifier. This gives comparable metrics within HCES and may differ from a paper’s chosen threshold.');
    if (useFresh) {
      threshold.append(scoreTable('Purchase classification at probability ≥0.50', 'participation',
        ['precision', 'recall', 'specificity', 'accuracy', 'f1'], value));
    } else {
      threshold.append(text('p', 'The archive contains AUC and Brier scores. Precision, recall, specificity, accuracy and F1 require household-level predictions and outcomes from a new evaluation.', 'dc-selection'));
    }
    grid.append(threshold);
    const coverage = card('How to read the scores',
      useFresh ? 'A dash marks a missing or undefined metric. N/A marks an outcome absent from the model, such as purchase probabilities for direct Tweedie regression.'
      : 'The tables show metrics available from the archive. A dash marks a model without that saved score. N/A marks an outcome the model does not estimate. Gamma and log-normal share the same saved purchase probabilities.');
    if (!useFresh) coverage.append(node('a', 'Official HCES 2022–23 household data for the expanded evaluation', {
      href: 'https://microdata.gov.in/NADA/index.php/catalog/224/get-microdata', class: 'dc-study-link'
    }));
    coverage.append(table('Metric definitions', ['Metric', 'Meaning'], Object.values(metrics)));
    coverage.append(text('p', 'The buyer MAPE gives a large penalty when observed spend is close to zero. Use RMSE and MAE to interpret errors in rupees. Precision is undefined when a model identifies no buyers at the 0.50 threshold.', 'dc-source'));
    grid.append(coverage);
    const stack = text('div', null, 'dc-stack');
    panel.append(stack);
    const chart = useFresh ? decisionChart() : null;
    if (chart) stack.append(chart);
    stack.append(rationale);
    const scoresDetail = node('details', null, {class: 'extra-analysis'});
    scoresDetail.append(node('summary', 'Inspect all model scores and metric definitions'));
    if (useFresh) scoresDetail.append(expandedLeaders());
    scoresDetail.append(grid);
    stack.append(scoresDetail);
    if (useFresh) {
      const destination = new URL(location.href);
      destination.searchParams.delete('test-scores');
      destination.hash = testScores ? 'compare/validation' : 'compare/validation/test';
      const link = node('a', testScores ? 'Show verified HCES results' : 'Preview simulated test scores', {
        href: destination.href, class: 'btn dc-study-link'
      });
      link.addEventListener('click', event => {
        if (event.button || event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
        if (destination.search !== location.search) return;
        event.preventDefault();
        history.replaceState(null, '', destination.href);
        location.reload();
      });
      const preview = node('details', null, {class: 'extra-analysis dc-preview'});
      if (testScores) preview.open = true;
      preview.append(node('summary', 'Interface test with simulated data'), link);
      if (testScores) {
        const simulatedValue = (model, target, metric) => testScores.find(row =>
          row.model === model && row.target === target && row.metric === metric)?.value;
        preview.append(text('p', 'These example values exercise the table display. Use the survey results above for model selection.', 'dc-description'));
        for (const [target, [label]] of Object.entries(targets)) {
          const available = Object.keys(metrics).filter(metric => testScores.some(row => row.target === target && row.metric === metric));
          if (available.length) preview.append(scoreTable('Simulated test values · ' + label, target, available, simulatedValue));
        }
      }
      stack.append(preview);
    }
    if (useFresh && split.length) {
      const provenance = card('Held-out fold coverage');
      provenance.append(table('Training and held-out units', ['Fold', 'Training households', 'Held-out households',
        'Held-out buyers', 'Training PSUs', 'Held-out PSUs', 'Shared PSUs'],
        split.map(r => [r.fold, format(r.train_households, 0), format(r.test_households, 0),
          format(r.test_buyers, 0), format(r.train_psus, 0), format(r.test_psus, 0), format(r.overlapping_psus, 0)])));
      for (const [target, metric] of [['positive_spending', 'mae'], ['expected_spending', 'mae'], ['expected_spending', 'rmse'], ['positive_spending', 'rmse'], ['participation', 'auc'], ['participation', 'brier']]) {
        const results = folds.filter(r => r.target === target && r.metric === metric);
        const foldIds = [...new Set(results.map(r => r.fold))].sort((a,b) => a-b);
        if (!foldIds.length) continue;
        provenance.append(table(targets[target][0] + ' · ' + metrics[metric][0], ['Model', ...foldIds.map(id => 'Fold ' + id)],
          Object.entries(models).map(([key, model]) => [key === chosen ? selectedLabel : model.name,
            ...foldIds.map(id => scoreFormat(results.find(r => r.model === key && r.fold === id)?.value, metric))]), 0));
      }
      scoresDetail.append(provenance);
    }
  }

  function assay(panel) {
    const contract = card('Research evaluation checklist',
      'The model comparison uses household-level outcomes. Retail and medical studies provide alternative evaluation methods for the corresponding model stage.');
    contract.append(table('Measurement and validation by task', ['Dimension', 'Selected HCES model', 'Published comparator protocols'], [
      ['Data and features', 'HCES household characteristics, state, adjusted consumption and household composition', 'Household surveys, online clickstream or prior retail transactions'],
      ['Probability model', 'Survey-weighted logistic regression', 'Boosted trees, random forest or deep sequential models'],
      ['Amount model', 'Gamma GLM with log link among buyers', 'Tweedie, log-normal, generalized Gamma and boosted trees'],
      ['Test partition', 'Five folds holding out complete sampling units within one survey wave', 'User-disjoint temporal split, repeated holdout or out-of-time validation'],
      ['Probability evaluation', 'Held-out AUC and Brier. In-sample calibration displayed below.', 'AUC, average precision, threshold metrics, and calibration slope where reported'],
      ['Spending evaluation', 'Weighted RMSE, MAE, mean error and R² for buyers and all households. MAPE among buyers.', 'RMSE, MAE, R² or MAPE depending on target'],
      ['External validation', 'Separate survey-wave test still open', 'Reported by MPCE-Pred and the two-stage retail spending study']
    ]));
    const spec = card('Model designs side by side',
      'The selected two-part model estimates buyer reach and spending separately, so both quantities remain interpretable.');
    spec.append(table('All candidate specifications', ['Model', 'Purchase stage', 'Spending stage', 'Overall estimate', 'Evidence'],
      Object.entries(models).map(([key, model]) => [key === chosen ? selectedLabel : model.name, model.participation,
        model.amount, model.combination, modelStatus(key)]), 0));
    spec.append(table('Candidate training settings', ['Model', 'Settings'], Object.entries(models).map(([key, model]) =>
      [key === chosen ? selectedLabel : model.name, specs.get(key)?.settings || data.comparisonSettings?.[key] || '—']), 0));
    const grid = text('div', null, 'dc-grid');
    const checks = card('Reference-model diagnostics', 'Fitting and specification checks for the existing two-part model.');
    const diag = (label, key, digits) => [label, format(diagnostics.get(key), digits)];
    const converged = key => {
      const status = String(diagnostics.get(key)).toLowerCase();
      if (status === 'true') return 'Yes';
      if (status === 'false') return 'No';
      return '—';
    };
    checks.append(table('Diagnostics from the model sample', ['Check', 'Value'], [
      ['Logit converged', converged('logit_converged')],
      ['Gamma converged', converged('gamma_converged')],
      diag('In-sample participation AUC', 'in_sample_auc', 4),
      diag('Held-out participation AUC (T10)', 'cv_auc', 4),
      diag('Participation link-test z statistic', 'link_test_logit_eta2_z'),
      diag('Participation link-test z statistic with quadratic MPCE', 'link_test_logit_eta2_z_quadratic_spec'),
      diag('Gamma link-test z statistic', 'link_test_gamma_eta2_z'),
      diag('Modified Park test exponent', 'park_test_lambda'),
      diag('Modified Park test standard error', 'park_test_lambda_se'),
      diag('Variance inflation factor for log adjusted MPCE', 'VIF ln adjusted MPCE')
    ]));
    checks.append(text('p', 'The Gamma model assumes a variance exponent of 2. The Park estimate is below 2, and the participation link test still flags specification error with quadratic MPCE.', 'dc-source'));
    const coefficients = card('Core and extended two-part fits',
      'The selected Core model uses fewer inputs. The Extended fit adds internet use and the number of household members aged 15–29.');
    const terms = ['ln adjusted MPCE', 'ln household size', 'Urban', 'Female head',
      'Share of members using internet', 'Members aged 15-29'];
    const coefficient = (tableName, term, model) => format((tables[tableName] || []).find(r => r.term === term && r.model === model)?.coef, 3);
    coefficients.append(table('Coefficients on the models’ link scales',
      ['Predictor', 'Core logit · Selected', 'Extended logit', 'Core Gamma · Selected', 'Extended Gamma'],
      terms.map(term => [term, ...['T07_logit', 'T08_gamma'].flatMap(key => ['Core', 'Extended'].map(model => coefficient(key, term, model)))])));
    const termDetails = node('details', null, { class: 'dc-term-details' });
    termDetails.append(text('summary', 'Show all fitted coefficients and confidence intervals'));
    for (const [dataKey, label] of [['T07_logit', 'Purchase odds ratios'], ['T08_gamma', 'Buyer spending mean ratios']]) {
      const rows = tables[dataKey] || [];
      const names = [...new Set(rows.map(r => r.term))];
      const ratio = row => row ? format(row.exp_coef, 3) + ' (' + format(row.exp_lo, 3) + '–' + format(row.exp_hi, 3) + ')' : '—';
      termDetails.append(table(label + ' with 95% confidence intervals', ['Term', 'Core · Selected', 'Extended'],
        names.map(term => [term, ...['Core', 'Extended'].map(model => ratio(rows.find(r => r.term === term && r.model === model)))])));
    }
    coefficients.append(termDetails);
    grid.append(coefficients, checks);
    panel.append(node('div', null, { class: 'dc-stack' }));
    panel.lastChild.append(spec, contract, grid, calibration());
  }

  function calibration() {
    const rows = tables.T10b_calibration || [];
    const element = card('In-sample participation calibration', 'This chart checks the final fit on its training households. For an estimate of calibration on unseen households, open the held-out audit.');
    element.append(node('button', 'View held-out calibration', {type: 'button', class: 'btn', 'data-evidence-stage': 'calibration'}));
    if (!rows.length) {
      element.append(text('p', 'Calibration results are unavailable in this build.', 'dc-description'));
      return element;
    }

    const layout = text('div', null, 'dc-calibration');
    const graphic = text('div', null, 'dc-calibration-graphic');
    const size = 272;
    const scale = d3.scaleLinear().domain([0, 70]).range([0, size]);
    const svg = d3.select(graphic).append('svg')
      .attr('viewBox', '0 0 346 331')
      .attr('role', 'img')
      .attr('aria-label', 'In-sample calibration scatter plot. Exact values are in the accompanying table.');
    const plot = svg.append('g').attr('transform', 'translate(48, 12)');
    plot.append('g').attr('transform', 'translate(0,' + size + ')')
      .call(d3.axisBottom(scale).ticks(7).tickFormat(value => value + '%'));
    const vertical = scale.copy().range([size, 0]);
    plot.append('g').call(d3.axisLeft(vertical).ticks(7).tickFormat(value => value + '%'));
    plot.append('line').attr('x2', size).attr('y1', size).attr('class', 'dc-reference-line');
    plot.selectAll('circle').data(rows).join('circle')
      .attr('cx', row => scale(row.predicted_pct))
      .attr('cy', row => vertical(row.observed_pct))
      .attr('r', 4).attr('class', 'dc-calibration-dot')
      .append('title').text(row => 'Decile ' + row.decile + ' · predicted ' + format(row.predicted_pct) +
        '% · observed ' + format(row.observed_pct) + '%');
    svg.append('text').attr('x', 184).attr('y', 321).attr('text-anchor', 'middle').text('Predicted purchase share');
    svg.append('text').attr('transform', 'translate(11,148) rotate(-90)').attr('text-anchor', 'middle').text('Observed purchase share');
    layout.append(graphic, table('In-sample calibration, T10b', ['Decile', 'Predicted', 'Observed'],
      rows.map(row => [row.decile, format(row.predicted_pct) + '%', format(row.observed_pct) + '%'])));
    const gaps = rows.map(row => Math.abs(row.observed_pct - row.predicted_pct));
    element.append(layout, text('p', 'The dashed line marks equal observed and predicted shares. The mean absolute decile gap is '
      + format(d3.mean(gaps), 2) + ' percentage points and the largest is ' + format(d3.max(gaps), 2)
      + ' points. These are summaries of in-sample decile averages.', 'dc-source'));
    return element;
  }

  function robustness(panel) {
    const acquisition = sensitivity.find(r => /^Main:/.test(r.scenario));
    if (!acquisition) {
      panel.append(card('Sensitivity results are unavailable for this build.'));
      return;
    }
    const ordered = [acquisition, ...sensitivity.filter(r => r !== acquisition)];
    const label = r => r === acquisition ? selectedLabel + ' acquisition model' : r.scenario;
    const interval = (lo, hi) => format(lo, 3) + '–' + format(hi, 3);
    const elasticity = card('How the estimates change',
      'Compare how a 1% change in monthly per capita expenditure (MPCE) relates to purchase probability and buyer spending under each specification.');
    elasticity.append(table('Full scenario table · elasticity', ['Scenario', 'Overall', '95% CI', 'Change from selected',
      'Purchase probability', 'Spend among buyers'], ordered.map(r => {
      const delta = r.elasticity - acquisition.elasticity;
      return [label(r), format(r.elasticity, 3), interval(r.elasticity_lo, r.elasticity_hi),
        (delta > 0 ? '+' : '') + format(delta, 3), format(r.participation_elasticity, 3), format(r.intensity_elasticity, 3)];
    }), 0));
    const population = card('Who is in each fit', 'Urban ratios compare urban with rural households given the same model inputs.');
    population.append(table('Sample and urban effects', ['Scenario', 'Households', 'Buyers', 'Urban purchase odds ratio',
      'Urban buyer spending ratio'], ordered.map(r => [label(r), format(r.n, 0), format(r.buyers, 0),
        format(r.or_urban, 3), format(r.ratio_urban_buyers, 3)]), 0));
    const groups = card('Device and sector results side by side',
      'Each row is a separate two-part fit. Device rows distinguish acquisitions for each product category.');
    groups.append(table('Elasticity by device and sector', ['Fit', 'Households', 'Buyers', 'Overall', '95% CI', 'Participation', 'Buyer spending'], [
      [selectedLabel + ' · all devices', format(acquisition.n, 0), format(acquisition.buyers, 0), format(acquisition.elasticity, 3),
        interval(acquisition.elasticity_lo, acquisition.elasticity_hi), format(acquisition.participation_elasticity, 3), format(acquisition.intensity_elasticity, 3)],
      ...(tables.T09b_category_models || []).map(r => [r.model, format(r.n, 0), format(r.buyers, 0), format(r.elast_overall, 3),
        interval(r.elast_overall_lo, r.elast_overall_hi), format(r.elast_participation, 3), format(r.elast_intensity, 3)])
    ], 0));
    const stack = node('div', null, { class: 'dc-stack' });
    const quadratic = ordered.find(r => /^Quadratic/.test(r.scenario));
    if (quadratic) {
      stack.append(text('p', 'The quadratic fit gives an overall elasticity of ' + format(quadratic.elasticity, 3)
        + ', close to the selected model’s ' + format(acquisition.elasticity, 3) + '. The simpler fit uses a single consumption coefficient in each stage.',
        'dc-selection'));
    }
    const stability = card('Which checks can change the conclusion?',
      'The selected model keeps the acquisition target fixed for prediction. Sensitivity fits test assumptions about the model, outcome and sample.');
    stability.append(table('Robustness and evidence boundaries', ['Check', 'What the saved results establish', 'What a further test could establish'], [
      ['Alternative spending distributions', 'Gamma beats log-normal on held-out buyer RMSE and MAE',
        fresh.length ? 'See Validation for matched Tweedie and gradient-boosting scores' : 'How Gamma compares with Tweedie and boosting on the same folds'],
      ['Form of the consumption effect', 'Quadratic and linear specifications have similar overall elasticity', 'Whether nonlinear terms improve held-out errors'],
      ['Tail and outcome definitions', 'Winsorisation and adding repairs alter the estimated elasticity', 'Which model fits the spending tail best'],
      ['Transport across survey waves', 'Results describe the 2022–23 model sample and held-out survey clusters', 'Whether calibration and spending errors hold in 2023–24']
    ]));
    stack.append(elasticity, population, groups, stability);
    panel.append(stack);
  }

  function research(panel) {
    const evidence = data.research || {};
    if (!evidence.studies?.length) {
      panel.append(card('Published research', 'Research notes are unavailable in this build.'));
      return;
    }
    const stack = text('div', null, 'dc-stack');
    const claim = card('Original Logit + Gamma selection',
      'In the original HCES evaluation, Gamma had lower error than log-normal among buyers, and the two-part model had lower error than cell means across all households. The specification delivers purchase probability, spend among buyers and expected spend from the same household inputs.');
    const proof = [
      ['Buyers only', 'Log-normal amount model', 'cv_rmse_positive_gamma', 'cv_rmse_positive_lognormal', 'cv_mae_positive_gamma', 'cv_mae_positive_lognormal'],
      ['All households', 'State × sector × quintile means', 'cv_rmse_EA_two_part', 'cv_rmse_EA_cell_means', 'cv_mae_EA_two_part', 'cv_mae_EA_cell_means']
    ];
    const comparison = (ours, baseline, metric) => {
      const a = number(diagnostics.get(ours)), b = number(diagnostics.get(baseline));
      return [scoreFormat(a, metric), scoreFormat(b, metric),
        a !== null && b > 0 ? format(100 * (b - a) / b, 1) + '%' : '—'];
    };
    claim.append(table('Measured HCES head-to-head improvements', ['Target', 'Comparator', 'RMSE · Selected', 'Comparator RMSE', 'Reduction',
      'MAE · Selected', 'Comparator MAE', 'Reduction'], proof.map(([target, baseline, ourRmse, theirRmse, ourMae, theirMae]) =>
      [target, baseline, ...comparison(ourRmse, theirRmse, 'rmse'), ...comparison(ourMae, theirMae, 'mae')])));
    claim.append(text('p', 'No included study reports held-out scores for the same three-item HCES acquisition target on the same test households. The external scores below apply to their own datasets and evaluation protocols.', 'dc-source'));

    const survey = card('Same-item and same-wave survey references',
      'The closest descriptive workbooks count broader expenditures including repairs. Pawde uses the same survey wave to describe online purchases and payments.');
    const official = evidence.studies.find(study => study.officialTable);
    if (official) {
      survey.append(table('MoSPI expenditure per person per 30 days and household reporting share',
        ['Device', 'Wave', 'Rural ₹', 'Urban ₹', 'Rural reporting share', 'Urban reporting share'], official.officialTable));
      survey.append(node('a', 'MoSPI Table A10S, 2022–23', { href: official.url, class: 'dc-study-link' }),
        node('a', 'MoSPI Table A10S, 2023–24', { href: official.relatedUrl, class: 'dc-study-link' }));
    }
    const pawde = evidence.studies.find(study => study.project === 'mobile_participation');
    if (pawde) {
      survey.append(table('Pawde · households reporting online mobile purchase or payment', ['Wave', 'Rural', 'Urban'], [
        ['2022–23', '1.00%', '3.79%'], ['2023–24', '0.84%', '2.16%']
      ]), node('a', 'Pawde, Table 1', { href: pawde.url, class: 'dc-study-link' }));
    }
    survey.append(projectResults());
    const referenceLinks = {
      kurz: ['Kurz (2017)', 'https://pmc.ncbi.nlm.nih.gov/articles/PMC5735804/'],
      lin: ['Lin et al. (2026)', 'https://www.mdpi.com/2076-3417/16/13/6550'],
      duan: ['Duan (1983)', 'https://doi.org/10.2307/2288126']
    };
    const sourceLink = key => node('a', referenceLinks[key][0], {href: referenceLinks[key][1]});
    const origin = card('Which published methods were tested on HCES?',
      'All seven rows were fitted locally on the same HCES folds. The references document related model families or techniques. The published papers’ exact fitted models, features and training recipes were evaluated on their own datasets.');
    origin.append(table('HCES candidate and its research connection', ['HCES candidate', 'Paper or baseline', 'What was implemented on HCES'], [
      [selectedLabel, sourceLink('kurz'), 'Survey-weighted logit and Gamma-log. Same model families, with HCES covariates and survey-cluster folds.'],
      ['Logit + log-normal', sourceLink('duan'), 'Local log-normal spending equation. Duan is the source of the smearing correction used to return to rupees.'],
      ['Quadratic Logit + Gamma', 'Project sensitivity variant', 'Adds squared log consumption to test a more flexible spending relationship.'],
      ['Intercept only', 'Project baseline', 'Uses the training-fold weighted purchase rate and mean spending among buyers.'],
      ['State × sector × quintile means', 'Project baseline', 'Uses survey-weighted training-cell purchase rates and buyer spending.'],
      ['Gradient-boosted two-part model', sourceLink('lin'), 'Related hurdle design. HCES used histogram boosting with log-loss and Poisson-loss stages. Lin et al. used XGBoost and other boosted learners, including CatBoost.'],
      ['Tweedie regression', sourceLink('kurz'), 'Related direct spending model. HCES used a log link, power 1.5 and a fixed penalty.']
    ], 0));
    const expanded = expandedLeaders();
    if (expanded) {
      const pairwise = card('Where Logit + Gamma performs better',
        'Pairwise comparisons use every available matched metric. Each row counts outcomes for Logit + Gamma against one candidate. Several metrics use the same predictions, so the counts are descriptive.');
      const selectedScores = fresh.filter(r => r.model === chosen);
      const summary = Object.entries(models).filter(([key]) => key !== chosen).map(([key, model]) => {
        const gaps = selectedScores.flatMap(row => {
          const other = fresh.find(r => r.model === key && r.target === row.target && r.metric === row.metric);
          return other ? [metricLoss(row.metric, other.value) - metricLoss(row.metric, row.value)] : [];
        });
        const wins = gaps.filter(gap => gap > 1e-10).length;
        const losses = gaps.filter(gap => gap < -1e-10).length;
        return [model.name, gaps.length, wins, gaps.length - wins - losses, losses];
      });
      pairwise.append(table('Logit + Gamma versus each candidate', ['Candidate', 'Matched metrics', 'Logit + Gamma wins', 'Ties', 'Candidate wins'], summary));
      pairwise.append(text('p', 'The strongest case for Logit + Gamma is buyer-only MAE and MAPE. Gradient boosting leads on overall spending RMSE and purchase AUC.', 'dc-source'));
      stack.append(pairwise, expanded);
    }
    stack.append(origin);
    stack.append(claim, survey);
    panel.append(stack);
  }

  function projectResults() {
    const rows = [];
    for (const [key, label] of [['mobile', 'Mobile handset'], ['computer', 'Computer / tablet'], ['audio', 'Personal audio']]) {
      const estimates = ['Rural', 'Urban'].map(group => (tables.T04_categories || []).find(r => r.group === group && r.category === key));
      rows.push([label, ...estimates.flatMap(r => [format(r?.participation_pct) + '%', '₹' + format(r?.mean_A_buyers, 0)])]);
    }
    return table('This project · household acquisition over 365 days',
      ['Device', 'Rural purchase share', 'Rural spend per buyer', 'Urban purchase share', 'Urban spend per buyer'], rows);
  }

  window.buildDigitalComparison = panel => {
    const sections = [
      ['validation', 'Validation', validation],
      ['diagnostics', 'Models & diagnostics', assay],
      ['sensitivity', 'Sensitivity', robustness],
      ['research', 'Published research', research]
    ];
    panel.classList.add('digital-comparison');
    window.dashboardFindings.render(panel, 'compare');
    panel.append(text('p', testScores ? 'Survey results are shown throughout. The optional interface test in Validation contains simulated example scores.' :
      'Scenario model · Logit + Gamma', 'dc-selection dc-pinned'));
    const tabs = node('div', null, { class: 'dc-tabs', role: 'tablist', 'aria-label': 'Model comparison views' });
    const states = sections.map(([key, label, build]) => {
      const tab = node('button', label, { type: 'button', role: 'tab', id: 'dc-tab-' + key, 'aria-controls': 'dc-panel-' + key });
      const section = node('section', null, {
        class: 'dc-view', role: 'tabpanel', id: 'dc-panel-' + key, 'aria-labelledby': tab.id, tabindex: '0'
      });
      tabs.append(tab);
      return { tab, section, build, loaded: false };
    });
    panel.append(tabs, ...states.map(state => state.section));

    function activate(index, focus) {
      states.forEach((state, i) => {
        const on = i === index;
        state.tab.setAttribute('aria-selected', String(on));
        state.tab.tabIndex = on ? 0 : -1;
        state.section.hidden = !on;
      });
      const state = states[index];
      if (!state.loaded) {
        state.build(state.section);
        state.loaded = true;
      }
      if (focus) state.tab.focus();
      if (index !== 0 || testScores || location.hash.startsWith('#compare/')) {
        try { history.replaceState(null, '', '#compare/' + sections[index][0] + (testScores ? '/test' : '')); } catch (e) { /* local file */ }
      }
    }

    states.forEach(({ tab }, index) => {
      tab.addEventListener('click', () => activate(index, false));
      tab.addEventListener('keydown', event => {
        const indices = {
          ArrowRight: (index + 1) % states.length,
          ArrowLeft: (index + states.length - 1) % states.length,
          Home: 0,
          End: states.length - 1
        };
        if (Object.hasOwn(indices, event.key)) {
          event.preventDefault();
          activate(indices[event.key], true);
        }
      });
    });
    activate(0, false);
  };
})();
