(() => {
  'use strict'
  const H=window.HomeMotion
  const reduced = matchMedia('(prefers-reduced-motion: reduce)')
  const sections = [...document.querySelectorAll('.fs-section')]
  if (!sections.length) return
  for (const root of document.querySelectorAll('[data-fs-switcher]')) {
    const tablist = root.querySelector('[data-fs-tabs]')
    const tabs = [...tablist.querySelectorAll('[role="tab"]')]
    const deck = root.querySelector('.fs-deck')
    const panes = tabs.map(tab => document.getElementById(tab.getAttribute('aria-controls')))
    if (!tabs.length || panes.some(pane => !pane)) continue
    function select(tab, focus=false, animate=true) {
      const previous=panes.find((pane,i)=>tabs[i].getAttribute('aria-selected')==='true'&&!pane.hidden)
      const next=panes[tabs.indexOf(tab)]
      if(previous===next&&deck.hasAttribute('data-fs-ready')){
        if(focus)tab.focus()
        return
      }
      const update=()=>{
        for(let i=0;i<tabs.length;i++){
          const current=tabs[i]===tab
          tabs[i].setAttribute('aria-selected',String(current))
          tabs[i].tabIndex=current?0:-1
          panes[i].hidden=!current
        }
      }
      if(animate&&H)H.swap(deck,previous,update,next,{resize:true})
      else update()
      if(focus)tab.focus({preventScroll:true})
    }
    function key(e, index) {
      let next
      if (e.key === 'ArrowRight' || e.key === 'ArrowDown') next = (index + 1) % tabs.length
      if (e.key === 'ArrowLeft' || e.key === 'ArrowUp') next = (index + tabs.length - 1) % tabs.length
      if (e.key === 'Home') next = 0
      if (e.key === 'End') next = tabs.length - 1
      if (next !== undefined) {
        e.preventDefault()
        select(tabs[next], true)
      }
    }
    tabs.forEach((tab,index) => {
      tab.addEventListener('click', () => select(tab))
      tab.addEventListener('keydown', e => key(e,index))
    })
    select(tabs.find(tab => tab.hasAttribute('data-fs-default')) || tabs[0], false, false)
    deck.setAttribute('data-fs-ready', '')
    tablist.hidden = false
  }
  const canvas = document.getElementById('fs-living-canvas')
  const still = document.getElementById('fs-living-still')
  const controls = document.querySelector('.fs-emotion-controls')
  const colors = document.querySelector('.fs-color-controls')
  const pet = document.querySelector('[data-mico-pet="living"]')
  if (!canvas || !still || !controls || !colors || !pet) return
  let mico
  const buttons = [...controls.querySelectorAll('[data-fs-mood]')]
  const swatches = [...colors.querySelectorAll('[data-fs-color]')]
  function motion() {
    canvas.hidden = true
    controls.hidden = true
    colors.hidden = true
    pet.hidden = true
    still.hidden = false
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
      still.hidden = true
      controls.hidden = false
      colors.hidden = false
      pet.hidden = false
    } catch {
      canvas.hidden = true
      mico?.setEnabled(false)
    }
  }
  buttons.forEach(button => button.addEventListener('click', () => {
    if (!mico || reduced.matches) return
    buttons.forEach(item => item.setAttribute('aria-pressed',String(item === button)))
    mico.setMood(button.dataset.fsMood)
  }))
  swatches.forEach(button => button.addEventListener('click', () => {
    if (!mico || reduced.matches) return
    // The original renderer rolls its full silhouette, with the face vanishing
    // behind the body for part of a turn rather than collapsing into a line.
    swatches.forEach(item => item.setAttribute('aria-pressed',String(item === button)))
    mico.spin(button.dataset.fsColor)
  }))
  pet.addEventListener('click', () => mico?.pet())
  // Reset an in-progress effect if reduced motion is changed while the page is open.
  reduced.addEventListener('change', () => {
    motion()
  })
  motion()
})()
