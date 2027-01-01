const [readings, failures, rate] = DATA.overall, m = DATA.metrics, forest = m.models[m.best_model];
$('intro').textContent = `${fmt(failures)} of ${fmt(readings)} machine readings in this dataset are failures (${fmt(rate, 2)}%). This project tries to ` +
  'find them early and decide which ones a technician should check.';

Object.keys(DATA.views).forEach(name => $('view').add(new Option(name)));
const rateChart = new Chart($('rate-chart'), {
  type: 'bar',
  data: { labels: [], datasets: [{ label: 'Failure rate (%)', data: [], backgroundColor: css('--main') }] },
  options: { scales: { x: { title: { display: true, text: '' } }, y: axis('Failure rate (%)') }, plugins: { legend: { display: false },
    tooltip: { callbacks: { afterLabel: c => { const r = DATA.views[$('view').value][c.dataIndex]; return `${r[2]} of ${fmt(r[1])} readings`; } } } } }
});
function showRates() {
  const name = $('view').value, rows = DATA.views[name], numbers = typeof rows[0][0] === 'number';
  const step = numbers ? rows[1][0] - rows[0][0] : 0;
  rateChart.data.labels = rows.map(r => numbers ? (step === 1 ? `${r[0]} to ${r[0] + 1}` : `${r[0]}-${r[0] + step - 1}`) : r[0]);
  rateChart.data.datasets[0].data = rows.map(r => r[3]);
  rateChart.data.datasets[0].backgroundColor = rows.map(r => r[1] < 50 ? '#b9c6cc' : css('--main'));
  rateChart.options.scales.x.title.text = name;
  rateChart.update();
  const small = rows.filter(r => r[1] < 50).length;
  $('rate-note').textContent = 'This shows what goes together with failure, not what causes it.' +
    (small ? ' Grey bars have fewer than 50 readings, so they are not reliable.' : '');
}
$('view').addEventListener('input', showRates);
showRates();

const alarmChart = new Chart($('alarm-chart'), {
  type: 'bar',
  data: { labels: ['Failures found', 'Failures missed', 'False alarms'], datasets: [{ data: [], backgroundColor: [css('--main'), '#8fa3ad', css('--second')] }] },
  options: { indexAxis: 'y', plugins: { legend: { display: false } }, scales: { x: axis('Machines') } }
});
function count(cut) {
  let found = 0, missed = 0, wrong = 0;
  DATA.test.forEach(([risk, failed]) => { if (risk >= cut) failed ? found++ : wrong++; else if (failed) missed++; });
  return [found, missed, wrong];
}
function showAlarm(cut) {
  const [found, missed, wrong] = count(cut);
  $('cut-v').textContent = fmt(100 * cut) + '%';
  $('alarm').textContent = `${found} of ${found + missed} failures found, with ${wrong} false alarm${wrong === 1 ? '' : 's'}.`;
  alarmChart.data.datasets[0].data = [found, missed, wrong];
  alarmChart.options.scales.x.suggestedMax = 80;
  alarmChart.update();
}
$('cut').value = Math.round(100 * forest.threshold);
$('cut').addEventListener('input', () => showAlarm($('cut').value / 100));
showAlarm(forest.threshold);
$('alarm-note').textContent = `Tested on ${fmt(m.test_rows)} readings the model had not seen. It starts at the level chosen during training ` +
  `(${fmt(100 * forest.threshold)}%), not at the one that looks best here.`;

fill('models', ['Model', 'Precision', 'Recall', 'F1', 'PR-AUC'],
  [...Object.entries(m.models).map(([name, s]) => [name, fmt(s.precision, 3), fmt(s.recall, 3), fmt(s.f1, 3), fmt(s.pr_auc, 3)]),
    ['Guessing', '', '', '', fmt(m.pr_auc_of_guessing, 3)]], [1, 2, 3, 4]);

const names = { 'Optimized': 'Planned with PuLP', 'FCFS, alerts only': 'FCFS, only machines with an alarm', 'FCFS, all': 'FCFS, all machines' };
fill('plans', ['Plan', 'Machines checked', 'Average cost'],
  [...DATA.plans].sort((a, b) => a[2] - b[2]).map(([n, k, c]) => [names[n] || n, fmt(k, 1), fmt(c)]), [1, 2]);
const costOf = n => DATA.plans.find(p => p[0] === n)[2];
$('plan-note').textContent = `The planned schedule was ${fmt(100 * (1 - costOf('Optimized') / costOf('FCFS, alerts only')))}% cheaper on average than checking only ` +
  `the alarms, but it was cheaper in just ${DATA.optimized_wins} of ${DATA.groups} groups. Most of the saving comes from the prediction.`;
