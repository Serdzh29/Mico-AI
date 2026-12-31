/* Mico's original winter particles, shared across every page. Decorative only.
   One viewport overlay, no cookies, device data or application state. */
(() => {
  'use strict';
  if (window.__micoSnowOn || !document.body) return;
  window.__micoSnowOn = true;

  const reduced = window.matchMedia('(prefers-reduced-motion: reduce)');
  // CSS hides the layer immediately even if a media-query event is queued.
  const motionStyle = document.createElement('style');
  motionStyle.textContent = '@media(prefers-reduced-motion:reduce){canvas#micoSnow{display:none!important}}';
  document.head.append(motionStyle);
  const c = document.createElement('canvas');
  c.id = 'micoSnow';
  c.setAttribute('aria-hidden', 'true');
  c.style.cssText = 'position:fixed;inset:0;width:100vw;height:100vh;pointer-events:none;z-index:9998;display:block;user-select:none;contain:strict;';

  const ctx = c.getContext('2d');
  if (!ctx) return;

  let dpr = 1, W = 0, H = 0, flakes = [];
  let raf = 0, last = 0, pagePaused = false;
  const running = () => !reduced.matches && !document.hidden && !pagePaused;

  function resize() {
    dpr = Math.min(window.devicePixelRatio || 1, 2);
    W = window.innerWidth;
    H = window.innerHeight;
    const width = Math.round(W * dpr), height = Math.round(H * dpr);
    if (c.width !== width || c.height !== height) {
      c.width = width;
      c.height = height;
    }
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    // Original density, particle geometry, colours and fall speed.
    const n = Math.max(42, Math.min(92, Math.round(W / 18)));
    while (flakes.length < n) flakes.push(mk(true));
    if (flakes.length > n) flakes.length = n;
  }

  function mk(randY) {
    const big = Math.random() < 0.22;
    return {
      x: Math.random() * W,
      y: randY ? Math.random() * H : -12 - Math.random() * 40,
      r: big ? 2.1 + Math.random() * 1.6 : 0.9 + Math.random() * 1.35,
      vy: big ? 0.42 + Math.random() * 0.48 : 0.24 + Math.random() * 0.42,
      vx: (Math.random() - 0.5) * 0.22,
      ph: Math.random() * Math.PI * 2,
      sw: 0.18 + Math.random() * 0.4,
      a: big ? 0.48 + Math.random() * 0.32 : 0.25 + Math.random() * 0.38,
      star: big && Math.random() < 0.55,
      rot: Math.random() * Math.PI,
      rv: (Math.random() - 0.5) * 0.015
    };
  }

  function drawStar(x, y, r, rot, a) {
    ctx.save();
    ctx.translate(x, y);
    ctx.rotate(rot);
    ctx.strokeStyle = 'rgba(255,248,242,' + a.toFixed(3) + ')';
    ctx.lineWidth = 0.85;
    ctx.lineCap = 'round';
    ctx.beginPath();
    for (let i = 0; i < 3; i++) {
      const ang = i * Math.PI / 3, dx = Math.cos(ang) * r, dy = Math.sin(ang) * r;
      ctx.moveTo(-dx, -dy);
      ctx.lineTo(dx, dy);
    }
    ctx.stroke();
    ctx.restore();
  }

  function draw(dt) {
    ctx.clearRect(0, 0, W, H);
    for (let i = 0; i < flakes.length; i++) {
      const f = flakes[i];
      f.ph += dt * 0.95;
      f.y += f.vy * 60 * dt;
      f.x += (f.vx + Math.sin(f.ph) * f.sw) * 60 * dt;
      f.rot += f.rv * 60 * dt;

      if (f.y > H + 16) { flakes[i] = mk(false); continue; }
      if (f.x < -14) f.x = W + 12;
      else if (f.x > W + 14) f.x = -12;

      if (f.star) drawStar(f.x, f.y, f.r * 1.5, f.rot, f.a);
      else {
        ctx.fillStyle = 'rgba(255,248,242,' + f.a.toFixed(3) + ')';
        ctx.beginPath();
        ctx.arc(f.x, f.y, f.r, 0, Math.PI * 2);
        ctx.fill();
      }
    }
  }

  function frame(now) {
    raf = 0;
    if (!running()) return;
    // Match the original 60 Hz look on high-refresh panels without doubling
    // the full-screen redraw work alongside the living Mico and scroll motion.
    const elapsed = now - last;
    if (elapsed >= 13) {
      last = now;
      draw(Math.min(0.05, elapsed / 1000));
    }
    raf = requestAnimationFrame(frame);
  }

  function stop() {
    if (raf) cancelAnimationFrame(raf);
    raf = 0;
    last = 0;
  }

  function update() {
    if (reduced.matches) {
      stop();
      if (c.isConnected) {
        c.remove();
        c.width = c.height = 0; // release the full-screen backing store
      }
      return;
    }
    if (!running()) { stop(); return; }
    if (!c.isConnected) document.body.append(c);
    if (!raf) {
      resize();
      draw(0);
      last = performance.now();
      raf = requestAnimationFrame(frame);
    }
  }

  addEventListener('resize', () => {
    if (!running() || !c.isConnected) return;
    resize();
    draw(0);
  }, {passive:true});
  document.addEventListener('visibilitychange', update);
  addEventListener('pagehide', () => { pagePaused = true; stop(); });
  addEventListener('pageshow', () => { pagePaused = false; update(); });
  if (reduced.addEventListener) reduced.addEventListener('change', update);
  else if (reduced.addListener) reduced.addListener(update);
  update();
})();
