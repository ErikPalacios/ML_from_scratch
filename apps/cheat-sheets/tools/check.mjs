#!/usr/bin/env node
// Revisa dist/ en Chrome headless (con tools/browser-check.mjs de la app ml-system-design):
//   1. ninguna página se sale de ancho en celular (375), tablet (768 y 1024) ni en modo oscuro,
//      tampoco con todos los laboratorios, paneles y respuestas abiertos;
//      (las archivadas, solo en celular);
//   2. las anclas de las hojas largas llevan al archivo;
//   3. el service worker se instala, guarda todas las páginas y las sirve sin conexión.
// Sirve dist/ con un servidor local que imita a Vercel (trailingSlash) y que puede "cortar la red".
// Uso: npm run check   (arma dist/ y después corre esto)
import { createServer } from 'node:http';
import { readFileSync, existsSync, statSync } from 'node:fs';
import { dirname, join, extname } from 'node:path';
import { fileURLToPath } from 'node:url';
import { spawn } from 'node:child_process';

const ROOT = join(dirname(fileURLToPath(import.meta.url)), '..');
const DIST = join(ROOT, 'dist');
const BC = join(ROOT, '..', 'ml-system-design', 'tools', 'browser-check.mjs');
if (!existsSync(join(DIST, 'index.html'))) { console.error('[check] falta dist/: corre antes node tools/build.mjs'); process.exit(1); }
const SHEETS = JSON.parse(readFileSync(join(ROOT, 'sheets.json'), 'utf8'));
const PAGES = ['/', ...SHEETS.map((s) => `/${s.id}/`)]; // las que abren sin conexión desde la primera visita
const ARCHIVO = JSON.parse(readFileSync(join(ROOT, 'archivo', 'sheets.json'), 'utf8'));
const ARCHIVADAS = ['/archivo/', ...ARCHIVO.map((s) => `/archivo/${s.id}/`)];
const TYPES = { '.html': 'text/html; charset=utf-8', '.js': 'text/javascript', '.svg': 'image/svg+xml', '.png': 'image/png', '.pdf': 'application/pdf', '.webmanifest': 'application/manifest+json' };

const servidores = [];
async function servir() {
 let offline = false;
 const server = createServer((req, res) => {
  const path = decodeURIComponent(new URL(req.url, 'http://x').pathname);
  if (path === '/__offline') { offline = true; res.end('ok'); return; }
  if (offline) { req.socket.destroy(); return; } // como si no hubiera red
  if (!path.endsWith('/') && !extname(path)) { res.writeHead(308, { Location: path + '/' }); res.end(); return; }
  let file = join(DIST, path);
  if (path.endsWith('/')) file = join(file, 'index.html');
  if (!file.startsWith(DIST) || !existsSync(file) || !statSync(file).isFile()) { res.writeHead(404); res.end('404'); return; }
  res.writeHead(200, { 'Content-Type': TYPES[extname(file)] || 'application/octet-stream', 'Cache-Control': 'no-cache' });
  res.end(readFileSync(file));
});
 await new Promise((r) => server.listen(0, '127.0.0.1', r));
 servidores.push(server);
 return `http://localhost:${server.address().port}`;
}
const BASE = await servir();

const OVERFLOW = `(async () => {
  const measure = () => {
    const vw = window.innerWidth, cw = document.documentElement.clientWidth, out = [];
    const scrollBox = (el) => /(auto|scroll|hidden)/.test(getComputedStyle(el).overflowX);
    document.querySelectorAll('body *').forEach((el) => {
      const r = el.getBoundingClientRect();
      if (!r.width || (r.right <= cw + 0.5 && r.left >= -0.5)) return;
      let p = el.parentElement, inside = false;
      while (p && p !== document.body) { if (scrollBox(p)) { inside = true; break; } p = p.parentElement; }
      if (!inside) out.push(el.tagName.toLowerCase() + (el.className && typeof el.className === 'string' ? '.' + el.className.trim().split(/\\s+/).join('.') : '') + ' [' + Math.round(r.left) + '..' + Math.round(r.right) + ']');
    });
    return { scrollWidth: document.documentElement.scrollWidth, innerWidth: vw, wide: out.length, sample: out.slice(0, 5) };
  };
  const a = measure();
  document.querySelectorAll('details').forEach((d) => { d.open = true; });
  document.querySelectorAll('.dg-panel').forEach((p) => { p.hidden = false; });
  document.querySelectorAll('.panel').forEach((p) => { p.classList.add('activo'); }); // todas las pestañas de las hojas rápidas
  const q = document.getElementById('q-ans'); if (q) q.hidden = false;
  const rv = document.getElementById('rv-c01'); if (rv) rv.click();
  await new Promise((r) => setTimeout(r, 300));
  const b = measure();
  const ocultas = [...document.querySelectorAll('.panel')].filter((p) => !p.offsetHeight).length;
  return JSON.stringify({ ocultas, title: document.title, bar: !!document.querySelector('.hub-bar, .hero'), a, b });
})()`;

