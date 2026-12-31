/* New Year's welcome: firework blooms, spark-written wishes and Mico's heart.
   Temporary, decorative and silent; existing snow and page interactions run independently. */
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

  const tau = Math.PI * 2, duration = 7450;
  const shades = ['#ff997d', '#ffd092', '#fff2d9', '#ffc0a0', '#ffe1b4', '#f08e81'];
  const ember = ['#fff2d9', '#ffd092', '#ffad87', '#ffc9a4', '#ed8d79', '#a34d40', '#f7b6a2'];
  const range = (a, b) => a + Math.random() * (b - a);
  const clamp = x => Math.max(0, Math.min(1, x));
  const smooth = x => { x = clamp(x); return x * x * (3 - 2 * x); };
  const choose = a => a[Math.floor(Math.random() * a.length)];
  let w, h, small, scale, raf = 0, start = null, last = -Infinity, done = false;
  let bursts, ribbons, title, heart, scene, halo;

  // Sample the actual Mico mascot's smoothed heart contour (the original
  // mico-original.js / ui/shapes.py geometry), not a stock heart emoji.
  function heartContour() {
    const points = Array.from({length: 96}, (_, i) => {
      const t = tau * i / 96 + Math.PI / 2;
      return [16 * Math.sin(t) ** 3 / 17, -(13 * Math.cos(t) - 5 * Math.cos(2 * t) - 2 * Math.cos(3 * t) - Math.cos(4 * t) + 2.5) / 17];
    });
    return points.map((_, i) => {
      let x = 0, y = 0, weight = 0;
      for (let k = -15; k <= 15; k++) {
        const p = points[(i + k + 96) % 96], a = Math.exp(-k * k / 50);
        x += p[0] * a; y += p[1] * a; weight += a;
      }
      return [x / weight, y / weight];
    });
  }
  const outline = heartContour();

  function mask(width, height) {
    const c = document.createElement('canvas');
    c.width = Math.ceil(width); c.height = Math.ceil(height);
    const ink = c.getContext('2d', {willReadFrequently:true});
    return {c, ink, width:c.width, height:c.height};
  }

  function particle(x, y, color, size, phase, origin, delay) {
    return {
      x, y, color, size, phase, delay,
      // Streams arrive from alternating sides and arc into individual sparks.
      ox: origin.x, oy: origin.y, bend: range(-80, 80),
      vx: range(-80, 80), vy: range(-35, 30)
    };
  }
  function makeTitle() {
    const english = document.documentElement.lang.toLowerCase().startsWith('en');
    const lines = small ? (english ? ['HAPPY NEW', 'YEAR!'] : ['С НОВЫМ', 'ГОДОМ!']) :
      [english ? 'HAPPY NEW YEAR!' : 'С НОВЫМ ГОДОМ!'];
    const aw = Math.min(w * .88, 1350), ah = scene.titleHeight;
    const m = mask(aw, ah);
    const g = m.ink, lineH = m.height / lines.length;
    let fontSize = Math.min(scene.font, lineH * .96);
    g.font = '900 ' + fontSize + 'px Arial, sans-serif';
    const measured = Math.max(...lines.map(s => g.measureText(s).width));
    fontSize *= Math.min(1, (m.width - 9) / measured);
    g.font = '900 ' + fontSize + 'px Arial, sans-serif';
    g.fillStyle = '#fff';
    g.textAlign = 'center'; g.textBaseline = 'middle';
    for (let i = 0; i < lines.length; i++) g.fillText(lines[i], m.width / 2, lineH * (i + .5));
    const data = g.getImageData(0, 0, m.width, m.height).data, spacing = small ? 2.65 : 4;
    const particles = [], left = scene.cx - m.width / 2, top = scene.ty - m.height / 2;
    for (let y = spacing / 2; y < m.height; y += spacing) {
      for (let x = spacing / 2; x < m.width; x += spacing) {
        const ix = Math.round(x), iy = Math.round(y);
        if (ix >= m.width || iy >= m.height || data[(iy * m.width + ix) * 4 + 3] < 125) continue;
        const color = y < m.height * .39 ? (Math.random() < .8 ? 0 : 1) :
          Math.random() < .5 ? 1 : (Math.random() < .6 ? 3 : 2);
        const n = particles.length;
        particles.push(particle(left+x+range(-.6,.6), top+y+range(-.6,.6), color,
          range(spacing*.55,spacing*.91), range(0,tau),
          {x:w * (n % 2 ? .07 : .93)+range(-w*.08,w*.08), y:h * range(.12,.53)},
          (x / m.width) * .34 + range(0,.4)));
      }
    }
    return particles;
  }

  function makeHeart() {
    const side = Math.ceil(scene.d * 1.14), r = scene.d / 2;
    const m = mask(side, side), g = m.ink, c = side / 2;
    const path = () => {
      g.beginPath(); outline.forEach(([x,y],i) => i ? g.lineTo(c+x*r,c+y*r) : g.moveTo(c+x*r,c+y*r));
      g.closePath();
    };
    // White body, red rim, blue facial features and green cheeks encode
    // separate particle layers within an offscreen mask.
    g.fillStyle = '#fff'; path();g.fill();
    g.strokeStyle = '#ff0000';g.lineWidth = Math.max(3, r*.032);g.lineJoin = 'round';path();g.stroke();
    g.strokeStyle = '#0000ff'; g.lineWidth = Math.max(3.5, r * .055); g.lineCap = 'round';
    const eyesY = c-r*.09;
    for (const sign of [-1,1]) {
      const ex = c+sign*r*.29;
      g.beginPath(); g.arc(ex,eyesY-r*.025,r*.075,Math.PI,0);g.stroke();
      g.lineWidth = Math.max(2, r*.025);
      g.beginPath();g.moveTo(ex-r*.077,eyesY-r*.24);g.quadraticCurveTo(ex,eyesY-r*.29,ex+r*.077,eyesY-r*.24);g.stroke();
      g.lineWidth = Math.max(3.5, r * .055);
    }
    const sy = c+r*.18;g.beginPath();g.moveTo(c-r*.115,sy-r*.02);g.quadraticCurveTo(c,sy+r*.115,c+r*.115,sy-r*.02);g.stroke();
    g.fillStyle = '#00ff00';
    for (const sign of [-1,1]) {g.beginPath();g.ellipse(c+sign*r*.42,c+r*.12,r*.11,r*.055,0,0,tau);g.fill();}
    const data = g.getImageData(0,0,side,side).data, spacing = small ? 2.45 : 3.45;
    const particles = [], left = scene.cx-side/2, top = scene.hy-side/2;
    for (let y = spacing/2; y < side; y += spacing) for (let x = spacing/2; x < side; x += spacing) {
      const ix = Math.round(x), iy = Math.round(y);
      if (ix >= side || iy >= side) continue;
      const i = (iy*side+ix)*4, R = data[i], G = data[i+1], B = data[i+2];
      if (data[i+3] < 125) continue;
      const rim = R>G+45 && R>B+45, eye = B>R+45 && B>G+45, cheek = G>R+45 && G>B+45;
      // Warm highlight upper left, soft amber shadow lower right and a
      // narrow brilliant rim give the spark-built heart its roundness.
      const highlight = Math.hypot((x-c+r*.34)/r, (y-c+r*.37)/r);
      let color = eye ? 5 : cheek ? 4 : rim ? (Math.random()<.7 ? 0 : 1) :
        highlight < .43 ? (Math.random()<.64 ? 0 : 3) : highlight < .84 ?
          (Math.random()<.67 ? 3 : 1) : (Math.random()<.55 ? 2 : 4);
      if (cheek && Math.random()<.35) color = 6;
      const theta = Math.atan2(y-c,x-c);
      particles.push(particle(left+x+range(-.5,.5),top+y+range(-.5,.5),color,
        range(spacing*.62,spacing*.97),range(0,tau),
        {x:scene.cx+Math.cos(theta)*Math.min(w*.38,380)+range(-24,24),
          y:scene.hy+Math.sin(theta)*Math.min(h*.33,300)+range(-24,24)},range(0,.65)));
    }
    return particles;
  }

  function makeBurst(t, x, y, radius, colour, style) {
    const count = small ? 30 : 47, rays = [], offset = range(0, tau);
    for (let i = 0; i < count; i++) {
      const angle = offset + tau * (i + range(-.16,.16)) / count;
      const layered = style === 'palm' || style === 'double';
      const len = radius * range(.76,1.12) * (layered && i % 3===0 ? .59 : 1);
      rays.push({dx:Math.cos(angle)*len,dy:Math.sin(angle)*len,life:range(1.08,1.58),
        width:range(1.25,2.15),colour:i%6 ? (style==='double' && i%3===0 ? shades[3] : colour) : shades[2],
        glitter:i%3!==1});
    }
    return {t,x,y,rays,style};
  }

  function makeRibbons() {
    const count = small ? 86 : 172, all = [];
    for(let i=0;i<count;i++) {
      const side = i%2 ? 1 : -1, cannon = i%4!==0;
      all.push({
        x: cannon ? (side===1 ? .97:.03) : Math.random(),
        y: cannon ? range(.5,.9) : range(-.12,0),
        dx: cannon ? -side*range(w*.07,w*.29) : range(-40,40),
        dy: cannon ? -range(h*.23,h*.57) : range(50,130),
        gravity: cannon ? range(h*.28,h*.47) : range(22,55),
        phase:range(0,tau),delay:range(.04,3.95),len:range(6,13),width:range(2.5,5.2),
        angle:range(0,tau),spin:range(-4,4),colour:choose(shades)
      });
    }
    return all;
  }

  function resize() {
    w = Math.max(1, document.documentElement.clientWidth); h = Math.max(1, innerHeight);
    small = w < 650;
    scale = Math.min(devicePixelRatio || 1,1.5,Math.sqrt(2200000/(w*h)));
    canvas.width=Math.max(1,Math.round(w*scale));canvas.height=Math.max(1,Math.round(h*scale));
    ctx.setTransform(scale,0,0,scale,0,0);ctx.lineCap='round';
    const font = small ? Math.min(w*.125,h*.073,60) : Math.min(w*.077,h*.13,122);
    const titleHeight = font*(small ? 2.18 : 1.21);
    const d = small ? Math.min(w*.60,h*.34,252) : Math.min(w*.23,h*.41,365);
    scene = {cx:w*.5,ty:h*.28,titleHeight,font,d,
      hy:h*.28+titleHeight*.52+d*.51+Math.min(30,h*.045)};
    // A very soft local halo, not an opaque scrim or a blocking dialog.
    const cy=(scene.ty+scene.hy)/2, rw=Math.min(w*.65,900),
      rh=Math.min(h*.47, (scene.hy-scene.ty)/2+Math.max(titleHeight,d)*.66+26);
    const hd=Math.max(rw,rh);
    const haloMask=mask(320,320);
    const gradient=haloMask.ink.createRadialGradient(160,160,12,160,160,159);
    gradient.addColorStop(0,'rgba(13,10,12,.96)');
    gradient.addColorStop(.54,'rgba(15,11,13,.87)');
    gradient.addColorStop(.78,'rgba(17,12,15,.36)');
    gradient.addColorStop(1,'rgba(17,12,15,0)');
    haloMask.ink.fillStyle=gradient;haloMask.ink.fillRect(0,0,320,320);
    halo={image:haloMask.c,x:w/2-rw,y:cy-rh,ww:rw*2,hh:rh*2};
    title = makeTitle(); heart = makeHeart();
    bursts = [
      makeBurst(.15,.12,.20,142,shades[1],'double'),
      makeBurst(.36,.86,.20,161,shades[0],'palm'),
      makeBurst(.56,.72,.42,107,shades[2],'star'),
      makeBurst(.79,.24,.62,136,shades[3],'double'),
      makeBurst(1.04,.42,.18,117,shades[0],'willow'),
      makeBurst(1.32,.93,.55,155,shades[4],'willow'),
      makeBurst(1.65,.08,.46,150,shades[3],'palm'),
      makeBurst(2.18,.90,.74,133,shades[0],'double'),
      makeBurst(2.65,.12,.13,155,shades[1],'double'),
      makeBurst(3.14,.90,.20,135,shades[3],'willow'),
      makeBurst(3.63,.06,.65,137,shades[2],'double'),
      makeBurst(4.15,.91,.62,169,shades[1],'palm'),
      makeBurst(4.67,.16,.24,122,shades[0],'star'),
      makeBurst(5.02,.82,.15,159,shades[1],'double'),
      makeBurst(5.46,.23,.69,145,shades[3],'willow'),
      makeBurst(5.72,.88,.70,132,shades[0],'double'),
      makeBurst(6.09,.51,.19,130,shades[2],'palm')
    ];
    ribbons = makeRibbons();
  }

  function drawBurst(b,t,size,fade) {
    const age=t-b.t, x=w*b.x, y=h*b.y;
    if (age<-.47 || age>1.6) return;
    if (age<0) {
      const p=(age+.47)/.47, dir=b.x<.5?-1:1,
        sx=x+dir*30*size*(1-p),sy=y+145*size*(1-p)**2;
      ctx.globalAlpha=.79*Math.min(1,p*4)*fade; ctx.strokeStyle=shades[1];ctx.lineWidth=2.1;
      ctx.beginPath();ctx.moveTo(sx,sy);ctx.lineTo(sx+dir*4,sy+22*size);ctx.stroke();return;
    }
    const fall=b.style==='willow'?90:b.style==='palm'?67:41;
    for(const ray of b.rays){
      const p=age/ray.life;if(p>=1)continue;
      const front=1-(1-p)**2.5, tailP=Math.max(0,p-(b.style==='willow'?.34:.19)*(1-p)-.055),
        tail=1-(1-tailP)**2.5,px=x+ray.dx*front*size,py=y+(ray.dy*front+fall*p*p)*size;
      const q=Math.min(1,p*12)*(1-p**1.6)*fade;
      ctx.globalAlpha=q*.24;ctx.strokeStyle=ray.colour;
      ctx.lineWidth=ray.width*3.1;
      ctx.beginPath();ctx.moveTo(x+ray.dx*tail*size,y+(ray.dy*tail+fall*tailP**2)*size);
      ctx.lineTo(px,py);ctx.stroke();
      ctx.globalAlpha=q*.95;ctx.lineWidth=ray.width*(1.15-.35*p);
      ctx.beginPath();ctx.moveTo(x+ray.dx*(tail+.045)*size,y+(ray.dy*(tail+.045)+fall*tailP**2)*size);
      ctx.lineTo(px,py);ctx.stroke();
      if(ray.glitter){
        ctx.globalAlpha=q*.92; ctx.fillStyle=shades[2];
        ctx.fillRect(px-1.1,py-1.1,2.2,2.2);
        const dotP=Math.max(0,p-.09),z=1-(1-dotP)**2.5;
        ctx.fillRect(x+ray.dx*z*size-1,y+(ray.dy*z+fall*dotP**2)*size-1,1.7,1.7);
      }
    }
  }

  function drawRibbon(r,t,fade) {
    const age=t-r.delay;if(age<0)return;
    const x=w*r.x+r.dx*age+Math.sin(r.phase+age*2.7)*17,
      y=h*r.y+r.dy*age+.5*r.gravity*age*age;
    if(x<-16||x>w+16||y<-h*.3||y>h+16)return;
    ctx.save();ctx.translate(x,y);ctx.rotate(r.angle+r.spin*age);
    ctx.globalAlpha=.91*Math.min(1,age*6)*fade;ctx.fillStyle=r.colour;
    const half=r.width*(.3+.7*Math.abs(Math.sin(r.phase+age*3.4)))/2;
    ctx.beginPath();ctx.moveTo(-half,-r.len/2);ctx.lineTo(half,-r.len/2+1.7);
    ctx.lineTo(half,r.len/2);ctx.lineTo(-half,r.len/2-1.7);ctx.closePath();ctx.fill();ctx.restore();
  }

  function drawFormation(points,t,beg,end,isHeart) {
    const elapsed=t-beg;
    if(elapsed<0||t>end+.95)return;
    const fade=1-smooth((t-end)/.84),drift=Math.max(0,t-end),arriving=elapsed<1.65;
    // Batch fill by warm shade: drawing thousands of small particles as
    // rectangles is cheaper than per-particle shadows or DOM elements.
    const groups=Array.from({length:ember.length},()=>[]);
    for(const p of points){
      const progress=clamp((elapsed-p.delay)/(isHeart?.94:.82));
      if(progress<=0)continue;
      const eased=1-(1-progress)**3;
      const arc=Math.sin(progress*Math.PI);
      const x=p.ox+(p.x-p.ox)*eased+p.bend*arc+Math.sin(p.phase+t*1.22)*.55+p.vx*drift;
      const y=p.oy+(p.y-p.oy)*eased-Math.abs(p.bend)*arc*.52+Math.cos(p.phase+t*.97)*.47+
        p.vy*drift+37*drift*drift;
      groups[p.color].push([x,y,p.size*(.75+.25*eased),progress]);
    }
    for(let i=0;i<groups.length;i++){
      const shade=ember[i], group=groups[i];
      if(!group.length)continue;
      // A second, faint band around the embers creates a subtle glow,
      // with no large white flash. Dark facial features remain crisp.
      if(i!==5){
        ctx.globalAlpha=fade*.14;ctx.fillStyle=shade;ctx.beginPath();
        for(const [x,y,s] of group)ctx.rect(x-s*.78,y-s*.78,s*1.56,s*1.56);
        ctx.fill();
      }
      ctx.globalAlpha=fade*(i===5?.96:.98);ctx.fillStyle=shade;ctx.beginPath();
      for(const [x,y,s] of group)ctx.rect(x-s/2,y-s/2,s,s);
      ctx.fill();
      if(arriving||drift>0){
        ctx.globalAlpha=fade*.31;ctx.strokeStyle=shade;ctx.lineWidth=.85;ctx.beginPath();
        for(let k=0;k<group.length;k+=5){const [x,y,s,p]=group[k];
          if(p<.96||drift>0){const dir=x<scene.cx?-1:1;ctx.moveTo(x,y);ctx.lineTo(x+dir*9*(1-p)+dir*5*drift,y+5*(1-p)-6*drift);}}
        ctx.stroke();
      }
    }
  }

  function finish() {
    if(done)return;done=true;cancelAnimationFrame(raf);
    removeEventListener('resize',resize);
    removeEventListener('pagehide',finish);
    document.removeEventListener('visibilitychange',visibility);
    motion.removeEventListener('change',preference);
    removeEventListener('pointerdown',finish,true);
    removeEventListener('wheel',finish,true);
    canvas.remove();canvas.width=canvas.height=0;
    bursts=ribbons=title=heart=halo=null;
  }
  function preference(){if(motion.matches)finish();}
  function visibility(){if(document.hidden){if(canvas.isConnected)finish();}else if(!canvas.isConnected&&!done)launch();}
  function paint(now) {
    if(start===null)start=now;
    if(now-start>=duration||document.hidden||motion.matches){finish();return;}
    if(now-last>=1000/40-1){
      last=now;const t=(now-start)/1000,fade=1-smooth((t-6.43)/1.0),
        size=Math.min(1.25,w/525,h/540);
      ctx.globalAlpha=1;ctx.clearRect(0,0,w,h);
      for(const burst of bursts)drawBurst(burst,t,size,fade);
      // Keep the wishes legible even over an existing large page heading.
      const haloAlpha=smooth((t-1.35)/.55)*(1-smooth((t-5.9)/1.22));
      if(haloAlpha>0){ctx.globalAlpha=haloAlpha;ctx.drawImage(halo.image,halo.x,halo.y,halo.ww,halo.hh);}
      for(const ribbon of ribbons)drawRibbon(ribbon,t,fade*.86);
      drawFormation(title,t,1.62,5.96,false);
      drawFormation(heart,t,2.64,6.04,true);
      ctx.globalAlpha=1;
    }
    raf=requestAnimationFrame(paint);
  }
  function launch(){
    resize();document.body.append(canvas);
    addEventListener('resize',resize,{passive:true});
    // Decorative welcome can be dismissed by the first click or deliberate
    // scroll; all events continue to reach their original website target.
    addEventListener('pointerdown',finish,{capture:true,passive:true});
    addEventListener('wheel',finish,{capture:true,passive:true});
    raf=requestAnimationFrame(paint);
  }
  addEventListener('pagehide',finish,{once:true});
  document.addEventListener('visibilitychange',visibility);
  motion.addEventListener('change',preference);
  if(!document.hidden)launch();
})();
