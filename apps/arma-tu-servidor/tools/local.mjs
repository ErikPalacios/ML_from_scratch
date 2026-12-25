// Abre el sitio ya construido en tu Mac, sin internet y sin Vercel.
//   node tools/local.mjs              sirve dist/ en http://localhost:4173 y abre el navegador
//   node tools/local.mjs --construir  antes vuelve a construir dist/ (≈ 1 min)
//   --puerto 4200 · --sin-abrir
import { createServer } from 'node:http';
import { readFileSync, existsSync, statSync } from 'node:fs';
import { join, extname, sep } from 'node:path';
import { spawn, spawnSync } from 'node:child_process';
import { ROOT } from './datos.mjs';

const arg = (k) => process.argv.includes(k);
const PUERTO = arg('--puerto') ? Number(process.argv[process.argv.indexOf('--puerto') + 1]) : 4173;
const DIST = join(ROOT, 'dist');
const TIPOS = { '.html': 'text/html; charset=utf-8', '.js': 'text/javascript; charset=utf-8', '.mjs': 'text/javascript; charset=utf-8', '.css': 'text/css; charset=utf-8', '.json': 'application/json; charset=utf-8', '.webmanifest': 'application/manifest+json', '.svg': 'image/svg+xml', '.png': 'image/png', '.webp': 'image/webp', '.jpg': 'image/jpeg', '.woff2': 'font/woff2', '.mp4': 'video/mp4', '.xml': 'application/xml', '.pdf': 'application/pdf', '.zip': 'application/zip' };

if (arg('--construir') || !existsSync(join(DIST, 'index.html'))) {
  console.log('Construyendo el sitio (≈ 1 min)…');
  const r = spawnSync(process.execPath, [join(ROOT, 'tools', 'build.mjs')], { stdio: 'inherit' });
  if (r.status !== 0) process.exit(r.status || 1);
}

const servidor = createServer((req, res) => {
  let ruta;
  try { ruta = decodeURIComponent(new URL(req.url, 'http://x').pathname); } catch { res.writeHead(400); res.end(); return; }
  ruta = ruta.replace(/^\/v\/[^/]+(?=\/)/, ''); // /v/<BUILD>/x.js → /x.js, como el rewrite de vercel.json
  if (ruta !== '/' && !ruta.endsWith('/') && !extname(ruta)) { res.writeHead(307, { Location: `/${ruta.replace(/^\/+/, '')}/` }); res.end(); return; }
  // sin service worker: guardaría una copia vieja del sitio y no verías tus cambios
  const archivo = join(DIST, ruta.endsWith('/') ? `${ruta}index.html` : ruta);
  if (ruta === '/sw.js' || !archivo.startsWith(DIST + sep) || !existsSync(archivo) || !statSync(archivo).isFile()) { res.writeHead(404, { 'Content-Type': 'text/plain; charset=utf-8' }); res.end('404'); return; }
  res.writeHead(200, { 'Content-Type': TIPOS[extname(archivo)] || 'text/plain; charset=utf-8', 'Cache-Control': 'no-store' });
  res.end(readFileSync(archivo));
});
servidor.on('error', (e) => {
  console.error(e.code === 'EADDRINUSE' ? `El puerto ${PUERTO} está ocupado. Prueba con: --puerto ${PUERTO + 1}` : e.message);
  process.exit(1);
});
servidor.listen(PUERTO, 'localhost', () => {
  const url = `http://localhost:${PUERTO}`;
  console.log(`Arma tu servidor, en tu Mac: ${url}\nProyectos de visión: ${url}/proyectos/\nVisión industrial: ${url}/vision/\nPara apagarlo: Control + C`);
  if (!arg('--sin-abrir') && process.platform === 'darwin') spawn('open', [url], { stdio: 'ignore' });
});
