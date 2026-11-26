/* weather_charts.js: the 'Live weather check' tab.
 *
 *   "Get current weather data"        → POST /api/weather (Python downloads from Open-Meteo)
 *   area, yield or "Judge by" changed → POST /api/weather/judge (no new download)
 *   weather window changed            → download again (if weather is already loaded)
 *
 * Python (simulator/weather.py) compares the recent weather with 2020–2025,
 * runs the model and writes every sentence; this file shows the verdict and
 * the details table and draws the three charts.
 * The inputs are remembered in the browser (localStorage), like the original page.
 */
'use strict';

const Weather = (() => {
  let W = null;                 // last weather response
  let judgeTimer = 0;
  const KEY = 'cnwx';

  const esc = s => String(s).replace(/[&<>"]/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'}[c]));
  const visible = () => $('#wx').style.display != 'none';
  const inputs = () => ({
    area: parseFloat($('#wa').value) || 0,
    yield: parseFloat($('#wy').value) || 0,
    days: +$('#ww').value,
    driver: +$('#wd').value,
  });

  /* ------------------------------------------------------------ remember inputs */
  function save() {
    try { localStorage.setItem(KEY, JSON.stringify({a: $('#wa').value, y: $('#wy').value, w: $('#ww').value, d: $('#wd').value})); } catch (e) { /* storage off */ }
  }
  function restore() {
    try {
      const s = JSON.parse(localStorage.getItem(KEY) || 'null');
      if (s) { $('#wa').value = s.a; $('#wy').value = s.y; $('#ww').value = s.w; $('#wd').value = s.d; }
    } catch (e) { /* storage off */ }
  }

  /* ------------------------------------------------------------ requests */
  function status(text, warn) {
    const st = $('#wst');
    st.className = 'hint' + (warn ? ' warn' : '');
    st.textContent = text;
  }

  function hideResults() {
    $('#wv').style.display = $('#wdt').style.display = 'none';
    $('#wch').style.display = 'none';
  }

  async function fetchWeather() {
    save();
    status('Getting weather for Daet…');
    $('#wg').disabled = true;
    try {
      W = await API.weather(inputs());
      status(W.status);
      show();
    } catch (e) {
      W = null;
      status(e.status ? e.message : 'Could not get weather data. Check your internet connection and try again.', true);
      hideResults();
    } finally {
      $('#wg').disabled = false;
    }
  }

  /* Re-judge the last download (debounced while typing). */
  function rejudge() {
    save();
    if (!W) return;
    clearTimeout(judgeTimer);
    judgeTimer = setTimeout(async () => {
      try {
        W = await API.weatherJudge(inputs());
        show();
      } catch (e) {
        if (e.status == 409) { W = null; hideResults(); status('No weather loaded yet. Needs an internet connection.'); }
        else status(e.message, true);
      }
    }, 200);
  }

  /* ------------------------------------------------------------ verdict and table */
  function show() {
    if (!W) return;
    const v = $('#wv');
    v.style.display = $('#wdt').style.display = '';
    v.className = 'card vd ' + W.cls;
    v.innerHTML = `<div class="vt">${esc(W.title)}</div>` +
      (W.yields ? `<div style="font-size:1.05rem;margin:4px 0">${esc(W.yields.text)}</div>`
                : `<div class="warn" style="margin:4px 0">${esc(W.inputs_message)}</div>`) +
      `<div class="mu sm">${esc(W.note)}</div>`;

    const c = W.current;
    $('#wdt').innerHTML = `<h2>Weather used</h2><div class="wxk">
        <div class="mu sm">Right now in Daet<br><b>${c.temperature}</b></div>
        <div class="mu sm">Humidity<br><b>${c.humidity}</b></div>
        <div class="mu sm">Rain now<br><b>${c.rain}</b></div>
        <div class="mu sm">Wind<br><b>${c.wind}</b></div></div>
      <p class="sm mu">${esc(W.window)}</p>
      <div class="ov"><table><tr><th>Driver</th><th>Recent</th><th>Normal</th><th>Scenario (annual equivalent)</th><th>Palay change</th><th>Low-year chance</th></tr>
      ${W.table.map(r => `<tr><td>${r.driver}</td><td>${r.recent}</td><td>${r.normal}</td><td${r.out_of_range ? ' class="warn"' : ''}>${r.scenario}</td><td>${r.change}</td><td>${r.low_year}</td></tr>`).join('')}
      </table></div>
      <p class="hint">Annual equivalent = the 2020–2025 average × (recent ÷ normal) for rainfall, or average + difference for temperature. ⚠ means outside the range seen in the data, where the six-point line cannot be trusted. The two drivers overlap, so do not add their effects.</p>`;
    draw();
  }

  /* ------------------------------------------------------------ charts */
  function draw() {
    if (!W || !visible()) return;
    $('#wch').style.display = 'grid';
    timeSeries('#wc1', 'rain', 'rain_normal', true, 'mm/day', 1, 'Rain');
    timeSeries('#wc2', 'temp', 'temp_normal', false, '°C', 1, 'Mean temp');
    yieldChart();
  }

  /* Daily bars (rain) or line (temperature) with the dashed 2020–2025 normal. */
  function timeSeries(id, k, nk, bars, unit, dp, title) {
    const S = W.series, {g, w, h} = setupCanvas($(id)), L = 44, Rr = 10, T = 24, B = 26, pw = w - L - Rr, ph = h - T - B;
    const vs = S.flatMap(r => [r[k], r[nk]]).filter(v => v != null);
    if (!vs.length) return;
    let lo = bars ? 0 : Math.min(...vs), hi = Math.max(...vs);
    if (!bars) { const p = (hi - lo) * 0.15 || 0.5; lo -= p; hi += p; } else hi *= 1.1;
    if (hi <= lo) hi = lo + 1;
    const X = i => L + (i + 0.5) / S.length * pw, Y = v => T + ph - (v - lo) / (hi - lo) * ph;
    const mu = css('--mu'), col = bars ? css('--ln') : css('--dn');

    g.strokeStyle = css('--bd'); g.fillStyle = mu; g.textAlign = 'right'; g.lineWidth = 1;
    for (let i = 0; i <= 4; i++) {
      const v = lo + (hi - lo) * i / 4;
      g.beginPath(); g.moveTo(L, Y(v)); g.lineTo(L + pw, Y(v)); g.stroke();
      g.fillText(fmt(v, dp), L - 5, Y(v) + 4);
    }
    if (bars) {
      g.fillStyle = col; g.globalAlpha = 0.75;
      const bw = Math.max(1, pw / S.length - 1);
      S.forEach((r, i) => { if (r[k] != null) g.fillRect(X(i) - bw / 2, Y(r[k]), bw, Y(lo) - Y(r[k])); });
      g.globalAlpha = 1;
    } else {
      g.strokeStyle = col; g.lineWidth = 2; g.beginPath();
      let on = 0;
      S.forEach((r, i) => { if (r[k] == null) return; g[on ? 'lineTo' : 'moveTo'](X(i), Y(r[k])); on = 1; });
      g.stroke();
    }
    g.setLineDash([5, 4]); g.strokeStyle = bars ? css('--tx') : mu; g.lineWidth = 2; g.beginPath();
    let on = 0;
    S.forEach((r, i) => { if (r[nk] == null) return; g[on ? 'lineTo' : 'moveTo'](X(i), Y(r[nk])); on = 1; });
    g.stroke(); g.setLineDash([]);

    g.fillStyle = mu; g.textAlign = 'center';
    [0, Math.floor((S.length - 1) / 2), S.length - 1].forEach(i =>
      g.fillText(S[i].label, Math.min(Math.max(X(i), L + 22), L + pw - 22), h - 8));
    g.textAlign = 'left'; g.fillStyle = col;
    const lab = '■ ' + title + ' (' + unit + ')';
    g.fillText(lab, L, 13);
    g.fillStyle = mu; g.fillText('- - normal 2020–2025', L + g.measureText(lab).width + 14, 13);
  }

  /* Your yield before and after the weather adjustment. */
  function yieldChart() {
    const {g, w, h} = setupCanvas($('#wc3')), mu = css('--mu'), tx = css('--tx'), Y0 = W.yields;
    if (!Y0) {
      g.fillStyle = mu; g.textAlign = 'center';
      g.fillText('Enter an area and expected yield above to see this chart.', w / 2, h / 2);
      return;
    }
    const y0 = Y0.expected_t_ha, y1 = Y0.resulted_t_ha, [lo, hi] = Y0.range_t_ha, ar = Y0.area_ha;
    const L = 50, Rr = 14, T = 24, B = 34, pw = w - L - Rr, ph = h - T - B, mx = Math.max(y0, y1, hi) * 1.18;
    const Y = v => T + ph - v / mx * ph, bw = Math.min(110, pw / 4);
    const c = css({increase: '--up', stay: '--st', decrease: '--dn'}[W.cls]);

    g.strokeStyle = css('--bd'); g.fillStyle = mu; g.textAlign = 'right'; g.lineWidth = 1;
    for (let i = 0; i <= 4; i++) {
      const v = mx * i / 4;
      g.beginPath(); g.moveTo(L, Y(v)); g.lineTo(L + pw, Y(v)); g.stroke();
      g.fillText(fmt(v, 1), L - 5, Y(v) + 4);
    }
    [[pw * 0.3, y0, mu, 'Your expected yield', Y0.expected_mt], [pw * 0.7, y1, c, 'With recent weather', Y0.resulted_mt]].forEach(b => {
      const x = L + b[0];
      g.fillStyle = b[2]; g.globalAlpha = 0.8; g.fillRect(x - bw / 2, Y(b[1]), bw, Y(0) - Y(b[1])); g.globalAlpha = 1;
      g.fillStyle = tx; g.textAlign = 'center';
      g.fillText(fmt(b[1], 2) + ' t/ha', x, Y(b[1]) - (b[1] == y1 ? Math.max(0, Y(b[1]) - Y(hi)) + 6 : 6));
      g.fillStyle = mu; g.fillText(b[3], x, h - 16);
      g.fillText(fmt(b[4], 1) + ' MT on ' + fmt(ar, 2) + ' ha', x, h - 3);
    });
    const x = L + pw * 0.7;                                             // 5–95% whisker
    g.strokeStyle = tx; g.lineWidth = 2; g.beginPath();
    g.moveTo(x, Y(lo)); g.lineTo(x, Y(hi));
    g.moveTo(x - 8, Y(lo)); g.lineTo(x + 8, Y(lo));
    g.moveTo(x - 8, Y(hi)); g.lineTo(x + 8, Y(hi));
    g.stroke();
    g.fillStyle = mu; g.textAlign = 'left';
    g.fillText(fmt(lo, 2) + '–' + fmt(hi, 2), x + bw / 2 + 6, Y(hi) + 4);
    g.fillText('5%–95% range', x + bw / 2 + 6, Y(hi) + 18);
    g.fillText('t/ha', 4, 13);
  }

  /* ------------------------------------------------------------ events */
  document.addEventListener('DOMContentLoaded', () => {
    restore();
    $('#wg').addEventListener('click', fetchWeather);
    $('#wd').addEventListener('change', rejudge);
    $('#wa').addEventListener('input', rejudge);
    $('#wy').addEventListener('input', rejudge);
    $('#ww').addEventListener('change', () => { save(); if (W) fetchWeather(); });
  });
  document.addEventListener('cn:tab', e => { if (e.detail.tab == 'wx') setTimeout(draw, 0); });
  addEventListener('resize', () => { if (visible()) draw(); });

  return {fetch: fetchWeather, draw};
})();
