(() => {
 'use strict';
 const root=document.getElementById('all-tools');
 if (!root) return;
 const filters=root.querySelector('.fc-filter');
 const buttons=[...root.querySelectorAll('[data-fc-filter]')];
 const groups=[...root.querySelectorAll('[data-fc-group]')];
 const status=root.querySelector('.fc-status');
 if (!filters||!status||!buttons.length||!groups.length) return;
 const english=()=>document.documentElement.lang.toLowerCase().startsWith('en');
 const reduced=matchMedia('(prefers-reduced-motion: reduce)');
 let current='all';
 filters.hidden=false;
 function reveal(el){
   if (reduced.matches||!el.animate) return;
   el.animate([{opacity:.5,transform:'translateY(7px)'},{opacity:1,transform:'translateY(0)'}],{duration:360,easing:'cubic-bezier(.18,.72,.25,1)'});
 }
 function select(value){
   if (value!=='all'&&!groups.some(g=>g.dataset.fcGroup===value)) return;
   if (value===current) return;
   current=value;
   for (const b of buttons) b.setAttribute('aria-pressed',String(b.dataset.fcFilter===current));
   let n=0;
   for (const group of groups) {
     const show=value==='all'||group.dataset.fcGroup===value;
     const wasHidden=group.hidden;
     group.hidden=!show;
     if(show){n+=group.querySelectorAll('.fc-card').length;if(wasHidden) reveal(group);}
   }
   status.textContent=english()?n+' capabilities shown.':'Показано возможностей: '+n+'.';
 }
 for(const b of buttons) b.addEventListener('click',()=>select(b.dataset.fcFilter));
 function openHash(){
   const id=location.hash.slice(1);
   const group=groups.find(g=>g.id===id);
   if(group&&group.hidden){select(group.dataset.fcGroup);requestAnimationFrame(()=>group.scrollIntoView({block:'start',behavior:'auto'}));}
 }
 window.addEventListener('hashchange',openHash);
 if ('IntersectionObserver' in window&&!reduced.matches) {
   const observer=new IntersectionObserver(entries=>{for(const e of entries) if(e.isIntersecting){reveal(e.target);observer.unobserve(e.target)}},{threshold:.1});
   root.querySelectorAll('.fc-group-head').forEach(el=>observer.observe(el));
 }
 openHash();
})();
