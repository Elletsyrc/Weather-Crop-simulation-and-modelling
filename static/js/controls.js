/* controls.js: starts the app and runs every control of the climate simulator tab.
 *
 *   • tab bar (fires a 'cn:tab' event so the other tabs load their own data)
 *   • section 1: four climate sliders + exact-value boxes, crop planted sliders + boxes
 *   • link temperature to rainfall, allow values beyond the observed range
 *   • tropical cyclone dropdown (none, depression, storm, typhoon, super typhoon).
 *     Choosing a category puts the two cyclone sliders in STORM MODE: the wind slider is
 *     limited to that category's wind range, and the frequency slider becomes the number
 *     of times that category hit the crops (each hit adds rain and damage).
 *   • preset buttons, "Replay a past year", sweep
 *   • expected vs resulted yield header (#yh), driver cards (#cards), additivity note (#sumn)
 *   • "How the model works": re-roll, editable data table (#dt), check against the paper (#vf)
 *
 * Every change is sent to POST /api/simulate. Python does all the math and returns
 * the results; this file shows them and hands them to the drawing modules:
 *
 *   Charts.update(result, models, {snap})   charts.js        histogram, cause and effect, expected vs resulted
 *   Charts.redraw()                         charts.js        redraw at the current size
 *   MapView.update(result)                  map.js           province map and driver chips
 *   RiceField.update(riceField, selected)   rice_field.js    animated rice field
 *
 * Other modules read the shared state from App (App.result, App.models, App.drivers)
 * and change the selected driver with App.select(i).
 */
'use strict';