const SW = `(async () => {
  const wait = (ms) => new Promise((r) => setTimeout(r, ms));
  const reg = await Promise.race([navigator.serviceWorker.ready, wait(10000).then(() => null)]);
  if (!reg) return JSON.stringify({ error: 'el service worker no quedó listo' });
  for (let i = 0; i < 50 && !navigator.serviceWorker.controller; i++) await wait(100);
  const name = (await caches.keys()).find((k) => k.startsWith('hojas-') && k !== 'hojas-fonts' && k !== 'hojas-cdn');
  const cached = name ? (await (await caches.open(name)).keys()).map((r) => new URL(r.url).pathname) : [];
  await fetch('/__offline');
  const results = {};
  for (const p of ${JSON.stringify(PAGES.slice(1))}) {
    const f = document.createElement('iframe');
    const loaded = new Promise((r) => { f.onload = r; });
    f.src = p; document.body.appendChild(f);
    await Promise.race([loaded, wait(8000)]);
    let title = null; try { title = f.contentDocument.title; } catch (e) {}
    results[p] = title;
  }
  let pdf = null; try { const r = await fetch('${SHEETS[0] ? `/${SHEETS[0].id}/${SHEETS[0].pdf}` : ''}'); pdf = r.status; } catch (e) { pdf = 'sin red y sin copia (esperado si no se abrió antes)'; }
  // scripts de cdnjs que una hoja pidió (js-yaml del revisor): quedan en su caché para la próxima vez sin conexión
  let cdn = [];
  for (let i = 0; i < 30; i++) { cdn = (await caches.has('hojas-cdn')) ? (await (await caches.open('hojas-cdn')).keys()).map((r) => new URL(r.url).pathname) : []; if (cdn.length) break; await wait(100); }
  return JSON.stringify({ controller: !!navigator.serviceWorker.controller, cache: name, cached, offline: results, pdf, cdn });
})()`;

// El selector de tema, con el sistema en oscuro: «Claro» pinta la paleta clara y se guarda, «Oscuro» la oscura y
// «Auto» vuelve a la del sistema y borra la elección.
const THEME = `(async () => {
  const wait = (ms) => new Promise((r) => setTimeout(r, ms));
  const bg = () => getComputedStyle(document.body).backgroundColor;
  const lum = (c) => { const m = c.match(/\\d+(\\.\\d+)?/g).map(Number); return 0.2126 * m[0] + 0.7152 * m[1] + 0.0722 * m[2]; };
  const pick = async (t) => { const b = document.querySelector('.tema [data-tema="' + t + '"]'); if (!b) return null; b.click(); await wait(120); return { bg: bg(), saved: localStorage.getItem('hojas-tema'), pressed: b.getAttribute('aria-pressed'), attr: document.documentElement.getAttribute('data-theme') }; };
  const sys = bg();
  const light = await pick('light'), dark = await pick('dark'), auto = await pick('auto');
  if (!light) return JSON.stringify({ error: 'no hay selector de tema' });
  const ok = lum(light.bg) > lum(dark.bg) + 100 && dark.bg === sys && auto.bg === sys && light.saved === 'light' && dark.saved === 'dark' && auto.saved === null && auto.attr === null && light.pressed === 'true';
  return JSON.stringify({ ok, sys, light: light.bg, dark: dark.bg, auto: auto.bg });
})()`;

// asíncrono: el servidor de arriba vive en este mismo proceso y tiene que seguir respondiendo
function run(args, js) {
  return new Promise((resolve) => {
    const ch = spawn('node', [BC, ...args, '--eval', js]);
    let out = '', err = '';
    ch.stdout.on('data', (d) => { out += d; });
    ch.stderr.on('data', (d) => { err += d; });
    const timer = setTimeout(() => ch.kill('SIGKILL'), 180000);
    ch.on('close', () => {
      clearTimeout(timer);
      const line = out.split('\n').find((l) => l.startsWith('[eval] '));
      if (!line) { console.error(out.slice(-400), err.slice(-400)); resolve(null); return; }
      resolve(JSON.parse(JSON.parse(line.slice(7))));
    });
  });
}

