/* Eight original performances for the yearbook, using the shared Mico canvas.
   Time curves are local to each chapter; all values use the renderer's radius
   and degrees, not screen pixels. No timers, extra loops or external assets.
   The normal product-story renderer remains the owner of drawing and easing. */
window.MICO_YEAR_MOTION=(function(){
 'use strict';
 var PI=Math.PI,sin=Math.sin,cos=Math.cos;
 function clamp(v){return Math.max(0,Math.min(1,v))}
 function ease(v){v=clamp(v);return v*v*(3-2*v)}
 function bell(t,a,b){return sin(PI*clamp((t-a)/(b-a)))}
 function wave(t,period){return sin(t*2*PI/period)}
 function sample(i,t){
  t=Math.max(0,t);
  var v={x:0,y:0,sx:1,sy:1,tilt:0,gx:0,gy:0,gaze:1,wob:1,mood:'idle'},p,q;
  switch(i){
   case 0: // A tiny drop wakes up, notices the typing, and explores.
    p=ease(t/1.8);q=wave(t,4.7);v.mood=t<.55?'shy':'curious';
    v.x=.025*q;v.y=.11*(1-p)-.024*bell(t,.4,1.8);
    v.sx=.93+.07*p+.04*bell(t,.35,1.1);v.sy=.94+.06*p-.05*bell(t,.35,1.1);
    v.tilt=3*q;v.gx=.03+.06*wave(t,4.8);v.gy=.055-.07*bell(t,1.4,3.4);v.wob=1.2;break;
   case 1: // First EXE: a confident little spring upward, then a proud smile.
    p=bell(t,.15,1.05);q=bell(t,1.04,1.55);v.mood=t<.55?'happy':'proud';
    v.y=-.13*p+.035*q;v.x=.023*wave(t,5.1);
    v.sx=1-.035*p+.065*q;v.sy=1+.095*p-.035*q;
    v.tilt=-2-2*bell(t,1.4,2.5);v.gy=-.025;v.wob=.85;break;
   case 2: // New expressions: a delighted wink, a morph into a heart, then joy.
    p=t%7.8;q=wave(t,3.4);v.mood=p<1.45?'playful':p<4.6?'love':'excited';
    v.x=.06*q;v.y=-.035*cos(t*PI*.6)-.035*bell(p,4.7,5.6);
    v.sx=1+.035*wave(t,3.4);v.sy=1-.025*wave(t,3.4);v.tilt=4*q;v.gx=.045*q;v.gy=-.025;v.wob=1.4;break;
   case 3: // Flow makes a plan, reaches a result, and gives a purposeful nod.
    p=t%6.2;q=bell(p,3.3,4.45);v.mood=p<3.25?'thinking':'happy';
    v.x=-.033*bell(p,.25,2.85);v.y=.065*q;
    v.sx=1+.04*q;v.sy=1-.07*q;v.tilt=-2*bell(p,.2,3.3)+4*q;
    v.gx=-.045+.08*ease(p/2.5);v.gy=-.06*(1-ease((p-2.8)/.6));v.wob=.82;break;
   case 4: // A calmer winter release: relieved, warm, and comfortably at home.
    p=wave(t,5.3);q=bell(t,.15,1.65);v.mood='shy';
    v.x=.035*p;v.y=.025+.027*cos(t*2*PI/5.3);
    v.sx=1.05+.025*q+.012*p;v.sy=.97-.02*q-.012*p;
    v.tilt=-3+1.7*p;v.gx=0;v.gy=.03;v.wob=.7;break;
   case 5: // Lens: lean in to read, follow the selected line, then look satisfied.
    p=t%6.4;q=bell(p,.1,4.1);v.mood=p<4.15?'curious':'proud';
    v.x=.075*q;v.y=-.028*q;v.sx=1+.07*q;v.sy=1+.035*q;v.tilt=1+5*q;
    v.gx=-.085+.17*ease((p-.55)/2.7);v.gy=.025+.04*bell(p,2.8,4.1);v.wob=.65;break;
   case 6: // Quick tools: two nimble sideways gestures, then an approving wink.
    p=t%5.6;var a=bell(p,.08,1.26),b=bell(p,1.3,2.65);
    v.mood=p<.75?'curious':'playful';v.x=-.10*a+.13*b;v.y=-.05*(a+b);
    v.sx=1+.06*(a+b);v.sy=1-.035*(a+b);v.tilt=-3*a+5*b;
    v.gx=-.08*a+.09*b;v.gy=.028;v.wob=1.15;break;
   case 7: // Reborn: rise, celebrate, then stay as a thankful heart.
    p=bell(t,.08,1.22);q=ease((t-1.25)/1.1);v.mood=t<1.25?'excited':'love';
    v.x=0;v.y=-.10*p-.015*wave(t,4.4);v.sx=1-.035*p+.026*q*wave(t,3);
    v.sy=1+.065*p+.022*q*wave(t,3);v.tilt=1.3*wave(t,5);v.gy=-.015;v.wob=.8;break;
  }
  return v;
 }
 return {sample:sample};
})();
/* Year in review controller. The original page owns the only world, renderer,
   animation frame, easing, character expression and camera. This module supplies
   story anchors, .st states and .steps progress to the original poseAt/onScroll. */
