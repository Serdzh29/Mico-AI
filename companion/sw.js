const cacheName = 'mico-companion-v5';
const assets = ['./', './index.html', './icon-192.png', './icon-512.png', './manifest.webmanifest', './manifest.webmanifest?v=20261231-palette', '../secondary-motion.css?v=20261231-palette', '../secondary-motion.js?v=20261231', '../mico-snow.js?v=20261231-snow'];
self.addEventListener('install', event => event.waitUntil(
  caches.open(cacheName).then(cache => cache.addAll(assets)).then(() => self.skipWaiting())));
self.addEventListener('activate', event => event.waitUntil(caches.keys().then(keys => Promise.all(keys
  .filter(key => key.startsWith('mico-companion-') && key !== cacheName).map(key => caches.delete(key))))
  .then(() => self.clients.claim())));
self.addEventListener('fetch', event => {
  const url = new URL(event.request.url);
  if (event.request.method !== 'GET' || url.origin !== self.location.origin) return;
  if (event.request.mode === 'navigate') {
    event.respondWith(fetch(event.request).catch(() => caches.match('./index.html')));
  } else if (assets.some(path => new URL(path, self.registration.scope).href === url.href)) {
    event.respondWith(caches.match(event.request).then(response => response || fetch(event.request)));
  }
});