const App = (() => {
  const S = {
    drivers: [],          // [{name, unit, col, dp, icon, key}] × 4
    ranges: [],           // slider ranges from Python
    presets: {},
    years: [],
    models: null,         // fitted lines and data (GET /api/simulate/models)
    result: null,         // last POST /api/simulate response
    selected: 4,          // view: 0–3 one driver, 4 all inputs combined (default)
    typhoons: [],         // typhoon options from Python
    typhoon: 'none',      // selected tropical cyclone
    stormMax: 7,          // most hits the frequency slider allows in storm mode
    season: null,         // wind and frequency before storm mode, restored when "none" is chosen
    linked: false,        // temperature follows rainfall
    extended: false,      // allow values beyond the observed range
    local: false,         // vary the map by municipality
    dragging: false,      // a slider is being dragged → lighter simulation
    tab: 'hist',
  };
  const DRAG_END = ['pointerup', 'pointercancel', 'touchend', 'mouseup'];

  /* ---------------------------------------------------------------- helpers */
  const num = (v, d = 0) => { const x = parseFloat(v); return isFinite(x) ? x : d; };
  const slider = i => $('#s' + i);
  const storm = () => (S.typhoon != 'none' ? S.typhoons.find(t => t.key == S.typhoon) || null : null);
  const lossAt = (t, w) => {          // % of the crop one hit destroys at wind w (same rule as Python)
    const pos = t.wind_max > t.wind_min ? Math.min(1, Math.max(0, (w - t.wind_min) / (t.wind_max - t.wind_min))) : 0.5;
    return t.loss_low + (t.loss_high - t.loss_low) * pos;
  };
  const box = i => $('#n' + i);
  const values = () => S.drivers.map((_, i) => +slider(i).value);
  /* Drawing modules (null if that script is missing). `const` globals are not on window, so use typeof. */
  const mods = () => ({
    Charts: typeof Charts !== 'undefined' ? Charts : null,
    MapView: typeof MapView !== 'undefined' ? MapView : null,
    RiceField: typeof RiceField !== 'undefined' ? RiceField : null,
  });
  const esc = s => String(s).replace(/[&<>"]/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'}[c]));

  /* ------------------------------------------------- simulation requests
   * Latest-wins queue: while one request is running, only the newest pending
   * slider position is kept, so dragging never piles up requests. */
  let inflight = false, queued = null;

  function request(opts = {}) {
    const snap = !!opts.snap || !!(queued && queued.snap);
    queued = {
      values: values(),
      selected: S.selected,
      linked: S.linked,
      local: S.local,
      typhoon: S.typhoon,
      fast: !!opts.fast,
      area: num($('#ra').value),
      yield: num($('#ry').value),
      snap,
    };
    if (!inflight) pump();
  }

  async function pump() {
    if (!queued) return;
    const q = queued;
    queued = null;
    inflight = true;
    try {
      const {snap, ...payload} = q;
      const r = await API.simulate(payload);
      apply(r, snap);
    } catch (e) {
      /* the error box is shown by api.js */
    } finally {
      inflight = false;
      if (queued) pump();
    }
  }

  /* Show a simulation result everywhere. */
  function apply(r, snap) {
    S.result = r;
    S.selected = r.selected;

    // linked temperature (or any value Python adjusted) goes back into the sliders
    r.values.forEach((x, i) => {
      if (Math.abs(+slider(i).value - x) > 1e-9) {
        const e = slider(i);
        if (x < +e.min) e.min = x;
        if (x > +e.max) e.max = x;
        e.value = x;
        band(i);
      }
    });

    syncSliderText();
    renderHeader(r.header);
    renderCards(r.cards, r.note, r.combined_card);
    const m = mods();
    if (m.RiceField) m.RiceField.update(r.rice_field, r.selected);
    if (m.MapView) m.MapView.update(r);
    if (m.Charts) m.Charts.update(r, S.models, {snap});
  }

  /* ------------------------------------------------- climate sliders */
  function buildSliders() {
    $('#sl').innerHTML = S.drivers.map((v, i) => `<div class="sb">
      <div class="sh"><b id="sn${i}">${v.icon} ${esc(v.name)}</b><span id="sv${i}"></span></div>
      <div class="rg"><i class="band" id="bd${i}"></i><i class="tk" id="tk${i}"></i>
        <input type="range" step="any" id="s${i}" aria-label="${esc(v.name)}"></div>
      <label class="nl">Or type an exact value <input type="number" step="any" min="0" id="n${i}"
        aria-label="${esc(v.name)} exact value"> <span id="su${i}">${esc(v.unit)}</span></label>
      <div class="hint" id="sx${i}"></div></div>`).join('');

    const blocks = $('#sl').children;                // put the cyclone dropdown right above the wind slider
    if (blocks[2] && $('#tyblock')) blocks[2].before($('#tyblock'));

    S.drivers.forEach((v, i) => {
      const s = slider(i), n = box(i);
      s.addEventListener('pointerdown', () => { S.dragging = true; });
      s.addEventListener('input', () => {
        stopSweep();
        syncSliderText();
        request({fast: S.dragging});
      });
      s.addEventListener('change', () => { S.dragging = false; request(); });
      n.addEventListener('change', () => {
        stopSweep();
        let x = parseFloat(n.value);
        if (!isFinite(x) || x < 0) { n.value = (+s.value).toFixed(v.dp + 1); return; }
        const t = storm();
        if (t && i == 2) x = Math.min(t.wind_max, Math.max(t.wind_min, x));   // stay inside the category
        if (t && i == 3) x = Math.round(x);                                     // whole number of hits
        if (x < +s.min) s.min = x;            // a typed value outside the slider stretches it
        if (x > +s.max) s.max = x;
        s.value = x;
        band(i);
        request();
      });
    });
  }

  /* Slider limits, green observed band and average tick (keep = keep current values). */
  function initSliders(keep) {
    const old = keep ? values() : null;
    S.ranges.forEach((r, i) => {
      const e = slider(i);
      if (storm() && i >= 2) { band(i); return; }    // storm mode keeps its own wind and hits limits
      e.min = r.min;
      e.max = r.max;
      e.value = keep ? Math.min(Math.max(old[i], r.min), r.max) : r.mean;
      if (keep && (old[i] < r.min || old[i] > r.max)) {   // keep a typed value outside the range
        if (old[i] < r.min) e.min = old[i];
        if (old[i] > r.max) e.max = old[i];
        e.value = old[i];
      }
      band(i);
    });
    slider(1).disabled = S.linked;
    syncSliderText();
  }

  function band(i) {
    const e = slider(i), r = S.ranges[i], lo = +e.min, hi = +e.max;
    if (!r) return;
    const p = x => Math.min(100, Math.max(0, hi > lo ? (x - lo) / (hi - lo) * 100 : 0));
    const hide = storm() && i >= 2;                 // the observed band means nothing in storm mode
    $('#bd' + i).style.cssText = hide ? 'display:none' : `left:${p(r.band_lo)}%;width:${p(r.band_hi) - p(r.band_lo)}%`;
    $('#tk' + i).style.display = hide ? 'none' : '';
    $('#tk' + i).style.left = p(r.mean) + '%';
  }

  /* Value labels, exact-value boxes and the hint under each slider. */
  function syncSliderText() {
    const t = storm();
    S.drivers.forEach((v, i) => {
      const x = +slider(i).value, n = box(i), r = S.ranges[i];
      if (t && i >= 2) {                                   // storm mode labels and hints
        const h = $('#sx' + i);
        n.disabled = false;
        h.className = 'hint';
        if (i == 2) {
          $('#sn2').textContent = `${t.icon} ${t.name} wind speed`;
          $('#sv2').textContent = fmt(x, 0) + ' km/h';
          if (document.activeElement !== n) n.value = x.toFixed(0);
          h.innerHTML = `${esc(t.name)}: ${esc(t.wind_range)} (PAGASA). At ${fmt(x, 0)} km/h one hit destroys about <b>${fmt(lossAt(t, x), 1)}%</b> of the crop; stronger winds destroy more.`;
        } else {
          $('#sn3').textContent = `${t.icon} ${t.name} hits (times)`;
          $('#sv3').textContent = fmt(x, 0) + (x == 1 ? ' hit' : ' hits');
          $('#su3').textContent = 'hits';
          if (document.activeElement !== n) n.value = x.toFixed(0);
          h.innerHTML = `How many times a ${esc(t.name.toLowerCase())} hit the crops this season. Each hit adds +${fmt(t.rain_mm)} mm of rain and its own crop damage.` +
            (x == 0 ? ' <b>0 hits = no storm damage.</b>' : '');
        }
        return;
      }
      if (i >= 2) { $('#sn' + i).textContent = v.icon + ' ' + v.name; $('#su' + i).textContent = v.unit; }
      $('#sv' + i).textContent = fmt(x, v.dp) + ' ' + v.unit;
      n.disabled = slider(i).disabled;
      if (document.activeElement !== n) n.value = x.toFixed(v.dp + 1);
      const res = S.result && S.result.results[i];
      const h = $('#sx' + i);
      if (res && Math.abs(res.xs - x) < 1e-6) {          // Python's hint for this exact value
        h.className = 'hint' + (res.out_of_range ? ' warn' : '');
        h.textContent = res.hint;
      } else if (r) {                                    // while waiting: quick local hint
        const out = x < r.band_lo - 1e-9 || x > r.band_hi + 1e-9, dx = x - r.mean;
        h.className = 'hint' + (out ? ' warn' : '');
        h.textContent = out
          ? `⚠ Outside the observed range (${fmt(r.band_lo, v.dp)}–${fmt(r.band_hi, v.dp)}): the six-point line cannot be trusted here.`
          : `Change from average: ${sg(dx, v.dp)} ${v.unit}` + (i == 0 ? ` (${sg(dx / r.mean * 100, 1)}%)` : '');
      }
    });
  }

  /* ------------------------------------------------- crop planted inputs */
  function bindCrop() {
    [['#ras', '#ra', '#rav', 'ha'], ['#rys', '#ry', '#ryv', 't/ha']].forEach(([s, n, l, u]) => {
      const sl = $(s), bx = $(n), lab = $(l);
      const show = () => {
        const x = parseFloat(bx.value);
        if (isFinite(x) && x >= 0) {
          if (x > +sl.max) sl.max = Math.ceil(x);
          sl.value = x;
          lab.textContent = fmt(x, 2) + ' ' + u;
        } else lab.textContent = '—';
      };
      sl.addEventListener('pointerdown', () => { S.dragging = true; });
      sl.addEventListener('input', () => { bx.value = +sl.value; show(); request({fast: S.dragging}); });
      sl.addEventListener('change', () => { S.dragging = false; request(); });
      bx.addEventListener('input', () => { show(); request(); });
      show();
    });
  }

  /* ------------------------------------------------- header, cards */
  function renderHeader(h) {
    const el = $('#yh');
    if (!el || !h) return;
    el.className = 'card vd ' + (h.valid ? h.cls : 'stay');
    if (!h.valid) {
      el.innerHTML = `<h2>🎯 Expected yield vs resulted yield</h2><p class="warn sm" style="margin:0">${esc(h.message)}</p>`;
      return;
    }
    const col = h.cls == 'increase' ? '--up' : h.cls == 'decrease' ? '--dn' : '--st', big = 'font-size:1.6rem';
    el.innerHTML = `<h2>🎯 Expected yield vs resulted yield</h2>
      <div class="hk" style="display:flex;gap:14px 28px;flex-wrap:wrap;margin:4px 0 6px">
        <div><span class="mu sm">Expected harvest (average year)</span><br><b style="${big}">${h.expected_text}</b><br><span class="sm mu">${h.expected_sub}</span></div>
        <div><span class="mu sm">Resulted harvest (your climate)</span><br><b style="${big};color:var(${col})">${h.resulted_text}</b><br><span class="sm mu">${h.resulted_sub}</span></div>
        <div><span class="mu sm">Difference</span><br><b style="${big};color:var(${col})">${h.difference_text}</b><br><span class="sm" style="color:var(${col})">${h.difference_label}</span></div>
      </div>
      ${h.breakdown && h.breakdown.length ? breakdownTable(h.breakdown, h.expected_mt) : ''}
      <p class="sm mu" style="margin:6px 0 0">${esc(h.basis)}</p>`;
  }

  /* "What moved your harvest": every input's share of the change, on the user's area. */
  function breakdownTable(rows, expected) {
    const col = x => x > 0.0005 ? '--up' : x < -0.0005 ? '--dn' : '--mu';
    const max = Math.max(...rows.map(b => Math.abs(b.mt_area)), 1e-9);
    return `<div class="ov"><table class="bk"><tr><th>What moved your harvest</th><th>Effect on your area</th><th>% of harvest</th><th class="bkbar"></th></tr>` +
      rows.map(b => `<tr title="${esc(b.note)}"><td>${b.icon} ${esc(b.label)}<br><span class="mu" style="font-size:.72rem">${esc(b.note)}</span></td>
        <td style="color:var(${col(b.mt_area)})"><b>${sg(b.mt_area, 2)} MT</b></td>
        <td style="color:var(${col(b.pct)})">${sg(b.pct, 2)}%</td>
        <td class="bkbar"><i style="width:${Math.round(Math.abs(b.mt_area) / max * 100)}%;background:var(${col(b.mt_area)})"></i></td></tr>`).join('') +
      '</table></div>';
  }

  function renderCards(cards, note, comb) {
    const combined = comb ? `<div class="dc ${comb.cls} ${S.selected == 4 ? 'on' : ''}" data-i="4" tabindex="0" role="button" aria-pressed="${S.selected == 4}">
      <div class="sh"><b>${comb.icon} ${esc(comb.name)}</b></div><span class="bd">${esc(comb.sub)}</span>
      <div class="big">${sg(comb.pct)}%</div><div class="sm mu">palay vs average</div>
      <div class="sm">Low-year chance <b>${fmt(comb.low_year * 100)}%</b> <span class="mu">(base ${fmt(comb.baseline_low_year * 100)}%)</span></div>
      <div class="sm mu">Every slider${comb.typhoon ? ' and the ' + esc(comb.typhoon.toLowerCase()) : ''} counts; the rain–temperature overlap is counted once.</div></div>` : '';
    $('#cards').innerHTML = combined + cards.map(c => `<div class="dc ${c.cls} ${c.index == S.selected ? 'on' : ''}" data-i="${c.index}" tabindex="0" role="button" aria-pressed="${c.index == S.selected}">
      <div class="sh"><b>${c.icon} ${esc(c.name)}</b></div><span class="bd">${c.strength}</span>
      <div class="big">${sg(c.pct)}%</div><div class="sm mu">palay vs average</div>
      <div class="sm">Low-year chance <b>${fmt(c.low_year * 100)}%</b> <span class="mu">(base ${fmt(c.baseline_low_year * 100)}%)</span></div>
      <div class="sm mu">r = ${fmt(c.r, 3)}, p = ${fmt(c.p, 3)}<br>Out-of-sample R² = ${fmt(c.cv_r2, 2)}${c.cv_note}</div></div>`).join('');
    $('#sumn').textContent = note;
  }

  /* ------------------------------------------------- presets, replay, sweep */
  async function preset(which) {
    stopSweep();
    try {
      const p = await API.preset(which);
      S.linked = $('#lk').checked = false;
      slider(1).disabled = false;
      const t = storm();
      if (which.name == 'reset' || which.year) setTyphoon('none', false);   // back to the paper's cyclone sliders
      else if (t) {                                       // storm mode: keep the storm, "Stormy" makes it worse
        const w = +slider(2).value, c = +slider(3).value;
        p.values[2] = which.name == 'stormy' ? Math.min(t.wind_max, w + 20) : w;
        p.values[3] = which.name == 'stormy' ? Math.min(S.stormMax, c + 1) : c;
      }
      p.values.forEach((x, i) => {
        const e = slider(i);
        if (x < +e.min) e.min = x;
        if (x > +e.max) e.max = x;
        e.value = x;
        band(i);
      });
      // in the combined view every input already counts, so stay there; otherwise follow the preset
      if (S.selected != 4 && p.selected !== null && p.selected !== undefined) S.selected = p.selected;
      syncSliderText();
      request({snap: true});
    } catch (e) { /* shown by api.js */ }
  }

  let sweepRaf = 0;
  function stopSweep() {
    if (sweepRaf) {
      cancelAnimationFrame(sweepRaf);
      sweepRaf = 0;
      $('#sw').textContent = '▶ Sweep once (slow)';
      request();                                   // final full-precision result
    }
  }
  function sweep() {
    if (sweepRaf) { stopSweep(); return; }
    const i = S.selected == 4 ? 0 : S.selected, d = S.models && S.models.drivers[i];   // combined view sweeps rainfall
    if (!d) return;
    $('#sw').textContent = '■ Stop';
    const t0 = performance.now(), DUR = 16000;
    const step = now => {
      const p = Math.min(1, (now - t0) / DUR);
      slider(i).value = d.lo + (d.hi - d.lo) * p;
      syncSliderText();
      request({fast: true});
      if (p < 1) sweepRaf = requestAnimationFrame(step);
      else stopSweep();
    };
    sweepRaf = requestAnimationFrame(step);
  }

  /* ------------------------------------------------- data table, paper check, re-roll */
  function renderTable(t) {
    const head = '<tr>' + t.columns.map(c => `<th>${esc(c)}</th>`).join('') + '</tr>';
    $('#dt').innerHTML = head + t.rows.map((r, i) => `<tr><td>${r[0]}</td>` +
      [1, 2, 3, 4, 5].map(c => `<td><input type="number" step="any" value="${r[c]}" data-r="${i}" data-c="${c}" aria-label="${esc(t.columns[c])} ${r[0]}"></td>`).join('') +
      '</tr>').join('');
  }

  function renderVerification(rows) {
    const cell = (q, d) => `${q.paper} | ${fmt(q.here, d)}${q.ok ? ' ✓' : ''}`;
    $('#vf').innerHTML = '<tr><th>Driver</th><th>r (paper | here)</th><th>p</th><th>Slope</th><th>CV-R²</th><th>Baseline low-year %</th></tr>' +
      rows.map(r => `<tr><td>${esc(r.driver)}</td><td>${cell(r.r, 3)}</td><td>${cell(r.p, 3)}</td>` +
        `<td>${fmt(r.slope.paper, 1)} | ${fmt(r.slope.here, 1)}${r.slope.ok ? ' ✓' : ''}</td>` +
        `<td>${cell(r.cv_r2, 2)}</td><td>${cell(r.baseline_low_year, 0)}</td></tr>`).join('');
  }

  /* After the data or the random draws change: new models, ranges and paper check. */
  function applySnapshot(snap, resetSliders) {
    S.models = snap.models;
    S.ranges = snap.ranges;
    $('#rrt').textContent = fmt(snap.models.r_rt, 2);
    renderVerification(snap.verification);
    if (resetSliders) {                       // like the original: back to the new averages, link off
      S.linked = $('#lk').checked = false;
      initSliders(false);
    } else initSliders(true);
    request({snap: true});
  }

  const editTimers = {};                     // one timer per cell, so quick edits in several cells all reach Python
  function bindModelSection() {
    $('#dt').addEventListener('input', e => {
      const t = e.target;
      if (!t.dataset.r) return;
      const v = parseFloat(t.value);
      if (!isFinite(v)) return;
      const key = t.dataset.r + ':' + t.dataset.c;
      clearTimeout(editTimers[key]);
      editTimers[key] = setTimeout(async () => {
        delete editTimers[key];
        stopSweep();
        try {
          const snap = await API.editData(+t.dataset.r, +t.dataset.c, v, S.extended);
          t.classList.remove('bad');
          applySnapshot(snap, true);
        } catch (err) {
          t.classList.add('bad');             // Python refused the value (model cannot be fitted)
        }
      }, 350);
    });
    $('#dr').addEventListener('click', async () => {
      stopSweep();
      try {
        const snap = await API.restoreData(S.extended);
        renderTable(snap.table);
        applySnapshot(snap, true);
      } catch (e) { /* shown by api.js */ }
    });
    $('#rs').addEventListener('click', async () => {
      try { applySnapshot(await API.reroll(S.extended), false); } catch (e) { /* shown by api.js */ }
    });
  }

  /* ------------------------------------------------- tropical cyclone dropdown */
  function buildTyphoons(list, sources, maxHits) {
    S.typhoons = list;
    if (maxHits) S.stormMax = maxHits;
    $('#ty').innerHTML = list.map(t => `<option value="${t.key}">${t.icon} ${esc(t.name)}${t.key != 'none' ? ' (' + esc(t.wind_range) + ')' : ''}</option>`).join('');
    $('#tys').innerHTML = (sources || []).map(x => `<li>${esc(x)}</li>`).join('');
    $('#ty').addEventListener('change', e => {
      stopSweep();
      setTyphoon(e.target.value);
      if (S.typhoon != 'none') S.selected = 4;      // a storm only shows in the combined view
      request({snap: true});
    });
    setTyphoon('none');
  }
  /* Switch the cyclone sliders into or out of storm mode.
   * restore = true: going back to "none" puts the wind and frequency back where they were. */
  function setTyphoon(key, restore = true) {
    const was = storm();
    S.typhoon = key;
    $('#ty').value = key;
    const t = storm(), w = slider(2), c = slider(3);
    if (t) {
      if (!was) S.season = {w: +w.value, c: +c.value};
      w.min = t.wind_min; w.max = t.wind_max; w.step = 1; w.value = t.wind_kmh;
      c.min = 0; c.max = S.stormMax; c.step = 1;
      c.value = was ? Math.round(+c.value) : 1;          // a new storm starts at 1 hit
    } else if (was) {
      [2, 3].forEach(i => {
        const r = S.ranges[i], e = slider(i);
        e.step = 'any'; e.min = r.min; e.max = r.max;
        const back = restore && S.season ? (i == 2 ? S.season.w : S.season.c) : r.mean;
        if (back < r.min) e.min = back;
        if (back > r.max) e.max = back;
        e.value = back;
      });
      S.season = null;
    }
    band(2); band(3);
    syncSliderText();
    const info = S.typhoons.find(x => x.key == key);
    if (!info) return;
    $('#tyh').innerHTML = info.key == 'none' ? esc(info.description)
      : `${esc(info.description)}<br><b>Per hit:</b> +${fmt(info.rain_mm)} mm rain and ${fmt(info.loss_low)}–${fmt(info.loss_high)}% of the crop destroyed (more at stronger winds). ` +
        `Set the wind and the number of hits with the two sliders below. Shown in 🌐 All inputs combined.`;
  }

  /* ------------------------------------------------- tabs */
  function showTab(t) {
    S.tab = t;
    document.querySelectorAll('#tabs button').forEach(b => {
      const on = b.dataset.t == t;
      b.classList.toggle('on', on);
      b.setAttribute('aria-selected', on);
    });
    document.querySelector('.grid').style.display = t == 'sim' ? '' : 'none';
    $('#hist').style.display = t == 'hist' ? '' : 'none';
    $('#wx').style.display = t == 'wx' ? '' : 'none';
    if (t != 'sim') stopSweep();
    if (t == 'sim') {
      setTimeout(() => {                       // canvases have a size only once visible
        const m = mods();
        if (m.Charts) m.Charts.redraw();
        if (m.RiceField) m.RiceField.grow();
        dispatchEvent(new Event('resize'));
      }, 30);
    }
    document.dispatchEvent(new CustomEvent('cn:tab', {detail: {tab: t}}));
  }

  /* ------------------------------------------------- start */
  async function start() {
    $('#tabs').addEventListener('click', e => {
      const b = e.target.closest('button');
      if (b) showTab(b.dataset.t);
    });
    showTab('hist');                           // historical tab is open on load (it loads its own data)

    let init;
    try {
      init = await API.init(false);
    } catch (e) {
      return;                                  // api.js shows "Cannot reach the Python server"
    }
    S.drivers = init.drivers;
    S.ranges = init.ranges;
    S.presets = init.presets;
    S.years = init.years;
    S.models = init.models;
    S.selected = init.defaults.selected;

    buildSliders();
    buildTyphoons(init.typhoons, init.typhoon_sources, init.storm_max_hits);
    initSliders(false);
    $('#rrt').textContent = fmt(init.models.r_rt, 2);
    $('#ra').value = init.defaults.area_ha;
    $('#ry').value = init.defaults.yield_t_ha;
    bindCrop();

    $('#yr').innerHTML = '<option value="">Replay a past year…</option>' + S.years.map(y => `<option>${y}</option>`).join('');
    $('#yr').addEventListener('change', e => { if (e.target.value) preset({year: +e.target.value}); e.target.value = ''; });
    ['reset', 'dry', 'wet', 'hotter', 'stormy'].forEach((name, i) => $('#b' + i).addEventListener('click', () => preset({name})));
    $('#sw').addEventListener('click', sweep);

    $('#lk').addEventListener('change', e => {
      S.linked = e.target.checked;
      slider(1).disabled = S.linked;
      syncSliderText();
      request();
    });
    $('#ex').addEventListener('change', async e => {
      S.extended = e.target.checked;
      try {
        const r = await API.ranges(S.extended);
        S.ranges = r.ranges;
        initSliders(true);
        request();
      } catch (err) { e.target.checked = S.extended = !S.extended; }
    });
    $('#lc').addEventListener('change', e => { S.local = e.target.checked; request(); });

    $('#cards').addEventListener('click', e => { const c = e.target.closest('.dc'); if (c) select(+c.dataset.i); });
    $('#cards').addEventListener('keydown', e => {
      const c = e.target.closest('.dc');
      if (c && (e.key == 'Enter' || e.key == ' ')) { e.preventDefault(); select(+c.dataset.i); }
    });
    DRAG_END.forEach(ev => addEventListener(ev, () => {
      if (S.dragging) { S.dragging = false; request(); }
    }));

    const t = await API.data(false).catch(() => null);
    if (t) renderTable(t.table);
    renderVerification(init.verification);
    bindModelSection();

    S.result = init.result;
    apply(init.result, true);
  }

  /* Select what the header, map, histogram and rice field follow: 0–3 one driver, 4 all inputs combined. */
  function select(i) {
    if (i < 0 || i > 4) return;
    S.selected = i;
    request({snap: true});
  }

  document.addEventListener('DOMContentLoaded', start);

  return {
    select,
    request,
    showTab,
    stopSweep,
    get state() { return S; },
    get result() { return S.result; },
    get models() { return S.models; },
    get drivers() { return S.drivers; },
  };
})();