window.MICO_YEARBOOK_VIEW=function(root){
 'use strict';
 if(!root)return null;
 var pin=root.querySelector('.pin'),st=Array.from(root.querySelectorAll('.st')),btn=Array.from(root.querySelectorAll('[data-jump]')),bars=btn.map(function(e){return e.querySelector('b')});
 var rm=matchMedia('(prefers-reduced-motion: reduce)'),n=st.length,step=-1,prev=-1,pending=0;
 var api={enabled:false,mobileLift:0,onLayout:null};
 function bounds(){return {start:root.offsetTop,len:Math.max(1,root.offsetHeight-pin.offsetHeight)}}
 function set(i){if(i===step)return;step=i;st.forEach(function(e,j){e.classList.toggle('on',j===i);e.classList.toggle('out',j<i);if(api.enabled)e.setAttribute('aria-hidden',String(j!==i));else e.removeAttribute('aria-hidden');if(j===i)btn[j].setAttribute('aria-current','step');else btn[j].removeAttribute('aria-current')})}
 api.anchors=function(){
  if(!api.enabled)return [];var r=bounds(),a=[[r.start,'y0']];
  for(var i=0;i<n;i++)a.push([r.start+r.len*(i+.5)/n,'y'+i]);
  a.push([r.start+r.len,'y'+(n-1)]);return a
 };
 api.update=function(y){
  if(!api.enabled)return;
  var r=bounds(),p=Math.min(.99999,Math.max(0,(y-r.start)/r.len)),i=Math.floor(p*n);
  if(Math.abs(p-prev)>.0005){prev=p;bars.forEach(function(b,j){b.style.transform='scaleX('+Math.max(0,Math.min(1,p*n-j)).toFixed(4)+')'})}
  // As on #story, don't activate text or hidden transitions outside its viewport.
  var local=y-r.start,shown=local>=-innerHeight*.18&&local<root.offsetHeight-innerHeight*.65;
  set(shown?i:local<0?-1:n);
 };
 function fit(){
  pending=0;var old=api.enabled,oldHeight=root.offsetHeight,y=scrollY;
  var use=!rm.matches&&CSS.supports('position','sticky')&&innerWidth>=320&&innerHeight>=(innerWidth<=900?560:500);
  root.classList.toggle('yb-motion',use);api.mobileLift=0;
  if(use){
   var h=pin.clientHeight,top=root.querySelector('.yb-top').getBoundingClientRect(),base=pin.getBoundingClientRect().top;
   var space=h-(top.bottom-base)-15;
   var worst=0,bot=0;
   st.forEach(function(el){worst=Math.max(worst,el.offsetHeight);bot=Math.max(bot,parseFloat(getComputedStyle(el).bottom)||0)});
   if(innerWidth<=900){
    // Keep original-size canvas in the upper scene. Only lift the same world
    // a little when a short screen or long translated chapter needs room.
    var textTop=h-bot-worst,wanted=.44*h;
    api.mobileLift=Math.min(.085,Math.max(0,(wanted-textTop)/h));
    if(textTop < Math.max(top.bottom-base+74,h*.26))use=false;
   }else if(worst>space)use=false
  }
  root.classList.toggle('yb-motion',use);api.enabled=use;step=-2;prev=-1;
  if(use){api.update(scrollY)}else{set(-1);st.forEach(function(e){e.removeAttribute('aria-hidden')})}
  var en=document.documentElement.lang==='en';btn.forEach(function(b){b.setAttribute('aria-label',b.getAttribute(en?'data-aria-en':'data-aria-ru'))});
  root.querySelector('.yb-archive-link').href='yearbook-archive.html?lang='+(en?'en':'ru');
  // Maintain the old anchor position if accessibility or orientation changes.
  if(old!==use&&y>=root.offsetTop+oldHeight&&oldHeight>0&&initialReady){
   scrollTo({top:Math.max(0,y+root.offsetHeight-oldHeight),behavior:'instant'})
  }
  if(api.onLayout)api.onLayout()
 }
 function scheduleFit(){if(!pending)pending=requestAnimationFrame(fit)}
 function jump(i,behavior){if(!api.enabled)return;var r=bounds();scrollTo({top:r.start+r.len*(Math.max(0,Math.min(n-1,i))+.35)/n,behavior:behavior||'instant'})}
 btn.forEach(function(b,i){
  b.addEventListener('click',function(){jump(i)});
  b.addEventListener('keydown',function(e){var j;switch(e.key){case'ArrowLeft':j=i-1;break;case'ArrowRight':j=i+1;break;case'Home':j=0;break;case'End':j=n-1;break;default:return}e.preventDefault();j=Math.max(0,Math.min(n-1,j));btn[j].focus({preventScroll:true});jump(j)})
 });
 root.querySelectorAll('a[href="#hero"]').forEach(function(a){a.addEventListener('click',function(){document.getElementById('hero').focus({preventScroll:true})})});
 var initial=location.hash,touched=false,initialReady=false;
 ['wheel','touchstart','pointerdown','keydown'].forEach(function(k){addEventListener(k,function(){touched=true},{once:true,passive:true})});
 function alignInitial(){if(!touched&&initial&&location.hash===initial){var el=document.getElementById(initial.slice(1));if(el){var i=st.indexOf(el);if(i>=0&&api.enabled)jump(i);else el.scrollIntoView({block:'start',behavior:'instant'})}}initialReady=true}
 addEventListener('resize',scheduleFit,{passive:true});if(rm.addEventListener)rm.addEventListener('change',scheduleFit);else rm.addListener(scheduleFit);
 new MutationObserver(scheduleFit).observe(document.documentElement,{attributes:true,attributeFilter:['lang']});
 fit();requestAnimationFrame(alignInitial);if(document.fonts)document.fonts.ready.then(function(){scheduleFit();requestAnimationFrame(alignInitial)});
 return api;
};
