#!/usr/bin/env node
// Revisa los planos eléctricos (/proyectos/<id>/cableado/) en Chrome y, si se pide, los fotografía.
//   node tools/cableado-captura.mjs [id…] [--dist carpeta] [--fotos carpeta] [--solo 1440-es-light]
// En 1440, 1024 y 375, en los dos idiomas y en claro y oscuro: errores de consola, desbordes, letras que se enciman o se
// salen de su dibujo, y enlaces a un ancla que no existe.
import { createServer } from 'node:http';
import { existsSync, mkdirSync, mkdtempSync, readFileSync, rmSync, statSync, writeFileSync } from 'node:fs';
import { spawn } from 'node:child_process';
import { tmpdir } from 'node:os';
import { extname, join } from 'node:path';
import { ROOT } from './datos.mjs';

const A = process.argv.slice(2), op = (k, d) => (A.includes(`--${k}`) ? A[A.indexOf(`--${k}`) + 1] : d), DIST = op('dist', join(ROOT, 'dist')), FOTOS = op('fotos', null), SOLO = op('solo', null);
const orden = JSON.parse(readFileSync(join(ROOT, 'content', 'proyectos', 'indice.json'), 'utf8')).orden, ids = A.filter((x) => orden.includes(x)); if (!ids.length) ids.push(...orden);
const TYPES = { '.html': 'text/html; charset=utf-8', '.js': 'text/javascript', '.mjs': 'text/javascript', '.css': 'text/css', '.svg': 'image/svg+xml', '.webp': 'image/webp', '.json': 'application/json', '.webmanifest': 'application/json' };
const server = createServer((q, r) => { const p = decodeURIComponent(new URL(q.url, 'http://x').pathname).replace(/^\/v\/[^/]+(?=\/)/, ''); let f = join(DIST, p); if (p.endsWith('/')) f = join(f, 'index.html'); if (!existsSync(f) || !statSync(f).isFile()) { r.writeHead(404); r.end(); return; } r.writeHead(200, { 'Content-Type': TYPES[extname(f)] || 'application/octet-stream' }); r.end(readFileSync(f)); });
await new Promise((r) => server.listen(0, '127.0.0.1', r));
const tmp = mkdtempSync(join(tmpdir(), 'cab-')), chrome = spawn(process.env.CHROME_PATH || '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome', ['--headless=new', '--no-first-run', '--hide-scrollbars', '--remote-debugging-port=0', `--user-data-dir=${tmp}`, 'about:blank'], { stdio: ['ignore', 'ignore', 'pipe'] });
const fin = (c) => { try { chrome.kill('SIGKILL'); } catch {} setTimeout(() => { try { rmSync(tmp, { recursive: true, force: true }); } catch {} process.exit(c); }, 150); };
setTimeout(() => { console.error('[cableado] pasó el tope de 150 s'); fin(3); }, 150000);
const ws = new WebSocket(await new Promise((res) => { let b = ''; chrome.stderr.on('data', (d) => { b += d; const m = b.match(/DevTools listening on (ws:\S+)/); if (m) res(m[1]); }); })); await new Promise((r) => { ws.onopen = r; });
let n = 0, listo = null, donde = '', mal = 0; const pend = new Map(), queja = (x) => { mal++; console.log(`  ✗ ${donde}: ${x}`); };
ws.onmessage = (e) => { const m = JSON.parse(e.data); if (m.id) { const p = pend.get(m.id); pend.delete(m.id); m.error ? p[1](new Error(m.error.message)) : p[0](m.result); } else if (m.method === 'Page.loadEventFired') listo && listo(); else if (m.method === 'Runtime.exceptionThrown') queja(m.params.exceptionDetails.exception?.description || m.params.exceptionDetails.text); else if (m.method === 'Runtime.consoleAPICalled' && m.params.type === 'error') queja(m.params.args.map((a) => a.value || a.description).join(' ')); };
const mandar = (method, params = {}, sessionId) => new Promise((a, b) => { pend.set(++n, [a, b]); ws.send(JSON.stringify({ id: n, method, params, sessionId })); });
const { targetId } = await mandar('Target.createTarget', { url: 'about:blank' }), { sessionId } = await mandar('Target.attachToTarget', { targetId, flatten: true }), P = (m, p) => mandar(m, p, sessionId);
const js = async (x) => { const r = await P('Runtime.evaluate', { expression: x, awaitPromise: true, returnByValue: true }); if (r.exceptionDetails) queja(r.exceptionDetails.exception?.description); return r.result.value; };
const REVISA = `(() => { const mal = [], cw = document.documentElement.clientWidth; document.querySelectorAll('details').forEach((d) => { d.open = true; });
  for (const x of document.querySelectorAll('.main *')) { const r = x.getBoundingClientRect(); if (!r.width || r.right <= cw + 1 || x.closest('svg')) continue; let q = x.parentElement, ok = false; while (q) { if (/auto|scroll|hidden/.test(getComputedStyle(q).overflowX)) { ok = true; break; } q = q.parentElement; } if (!ok) { mal.push('se sale de ancho: ' + x.tagName + '.' + x.className); break; } }
  for (const x of document.querySelectorAll('.cab-t td, .cab-t th')) if (x.scrollWidth > x.clientWidth + 2 && x.clientWidth) { mal.push('no cabe en su celda: ' + x.textContent.trim().slice(0, 50)); break; }
  for (const f of document.querySelectorAll('.cab-hoja')) { const s = f.querySelector('svg'), W = s.viewBox.baseVal.width, H = s.viewBox.baseVal.height, ts = [...s.querySelectorAll('text')].map((t) => [t, t.getBBox()]), cj = [...s.querySelectorAll('rect.cj')].map((c) => c.getBBox());
    for (const [t, b] of ts) { if (b.x < 0 || b.x + b.width > W || b.y < 0 || b.y + b.height > H + 1) mal.push(f.id + ': «' + t.textContent + '» se sale del dibujo'); for (const c of cj) { const cx = b.x + 1, cy = b.y + b.height / 2; if (cx > c.x && cx < c.x + c.width && cy > c.y && cy < c.y + c.height && b.x + b.width > c.x + c.width) mal.push(f.id + ': «' + t.textContent + '» no cabe en su caja'); } }
    for (let i = 0; i < ts.length; i++) for (let j = i + 1; j < ts.length; j++) { const a = ts[i][1], b = ts[j][1], ox = Math.min(a.x + a.width, b.x + b.width) - Math.max(a.x, b.x), oy = Math.min(a.y + a.height, b.y + b.height) - Math.max(a.y, b.y); if (ox > 1 && oy > 4.5) mal.push(f.id + ': se enciman «' + ts[i][0].textContent + '» y «' + ts[j][0].textContent + '»'); }
    const k = s.getBoundingClientRect().width / W, px = Math.min(...ts.map(([t]) => parseFloat(getComputedStyle(t).fontSize))) * k; if (px < 8.5) mal.push(f.id + ': letra de ' + px.toFixed(1) + ' px'); }
  for (const a of document.querySelectorAll('a[href^="#"]')) if (a.getAttribute('href') !== '#' && !document.getElementById(a.getAttribute('href').slice(1))) mal.push('ancla rota ' + a.getAttribute('href'));
  return JSON.stringify([...new Set(mal)]); })()`;
