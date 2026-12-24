/* Modern Agent-grade orbital canvas + live interactive terminal controller
   for #cloud (Mico Cloud) and #ultra (First Launch), synchronized with
   native tabs and RU/EN language switching. */
(() => {
  'use strict'

  const motion = window.matchMedia('(prefers-reduced-motion: reduce)')
  const reduce = () => motion.matches
  const isEn = () => document.documentElement.lang === 'en'

  const clamp = (x, a = 0, b = 1) => Math.max(a, Math.min(b, x))
  const bz = (a, b, c, u) => {
    const v = 1 - u
    return v * v * a + 2 * v * u * b + u * u * c
  }
  const rgba = (rgb, a) => `rgba(${rgb[0] | 0},${rgb[1] | 0},${rgb[2] | 0},${a.toFixed(3)})`

  function accentRgb() {
    const raw = getComputedStyle(document.documentElement).getPropertyValue('--rgb').trim()
    const parts = raw.split(',').map((s) => parseInt(s.trim(), 10))
    return parts.length === 3 && parts.every((n) => !Number.isNaN(n)) ? parts : [255, 207, 163]
  }

  function hexRgb(hex) {
    const m = /^#?([0-9a-f]{6})$/i.exec(hex || '')
    if (!m) return accentRgb()
    const h = m[1]
    return [parseInt(h.slice(0, 2), 16), parseInt(h.slice(2, 4), 16), parseInt(h.slice(4, 6), 16)]
  }

  const SCENARIOS = {
    cloud: {
      ru: [
        {
          label: 'GigaChat-4-37B',
          color: '#ffcfa3',
          ask: '«Выдели решения, сроки и ответственных из заметок»',
          steps: ['Разбираю заметки со встречи', 'Выделяю сроки и владельцев', 'Собираю готовый план'],
          done: 'План готов к отправке',
          tag: 'Готово ✓',
        },
        {
          label: 'GigaChat-4-708B',
          color: '#ff9f8a',
          ask: '«Сравни два предложения: как изменится стоимость за год?»',
          steps: ['Считываю цену и условия', 'Усиливаю глубину рассуждений', 'Считаю итоговую разницу за год'],
          done: 'Сравнение с выводами готово',
          tag: 'Анализ ✓',
        },
        {
          label: 'GigaChat-3.5-Omni',
          color: '#f6d365',
          ask: '«Почему на этом графике резкий спад?»',
          steps: ['Смотрю на прикреплённый скриншот', 'Сопоставляю оси и подписи', 'Объясняю причину скачка'],
          done: 'Разбор изображения готов',
          tag: 'Vision ✓',
        },
      ],
      en: [
        {
          label: 'GigaChat-4-37B',
          color: '#ffcfa3',
          ask: '“List decisions, deadlines and owners from these notes”',
          steps: ['Reading meeting notes', 'Extracting deadlines and owners', 'Building a structured plan'],
          done: 'Action plan is ready',
          tag: 'Done ✓',
        },
        {
          label: 'GigaChat-4-708B',
          color: '#ff9f8a',
          ask: '“Compare both offers: how will the annual cost change?”',
          steps: ['Reading pricing and terms', 'Increasing reasoning depth', 'Calculating annual difference'],
          done: 'Comparison summary ready',
          tag: 'Analysis ✓',
        },
        {
          label: 'GigaChat-3.5-Omni',
          color: '#f6d365',
          ask: '“Why does this chart drop so sharply here?”',
          steps: ['Inspecting attached screenshot', 'Checking axes and labels', 'Explaining the sudden drop'],
          done: 'Visual breakdown ready',
          tag: 'Vision ✓',
        },
      ],
    },
    ultra: {
      ru: [
        {
          label: 'AI Studio',
          color: '#ffcfa3',
          ask: 'AI Studio → API-ключ → Создать',
          steps: ['Открываю кабинет AI Studio', 'Создаю личный API-ключ', 'Копирую и не отправляю в чат'],
          done: 'Ключ создан и скопирован',
          tag: 'Шаг 1 ✓',
        },
        {
          label: '••••  ••••  ••••',
          color: '#ffad7a',
          ask: 'Настройки → API-ключи → Добавить ключ',
          steps: ['Ввожу название ключа', 'Вставляю ключ в поле настроек', 'Отправляю тестовый запрос'],
          done: 'Подключение подтверждено',
          tag: 'Проверено ✓',
        },
        {
          label: 'Mico AI',
          color: '#ffb98a',
          ask: 'Настройки → Модели и ИИ · Голос и речь',
          steps: ['Выбираю глубину рассуждений', 'Подбираю один из 6 голосов', 'Проверяю память и разрешения'],
          done: 'Mico настроен под тебя',
          tag: 'Готово ✓',
        },
      ],
      en: [
        {
          label: 'AI Studio',
          color: '#ffcfa3',
          ask: 'AI Studio → API key → Create',
          steps: ['Opening AI Studio dashboard', 'Creating a personal API key', 'Copying it safely outside chat'],
          done: 'Key created and copied',
          tag: 'Step 1 ✓',
        },
        {
          label: '••••  ••••  ••••',
          color: '#ffad7a',
          ask: 'Settings → API keys → Add key',
          steps: ['Entering a name for the key', 'Pasting it into settings', 'Sending a verification request'],
          done: 'Connection verified',
          tag: 'Verified ✓',
        },
        {
          label: 'Mico AI',
          color: '#ffb98a',
          ask: 'Settings → Models and AI · Voice and speech',
          steps: ['Choosing reasoning depth', 'Picking one of 6 voices', 'Checking memory and permissions'],
          done: 'Mico is ready to work',
          tag: 'Ready ✓',
        },
      ],
    },
  }

  function mountStory(section) {
    const id = section.id
    const data = SCENARIOS[id]
    if (!data) return

    const pin = section.querySelector('.mx-pin')
    const cv = section.querySelector('.mx-cv')
    const ctx = cv ? cv.getContext('2d', { alpha: true }) : null
    const tabs = [...section.querySelectorAll('.mx-tabs button')]
    const steps = [...section.querySelectorAll('.mx-step')]
    const nodes = [...section.querySelectorAll('.mx-node')]
    const bars = [...section.querySelectorAll('.mx-steps b')]
    const dots = [...section.querySelectorAll('.mx-steps i')]
    const wave = section.querySelector('.mx-wave')
    const orbit = section.querySelector('.mx-orbit')
    const modelName = section.querySelector('.mx-model-name')
    const modelDot = section.querySelector('.mx-dot')
    const counter = section.querySelector('.mx-counter')
    const askEl = section.querySelector('.mx-ask')
    const listItems = [...section.querySelectorAll('.mx-list li')]
    const doneEl = section.querySelector('.mx-done')
    const doneText = doneEl ? doneEl.querySelector('span') : null
    const doneTag = doneEl ? doneEl.querySelector('.mx-done-tag') : null
    if (!pin || !tabs.length) return

    const storyCopy = document.createElement('div')
    storyCopy.className = 'mx-step-stack'
    if (steps.length) {
      steps[0].before(storyCopy)
      steps.forEach((step) => storyCopy.appendChild(step))
    }
    const typed = document.createElement('span')
    typed.className = 'mx-typing'
    if (askEl) askEl.replaceChildren(typed)

    const nodeColors = nodes.map((node) => hexRgb(node.style.getPropertyValue('--c').trim()))
    const scenarioColors = data.ru.map((item) => hexRgb(item.color))

    let active = -1
    let actTime = -99
    let runId = 0
    const timers = new Set()
    let visible = false
    let rafId = 0
    let cw = 0
    let ch = 0
    let cdpr = 0
    let lastT = 0
    let sparks = []
    let waveAnim = null
    let jump = null
    let jumpTimer = 0
    let progressRAF = 0
    let geometryDirty = true
    let geometry = null
    let backdrop = null
    let colorCache = null
    let lastProgress = -1
    let lastAccent = ''
    const compact = window.matchMedia('(max-width: 960px)')

    const stars = Array.from({ length: 60 }, () => ({
      a: Math.random() * Math.PI * 2,
      r: 0.08 + Math.random() * 0.92,
      s: 0.25 + Math.random() * 0.95,
      z: Math.random(),
    }))

    function clearTimers() {
      timers.forEach(clearTimeout)
      timers.clear()
    }

    function later(ms, fn, myRun) {
      const t = setTimeout(() => {
        timers.delete(t)
        if (myRun === runId) fn()
      }, ms)
      timers.add(t)
    }

    function triggerWave() {
      if (reduce() || !wave?.animate) return
      waveAnim?.cancel()
      // WAAPI restarts the pulse without removing/re-adding a class or forcing layout.
      waveAnim = wave.animate([
        { opacity: 0.9, transform: 'scale(0.12)' },
        { opacity: 0, transform: 'scale(2.8)' },
      ], { duration: 850, easing: 'cubic-bezier(0.16, 1, 0.3, 1)' })
    }

    function spawnSparks(cx, cy, rgb) {
      if (reduce()) return
      // Only the most recent burst matters during fast switching.
      sparks = []
      const count = compact.matches ? 14 : 26
      for (let i = 0; i < count; i++) {
        const ang = Math.random() * Math.PI * 2
        const vel = 85 + Math.random() * 300
        sparks.push({ x: cx, y: cy, vx: Math.cos(ang) * vel, vy: Math.sin(ang) * vel, l: 1, c: rgb })
      }
    }

    function measure() {
      if (!geometryDirty && geometry) return geometry
      // Batch all layout reads. Canvas frames use only this cached geometry.
      const W = cv?.clientWidth || pin.clientWidth
      const H = cv?.clientHeight || pin.clientHeight
      const sectionRect = section.getBoundingClientRect()
      const pinRect = pin.getBoundingClientRect()
      const orbitRect = orbit?.getBoundingClientRect()
      const hasOrbit = !!(orbitRect && orbitRect.width > 40 && orbitRect.height > 40)
      const cp = hasOrbit
        ? { x: orbitRect.left - pinRect.left + orbitRect.width / 2, y: orbitRect.top - pinRect.top + orbitRect.height / 2 }
        : { x: W > 960 ? W * 0.72 : W * 0.5, y: W > 960 ? H * 0.34 : H * 0.62 }
      const nodePoints = hasOrbit && W > 960 ? nodes.map((node, i) => {
        const r = node.getBoundingClientRect()
        return r.width ? { x: r.left - pinRect.left + r.width / 2, y: r.top - pinRect.top + r.height / 2, i } : null
      }).filter(Boolean) : []
      geometry = {
        W, H, cp, nodePoints,
        top: sectionRect.top + window.scrollY,
        dist: Math.max(1, sectionRect.height - pinRect.height),
        dpr: Math.min(compact.matches ? 0.9 : 1, window.devicePixelRatio || 1),
      }
      geometryDirty = false
      backdrop = null
      return geometry
    }

    function requestMeasure() {
      geometryDirty = true
      scheduleProgress()
      if (visible && !document.hidden && !rafId) rafId = requestAnimationFrame(drawFrame)
    }

    function getColors() {
      // Accent is set by a user action, not an animation. Read computed styles once.
      const accentKey = document.documentElement.style.getPropertyValue('--rgb')
      if (!colorCache || accentKey !== lastAccent || colorCache.active !== active) {
        const acc = accentRgb()
        const curRgb = scenarioColors[Math.max(0, active)] || acc
        colorCache = {
          active, acc, curRgb,
          starStyles: stars.map((star, i) => rgba(i % 3 === 0 ? curRgb : acc, 0.12 + 0.3 * star.z)),
        }
        lastAccent = accentKey
        backdrop = null
      }
      return colorCache
    }

    function playTerminal(idx, animate = !reduce()) {
      clearTimers()
      const myRun = ++runId
      const lang = isEn() ? 'en' : 'ru'
      const item = data[lang][idx]
      if (!item) return

      if (modelName) modelName.textContent = item.label
      if (modelDot) modelDot.style.setProperty('--mx-c', item.color)
      if (counter) counter.textContent = `0${idx + 1} / 0${data[lang].length}`
      if (doneText) doneText.textContent = item.done
      if (doneTag) doneTag.textContent = item.tag

      listItems.forEach((li, k) => {
        const sp = li.querySelector('span')
        if (sp) sp.textContent = item.steps[k] || ''
        li.classList.remove('on', 'ok')
      })
      if (doneEl) doneEl.classList.remove('on')

      if (askEl) {
        // Reserve the complete prompt's line wraps so typing never resizes the terminal.
        askEl.dataset.reserve = item.ask + '  '
        typed.textContent = animate ? '' : item.ask
      }
      if (!animate || reduce()) {
        listItems.forEach((li) => li.classList.add('on', 'ok'))
        if (doneEl) doneEl.classList.add('on')
        return
      }

      const q = item.ask
      let pos = 0
      const started = performance.now() + 60
      const typeStep = () => {
        if (myRun !== runId || !askEl) return
        const target = Math.min(q.length, Math.max(0, Math.floor((performance.now() - started) / 22) + 1))
        if (target !== pos) { pos = target; typed.textContent = q.slice(0, pos) }
        if (pos < q.length) {
          later(40, typeStep, myRun)
        } else {
          listItems.forEach((li, k) => {
            later(160 + k * 380, () => li.classList.add('on'), myRun)
            later(420 + k * 380, () => li.classList.add('ok'), myRun)
          })
          later(200 + listItems.length * 380, () => {
            if (doneEl) doneEl.classList.add('on')
          }, myRun)
        }
      }
      later(60, typeStep, myRun)
    }

    function setActive(i, animate = true) {
      const clamped = Math.max(0, Math.min(tabs.length - 1, i))
      if (clamped === active) return
      const prev = active
      const g = measure()
      active = clamped
      actTime = performance.now() / 1000

      tabs.forEach((tab, k) => {
        const on = k === clamped
        tab.setAttribute('aria-pressed', String(on))
        tab.setAttribute('aria-selected', String(on))
        tab.tabIndex = on ? 0 : -1
        tab.classList.toggle('active', on)
        if (steps[k]) {
          steps[k].hidden = !on
          steps[k].setAttribute('aria-hidden', String(!on))
        }
      })

      nodes.forEach((n, k) => n.classList.toggle('act', k === clamped))
      if (visible && animate && prev >= 0 && !reduce()) {
        triggerWave()
        spawnSparks(g.cp.x, g.cp.y, scenarioColors[clamped])
      }
      playTerminal(clamped, visible && animate && !reduce())
      geometryDirty = true
      if (visible && !rafId) rafId = requestAnimationFrame(drawFrame)
    }

    function updateProgress() {
      progressRAF = 0
      if (!visible && !jump) return
      const g = measure()
      const p = clamp((window.scrollY - g.top) / g.dist, 0, 0.9999)
      if (Math.abs(p - lastProgress) > 0.0004) {
        lastProgress = p
        bars.forEach((b, j) => {
          b.style.transform = `scaleX(${clamp(p * tabs.length - j, 0, 1).toFixed(3)})`
        })
      }
      // A click changes the selection immediately. Smooth scrolling through
      // intervening indices must not restart their terminal/particles.
      if (jump) {
        if (Math.abs(window.scrollY - jump.top) < 3 || performance.now() > jump.expires) { jump = null; clearTimeout(jumpTimer) }
        else return
      }
      const idx = Math.floor(p * tabs.length)
      if (idx !== active) setActive(idx, true)
    }

    function scheduleProgress() {
      if (!progressRAF && (visible || jump)) progressRAF = requestAnimationFrame(updateProgress)
    }

    function cancelJump() {
      if (!jump) return
      jump = null
      clearTimeout(jumpTimer)
      scheduleProgress()
    }

    function jumpToStep(i) {
      const g = measure()
      const top = g.top + (g.dist * (i + 0.5)) / tabs.length
      // The newest input replaces any pending browser scroll, not a queued sequence.
      jump = { top, expires: performance.now() + 1600 }
      clearTimeout(jumpTimer)
      jumpTimer = setTimeout(cancelJump, 1650)
      setActive(i, true)
      window.scrollTo({ top, behavior: reduce() ? 'instant' : 'smooth' })
      scheduleProgress()
    }

    tabs.forEach((tab, i) => {
      tab.addEventListener('click', () => jumpToStep(i))
      tab.addEventListener('keydown', (event) => {
        let next
        if (event.key === 'ArrowRight') next = (i + 1) % tabs.length
        else if (event.key === 'ArrowLeft') next = (i + tabs.length - 1) % tabs.length
        else if (event.key === 'Home') next = 0
        else if (event.key === 'End') next = tabs.length - 1
        else return
        event.preventDefault()
        jumpToStep(next)
        tabs[next].focus({ preventScroll: true })
      })
    })
    nodes.forEach((node) => {
      node.addEventListener('click', () => {
        const idx = parseInt(node.dataset.step || '0', 10)
        jumpToStep(idx)
      })
    })
    dots.forEach((dot, i) => {
      dot.addEventListener('click', () => jumpToStep(i))
    })

    function drawFrame(nowMs) {
      rafId = 0
      if (!visible || document.hidden || !ctx || !cv) return
      const still = reduce()
      const t = nowMs / 1000
      const interval = compact.matches ? 1 / 30 : 1 / 60
      if (!still && lastT && t - lastT < interval - 0.002) {
        rafId = requestAnimationFrame(drawFrame); return
      }
      const dt = Math.min(0.07, t - (lastT || t))
      lastT = t
      const { W, H, cp, dpr, nodePoints } = measure()
      if (!W || !H) return
      if (cw !== W || ch !== H || cdpr !== dpr) {
        cw = W; ch = H; cdpr = dpr
        cv.width = Math.round(W * dpr)
        cv.height = Math.round(H * dpr)
        backdrop = null
      }
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0)
      ctx.clearRect(0, 0, W, H)

      const { acc, curRgb, starStyles } = getColors()
      const since = still ? 10 : Math.max(0, t - actTime)
      const flash = Math.max(0, 1 - since / 0.9)

      // Cache the fullscreen gradient; only the glow intensity animates.
      if (!backdrop) {
        backdrop = ctx.createRadialGradient(cp.x, cp.y, 0, cp.x, cp.y, Math.max(W, H) * 0.62)
        backdrop.addColorStop(0, rgba(curRgb, 0.22))
        backdrop.addColorStop(0.4, rgba(acc, 0.075))
        backdrop.addColorStop(1, 'rgba(11,9,8,0)')
      }
      ctx.globalAlpha = 0.65 + 0.35 * flash
      ctx.fillStyle = backdrop
      ctx.fillRect(0, 0, W, H)
      ctx.globalAlpha = 1

      ctx.globalCompositeOperation = 'lighter'

      // Luminous drifting star streaks
      const maxR = Math.hypot(W, H) * 0.56
      for (let i = 0, count = compact.matches ? 28 : stars.length; i < count; i++) {
        const s = stars[i]
        if (!still) {
          s.r += (0.015 + flash * 0.25) * s.s * dt
          s.a += 0.02 * s.s * dt
          if (s.r > 1) s.r = 0.06 + Math.random() * 0.2
        }
        const x = cp.x + Math.cos(s.a) * s.r * maxR
        const y = cp.y + Math.sin(s.a) * s.r * maxR * 0.68
        const tail = 0.008 + flash * 0.025
        const x2 = cp.x + Math.cos(s.a) * (s.r + tail) * maxR
        const y2 = cp.y + Math.sin(s.a) * (s.r + tail) * maxR * 0.68
        ctx.strokeStyle = starStyles[i]
        ctx.lineWidth = 0.6 + s.z * 1.15
        ctx.beginPath()
        ctx.moveTo(x, y)
        ctx.lineTo(x2, y2)
        ctx.stroke()
      }

      // Central orbital energy core (visible when orbit stage is shown)
      if (nodePoints.length) {
        const baseR = 26 * (1 + 0.06 * Math.sin((still ? 0 : t) * 2.6)) * (1 + 0.22 * flash)
        const glow = ctx.createRadialGradient(cp.x, cp.y, 0, cp.x, cp.y, baseR * 4.2)
        glow.addColorStop(0, `rgba(255,255,255,${(0.55 + 0.3 * flash).toFixed(3)})`)
        glow.addColorStop(0.18, rgba(curRgb, 0.45 + 0.28 * flash))
        glow.addColorStop(0.5, rgba(acc, 0.14))
        glow.addColorStop(1, 'rgba(0,0,0,0)')
        ctx.fillStyle = glow
        ctx.beginPath()
        ctx.arc(cp.x, cp.y, baseR * 4.2, 0, Math.PI * 2)
        ctx.fill()

        ctx.lineCap = 'round'
        for (let k = 0; k < 3; k++) {
          const rr = baseR * (1.35 + k * 0.52)
          const sp = (k % 2 ? -1 : 1) * (0.45 + k * 0.22) * (still ? 0 : t)
          ctx.strokeStyle = rgba(k === 0 ? curRgb : acc, 0.36 + (k === 0 ? 0.25 : 0))
          ctx.lineWidth = k === 0 ? 2 : 1.15
          for (let seg = 0; seg < 3; seg++) {
            const a0 = sp + seg * ((Math.PI * 2) / 3)
            ctx.beginPath()
            ctx.arc(cp.x, cp.y, rr, a0, a0 + 1.18)
            ctx.stroke()
          }
        }

        // Quadratic bezier energy beams from core to each node
        nodePoints.forEach(({ x: nx, y: ny, i }) => {
          const mx = (cp.x + nx) / 2 + (ny - cp.y) * 0.24
          const my = (cp.y + ny) / 2 - (nx - cp.x) * 0.12
          const isAct = i === active
          const nRgb = nodeColors[i]

          ctx.strokeStyle = isAct ? rgba(nRgb, 0.72) : rgba(acc, 0.2)
          ctx.lineWidth = isAct ? 2 : 1
          ctx.beginPath()
          ctx.moveTo(cp.x, cp.y)
          ctx.quadraticCurveTo(mx, my, nx, ny)
          ctx.stroke()

          // Continuous data pulse dot
          const pu = ((still ? 0.45 : t * 0.38) + i * 0.33) % 1
          ctx.fillStyle = rgba(isAct ? nRgb : acc, isAct ? 0.85 : 0.48)
          ctx.beginPath()
          ctx.arc(bz(cp.x, mx, nx, pu), bz(cp.y, my, ny, pu), isAct ? 2.4 : 1.7, 0, Math.PI * 2)
          ctx.fill()

          // Shooting light comet + ripple on active transition
          if (isAct && !still && since < 1.3) {
            const travel = clamp(since / 0.52)
            const ease = 1 - Math.pow(1 - travel, 3)
            for (let tr = 0; tr < 6; tr++) {
              const uu = Math.max(0, ease - tr * 0.03)
              ctx.fillStyle = `rgba(255,255,255,${(0.92 * (1 - tr / 6)).toFixed(3)})`
              ctx.beginPath()
              ctx.arc(bz(cp.x, mx, nx, uu), bz(cp.y, my, ny, uu), 4.2 - tr * 0.55, 0, Math.PI * 2)
              ctx.fill()
            }
            const rp = (since - 0.45) / 0.85
            if (rp > 0 && rp < 1) {
              ctx.strokeStyle = rgba(nRgb, 1 - rp)
              ctx.lineWidth = 1.8
              ctx.beginPath()
              ctx.arc(nx, ny, 12 + rp * 54, 0, Math.PI * 2)
              ctx.stroke()
            }
          }
        })
      }

      // Sparks burst on switch
      sparks = sparks.filter((p) => {
        p.l -= dt * 1.15
        if (p.l <= 0) return false
        p.x += p.vx * dt
        p.y += p.vy * dt
        const drag = Math.pow(0.08, dt)
        p.vx *= drag
        p.vy *= drag
        ctx.fillStyle = rgba(p.c, p.l)
        ctx.beginPath()
        ctx.arc(p.x, p.y, 1.2 + p.l * 2.1, 0, Math.PI * 2)
        ctx.fill()
        return true
      })

      ctx.globalCompositeOperation = 'source-over'
      // The reduced-motion view renders once per state or layout change.
      if (!still) rafId = requestAnimationFrame(drawFrame)
    }

    function syncVisibility(nowVis) {
      if (nowVis === visible) return
      visible = nowVis
      section.classList.toggle('mx-visible', visible)
      if (visible) {
        lastT = 0
        requestMeasure()
        const before = active
        updateProgress()
        if (before === active) playTerminal(Math.max(0, active), !reduce())
        if (!rafId) rafId = requestAnimationFrame(drawFrame)
      } else {
        clearTimers()
        waveAnim?.cancel()
        sparks = []
        jump = null
        clearTimeout(jumpTimer)
        if (rafId) cancelAnimationFrame(rafId)
        if (progressRAF) cancelAnimationFrame(progressRAF)
        rafId = progressRAF = 0
      }
    }

    const io = new IntersectionObserver((entries) => {
      const e = entries[0]
      syncVisibility(e.isIntersecting && e.intersectionRatio > 0.015)
    }, { threshold: [0, 0.015] })
    io.observe(pin)

    new ResizeObserver(requestMeasure).observe(pin)
    const grid = section.querySelector('.mx-grid')
    if (grid) new ResizeObserver(requestMeasure).observe(grid)
    const main = document.querySelector('main')
    if (main) new ResizeObserver(requestMeasure).observe(main)

    document.querySelectorAll('.lang button').forEach((btn) => {
      btn.addEventListener('click', () => {
        setTimeout(() => {
          requestMeasure()
          if (active >= 0) playTerminal(active, visible && !document.hidden && !reduce())
        }, 0)
      })
    })
    document.querySelectorAll('.sw').forEach((btn) => btn.addEventListener('click', () => {
      setTimeout(requestMeasure, 650)
    }))

    document.addEventListener('visibilitychange', () => {
      if (document.hidden) {
        clearTimers()
        if (rafId) cancelAnimationFrame(rafId)
        rafId = 0
      } else if (visible) {
        lastT = 0
        playTerminal(Math.max(0, active), false)
        requestMeasure()
      }
    })
    motion.addEventListener('change', () => {
      if (rafId) cancelAnimationFrame(rafId)
      rafId = 0
      lastT = 0
      waveAnim?.cancel()
      sparks = []
      playTerminal(Math.max(0, active), visible && !reduce())
      requestMeasure()
    })
    ;['wheel', 'touchstart'].forEach((name) => window.addEventListener(name, cancelJump, { passive: true }))
    window.addEventListener('pointerdown', (event) => {
      if (jump && !section.contains(event.target)) cancelJump()
    }, { passive: true })
    window.addEventListener('keydown', (event) => {
      if (jump && !section.contains(event.target) && ['ArrowDown','ArrowUp','PageDown','PageUp','Home','End',' '].includes(event.key)) cancelJump()
    })
    window.addEventListener('scroll', scheduleProgress, { passive: true })
    window.addEventListener('resize', requestMeasure, { passive: true })
    setActive(0, false)
  }

  document.querySelectorAll('.mx-story').forEach(mountStory)
})()
