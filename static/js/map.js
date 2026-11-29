/* map.js: the schematic province map (#map) and the driver chips (#chips).
 *
 * Python (simulator/model.py → map_tiles()) sends, for each of the twelve
 * municipalities: SVG polygon points, % change, fill colour, label and tooltip.
 * This file builds the SVG once and recolours it on every result.
 *
 *   MapView.update(result)   recolour the map and highlight the selected driver chip
 * Clicking a chip calls App.select(i); the first chip (4) is "All inputs combined".
 */
'use strict';

const MapView = (() => {
  let built = false;

  /* Label nudges for the three municipalities whose centre falls awkwardly (same as the original). */
  const ADJUST = {LAB: [-5, 35], SE: [0, 15], DAE: [10, -5]};

  function centre(points) {
    const p = points.split(' ').map(s => s.split(',').map(Number));
    return [p.reduce((s, q) => s + q[0], 0) / p.length, p.reduce((s, q) => s + q[1], 0) / p.length];
  }

  function build(tiles) {
    const svg = $('#map');
    const polys = tiles.map(t => `<polygon class="tile" id="t_${t.code}" points="${t.points}"><title></title></polygon>`).join('');
    const labels = tiles.map(t => {
      const [cx, cy] = centre(t.points), [ax, ay] = ADJUST[t.code] || [0, 0];
      return `<text class="tl" x="${cx + ax}" y="${cy + ay - 2}">${t.name}</text>` +
             `<text class="tl" id="m_${t.code}" x="${cx + ax}" y="${cy + ay + 10}"></text>`;
    }).join('');
    svg.innerHTML = polys + labels;
    built = true;
  }

  function buildChips() {
    const box = $('#chips');
    if (!box || box.childElementCount || typeof App === 'undefined' || !App.drivers.length) return;
    box.innerHTML = '<button data-i="4" aria-pressed="false">🌐 All inputs combined</button>' +
      App.drivers.map((v, i) => `<button data-i="${i}" aria-pressed="false">${v.icon} ${v.name}</button>`).join('');
    box.addEventListener('click', e => {
      const b = e.target.closest('button');
      if (b) App.select(+b.dataset.i);
    });
  }

  function update(result) {
    if (!result || !result.map) return;
    if (!built) build(result.map);
    buildChips();
    result.map.forEach(t => {
      const poly = $('#t_' + t.code);
      if (!poly) return;
      poly.style.fill = t.fill;
      poly.querySelector('title').textContent = t.title;
      $('#m_' + t.code).textContent = t.label;
    });
    document.querySelectorAll('#chips button').forEach(b => {
      const on = +b.dataset.i == result.selected;
      b.classList.toggle('on', on);
      b.setAttribute('aria-pressed', on);
    });
  }

  return {update};
})();