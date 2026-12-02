#!/usr/bin/env node
// Revisa dist/ de «Arma tu servidor» en Chrome headless (con tools/browser-check.mjs de la Ronda, como IA Privada):
//   1. ninguna página se sale de ancho en 375, 768 y 1024 px, en claro y en oscuro, con todo lo plegable abierto;
//   2. el selector de tema funciona y se recuerda;
//   3. un término del glosario abre su globo (popover, sin JavaScript propio);
//   4. el reto anda: apostar, preguntar con el servidor vacío y ver la primera palabra en el TTFT de la herramienta,
//      la respuesta escribiéndose y la meta «El servidor vacío» cumplida; con 8 conversaciones y ×600 corre la carga;
//   5. sin JavaScript la página trae el SVG del flujo, las cuentas y la tabla del p95;
//   6. el service worker guarda todo y el reto abre y corre sin conexión.
// Con --shot <carpeta> guarda capturas de cada vista. Uso: node tools/build.mjs && node tools/check.mjs [--shot dir]
import { createServer } from 'node:http';
import { readFileSync, existsSync, statSync, mkdirSync } from 'node:fs';
import { join, extname } from 'node:path';
import { spawn } from 'node:child_process';
import { ROOT } from './datos.mjs';

const DIST = join(ROOT, 'dist');
const BC = join(ROOT, '..', 'ml-system-design', 'tools', 'browser-check.mjs');
if (!existsSync(join(DIST, 'index.html'))) { console.error('[check] falta dist/: corre antes node tools/build.mjs'); process.exit(1); }
const SHOT = process.argv.includes('--shot') ? process.argv[process.argv.indexOf('--shot') + 1] : null;
if (SHOT) mkdirSync(SHOT, { recursive: true });
const RETO = '/retos/hazle-una-pregunta/';
const PAGES = ['/', RETO];
const TYPES = { '.json': 'application/json', '.html': 'text/html; charset=utf-8', '.js': 'text/javascript', '.mjs': 'text/javascript', '.css': 'text/css', '.svg': 'image/svg+xml', '.png': 'image/png', '.webmanifest': 'application/manifest+json' };

let offline = false;
const server = createServer((req, res) => {
  const path = decodeURIComponent(new URL(req.url, 'http://x').pathname);
  if (path === '/__offline') { offline = true; res.end('ok'); return; }
  if (offline) { req.socket.destroy(); return; }
  if (!path.endsWith('/') && !extname(path)) { res.writeHead(308, { Location: path + '/' }); res.end(); return; }
  let file = join(DIST, path);
  if (path.endsWith('/')) file = join(file, 'index.html');
  if (!file.startsWith(DIST) || !existsSync(file) || !statSync(file).isFile()) { res.writeHead(404); res.end('404'); return; }
  res.writeHead(200, { 'Content-Type': TYPES[extname(file)] || 'application/octet-stream', 'Cache-Control': 'no-cache' });
  res.end(readFileSync(file));
});
await new Promise((r) => server.listen(0, '127.0.0.1', r));
const BASE = `http://localhost:${server.address().port}`;

const OVERFLOW = `(async () => {
  const measure = () => {
    const cw = document.documentElement.clientWidth, out = [];
    const scrollBox = (el) => /(auto|scroll|hidden)/.test(getComputedStyle(el).overflowX);
    document.querySelectorAll('body *').forEach((el) => {
      if (el.closest('.skip') || el.closest('[popover]')) return;
      const r = el.getBoundingClientRect();
      if (!r.width || (r.right <= cw + 0.5 && r.left >= -0.5)) return;
      let p = el.parentElement, inside = false;
      while (p && p !== document.body) { if (scrollBox(p)) { inside = true; break; } p = p.parentElement; }
      if (!inside) out.push(el.tagName.toLowerCase() + (typeof el.className === 'string' && el.className ? '.' + el.className.trim().split(/\\s+/).join('.') : '') + ' [' + Math.round(r.left) + '..' + Math.round(r.right) + ']');
    });
    return { scrollWidth: document.documentElement.scrollWidth, innerWidth: innerWidth, wide: out.length, sample: out.slice(0, 5) };
  };
  const a = measure();
  document.querySelectorAll('details').forEach((d) => { d.open = true; });
  await new Promise((r) => setTimeout(r, 300));
  const b = measure();
  return JSON.stringify({ a, b });
})()`;

