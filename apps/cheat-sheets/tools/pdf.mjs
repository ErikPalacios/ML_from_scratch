#!/usr/bin/env node
// Imprime el PDF de las hojas rápidas (A3 horizontal) desde dist/ servido, con el diseño TrueML.
//   node tools/pdf.mjs              todas las de sheets.json
//   node tools/pdf.mjs docker git   solo esas
// Arma dist/ antes (con un PDF vacío si la hoja todavía no tiene) y otra vez al final: el tamaño del PDF va en la barra.
import { createServer } from 'node:http';
import { readFileSync, writeFileSync, existsSync, statSync, mkdtempSync, rmSync } from 'node:fs';
import { dirname, join, extname } from 'node:path';
import { fileURLToPath } from 'node:url';
import { spawn, execFileSync } from 'node:child_process';
import { tmpdir } from 'node:os';

const ROOT = join(dirname(fileURLToPath(import.meta.url)), '..');
const DIST = join(ROOT, 'dist');
const CHROME = process.env.CHROME || '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome';
const TODAS = JSON.parse(readFileSync(join(ROOT, 'sheets.json'), 'utf8'));
const pedidas = process.argv.slice(2);
for (const id of pedidas) if (!TODAS.some((s) => s.id === id)) { console.error(`[pdf] no existe la hoja ${id}`); process.exit(1); }
const hojas = TODAS.filter((s) => !pedidas.length || pedidas.includes(s.id));
const ruta = (s) => join(ROOT, 'sheets', s.id, s.pdf);
const build = () => execFileSync('node', [join(ROOT, 'tools', 'build.mjs')], { stdio: ['ignore', 'ignore', 'inherit'] });

for (const s of TODAS) if (!existsSync(ruta(s))) writeFileSync(ruta(s), '');
build();
const TIPOS = { '.html': 'text/html; charset=utf-8', '.js': 'text/javascript', '.svg': 'image/svg+xml', '.png': 'image/png' };
const server = createServer((req, res) => {
  const p = decodeURIComponent(new URL(req.url, 'http://x').pathname);
  const f = join(DIST, p.endsWith('/') ? p + 'index.html' : p);
  if (!f.startsWith(DIST) || !existsSync(f) || !statSync(f).isFile()) { res.writeHead(404); res.end(); return; }
  res.writeHead(200, { 'Content-Type': TIPOS[extname(f)] || 'application/octet-stream' });
  res.end(readFileSync(f));
});
await new Promise((r) => server.listen(0, '127.0.0.1', r));
const base = `http://localhost:${server.address().port}`;
let mal = 0;
const imprimir = (s) => new Promise((resolve) => {
  const perfil = mkdtempSync(join(tmpdir(), 'hoja-pdf-'));
  const ch = spawn(CHROME, ['--headless=new', '--no-pdf-header-footer', '--virtual-time-budget=8000', `--print-to-pdf=${ruta(s)}`, `--user-data-dir=${perfil}`, `${base}/${s.id}/`], { stdio: 'ignore' });
  const reloj = setTimeout(() => ch.kill('SIGKILL'), 60000);
  ch.on('close', () => {
    clearTimeout(reloj);
    rmSync(perfil, { recursive: true, force: true, maxRetries: 5, retryDelay: 200 });
    const bytes = statSync(ruta(s)).size;
    if (!bytes) mal++;
    console.log(`${bytes ? 'ok ' : 'MAL'} ${s.id}: ${(bytes / 1e6).toFixed(1)} MB`);
    resolve();
  });
});
const cola = [...hojas];
await Promise.all([0, 1, 2].map(async () => { while (cola.length) await imprimir(cola.shift()); })); // tres Chrome a la vez
server.close();
build();
process.exit(mal ? 1 : 0);