await P('Runtime.enable'); await P('Page.enable'); if (FOTOS) mkdirSync(FOTOS, { recursive: true }); let vistas = 0;
for (const id of ids) for (const L of ['es', 'en']) for (const [w, h] of [[1440, 900], [1024, 768], [375, 812]]) for (const tema of ['light', 'dark']) {
  const clave = `${w}-${L}-${tema}`; if (SOLO && !SOLO.split(',').includes(clave)) continue; donde = `${id} ${clave}`; vistas++;
  await P('Emulation.setDeviceMetricsOverride', { width: w, height: h, deviceScaleFactor: 1, mobile: w < 768 }); await P('Emulation.setEmulatedMedia', { features: [{ name: 'prefers-color-scheme', value: tema }] });
  const l = new Promise((r) => { listo = r; }); await P('Page.navigate', { url: `http://127.0.0.1:${server.address().port}${L === 'en' ? '/en' : ''}/proyectos/${id}/cableado/` }); await Promise.race([l, new Promise((r) => setTimeout(r, 8000))]); await js('document.fonts.ready.then(() => 1)');
  if (!(await js("!!document.querySelector('.cab-hoja')"))) { queja('sin diagramas'); continue; }
  if (FOTOS) { const alto = await js('document.documentElement.scrollHeight'); // de más de 16,384 px, Chrome repite el principio: va por tramos
    for (let y = 0, i = 0; y < alto; y += 12000, i++) { const c = await P('Page.captureScreenshot', { format: 'png', captureBeyondViewport: true, clip: { x: 0, y, width: w, height: Math.min(12000, alto - y), scale: 1 } }); writeFileSync(join(FOTOS, `${id}-${clave}${i ? `-${i + 1}` : ''}.png`), Buffer.from(c.data, 'base64')); } }
  for (const m of JSON.parse(await js(REVISA))) queja(m);
}
console.log(mal ? `[cableado] ${mal} problema(s) en ${vistas} vistas` : `[cableado] ${vistas} vistas, todo bien`); fin(mal ? 1 : 0);
