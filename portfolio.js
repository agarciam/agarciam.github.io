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
    const visible = [...section.querySelectorAll('.card')].filter(card => !card.hidden);
    section.hidden = visible.length === 0;
    section.querySelectorAll('.card').forEach(card => card.classList.remove('span-row'));
    if (visible.length % 2) visible[visible.length - 1].classList.add('span-row');
  });
  document.querySelector('#result-count').textContent = `${count} projects and resources`;
  document.querySelector('#empty').hidden = count !== 0;
});
