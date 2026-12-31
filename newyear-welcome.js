/* New Year's welcome: layered fireworks and ribbons.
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

  const tau = Math.PI * 2, duration = 6900;
  const shades = ['#ff997d', '#ffd092', '#fff2d9', '#ffc0a0', '#ffe1b4', '#f08e81', '#eec4de', '#ffc561', '#f8b0bc'];
  const range = (a, b) => a + Math.random() * (b - a);
  const clamp = x => Math.max(0, Math.min(1, x));
  const smooth = x => { x = clamp(x); return x * x * (3 - 2 * x); };
  const choose = a => a[Math.floor(Math.random() * a.length)];
  let w, h, small, scale, raf = 0, start = null, last = -Infinity, done = false;
  let bursts, ribbons;

  function makeBurst(t, x, y, radius, colour, style) {
    const count = small ? 30 : 50, rays = [], offset = range(0, tau);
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
    const count = small ? 96 : 204, all = [];
    for(let i=0;i<count;i++) {
      const side = i%2 ? 1 : -1, cannon = i%4!==0;
      all.push({
        x: cannon ? (side===1 ? .97:.03) : Math.random(),
        y: cannon ? range(.5,.9) : range(-.12,0),
        dx: cannon ? -side*range(w*.07,w*.29) : range(-40,40),
        dy: cannon ? -range(h*.23,h*.57) : range(50,130),
        gravity: cannon ? range(h*.28,h*.47) : range(22,55),
        phase:range(0,tau),delay:range(.04,4.9),len:range(6,13),width:range(2.5,5.2),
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
    bursts = [
      makeBurst(.11,.12,.20,142,shades[1],'double'),
      makeBurst(.29,.86,.18,161,shades[0],'palm'),
      makeBurst(.52,.71,.43,140,shades[2],'star'),
      makeBurst(.77,.24,.65,139,shades[6],'double'),
      makeBurst(.93,.45,.16,134,shades[0],'willow'),
      makeBurst(1.17,.90,.64,159,shades[4],'willow'),
      makeBurst(1.42,.08,.45,158,shades[3],'palm'),
      makeBurst(1.65,.58,.72,148,shades[7],'double'),
      makeBurst(1.92,.27,.25,139,shades[8],'star'),
      makeBurst(2.13,.80,.34,150,shades[1],'double'),
      makeBurst(2.42,.49,.51,169,shades[0],'willow'),
      makeBurst(2.66,.12,.13,162,shades[7],'double'),
      makeBurst(2.91,.91,.18,145,shades[3],'willow'),
      makeBurst(3.13,.16,.82,142,shades[2],'double'),
      makeBurst(3.40,.77,.74,161,shades[8],'palm'),
      makeBurst(3.66,.42,.30,147,shades[6],'star'),
      makeBurst(3.94,.88,.49,171,shades[1],'palm'),
      makeBurst(4.12,.20,.43,144,shades[0],'star'),
      makeBurst(4.36,.69,.17,150,shades[7],'double'),
      makeBurst(4.55,.40,.84,142,shades[3],'willow'),
      makeBurst(4.83,.86,.73,158,shades[0],'double'),
      makeBurst(5.04,.14,.23,154,shades[2],'palm'),
      makeBurst(5.28,.49,.47,176,shades[7],'double'),
      makeBurst(5.45,.81,.20,166,shades[0],'palm'),
      makeBurst(5.55,.22,.73,153,shades[1],'willow')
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

  function finish() {
    if(done)return;done=true;cancelAnimationFrame(raf);
    removeEventListener('resize',resize);
    removeEventListener('pagehide',finish);
    document.removeEventListener('visibilitychange',visibility);
    motion.removeEventListener('change',preference);
    removeEventListener('pointerdown',finish,true);
    removeEventListener('wheel',finish,true);
    canvas.remove();canvas.width=canvas.height=0;
    bursts=ribbons=null;
  }
  function preference(){if(motion.matches)finish();}
  function visibility(){if(document.hidden){if(canvas.isConnected)finish();}else if(!canvas.isConnected&&!done)launch();}
  function paint(now) {
    if(start===null)start=now;
    if(now-start>=duration||document.hidden||motion.matches){finish();return;}
    if(now-last>=1000/40-1){
      last=now;const t=(now-start)/1000,fade=1-smooth((t-6.0)/.9),
        size=Math.min(1.25,w/525,h/540);
      ctx.globalAlpha=1;ctx.clearRect(0,0,w,h);
      for(const burst of bursts)drawBurst(burst,t,size,fade);
      for(const ribbon of ribbons)drawRibbon(ribbon,t,fade*.87);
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
