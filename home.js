(() => {
  const $ = selector => document.querySelector(selector)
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

  window.addEventListener('hashchange', () => {
    language.hash = location.hash
  })
  const menu = $('.menu')
  function setMenu(open) {
    $('#nav').classList.toggle('open', open)
    menu.setAttribute('aria-expanded', String(open))
  }
  menu.onclick = () => setMenu(menu.getAttribute('aria-expanded') !== 'true')
  document.addEventListener('click', e => { if (!menu.contains(e.target)) setMenu(false) })
  document.addEventListener('keydown', e => {
    if (e.key === 'Escape' && menu.getAttribute('aria-expanded') === 'true') {
      setMenu(false)
      menu.focus()
    }
  })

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
  let mico
  function motion() {
    canvas.hidden = reduced.matches
    if (reduced.matches) {
      if (mico) mico.visible = false
    } else if (window.MicoLive) {
      try {
        mico ||= MicoLive.create(canvas, {mood:'happy',appear:false})
        mico.resize()
        const r=canvas.getBoundingClientRect()
        mico.visible = r.bottom>0 && r.top<innerHeight
        if (mico.visible) mico.start()
      } catch { canvas.hidden = true }
    }
    $('.still').hidden = !!mico && !canvas.hidden
  }
  motion()
  reduced.addEventListener('change',motion)
  document.addEventListener('visibilitychange', () => {
    if (!document.hidden && !reduced.matches && mico?.visible) mico.start()
  })

  function enter(el, distance=7) {
    if (!el || reduced.matches || !el.animate) return
    el.getAnimations().filter(a => a.id==='mico-entrance').forEach(a => a.cancel())
    const a = el.animate([{opacity:.45,transform:'translateY('+distance+'px)'},{opacity:1,transform:'translateY(0)'}],
        {duration:360,easing:'cubic-bezier(.18,.72,.25,1)'})
    a.id='mico-entrance'
  }
  if ('IntersectionObserver' in window) {
    const reveal = new IntersectionObserver(entries => {
      for (const e of entries) if (e.isIntersecting) { enter(e.target,10); reveal.unobserve(e.target) }
    },{threshold:.1})
    document.querySelectorAll('.shot,.release-grid,.questions h2,.final h2').forEach(el=>reveal.observe(el))
  }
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
  function displayFeature(item) {
    if (!item.open) return
    const id=item.dataset.image
    const diagram=id==='lens' || id==='day'
    const name=labels[id]?.[en?1:0] || 'Mico'
    const changed = frame.dataset.active!==id
    frame.dataset.active=id
    $('#shot-kind').textContent = diagram ? (en?'Illustrated example':'Иллюстрация сценария') : (en?'App screenshot · 2812':'Снимок приложения · 2812')
    $('#shot-name').textContent = name
    shot.hidden=diagram
    $('.lens-print').hidden=id!=='lens'
    $('.day-print').hidden=id!=='day'
    if (!diagram) {
      shot.alt = 'Mico AI · '+name
      const src='release-images/2812/'+id+'.png'
      if (shot.getAttribute('src')!==src) shot.src=src
    }
    if (changed) enter(diagram?$(id==='lens'?'.lens-print':'.day-print'):shot)
  }
  document.querySelectorAll('.features details').forEach(item => {
    item.addEventListener('toggle', () => displayFeature(item))
    displayFeature(item)
  })
  function openSection() {
    const id = location.hash.slice(1)
    const aliases = {whatsnew:'update',beta:'update',yearbook:'year2026',year:'year2026',colors:'living-showcase',details:'all-tools',cloud:'cloud-showcase',agent:'pilot-showcase',ucmp:'all-tools',app:'hero',site:'hero',pilot:'pilot-showcase',features:'abilities',download:'final',tools:'all-tools'}
    const target = document.getElementById(aliases[id] || id)
    if (target?.matches('details')) target.open = true
    if (target && (Object.hasOwn(aliases,id) || target.matches('details'))) {
      requestAnimationFrame(() => target.scrollIntoView({block:'start'}))
    }
  }
  window.addEventListener('hashchange',openSection)
  openSection()
})()
