'use strict';
document.documentElement.classList.add('js');
const catalogue = document.querySelector('[data-catalogue]');
if (catalogue) {
  const search = document.querySelector('#paper-search');
  const year = document.querySelector('#filter-year');
  const type = document.querySelector('#filter-type');
  const topic = document.querySelector('#filter-topic');
  const rows = [...catalogue.querySelectorAll('[data-paper]')];
  const counter = document.querySelector('#result-count');
  const empty = document.querySelector('#empty-results');
  const params = new URLSearchParams(location.search);
  for (const [key, input] of [['q', search], ['year', year], ['type', type], ['topic', topic]]) {
    if (params.has(key)) input.value = params.get(key);
  }
  function filter(updateUrl = true) {
    const terms = search.value.toLowerCase().trim().split(/\s+/).filter(Boolean);
    let visible = 0;
    for (const row of rows) {
      const matches = terms.every(term => row.dataset.search.includes(term)) &&
        (!year.value || row.dataset.year === year.value) &&
        (!type.value || row.dataset.type === type.value) &&
        (!topic.value || row.dataset.topics.split(' ').includes(topic.value));
      row.hidden = !matches;
      visible += Number(matches);
    }
    counter.textContent = `${visible} of ${rows.length} publications`;
    empty.hidden = visible > 0;
    if (updateUrl) {
      const next = new URLSearchParams();
      for (const [key, input] of [['q', search], ['year', year], ['type', type], ['topic', topic]]) {
        if (input.value) next.set(key, input.value);
      }
      history.replaceState(null, '', location.pathname + (next.size ? '?' + next.toString() : ''));
    }
  }
  search.addEventListener('input', () => filter());
  for (const input of [year, type, topic]) input.addEventListener('change', () => filter());
  document.querySelector('#reset-filters').addEventListener('click', () => {
    for (const input of [search, year, type, topic]) input.value = '';
    filter(); search.focus();
  });
  window.addEventListener('pageshow', () => filter(false));
  filter(false);
}
for (const button of document.querySelectorAll('[data-copy]')) {
  button.addEventListener('click', async () => {
    const target = document.getElementById(button.dataset.copy);
    const feedback = document.getElementById(button.dataset.feedback);
    try {
      await navigator.clipboard.writeText(target.textContent.trim());
      feedback.textContent = 'Citation copied.';
      button.textContent = 'Copied';
      setTimeout(() => { button.textContent = 'Copy citation'; feedback.textContent = ''; }, 2500);
    } catch {
      const range = document.createRange(); range.selectNodeContents(target);
      const selection = window.getSelection(); selection.removeAllRanges(); selection.addRange(range);
      feedback.textContent = 'Citation selected. Use your browser’s copy command.';
    }
  });
}
