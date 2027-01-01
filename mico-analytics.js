/* Optional website-only analytics. This file is served locally; no vendor requests until consent. */
(() => {
  'use strict';
  if (location.origin !== 'https://micoai.ru' || document.getElementById('mico-analytics-panel')) return;
  const id = 116694327, key = 'mico.site.analytics.v1', doc = document;
  const get = () => { try { return localStorage.getItem(key); } catch { return null; } };
  const save = value => { try { localStorage.setItem(key, value); } catch { /* only for this page */ } };
  let choice = get(), running = false, returnFocus = null;
  const en = () => /^en\b/i.test(doc.documentElement.lang);
  const say = (ru, english) => en() ? english : ru;
  const make = (tag, cls) => { const n = doc.createElement(tag); n.className = cls; return n; };
  const visibleChoice = () => choice === 'on' || choice === 'off';
  const panel = make('section','mico-analytics-panel');
  panel.id = 'mico-analytics-panel'; panel.setAttribute('aria-labelledby','mico-analytics-title');
  const title = make('strong',''); title.id = 'mico-analytics-title';
  const info = make('p',''), learn = make('a',''), actions = make('div','');
  const yes = make('button',''), no = make('button',''), manage = make('button','mico-analytics-manage');
  [yes,no,manage].forEach(x => { x.type = 'button'; });
  manage.setAttribute('aria-controls',panel.id);
  info.append(learn); actions.append(yes,no); panel.append(title,info,actions);
  const style = make('style','');
  style.textContent = `
    .mico-analytics-panel[hidden]{display:none!important}
    .mico-analytics-panel{position:fixed;bottom:max(12px,env(safe-area-inset-bottom));left:max(12px,env(safe-area-inset-left));z-index:100000;box-sizing:border-box;width:min(390px,calc(100% - 24px));max-height:70vh;overflow:auto;padding:16px 18px;border:1px solid #57483e;border-radius:16px;background:#211e1e;color:#faf7f3;box-shadow:0 10px 32px #0005;font:400 14px/1.45 system-ui,sans-serif;text-align:left}
    .mico-analytics-panel strong{font:650 16px/1.4 system-ui,sans-serif;color:#faf7f3}.mico-analytics-panel p{margin:5px 0 12px;color:#e0d7d2;font:inherit}.mico-analytics-panel a,.mico-analytics-manage{color:#ffd0ac;text-decoration:underline;text-underline-offset:3px}
    .mico-analytics-panel div{display:flex;gap:8px;flex-wrap:wrap}.mico-analytics-panel button{flex:1 1 auto;min-height:40px;border:1px solid #8b6e59;border-radius:9px;background:#332b26;color:#ffdfc7;padding:6px 12px;font:600 14px/1.3 system-ui,sans-serif;cursor:pointer}
    .mico-analytics-panel button:hover,.mico-analytics-panel button:focus-visible{background:#45372d}.mico-analytics-panel :focus-visible,.mico-analytics-manage:focus-visible{outline:2px solid #ffbd8e;outline-offset:2px}
    .mico-analytics-manage{cursor:pointer;display:block;width:max-content;max-width:100%;min-height:36px;margin:4px auto 16px;background:transparent;border:0;padding:5px 12px;font:500 13px/1.5 system-ui,sans-serif}
  `;
  doc.head.append(style);
  // The launcher stays in the document flow, not as a permanent floating badge.
  const footer = doc.querySelector('footer');
  if (footer) footer.after(manage); else doc.body.append(manage);
  doc.body.append(panel);
  function open(v) {
    panel.hidden = !v;
    manage.setAttribute('aria-expanded', String(v));
  }
  function copy() {
    title.textContent = say('Статистика сайта','Website analytics');
    const overview = say('Разрешить Яндекс Метрике считать посещения и нажатия на скачивание? Сайт работает и без неё. ','Allow Yandex Metrica to count visits and download clicks? The site works without it. ');
    info.replaceChildren(doc.createTextNode(overview),learn);
    learn.href = '/privacy.html' + (en() ? '?lang=en' : '') + '#site-analytics';
    learn.textContent = say('Подробнее','Details');
    yes.textContent = say('Разрешить','Allow'); no.textContent = say('Отказаться','Decline');
    manage.textContent = say('Настроить аналитику','Analytics settings');
  }
  copy(); open(!visibleChoice());
  new MutationObserver(copy).observe(doc.documentElement,{attributes:true,attributeFilter:['lang']});
  function start() {
    if (running || choice !== 'on') return;
    running = true;
    const ym = window.ym = window.ym || function() { (window.ym.a = window.ym.a || []).push(arguments); };
    ym.l = Date.now();
    let referrer = '';
    try { if (doc.referrer) referrer = new URL(doc.referrer).origin + '/'; } catch { /* no source */ }
    ym(id,'init',{clickmap:false,trackLinks:false,webvisor:false,ecommerce:false,trackHash:false,
      sendTitle:false,accurateTrackBounce:true,ssr:true,referrer,url:location.origin+location.pathname});
    const script = make('script','');
    script.async = true; script.referrerPolicy = 'origin';
    script.src = 'https://mc.yandex.ru/metrika/tag.js?id=' + id;
    doc.head.append(script);
  }
  function stop() {
    if (!running) return;
    running = false;
    try { window.ym(id,'destruct'); } catch { /* SDK blocked or unavailable */ }
    try {
      for (const name of ['_ym_uid','_ym_d','_ym_isad','_ym_visorc']) {
        const expired = name + '=; Path=/; Max-Age=0; SameSite=Lax; Secure';
        doc.cookie = expired; doc.cookie = expired + '; Domain=micoai.ru';
      }
      for (const name of ['_ym_uid','_ym_d']) localStorage.removeItem(name);
    } catch { /* storage may be blocked */ }
    location.reload(); // unload the SDK and its timers even if its script was still loading
  }
  function select(value) {
    choice = value; save(value); open(false);
    if (returnFocus) { returnFocus.focus({preventScroll:true}); returnFocus = null; }
    if (value === 'on') start(); else stop();
  }
  yes.onclick = () => select('on'); no.onclick = () => select('off');
  function manageClick(ev) {
    returnFocus = ev.currentTarget; open(true); no.focus({preventScroll:true});
  }
  manage.onclick = manageClick;
  doc.querySelectorAll('[data-mico-analytics-settings]').forEach(b => b.addEventListener('click',manageClick));
  function sync() {
    choice = get(); open(!visibleChoice());
    if (choice === 'on') start(); else stop();
  }
  window.addEventListener('storage',e => { if (e.key === key || e.key === null) sync(); });
  window.addEventListener('pageshow',e => { if (e.persisted) sync(); });
  function clicked(e) {
    if (!running || choice !== 'on' || !e.isTrusted || (e.type === 'auxclick' ? e.button !== 1 : e.button !== 0)) return;
    const a = e.target instanceof Element && e.target.closest('a[href]'); if (!a) return;
    let u; try { u = new URL(a.href); } catch { return; }
    if (u.origin !== 'https://github.com' || u.username || u.password ||
        !/^\/Serdzh29\/Mico-AI\/releases\/(?:latest\/download|download\/[^/]+)\/Mico\.exe$/i.test(u.pathname)) return;
    try { window.ym(id,'reachGoal','mico_download'); } catch { /* never affect the download */ }
  }
  doc.addEventListener('click',clicked,true); doc.addEventListener('auxclick',clicked,true);
  start();
})();
