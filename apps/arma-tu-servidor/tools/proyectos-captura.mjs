#!/usr/bin/env node
// Revisa y fotografía «Proyectos de visión» en Chrome, con la tarjeta gráfica de la Mac (rápido: una sola pestaña).
//   node tools/proyectos-captura.mjs <id> [--tarjetas inicio,idea-1,paso-x | todas] [--caso 2] [--seg 3] [--ancho 1440 --alto 900]
//        [--solo-escena] [--celular] [--lang en] [--dir carpeta] [--portada <tarjeta>[:caso]]   (portada.webp de 1280 × 800)
//   node tools/proyectos-captura.mjs <id> --revisar     (piezas, vistas y acciones que existan; errores; ancho a 375 y 1440)
// --dist <carpeta> usa otro dist (varios a la vez: ARMA_DIST=… node tools/build.mjs).
import { createServer } from 'node:http';
import { existsSync, mkdirSync, mkdtempSync, readFileSync, rmSync, statSync, writeFileSync } from 'node:fs';
import { spawn } from 'node:child_process';
import { tmpdir } from 'node:os';
import { extname, join } from 'node:path';
import { ROOT } from './datos.mjs';

const A = process.argv.slice(2), id = A[0], op = (k, d) => (A.includes(`--${k}`) ? A[A.indexOf(`--${k}`) + 1] : d), si = (k) => A.includes(`--${k}`);
const DIST = op('dist', join(ROOT, 'dist')), DIR = op('dir', '/tmp/proy'), LANG = op('lang', 'es'), TYPES = { '.html': 'text/html; charset=utf-8', '.js': 'text/javascript', '.mjs': 'text/javascript', '.css': 'text/css', '.svg': 'image/svg+xml', '.webp': 'image/webp', '.json': 'application/json', '.webmanifest': 'application/json' };
const server = createServer((q, r) => { const p = decodeURIComponent(new URL(q.url, 'http://x').pathname).replace(/^\/v\/[^/]+(?=\/)/, ''); let f = join(DIST, p); if (p.endsWith('/')) f = join(f, 'index.html'); if (!existsSync(f) || !statSync(f).isFile()) { r.writeHead(404); r.end(); return; } r.writeHead(200, { 'Content-Type': TYPES[extname(f)] || 'application/octet-stream' }); r.end(readFileSync(f)); });
await new Promise((r) => server.listen(0, '127.0.0.1', r));
const url = `http://127.0.0.1:${server.address().port}${LANG === 'en' ? '/en' : ''}/${id === 'indice' ? 'proyectos/' : id === 'portada' ? '' : `proyectos/${id}/`}`;
const tmp = mkdtempSync(join(tmpdir(), 'proy-')), chrome = spawn(process.env.CHROME_PATH || '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome', ['--headless=new', ...(process.env.SIN_GPU ? ['--use-angle=swiftshader', '--enable-unsafe-swiftshader'] : ['--use-angle=metal', '--enable-gpu', '--ignore-gpu-blocklist']), '--no-first-run', '--hide-scrollbars', '--remote-debugging-port=0', `--user-data-dir=${tmp}`, 'about:blank'], { stdio: ['ignore', 'ignore', 'pipe'] });
const vistos = new Set(); let mal = 0; const fin = (c) => { try { chrome.kill('SIGKILL'); } catch {} setTimeout(() => { try { rmSync(tmp, { recursive: true, force: true }); } catch {} process.exit(c); }, 150); };
setTimeout(() => { console.error('[captura] pasó el tope de 100 s'); fin(3); }, 100000);
const ws = new WebSocket(await new Promise((res) => { let b = ''; chrome.stderr.on('data', (d) => { b += d; const m = b.match(/DevTools listening on (ws:\S+)/); if (m) res(m[1]); }); })); await new Promise((r) => { ws.onopen = r; });
let n = 0, listo = null; const pend = new Map(); ws.onmessage = (e) => { const m = JSON.parse(e.data); if (m.id) { const p = pend.get(m.id); pend.delete(m.id); m.error ? p[1](new Error(m.error.message)) : p[0](m.result); } else if (m.method === 'Page.loadEventFired') listo && listo(); else if (m.method === 'Runtime.exceptionThrown') { mal++; const x = m.params.exceptionDetails.exception?.description || m.params.exceptionDetails.text; if (!vistos.has(x)) { vistos.add(x); console.log(`[EXCEPCIÓN] ${x}`); } } else if (m.method === 'Runtime.consoleAPICalled' && /error|warning/.test(m.params.type)) { const x = m.params.args.map((a) => a.value || a.description).join(' '); console.log(`[${m.params.type}] ${x}`); if (m.params.type === 'error' || /sin escena/.test(x)) mal++; } };
const mandar = (method, params = {}, sessionId) => new Promise((a, b) => { pend.set(++n, [a, b]); ws.send(JSON.stringify({ id: n, method, params, sessionId })); });
const { targetId } = await mandar('Target.createTarget', { url: 'about:blank' }), { sessionId } = await mandar('Target.attachToTarget', { targetId, flatten: true }), P = (m, p) => mandar(m, p, sessionId);
const js = async (x) => { const r = await P('Runtime.evaluate', { expression: x, awaitPromise: true, returnByValue: true }); if (r.exceptionDetails) { mal++; console.log(`[js] ${r.exceptionDetails.exception?.description}`); } return r.result.value; };
const pausa = (ms) => new Promise((r) => setTimeout(r, ms));
async function abrir(w, h, movil = false) { await P('Emulation.setDeviceMetricsOverride', { width: w, height: h, deviceScaleFactor: 1, mobile: movil }); const l = new Promise((r) => { listo = r; }); await P('Page.navigate', { url }); await Promise.race([l, pausa(8000)]); if (id !== 'indice' && id !== 'portada') for (let i = 0; i < 60 && !(await js('!!globalThis.__proyecto')); i++) await pausa(100); await pausa(250); }
const foto = async (f, clip, format = 'png', quality) => { const r = await P('Page.captureScreenshot', { format, ...(quality ? { quality } : {}), ...(clip ? { clip: { ...clip, scale: 1 } } : {}) }); writeFileSync(f, Buffer.from(r.data, 'base64')); console.log(`[foto] ${f}`); };
await P('Runtime.enable'); await P('Page.enable'); mkdirSync(DIR, { recursive: true });
const seg = Number(op('seg', 3)), caso = op('caso', null);
const poner = async (t, c = caso) => { if (c !== null && c !== undefined) await js(`document.querySelectorAll('[data-caso]')[${Number(c)}].click()`); return js(`(async () => { const p = __proyecto, el = document.getElementById('${t}'); if (!el) return 'no existe'; el.scrollIntoView({ block: 'start', behavior: 'instant' }); await new Promise((r) => setTimeout(r, 120)); p.activar('${t}', false); p.E3 && p.E3.adelantar(${seg}); return JSON.stringify(p.E3 && { ...p.E3.estado(), dibujos: p.E3.dibujos, triangulos: p.E3.triangulos }); })()`); };
if (id === 'indice' || id === 'portada') { await abrir(Number(op('ancho', 1440)), Number(op('alto', 1000))); await foto(join(DIR, `${id}.png`)); }
else if (op('portada', null)) {
  const [t, c] = op('portada').split(':'); await abrir(1280, 800); await js(`(() => { const s = document.createElement('style'); s.textContent = '.proy{display:block!important}.proy__esc{position:fixed!important;inset:0!important;height:800px!important;width:1280px!important;border-radius:0!important;margin:0!important;z-index:99}.proy__nav,.proy__barra,.proy3d__etiquetas{display:none!important}'; document.head.append(s); })()`); await pausa(300); console.log(await poner(t, c)); await pausa(60); const y0 = await js('scrollY');
  await foto(join(ROOT, 'content', 'proyectos', id, 'portada.webp'), { x: 0, y: y0, width: 1280, height: 800 }, 'webp', 82);
} else if (si('revisar')) {
  for (const [w, h, m] of [[1440, 900, false], [375, 812, true]]) {
    await abrir(w, h, m);
    const r = JSON.parse(await js(`(async () => { const p = __proyecto, E = p.E3, mal = []; if (!E) return JSON.stringify({ mal: ['sin escena 3D'] }); const ids = new Set([...E.piezas, ...E.cables]), vistas = new Set(E.vistas), usadas = new Set(); let max = 0, tri = 0;
      for (const t of p.tarjetas) { const e = JSON.parse(document.getElementById(t).dataset.escena); for (const x of [...(e.nuevas || [])]) { usadas.add(x); if (!ids.has(x)) mal.push(t + ': la escena no tiene «' + x + '»'); } for (const x of e.etiquetas || []) if (!E.piezas.includes(x)) mal.push(t + ': etiqueta de una pieza que no existe: ' + x); if (e.vista && !vistas.has(e.vista)) mal.push(t + ': no hay vista «' + e.vista + '»'); p.activar(t, false); E.adelantar(1); max = Math.max(max, E.dibujos); tri = Math.max(tri, E.triangulos); if (E.muestra() < 12) mal.push(t + ': la escena se ve vacía'); }
      for (const x of ids) if (!usadas.has(x)) mal.push('ninguna tarjeta del armado pone «' + x + '»'); for (const b of document.querySelectorAll('[data-pieza]')) if (!E.piezas.includes(b.dataset.pieza)) mal.push('la lista nombra «' + b.dataset.pieza + '», que no está en la escena');
      const firmas = new Set(); for (const b of document.querySelectorAll('[data-caso]')) { b.click(); firmas.add([...document.querySelectorAll('[data-valor]')].map((x) => x.textContent).join('|')); } if (firmas.size < document.querySelectorAll('[data-caso]').length) mal.push('hay casos que dan las mismas lecturas'); if (/NaN|undefined|∞/.test([...firmas].join())) mal.push('una lectura da NaN, undefined o ∞'); if (max > 450) mal.push('demasiadas llamadas de dibujo: ' + max);
      document.querySelectorAll('details').forEach((d) => { d.open = true; }); const cw = document.documentElement.clientWidth, anchos = [...document.querySelectorAll('.main *')].filter((x) => { const r = x.getBoundingClientRect(); if (!r.width || r.right <= cw + 1) return false; let q = x.parentElement; while (q) { if (/auto|scroll|hidden/.test(getComputedStyle(q).overflowX)) return false; q = q.parentElement; } return true; }).slice(0, 4).map((x) => x.tagName + '.' + x.className); if (anchos.length) mal.push('se sale de ancho: ' + anchos.join(', '));
      let c0 = E.cuadros; await new Promise((r) => setTimeout(r, 1000)); return JSON.stringify({ mal: [...new Set(mal)], dibujos: max, triangulos: tri, cuadros_s: E.cuadros - c0, tarjetas: p.tarjetas.length }); })()`));
    mal += r.mal.length; console.log(`[${w}] ${JSON.stringify(r)}`);
  }
} else {
  const cel = si('celular'); await abrir(cel ? 375 : Number(op('ancho', 1440)), cel ? 812 : Number(op('alto', 900)), cel);
  let ts = op('tarjetas', 'inicio').split(','); if (ts[0] === 'todas') ts = await js('__proyecto.tarjetas');
  for (const t of ts) { console.log(t, await poner(t)); await pausa(40); const c = si('solo-escena') ? JSON.parse(await js(`(() => { const r = document.getElementById('escena').getBoundingClientRect(); return JSON.stringify({ x: r.x + scrollX, y: r.y + scrollY, width: r.width, height: r.height }); })()`)) : null; await foto(join(DIR, `${id}-${t}${caso !== null ? `-caso${caso}` : ''}${cel ? '-cel' : ''}.png`), c); }
}
console.log(mal ? `[captura] ${mal} problema(s)` : '[captura] todo bien'); fin(mal ? 1 : 0);