const THEME = `(async () => {
  const wait = (ms) => new Promise((r) => setTimeout(r, ms));
  const bg = () => getComputedStyle(document.body).backgroundColor;
  const lum = (c) => { const m = c.match(/\\d+(\\.\\d+)?/g).map(Number); return 0.2126 * m[0] + 0.7152 * m[1] + 0.0722 * m[2]; };
  const pick = async (t) => { const b = document.querySelector('.tema [data-tema="' + t + '"]'); b.click(); await wait(120); return { bg: bg(), saved: localStorage.getItem('arma-tema'), pressed: b.getAttribute('aria-pressed'), attr: document.documentElement.getAttribute('data-theme') }; };
  const sys = bg();
  const light = await pick('light'), dark = await pick('dark'), auto = await pick('auto');
  const ok = lum(light.bg) > lum(dark.bg) + 100 && dark.bg === sys && auto.bg === sys && light.saved === 'light' && dark.saved === 'dark' && auto.saved === null && auto.attr === null && light.pressed === 'true';
  return JSON.stringify({ ok, sys, light: light.bg, dark: dark.bg });
})()`;

const GLOBO = `(async () => {
  const wait = (ms) => new Promise((r) => setTimeout(r, ms));
  const b = document.querySelector('button.glo');
  if (!b) return JSON.stringify({ ok: true, nota: 'sin términos' });
  b.scrollIntoView({ block: 'center' }); await wait(100); b.click(); await wait(150);
  const pop = document.getElementById(b.getAttribute('popovertarget'));
  const abierto = pop.matches(':popover-open'), r = pop.getBoundingClientRect();
  const dentro = r.left >= -0.5 && r.right <= document.documentElement.clientWidth + 0.5;
  pop.hidePopover(); await wait(50);
  return JSON.stringify({ ok: abierto && dentro && !pop.matches(':popover-open'), termino: pop.querySelector('.glo-pop__t').textContent, dentro });
})()`;

// El reto en vivo: apostar, preguntar con el servidor vacío, esperar la primera palabra y parte de la respuesta.
const RETO_JS = `(async () => {
  const wait = (ms) => new Promise((r) => setTimeout(r, ms));
  const q = (s) => document.querySelector(s);
  const D = JSON.parse(q('#datos-reto').textContent);
  const antesPreguntar = q('[data-accion="preguntar"]').disabled;
  q('[data-apuesta="prefill"]').click(); await wait(250);
  const habilitado = !q('[data-accion="preguntar"]').disabled;
  q('[data-accion="preguntar"]').click();
  await wait(1200);
  const enLectura = q('[data-pantalla-estado]').textContent;
  await wait(3200);
  const ttft = q('[data-lectura="ttft"] [data-valor]').textContent, texto = q('[data-pantalla-resp]').textContent;
  const meta = q('[data-meta="vacio"]').classList.contains('is-hecha'), apuesta = q('[data-apuesta-msg]').textContent;
  const ttftNum = parseFloat(ttft);
  // la carga: 8 conversaciones, a la menos ocupada, ×600 por 2 s reales (≈ 20 min simulados)
  const r = q('[data-control="conversaciones"]'); r.value = '8'; r.dispatchEvent(new Event('input', { bubbles: true }));
  q('[data-reparto="menos-ocupada"]').click(); q('[data-reloj="600"]').click();
  await wait(2200);
  const fila = q('[data-lectura="fila"] [data-valor]').textContent, metaReparto = q('[data-meta="reparto"]').classList.contains('is-hecha');
  const fichas = document.querySelectorAll('.fv-esc').length;
  const malo = /undefined|NaN|\\{[a-z_]+\\}/.test(document.querySelector('.banco').textContent);
  return JSON.stringify({ ok: antesPreguntar && habilitado && Math.abs(ttftNum - D.ttftVacio) < 0.02 && texto.length > 40 && meta && metaReparto && !malo,
    antesPreguntar, habilitado, enLectura, ttft, esperado: D.ttftVacio.toFixed(2), texto: texto.slice(0, 60), meta, apuesta: apuesta.slice(0, 80), fila, metaReparto, fichas, malo });
})()`;

