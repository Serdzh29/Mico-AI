/* Scroll-linked chapters. No dependencies except the existing optional Mico
   canvas renderer; content is complete and readable without JavaScript. */
(() => {
  'use strict'
  const cloud = document.getElementById('cloud')
  if (!cloud || !cloud.classList.contains('cld-story')) return
  const pin = cloud.querySelector('.cld-pin')
  const scenes = [...cloud.querySelectorAll('[data-cloud-scene]')]
  const buttons = [...cloud.querySelectorAll('[data-cloud-choice]')]
  const media = matchMedia('(min-width:901px) and (min-height:740px) and (prefers-reduced-motion:no-preference)')
  const reduced = matchMedia('(prefers-reduced-motion:reduce)')
  const canvas = cloud.querySelector('.cld-live')
  const reactor = cloud.querySelector('.cld-reactor')
  if (!pin || scenes.length !== 4 || buttons.length !== scenes.length) return
  const clamp = (p, lo = 0, hi = 1) => Math.max(lo, Math.min(hi, p))
  const moods = ['happy', 'thinking', 'curious', 'proud']
  let active = -1, visible = false, reactorVisible = false, raf = 0, avatar = null, manual = null, avatarColor = ''
  cloud.classList.add('cld-enhanced')

  function pickedColor() {
    const candidate = getComputedStyle(document.documentElement).getPropertyValue('--acc').trim()
    return /^#[\da-fA-F]{6}$/.test(candidate) ? candidate : '#FFCFA3'
  }
  function syncAvatarColor() {
    if (!avatar) return
    const color = pickedColor()
    if (color === avatarColor) return
    avatarColor = color
    // The shared original Mico-live renderer consumes its actual RGB palette.
    avatar.col = [1,3,5].map(i => parseInt(color.slice(i, i+2), 16))
  }
  function syncAvatar() {
    const motion = !reduced.matches && visible && reactorVisible && !document.hidden
    cloud.classList.toggle('cld-reactor-active', motion)
    if (!motion) {
      if (avatar) avatar.visible = false
      cloud.classList.remove('cld-living')
      return
    }
    if (!canvas || !window.MicoLive) return
    cloud.classList.add('cld-living')
    if (!avatar) {
      avatarColor = pickedColor()
      avatar = window.MicoLive.create(canvas, {
        mood: moods[Math.max(0, active)], appear:false, color:avatarColor
      })
    } else {
      syncAvatarColor()
    }
    avatar.visible = true
    avatar.resize()
    avatar.setMood(moods[Math.max(0, active)])
    if (!avatar.running) avatar.start()
  }

  function setActive(index, force = false) {
    index = clamp(index, 0, scenes.length - 1) | 0
    if (active === index && !force) return
    active = index
    cloud.dataset.cloudActive = String(active)
    buttons.forEach((button, i) => {
      button.classList.toggle('is-active', i === active)
      button.setAttribute('aria-pressed', String(i === active))
    })
    scenes.forEach((scene, i) => {
      scene.classList.toggle('is-active', i === active)
      // Only hide other scenes from assistive technology in pinned desktop
      // mode. On mobile or reduced motion all chapters remain accessible.
      const hidden = media.matches && i !== active
      scene.setAttribute('aria-hidden', String(hidden))
      scene.inert = hidden
    })
    if (avatar) avatar.setMood(moods[active])
  }

  function syncProgress(p) {
    buttons.forEach((b, i) => {
      const value = media.matches ? clamp(p * buttons.length - i) : (i <= active ? 1 : 0)
      b.style.setProperty('--cld-progress', value.toFixed(3))
    })
  }

  function getMetrics() {
    const rect = cloud.getBoundingClientRect()
    const top = window.scrollY + rect.top
    const distance = Math.max(1, cloud.offsetHeight - pin.offsetHeight)
    return { top, distance }
  }

  function tick() {
    raf = 0
    if (!visible && !manual) return
    if (media.matches) {
      const { top, distance } = getMetrics()
      const progress = clamp((scrollY - top) / distance, 0, .99999)
      syncProgress(progress)
      if (manual) {
        if (Math.abs(scrollY - manual.y) < 4 || performance.now() > manual.until) manual = null
        else return
      }
      setActive(Math.floor(progress * scenes.length))
    } else {
      // Center-distance selection works for deep-linked landings, short viewports,
      // reflow after a language change, and reduced-motion stacked chapters.
      const mid = window.innerHeight * .49
      let best = 0, score = Infinity
      scenes.forEach((scene, i) => {
        const r = scene.getBoundingClientRect()
        const d = r.top <= mid && r.bottom >= mid ? 0 : Math.min(Math.abs(r.top - mid), Math.abs(r.bottom - mid))
        if (d < score) { score = d; best = i }
      })
      if (manual && performance.now() <= manual.until && best !== manual.index) return
      manual = null
      setActive(best)
      syncProgress(0)
    }
  }

  function schedule() { if (!raf) raf = requestAnimationFrame(tick) }

  buttons.forEach((button, index) => {
    button.addEventListener('click', () => {
      setActive(index)
      const behavior = reduced.matches ? 'instant' : 'smooth'
      if (media.matches) {
        const { top, distance } = getMetrics()
        const y = Math.round(top + distance * (index + .15) / scenes.length)
        manual = { y, index, until:performance.now() + 1800 }
        window.scrollTo({ top:y, behavior })
      } else {
        // The fixed nav is above the scene stack. No forced horizontal/vertical
        // clipping; each button jumps straight to its complete chapter.
        manual = { index, until:performance.now() + 1800 }
        scenes[index].scrollIntoView({ behavior, block:'start' })
        syncProgress(0)
      }
      schedule()
    })
  })

  // Respect manual wheel/touch navigation immediately, even mid smooth jump.
  const cancelManual = () => { manual = null; schedule() }
  addEventListener('scroll', schedule, { passive:true })
  addEventListener('resize', schedule, { passive:true })
  addEventListener('wheel', cancelManual, { passive:true })
  addEventListener('touchstart', cancelManual, { passive:true })
  const reflow = () => { manual = null; setActive(Math.max(0, active), true); syncAvatar(); schedule() }
  const listenMedia = (mq, cb) => mq.addEventListener ? mq.addEventListener('change', cb) : mq.addListener(cb)
  listenMedia(media, reflow)
  listenMedia(reduced, reflow)
  document.addEventListener('visibilitychange', syncAvatar)
  function localizeLabels() {
    const en = document.documentElement.lang === 'en'
    cloud.querySelector('.cld-nav').setAttribute('aria-label', en ? 'Mico Cloud demonstrations' : 'Демонстрации Mico Cloud')
    cloud.querySelector('.cld-stages').setAttribute('aria-label', en ? 'Mico Cloud demonstrations' : 'Mico Cloud — демонстрации')
    cloud.querySelector('.cld-chart').setAttribute('aria-label', en ? 'Illustrative chart: 84, 92, 49, 70, 81' : 'Демонстрационный график: 84, 92, 49, 70, 81')
  }
  new MutationObserver((changes) => {
    if (changes.some(c => c.attributeName === 'lang')) { localizeLabels(); schedule() }
    if (changes.some(c => c.attributeName === 'style') && avatar && reactorVisible) syncAvatarColor()
  }).observe(document.documentElement,{attributes:true,attributeFilter:['lang','style']})
  localizeLabels()

  if ('IntersectionObserver' in window) {
    new IntersectionObserver(entries => {
      visible = entries[0].isIntersecting
      cloud.classList.toggle('cld-visible', visible)
      // Delayed creation keeps the extra Mico canvas asleep until the reader
      // actually reaches this section. Stop it when leaving.
      syncAvatar()
      if (visible) schedule()
    }, { rootMargin:'140px 0px' }).observe(cloud)
    if (reactor) {
      new IntersectionObserver(entries => {
        reactorVisible = entries[0].isIntersecting
        syncAvatar()
      }, { rootMargin:'20px 0px' }).observe(reactor)
    } else reactorVisible = true
  } else {
    visible = true
    reactorVisible = true
    cloud.classList.add('cld-visible')
    syncAvatar()
  }
  setActive(0, true)
  schedule()
})()
