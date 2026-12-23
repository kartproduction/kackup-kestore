const CACHE_NAME = 'kackup-kestore-v10';
const ASSETS = ['./', './index.html', './manifest.webmanifest', './sample-manifest.json', './icons/icon-192.png', './icons/icon-512.png'];

self.addEventListener('install', (event) => {
  event.waitUntil(caches.open(CACHE_NAME).then((cache) => cache.addAll(ASSETS)));
  self.skipWaiting();
});

self.addEventListener('activate', (event) => {
  event.waitUntil(caches.keys().then((keys) => Promise.all(
    keys.filter((k) => k.startsWith('kackup-kestore-') && k !== CACHE_NAME).map((k) => caches.delete(k)))));
  self.clients.claim();
});

// Network first, so updates reach users; cache is the offline fallback.
self.addEventListener('fetch', (event) => {
  const url = new URL(event.request.url);
  if (event.request.method !== 'GET' || url.origin !== location.origin || url.pathname.includes('/downloads/')) return;
  event.respondWith(fetch(event.request).then((res) => {
    if (res.ok) {
      const copy = res.clone();
      event.waitUntil(caches.open(CACHE_NAME).then((c) => c.put(event.request, copy)));
    }
    return res;
  }).catch(() => caches.match(event.request, { ignoreSearch: true })));
});
