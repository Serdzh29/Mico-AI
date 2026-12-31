/* Homepage motion, independent of the native Mico renderer. */
(() => {
  'use strict'
  const reduced = matchMedia('(prefers-reduced-motion: reduce)')
  const ease = 'cubic-bezier(.22,.74,.24,1)'
  const active = new Map()
  const ghosts = new Map()
  const details = new Map()
  const groups = new Map()
  const motionOK = el => {
    if (!el?.animate||reduced.matches||document.hidden) return false
    const r=el.getBoundingClientRect()
    return r.bottom>=0&&r.top<=innerHeight&&r.right>=0&&r.left<=innerWidth
  }

  function cancel(el,key) {
    const a=active.get(el)?.get(key)
    if (a) a.cancel()
  }
  function play(el,key,frames,options={}) {
    cancel(el,key)
    if (!motionOK(el)) return null
    const a=el.animate(frames,{duration:300,easing:ease,...options})
    const map=active.get(el)||new Map()
    active.set(el,map);map.set(key,a)
    const clean=()=>{
      if (map.get(key)===a) map.delete(key)
      if (!map.size&&active.get(el)===map) active.delete(el)
    }
    a.addEventListener('finish',clean,{once:true})
    a.addEventListener('cancel',clean,{once:true})
    return a
  }
  function enter(el,distance=8,inputOpacity=.6) {
    return play(el,'enter',[{opacity:inputOpacity,transform:'translateY('+distance+'px)'},{opacity:1,transform:'translateY(0)'}],{duration:330})
  }
  function height(container, change, animate=true) {
    if (!container) { change();return }
    const first=container.getBoundingClientRect().height
    cancel(container,'height')
    change()
    const last=container.getBoundingClientRect().height
    if (animate&&first>0&&last>0&&Math.abs(last-first)>1&&motionOK(container)) {
      // A transient explicit height keeps the following page sections moving
      // smoothly. At the end natural height takes over, without a size jump.
      const d=Math.min(430,285+Math.abs(last-first)*.06)
      play(container,'height',[{height:first+'px',overflow:'clip'},{height:last+'px',overflow:'clip'}],{duration:d})
    }
  }
  function removeGhost(container){
    const g=ghosts.get(container)
    if(!g)return
    ghosts.delete(container)
    cancel(g,'leave')
    g.remove()
  }
  function snapshot(container,node) {
    if (!motionOK(container)||!node||node.hidden||!node.getBoundingClientRect().height)return null
    const host=container.getBoundingClientRect(),r=node.getBoundingClientRect(),clone=node.cloneNode(true)
    for (const el of [clone,...clone.querySelectorAll('*')]) {
      for (const attr of ['id','aria-live','aria-controls','aria-labelledby','name','autofocus']) el.removeAttribute(attr)
    }
    clone.hidden=false
    clone.style.margin='0'
    const overlay=document.createElement('div')
    overlay.className='hm-ghost';overlay.setAttribute('aria-hidden','true');overlay.inert=true
    Object.assign(overlay.style,{top:(r.top-host.top)+'px',left:(r.left-host.left)+'px',width:r.width+'px',height:r.height+'px'})
    overlay.append(clone)
    return overlay
  }
  function swap(container,previous,change,next,options={}) {
    if(!container){change();return}
    removeGhost(container)
    const old=snapshot(container,previous)
    if (options.resize) height(container,change,options.animate!==false)
    else change()
    const target=typeof next==='function'?next():next
    if (options.animate===false||!motionOK(container))return
    if (old) {
      container.append(old);ghosts.set(container,old)
      const cleanup=()=>{if(ghosts.get(container)===old)ghosts.delete(container);old.remove()}
      const a=play(old,'leave',[{opacity:1},{opacity:0,transform:'translateY(-3px)'}],{duration:245})
      if(a){a.addEventListener('finish',cleanup,{once:true});a.addEventListener('cancel',cleanup,{once:true})}
      else cleanup()
    }
    if(target)enter(target,5,old&&old.isConnected ? .25 : .55)
  }
  function finishDetail(state) {
    // Invalidate callbacks before cancelling to make rapid clicks reversible.
    const token=++state.token,a=state.animation
    state.animation=null
    if(a)a.cancel()
    state.el.open=state.wanted
    state.body.inert=!state.wanted
    state.body.classList.remove('hm-changing')
    state.el.dataset.hmOpen=String(state.wanted)
    state.summary.setAttribute('aria-expanded',String(state.wanted))
    return token
  }
  function setDetail(el,open,animate=true) {
    const s=details.get(el)
    if (!s) {el.open=open;return}
    open=!!open
    if(s.wanted===open) {
      if(!animate&&s.animation)finishDetail(s)
      return
    }
    if (open&&s.group) {
      for(const other of groups.get(s.group)||[]) if(other!==el&&details.get(other)?.wanted) setDetail(other,false,animate)
    }
    const h=el.open?s.body.getBoundingClientRect().height:0
    const op=el.open?Number(getComputedStyle(s.body).opacity):0
    const old=s.animation;const token=++s.token
    s.animation=null;if(old)old.cancel()
    s.wanted=open
    s.el.dataset.hmOpen=String(open)
    s.summary.setAttribute('aria-expanded',String(open))
    s.body.inert=!open
    if (!open&&s.body.contains(document.activeElement))s.summary.focus({preventScroll:true})
    el.open=true
    const end=open?s.inner.getBoundingClientRect().height:0
    el.dispatchEvent(new CustomEvent('mico:details-change',{detail:{open},bubbles:true}))
    if (!animate||!motionOK(s.body)||Math.abs(h-end)<.5) {finishDetail(s);return}
    s.body.classList.add('hm-changing')
    const a=s.body.animate([{height:h+'px',opacity:Number.isFinite(op)?op:1},{height:end+'px',opacity:open?1:0}],{
      duration:Math.min(360,235+Math.abs(h-end)*.28),easing:ease
    })
    s.animation=a
    a.addEventListener('finish',()=>{if(s.token===token&&s.animation===a)finishDetail(s)},{once:true})
  }
  function initDetails(){
    for(const el of document.querySelectorAll('main details')){
      const summary=el.querySelector(':scope > summary')
      if(!summary||details.has(el))continue
      const group=el.getAttribute('name')||'',body=document.createElement('div'),inner=document.createElement('div')
      body.className='hm-details-body';inner.className='hm-details-content'
      // Keep the original, real details/summary semantics. Only the body is wrapped
      // so the content's natural size can be measured without changing the document.
      while(summary.nextSibling)inner.append(summary.nextSibling)
      body.append(inner);el.append(body)
      const state={el,summary,body,inner,group,wanted:el.open,token:0,animation:null}
      details.set(el,state)
      if(group){
        if(!groups.has(group))groups.set(group,[])
        groups.get(group).push(el)
        // Native grouped details would instantly close the previous section
        // before its closing height can animate. Our enhanced group uses the
        // same single-open rule; with JS disabled the original name is intact.
        el.removeAttribute('name')
      }
      el.classList.add('hm-managed');el.dataset.hmOpen=String(el.open)
      summary.setAttribute('aria-expanded',String(el.open));body.inert=!el.open
      summary.addEventListener('click',event=>{
        if (event.defaultPrevented||event.button!==0)return
        event.preventDefault();setDetail(el,!state.wanted)
      })
      el.addEventListener('toggle',()=>{
        // Respect a native/programmatic change (e.g. find in page) after our
        // animations, but ignore the temporary open attribute during collapse.
        if(!state.animation&&el.open!==state.wanted){
          const open=el.open
          state.wanted=!open
          setDetail(el,open,false)
        }
      })
    }
  }
  function settle(){
    for(const state of details.values())if(state.animation)finishDetail(state)
    for(const [el,map] of [...active])for(const a of [...map.values()])a.cancel()
    for(const container of [...ghosts.keys()])removeGhost(container)
  }
  reduced.addEventListener('change',()=>{if(reduced.matches)settle()})
  addEventListener('resize',()=>{for(const state of details.values())if(state.animation)finishDetail(state)},{passive:true})
  document.addEventListener('visibilitychange',()=>{if(document.hidden)settle()})
  // Animate only coarse, discrete wheel notches. Trackpad momentum, touch, keys,
  // nested scrollers and zoom keep the platform's own behaviour.
  const desktop = matchMedia('(hover: hover) and (pointer: fine)')
  let movement=null, scrollFrame=0
  const root=()=>document.scrollingElement||document.documentElement
  const limit=()=>Math.max(0,root().scrollHeight-innerHeight)
  const clampY=(n,max)=>Math.max(0,Math.min(max,n))
  function endScroll(){
    if(scrollFrame)cancelAnimationFrame(scrollFrame)
    scrollFrame=0
    const old=movement;movement=null
    old?.end?.()
  }
  function toAnchor(el,animate,end) {
    endScroll()
    // An explicit pixel target keeps sticky-header clearance consistent in
    // every engine. Never tween document position for reduced-motion visitors.
    const margin=parseFloat(getComputedStyle(el).scrollMarginTop)||0
    const dest=clampY(el.getBoundingClientRect().top+scrollY-margin,limit()),from=scrollY
    if(!animate||reduced.matches||Math.abs(dest-from)<3){
      scrollTo({top:dest,behavior:'instant'});end?.();return
    }
    const started=performance.now(),duration=Math.min(820,330+6.2*Math.sqrt(Math.abs(dest-from)))
    const state=movement={kind:'anchor',last:from,end}
    const tick=now=>{
      if(movement!==state)return
      if(Math.abs(scrollY-state.last)>3){endScroll();return}
      const t=Math.max(0,Math.min(1,(now-started)/duration))
      // Soft acceleration, a long deceleration; no motion after arrival.
      const e=t*t*t*(10+t*(-15+6*t))
      scrollTo({top:from+(dest-from)*e,behavior:'instant'});state.last=scrollY
      if(t<1)scrollFrame=requestAnimationFrame(tick);else endScroll()
    }
    scrollFrame=requestAnimationFrame(tick)
  }
  function wheelTick(now){
    const s=movement;if(s?.kind!=='wheel')return
    if(Math.abs(scrollY-s.last)>3){endScroll();return}
    const dt=Math.max(1,Math.min(64,now-s.time));s.time=now
    const remaining=s.goal-s.at
    s.at=Math.abs(remaining)<.8?s.goal:s.at+remaining*(1-Math.exp(-dt/77))
    scrollTo({top:s.at,behavior:'instant'});s.last=scrollY
    if(s.at===s.goal||Math.abs(s.last-s.at)>2){endScroll();return}
    scrollFrame=requestAnimationFrame(wheelTick)
  }
  function nestedWheel(event){
    for(const el of event.composedPath()){
      if(el===document.body||el===document.documentElement)break
      if(!(el instanceof Element))continue
      if(el.matches('input,select,textarea,[contenteditable]:not([contenteditable="false"]),[role="slider"],[role="listbox"],[data-native-scroll]'))return true
      if(el.scrollHeight>el.clientHeight+1&&/^(auto|scroll|overlay)$/.test(getComputedStyle(el).overflowY))return true
    }
    return false
  }
  let fineUntil=0
  function handleWheel(e) {
    const now=performance.now(),dy=e.deltaY
    if(movement?.kind==='anchor')endScroll()
    if(e.defaultPrevented||!e.cancelable||reduced.matches||!desktop.matches||
      e.ctrlKey||e.metaKey||e.altKey||e.shiftKey||e.deltaX!==0||!dy||e.deltaMode===2){endScroll();return}
    // A short stream containing even one fractional/small value belongs to a
    // precision device; do not intercept its occasional 100/120px samples.
    const notch=e.deltaMode===1||(Number.isInteger(dy)&&Math.abs(dy)>=90&&
      (Math.abs(dy)%100===0||Math.abs(dy)%120===0))
    if(!notch){fineUntil=now+230;endScroll();return}
    if(now<fineUntil||nestedWheel(e)){endScroll();return}
    const pos=scrollY,amount=dy*(e.deltaMode===1?16:1),max=limit()
    if((amount<0&&pos<=0)||(amount>0&&pos>=max-1)){endScroll();return}
    e.preventDefault()
    let s=movement
    if(s?.kind!=='wheel'||Math.sign(s.goal-s.at)!==Math.sign(amount)||Math.abs(pos-s.last)>3){
      endScroll();s=movement={kind:'wheel',at:pos,last:pos,goal:pos,time:now}
    }
    s.goal=clampY(s.goal+amount,max)
    if(!scrollFrame)scrollFrame=requestAnimationFrame(wheelTick)
  }
  addEventListener('wheel',handleWheel,{passive:false})
  addEventListener('touchstart',endScroll,{passive:true,capture:true})
  addEventListener('pointerdown',endScroll,{passive:true,capture:true})
  addEventListener('keydown',e=>{if(['ArrowUp','ArrowDown','PageDown','PageUp',' ','Home','End','Tab','Escape'].includes(e.key))endScroll()},{capture:true})
  addEventListener('resize',endScroll,{passive:true})
  addEventListener('pagehide',endScroll)
  reduced.addEventListener('change',endScroll)
  document.addEventListener('visibilitychange',()=>{if(document.hidden)endScroll()})

  function revealAll() {
    if(!('IntersectionObserver' in window))return
    // All content is initially real, visible HTML. Only entering elements get
    // finite animations: a disabled script, a missed event or a failed frame
    // can never leave articles blank or offscreen.
    const selector=[
      '.pitch .eyebrow','.pitch h1','.pitch > p:first-of-type','.pitch .cta',
      '.product-jump > a','.section-no','.showcase h2','.features > details','.shot',
      '.fs-heading','.fs-interactive','.fs-routines','.fs-note','.fs-living-stage','.fs-living-cards > article',
      '.fc-head','.fc-group-head','.fc-card','.release-grid','.release-capture','.release-features article',
      '.questions h2','.questions details','.final h2','#guides .links > div','[data-scroll-reveal]'
    ].join(',')
    const io=new IntersectionObserver(entries=>{
      const batch=new Map()
      for(const e of entries){
        if(!e.isIntersecting)continue
        const el=e.target;io.unobserve(el)
        const r=el.getBoundingClientRect()
        if(reduced.matches||document.hidden||r.bottom<0||r.top>=innerHeight)continue
        const key=el.parentElement,n=batch.get(key)||0
        batch.set(key,n+1)
        const figure=el.matches('.shot,.fs-interactive,.release-capture,.fs-living-stage')
        const title=el.matches('h1,h2,.fs-heading,.fc-head,.fc-group-head,.section-no')
        const dy=figure?26:title?27:19
        const frames=[{opacity:figure?.36:.24,translate:'0 '+dy+'px'},{opacity:1,translate:'0 0'}]
        play(el,'reveal',frames,{duration:figure?740:title?670:570,delay:Math.min(n,3)*54,fill:'backwards',easing:'cubic-bezier(.19,.75,.2,1)'})
      }
    },{rootMargin:'0px 0px -18px 0px',threshold:0})
    document.querySelectorAll(selector).forEach(el=>io.observe(el))
  }
  window.HomeMotion={reduced,motionOK,play,cancel,enter,height,swap,initDetails,setDetail,revealAll,settle,toAnchor,endScroll}
})()
