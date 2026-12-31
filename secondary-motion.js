/* All secondary pages retain their native links, forms and disclosures without JS. */
(() => {
 'use strict';
 if (!document.body||!window.matchMedia) return;
 const reduce=matchMedia('(prefers-reduced-motion: reduce)');
 const ease='cubic-bezier(.22,.75,.24,1)';
 const animations=new Map();
 function enter(el, offset=7) {
   if (!el||reduce.matches||typeof el.animate!=='function'||el.getBoundingClientRect().height<1) return;
   const prior=animations.get(el);
   if(prior) prior.cancel();
   const a=el.animate([{opacity:.76,transform:'translateY('+offset+'px)'},{opacity:1,transform:'translateY(0)'}],{duration:320,easing:ease});
   animations.set(el,a);
   const clear=()=>{if(animations.get(el)===a)animations.delete(el)};
   a.onfinish=clear;a.oncancel=clear;
 }
 const disclosures=new Map();
 const restoreInert=state=>{for(const ch of state.inert) ch.removeAttribute('inert');state.inert=[]};
 function finish(state){
   const el=state.el,a=state.animation;
   state.animation=null;
   if(a){a.onfinish=null;a.oncancel=null;a.cancel()}
   restoreInert(state);
   el.open=state.desired;
   if(state.style.height) el.style.height=state.style.height; else el.style.removeProperty('height');
   if(state.style.overflow)el.style.overflow=state.style.overflow;else el.style.removeProperty('overflow');
   el.removeAttribute('data-secondary-animating');
 }
 function toggle(state){
   const el=state.el;
   if(!state.animation) state.desired=el.open;
   const next=!state.desired;
   if (reduce.matches){state.desired=next;finish(state);return}
   const start=el.getBoundingClientRect().height;
   const prior=state.animation;state.animation=null;
   if(prior){prior.onfinish=null;prior.oncancel=null;prior.cancel()}
   restoreInert(state);
   state.desired=next;
   el.setAttribute('data-secondary-animating','');
   el.style.removeProperty('height');
   el.open=next;
   const end=el.getBoundingClientRect().height;
   // Keep content rendered while closing; actual native closed state follows final frame.
   if(!next){
     el.open=true;
     for(const c of el.children){
       if(c===state.summary||c.hasAttribute('inert'))continue;
       c.setAttribute('inert','');state.inert.push(c);
     }
   }
   if(Math.abs(start-end)<2){finish(state);return}
   el.style.height=end+'px';el.style.overflow='hidden';
   const duration=Math.min(440,Math.max(250,240+Math.sqrt(Math.abs(start-end))*3.3));
   const a=el.animate([{height:start+'px'},{height:end+'px'}],{duration,easing:ease});
   state.animation=a;
   a.onfinish=()=>{if(state.animation===a)finish(state)};
   a.oncancel=()=>{if(state.animation===a)finish(state)};
 }
 document.querySelectorAll('details').forEach(el=>{
   const summary=Array.from(el.children).find(e=>e.tagName==='SUMMARY');
   if(!summary||typeof el.animate!=='function')return;
   const state={el,summary,desired:el.open,animation:null,inert:[],style:{height:el.style.height,overflow:el.style.overflow}};
   disclosures.set(el,state);
   summary.addEventListener('click',event=>{
     // Keep native keyboard-generated clicks, skip unrelated interactive descendants.
     if(event.defaultPrevented||event.button!==0||event.target.closest('a,button,input,select,textarea,label'))return;
     if(reduce.matches&&!state.animation)return;
     event.preventDefault();toggle(state);
   });
 });
 function settle(){for(const s of disclosures.values())if(s.animation)finish(s)}
 const revealTargets=[
   '.mg-hero>div','.mg-visual','.mg-block>h2','.mg-example article','.mg-toc','.mg-related>h2','.mg-card',
   '#rel>.card','main#updates>.ru','main#updates>.en','.yb-archive h1','.yb-archive .lede','.yb-archive details>summary',
   '.pv .rv','.pv-ht','.nf .ru','.nf .en','.nf-btns','body>main>.ru h1','body>main>.en h1','body>main>.ru pre','body>main>.en pre',
   'body>h1','body>section'
 ].join(',');
 const observed=new WeakSet();
 let observer=null;
 if('IntersectionObserver' in window){
   observer=new IntersectionObserver(entries=>{
     for(const entry of entries) {
       if(!entry.isIntersecting)continue;
       observer.unobserve(entry.target);enter(entry.target);
     }
   },{threshold:0.02});
 }
 const watch=(container=document)=>{
   if(!observer)return;
   container.querySelectorAll(revealTargets).forEach(el=>{
     if(observed.has(el))return;observed.add(el);observer.observe(el);
   });
 };
 watch();
 function visible(el){
   const box=el.getBoundingClientRect();
   return box.height>1&&box.top<window.innerHeight&&box.bottom>0;
 }
 new MutationObserver(()=>{
   settle(); // Natural disclosure height can change between the two languages.
   const targets=[...document.querySelectorAll(revealTargets)].filter(el=>visible(el));
   for(const el of targets) {
     if(targets.some(other=>other!==el&&other.contains(el)))continue;
     enter(el,4);
   }
 }).observe(document.documentElement,{attributes:true,attributeFilter:['lang']});
 const rel=document.getElementById('rel');
 if(rel)new MutationObserver(()=>watch(rel)).observe(rel,{childList:true});
 const messages=document.getElementById('messages');
 if(messages)new MutationObserver(()=>{if(messages.childElementCount)enter(messages,5)}).observe(messages,{childList:true});
 // Width/orientation changes settle any animation to the native, auto-height layout.
 let width=window.innerWidth;
 addEventListener('resize',()=>{if(width!==window.innerWidth){width=window.innerWidth;settle()}},{passive:true});
 const onMotion=()=>{if(reduce.matches){settle();for(const a of animations.values())a.cancel();animations.clear()}};
 if(reduce.addEventListener)reduce.addEventListener('change',onMotion);else if(reduce.addListener)reduce.addListener(onMotion);
 addEventListener('pagehide',settle);
})();
