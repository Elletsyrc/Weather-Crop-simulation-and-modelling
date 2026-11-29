/* charts.js: the three canvas charts of the climate simulator tab.
 *
 *   #ch   10,000 simulated years (histogram of the selected driver vs the baseline)
 *   #cs   cause and effect: calculated palay against each climate input (four panels)
 *   #ey   expected yield vs resulted yield, one group per driver + "All inputs combined"
 *
 * Python sends every number (POST /api/simulate and GET /api/simulate/models);
 * this file only draws them. The histogram and the selected point glide to
 * their new position (eased animation), like the original page.
 *
 *   Charts.update(result, models, {snap})   new result; snap = jump instead of glide
 *   Charts.redraw()                          redraw at the current size
 * Clicking a cause-and-effect panel or a bar group calls App.select(i).
 */
'use strict';

const Charts = (() => {
  let R = null, M = null;                 // last result and models from Python
  let hb = [], ht = [], bb = [];          // histogram: shown, target, baseline
  let cur = {xs: 0, mu: 0, p5: 0, p95: 0, ym: 1}, tg = {...cur};
  let raf = 0;

  const colour = cls => css({increase: '--up', stay: '--st', decrease: '--dn'}[cls] || '--st');

  /* ------------------------------------------------------------ update loop */
  function update(result, models, opts = {}) {
    R = result;
    M = models || M;
    const sel = R.selected == 4 ? R.combined : R.results[R.selected], H = R.histogram;
    ht = H.current.slice();
    bb = H.baseline.slice();
    tg = {xs: sel.xs, mu: sel.mu, p5: sel.p5, p95: sel.p95, ym: Math.max(...ht, ...bb) * 1.18};
    if (opts.snap || hb.length != ht.length) {
      hb = ht.slice();
      cur = {...tg};
    }
    drawEY();
    kick();
  }

  function tick() {
    let mv = 0;
    for (let i = 0; i < hb.length; i++) {
      const d = ht[i] - hb[i];
      hb[i] += d * 0.3;
      mv = Math.max(mv, Math.abs(d));
    }
    for (const k in tg) {
      const d = tg[k] - cur[k];
      cur[k] += d * 0.3;
      mv = Math.max(mv, Math.abs(d) / Math.max(1, Math.abs(tg[k])));
    }
    drawH();
    drawS();
    raf = mv > 1e-4 ? requestAnimationFrame(tick) : 0;
  }
  const kick = () => { if (!raf) raf = requestAnimationFrame(tick); };

  function redraw() {
    if (!R) return;
    drawH();
    drawS();
    drawEY();
  }

  /* ------------------------------------------------------------ histogram */
  function drawH() {
    const c = $('#ch');
    if (!R || !c || !c.clientWidth) return;
    const H = R.histogram, NB = H.bins, B0 = H.start, BW = H.width, Ystar = R.y_star;
    const {g, w, h} = setupCanvas(c), L = 12, Rr = 10, T = 26, B = 28, pw = w - L - Rr, ph = h - T - B;
    const X = v => L + (v - B0) / (NB * BW) * pw, Yv = v => T + ph - v / cur.ym * ph, tx = css('--tx'), mu = css('--mu');

    for (let i = 0; i < NB; i++) {
      const x0 = X(B0 + i * BW), bw = pw / NB - 1, mid = B0 + (i + 0.5) * BW;
      g.globalAlpha = 0.65;
      g.fillStyle = mid < Ystar ? css('--dn') : css('--ac');
      g.fillRect(x0, Yv(hb[i]), bw, T + ph - Yv(hb[i]));
    }
    g.globalAlpha = 1;
    g.strokeStyle = mu; g.lineWidth = 1.5; g.beginPath();           // baseline outline
    for (let i = 0; i < NB; i++) {
      const x0 = X(B0 + i * BW), y = Yv(bb[i]);
      i ? g.lineTo(x0, y) : g.moveTo(x0, y);
      g.lineTo(x0 + pw / NB, y);
    }
    g.stroke();

    g.fillStyle = mu; g.textAlign = 'center';
    for (let v = 60000; v <= 160000; v += 20000) g.fillText(v / 1000 + 'k', X(v), h - 12);
    g.fillText('Annual palay (MT)', L + pw / 2, h - 1);

    g.setLineDash([5, 4]); g.strokeStyle = css('--dn'); g.lineWidth = 2;               // low-year line
    g.beginPath(); g.moveTo(X(Ystar), T - 4); g.lineTo(X(Ystar), T + ph); g.stroke(); g.setLineDash([]);
    g.fillStyle = css('--dn'); g.textAlign = 'right';
    g.fillText('Y* low-year line ' + fmt(r100(Ystar)), X(Ystar) - 4, T + 4);

    // mean line and 90% range, kept on the chart even when an extreme storm pushes them off scale
    const xLo = L, xHi = L + pw, cx = v => Math.min(xHi, Math.max(xLo, X(v)));
    const off = cur.mu < B0 ? ' ◄ off scale' : cur.mu > B0 + NB * BW ? ' off scale ►' : '';
    g.strokeStyle = tx; g.lineWidth = 2; g.beginPath();
    g.moveTo(cx(cur.mu), T + 8); g.lineTo(cx(cur.mu), T + ph); g.stroke();
    g.fillStyle = tx; g.textAlign = cx(cur.mu) > xHi - 120 ? 'right' : 'left';
    g.fillText('mean ' + fmt(r100(cur.mu)) + off, cx(cur.mu) + (g.textAlign == 'right' ? -4 : 4), T + 16);
    g.lineWidth = 5; g.beginPath(); g.moveTo(cx(cur.p5), T + ph - 3); g.lineTo(cx(cur.p95), T + ph - 3); g.stroke();  // 90% range
    if (off) {                                  // share of simulated years that fall outside the chart
      const shown = hb.reduce((a, b) => a + b, 0);
      g.fillStyle = css('--dn'); g.textAlign = 'left';
      g.fillText(fmt((1 - shown) * 100) + '% of simulated years are below 50k MT', L + 4, T + 32);
    }
  }

  /* ------------------------------------------------------------ cause and effect */
  function drawS() {
    const c = $('#cs');
    if (!R || !M || !c || !c.clientWidth) return;
    const cols = c.clientWidth < 640 ? 1 : 2, rws = Math.ceil(4 / cols);
    c.style.height = (rws * (cols == 1 ? 210 : 230)) + 'px';
    const {g, w, h} = setupCanvas(c), pw0 = w / cols, ph0 = h / rws, mu = css('--mu'), tx = css('--tx');
    const T = 26, B = 30, Lm = 46, Rm = 14, F = R.selected, YM = R.y_mean, Ystar = R.y_star;
    const D = M.drivers;

    const AX = D.map((d, i) => {
      const e = $('#s' + i), lo = e ? +e.min : d.lo, hi = e ? +e.max : d.hi, pd = (hi - lo) * 0.04;
      return {x0: lo - pd, x1: hi + pd};
    });
    const PI = (f, x) => 2.132 * f.s * Math.sqrt(1 + 1 / f.n + (x - f.mx) ** 2 / f.sxx);   // 90% prediction band
    const line = (f, x) => f.b0 + f.b1 * x;

    let ymn = Math.min(Ystar, YM), ymx = Math.max(Ystar, YM);
    D.forEach((d, i) => {
      [AX[i].x0, AX[i].x1].forEach(x => {
        const y = line(d.fit, x), p = PI(d.fit, x);
        ymn = Math.min(ymn, y - p); ymx = Math.max(ymx, y + p);
      });
      ymn = Math.min(ymn, R.results[i].mu); ymx = Math.max(ymx, R.results[i].mu);
    });
    const pad = (ymx - ymn) * 0.06;
    ymn = Math.max(0, ymn - pad); ymx += pad;
    c._p = [];

    D.forEach((d, i) => {
      const f = d.fit, v = d.driver, res = R.results[i];
      const ox = (i % cols) * pw0, oy = Math.floor(i / cols) * ph0, pw = pw0 - Lm - Rm, ph = ph0 - T - B;
      const {x0, x1} = AX[i], X = x => ox + Lm + (x - x0) / (x1 - x0) * pw, Y = y => oy + T + ph - (y - ymn) / (ymx - ymn) * ph;
      const sel = i == F;
      c._p.push({x: ox, y: oy, w: pw0, h: ph0});

      if (sel) { g.strokeStyle = css('--ln'); g.lineWidth = 2; g.strokeRect(ox + 3, oy + 3, pw0 - 6, ph0 - 6); }
      g.fillStyle = css('--ac'); g.globalAlpha = 0.12; g.fillRect(X(d.lo), oy + T, X(d.hi) - X(d.lo), ph); g.globalAlpha = 1;

      g.lineWidth = 1; g.strokeStyle = css('--bd'); g.fillStyle = mu; g.textAlign = 'right';
      for (let k = 0; k <= 3; k++) {
        const y = ymn + (ymx - ymn) * k / 3;
        g.beginPath(); g.moveTo(ox + Lm, Y(y)); g.lineTo(ox + Lm + pw, Y(y)); g.stroke();
        g.fillText(fmt(y / 1000, 0) + 'k', ox + Lm - 5, Y(y) + 4);
      }
      for (let k = 0; k <= 3; k++) {
        const x = x0 + (x1 - x0) * k / 3;
        g.textAlign = k == 0 ? 'left' : k == 3 ? 'right' : 'center';
        g.fillText(fmt(x, v.dp >= 1 ? 1 : 0), X(x), oy + ph0 - 14);
      }
      g.textAlign = 'center'; g.fillText(v.unit, ox + Lm + pw / 2, oy + ph0 - 2);

      const N = 30;                                                   // prediction band
      g.beginPath();
      for (let k = 0; k <= N; k++) { const x = x0 + (x1 - x0) * k / N; g[k ? 'lineTo' : 'moveTo'](X(x), Y(line(f, x) + PI(f, x))); }
      for (let k = N; k >= 0; k--) { const x = x0 + (x1 - x0) * k / N; g.lineTo(X(x), Y(line(f, x) - PI(f, x))); }
      g.closePath(); g.fillStyle = css('--ln'); g.globalAlpha = 0.14; g.fill(); g.globalAlpha = 1;

      g.strokeStyle = css('--ln'); g.lineWidth = 2.5;                 // fitted line
      g.beginPath(); g.moveTo(X(x0), Y(line(f, x0))); g.lineTo(X(x1), Y(line(f, x1))); g.stroke();

      g.lineWidth = 1.3; g.setLineDash([5, 4]); g.strokeStyle = mu;   // average and low-year lines
      g.beginPath(); g.moveTo(ox + Lm, Y(YM)); g.lineTo(ox + Lm + pw, Y(YM)); g.stroke();
      g.strokeStyle = css('--dn'); g.beginPath(); g.moveTo(ox + Lm, Y(Ystar)); g.lineTo(ox + Lm + pw, Y(Ystar)); g.stroke();
      g.setLineDash([]);

      const xv = sel ? cur.xs : res.xs, yv = sel ? cur.mu : res.mu, px = X(xv), py = Y(yv), cc = colour(res.cls);
      g.strokeStyle = cc; g.lineWidth = 1.5; g.setLineDash([3, 3]);
      g.beginPath(); g.moveTo(px, oy + T + ph); g.lineTo(px, py); g.lineTo(ox + Lm, py); g.stroke(); g.setLineDash([]);
      if (sel) { g.lineWidth = 3; g.beginPath(); g.moveTo(px, Y(cur.p5)); g.lineTo(px, Y(cur.p95)); g.stroke(); }
      g.fillStyle = cc; g.strokeStyle = css('--card'); g.lineWidth = 2;
      g.beginPath(); g.arc(px, py, 7, 0, 7); g.fill(); g.stroke();

      const lb = fmt(xv, v.dp >= 1 ? 1 : 0) + ' ' + v.unit + ' → ' + fmt(r100(yv)) + ' MT', right = px > ox + Lm + pw * 0.6;
      g.font = 'bold 12px system-ui,sans-serif';
      const lw = g.measureText(lb).width, lx = right ? px - 10 - lw : px + 10, ly = py + (py < oy + T + ph * 0.5 ? 24 : -24);
      g.fillStyle = css('--card'); g.globalAlpha = 0.9; g.fillRect(lx - 4, ly - 13, lw + 8, 19); g.globalAlpha = 1;
      g.strokeStyle = cc; g.lineWidth = 1; g.strokeRect(lx - 4, ly - 13, lw + 8, 19);
      g.fillStyle = tx; g.textAlign = 'left'; g.fillText(lb, lx, ly);

      g.fillStyle = tx; g.font = 'bold 13px system-ui,sans-serif'; g.fillText(v.icon + ' ' + v.name, ox + Lm, oy + 16);
      g.font = '12px system-ui,sans-serif'; g.textAlign = 'right'; g.fillStyle = cc;
      g.fillText(sg(res.pct, 1) + '% palay', ox + pw0 - Rm, oy + 16);
    });
    g.textAlign = 'left';
  }

  /* ------------------------------------------------------------ expected vs resulted */
  function drawEY() {
    const c = $('#ey');
    if (!R || !c || !c.clientWidth) return;
    const C = R.chart, {g, w, h} = setupCanvas(c), mu = css('--mu'), tx = css('--tx');
    if (!C || !C.valid) {
      g.fillStyle = mu; g.textAlign = 'center';
      g.fillText(C ? C.message : 'No result yet.', w / 2, h / 2);
      $('#eyc').textContent = '';
      c._g = null;
      return;
    }
    const y0 = C.expected_t_ha, ar = C.area_ha, F = R.selected;
    const L = 52, Rr = 14, T = 32, B = 70, pw = w - L - Rr, ph = h - T - B, nar = w < 560;
    const mx = C.y_max, Y = v => T + ph - v / mx * ph, gw = pw / C.rows.length, bw = Math.min(54, gw * 0.3);
    c._g = {L, gw, n: C.rows.length};

    g.lineWidth = 1; g.textAlign = 'right';
    for (let i = 0; i <= 4; i++) {
      const v = mx * i / 4;
      g.strokeStyle = css('--bd'); g.beginPath(); g.moveTo(L, Y(v)); g.lineTo(L + pw, Y(v)); g.stroke();
      g.fillStyle = mu; g.fillText(fmt(v, 1), L - 5, Y(v) + 4);
    }
    g.textAlign = 'left'; g.fillStyle = mu; g.fillText('t/ha', 4, 14);

    g.fillStyle = css('--mu'); g.fillText('■', L, 14); g.fillText('Expected yield', L + 13, 14);   // legend
    let lx = L + 13 + g.measureText('Expected yield').width + 24;
    g.fillStyle = mu; g.fillText('Resulted yield:', lx, 14); lx += g.measureText('Resulted yield:').width + 10;
    [['--up', 'more'], ['--st', 'same'], ['--dn', 'less']].forEach(q => {
      g.fillStyle = css(q[0]); g.fillText('■', lx, 14);
      g.fillStyle = mu; g.fillText(q[1], lx + 13, 14);
      lx += g.measureText(q[1]).width + 30;
    });

    C.rows.forEach((q, i) => {
      const cx = L + gw * (i + 0.5), cc = colour(q.cls), y = q.resulted_t_ha, [lo, hi] = q.chart_range_t_ha;
      if (i == F) { g.fillStyle = css('--bd'); g.globalAlpha = 0.45; g.fillRect(L + gw * i + 4, T, gw - 8, ph); g.globalAlpha = 1; }
      g.fillStyle = css('--mu'); g.globalAlpha = 0.55; g.fillRect(cx - bw - 3, Y(y0), bw, Y(0) - Y(y0)); g.globalAlpha = 1;
      g.fillStyle = cc; g.globalAlpha = 0.9; g.fillRect(cx + 3, Y(y), bw, Y(0) - Y(y)); g.globalAlpha = 1;

      const bx = cx + 3 + bw / 2;                                    // 90% range whisker
      g.strokeStyle = tx; g.lineWidth = 2; g.beginPath();
      g.moveTo(bx, Y(lo)); g.lineTo(bx, Y(hi));
      g.moveTo(bx - 4, Y(lo)); g.lineTo(bx + 4, Y(lo));
      g.moveTo(bx - 4, Y(hi)); g.lineTo(bx + 4, Y(hi));
      g.stroke();

      g.fillStyle = tx; g.textAlign = 'center'; g.fillText(fmt(y0, 2), cx - bw / 2 - 3, Y(y0) - 6);
      g.fillStyle = cc; g.font = 'bold 12px system-ui,sans-serif'; g.fillText(fmt(y, 2), bx, Y(hi) - 6);
      g.font = '12px system-ui,sans-serif';
      g.fillStyle = tx; g.fillText(nar || C.rows.length > 4 && gw < 150 ? q.icon : q.icon + ' ' + q.name, cx, h - 48);
      g.fillStyle = cc; g.fillText(sg(q.pct, 1) + '%', cx, h - 32);
      g.fillStyle = mu;
      if (ar > 0) g.fillText(nar ? fmt(q.resulted_mt, 1) + ' MT' : fmt(q.resulted_mt, 2) + ' MT on ' + fmt(ar, 2) + ' ha', cx, h - 16);
    });
    $('#eyc').textContent = C.caption;
  }

  /* ------------------------------------------------------------ clicks and resize */
  function selectFrom(i) { if (i >= 0 && i <= 4 && typeof App !== 'undefined') App.select(i); }

  document.addEventListener('DOMContentLoaded', () => {
    $('#cs').addEventListener('click', e => {
      const P = e.currentTarget._p;
      if (!P) return;
      selectFrom(P.findIndex(q => e.offsetX >= q.x && e.offsetX < q.x + q.w && e.offsetY >= q.y && e.offsetY < q.y + q.h));
    });
    $('#ey').addEventListener('click', e => {
      const q = e.currentTarget._g;
      if (q) selectFrom(Math.floor((e.offsetX - q.L) / q.gw));        // groups 0–3 drivers, 4 combined
    });
  });
  addEventListener('resize', redraw);

  return {update, redraw};
})();