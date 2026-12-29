(() => {
  'use strict';
  const $ = (sel,root=document)=>root.querySelector(sel);
  const all = (sel,root=document)=>Array.from(root.querySelectorAll(sel));
  const motion = matchMedia('(prefers-reduced-motion: reduce)');
  const G=window.gsap, ST=window.ScrollTrigger;
  if(G && ST) G.registerPlugin(ST);
  const animated=()=>G && ST && !motion.matches;
  const stored=(()=>{try{return localStorage.getItem('mico-lang')}catch{}})();
  let lang=new URLSearchParams(location.search).get('lang')||stored||navigator.language;
  lang=lang.startsWith('ru')?'ru':'en';
  const tr=(ru,en)=>lang==='en'?en:ru;
  const strings=all('[data-en]').map(el=>[el,el.innerHTML]);
  const desc=$('meta[name=description]'),meta=desc.content;
  const header=$('header'),menu=$('#menu'),sheet=$('#sheet');
  const scenes=all('.scene'),buttons=all('.dots button'),story=$('#whatsnew');
  const cloud=$('#cloud'),modes=all('.switches button',cloud);
  const title=document.title;
  let index=0,sceneTL,modelTL,trigger,group='code',sample=0,agentTL;
  const pets=['mascot','speaker','paint'].map(id=>MicoLive.create($('#'+id),{appear:false}));
  function greet(){
    const pet=pets[0];
    if(!motion.matches){pet.jump(223);pet.setMood('excited',1.45)}
    $('#greet').textContent=tr('Привет!','Hello!');
    clearTimeout(greet.delay);
    greet.delay=setTimeout(()=>$('#greet').textContent=tr('Я слушаю','I’m listening'),1650);
  }
  $('.pet').onclick=greet;
  const hero = $('#hero');
  const petButton = $('.pet');
  hero.addEventListener('pointermove', event => {
    if (motion.matches || event.pointerType !== 'mouse') return;
    const bounds = hero.getBoundingClientRect();
    petButton.style.setProperty('--pet-x', ((event.clientX - bounds.left) / bounds.width - .5) * 32 + 'px');
    petButton.style.setProperty('--pet-y', ((event.clientY - bounds.top) / bounds.height - .5) * 22 + 'px');
  }, {passive:true});
  hero.addEventListener('pointerleave', () => {
    petButton.style.removeProperty('--pet-x');
    petButton.style.removeProperty('--pet-y');
  });
  all('.tools .card').forEach(card => {
    card.addEventListener('pointermove', event => {
      if (motion.matches || event.pointerType !== 'mouse') return;
      const bounds = card.getBoundingClientRect();
      card.style.setProperty('--beam-x', event.clientX - bounds.left + 'px');
      card.style.setProperty('--beam-y', event.clientY - bounds.top + 'px');
      card.classList.add('beam');
    }, {passive:true});
    card.addEventListener('pointerleave', () => card.classList.remove('beam'));
  });
  all('.dl').forEach(el=>{if(window.MICOSITE?.download)el.href=MICOSITE.download});
  function refresh(){if(G && ST) requestAnimationFrame(()=>ST.refresh())}
  function showMenu(open){
    menu.setAttribute('aria-expanded',String(open));
    sheet.hidden=!open;header.classList.toggle('open',open);
    if(open && animated())G.fromTo('#sheet a',{y:8,opacity:0},{y:0,opacity:1,stagger:.027,duration:.32,overwrite:true});
  }
  menu.onclick=()=>showMenu(sheet.hidden);
  document.addEventListener('keydown',e=>{if(e.key==='Escape'&&!sheet.hidden){showMenu(false);menu.focus()}});
  document.addEventListener('click',e=>{if(!sheet.hidden && (!header.contains(e.target)||e.target.closest('a')))showMenu(false)});
  matchMedia('(min-width:981px)').addEventListener('change',()=>showMenu(false));
  const links=all('nav a');
  // Same-page links also work when index.html is opened directly.
  all('a[href^="#"]').forEach(a=>a.addEventListener('click',e=>{
    if(!a.hash || a.classList.contains('skip-link') || !animated() || e.ctrlKey || e.metaKey || e.shiftKey)return;
    const target=$(a.hash); if(!target)return;
    e.preventDefault();showMenu(false);
    if(location.hash!==a.hash){try{history.pushState(null,'',a.hash)}catch{}}
    target.scrollIntoView({behavior:'smooth'});
  }));
  function track(){
    const y=scrollY,remaining=document.documentElement.scrollHeight-innerHeight;
    header.classList.toggle('scrolled',y>14);
    $('.progress').style.transform='scaleX('+Math.min(1,Math.max(0,y/Math.max(1,remaining)))+')';
    links.forEach(a=>{const r=$(a.hash).getBoundingClientRect();a.classList.toggle('active',r.top<innerHeight*.45 && r.bottom>innerHeight*.45)});
  }
  window.addEventListener('scroll',track,{passive:true}); track();
  // Native scrolling stays in control. A short timeline finishes even when a gesture ends mid-transition.
  function showScene(next,instant=false){
    if(next===index && !instant)return;
    const prev=scenes[index], el=scenes[next], direction=next>index?1:-1;
    sceneTL?.kill();
    scenes.forEach((s,i)=>{
      s.setAttribute('aria-hidden',String(i!==next));
      buttons[i].setAttribute('aria-pressed',String(i===next));
      s.style.visibility='';
      s.style.opacity='';
    });
    index=next;
    $('#count').textContent='0'+(index+1)+' / 06';
    $('#prev').disabled=!index;$('#next').disabled=index===5;
    story.style.setProperty('--tone',el.style.getPropertyValue('--t'));
    if(!G)return;
    G.set(all('.copy > *, .drawing, .part,.chart i,.memory .line i',el),{clearProps:'transform,opacity,clipPath'});
    if(instant || !animated())return;
    sceneTL=G.timeline({defaults:{ease:'power3.out'}});
    prev.style.visibility='visible';
    sceneTL.to(prev,{opacity:0,duration:.16,onComplete:()=>{prev.style.visibility='';prev.style.opacity=''}},0)
      .fromTo(all('.copy > *',el),{opacity:0,y:direction*28},{opacity:1,y:0,stagger:.055,duration:.51},.115)
      .fromTo($('.drawing',el),{opacity:0,y:direction*32,scale:.92},{opacity:1,y:0,scale:1,duration:.65},.095)
      .fromTo(all('.part',el),{opacity:0,y:direction*18},{opacity:1,y:0,stagger:.09,duration:.49},.17);
    if(index===1)sceneTL.fromTo('.memory .line i',{scale:.65},{scale:1,duration:.55,ease:'back.out(2)'},.44);
    if(index===3)sceneTL.fromTo('.crop',{clipPath:'inset(0 100% 0 0)'},{clipPath:'inset(0 0% 0 0)',duration:.46},.12);
    if(index===5)sceneTL.fromTo('.phone',{x:42},{x:0,duration:.6},.15);
    if(index===2)sceneTL.fromTo('.chart i',{scaleY:0},{scaleY:1,duration:.48,stagger:.045},.32);
  }
  function navigate(i){
    const target=Math.min(5,Math.max(0,i));
    if(trigger){
      const y=trigger.start+(trigger.end-trigger.start)*(.06+.88*target/5);
      window.scrollTo({top:y,behavior:Math.abs(target-index)>1?'instant':'smooth'});
    }else showScene(target);
  }
  buttons.forEach((el,i)=>el.onclick=()=>navigate(i));
  $('#prev').onclick=()=>navigate(index-1);$('#next').onclick=()=>navigate(index+1);
  story.onkeydown=e=>{
    if(!['ArrowLeft','ArrowRight'].includes(e.key))return;
    e.preventDefault();const n=Math.min(5,Math.max(0,index+(e.key==='ArrowRight'?1:-1)));
    navigate(n);buttons[n].focus({preventScroll:true});
  };
  let finger;
  $('.slides').addEventListener('touchstart',e=>{finger=e.touches.length===1?e.touches[0]:null},{passive:true});
  $('.slides').addEventListener('touchend',e=>{
    if(!finger)return;
    const dx=e.changedTouches[0].clientX-finger.clientX,dy=e.changedTouches[0].clientY-finger.clientY;
    if(Math.abs(dx)>50 && Math.abs(dx)>Math.abs(dy)*1.6)navigate(index-Math.sign(dx));
    finger=null;
  },{passive:true});
  const tall=matchMedia('(min-height:720px), (min-width:761px) and (min-height:550px)');
  function mountStory(){
    trigger?.kill();trigger=null;
    story.classList.toggle('pinned',Boolean(animated()&&tall.matches));
    const controls=$('.controls');
    if(story.classList.contains('pinned') && controls.getBoundingClientRect().bottom - $('.stick').getBoundingClientRect().top > $('.stick').offsetHeight)
      story.classList.remove('pinned');
    if(story.classList.contains('pinned')){
      const update=t=>showScene(Math.min(5,Math.floor(t.progress*6)));
      trigger=ST.create({trigger:story,start:'top top',end:()=>'+='+(story.offsetHeight-$('.stick').offsetHeight),onUpdate:update,onRefresh:update});
    }
    showScene(index,true);refresh();
  }
  tall.addEventListener('change',mountStory);
  function choose(mode,instant=false){
    modelTL?.kill();
    cloud.dataset.mode=mode;
    modes.forEach((b,i)=>{
      b.setAttribute('aria-pressed',String(i===mode));
      for(const row of [all('.model')[i],all('.query')[i]])row.setAttribute('aria-hidden',String(i!==mode));
    });
    const text=all('#cloud [aria-hidden=false]>*');
    if(G)G.set(text,{clearProps:'transform,opacity,clipPath'});
    if(!animated()||instant)return;
    modelTL=G.timeline({defaults:{ease:'power3.out'}})
      .fromTo('.crystal',{scale:.95,y:8},{scale:1,y:0,duration:.72},0)
      .fromTo(text,{opacity:0,y:10},{opacity:1,y:0,duration:.42,stagger:.06},0)
      .fromTo(text.at(-1),{clipPath:'inset(0 100% 0 0)'},{clipPath:'inset(0 0% 0 0)',duration:.95},.21);
  }
  modes.forEach((b,i)=>b.onclick=()=>choose(i));
  function paint(b){
    const c=b.dataset.c,pet=pets[2];
    all('.sw').forEach(x=>{x.classList.toggle('on',x===b);x.setAttribute('aria-pressed',String(x===b))});
    const apply=()=>{pet.col=c.slice(1).match(/../g).map(h=>parseInt(h,16));pet.draw(performance.now()/1000);$('.palette').style.setProperty('--pet',c)};
    paint.tl?.kill();
    if(animated()){
      paint.tl=G.timeline().to('#paint',{scaleX:.04,duration:.24,ease:'power2.in'}).call(apply)
      .to('#paint',{scaleX:1,duration:.47,ease:'back.out(1.3)'});
      pet.setMood('happy',1);
    }else{apply();$('#paint').style.transform=''}
  }
  all('.sw').forEach(b=>b.onclick=()=>paint(b));
  function showScores(){
    const container=$('#groups'),out=$('.numbers');
    container.replaceChildren();out.replaceChildren();
    Object.entries(scores).forEach(([k,v],i)=>{
      const b=document.createElement('button');b.textContent=tr(v.t,['Code & agents','Math & science','Language & context','Reasoning'][i]);
      b.setAttribute('aria-pressed',String(k===group));b.onclick=()=>{group=k;showScores();all('button',container)[i].focus({preventScroll:true});refresh()};container.append(b);
    });
    const cols=[tr('Тест','Benchmark'),'3-Ultra','3.5-Omni','4-708B'];
    const rows=[cols,...scores[group].r.map(x=>[x[0],...x.slice(2,5)])];
    rows.forEach((r,i)=>{
      const row=document.createElement('div');
      r.forEach((value,j)=>{
        const cell=document.createElement(!j||!i?'b':'span');
        cell.textContent=value==null?'—':typeof value==='number'?value.toLocaleString(lang):value;
        if(i&&j)cell.style.setProperty('--v',(value||0)+'%');
        row.append(cell);
      });out.append(row);
    });
  }
  function agent(k,play=true){
    agentTL?.kill();sample=k;
    const list=examples[lang],ex=list[k],tabs=$('#samples');
    if(!tabs.children.length)list.forEach((_,i)=>{const b=document.createElement('button');tabs.append(b);b.onclick=()=>agent(i)});
    all('button',tabs).forEach((b,i)=>{b.textContent=list[i].l;b.setAttribute('aria-pressed',String(i===k))});
    $('.prompt').textContent=ex.q[0].toUpperCase()+ex.q.slice(1);
    $('.terminal ol').replaceChildren(...ex.s.map(step=>{const li=document.createElement('li');li.textContent=step;return li}));
    $('.result').textContent=ex.c||tr('Готово','Done');
    if(!animated()||!play){if(G)G.set('.prompt,.result',{clearProps:'transform,opacity,clipPath'});return}
    agentTL=G.timeline().fromTo('.prompt,.terminal li,.result',{opacity:0,y:12},{opacity:1,y:0,duration:.38,ease:'power2.out',stagger:.26});
  }
  function expandLabel(){
    const on=$('.tools').classList.contains('all');
    $('#expand span').textContent=on?tr('Свернуть','Show less'):tr('Все инструменты','All tools');
    $('#expand').setAttribute('aria-expanded',String(on));
  }
  $('#expand').onclick=()=>{
    const active=$('.tools').classList.toggle('all');expandLabel();
    if(active && animated())G.fromTo('.tools .card:nth-child(n+7)',{opacity:0,y:20},{opacity:1,y:0,duration:.5,stagger:.045,overwrite:true});
    if(!active)$('#expand').scrollIntoView({block:'nearest'});
    refresh();
  };
  all('details').forEach(d=>d.addEventListener('toggle',()=>{
    if(animated()&&d.open)G.fromTo(d.lastElementChild,{opacity:0,y:-4},{opacity:1,y:0,duration:.35});
    refresh();
  }));
  function translate(){
    document.documentElement.lang=lang;
    strings.forEach(([el,ru])=>el.innerHTML=tr(ru,el.dataset.en));
    document.title=tr(title,'Mico AI for Windows 11 — download Reborn 2812 · upcoming 3012 beta');
    desc.content=tr(meta,'Mico AI for Windows 11. Download Reborn 2812 for voice, memory and documents, or read about the upcoming transition to beta testing with version 3012.');
    $('#lang').textContent=tr('EN','RU');$('#lang').title=tr('English','Русский');
    for(const [sel,ru,en] of [['#menu','Меню','Menu'],['.scroll','Что нового','What’s new'],['.pet','Поприветствовать Мико','Say hello to Mico'],['#prev','Назад','Previous'],['#next','Далее','Next']])$(sel).setAttribute('aria-label',tr(ru,en));
    try{localStorage.setItem('mico-lang',lang)}catch{}
    all('a[href*=".html"]').forEach(a=>{if(!a.classList.contains('dl'))a.href=a.getAttribute('href').split('?')[0]+'?lang='+lang});
    expandLabel();showScores();agent(sample,false);refresh();
  }
  $('#lang').onclick=()=>{lang=tr('en','ru');translate()};
  translate();showScene(0,true);mountStory();
  // Every decorative loop is scoped to its viewport. Native touch inertia is untouched.
  if(animated()){
    G.timeline({defaults:{ease:'power3.out'}})
      .from('.release',{opacity:0,y:13,duration:.6})
      .from('h1>span>span',{yPercent:102,opacity:0,duration:.88,stagger:.115},.07)
      .from('.intro .desc,.intro .cta',{opacity:0,y:17,duration:.68,stagger:.09},.37)
      .from('.face',{opacity:0,y:25,scale:.9,duration:1.04},.04)
      .from('.voice',{opacity:0,y:8,duration:.55},.7);
    G.fromTo('.stage .topline,.stage .slides,.stage .controls',{y:50,opacity:0},{y:0,opacity:1,stagger:.13,duration:.85,ease:'power3.out',scrollTrigger:{trigger:story,start:'top 73%',once:true}});
    G.fromTo('.palette',{y:30,scale:.86},{scale:1,y:-10,ease:'none',scrollTrigger:{trigger:'.palette',start:'top 98%',end:'center 45%',scrub:.6}});
    G.to('#hero .silk',{yPercent:-12,ease:'none',scrollTrigger:{trigger:'#hero',start:'top top',end:'bottom top',scrub:.6}});
    const wide = matchMedia('(min-width: 981px)').matches;
    G.to('#hero .face',{
      xPercent:wide ? -12 : 0, yPercent:wide ? -17 : -8, scale:wide ? .82 : .96, rotation:wide ? -8 : 0,
      ease:'none',scrollTrigger:{trigger:'#hero',start:'top top',end:'bottom top',scrub:.55}
    });
    all('.title,.features,.cloudcopy,.showcloud,.terminal,.specs,.faq,#final .wrap,.tools,#details').forEach(el=>{
      const items=el.matches('.tools')?all('.card',el).slice(0,6):Array.from(el.children);
      G.from(items,{opacity:0,y:32,duration:.78,stagger:.065,ease:'power3.out',scrollTrigger:{trigger:el,start:'top 91%',once:true}});
    });
    ST.create({trigger:'#agent',start:'top 60%',once:true,onEnter:()=>agent(sample)});
    const float=G.to('.float',{y:-12,repeat:-1,yoyo:true,ease:'sine.inOut',duration:2.6,paused:true});
    const waves=G.to('.cloudwaves',{x:-72,y:-10,repeat:-1,yoyo:true,ease:'sine.inOut',duration:4,paused:true});
    const stars=G.to('.face>.star',{scale:.62,opacity:.46,duration:1.4,yoyo:true,repeat:-1,stagger:.25,paused:true});
    const observer=new IntersectionObserver(entries=>entries.forEach(e=>{
      (e.target===cloud?[float,waves]:[stars]).forEach(t=>t.paused(!e.isIntersecting));
    }));
    observer.observe(cloud);observer.observe($('#hero'));
  }
  const visibility=new IntersectionObserver(entries=>entries.forEach(e=>e.target.classList.toggle('paused',!e.isIntersecting)));
  all('#hero,.stick').forEach(e=>visibility.observe(e));
  document.fonts.ready.then(refresh);
  motion.addEventListener('change',()=>{
    if(motion.matches && G && ST){
      ST.getAll().forEach(t=>{if(t.animation)t.animation.progress(1);t.kill()});
      G.globalTimeline.getChildren().forEach(t=>{if(t.repeat()!==-1)t.progress(1);t.kill()});
      G.set('.face,.palette,#hero .silk,.crystal',{clearProps:'transform'});
      pets.forEach(p=>{p.appear=null;p.draw(performance.now()/1000)});
    }else pets.forEach(p=>p.start());
    mountStory();
  });
})();
