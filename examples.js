(() => {
  'use strict';
  const desk = document.querySelector('#examples .mx-desk');
  if (!desk || desk.classList.contains('mx-ready')) return;
  const groupTabs = desk.querySelector('.mx-group-tabs');
  const groups = [...desk.querySelectorAll('.mx-group')];
  const panels = [...desk.querySelectorAll('.mx-scene')];
  const tablists = [groupTabs, ...desk.querySelectorAll('.mx-case-tabs')];
  if (!groups.length || !panels.length || tablists.some(list => !list)) return;
  const allTabs = new Map(tablists.map(list => [list, [...list.querySelectorAll(':scope > button')]]));
  const target = button => document.getElementById(button.getAttribute('aria-controls'));
  if ([...allTabs.values()].some(buttons => !buttons.length || buttons.some(button => !desk.contains(target(button))))) return;
  const reduce = window.matchMedia('(prefers-reduced-motion: reduce)');
  let running = [];
  function stop() { for (const a of running) a.cancel(); running = []; }
  function play(el, keys, options) {
    if (typeof el.animate !== 'function') return;
    const a = el.animate(keys, options); running.push(a);
    a.onfinish = () => { running = running.filter(x => x !== a); };
  }
  function sync(list, selected) {
    for (const button of allTabs.get(list)) {
      const active = button === selected;
      button.setAttribute('aria-selected', String(active));
      button.tabIndex = active ? 0 : -1;
      const panel = target(button);
      panel.hidden = !active;
      panel.setAttribute('role','tabpanel');
      panel.setAttribute('aria-labelledby', button.id);
      if (panel.classList.contains('mx-scene')) panel.tabIndex = 0;
    }
  }
  function choose(button, list) {
    if (button.getAttribute('aria-selected') === 'true') return;
    const from = desk.getBoundingClientRect().height;
    stop(); sync(list, button);
    if (reduce.matches || !desk.animate) return;
    const group = groups.find(x => !x.hidden);
    const panel = group?.querySelector('.mx-scene:not([hidden])');
    if (!panel) return;
    const options = {duration: 270, easing:'cubic-bezier(.2,.7,.25,1)'};
    const to = desk.getBoundingClientRect().height;
    if (Math.abs(to-from)>1) {
      // Border-box dimensions, measured after content changes; no fixed end height.
      play(desk,[{height:from+'px',overflow:'clip'},{height:to+'px',overflow:'clip'}],options);
    }
    play(panel,[{opacity:.72,transform:'translateY(5px)'},{opacity:1,transform:'translateY(0)'}],options);
    panel.querySelectorAll('.mx-steps li,.mx-receipt').forEach((part,i) => {
      play(part,[{opacity:.48,transform:'translateY(4px)'},{opacity:1,transform:'translateY(0)'}],
        {duration:215,delay:22+i*34,easing:options.easing,fill:'backwards'});
    });
  }
  for (const list of tablists) {
    const buttons = allTabs.get(list);
    sync(list, buttons[0]); list.hidden = false;
    list.addEventListener('click', e => {
      const button = e.target.closest('button');
      if (buttons.includes(button)) choose(button,list);
    });
    list.addEventListener('keydown', e => {
      const i = buttons.indexOf(e.target); if (i < 0) return;
      const previous = e.key === 'ArrowLeft' || e.key === 'ArrowUp';
      const next = e.key === 'ArrowRight' || e.key === 'ArrowDown';
      if (!previous && !next && e.key !== 'Home' && e.key !== 'End') return;
      e.preventDefault();
      const index = previous ? (i+buttons.length-1)%buttons.length : next ? (i+1)%buttons.length :
        e.key === 'Home' ? 0 : buttons.length-1;
      buttons[index].focus({preventScroll:true}); choose(buttons[index],list);
    });
  }
  const caseLayout=matchMedia('(max-width:760px)');
  const orient=()=>{ for (const list of tablists.slice(1)) list.setAttribute('aria-orientation',caseLayout.matches?'horizontal':'vertical'); };
  orient(); caseLayout.addEventListener?.('change',orient);
  reduce.addEventListener?.('change',stop);
  desk.classList.add('mx-ready');
})();
