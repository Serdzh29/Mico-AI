/* First arrival: peach-and-champagne fireworks, then a shower of paper ribbons.
   Isolated from the ongoing snow and from the site's navigation. */
(() => {
  'use strict';
  const motion = matchMedia('(prefers-reduced-motion: reduce)');
  const nav = performance.getEntriesByType('navigation')[0]?.type;
  if (motion.matches || nav === 'back_forward') return;
  if (nav !== 'reload' && document.referrer && new URL(document.referrer).origin === location.origin) return;

  const canvas = document.createElement('canvas');
  canvas.id = 'micoWelcome';
  canvas.setAttribute('aria-hidden', 'true');
  canvas.style.cssText = 'position:fixed;inset:0;width:100%;height:100%;display:block;z-index:9999;pointer-events:none;user-select:none;contain:strict';
  const ctx = canvas.getContext('2d');
  if (!ctx) return;

  const palette = ['#ffaf84', '#ffd49c', '#fff0d6', '#efa594'];
  const tau = 2 * Math.PI, duration = 3700;
  const range = (a, b) => a + Math.random() * (b - a);
  const choose = a => a[Math.floor(Math.random() * a.length)];
  let w, h, small, scale, raf = 0, start = null, last = -Infinity;
  let bursts, ribbons;

  function resize() {
    w = Math.max(1, document.documentElement.clientWidth);
    h = Math.max(1, innerHeight);
    small = w < 640;
    scale = Math.min(devicePixelRatio || 1, 1.5, Math.sqrt(2000000 / (w * h)));
    canvas.width = Math.max(1, Math.round(w * scale));
    canvas.height = Math.max(1, Math.round(h * scale));
    ctx.setTransform(scale, 0, 0, scale, 0, 0);
    ctx.lineCap = 'round';
  }

  function makeBurst(t, x, y, radius, colour, inner) {
    const count = small ? 22 : 34, rays = [], offset = range(0, tau);
    for (let i = 0; i < count; i++) {
      const angle = offset + tau * (i + range(-.17, .17)) / count;
      const len = radius * range(.77, 1.16) * (inner && i % 3 === 0 ? .58 : 1);
      rays.push({dx: Math.cos(angle) * len, dy: Math.sin(angle) * len,
        life: range(.84, 1.23), width: range(1, 1.9), colour: i % 5 ? colour : palette[2]});
    }
    return {t, x, y, rays};
  }

  function drawBurst(b, time, size) {
    const age = time - b.t, x = w * b.x, y = h * b.y;
    if (age < -.41 || age > 1.25) return;
    if (age < 0) {
      // A small rising comet leads each bloom: never a flash or a white screen.
      const p = (age + .41) / .41, dir = b.x < .5 ? -1 : 1;
      const sx = x + dir * 17 * size * (1 - p);
      const sy = y + 80 * size * (1 - p) * (1 - p);
      ctx.globalAlpha = .74 * Math.min(1, p * 4);
      ctx.strokeStyle = palette[1]; ctx.lineWidth = 1.7;
      ctx.beginPath(); ctx.moveTo(sx, sy); ctx.lineTo(sx + dir * 2, sy + 9 * size); ctx.stroke();
      return;
    }
    for (const ray of b.rays) {
      const p = age / ray.life;
      if (p >= 1) continue;
      const front = 1 - (1 - p) ** 2.3;
      const tailP = Math.max(0, p - .14 * (1 - p) - .04);
      const tail = 1 - (1 - tailP) ** 2.3;
      const px = x + ray.dx * front * size;
      const py = y + (ray.dy * front + 25 * p * p) * size;
      ctx.globalAlpha = Math.min(1, p * 18) * (1 - p ** 1.55) * .94;
      ctx.strokeStyle = ray.colour; ctx.lineWidth = ray.width * (1.1 - .28 * p);
      ctx.beginPath();
      ctx.moveTo(x + ray.dx * tail * size, y + (ray.dy * tail + 25 * tailP ** 2) * size);
      ctx.lineTo(px, py); ctx.stroke();
      if (ray.width > 1.5) {
        ctx.fillStyle = palette[2]; ctx.fillRect(px - .8, py - .8, 1.6, 1.6);
      }
    }
  }

  function drawPaper(r, time) {
    const t = time - r.delay;
    if (t < 0) return;
    const x = w * r.x + r.drift * t + Math.sin(r.phase + t * 2.5) * 13;
    const y = -12 + r.speed * t + 8 * t * t;
    if (x < -12 || x > w + 12 || y > h + 12) return;
    ctx.save();
    ctx.translate(x, y); ctx.rotate(r.angle + r.spin * t);
    ctx.globalAlpha = .85 * Math.min(1, t * 6, Math.max(0, (3.7 - time) / .72));
    ctx.fillStyle = r.colour;
    const half = r.width * (.25 + .75 * Math.abs(Math.sin(r.phase + t * 3.1))) / 2;
    ctx.beginPath(); ctx.moveTo(-half, -r.len / 2); ctx.lineTo(half, -r.len / 2 + 1.6);
    ctx.lineTo(half, r.len / 2); ctx.lineTo(-half, r.len / 2 - 1.6); ctx.closePath(); ctx.fill();
    ctx.restore();
  }

  function finish() {
    cancelAnimationFrame(raf);
    removeEventListener('resize', resize);
    removeEventListener('pagehide', finish);
    document.removeEventListener('visibilitychange', visibility);
    motion.removeEventListener('change', preference);
    canvas.remove(); canvas.width = canvas.height = 0;
  }
  function preference() { if (motion.matches) finish(); }
  function visibility() {
    if (document.hidden) { if (canvas.isConnected) finish(); }
    else if (!canvas.isConnected) launch();
  }
  function paint(now) {
    if (start === null) start = now;
    if (now - start >= duration || document.hidden || motion.matches) { finish(); return; }
    if (now - last >= 1000 / 40 - 1) {
      last = now;
      ctx.clearRect(0, 0, w, h);
      const t = (now - start) / 1000, size = Math.min(1.22, w / 650, h / 500);
      for (const burst of bursts) drawBurst(burst, t, size);
      for (const ribbon of ribbons) drawPaper(ribbon, t);
    }
    raf = requestAnimationFrame(paint);
  }
  function launch() {
    resize();
    bursts = [
      makeBurst(.39, small ? .19 : .14, .28, 92, palette[1], true),
      makeBurst(.85, small ? .81 : .84, .22, 115, palette[0], false),
      makeBurst(1.64, small ? .26 : .23, .16, 86, palette[3], false),
      makeBurst(2.18, small ? .77 : .88, .46, 102, palette[1], true)
    ];
    ribbons = Array.from({length: small ? 30 : 68}, () => ({
      x: Math.random(), phase: range(0, tau), delay: range(.05, 1.36),
      speed: range(68, 144), drift: range(-28, 28), len: range(5, 10), width: range(2, 4),
      angle: range(0, tau), spin: range(-3, 3), colour: choose(palette)
    }));
    document.body.append(canvas);
    addEventListener('resize', resize, {passive: true});
    raf = requestAnimationFrame(paint);
  }
  addEventListener('pagehide', finish, {once: true});
  document.addEventListener('visibilitychange', visibility);
  motion.addEventListener('change', preference);
  if (!document.hidden) launch();
})();
