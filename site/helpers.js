// Small helpers used by page.js
const $ = id => document.getElementById(id);
const css = name => getComputedStyle(document.documentElement).getPropertyValue(name).trim();
const fmt = (x, d = 0) => x.toLocaleString('en', { minimumFractionDigits: d, maximumFractionDigits: d });
Chart.defaults.font.family = '"Trebuchet MS", Verdana, sans-serif';
Chart.defaults.font.size = 13;
Chart.defaults.color = css('--ink');
Chart.defaults.maintainAspectRatio = false;
if (matchMedia('(prefers-reduced-motion: reduce)').matches) Chart.defaults.animation = false;

// Fill a table. numbers = which columns to align right.
function fill(id, head, rows, numbers = []) {
  const table = $(id);
  table.replaceChildren();
  [head, ...rows].forEach((row, r) => {
    const tr = table.insertRow();
    row.forEach((value, c) => {
      const cell = document.createElement(r ? 'td' : 'th');
      if (value instanceof Node) cell.append(value); else cell.textContent = value;
      if (numbers.includes(c)) cell.className = 'n';
      tr.append(cell);
    });
  });
}
function axis(title, more = {}) { return { title: { display: true, text: title }, beginAtZero: true, ...more }; }
