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
