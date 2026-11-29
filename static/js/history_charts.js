/* history_charts.js: the 'Historical data & climate analysis' tab.
 *
 * Loads GET /api/history the first time the tab opens (it is open on page load),
 * then fills the year buttons, insights, summary cards, year detail and table,
 * and draws the seven charts. Python (simulator/history.py) computes every
 * number, colour class and sentence; this file only shows them.
 *
 * Clicking a year button or a bar in a year chart reloads that year.
 * The climate <select> reloads only the scatter (GET /api/history/scatter).
 */
'use strict';

const History = (() => {
  let D = null;                  // last /api/history response
  let year = 2025;
  let loading = false;

  const visible = () => $('#hist').style.display != 'none';
  const dot = c => `<i class="hdot" style="background:var(${c})"></i>`;
  const esc = s => String(s).replace(/[&<>"]/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'}[c]));

  async function load(y) {
    if (loading) return;
    loading = true;
    try {
      D = await API.history(y, $('#hxs').value);
      year = D.year;
      render();
    } catch (e) {
      /* shown by api.js */
    } finally {
      loading = false;
    }
  }

  /* ------------------------------------------------------------ text parts */
  function render() {
    $('#hy').innerHTML = D.years.map(r =>
      `<button data-y="${r.year}" class="${r.year == year ? 'on' : ''}" aria-pressed="${r.year == year}">${r.year}${r.has_data ? '' : ' (no data)'}</button>`).join('');
    $('#hi').innerHTML = D.insights.map(s => '<li>' + s + '</li>').join('');   // Python sends <b> tags
    $('#hk').innerHTML = D.kpis.map(k => `<div class="dc" style="cursor:default;border-left:8px solid var(${k.color})">
      <div class="sh"><b>${k.icon} ${esc(k.title)}</b></div><div class="big" style="color:var(${k.color})">${esc(k.value)}</div>
      <div class="sm mu">${esc(k.sub)}</div></div>`).join('');
    renderDetail(D.detail);
    renderTable(D.table);
    draw();
  }

  function renderDetail(d) {
    const v = $('#hv');
    v.className = 'card vd ' + (d.cls || '');
    if (!d.has_data) {
      v.innerHTML = `<div class="vt">${d.title}</div><p class="sm" style="margin:4px 0 0">${esc(d.message)}</p>`;
      return;
    }
    const p = d.palay, r = d.rain, t = d.temp, c = d.cyclones;
    v.innerHTML = `<div class="vt">${esc(d.title)}</div><p class="sm mu" style="margin:2px 0 0">${esc(d.subtitle)}</p><div class="hk">
      <div><span class="mu sm">Total palay</span><br><b>${p.value}</b><br>${dot(p.color)}${p.label}${p.vs_prev ? ' · ' + p.vs_prev : ''}<br><span class="sm mu">${p.sub}</span></div>
      <div><span class="mu sm">Annual rainfall</span><br><b>${r.value}</b><br>${dot(r.color)}${r.label} · ${r.vs_avg}<br><span class="sm mu">${r.sub}</span></div>
      <div><span class="mu sm">Mean temperature</span><br><b>${t.value}</b><br>${dot(t.color)}${t.label} · ${t.vs_avg}<br><span class="sm mu">${t.sub}</span></div>
      <div><span class="mu sm">Tropical cyclones</span><br><b>${c.value}</b><br>${dot(c.color)}${c.label} · ${dot(c.wind_color)}${c.wind_label}<br><span class="sm mu">${esc(c.sub)}</span></div></div>`;
  }

  function renderTable(t) {
    const cell = x => x.shade == null ? `<td>${x.text}</td>`
      : `<td style="background:color-mix(in srgb,var(${x.color}) ${x.shade}%,transparent)">${x.text}</td>`;
    $('#ht').innerHTML = '<tr>' + t.columns.map((c, i) => `<th${i == t.columns.length - 1 ? ' style="text-align:left"' : ''}>${c}</th>`).join('') + '</tr>' +
      t.rows.map(r => `<tr style="font-weight:${r.selected ? 700 : 400}"><td>${r.year}</td>${cell(r.palay)}` +
        `<td${r.vs_prev.color ? ` style="color:var(${r.vs_prev.color})"` : ''}>${r.vs_prev.text}</td>` +
        `${cell(r.months)}${cell(r.rain)}${cell(r.temp)}${cell(r.cyclones)}${cell(r.wind)}<td class="nm">${esc(r.names)}</td></tr>`).join('');
  }

  /* ------------------------------------------------------------ year charts */
  /* o: {bars:[{v, colors}], lines:[{v, c, rt, lab, dp}], avg, zero, dp, rt, leg} — v are arrays by year (null = no data). */
  function yearChart(id, o) {
    const c = $(id), {g, w, h} = setupCanvas(c), C = D.charts, years = C.years, N = years.length;
    const has = years.map((_, i) => C.palay.values[i] != null);
    const L = 52, Rr = o.rt ? 46 : 12, T = 28, B = 26, pw = w - L - Rr, ph = h - T - B, mu = css('--mu');
    const X = i => L + (i + 0.5) / N * pw, bw = Math.min(56, pw / N * 0.6);
    c._h = {L, pw, N};

    const barTotal = i => (o.bars || []).reduce((s, b) => s + b.v[i], 0), vs = [];
    years.forEach((_, i) => {
      if (!has[i]) return;
      if (o.bars) vs.push(barTotal(i));
      (o.lines || []).filter(l => !l.rt).forEach(l => vs.push(l.v[i]));
    });
    if (o.avg != null) vs.push(o.avg);
    let lo = Math.min(...vs), hi = Math.max(...vs);
    if (o.zero) { lo = 0; hi *= 1.16; } else { const p = (hi - lo) * 0.2 || 0.5; lo -= p; hi += p; }
    const Y = v => T + ph - (v - lo) / (hi - lo) * ph;
    const rl = (o.lines || []).find(l => l.rt);
    const rh = rl ? Math.max(...rl.v.filter((x, i) => has[i] && x != null)) * 1.16 : 1, YR = v => T + ph - v / rh * ph;

    g.lineWidth = 1; g.textAlign = 'right';
    for (let i = 0; i <= 4; i++) {
      const v = lo + (hi - lo) * i / 4;
      g.strokeStyle = css('--bd'); g.beginPath(); g.moveTo(L, Y(v)); g.lineTo(L + pw, Y(v)); g.stroke();
      g.fillStyle = mu; g.fillText(fmt(v, o.dp), L - 5, Y(v) + 4);
    }
    if (rl) {
      g.textAlign = 'left'; g.fillStyle = css(rl.c);
      for (let i = 0; i <= 4; i++) g.fillText(fmt(rh * i / 4, 0), L + pw + 5, YR(rh * i / 4) + 4);
    }

    const sel = years.indexOf(year);                                          // selected year highlight
    if (sel >= 0) { g.fillStyle = css('--bd'); g.globalAlpha = 0.45; g.fillRect(X(sel) - pw / N / 2, T, pw / N, ph); g.globalAlpha = 1; }

    years.forEach((_, i) => {
      if (!has[i]) { g.fillStyle = mu; g.textAlign = 'center'; g.fillText('no data', X(i), T + ph - 8); return; }
      let acc = 0;
      (o.bars || []).forEach(b => {
        const v = b.v[i];
        g.fillStyle = css(b.colors ? b.colors[i] : b.c); g.globalAlpha = 0.85;
        g.fillRect(X(i) - bw / 2, Y(acc + v), bw, Y(acc) - Y(acc + v)); g.globalAlpha = 1;
        acc += v;
      });
      if (o.bars) { g.fillStyle = css('--tx'); g.textAlign = 'center'; g.fillText(fmt(barTotal(i), o.dp), X(i), Y(barTotal(i)) - 5); }
    });

    if (o.avg != null) {
      g.setLineDash([5, 4]); g.strokeStyle = css('--tx'); g.lineWidth = 1.5;
      g.beginPath(); g.moveTo(L, Y(o.avg)); g.lineTo(L + pw, Y(o.avg)); g.stroke(); g.setLineDash([]);
    }

    (o.lines || []).forEach(l => {
      const f = l.rt ? YR : Y, pts = years.map((_, i) => i).filter(i => has[i] && l.v[i] != null);
      g.strokeStyle = css(l.c); g.fillStyle = css(l.c); g.lineWidth = 2.5;
      g.beginPath(); pts.forEach((i, k) => g[k ? 'lineTo' : 'moveTo'](X(i), f(l.v[i]))); g.stroke();
      pts.forEach(i => {
        const x = X(i), y = f(l.v[i]);
        g.beginPath(); g.arc(x, y, years[i] == year ? 6 : 4, 0, 7); g.fill();
        if (l.lab) { g.textAlign = 'center'; g.fillText(fmt(l.v[i], l.dp), x, y - 9); }
      });
    });

    g.textAlign = 'center';
    years.forEach((y, i) => {
      g.font = (y == year ? 'bold ' : '') + '12px system-ui,sans-serif';
      g.fillStyle = y == year ? css('--tx') : mu;
      g.fillText(y, X(i), h - 8);
    });
    g.font = '12px system-ui,sans-serif';

    let x = L; g.textAlign = 'left';
    o.leg.forEach(q => {
      g.fillStyle = css(q[1]); g.fillText('■', x, 14);
      g.fillStyle = mu; g.fillText(q[0], x + 13, 14);
      x += g.measureText(q[0]).width + 30;
    });
    if (o.avg != null) { g.fillStyle = mu; g.fillText('- - average ' + fmt(o.avg, o.dp), x, 14); }
  }

  /* ------------------------------------------------------------ scatter */
  function scatter() {
    const S = D.scatter, c = $('#hc5'), {g, w, h} = setupCanvas(c);
    const L = 60, Rr = 16, T = 28, B = 30, pw = w - L - Rr, ph = h - T - B, mu = css('--mu'), dp = S.dp;
    const xs = S.x, ys = S.y, f = S.fit;
    const px = (Math.max(...xs) - Math.min(...xs)) * 0.12 || 1, x0 = Math.min(...xs) - px, x1 = Math.max(...xs) + px;
    const py = (Math.max(...ys) - Math.min(...ys)) * 0.12, y0 = Math.min(...ys) - py, y1 = Math.max(...ys) + py;
    const X = v => L + (v - x0) / (x1 - x0) * pw, Y = v => T + ph - (v - y0) / (y1 - y0) * ph;

    g.lineWidth = 1; g.strokeStyle = css('--bd'); g.fillStyle = mu;
    for (let i = 0; i <= 4; i++) {
      const yv = y0 + (y1 - y0) * i / 4, xv = x0 + (x1 - x0) * i / 4;
      g.beginPath(); g.moveTo(L, Y(yv)); g.lineTo(L + pw, Y(yv)); g.stroke();
      g.textAlign = 'right'; g.fillText(fmt(yv), L - 5, Y(yv) + 4);
      g.textAlign = 'center'; g.fillText(fmt(xv, dp), X(xv), h - 12);
    }
    g.strokeStyle = css('--tx'); g.setLineDash([6, 4]); g.lineWidth = 2;
    g.beginPath(); g.moveTo(X(x0), Y(f.b0 + f.b1 * x0)); g.lineTo(X(x1), Y(f.b0 + f.b1 * x1)); g.stroke(); g.setLineDash([]);

    S.years.forEach((yr, i) => {
      const x = X(xs[i]), y = Y(ys[i]);
      g.fillStyle = css(S.colors[i]); g.beginPath(); g.arc(x, y, yr == year ? 9 : 6, 0, 7); g.fill();
      if (yr == year) { g.strokeStyle = css('--tx'); g.lineWidth = 2; g.stroke(); }
      g.fillStyle = css('--tx'); g.textAlign = 'center'; g.fillText(yr, x, y - 12);
    });
    g.textAlign = 'left'; g.fillStyle = mu; g.fillText(S.label, L, 14);
  }

  /* ------------------------------------------------------------ correlations */
  function correlations() {
    const {g, w, h} = setupCanvas($('#hc6')), rows = D.correlations;
    const L = 130, Rr = 100, T = 44, pw = w - L - Rr, rh = (h - T - 6) / rows.length, mu = css('--mu');
    const zx = L + pw / 2, X = r => zx + r * pw / 2;
    g.fillStyle = mu; g.textAlign = 'left'; g.fillText('◄ opposite direction', L, 14);
    g.textAlign = 'right'; g.fillText('same direction ►', L + pw, 14);
    g.strokeStyle = css('--bd'); g.lineWidth = 1;
    [-1, -0.5, 0, 0.5, 1].forEach(t => {
      g.beginPath(); g.moveTo(X(t), T - 4); g.lineTo(X(t), h - 6); g.stroke();
      g.fillStyle = mu; g.textAlign = 'center'; g.fillText(t > 0 ? '+' + t : t < 0 ? '−' + (-t) : '0', X(t), T - 10);
    });
    rows.forEach((r, i) => {
      const y = T + i * rh + rh * 0.18, bh = rh * 0.64;
      g.fillStyle = css(r.color); g.globalAlpha = 0.85;
      g.fillRect(Math.min(zx, X(r.r)), y, Math.abs(X(r.r) - zx), bh); g.globalAlpha = 1;
      g.fillStyle = css('--tx'); g.textAlign = 'right'; g.fillText(r.name, L - 8, y + bh / 2 + 4);
      g.textAlign = 'left'; g.fillText(r.label, L + pw + 8, y + bh / 2 - 3);
      g.fillStyle = mu; g.fillText(r.p_label, L + pw + 8, y + bh / 2 + 12);
    });
  }

  /* ------------------------------------------------------------ all charts */
  function draw() {
    if (!D || !visible()) return;
    const C = D.charts;
    yearChart('#hc1', {bars: [{v: C.palay.values, colors: C.palay.colors}], zero: 1, dp: 0, avg: C.palay.average, leg: C.palay.legend});
    yearChart('#hc2', {bars: [{v: C.rain.values, colors: C.rain.colors}], zero: 1, dp: 0, avg: C.rain.average, leg: C.rain.legend});
    yearChart('#hc3', {lines: [{v: C.temp.values, c: '--dn', lab: 1, dp: 2}], dp: 2, avg: C.temp.average, leg: C.temp.legend});
    yearChart('#hc4', {bars: [{v: C.cyclones.values, colors: C.cyclones.colors}],
      lines: [{v: C.cyclones.wind, c: '--tx', rt: 1, lab: 1, dp: 0}], zero: 1, dp: 0, rt: 1, leg: C.cyclones.legend});
    yearChart('#hc7', {lines: [{v: C.index.palay, c: '--up', lab: 1, dp: 0}, {v: C.index.rain, c: '--ln', lab: 1, dp: 0},
      {v: C.index.temp, c: '--dn', lab: 1, dp: 0}], dp: 0, avg: 100, leg: C.index.legend});
    scatter();
    correlations();
  }

  /* ------------------------------------------------------------ events */
  document.addEventListener('DOMContentLoaded', () => {
    $('#hy').addEventListener('click', e => {
      const b = e.target.closest('button');
      if (b) load(+b.dataset.y);
    });
    ['#hc1', '#hc2', '#hc3', '#hc4', '#hc7'].forEach(id => $(id).addEventListener('click', e => {
      const o = e.currentTarget._h;
      if (!o || !D) return;
      const i = Math.floor((e.offsetX - o.L) / (o.pw / o.N));
      if (i >= 0 && i < o.N) load(D.charts.years[i]);
    }));
    $('#hxs').addEventListener('change', async e => {
      if (!D) return;
      try {
        D.scatter = await API.scatter(e.target.value);
        scatter();
      } catch (err) { /* shown by api.js */ }
    });
  });
  document.addEventListener('cn:tab', e => {
    if (e.detail.tab != 'hist') return;
    if (D) draw(); else load(year);
  });
  addEventListener('resize', () => { if (visible()) draw(); });

  return {load, draw, get year() { return year; }};
})();
