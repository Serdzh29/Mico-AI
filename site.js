/* Shared Mico AI site runtime: language switcher, download URLs, accessible tabs, accent preview & mobile drawer. */
(function () {
  var DEFAULT_DL = 'https://github.com/Serdzh29/Mico-AI/releases/latest/download/Mico.exe';
  var RELEASES_URL = 'https://github.com/Serdzh29/Mico-AI/releases';

  function getInitialLang() {
    try {
      var q = new URLSearchParams(location.search).get('lang');
      if (q === 'en' || q === 'ru') return q;
      var saved = localStorage.getItem('mico-lang');
      if (saved === 'en' || saved === 'ru') return saved;
    } catch (_) {}
    return (navigator.language || 'ru').slice(0, 2).toLowerCase() === 'en' ? 'en' : 'ru';
  }

  function applyLang(lang) {
    document.documentElement.lang = lang;
    try { localStorage.setItem('mico-lang', lang); } catch (_) {}

    document.querySelectorAll('.lang-switch button[data-lang]').forEach(function (btn) {
      btn.setAttribute('aria-pressed', String(btn.dataset.lang === lang));
    });

    document.querySelectorAll('[data-en]').forEach(function (el) {
      if (el.dataset.ru === undefined) el.dataset.ru = el.textContent;
      el.textContent = lang === 'en' ? el.dataset.en : el.dataset.ru;
    });

    document.querySelectorAll('[data-aria-en]').forEach(function (el) {
      if (el.dataset.ariaRu === undefined) el.dataset.ariaRu = el.getAttribute('aria-label') || '';
      el.setAttribute('aria-label', lang === 'en' ? el.dataset.ariaEn : el.dataset.ariaRu);
    });

    document.querySelectorAll('[data-title-en]').forEach(function (el) {
      if (el.dataset.titleRu === undefined) el.dataset.titleRu = el.getAttribute('title') || '';
      el.setAttribute('title', lang === 'en' ? el.dataset.titleEn : el.dataset.titleRu);
    });

    var titleEl = document.querySelector('title');
    if (titleEl && titleEl.dataset[lang]) document.title = titleEl.dataset[lang];

    var descEl = document.querySelector('meta[name="description"]');
    if (descEl && descEl.dataset[lang]) descEl.setAttribute('content', descEl.dataset[lang]);

    document.querySelectorAll('a[data-keep]').forEach(function (a) {
      var base = a.getAttribute('data-keep');
      if (!base) return;
      var parts = base.split('#');
      var href = parts[0] + (lang === 'en' ? '?lang=en' : '') + (parts[1] ? '#' + parts[1] : '');
      a.setAttribute('href', href);
    });

    if (typeof window.renderReleases === 'function') {
      window.renderReleases(lang);
    }
  }

  function initDownloadLinks() {
    var dl = (window.MICOSITE && window.MICOSITE.download) || DEFAULT_DL;
    document.querySelectorAll('a.dl').forEach(function (a) {
      a.setAttribute('href', a.getAttribute('data-url') || dl);
    });
    if (window.MICOSITE && window.MICOSITE.version) {
      document.querySelectorAll('[data-version]').forEach(function (el) {
        el.textContent = String(window.MICOSITE.version);
      });
    }
  }

  function initMobileDrawer() {
    var btn = document.getElementById('menuBtn');
    var drawer = document.getElementById('mobileDrawer');
    if (!btn || !drawer) return;
    function setOpen(open) {
      drawer.setAttribute('data-open', open ? 'true' : 'false');
      btn.setAttribute('aria-expanded', open ? 'true' : 'false');
      if (open) {
        var first = drawer.querySelector('a');
        if (first) first.focus();
      }
    }
    btn.addEventListener('click', function () {
      setOpen(drawer.getAttribute('data-open') !== 'true');
    });
    drawer.addEventListener('click', function (e) {
      if (e.target && e.target.closest('a')) setOpen(false);
    });
    document.addEventListener('keydown', function (e) {
      if (e.key === 'Escape' && drawer.getAttribute('data-open') === 'true') {
        setOpen(false);
        btn.focus();
      }
    });
  }

  function initTabs() {
    document.querySelectorAll('[role="tablist"]').forEach(function (list) {
      var tabs = Array.from(list.querySelectorAll('[role="tab"]'));
      function activate(tab) {
        tabs.forEach(function (t) {
          var selected = t === tab;
          t.setAttribute('aria-selected', String(selected));
          t.tabIndex = selected ? 0 : -1;
          var panelId = t.getAttribute('aria-controls');
          var panel = panelId && document.getElementById(panelId);
          if (panel) panel.hidden = !selected;
        });
      }
      tabs.forEach(function (tab, i) {
        tab.addEventListener('click', function () { activate(tab); });
        tab.addEventListener('keydown', function (e) {
          var next = null;
          if (e.key === 'ArrowRight') next = tabs[(i + 1) % tabs.length];
          else if (e.key === 'ArrowLeft') next = tabs[(i - 1 + tabs.length) % tabs.length];
          else if (e.key === 'Home') next = tabs[0];
          else if (e.key === 'End') next = tabs[tabs.length - 1];
          if (next) {
            e.preventDefault();
            activate(next);
            next.focus();
          }
        });
      });
    });
  }

  function initHeroOrbAndColors() {
    var cv = document.getElementById('heroOrb');
    var orbBtn = document.getElementById('heroOrbBtn');
    var mico = cv && window.MicoLive ? window.MicoLive.create(cv, { color: '#FFCFA3', mood: 'idle' }) : null;

    if (orbBtn && mico) {
      orbBtn.addEventListener('click', function () {
        mico.jump(240);
        mico.setMood('happy', 1.8);
      });
    }

    var swatches = document.querySelectorAll('.swatch[data-color]');
    swatches.forEach(function (sw) {
      sw.addEventListener('click', function () {
        var hex = sw.dataset.color || '#FFCFA3';
        var rgb = sw.dataset.rgb || '255, 207, 163';
        document.documentElement.style.setProperty('--acc', hex);
        document.documentElement.style.setProperty('--rgb', rgb);
        swatches.forEach(function (s) { s.setAttribute('aria-pressed', String(s === sw)); });
        if (mico && typeof mico.setColor === 'function') {
          mico.setColor(hex);
          mico.setMood('happy', 1.5);
        }
      });
    });
  }

  window.MICOSITE_RELEASES_URL = RELEASES_URL;

  document.addEventListener('DOMContentLoaded', function () {
    document.querySelectorAll('.lang-switch button[data-lang]').forEach(function (btn) {
      btn.addEventListener('click', function () { applyLang(btn.dataset.lang); });
    });
    initDownloadLinks();
    applyLang(getInitialLang());
    initMobileDrawer();
    initTabs();
    initHeroOrbAndColors();
  });
})();
