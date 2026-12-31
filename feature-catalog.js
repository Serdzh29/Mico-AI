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
 const H=window.HomeMotion;const deck=root.querySelector('.fc-groups');
 let current='all';
 filters.hidden=false;
 function select(value,animate=true){
   if(value!=='all'&&!groups.some(g=>g.dataset.fcGroup===value))return;
   if(value===current)return;
   current=value;
   for(const b of buttons)b.setAttribute('aria-pressed',String(b.dataset.fcFilter===current));
   let n=0;
   const update=()=>{
     for(const group of groups){
       const show=value==='all'||group.dataset.fcGroup===value;
       const wasHidden=group.hidden;
       group.hidden=!show;
       if(show){
         n+=group.querySelectorAll('.fc-card').length;
         if(animate&&wasHidden)H?.enter(group,9,.55);
       }
     }
   };
   if(H)H.height(deck,update,animate);else update();
   status.textContent=english()?n+' capabilities shown.':'Показано возможностей: '+n+'.';
 }
 for(const b of buttons)b.addEventListener('click',()=>select(b.dataset.fcFilter));
 document.addEventListener('mico:navigate',event=>{
   const target=event.detail?.target;
   const group=target?.closest?.('[data-fc-group]');
   if(group&&group.hidden)select(group.dataset.fcGroup,false);
 });

})();