const SINJS = `(() => { const svg = document.querySelector('[data-flujo-svg] svg'); return JSON.stringify({ ok: !!svg && svg.querySelectorAll('.dg-node').length === 5 && !!svg.querySelector('.fv') && document.querySelectorAll('#tanda td').length === 12 && document.querySelectorAll('#cuentas tr').length >= 6, nodos: svg ? svg.querySelectorAll('.dg-node').length : 0, tanda: document.querySelectorAll('#tanda td').length }); })()`;

const SW = `(async () => {
  const wait = (ms) => new Promise((r) => setTimeout(r, ms));
  const reg = await Promise.race([navigator.serviceWorker.ready, wait(10000).then(() => null)]);
  if (!reg) return JSON.stringify({ error: 'el service worker no quedó listo' });
  for (let i = 0; i < 50 && !navigator.serviceWorker.controller; i++) await wait(100);
  const name = (await caches.keys()).find((k) => k.startsWith('arma-'));
  const cached = name ? (await (await caches.open(name)).keys()).map((r) => new URL(r.url).pathname) : [];
  await fetch('/__offline');
  const f = document.createElement('iframe');
  const loaded = new Promise((r) => { f.onload = r; });
  f.src = '${RETO}'; document.body.appendChild(f);
  await Promise.race([loaded, wait(8000)]);
  await wait(800);
  let corre = false, titulo = null;
  try {
    const d = f.contentDocument; titulo = d.title;
    d.querySelector('[data-apuesta="lento"]').click(); await wait(100);
    d.querySelector('[data-accion="preguntar"]').click(); await wait(3000);
    corre = d.querySelector('[data-pantalla-resp]').textContent.length > 20;
  } catch (e) { titulo = 'error: ' + e.message; }
  return JSON.stringify({ controller: !!navigator.serviceWorker.controller, cache: name, cached, titulo, corre });
})()`;

function run(args, js) {
  return new Promise((resolve) => {
    const ch = spawn('node', [BC, ...args, ...(js ? ['--eval', js] : [])]);
    let out = '', err = '';
    ch.stdout.on('data', (d) => { out += d; });
    ch.stderr.on('data', (d) => { err += d; });
    const timer = setTimeout(() => ch.kill('SIGKILL'), 180000);
    ch.on('close', (code) => {
      clearTimeout(timer);
      const errores = out.split('\n').filter((l) => /^\[(exception|console\.error)\]/.test(l));
      if (!js) { resolve({ code, errores }); return; }
      const line = out.split('\n').find((l) => l.startsWith('[eval] '));
      if (!line) { console.error(out.slice(-600), err.slice(-400)); resolve(null); return; }
      const v = JSON.parse(JSON.parse(line.slice(7)));
      if (errores.length) v.erroresConsola = errores;
      resolve(v);
    });
  });
}

let bad = 0;
const marca = (ok) => { if (!ok) bad++; return ok ? 'ok ' : 'MAL'; };
const VIEWS = [['375', ['--width', '375', '--height', '812', '--mobile', '--light']], ['768', ['--width', '768', '--height', '1024', '--light']], ['1024', ['--width', '1024', '--height', '1366', '--light']],
  ['375 oscuro', ['--width', '375', '--height', '812', '--mobile', '--dark']], ['768 oscuro', ['--width', '768', '--height', '1024', '--dark']], ['1024 oscuro', ['--width', '1024', '--height', '1366', '--dark']]];
