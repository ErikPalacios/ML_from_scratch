/* Service worker de «Arma tu servidor»: la portada y los simuladores, con su motor, abren sin conexión después de la
   primera visita. three.js (la escena 3D) va aparte, en su propia caché con la versión como llave: se guarda al instalar
   si esa caché no lo tiene y no se vuelve a bajar en cada deploy, solo cuando cambia la versión. Es el de IA Privada: tools/build.mjs reemplaza __BUILD__ por el hash del contenido y __PAGES__ por la lista de
   archivos; cada deploy nuevo instala un service worker nuevo, guarda lo nuevo y suelta la caché anterior. */
'use strict';
const BUILD = '__BUILD__';
const CACHE = 'arma-' + BUILD;
const CORE = __PAGES__;
const THREE = 'arma-three-' + '__THREE__';
const THREE_URL = '__THREE_URL__';
const NAV_TIMEOUT_MS = 4000; // con mala señal, después de 4 s se usa la copia guardada

self.addEventListener('install', (event) => {
  // three.js solo se baja si su caché (la de esta versión) todavía no lo tiene: así abre sin conexión desde la primera
  // visita y no se vuelve a bajar en cada deploy
  const three = caches.open(THREE).then((c) => c.match(THREE_URL).then((hit) => hit || c.add(THREE_URL))).catch(() => {});
  event.waitUntil(Promise.all([caches.open(CACHE).then((c) => c.addAll(CORE)), three]).then(() => self.skipWaiting()));
});

self.addEventListener('activate', (event) => {
  event.waitUntil(
    caches.keys()
      .then((keys) => Promise.all(keys.filter((k) => k.startsWith('arma-') && k !== CACHE && k !== THREE).map((k) => caches.delete(k))))
      .then(() => self.clients.claim())
  );
});

// Páginas: primero la red, para ver la versión más nueva; si falla o tarda más del tope, la copia guardada.
async function networkFirst(request) {
  const cache = await caches.open(CACHE);
  const net = fetch(request).then((res) => { if (res.ok) cache.put(request, res.clone()); return res; });
  net.catch(() => {});
  try {
    return await Promise.race([net, new Promise((_, reject) => setTimeout(() => reject(new Error('timeout')), NAV_TIMEOUT_MS))]);
  } catch (e) {
    const url = new URL(request.url);
    const hit = (await cache.match(request, { ignoreSearch: true }))
      || (!url.pathname.endsWith('/') ? await cache.match(url.pathname + '/') : undefined);
    if (hit) return hit;
    try { return await net; } catch (e2) { return Response.error(); }
  }
}

self.addEventListener('fetch', (event) => {
  const req = event.request;
  if (req.method !== 'GET') return;
  const url = new URL(req.url);
  if (url.origin !== self.location.origin) return;
  if (req.mode === 'navigate') { event.respondWith(networkFirst(req)); return; }
  // El CSS y el JS de cada página llegan como /v/<BUILD>/archivo (el build los versiona; vercel.json los reescribe a la
  // raíz). Si el BUILD es el de este service worker, se buscan en su caché sin el prefijo; si es de otro deploy, van a la
  // red: este service worker nunca le da a una página archivos de otro BUILD que el suyo.
  const v = url.pathname.match(/^\/v\/([^/]+)(\/.*)$/);
  if (v && v[1] !== BUILD) { event.respondWith(fetch(req)); return; }
  const ruta = v ? v[2] : url.pathname;
  // three.js: de su caché; si no está, de la red, y se guarda para la próxima (también sin conexión)
  if (ruta.startsWith('/vendor/three/')) {
    event.respondWith(caches.open(THREE).then((c) => c.match(ruta).then((hit) => hit || fetch(req).then((res) => { if (res.ok) c.put(ruta, res.clone()); return res; }))));
    return;
  }
  // solo en la caché de esta app: si el mismo origen tuvo otra app (localhost), sus archivos no se cuelan
  event.respondWith(caches.open(CACHE).then((c) => c.match(v ? ruta : req, { ignoreSearch: true })).then((hit) => hit || fetch(req)));
});
