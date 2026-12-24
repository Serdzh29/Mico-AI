/* Independent bilingual accordion. No background loops; previews are finite CSS sequences. */
(() => {
  'use strict';
  const root = document.getElementById('ucmp');
  if (!root) return;
  const motion = matchMedia('(prefers-reduced-motion: reduce)');
  const buttons = Array.from(root.querySelectorAll('.tg-trigger'));
  const panels = buttons.map(button => document.getElementById(button.getAttribute('aria-controls')));
  const demos = panels.map(panel => panel.querySelector('.tg-demo'));
  const state = new Map(demos.map(demo => [demo, { visible:false, played:false }]));
  let observer;
  const wrapper = demo => demo.closest('.tg-panel');
  const active = demo => wrapper(demo).classList.contains('is-open');
  function updateDemo(demo) {
    const item = state.get(demo);
    if (!active(demo) || !item.visible || document.hidden || motion.matches) {
      demo.classList.remove('is-playing');
      return;
    }
    if (!item.played) {
      item.played = true;
      demo.classList.add('is-playing');
    }
  }
  function setOpen(index, open) {
    const button = buttons[index], panel = panels[index], demo = demos[index];
    if (open === panel.classList.contains('is-open') && button.getAttribute('aria-expanded') === String(open) && root.classList.contains('tg-ready')) return;
    if (!open && panel.contains(document.activeElement)) button.focus({preventScroll:true});
    button.setAttribute('aria-expanded', String(open));
    panel.classList.toggle('is-open', open);
    panel.inert = !open;
    // Keep tool content out of the accessibility tree while its visual closing completes.
    if (open) panel.removeAttribute('aria-hidden');
    else panel.setAttribute('aria-hidden','true');
    // Fallback for older browsers without inert support.
    panel.querySelector('.tg-replay').tabIndex = open ? 0 : -1;
    state.get(demo).played = false;
    demo.classList.remove('is-playing');
    updateDemo(demo);
  }
  root.classList.add('tg-init');
  // Initial open example provides a useful preview even before the first interaction.
  buttons.forEach((_,index) => setOpen(index,index === 0));
  root.classList.add('tg-ready');
  requestAnimationFrame(() => { requestAnimationFrame(() => root.classList.remove('tg-init')); });
  if ('IntersectionObserver' in window) {
    observer = new IntersectionObserver(entries => {
      entries.forEach(entry => {
        state.get(entry.target).visible = entry.isIntersecting && entry.intersectionRatio >= .16;
        updateDemo(entry.target);
      });
    }, { threshold:[0,.16,.5,1] });
    demos.forEach(demo => observer.observe(demo));
  } else {
    // A conservative fallback checks only at scroll/resize/visibility changes.
    const check = () => demos.forEach(demo => {
      const box = demo.getBoundingClientRect();
      state.get(demo).visible = box.bottom>0 && box.top<innerHeight && box.height>0;
      updateDemo(demo);
    });
    window.addEventListener('scroll',check,{passive:true});
    window.addEventListener('resize',check,{passive:true});
    check();
  }
  buttons.forEach((button,index) => {
    button.addEventListener('click',() => {
      const open = button.getAttribute('aria-expanded') !== 'true';
      // At most one full-width panel in a pair. Independent rows stay open.
      if (open) {
        const sibling = index % 2 === 0 ? index+1 : index-1;
        if (panels[sibling]) setOpen(sibling,false);
      }
      setOpen(index,open);
    });
    button.addEventListener('keydown',event => {
      let next;
      if (event.key === 'ArrowDown') next = (index+1)%buttons.length;
      else if (event.key === 'ArrowUp') next = (index+buttons.length-1)%buttons.length;
      else if (event.key === 'Home') next = 0;
      else if (event.key === 'End') next = buttons.length-1;
      else if (event.key === 'Escape') { setOpen(index,false);return; }
      else return;
      event.preventDefault();buttons[next].focus();
    });
    panels[index].addEventListener('keydown',event => {
      if (event.key === 'Escape') {event.stopPropagation();setOpen(index,false);button.focus({preventScroll:true});}
    });
    demos[index].querySelector('.tg-replay').addEventListener('click',() => {
      const demo = demos[index];
      if (!active(demo) || motion.matches || document.hidden) return;
      demo.classList.remove('is-playing');
      state.get(demo).played = false;
      // Flush only this explicit replay, then reuse the same finite sequence.
      void demo.offsetWidth;
      updateDemo(demo);
    });
  });
  document.addEventListener('visibilitychange',() => demos.forEach(updateDemo));
  if (motion.addEventListener) motion.addEventListener('change',() => demos.forEach(updateDemo));
  else if (motion.addListener) motion.addListener(() => demos.forEach(updateDemo));
})();
