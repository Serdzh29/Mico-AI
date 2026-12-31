/* Absolute deadline: all visitors count down to the same Moscow release time. */
(() => {
  'use strict';
  const section = document.querySelector('#release-0901');
  if (!section) return;
  const deadline = Date.parse(section.querySelector('time').dateTime);
  if (!Number.isFinite(deadline)) return;
  const english = document.documentElement.lang === 'en';
  const slots = [...section.querySelectorAll('.rc-unit')].map(unit => [...unit.querySelectorAll('.rc-slot')]);
  const readable = section.querySelector('.rc-readable');
  const reduced = matchMedia('(prefers-reduced-motion: reduce)');
  let pending = 0, last = -1, expired = false;
  function paint(slot, value, animate) {
    if (slot.dataset.value === value) return;
    slot.dataset.value = value;
    const glyph = document.createElement('span');
    glyph.textContent = value;
    const old = slot.lastElementChild;
    slot.replaceChildren(glyph);
    if (!animate || !old || typeof glyph.animate !== 'function') return;
    old.getAnimations().forEach(a => a.cancel());
    slot.prepend(old);
    const options = {duration:430,easing:'cubic-bezier(.20,.76,.24,1)'};
    const exit = old.animate([{transform:'none',opacity:1},{transform:'translateY(-42%) scale(.94)',opacity:0,offset:.55},{transform:'translateY(-100%) scale(.94)',opacity:0}], options);
    exit.onfinish = () => old.remove();
    glyph.animate([{transform:'translateY(95%) scale(.95)',opacity:0},{transform:'translateY(14%) scale(.99)',opacity:1,offset:.68},{transform:'none',opacity:1}], options);
  }
  function render() {
    clearTimeout(pending);
    if (document.hidden) return;
    const left = Math.max(0, deadline - Date.now());
    const seconds = Math.ceil(left / 1000);
    if (last !== seconds) {
      const parts = [Math.floor(seconds/86400), Math.floor(seconds/3600)%24, Math.floor(seconds/60)%60, seconds%60];
      const animate = last === seconds + 1 && !reduced.matches && section.getBoundingClientRect().bottom > 0;
      parts.forEach((part,i) => {
        const value = String(part).padStart(2,'0');
        // Allow a clock set far in the past to show three or more day digits.
        while (slots[i].length < value.length) {
          const extra = document.createElement('span'); extra.className='rc-slot';
          slots[i][0].before(extra);slots[i].unshift(extra);
        }
        while (slots[i].length > value.length) slots[i].shift().remove();
        slots[i].forEach((slot,j) => paint(slot,value[j],animate));
      });
      readable.textContent = english
        ? 'Days: '+parts[0]+', hours: '+parts[1]+', minutes: '+parts[2]+', seconds: '+parts[3]+'.'
        : 'Дни: '+parts[0]+', часы: '+parts[1]+', минуты: '+parts[2]+', секунды: '+parts[3]+'.';
      last = seconds;
    }
    if ((seconds === 0) !== expired) {
      expired = seconds === 0;
      const label = section.querySelector('.rc-status');
      label.textContent = expired ? (english?'Countdown complete':'Отсчёт завершён') : (english?'Time to launch':'До выхода версии');
      section.querySelector('.rc-releases').hidden = !expired;
    }
    if (left > 0) pending = setTimeout(render, Math.max(12, (left % 1000 || 1000) + 3));
  }
  render();
  document.addEventListener('visibilitychange',render);
  window.addEventListener('pageshow',render);

  // The same dimensional renderer as the desktop companion and the site's hero.
  const canvas=section.querySelector('.rc-mico'), still=section.querySelector('.rc-still');
  let mascot;
  function mascotMotion() {
    if (!window.MicoOriginal) return;
    try {
      canvas.hidden=false;
      mascot ||= window.MicoOriginal.create(canvas,{mood:'thinking',ambient:false});
      mascot.setEnabled(!reduced.matches);
      // create() paints the first visible frame synchronously, even when we immediately pause it.
      if (!reduced.matches || mascot.getStats().frames > 0) { still.hidden=true; }
      else { canvas.hidden=true; still.hidden=false; }
    } catch {
      mascot?.setEnabled(false);canvas.hidden=true;still.hidden=false;
    }
  }
  mascotMotion();
  reduced.addEventListener('change',mascotMotion);
})();