let bad = 0;
// Todo lo que abre Chrome pasa por una sola fila: a lo más 6 a la vez.
const fila = []; let activos = 0;
const turno = async (args, js) => {
  if (activos >= 6) await new Promise((r) => fila.push(r)); else activos++;
  try { return await run(args, js); } finally { const sig = fila.shift(); if (sig) sig(); else activos--; }
};
const VIEWS = [['375', ['--width', '375', '--height', '812', '--mobile', '--light']], ['768', ['--width', '768', '--height', '1024', '--light']], ['1024', ['--width', '1024', '--height', '1366', '--light']], ['375 oscuro', ['--width', '375', '--height', '812', '--mobile', '--dark']]];
const jobs = [...PAGES.flatMap((p) => VIEWS.map(([label, args]) => ({ p, label, args }))), ...ARCHIVADAS.map((p) => ({ p, label: VIEWS[0][0], args: VIEWS[0][1] }))];
// Un ancla de la hoja larga (/docker/#capas-cache) que la rápida no tiene lleva a la archivada; una que sí tiene se queda.
const ANCLAS = SHEETS.filter((h) => ARCHIVO.some((a) => a.id === h.id)).map((h) => {
  const rapida = readFileSync(join(DIST, h.id, 'index.html'), 'utf8'), larga = readFileSync(join(DIST, 'archivo', h.id, 'index.html'), 'utf8');
  const vieja = [...larga.matchAll(/<section[^>]* id="([^"]+)"/g)].map((m) => m[1]).find((id) => !rapida.includes(` id="${id}"`));
  return { id: h.id, vieja };
}).filter((a) => a.vieja);
const [s, results, themes, saltos] = await Promise.all([
  servir().then((base) => turno(['--url', base + '/', '--wait', '2500', '--width', '1024', '--height', '800', '--light'], SW)),
  Promise.all(jobs.map((j) => turno(['--url', BASE + j.p, '--wait', '1500', ...j.args], OVERFLOW))),
  Promise.all(PAGES.map((p) => turno(['--url', BASE + p, '--wait', '1200', '--width', '375', '--height', '812', '--mobile', '--dark'], THEME))),
  Promise.all(ANCLAS.map((a) => turno(['--url', `${BASE}/${a.id}/#${a.vieja}`, '--wait', '1500', '--width', '1024', '--height', '800', '--light'], `JSON.stringify(location.pathname + location.hash)`))),
]);
for (let i = 0; i < jobs.length; i++) {
  {
    const { p, label } = jobs[i], v = results[i];
    const ok = v && !v.ocultas && v.a.wide === 0 && v.b.wide === 0 && v.a.scrollWidth <= v.a.innerWidth && v.b.scrollWidth <= v.b.innerWidth;
    if (!ok) bad++;
    console.log(`${ok ? 'ok ' : 'MAL'} ${p.padEnd(24)} ${label.padEnd(10)} ${v ? `ancho ${v.a.scrollWidth}/${v.a.innerWidth}, abierto ${v.b.scrollWidth}/${v.b.innerWidth}${v.b.wide ? ' · ' + v.b.sample.join(' ') : ''}${v.ocultas ? ` · ${v.ocultas} pestañas sin medir` : ''}` : 'sin resultado'}`);
  }
}
PAGES.forEach((p, i) => {
  const v = themes[i], ok = !!(v && v.ok);
  if (!ok) bad++;
  console.log(`${ok ? 'ok ' : 'MAL'} ${p.padEnd(16)} tema       ${v ? (v.error || `sistema ${v.sys} · claro ${v.light} · oscuro ${v.dark} · auto ${v.auto}`) : 'sin resultado'}`);
});
ANCLAS.forEach((a, i) => {
  const ok = saltos[i] === `/archivo/${a.id}/#${a.vieja}`;
  if (!ok) bad++;
  console.log(`${ok ? 'ok ' : 'MAL'} ancla vieja /${a.id}/#${a.vieja} → ${saltos[i]}`);
});
const swOk = s && s.controller && PAGES.every((p) => s.cached.includes(p)) && SHEETS.every((h) => s.offline[`/${h.id}/`] === h.title);
if (!swOk) bad++;
console.log(`${swOk ? 'ok ' : 'MAL'} service worker: ${JSON.stringify(s)}`);
servidores.forEach((x) => x.close());
console.log(bad ? `[check] ${bad} problema(s)` : '[check] todo bien');
process.exit(bad ? 1 : 0);