for (const p of PAGES) for (const [label, args] of VIEWS) {
  const v = await run(['--url', BASE + p, '--wait', '1500', ...args], OVERFLOW);
  const ok = v && v.a.wide === 0 && v.b.wide === 0 && v.a.scrollWidth <= v.a.innerWidth && v.b.scrollWidth <= v.b.innerWidth && !v.erroresConsola;
  console.log(`${marca(ok)} ${p.padEnd(28)} ${label.padEnd(11)} ${v ? `ancho ${v.a.scrollWidth}/${v.a.innerWidth}, abierto ${v.b.scrollWidth}/${v.b.innerWidth}${v.b.wide ? ' · ' + v.b.sample.join(' ') : ''}${v.erroresConsola ? ' · ' + v.erroresConsola.join(' ') : ''}` : 'sin resultado'}`);
  if (SHOT) await run(['--url', BASE + p, '--wait', '1500', ...args, '--shot', join(SHOT, `${p === '/' ? 'portada' : 'reto'}-${label.replace(' ', '-')}.png`), '--full']);
}
for (const p of PAGES) {
  const v = await run(['--url', BASE + p, '--wait', '1200', '--width', '375', '--height', '812', '--mobile', '--dark'], THEME);
  console.log(`${marca(v && v.ok)} ${p.padEnd(28)} tema        ${JSON.stringify(v)}`);
  const g = await run(['--url', BASE + p, '--wait', '1200', '--width', '375', '--height', '812', '--mobile', '--light'], GLOBO);
  console.log(`${marca(g && g.ok)} ${p.padEnd(28)} globo       ${JSON.stringify(g)}`);
}
for (const [label, args] of [['375', ['--width', '375', '--height', '812', '--mobile', '--light']], ['1024 oscuro', ['--width', '1024', '--height', '900', '--dark']]]) {
  const v = await run(['--url', BASE + RETO, '--wait', '1500', ...args, ...(SHOT ? ['--shot', join(SHOT, `reto-en-vivo-${label.replace(' ', '-')}.png`)] : [])], RETO_JS);
  console.log(`${marca(v && v.ok)} ${RETO.padEnd(28)} en vivo ${label.padEnd(11)} ${JSON.stringify(v)}`);
}
{
  // sin JavaScript: el HTML del build ya trae el flujo, las cuentas y la tabla (lo revisa el DOM antes de que corra app.js)
  const html = readFileSync(join(DIST, RETO.slice(1), 'index.html'), 'utf8');
  const sinScripts = html.replace(/<script\b[^>]*src=[^>]*><\/script>/g, '');
  const ok = /<svg[^>]*class="dg__svg"/.test(sinScripts) && (sinScripts.match(/class="dg-node /g) || []).length === 5 && /class="fv"/.test(sinScripts) && (sinScripts.match(/<td class="(no-)?cumple"/g) || []).length === 12;
  console.log(`${marca(ok)} ${RETO.padEnd(28)} sin JS      SVG del flujo con 5 piezas, la capa de réplicas y la tabla del p95 (12 celdas) en el HTML`);
}
const s = await run(['--url', BASE + '/', '--wait', '2500', '--width', '1024', '--height', '800', '--light'], SW);
const swOk = s && s.controller && PAGES.every((p) => s.cached.includes(p)) && s.cached.includes('/motor/servidor.mjs') && s.titulo && s.titulo.includes('Hazle una pregunta') && s.corre;
console.log(`${marca(swOk)} sin conexión: ${JSON.stringify(s)}`);
server.close();
console.log(bad ? `\n✗ ${bad} problema(s)` : '\n✓ todo bien');
process.exit(bad ? 1 : 0);
