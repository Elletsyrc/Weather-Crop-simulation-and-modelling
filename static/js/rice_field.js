/* rice_field.js: the animated rice field (#rc) in the climate simulator tab.
 *
 * Python (simulator/yield_calc.py → rice_field()) decides the targets:
 *   level      plant height and health, 0.5–1.6 (1 = average year)
 *   extremity  how unusual the driver value is, −1.5…+1.5 (drives rain, sun, wind, haze)
 *   pct        % change in palay, harvest_mt, area_ha, caption
 * This file only animates towards them.
 *
 *   RiceField.update(riceField, selected)   new targets; short 1 s transition
 *   RiceField.grow()                        replant and grow from zero (3.2 s)
 *   RiceField.draw()                        redraw the current frame (on resize)
 */
'use strict';

const RiceField = (() => {
  const RC = {lv: 1, tg: 1, e: 0, pct: 0, gp: 1, hv: 0, htg: 0, tf: 0, ar: 0, sel: 0, vis: 0, storm: 0, first: true};
  let raf = 0;
  const DRIVER_NAMES = ['rainfall', 'mean temperature', 'cyclone wind speed', 'cyclone frequency', 'all inputs combined'];
  const STORMS = ['', 'tropical depression', 'tropical storm', 'typhoon', 'super typhoon'];

  /* Repeatable pseudo-random number for a plant or a raindrop (same pattern every frame). */
  const H = (a, b) => { const x = Math.sin(a * 127.1 + b * 311.7) * 43758.5453; return x - Math.floor(x); };

  function update(rf, selected) {
    if (!rf) return;
    RC.tg = rf.level;
    RC.e = rf.extremity;
    RC.pct = rf.pct;
    RC.ar = rf.area_ha;
    RC.htg = rf.harvest_mt;
    RC.sel = selected;
    RC.vis = rf.visual !== undefined ? rf.visual : Math.min(selected, 3);   // which weather to draw
    RC.storm = rf.storm || 0;                                              // 0 none … 4 super typhoon
    const cap = $('#rcap');
    if (cap) cap.textContent = rf.caption;
    if (RC.first) {            // first data: start fully grown, no animation
      RC.first = false;
      RC.lv = RC.tg;
      RC.hv = RC.htg;
      draw();
      return;
    }
    go(false);
  }

  /* seed = true: replant from zero and grow for 3.2 s; false: ease to the new targets in 1 s. */
  function go(seed) {
    cancelAnimationFrame(raf);
    const rm = matchMedia('(prefers-reduced-motion:reduce)').matches;
    const l0 = seed ? RC.tg : RC.lv, g0 = seed ? 0 : RC.gp, h0 = seed ? 0 : RC.hv;
    const dur = rm ? 0 : seed ? 3200 : 1000, t0 = performance.now();
    const step = now => {
      const p = dur ? Math.min(1, (now - t0) / dur) : 1, e = 1 - Math.pow(1 - p, 3);
      RC.lv = l0 + (RC.tg - l0) * e;
      RC.gp = g0 + (1 - g0) * e;
      RC.hv = h0 + (RC.htg - h0) * e;
      if (p < 1) RC.tf = (now - t0) / 1000;
      draw(RC.tf);
      if (p < 1) raf = requestAnimationFrame(step);
    };
    raf = requestAnimationFrame(step);
  }

  function draw(t = RC.tf) {
    const c = $('#rc');
    if (!c || !c.clientWidth) return;
    const {g, w, h} = setupCanvas(c), lv = RC.lv, gp = RC.gp, e = RC.e;
    const k = Math.max(0, Math.min(1, (e + 1) / 2)), Fi = RC.vis, hor = h * 0.5, St = RC.storm;

    /* sky: colour depends on the selected driver and how extreme it is */
    const top = [`hsl(205,45%,${80 - 38 * k}%)`, `hsl(${205 - 170 * k},60%,${78 - 6 * k}%)`,
                 `hsl(210,25%,${82 - 35 * k}%)`, `hsl(215,20%,${80 - 40 * k}%)`][Fi];
    const sk = g.createLinearGradient(0, 0, 0, hor);
    sk.addColorStop(0, top);
    sk.addColorStop(1, `hsl(${Fi == 1 ? 50 : 200},40%,88%)`);
    g.fillStyle = sk;
    g.fillRect(0, 0, w, hor + 2);
    if (St) { g.fillStyle = `rgba(35,40,52,${0.13 * St})`; g.fillRect(0, 0, w, hor + 2); }   // storm clouds darken the sky

    /* sun */
    const sr = Fi == 1 ? 14 + 24 * k : 16, sa = Fi == 1 ? 1 : 1 - 0.75 * k;
    const gl = g.createRadialGradient(w * 0.85, h * 0.14, 2, w * 0.85, h * 0.14, sr * 2.6);
    gl.addColorStop(0, `rgba(255,220,90,${0.9 * sa})`);
    gl.addColorStop(1, 'rgba(255,220,90,0)');
    g.fillStyle = gl;
    g.fillRect(w * 0.85 - sr * 3, h * 0.14 - sr * 3, sr * 6, sr * 6);
    g.fillStyle = `rgba(255,205,60,${sa})`;
    g.beginPath(); g.arc(w * 0.85, h * 0.14, sr, 0, 7); g.fill();

    /* clouds drifting */
    const nc = St ? 4 + 2 * St : Fi == 1 ? 1 : 2 + Math.round(4 * k);
    for (let i = 0; i < nc; i++) {
      const cx = ((H(i, 5) * w + t * (8 + i * 3)) % (w + 120)) - 60, cy = h * (0.08 + 0.22 * H(i, 6));
      g.fillStyle = `rgba(${Fi == 1 ? 240 : 90},${Fi == 1 ? 240 : 100},${Fi == 1 ? 240 : 115},${Fi == 1 ? 0.55 : 0.35 + 0.4 * k})`;
      [[0, 0, 46, 16], [-30, 6, 30, 12], [32, 5, 34, 12]].forEach(q => {
        g.beginPath(); g.ellipse(cx + q[0], cy + q[1], q[2], q[3], 0, 0, 7); g.fill();
      });
    }

    /* paddy field and water lines */
    const gr = g.createLinearGradient(0, hor, 0, h);
    gr.addColorStop(0, 'hsl(95,35%,30%)');
    gr.addColorStop(1, 'hsl(30,35%,24%)');
    g.fillStyle = gr;
    g.fillRect(0, hor, w, h - hor);
    g.fillStyle = 'rgba(140,190,220,.22)';
    for (let i = 0; i < 5; i++) g.fillRect(0, hor + (h - hor) * (0.12 + i * 0.2), w, 3);

    /* rice plants */
    /* a storm bends the plants harder; typhoons flatten them (lodging) */
    const wind = St ? 0.1 + 0.08 * St : Fi == 2 ? 0.06 + 0.2 * k : Fi == 3 ? 0.05 + 0.14 * k : 0.05;
    const lean = St ? 0.06 * St : Fi == 2 || Fi == 3 ? 0.1 * k : 0;
    const health = Math.max(0, Math.min(1, (lv - 0.7) / 0.6)), hue = 52 + health * 68;
    const dens = Math.min(1, Math.max(0.22, lv * 0.85)), gh = Math.pow(Math.max(0.45, Math.min(1.45, lv)), 1.2);
    const RW = 5, CL = 18;

    const plant = (x, by, s, r, cc) => {
      const gs = Math.max(0, Math.min(1, (dens * gp - H(r, cc)) / 0.12));
      if (gs <= 0) return;
      const ht = h * 0.3 * s * gh * gs * (0.25 + 0.75 * gp), til = lv > 1.1 ? 4 : lv > 0.8 ? 3 : 2;
      const sw = Math.sin(t * 1.7 + cc * 0.5 + r * 0.9) * wind * ht + lean * ht;
      for (let j = 0; j < til; j++) {
        const ox = (j - (til - 1) / 2) * 7 * s, tx = x + ox + sw * (1 + j * 0.15) + (j - 1) * 5 * s, ty = by - ht * (1 - 0.07 * j);
        g.strokeStyle = `hsl(${hue},55%,${34 + health * 6}%)`;
        g.lineWidth = Math.max(1, 2.2 * s);
        g.beginPath(); g.moveTo(x + ox, by); g.quadraticCurveTo(x + ox + sw * 0.3, by - ht * 0.6, tx, ty); g.stroke();
        g.lineWidth = Math.max(1, 1.6 * s);
        g.strokeStyle = `hsl(${hue},58%,${40 + health * 8}%)`;
        [0.45, 0.7].forEach((q, m) => {
          const lx = x + ox + sw * q * 0.5, ly = by - ht * q, d = (m ? -1 : 1) * (ht * 0.34);
          g.beginPath(); g.moveTo(lx, ly); g.quadraticCurveTo(lx + d * 0.7, ly - ht * 0.12, lx + d, ly + ht * 0.1); g.stroke();
        });
        if (gs > 0.5 && gp > 0.6) {          // grain heads
          const ng = Math.round(3 + 6 * Math.max(0.5, Math.min(1.4, lv)));
          g.fillStyle = `hsl(${44 - (1 - health) * 6},${55 + health * 30}%,${64 - health * 8}%)`;
          for (let q = 0; q < ng; q++) {
            const a = q / ng, px = tx + Math.sin(a * 2.2) * ht * 0.16 + a * ht * 0.1, py = ty + a * ht * 0.28;
            g.beginPath(); g.ellipse(px, py, Math.max(1.1, 2.6 * s), Math.max(1.6, 3.6 * s), 0.5, 0, 7); g.fill();
          }
        }
      }
    };
    for (let r = 0; r < RW; r++) {
      const s = 0.55 + 0.17 * r, by = hor + (h - hor) * (0.22 + 0.18 * r);
      for (let cc = 0; cc < CL; cc++) {
        const x = ((cc + 0.5 + (r % 2 ? 0.5 : 0)) / CL) * w + (H(r, cc + 9) - 0.5) * 12;
        plant(x, by, s, r, cc);
      }
    }

    /* dashed "average year" height line */
    const s4 = 0.55 + 0.17 * 4, y4 = hor + (h - hor) * (0.22 + 0.18 * 4) - h * 0.3 * s4;
    g.setLineDash([6, 5]); g.strokeStyle = 'rgba(255,255,255,.85)'; g.lineWidth = 1.5;
    g.beginPath(); g.moveTo(0, y4); g.lineTo(w, y4); g.stroke(); g.setLineDash([]);
    g.fillStyle = 'rgba(255,255,255,.95)'; g.textAlign = 'right'; g.fillText('average year', w - 8, y4 - 4);

    /* rain (rainfall and cyclone frequency) */
    const nr = St ? Math.round(40 + 45 * St) : Fi == 0 ? Math.round(15 + 90 * k) : Fi == 3 ? Math.round(14 * k) : 0;
    g.strokeStyle = 'rgba(190,215,245,.75)'; g.lineWidth = 1.2;
    for (let i = 0; i < nr; i++) {
      const rx = (H(i, 1) * w + t * 30 * (wind * 6 + 0.3)) % w, ry = (H(i, 2) * h + t * (320 + H(i, 3) * 200)) % (h * 0.92);
      g.beginPath(); g.moveTo(rx, ry); g.lineTo(rx - 3 - wind * 30, ry + 11); g.stroke();
    }

    /* wind streaks (cyclone wind and frequency) */
    const nw = St ? Math.round(10 + 12 * St) : Fi >= 2 ? Math.round(6 + 20 * k) : 0;
    g.strokeStyle = 'rgba(255,255,255,.5)';
    for (let i = 0; i < nw; i++) {
      const wx = (H(i, 7) * w + t * (160 + H(i, 8) * 160)) % (w + 80) - 40, wy = h * (0.1 + 0.8 * H(i, 4));
      g.beginPath(); g.moveTo(wx, wy); g.lineTo(wx + 28 + 20 * k, wy + Math.sin(t * 3 + i) * 3); g.stroke();
    }

    /* heat haze (hot temperature) */
    if (Fi == 1 && k > 0.55) {
      g.strokeStyle = `rgba(255,160,60,${(k - 0.5) * 0.6})`; g.lineWidth = 2;
      for (let i = 0; i < 3; i++) {
        g.beginPath();
        for (let x = 0; x <= w; x += 8) {
          const y = hor - 6 - i * 9 + Math.sin(x * 0.05 + t * 3 + i) * 3;
          x ? g.lineTo(x, y) : g.moveTo(x, y);
        }
        g.stroke();
      }
    }

    /* label box: % change and harvest in MT */
    const cl = RC.pct > 1 ? '--up' : RC.pct < -1 ? '--dn' : '--st';
    const tx = (RC.pct >= 0 ? '▲ +' : '▼ −') + fmt(Math.abs(RC.pct), 1) + '%';
    g.fillStyle = css('--card'); g.globalAlpha = 0.85;
    g.beginPath();
    if (g.roundRect) g.roundRect(8, 8, 210, 64, 8); else g.rect(8, 8, 210, 64);
    g.fill(); g.globalAlpha = 1;
    g.fillStyle = css(cl); g.font = 'bold 20px system-ui,sans-serif'; g.textAlign = 'left'; g.fillText(tx, 16, 32);
    g.fillStyle = css('--mu'); g.font = '12px system-ui,sans-serif';
    g.fillText('palay vs average · ' + (St ? STORMS[St] : DRIVER_NAMES[RC.sel]), 16, 48);
    g.fillStyle = css('--tx');
    g.fillText(RC.ar > 0 ? 'Harvest ' + fmt(RC.hv, 2) + ' MT on ' + fmt(RC.ar, 2) + ' ha' : 'Enter area planted in section 1', 16, 64);
  }

  addEventListener('resize', () => draw());
  document.addEventListener('DOMContentLoaded', () => {
    const b = $('#rg');
    if (b) b.addEventListener('click', () => go(true));
  });

  return {update, grow: () => go(true), draw};
})();