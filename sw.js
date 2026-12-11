/* Zap! — guarda o site no aparelho para abrir rápido. A página principal sempre vem fresca da rede. */
const V = 'zap-v4';
const SHELL = ['index.html', 'cover.js', 'catalogo.js', 'i18n.js', 'i18n-site.js', 'manifest.webmanifest', 'icons/icon-192.png', 'icons/icon-512.png'];
self.addEventListener('install', e => { e.waitUntil(caches.open(V).then(c => c.addAll(SHELL)).then(() => self.skipWaiting())); });
self.addEventListener('activate', e => { e.waitUntil(caches.keys().then(ks => Promise.all(ks.filter(k => k !== V).map(k => caches.delete(k)))).then(() => self.clients.claim())); });
self.addEventListener('fetch', e => {
  const u = new URL(e.request.url);
  if (e.request.method !== 'GET' || u.origin !== location.origin) return;
  e.respondWith(caches.open(V).then(async c => {
    const net = fetch(e.request, { cache: 'no-cache' }).then(r => { if (r.ok) c.put(e.request, r.clone()); return r; });
    try { return await net; } catch (err) { return (await c.match(e.request, { ignoreSearch: true })) || (await c.match('index.html')); }
  }));
});
