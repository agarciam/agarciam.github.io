'use strict';
const search = document.querySelector('#search');
const cards = [...document.querySelectorAll('.card')];
const normalize = value => value.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase();
search.addEventListener('input', () => {
  const terms = normalize(search.value).trim().split(/\s+/).filter(Boolean);
  let count = 0;
  cards.forEach(card => {
    card.hidden = !terms.every(term => normalize(card.dataset.search).includes(term));
    if (!card.hidden) count++;
  });
  document.querySelectorAll('main section').forEach(section => {
    section.hidden = ![...section.querySelectorAll('.card')].some(card => !card.hidden);
  });
  document.querySelector('#result-count').textContent = `${count} projects and resources`;
  document.querySelector('#empty').hidden = count !== 0;
});
