(() => {
  const $ = selector => document.querySelector(selector)
  const H=window.HomeMotion
  document.documentElement.classList.add('enhanced')
  const config = window.MICOSITE
  if (config) {
    $('.version').textContent = config.publishedBuild
    document.querySelectorAll('.download').forEach(link => link.href = config.download)
  }

  let lang = new URLSearchParams(location.search).get('lang')
  try {
    lang ||= localStorage.getItem('mico-lang')
    if (lang === 'en' || lang === 'ru') localStorage.setItem('mico-lang', lang)
  } catch {}
  const en = lang === 'en'
  const language = $('.lang')
  language.href = (en ? '?lang=ru' : '?lang=en') + location.hash
  if (en) {
    document.documentElement.lang = 'en'
    document.title = 'Mico AI — Free AI assistant for Windows 11'
    document.querySelectorAll('[data-en]').forEach(el => el.textContent = el.dataset.en)
    document.querySelectorAll('[data-aria-en]').forEach(el => el.setAttribute('aria-label',el.dataset.ariaEn))
    document.querySelectorAll('[data-alt-en]').forEach(el => el.alt=el.dataset.altEn)
    document.querySelector('meta[name="description"]').content = 'Mico is a free desktop AI companion for Windows 11. Talk, control Windows, find files and read text on screen. Cloud AI uses your own key.'
    document.querySelectorAll('a[href$=".html"]').forEach(link => {
      if (link.pathname.includes('guide')) link.href = link.href.replace('.html','-en.html')
      else if (!link.pathname.endsWith('companion.html')) link.search = 'lang=en'
    })
    language.hreflang = 'ru'
    language.setAttribute('aria-label','Русский')
    $('.lang span').textContent = 'RU'
    $('.menu').setAttribute('aria-label','Menu')
    $('.next').setAttribute('aria-label','Next example')
  }

  const menu = $('.menu')
  const nav = $('#nav')
  const mobile = matchMedia('(max-width: 1000px)')
  let menuOpen=false,menuAnimation=null,menuToken=0
  function setMenu(open,animate=true){
    open=!!(mobile.matches&&open)
    if(open===menuOpen&&animate)return
    const wasShown=nav.classList.contains('open'),h=wasShown?nav.getBoundingClientRect().height:0
    const opacity=wasShown?Number(getComputedStyle(nav).opacity):0
    const token=++menuToken
    menuAnimation?.cancel();menuAnimation=null
    menuOpen=open
    menu.setAttribute('aria-expanded',String(open));nav.inert=mobile.matches&&!open
    nav.classList.remove('hm-menu-changing')
    if (!mobile.matches){nav.classList.remove('open');nav.inert=false;return}
    if (open)nav.classList.add('open')
    if(!animate||!H?.motionOK(nav)||(!open&&!wasShown)){
      nav.classList.toggle('open',open);return
    }
    const end=open?nav.getBoundingClientRect().height:0
    // The menu is naturally sized when open; it is never a fixed-height panel.
    nav.classList.add('hm-menu-changing')
    menuAnimation=nav.animate([
      {height:h+'px',opacity:Number.isFinite(opacity)?opacity:1,transform:open?'translateY(-5px)':'translateY(0)'},
      {height:end+'px',opacity:open?1:0,transform:open?'translateY(0)':'translateY(-5px)'}
    ],{duration:open?260:220,easing:'cubic-bezier(.22,.74,.24,1)'})
    menuAnimation.addEventListener('finish',()=>{
      if(token!==menuToken)return
      nav.classList.toggle('open',open);nav.classList.remove('hm-menu-changing');menuAnimation=null
    },{once:true})
  }
  setMenu(false,false)
  menu.addEventListener('click',e=>{
    const open=!menuOpen;setMenu(open)
    if(open&&e.detail===0)nav.querySelector('a')?.focus({preventScroll:true})
  })
  document.addEventListener('click',e=>{
    if(menuOpen&&!menu.contains(e.target)&&(!nav.contains(e.target)||e.target.closest('a')))setMenu(false)
  })
  document.addEventListener('keydown',e=>{
    if(e.key==='Escape'&&menuOpen){setMenu(false);menu.focus({preventScroll:true})}
  })
  mobile.addEventListener('change',()=>setMenu(false,false))
  matchMedia('(prefers-reduced-motion: reduce)').addEventListener('change',()=>setMenu(menuOpen,false))
  H?.initDetails()

  const waves = $('.sound')
  for (let i = 0; i < 26; i++) {
    const path = document.createElementNS(waves.namespaceURI, 'path')
    const t = i / 25
    path.setAttribute('d', 'M0 ' + (262-120*t) +
      ' C 155 '+(326-114*t)+' 208 '+(34+315*t)+' 350 '+(202+16*t)+
      ' S 525 '+(366-198*t)+' 645 '+(204-50*t)+
      ' S 797 '+(84+283*t)+' 960 '+(92+70*t))
    path.setAttribute('stroke', i < 13 ? 'var(--heat)' : 'var(--blush)')
    path.setAttribute('opacity', String(0.11+0.18*Math.sin(t*Math.PI)))
    waves.appendChild(path)
  }

  const reduced = matchMedia('(prefers-reduced-motion: reduce)')
  const canvas = $('#mico')
  const pet = $('[data-mico-pet="hero"]')
  let mico
  function motion() {
    canvas.hidden = true
    $('.still').hidden = false
    pet.hidden = true
    if (reduced.matches) {
      mico?.setEnabled(false)
      return
    }
    if (!window.MicoOriginal) return
    try {
      canvas.hidden = false
      mico ||= MicoOriginal.create(canvas, {mood:'idle',ambient:true})
      mico.setEnabled(true)
      mico.resize()
      $('.still').hidden = true
      pet.hidden = false
    } catch {
      canvas.hidden = true
      mico?.setEnabled(false)
    }
  }
  pet.addEventListener('click', () => mico?.pet())
  motion()
  reduced.addEventListener('change',motion)

  // Reuse the original mascot with a celebratory heart expression.
  const holidayCanvas = $('#ny-mico'), holidayStill = $('#ny-still')
  let holidayMico
  function holidayMotion() {
    if (!holidayCanvas || !holidayStill) return
    holidayCanvas.hidden = true
    holidayStill.hidden = false
    holidayMico?.setEnabled(false)
    if (reduced.matches || !window.MicoOriginal) return
    try {
      holidayCanvas.hidden = false
      holidayMico ||= MicoOriginal.create(holidayCanvas, {mood:'love',ambient:false})
      holidayMico.setEnabled(true)
      holidayMico.resize()
      holidayStill.hidden = true
    } catch {
      holidayMico?.setEnabled(false)
      holidayCanvas.hidden = true
      holidayStill.hidden = false
    }
  }
  holidayMotion()
  reduced.addEventListener('change',holidayMotion)

  function enter(el,distance=7){H?.enter(el,distance)}
  H?.revealAll()
  const examples = en ? [
    ['“Find the file named Report.”','Mico looks for matching file names on your PC.','thinking'],
    ['“Turn down the volume.”','Mico lowers the system volume.','happy'],
    ['“Turn these notes into slides.”','Mico prepares a presentation draft.','proud']
  ] : [
    ['«Найди файл с названием „Отчёт“»','Mico ищет совпадения в названиях файлов на ПК.','thinking'],
    ['«Сделай звук потише»','Mico уменьшает громкость Windows.','happy'],
    ['«Собери из заметок презентацию»','Mico готовит черновик слайдов.','proud']
  ]
  let example = 0
  $('.next').hidden = false
  $('.next').onclick = () => {
    example = (example+1)%examples.length
    const [phrase,result,mood] = examples[example]
    $('#phrase').textContent=phrase
    $('#demo-result').textContent=result
    $('#step-num').textContent='0'+(example+1)+' / 03'
    if (!reduced.matches) { mico?.setMood(mood,2.8); enter($('.demo-copy'),5) }
  }

  const frame = $('.shot')
  const shot = $('.shot img')
  const labels = {
    'voice-call':['Голосовой звонок','Voice call'],
    'tool-catalogue':['Каталог инструментов','Tool catalogue'],
    'lens':['Mico Lens','Mico Lens'],
    'day':['Мой день','My Day'],
    'documents-studio':['Документы','Documents'],
    'knowledge-base':['База знаний','Knowledge base']
  }
  const shotBody = $('.shot-body')
  const diagramFor = id => id==='lens'?$('.lens-print'):id==='day'?$('.day-print'):shot
  // Four modest real screenshots can be cached before the first click. Do not
  // fetch them until the feature area approaches the viewport.
  if ('IntersectionObserver' in window) {
    const prefetch = new IntersectionObserver(entries=>{
      if(!entries[0].isIntersecting)return
      prefetch.disconnect()
      Object.keys(labels).filter(id=>id!=='lens'&&id!=='day').forEach(id=>{const img=new Image();img.src='release-images/2812/'+id+'.png'})
    },{rootMargin:'260px'})
    prefetch.observe(frame)
  }
  function displayFeature(item) {
    if (!item.open || (item.dataset.hmOpen==='false')) return
    const id=item.dataset.image
    const diagram=id==='lens'||id==='day'
    const name=labels[id]?.[en?1:0]||'Mico'
    const prior=frame.dataset.active,changed=prior!==id
    const change=()=>{
      frame.dataset.active=id
      $('#shot-kind').textContent=diagram?(en?'Illustrated example':'Иллюстрация сценария'):(en?'App screenshot · 2812':'Снимок приложения · 2812')
      $('#shot-name').textContent=name
      shot.hidden=diagram
      $('.lens-print').hidden=id!=='lens'
      $('.day-print').hidden=id!=='day'
      if(!diagram){
        shot.alt='Mico AI · '+name
        const src='release-images/2812/'+id+'.png'
        if(shot.getAttribute('src')!==src)shot.src=src
      }
    }
    if(prior&&changed&&H)H.swap(shotBody,diagramFor(prior),change,()=>diagramFor(id))
    else change()
  }
  document.querySelectorAll('.features details').forEach(item=>{
    item.addEventListener(H?'mico:details-change':'toggle',()=>displayFeature(item))
    displayFeature(item)
  })
  const aliases={whatsnew:'update',beta:'update',yearbook:'year2026',year:'year2026',colors:'living-showcase',details:'all-tools',cloud:'cloud-showcase',agent:'pilot-showcase',ucmp:'all-tools',app:'hero',site:'hero',pilot:'pilot-showcase',features:'abilities',download:'final',tools:'all-tools'}
  function targetFor(hash){
    let id
    try{id=decodeURIComponent(hash.slice(1))}catch{return null}
    if(!id)return null
    return document.getElementById(aliases[id]||id)
  }
  // One state drives the desktop navigation and the mobile menu. A clicked
  // destination wins immediately; the reader's own next gesture releases it.
  const navLinks=[...nav.querySelectorAll('a[href^="#"]')]
  const areas=[
    ['abilities','abilities'],['examples','examples'],['cloud-showcase','abilities'],
    ['pilot-showcase','abilities'],['living-showcase','abilities'],['all-tools','all-tools'],
    ['update','update'],['faq','faq'],['final',null],['guides','guides']
  ].map(([id,key])=>({el:document.getElementById(id),key,y:0})).filter(x=>x.el)
  let selected,locked=false,spyFrame=0,dirty=true,pageEnd=0,probe=0
  function setActive(key){
    if(selected===key)return
    selected=key
    for(const a of navLinks){
      if(a.hash.slice(1)===key)a.setAttribute('aria-current','location')
      else a.removeAttribute('aria-current')
    }
  }
  function spy(){
    spyFrame=0
    if(dirty){
      const y=scrollY
      for(const a of areas)a.y=a.el.getBoundingClientRect().top+y
      pageEnd=Math.max(0,document.documentElement.scrollHeight-innerHeight)
      probe=Math.max(108,Math.min(225,innerHeight*.26))
      dirty=false
    }
    if(locked)return
    let key=null
    if(pageEnd>0&&scrollY>=pageEnd-2)key='guides'
    else for(const a of areas){if(a.y>scrollY+probe)break;key=a.key}
    setActive(key)
  }
  function queueSpy(layout=false){
    dirty=dirty||layout
    if(!spyFrame)spyFrame=requestAnimationFrame(spy)
  }
  const refresh=()=>queueSpy(true)
  addEventListener('scroll',()=>queueSpy(),{passive:true})
  addEventListener('resize',refresh,{passive:true})
  if('ResizeObserver' in window){
    const ro=new ResizeObserver(refresh)
    for(const el of [document.querySelector('main'),document.querySelector('.intro'),...areas.map(a=>a.el)])if(el)ro.observe(el)
  }
  document.fonts?.ready?.then(refresh)
  document.addEventListener('mico:details-change',refresh)
  queueSpy(true)
  function navigate(hash,{animate=false,focus=false}={}){
    language.hash=hash
    const target=targetFor(hash||'#hero')
    H?.endScroll()
    if(!target){locked=false;refresh();return}
    H?.settle()
    // Catalogue filtering and details expansion are synchronous for deep links.
    // Only one scroll is requested after the target has become visible.
    document.dispatchEvent(new CustomEvent('mico:navigate',{detail:{target}}))
    if(target.matches('details'))H?H.setDetail(target,true,false):target.open=true
    if(focus){
      const focusTarget=target.matches('details')?target.querySelector('summary'):target
      if(!focusTarget.matches('a,button,input,summary,[tabindex]'))focusTarget.tabIndex=-1
      focusTarget.focus({preventScroll:true})
    }
    const area=areas.find(a=>a.el===target||a.el.contains(target))
    locked=true;setActive(area?.key||null)
    const arrived=()=>{locked=false;refresh()}
    if(H?.toAnchor)H.toAnchor(target,animate,arrived)
    else {target.scrollIntoView({block:'start',behavior:'instant'});arrived()}
  }
  let hashFrame=0
  function scheduleHash(){
    if(hashFrame)cancelAnimationFrame(hashFrame)
    hashFrame=requestAnimationFrame(()=>{hashFrame=0;navigate(location.hash)})
  }
  document.addEventListener('click',e=>{
    if(e.defaultPrevented||e.button!==0||e.ctrlKey||e.metaKey||e.altKey||e.shiftKey)return
    const link=e.target.closest('a[href^="#"]')
    if(!link||link.hasAttribute('download')||(link.target&&link.target!=='_self'))return
    const hash=link.getAttribute('href')
    if(!targetFor(hash))return
    e.preventDefault()
    if(hashFrame){cancelAnimationFrame(hashFrame);hashFrame=0}
    if(location.hash!==hash)history.pushState(null,'',hash)
    setMenu(false)
    navigate(hash,{animate:true,focus:true})
  })
  window.addEventListener('hashchange',scheduleHash)
  if(location.hash){
    scheduleHash()
    // Browsers may apply their native fragment after deferred scripts have
    // run. Some historical hashes also name a newer FAQ detail. Resolve the
    // original destination after that initial jump, never after user input.
    const initial=location.hash, early=new AbortController()
    for(const type of ['pointerdown','wheel','touchstart','keydown'])addEventListener(type,()=>early.abort(),{passive:true,once:true,signal:early.signal})
    addEventListener('pageshow',event=>{
      if(!event.persisted&&!early.signal.aborted&&location.hash===initial)scheduleHash()
      early.abort()
    },{once:true})
  }

})()
