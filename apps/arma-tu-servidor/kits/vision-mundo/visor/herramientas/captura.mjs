#!/usr/bin/env node
// Abre el visor en Chrome, corre un programa y toma fotos en momentos exactos. Para quien mantiene el kit.
//   node herramientas/captura.mjs --prog "python3 demos/demo.py pixel" --fotos mitad,fin,empuja [--pieza 0] [--vista nube] [--altura 4]
//        [--dir carpeta] [--nombre pixel] [--ancho 1440 --alto 900] [--puerto 8137] [--sin-prog] [--celular]
// Levanta su propio servidor si no hay uno. Sale con 1 si la página tuvo un error.
import { spawn } from 'node:child_process';
import { mkdirSync, mkdtempSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

const A = process.argv.slice(2), op = (k, d) => (A.includes(`--${k}`) ? A[A.indexOf(`--${k}`) + 1] : d), si = (k) => A.includes(`--${k}`), AQUI = dirname(dirname(fileURLToPath(import.meta.url)));
const puerto = Number(op('puerto', 8137)), url = `http://localhost:${puerto}/`, DIR = op('dir', join(tmpdir(), 'visor-fotos')), nombre = op('nombre', 'visor'), pieza = Number(op('pieza', 0));
const MOMENTO = { mitad: 'x > 15', corta: '(p.veredicto || p.muda) && x > 95', fin: 'x > 212', veredicto: '(p.veredicto || p.muda) && x > 230', plazo: 'x > 352', empuja: 'p.tEmpuje && performance.now() / 1000 - p.tEmpuje > 0.28', pasa: 'x > 470' };
const pausa = (ms) => new Promise((r) => setTimeout(r, ms)), vive = () => fetch(url).then((r) => r.ok, () => false); mkdirSync(DIR, { recursive: true });
let srv = null; if (!(await vive())) { srv = spawn('python3', [join(AQUI, 'servidor.py'), '--puerto', String(puerto)], { stdio: 'ignore' }); for (let i = 0; i < 40 && !(await vive()); i++) await pausa(100); }
const tmp = mkdtempSync(join(tmpdir(), 'visor-')), chrome = spawn(process.env.CHROME_PATH || '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome', ['--headless=new', '--use-angle=metal', '--enable-gpu', '--ignore-gpu-blocklist', '--no-first-run', '--hide-scrollbars', '--remote-debugging-port=0', `--user-data-dir=${tmp}`, 'about:blank'], { stdio: ['ignore', 'ignore', 'pipe'] });
let prog = null, mal = 0; const fin = (c) => { for (const p of [prog, chrome, srv]) try { p && p.kill('SIGKILL'); } catch {} setTimeout(() => { try { rmSync(tmp, { recursive: true, force: true }); } catch {} process.exit(c); }, 150); }; setTimeout(() => { console.error('[captura] pasó el tope de 85 s'); fin(3); }, 85000);
const ws = new WebSocket(await new Promise((res) => { let b = ''; chrome.stderr.on('data', (d) => { b += d; const m = b.match(/DevTools listening on (ws:\S+)/); if (m) res(m[1]); }); })); await new Promise((r) => { ws.onopen = r; });
let n = 0; const pend = new Map(); ws.onmessage = (e) => { const m = JSON.parse(e.data); if (m.id) { const p = pend.get(m.id); pend.delete(m.id); m.error ? p[1](new Error(m.error.message)) : p[0](m.result); } else if (m.method === 'Runtime.exceptionThrown') { mal++; console.log(`[EXCEPCIÓN] ${m.params.exceptionDetails.exception?.description || m.params.exceptionDetails.text}`); } else if (m.method === 'Runtime.consoleAPICalled' && m.params.type === 'error') { mal++; console.log(`[error] ${m.params.args.map((a) => a.value || a.description).join(' ')}`); } };
const mandar = (method, params = {}, sessionId) => new Promise((a, b) => { pend.set(++n, [a, b]); ws.send(JSON.stringify({ id: n, method, params, sessionId })); });
const { targetId } = await mandar('Target.createTarget', { url: 'about:blank' }), { sessionId } = await mandar('Target.attachToTarget', { targetId, flatten: true }), P = (m, p) => mandar(m, p, sessionId);
const js = async (x) => { const r = await P('Runtime.evaluate', { expression: x, awaitPromise: true, returnByValue: true }); if (r.exceptionDetails) { mal++; console.log(`[js] ${r.exceptionDetails.exception?.description}`); } return r.result.value; };
const foto = async (m) => { const f = join(DIR, `${nombre}-${m}.png`), r = await P('Page.captureScreenshot', { format: 'png' }); writeFileSync(f, Buffer.from(r.data, 'base64')); console.log(`[foto] ${f}`); };
await P('Runtime.enable'); await P('Page.enable'); const cel = si('celular'); await P('Emulation.setDeviceMetricsOverride', { width: cel ? 375 : Number(op('ancho', 1440)), height: cel ? 812 : Number(op('alto', 900)), deviceScaleFactor: 1, mobile: cel }); await P('Page.navigate', { url });
for (let i = 0; i < 80 && !(await js('!!globalThis.__visor')); i++) await pausa(100); await pausa(500);
if (op('vista')) await js(`document.querySelector('[data-vista="${op('vista')}"]').click()`); if (op('altura')) await js(`(() => { const e = document.querySelector('#altura'); e.value = ${op('altura')}; e.dispatchEvent(new Event('input')); })()`); await pausa(op('vista') ? 1700 : 300);
if (si('sin-prog')) { if (op('js')) console.log(await js(op('js'))); await foto('espera'); fin(mal ? 1 : 0); } else {
  for (let i = 0; i < 60 && (await js('__visor.flujo.cola.length')); i++) await pausa(100); await js('__visor.flujo.piezas.length = 0');      // lo que quedó de antes no cuenta
  prog = spawn('/bin/sh', ['-c', `exec ${op('prog')}`], { cwd: AQUI, stdio: 'inherit' }); let acabo = false; prog.on('exit', () => { acabo = true; });
  const fps = []; for (const m of op('fotos', 'mitad,fin,empuja').split(',')) { const r = await js(`(async () => { const t0 = performance.now(); while (performance.now() - t0 < 60000) { await new Promise(requestAnimationFrame); const p = __visor.flujo.piezas.find((q) => q.n === ${pieza}); if (!p) continue; const x = __visor.flujo.S - 600 * p.n; if (${MOMENTO[m]}) return 'ya'; } return 'nunca'; })()`); if (r !== 'ya') { console.log(`[captura] nunca llegó el momento «${m}»`); mal++; continue; } fps.push(await js('__visor.porSeg')); await foto(m); }
  for (let i = 0; i < 300 && !acabo; i++) await pausa(100); await pausa(400);
  console.log('[medidas]', await js(`(() => { const V = __visor, q = (a, k) => a.length ? Math.round(a[Math.min(a.length - 1, Math.floor(a.length * k))]) : null, l = [...V.medidas.latencias].sort((a, b) => a - b), E = V.escena.E3; return JSON.stringify({ estado: V.flujo.estado, piezas: V.flujo.n + 1, fotos: V.medidas.fotos, latencia_ms: { mediana: q(l, .5), p95: q(l, .95), peor: q(l, 1) }, mb: +(V.flujo.bytes / 1e6).toFixed(2), dibujos: E.dibujos, triangulos: E.triangulos }); })()`), 'cuadros por segundo al tomar cada foto:', fps.join(', ')); fin(mal ? 1 : 0);
}
