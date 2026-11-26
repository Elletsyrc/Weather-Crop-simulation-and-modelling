/* api.js: talks to the Flask API and holds small helpers shared by every other script.
 *
 * Load order (base.html): api.js → charts.js → map.js → rice_field.js →
 *                         history_charts.js → weather_charts.js → controls.js
 *
 * Globals defined here:
 *   API           fetch() wrappers for every Flask route
 *   $             document.querySelector
 *   css(name)     value of a CSS colour variable, e.g. css('--up')
 *   fmt(x, d)     1234.5 → "1,234.5" with a real minus sign (same as the original page)
 *   sg(x, d)      signed number: "+3.2", "−1.0"
 *   r100(x)       round to the nearest 100
 *   setupCanvas   sizes a <canvas> for the screen's pixel ratio and clears it
 */
'use strict';

const $ = s => document.querySelector(s);
const css = k => getComputedStyle(document.documentElement).getPropertyValue(k).trim();
const fmt = (x, d = 0) => {
  const s = (+x).toLocaleString('en-US', {minimumFractionDigits: d, maximumFractionDigits: d});
  return /^-0(\.0+)?$/.test(s) ? s.slice(1) : s.replace('-', '−');   // no "−0.0"
};
const sg = (x, d = 1) => (x > 0.0000001 ? '+' : '') + fmt(x, d);
const r100 = x => Math.round(x / 100) * 100;

function setupCanvas(c) {
  const d = devicePixelRatio || 1, w = c.clientWidth, h = c.clientHeight;
  if (c.width != Math.round(w * d) || c.height != Math.round(h * d)) {
    c.width = Math.round(w * d);
    c.height = Math.round(h * d);
  }
  const g = c.getContext('2d');
  g.setTransform(d, 0, 0, d, 0, 0);
  g.clearRect(0, 0, w, h);
  g.font = '12px system-ui,sans-serif';
  return {g, w, h};
}

const API = (() => {
  const base = (document.body && document.body.dataset.api) || '/api';
  let pending = 0;

  /* Error box at the top of the page (#apierr in base.html). */
  function showError(msg) {
    const e = $('#apierr');
    if (!e) return;
    e.innerHTML = '<b>⚠ ' + msg.title + '</b><br><span class="sm">' + msg.text + '</span>';
    e.hidden = false;
  }
  function clearError() {
    const e = $('#apierr');
    if (e) e.hidden = true;
  }

  /* Error thrown by request(); carries the HTTP status and the server's message. */
  class ApiError extends Error {
    constructor(status, title, message) {
      super(message);
      this.status = status;
      this.title = title;
    }
  }

  /**
   * One request to the Flask API.
   * opts.quiet = true: do not show the page-level error box (the caller shows its own message).
   */
  async function request(method, path, data, opts = {}) {
    let url = base + path;
    const init = {method, headers: {Accept: 'application/json'}};
    if (method === 'GET' && data) {
      const q = new URLSearchParams();
      Object.entries(data).forEach(([k, v]) => { if (v !== undefined && v !== null) q.set(k, v); });
      const qs = q.toString();
      if (qs) url += '?' + qs;
    } else if (data !== undefined) {
      init.headers['Content-Type'] = 'application/json';
      init.body = JSON.stringify(data);
    }

    pending++;
    document.body.classList.add('busy');
    try {
      let res;
      try {
        res = await fetch(url, init);
      } catch (e) {
        const err = new ApiError(0, 'Cannot reach the Python server',
          'The page could not talk to Flask. Check that <code>python app.py</code> is still running, then reload the page.');
        if (!opts.quiet) showError({title: err.title, text: err.message});
        throw err;
      }
      let body = null;
      try { body = await res.json(); } catch (e) { /* not JSON */ }
      if (!res.ok) {
        const err = new ApiError(res.status, (body && body.error) || ('Error ' + res.status),
          (body && body.message) || res.statusText || 'The server returned an error.');
        if (!opts.quiet) showError({title: err.title, text: err.message});
        throw err;
      }
      if (!opts.quiet) clearError();
      return body;
    } finally {
      if (--pending <= 0) {
        pending = 0;
        document.body.classList.remove('busy');
      }
    }
  }

  const get = (path, params, opts) => request('GET', path, params, opts);
  const post = (path, data, opts) => request('POST', path, data || {}, opts);
  const ext = e => (e ? {extended: 1} : undefined);

  return {
    ApiError, showError, clearError, get, post,

    health: () => get('/health'),

    /* ----- climate simulator: routes/simulate.py ----- */
    init: extended => get('/simulate/init', ext(extended)),
    /* payload: {values, selected, linked, local, fast, area, yield} */
    simulate: payload => post('/simulate', payload),
    ranges: extended => get('/simulate/ranges', ext(extended)),
    /* {name: 'dry'} or {year: 2024} */
    preset: which => post('/simulate/preset', which),
    models: () => get('/simulate/models'),

    /* ----- historical tab: routes/history.py ----- */
    history: (year, scatter) => get('/history', {year, scatter}),
    scatter: col => get('/history/scatter', {col}),

    /* ----- live weather: routes/weather.py (errors shown inside the tab, not at the top) ----- */
    /* payload: {area, yield, days, driver} */
    weather: payload => post('/weather', payload, {quiet: true}),
    weatherJudge: payload => post('/weather/judge', payload, {quiet: true}),

    /* ----- data table: routes/data_edit.py ----- */
    data: extended => get('/data', ext(extended)),
    editData: (row, col, value, extended) =>
      post('/data' + (extended ? '?extended=1' : ''), {row, col, value}),
    restoreData: extended => post('/data/restore' + (extended ? '?extended=1' : '')),
    reroll: extended => post('/data/reroll' + (extended ? '?extended=1' : '')),
  };
})();
