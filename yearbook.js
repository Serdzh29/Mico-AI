/* Mico Yearbook 2026. Original MicoOrb.tsx paint path, extracted from the application. */
(function(){ "use strict";
function hexToRgb(hex) {
  const s = (hex || "#FFCFA3").replace("#", "");
  if (s.length !== 6) return [255, 207, 163];
  return [
    parseInt(s.slice(0, 2), 16),
    parseInt(s.slice(2, 4), 16),
    parseInt(s.slice(4, 6), 16)
  ];
}
function mixRgb(a, b, k) {
  return [
    Math.round(a[0] + (b[0] - a[0]) * k),
    Math.round(a[1] + (b[1] - a[1]) * k),
    Math.round(a[2] + (b[2] - a[2]) * k)
  ];
}
function rgbStr(c, a = 1) {
  return a >= 1 ? `rgb(${c[0]},${c[1]},${c[2]})` : `rgba(${c[0]},${c[1]},${c[2]},${a})`;
}
function paintMicoOriginal(ctx, size, clock, mood, heartBlend = 0, winterHat = false) {
  const canvas = { width: size, height: size };
  const pausedRef = { current: false }, stateRef = { current: "idle" }, moodRef = { current: mood }, accentRef = { current: "#FFCFA3" }, ringsOnlyRef = { current: false }, levelRef = { current: 0 }, hatRef = { current: winterHat };
  const reducedMotion = typeof window !== "undefined" && Boolean(window.matchMedia?.("(prefers-reduced-motion: reduce)").matches);
  let raf = 0;
  let smoothLevel = 0;
  let hatK = hatRef.current ? 1 : 0;
  const t0 = 0;
  let lastDraw = 0;
  let nextDraw = 0;
  let nextBlink = 1e10;
  let blinkEnd = clock % 3.15 > 2.99 ? 1e10 : -1;
  let tilt = 0, smile = 0.085, openness = 1, gazeX = 0, gazeY = 0, heart = heartBlend;
  if (mood === "happy" || mood === "love" || mood === "proud") smile = 0.13;
  if (mood === "curious") {
    tilt = 6;
    gazeX = 0.045;
  } else if (mood === "surprised") {
    openness = 1.25;
  } else if (mood === "love") openness = 0.16;
  else if (mood === "focused") {
    openness = 0.8;
    smile = 0.03;
  }
  const draw = (now) => {
    raf = 0;
    if (pausedRef.current || false) {
      return;
    }
    const st = stateRef.current;
    const frameMs = 1e3 / 120;
    if (!reducedMotion && now + 0.9 < nextDraw) {
      raf = 0;
      return;
    }
    nextDraw = !nextDraw || now - nextDraw > frameMs ? now + frameMs : nextDraw + frameMs;
    const dt = lastDraw ? Math.min(0.05, Math.max(1e-3, (now - lastDraw) / 1e3)) : 0.016;
    lastDraw = now;
    const dpr = 1;
    const w = size;
    const h = size;
    const cw = Math.round(w * dpr);
    const ch = Math.round(h * dpr);
    if (canvas.width !== cw || canvas.height !== ch) {
      canvas.width = cw;
      canvas.height = ch;
    }
    ctx.save();
    ctx.scale(dpr, dpr);
    const t = (now - t0) / 1e3;
    const target = st === "muted" ? 0 : Math.max(0, Math.min(1, levelRef.current));
    smoothLevel += (target - smoothLevel) * (1 - Math.exp(-dt * 15));
    const wantHat = hatRef.current ? 1 : 0;
    hatK += (wantHat - hatK) * (1 - Math.exp(-dt * 7.5));
    if (Math.abs(wantHat - hatK) < 4e-3) hatK = wantHat;
    const bodyCol = hexToRgb(accentRef.current);
    const pink = [255, 160, 150];
    const cream = [255, 250, 240];
    const white = [255, 255, 255];
    const cx = w * 0.5;
    const isVoice = st !== "idle";
    const dockedVoice = ringsOnlyRef.current && (isVoice || w >= 240);
    const maxR = Math.min(w, h) * 0.48;
    const R = dockedVoice ? maxR * 0.48 : isVoice ? maxR * 0.46 : Math.min(w, h) * 0.28;
    const cy0 = isVoice || dockedVoice ? h * 0.5 : h * (0.54 + 0.035 * Math.min(1, hatK));
    const face = st === "thinking" ? "thinking" : moodRef.current;
    const thinking = face === "thinking";
    const ease = 1 - Math.exp(-dt * 9);
    const concerned = ["worried", "sad", "scared", "angry", "confused"].includes(face);
    const bright = ["happy", "excited", "laugh", "love", "proud"].includes(face);
    const surprised = face === "surprised" || face === "scared";
    const closed = ["laugh", "love", "relieved", "sleepy"].includes(face);
    const raised = ["curious", "thinking", "confused"].includes(face);
    const angle = face === "curious" ? 8 : face === "confused" ? -9 : face === "shy" ? -6 : face === "proud" ? -5 : 0;
    tilt += (angle - tilt) * ease;
    smile += ((concerned ? -0.075 : bright ? 0.145 : face === "focused" ? 0 : 0.085) - smile) * ease;
    openness += ((surprised ? 1.35 : closed ? 0.14 : face === "focused" || face === "angry" ? 0.66 : 1) - openness) * ease;
    gazeX += ((thinking ? 0 : raised ? 0.065 : face === "shy" ? -0.055 : 0) - gazeX) * ease;
    gazeY += ((face === "shy" || face === "sad" ? 0.08 : thinking ? 0 : 0) - gazeY) * ease;
    heart = heartBlend;
    const bounce = face === "excited" ? Math.abs(Math.sin(t * 5)) * 0.14 : face === "laugh" ? Math.sin(t * 15) * 0.055 : face === "proud" ? 0.07 : 0;
    const breath = 1 + 0.03 * Math.sin(t * 1.6);
    const talkStretch = st === "speaking" ? 1 + smoothLevel * 0.12 : 1;
    const sx = breath * (1 + smoothLevel * 0.05);
    const sy = breath * talkStretch;
    const cy = cy0 - R * bounce - (dockedVoice ? 0 : R * 0.03 * Math.sin(t * 1.9) * (1 + smoothLevel));
    if (isVoice || dockedVoice) {
      const ringBase = dockedVoice ? maxR * 0.62 : R * 1.28;
      const span = Math.max(18, maxR - ringBase - 4);
      const hiCol = mixRgb(bodyCol, white, 0.48);
      const pulseR = ringBase + Math.sin(t * 1.8) * 1.5 + smoothLevel * 3.8;
      const haloOuter = Math.min(maxR, ringBase + span * (0.78 + smoothLevel * 0.22));
      const halo = ctx.createRadialGradient(cx, cy, ringBase * 0.68, cx, cy, haloOuter);
      const ha = st === "muted" ? 0.09 : 0.17 + smoothLevel * 0.19;
      halo.addColorStop(0, rgbStr(bodyCol, ha * 0.25));
      halo.addColorStop(0.42, rgbStr(bodyCol, ha));
      halo.addColorStop(0.75, rgbStr(bodyCol, ha * 0.22));
      halo.addColorStop(1, rgbStr(bodyCol, 0));
      ctx.fillStyle = halo;
      ctx.beginPath();
      ctx.arc(cx, cy, haloOuter, 0, Math.PI * 2);
      ctx.fill();
      if (st === "listening" || st === "heard" || st === "speaking") {
        ctx.strokeStyle = rgbStr(bodyCol, 0.14 + smoothLevel * 0.18);
        ctx.lineWidth = 4.2;
        ctx.beginPath();
        ctx.arc(cx, cy, pulseR, 0, Math.PI * 2);
        ctx.stroke();
        ctx.strokeStyle = rgbStr(hiCol, 0.44 + smoothLevel * 0.24);
        ctx.lineWidth = 1.35;
        ctx.beginPath();
        ctx.arc(cx, cy, pulseR, 0, Math.PI * 2);
        ctx.stroke();
        const glintAng = t * (st === "speaking" ? 1.5 : 0.85);
        const glintGrad = ctx.createLinearGradient(
          cx + Math.cos(glintAng) * pulseR,
          cy + Math.sin(glintAng) * pulseR,
          cx + Math.cos(glintAng + 1.6) * pulseR,
          cy + Math.sin(glintAng + 1.6) * pulseR
        );
        glintGrad.addColorStop(0, rgbStr(white, 0));
        glintGrad.addColorStop(0.5, rgbStr(white, 0.46));
        glintGrad.addColorStop(1, rgbStr(white, 0));
        ctx.strokeStyle = glintGrad;
        ctx.lineWidth = 1.75;
        ctx.lineCap = "round";
        ctx.beginPath();
        ctx.arc(cx, cy, pulseR, glintAng, glintAng + 1.6);
        ctx.stroke();
        for (let i = 0; i < 3; i++) {
          const rp = (t * 0.28 + i / 3) % 1;
          const rr = pulseR + 3 + rp * (span - 4) * (0.78 + smoothLevel * 0.22);
          const a = Math.min(1, rp / 0.18) * Math.pow(1 - rp, 1.5) * (0.22 + smoothLevel * 0.34);
          ctx.strokeStyle = rgbStr(bodyCol, a);
          ctx.lineWidth = 1.05;
          ctx.beginPath();
          ctx.arc(cx, cy, rr, 0, Math.PI * 2);
          ctx.stroke();
        }
        const bars = 40;
        const baseBarR = pulseR + 6;
        const maxBar = Math.min(16, Math.max(6, span - 10));
        for (let i = 0; i < bars; i++) {
          const ang = Math.PI * 2 * i / bars + t * 0.14;
          const w1 = 0.5 + 0.5 * Math.sin(t * 4 + i * 0.62);
          const w2 = 0.5 + 0.5 * Math.cos(t * 2.7 - i * 1.1);
          const len = 1.8 + (w1 * 0.65 + w2 * 0.35) * maxBar * (0.18 + smoothLevel * 0.85);
          const alpha = 0.16 + (w1 * 0.3 + smoothLevel * 0.7) * 0.42;
          ctx.strokeStyle = rgbStr(hiCol, Math.min(0.68, alpha));
          ctx.lineWidth = 1.35;
          ctx.lineCap = "round";
          ctx.beginPath();
          ctx.moveTo(cx + Math.cos(ang) * baseBarR, cy + Math.sin(ang) * baseBarR);
          ctx.lineTo(cx + Math.cos(ang) * (baseBarR + len), cy + Math.sin(ang) * (baseBarR + len));
          ctx.stroke();
        }
      } else if (st === "muted") {
        ctx.setLineDash([5, 6]);
        ctx.strokeStyle = rgbStr(bodyCol, 0.34);
        ctx.lineWidth = 1.35;
        ctx.beginPath();
        ctx.arc(cx, cy, ringBase + 2, 0, Math.PI * 2);
        ctx.stroke();
        ctx.setLineDash([]);
      } else {
        ctx.strokeStyle = rgbStr(bodyCol, 0.14);
        ctx.lineWidth = 3.8;
        ctx.beginPath();
        ctx.arc(cx, cy, pulseR, 0, Math.PI * 2);
        ctx.stroke();
        ctx.strokeStyle = rgbStr(hiCol, 0.42);
        ctx.lineWidth = 1.25;
        ctx.beginPath();
        ctx.arc(cx, cy, pulseR, 0, Math.PI * 2);
        ctx.stroke();
      }
    }
    if (ringsOnlyRef.current) {
      ctx.restore();
      raf = 0;
      return;
    }
    if (!isVoice) {
      ctx.fillStyle = "rgba(120, 70, 40, 0.16)";
      ctx.beginPath();
      ctx.ellipse(cx, cy0 + R * 1.18, R * 0.85 * sx, R * 0.13, 0, 0, Math.PI * 2);
      ctx.fill();
    }
    const swayDeg = tilt + Math.sin(t * 0.7) * 2.2 + smoothLevel * Math.sin(t * 2.3) * 3;
    ctx.save();
    ctx.translate(cx, cy);
    ctx.rotate(swayDeg * Math.PI / 180);
    ctx.translate(-cx, -cy);
    const mk = 0.55 + 0.45 * smoothLevel;
    const a2Amp = 0.085 + 0.025 * mk * Math.sin(t * 0.35);
    const a2Ph = 0.9 + 0.55 * mk * Math.sin(t * 0.23);
    const a3Amp = 0.062 + 0.02 * mk * Math.sin(t * 0.41 + 1);
    const a3Ph = 2.1 + 0.6 * mk * Math.sin(t * 0.31 + 2);
    const a5Ph = 0.3 * mk * Math.sin(t * 0.5);
    const rsx = R * sx;
    const rsy = R * sy;
    const buildBlobPath = () => {
      const pts = 72;
      ctx.beginPath();
      for (let i = 0; i <= pts; i++) {
        const a = i / pts * Math.PI * 2;
        const r = 1 + a2Amp * Math.sin(2 * a + a2Ph) + a3Amp * Math.sin(3 * a + a3Ph) + 0.025 * Math.sin(5 * a + a5Ph) + (thinking ? 2.5 * (0.012 * Math.sin(3 * a + t * 2) + 0.01 * Math.sin(4 * a - t * 1.6)) : 0);
        const bx = Math.cos(a) * r * 1.05;
        const by = Math.sin(a) * r * 0.98;
        const phase = a + Math.PI / 2;
        const hx = Math.sin(phase) ** 3 * 1.14;
        const hy = -(13 * Math.cos(phase) - 5 * Math.cos(2 * phase) - 2 * Math.cos(3 * phase) - Math.cos(4 * phase)) / 15 - 0.1;
        const px = cx + (bx + (hx - bx) * heart) * rsx;
        const py = cy + (by + (hy - by) * heart) * rsy;
        if (i === 0) ctx.moveTo(px, py);
        else ctx.lineTo(px, py);
      }
      ctx.closePath();
    };
    const glowCol = mixRgb(bodyCol, white, 0.55);
    buildBlobPath();
    for (const [gw, ga] of [
      [0.34, 0.06],
      [0.2, 0.09],
      [0.1, 0.13]
    ]) {
      ctx.strokeStyle = rgbStr(glowCol, ga);
      ctx.lineWidth = R * gw;
      ctx.stroke();
    }
    const bodyGrad = ctx.createRadialGradient(
      cx - R * 0.15,
      cy - R * 0.2,
      R * 0.05,
      cx,
      cy,
      R * 1.3
    );
    bodyGrad.addColorStop(0, rgbStr(mixRgb(bodyCol, cream, 0.35)));
    bodyGrad.addColorStop(0.55, rgbStr(bodyCol));
    bodyGrad.addColorStop(0.85, rgbStr(mixRgb(bodyCol, pink, 0.35)));
    bodyGrad.addColorStop(1, rgbStr(mixRgb(bodyCol, pink, 0.6)));
    buildBlobPath();
    ctx.fillStyle = bodyGrad;
    ctx.fill();
    ctx.save();
    buildBlobPath();
    ctx.clip();
    const sheen = ctx.createRadialGradient(
      cx - R * 0.45,
      cy - R * 0.6,
      0,
      cx - R * 0.45,
      cy - R * 0.6,
      R * 0.65
    );
    sheen.addColorStop(0, "rgba(255,255,255,0.52)");
    sheen.addColorStop(1, "rgba(255,255,255,0)");
    ctx.fillStyle = sheen;
    ctx.fillRect(0, 0, w, h);
    const irid = ctx.createRadialGradient(
      cx + R * 0.85,
      cy + R * 0.6,
      0,
      cx + R * 0.85,
      cy + R * 0.6,
      R * 0.7
    );
    irid.addColorStop(0, "rgba(170,240,220,0.34)");
    irid.addColorStop(1, "rgba(170,240,220,0)");
    ctx.fillStyle = irid;
    ctx.fillRect(0, 0, w, h);
    buildBlobPath();
    ctx.strokeStyle = "rgba(255,255,255,0.38)";
    ctx.lineWidth = R * 0.08;
    ctx.stroke();
    ctx.restore();
    const fx = cx - R * (0.12 - gazeX - 0.12 * heart);
    const fy = cy - R * (0.16 - gazeY - 0.12 * heart);
    if (now >= nextBlink) {
      blinkEnd = now + 135;
      nextBlink = now + 2600 + 0.26 * 2200;
    }
    const blinking = now < blinkEnd || st === "muted";
    const eyeGap = R * 0.38;
    const ew = R * 0.075;
    const eh = R * 0.105;
    ctx.fillStyle = face === "shy" || face === "love" ? "rgba(255,99,110,.48)" : "rgba(255, 120, 120, 0.24)";
    for (const sxSign of [-1, 1]) {
      ctx.beginPath();
      ctx.ellipse(fx + sxSign * R * 0.52, fy + R * 0.22, R * 0.12, R * 0.075, 0, 0, Math.PI * 2);
      ctx.fill();
    }
    for (const sxSign of [-1, 1]) {
      const ex = fx + sxSign * eyeGap + (thinking ? R * 0.04 * Math.sin(t * 2) : 0);
      const ey = fy - (thinking ? R * 0.05 : 0);
      ctx.fillStyle = "#1E1A18";
      ctx.beginPath();
      const shut = blinking || face === "playful" && sxSign === -1;
      if (!blinking && (shut || closed && face !== "sleepy")) {
        ctx.strokeStyle = "#2B2320";
        ctx.lineWidth = Math.max(1.6, R * 0.036);
        ctx.lineCap = "round";
        ctx.moveTo(ex - ew, ey);
        ctx.quadraticCurveTo(ex, ey - R * 0.09, ex + ew, ey);
        ctx.stroke();
      } else ctx.ellipse(ex, ey, ew, shut ? ew * 0.18 : eh * openness, 0, 0, Math.PI * 2);
      ctx.fill();
      if (!shut && !closed) {
        ctx.fillStyle = "#FFFFFF";
        ctx.beginPath();
        ctx.arc(ex + ew * 0.3, ey - eh * 0.3, Math.max(1, ew * 0.32), 0, Math.PI * 2);
        ctx.fill();
      }
      const by = ey - R * (surprised ? 0.3 : raised && sxSign === 1 ? 0.28 : 0.2);
      const bl = R * 0.09;
      const so = R * (face === "angry" ? -0.07 : concerned ? 0.065 : 0.01);
      const si = R * (face === "angry" ? 0.065 : concerned ? -0.05 : -5e-3);
      const curve = R * 0.045;
      ctx.strokeStyle = "#2B2320";
      ctx.lineWidth = Math.max(1.4, R * 0.024);
      ctx.lineCap = "round";
      ctx.beginPath();
      ctx.moveTo(ex + sxSign * bl, by + so);
      ctx.quadraticCurveTo(ex, by - curve, ex - sxSign * bl, by + si);
      ctx.stroke();
    }
    const my = fy + R * 0.22;
    ctx.strokeStyle = "#2B2320";
    ctx.lineWidth = Math.max(1.6, R * 0.03);
    ctx.lineCap = "round";
    if (thinking) {
      ctx.beginPath();
      ctx.moveTo(fx - R * 0.05, my + R * 0.05);
      ctx.lineTo(fx + R * 0.09, my + R * 0.03);
      ctx.stroke();
    } else if (surprised || face === "laugh" || face === "excited") {
      ctx.fillStyle = "#32201B";
      ctx.beginPath();
      ctx.ellipse(fx, my, R * (surprised ? 0.065 : 0.125), R * (surprised ? 0.095 : 0.08), 0, 0, Math.PI * 2);
      ctx.fill();
    } else if (st === "speaking" && smoothLevel > 0.08) {
      ctx.fillStyle = "#2B2320";
      ctx.beginPath();
      ctx.ellipse(fx, my + R * 0.02, R * 0.11, R * (0.05 + smoothLevel * 0.09), 0, 0, Math.PI * 2);
      ctx.fill();
    } else {
      ctx.beginPath();
      ctx.moveTo(fx - R * 0.095, my - R * 0.01);
      ctx.quadraticCurveTo(fx, my + R * smile, fx + R * 0.095, my - R * 0.01);
      ctx.stroke();
    }
    if (hatK > 0.01) {
      const pop = Math.min(1, hatK);
      const popS = pop < 1 ? 1 + (1.70158 + 1) * Math.pow(pop - 1, 3) + 1.70158 * Math.pow(pop - 1, 2) : 1;
      const sc = R * 0.8 * Math.max(0.05, popS);
      ctx.save();
      ctx.globalAlpha = Math.min(1, hatK * 3);
      ctx.translate(cx - R * 0.02, cy - R * 0.8 * sy - R * 0.3 * (1 - pop));
      ctx.rotate(8 * 0.8 * Math.PI / 180);
      ctx.scale(sc, sc);
      const baseA = [6, 24, 58, 98];
      const seg = 0.3;
      const windAmp = [4e-3, 0.011, 0.02, 0.03];
      const nodes = [[0, 0]];
      for (let i = 0; i < baseA.length; i++) {
        const a = baseA[i] * Math.PI / 180;
        const prv = nodes[nodes.length - 1];
        const wx = windAmp[i] * Math.sin(t * 2.4 + i * 0.9);
        const wy = windAmp[i] * 0.35 * Math.cos(t * 1.9 + i * 0.7);
        nodes.push([prv[0] + seg * Math.sin(a) + wx, prv[1] - seg * Math.cos(a) + wy]);
      }
      const widths = [1.16, 0.86, 0.54, 0.28, 0.05];
      const headSh = ctx.createRadialGradient(0.02, 0.14, 0, 0.02, 0.14, 0.72);
      headSh.addColorStop(0, "rgba(52, 16, 28, 0.282)");
      headSh.addColorStop(0.65, "rgba(52, 16, 28, 0.141)");
      headSh.addColorStop(1, "rgba(52, 16, 28, 0)");
      ctx.fillStyle = headSh;
      ctx.beginPath();
      ctx.ellipse(0.02, 0.16, 0.74, 0.16, 0, 0, Math.PI * 2);
      ctx.fill();
      const left = [];
      const right = [];
      for (let i = 0; i < nodes.length; i++) {
        const nxt = nodes[Math.min(i + 1, nodes.length - 1)];
        const prv = nodes[Math.max(i - 1, 0)];
        const dx = nxt[0] - prv[0];
        const dy = nxt[1] - prv[1];
        const dl = Math.hypot(dx, dy) || 1;
        const nx = -dy / dl;
        const ny = dx / dl;
        const w2 = widths[i] / 2;
        left.push([nodes[i][0] + nx * w2, nodes[i][1] + ny * w2]);
        right.push([nodes[i][0] - nx * w2, nodes[i][1] - ny * w2]);
      }
      const buildConePath = () => {
        ctx.beginPath();
        ctx.moveTo(left[0][0], left[0][1]);
        for (let i = 1; i < left.length; i++) {
          const mx = (left[i - 1][0] + left[i][0]) * 0.5;
          const my2 = (left[i - 1][1] + left[i][1]) * 0.5;
          ctx.quadraticCurveTo(left[i - 1][0], left[i - 1][1], mx, my2);
        }
        const lastL = left[left.length - 1];
        const lastN = nodes[nodes.length - 1];
        const lastR = right[right.length - 1];
        ctx.lineTo(lastL[0], lastL[1]);
        ctx.quadraticCurveTo(lastN[0], lastN[1], lastR[0], lastR[1]);
        for (let i = right.length - 1; i > 0; i--) {
          const mx = (right[i][0] + right[i - 1][0]) * 0.5;
          const my2 = (right[i][1] + right[i - 1][1]) * 0.5;
          ctx.quadraticCurveTo(right[i][0], right[i][1], mx, my2);
        }
        ctx.lineTo(right[0][0], right[0][1]);
        ctx.closePath();
      };
      const coneGrad = ctx.createLinearGradient(-0.58, -0.52, 0.68, 0.14);
      coneGrad.addColorStop(0, "#FF6C68");
      coneGrad.addColorStop(0.32, "#EB343E");
      coneGrad.addColorStop(0.72, "#BA162A");
      coneGrad.addColorStop(1, "#880C20");
      buildConePath();
      ctx.fillStyle = coneGrad;
      ctx.fill();
      ctx.save();
      buildConePath();
      ctx.clip();
      const shG = ctx.createLinearGradient(nodes[1][0], nodes[1][1], right[1][0], right[1][1]);
      shG.addColorStop(0, "rgba(98, 8, 28, 0)");
      shG.addColorStop(1, "rgba(88, 6, 24, 0.243)");
      ctx.fillStyle = shG;
      ctx.beginPath();
      ctx.moveTo(right[1][0] - 0.04, right[1][1] + 0.03);
      ctx.quadraticCurveTo(
        (nodes[1][0] + nodes[2][0]) * 0.5 + 0.06,
        (nodes[1][1] + nodes[2][1]) * 0.5 + 0.05,
        right[2][0] + 0.05,
        right[2][1] + 0.02
      );
      ctx.lineTo(right[3][0], right[3][1]);
      ctx.lineTo(right[0][0], right[0][1]);
      ctx.closePath();
      ctx.fill();
      ctx.strokeStyle = "rgba(115, 10, 30, 0.188)";
      ctx.lineWidth = 0.042;
      ctx.lineCap = "round";
      ctx.beginPath();
      ctx.moveTo(nodes[1][0] - 0.08, nodes[1][1] + 0.04);
      ctx.quadraticCurveTo(
        nodes[2][0] - 0.02,
        nodes[2][1] + 0.08,
        right[2][0] - 0.02,
        right[2][1] + 0.02
      );
      ctx.stroke();
      const hpts = [0, 1, 2, 3].map((i) => [
        left[i][0] * 0.68 + nodes[i][0] * 0.32,
        left[i][1] * 0.68 + nodes[i][1] * 0.32
      ]);
      ctx.beginPath();
      ctx.moveTo(hpts[0][0], hpts[0][1]);
      ctx.bezierCurveTo(hpts[1][0], hpts[1][1], hpts[2][0], hpts[2][1], hpts[3][0], hpts[3][1]);
      ctx.strokeStyle = "rgba(255, 220, 215, 0.373)";
      ctx.lineWidth = 0.065;
      ctx.lineCap = "round";
      ctx.stroke();
      ctx.strokeStyle = "rgba(255, 244, 242, 0.451)";
      ctx.lineWidth = 0.024;
      ctx.stroke();
      ctx.strokeStyle = "rgba(120, 12, 30, 0.373)";
      ctx.lineWidth = 0.05;
      ctx.beginPath();
      ctx.moveTo(-0.66, -0.05);
      ctx.quadraticCurveTo(0, -0.14, 0.66, -0.05);
      ctx.stroke();
      ctx.restore();
      buildConePath();
      ctx.strokeStyle = "rgba(118, 12, 30, 0.431)";
      ctx.lineWidth = 0.022;
      ctx.stroke();
      const buildCuffPath = () => {
        ctx.beginPath();
        ctx.moveTo(-0.7, 0.05);
        ctx.bezierCurveTo(-0.72, -0.14, -0.32, -0.2, 0, -0.18);
        ctx.bezierCurveTo(0.32, -0.2, 0.72, -0.14, 0.7, 0.05);
        ctx.bezierCurveTo(0.68, 0.17, 0.32, 0.14, 0, 0.13);
        ctx.bezierCurveTo(-0.32, 0.14, -0.68, 0.17, -0.7, 0.05);
        ctx.closePath();
      };
      const furGrad = ctx.createLinearGradient(0, -0.2, 0, 0.18);
      furGrad.addColorStop(0, "#FFFFFF");
      furGrad.addColorStop(0.55, "#F4F8FF");
      furGrad.addColorStop(1, "#CADAF0");
      buildCuffPath();
      ctx.fillStyle = furGrad;
      ctx.fill();
      const tuftsTop = [
        [-0.62, -0.05, 0.092],
        [-0.47, -0.12, 0.098],
        [-0.3, -0.15, 0.088],
        [-0.12, -0.16, 0.096],
        [0.06, -0.16, 0.092],
        [0.24, -0.15, 0.098],
        [0.43, -0.12, 0.09],
        [0.6, -0.05, 0.094]
      ];
      const tuftsBot = [
        [-0.58, 0.1, 0.086],
        [-0.4, 0.11, 0.092],
        [-0.21, 0.1, 0.084],
        [-0.02, 0.1, 0.092],
        [0.18, 0.1, 0.088],
        [0.38, 0.11, 0.094],
        [0.57, 0.1, 0.086]
      ];
      ctx.fillStyle = "#FFFFFF";
      for (const [tx, ty, tr] of tuftsTop) {
        ctx.beginPath();
        ctx.ellipse(tx, ty, tr, tr * 0.88, 0, 0, Math.PI * 2);
        ctx.fill();
      }
      ctx.fillStyle = "#DAE6F7";
      for (const [tx, ty, tr] of tuftsBot) {
        ctx.beginPath();
        ctx.ellipse(tx, ty, tr, tr * 0.82, 0, 0, Math.PI * 2);
        ctx.fill();
      }
      ctx.fillStyle = "rgba(252, 254, 255, 0.922)";
      for (const [tx, ty, tr] of tuftsBot) {
        ctx.beginPath();
        ctx.ellipse(tx - 0.01, ty - 0.03, tr * 0.82, tr * 0.68, 0, 0, Math.PI * 2);
        ctx.fill();
      }
      ctx.strokeStyle = "rgba(172, 194, 224, 0.373)";
      ctx.lineWidth = 0.024;
      ctx.lineCap = "round";
      for (const fxFur of [-0.48, -0.24, 0, 0.24, 0.48]) {
        ctx.beginPath();
        ctx.ellipse(fxFur, 0.01, 0.08, 0.05, 0, 25 * Math.PI / 180, 155 * Math.PI / 180);
        ctx.stroke();
      }
      buildCuffPath();
      ctx.strokeStyle = "rgba(176, 198, 228, 0.353)";
      ctx.lineWidth = 0.02;
      ctx.stroke();
      const pom = nodes[nodes.length - 1];
      const px = pom[0];
      const py = pom[1];
      ctx.fillStyle = "rgba(95, 14, 30, 0.243)";
      ctx.beginPath();
      ctx.ellipse(px - 0.02, py + 0.05, 0.19, 0.15, 0, 0, Math.PI * 2);
      ctx.fill();
      const pomGrad = ctx.createRadialGradient(px - 0.06, py - 0.07, 0, px - 0.06, py - 0.07, 0.27);
      pomGrad.addColorStop(0, "#FFFFFF");
      pomGrad.addColorStop(0.62, "#F4F8FF");
      pomGrad.addColorStop(1, "#C6D8F2");
      ctx.fillStyle = pomGrad;
      const pomTufts = [
        [0, 0.125, 0.082],
        [0.62, 0.118, 0.074],
        [1.28, 0.13, 0.084],
        [1.92, 0.115, 0.076],
        [2.55, 0.128, 0.082],
        [3.18, 0.118, 0.078],
        [3.85, 0.13, 0.084],
        [4.5, 0.116, 0.074],
        [5.12, 0.126, 0.082],
        [5.72, 0.118, 0.076]
      ];
      for (const [ang, dist, rad] of pomTufts) {
        ctx.beginPath();
        ctx.arc(px + Math.cos(ang) * dist, py + Math.sin(ang) * dist, rad, 0, Math.PI * 2);
        ctx.fill();
      }
      ctx.beginPath();
      ctx.arc(px, py, 0.155, 0, Math.PI * 2);
      ctx.fill();
      ctx.fillStyle = "rgba(180, 204, 236, 0.294)";
      ctx.beginPath();
      ctx.ellipse(px + 0.04, py + 0.06, 0.1, 0.065, 0, 0, Math.PI * 2);
      ctx.fill();
      ctx.fillStyle = "rgba(255, 255, 255, 0.922)";
      ctx.beginPath();
      ctx.ellipse(px - 0.055, py - 0.065, 0.068, 0.052, 0, 0, Math.PI * 2);
      ctx.fill();
      ctx.restore();
    }
    ctx.restore();
    if (thinking) {
      ctx.fillStyle = "rgba(200,190,185,.85)";
      for (let i = 0; i < 3; i++) {
        const lift = reducedMotion ? 0 : Math.max(0, Math.sin(t * 6 - i * 0.9)) * R * 0.12;
        ctx.beginPath();
        ctx.arc(cx + R * (0.45 + i * 0.22), cy - R * 0.98 - lift, R * 0.07, 0, Math.PI * 2);
        ctx.fill();
      }
    }
    ctx.restore();
    if (!reducedMotion) {
      raf = 0;
    }
  };
  draw(clock * 1e3);
}
/* Progressive scroll story. No wheel/touch interception. Every chapter is in index.html. */
const root=document.getElementById('year2026'); if(!root)return;
const all=q=>Array.from(root.querySelectorAll(q)),one=q=>root.querySelector(q);
const copy=all('.yb-copy'),shots=all('.yb-shot'),plates=all('.yb-plate'),buttons=all('[data-jump]');
const mascot=one('.yb-mascot'),canvas=mascot.querySelector('canvas'),image=mascot.querySelector('img'),ctx=canvas.getContext('2d'),motion=matchMedia('(prefers-reduced-motion: reduce)');
const cfg=[[50,53,62,'curious',0,false],[82,66,21,'proud',0,false],[50,51,62,'love',1,false],[86,26,17,'focused',0,false],[31,57,30,'happy',0,true],[86,25,18,'curious',0,false],[87,33,16,'focused',0,false],[74,53,37,'happy',.12,false]];
let active=-1,enhanced=false,visible=true,frame=0,drawID=0,drawTime=-100,heart=0,range=1,top=0,prevFill='',fillColor=-1,pending=0,ctxOK=!!ctx;
function setChapter(i){
 if(i===active)return;active=i;
 for(let j=0;j<copy.length;j++){copy[j].classList.toggle('yb-on',j===i);shots[j].classList.toggle('yb-on',j===i);plates[j].classList.toggle('yb-on',j===i);if(enhanced)copy[j].setAttribute('aria-hidden',String(j!==i));else copy[j].removeAttribute('aria-hidden');if(i===j)buttons[j].setAttribute('aria-current','step');else buttons[j].removeAttribute('aria-current')}
 one('#yb-fig').textContent=String(i+1).padStart(2,'0');one('#yb-count').textContent=String(i+1).padStart(2,'0')+' / 08';const c=cfg[i];mascot.style.setProperty('--orb-x',c[0]+'%');mascot.style.setProperty('--orb-y',c[1]+'%');mascot.style.setProperty('--orb-w',c[2]+'%')
}
function stopDraw(){if(drawID)cancelAnimationFrame(drawID);drawID=0}
function draw(t){drawID=0;if(!enhanced||!visible||document.hidden||!ctxOK||active<0)return;
 if(t-drawTime>=42){const c=cfg[active],dt=Math.min(.15,(t-drawTime)/1000);drawTime=t;heart+=(c[4]-heart)*(1-Math.exp(-dt*10));const s=canvas.width;ctx.clearRect(0,0,s,s);try{paintMicoOriginal(ctx,s,t*.001,c[3],heart,c[5]);image.style.display='none'}catch(_){ctxOK=false;image.style.display='';return}}
 drawID=requestAnimationFrame(draw)
}
function refresh(){frame=0;const local=scrollY-top;visible=local+innerHeight>0&&local<root.offsetHeight;document.body.classList.toggle('yb-cover',visible&&local+innerHeight<=root.offsetHeight+1);if(!enhanced||!visible){stopDraw();return}const n=copy.length,p=Math.max(0,Math.min(.99999,local/range)),i=Math.floor(p*n),f=p*n-i;setChapter(i);
 const s=f.toFixed(3);if(fillColor!==i){buttons.forEach((b,j)=>b.style.setProperty('--fill',j<i?'1':'0'));fillColor=i;prevFill=''}if(prevFill!==s){buttons[i].style.setProperty('--fill',i===n-1&&f>.92?'1':s);prevFill=s;root.style.setProperty('--yb-progress',s);mascot.style.setProperty('--yb-drift',((.5-f)*5).toFixed(2)+'px')}if(!drawID&&!document.hidden&&ctxOK)drawID=requestAnimationFrame(draw)
}
function update(){if(!frame)frame=requestAnimationFrame(refresh)}
function fit(){pending=0;let use=!motion.matches&&CSS.supports('position','sticky')&&innerWidth>=320&&innerHeight>=(innerWidth<=740?680:545);const was=enhanced;root.classList.toggle('yb-motion',use);
 if(use){const g=one('.yb-grid'),mi=one('.yb-inner'),cs=getComputedStyle(mi),space=mi.clientHeight-parseFloat(cs.paddingTop)-parseFloat(cs.paddingBottom)-one('.yb-head').offsetHeight-one('.yb-foot').offsetHeight-8;const needed=innerWidth<=740?one('.yb-copies').offsetHeight+one('.yb-figure').offsetHeight+parseFloat(getComputedStyle(g).gap):Math.max(one('.yb-copies').offsetHeight,one('.yb-figure').offsetHeight);if(needed>space){use=false;root.classList.remove('yb-motion')}}
 enhanced=use;if(!use){stopDraw();image.style.display='';canvas.style.display='none';active=-1;setChapter(0);copy.forEach(a=>a.removeAttribute('aria-hidden'))}else{canvas.style.display='';if(!was)active=-1}
 buttons.forEach((b,i)=>{b.setAttribute('aria-label',Array.from(copy[i].querySelector('h2').children).map(c=>c.textContent).join(' '))});one('.yb-archive-link').href='yearbook-archive.html?lang='+(document.documentElement.lang==='en'?'en':'ru');
 top=scrollY+root.getBoundingClientRect().top;range=Math.max(1,root.offsetHeight-one('.yb-pin').offsetHeight);refresh();window.dispatchEvent(new Event('mico-yearbook-layout'))
}
function requestFit(){if(!pending)pending=requestAnimationFrame(fit)}
function jump(i){if(!enhanced)return;scrollTo({top:top+range*((Math.max(0,Math.min(copy.length-1,i))+.35)/copy.length),behavior:'instant'});update()}
buttons.forEach((b,i)=>{b.addEventListener('click',()=>jump(i));b.addEventListener('keydown',e=>{let j;switch(e.key){case 'ArrowLeft':j=i-1;break;case 'ArrowRight':j=i+1;break;case 'Home':j=0;break;case 'End':j=copy.length-1;break;default:return}e.preventDefault();j=Math.max(0,Math.min(copy.length-1,j));buttons[j].focus({preventScroll:true});jump(j)})});
const initialHash=location.hash;let touched=false;['wheel','touchstart','pointerdown','keydown'].forEach(k=>addEventListener(k,()=>{touched=true},{once:true,passive:true}));
function alignInitial(){if(touched||!initialHash||location.hash!==initialHash)return;const el=document.getElementById(initialHash.slice(1));if(el){if(root.contains(el)&&el.matches('.yb-copy')&&enhanced){jump(copy.indexOf(el));return}el.scrollIntoView({block:'start',behavior:'instant'})}}
all('a[href="#hero"]').forEach(a=>a.addEventListener('click',()=>document.getElementById('hero').focus({preventScroll:true})));
addEventListener('scroll',update,{passive:true});addEventListener('resize',requestFit,{passive:true});document.addEventListener('visibilitychange',()=>{if(document.hidden)stopDraw();else update()});if(motion.addEventListener)motion.addEventListener('change',requestFit);else motion.addListener(requestFit);
new MutationObserver(requestFit).observe(document.documentElement,{attributes:true,attributeFilter:['lang']});
fit();requestAnimationFrame(alignInitial);if(document.fonts)document.fonts.ready.then(()=>{requestFit();requestAnimationFrame(alignInitial)});
})();
