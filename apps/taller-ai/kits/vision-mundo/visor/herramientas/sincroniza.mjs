#!/usr/bin/env node
// Copia la escena del láser de «Arma tu servidor» a pagina/escena/, sin cambiarle nada: allá se edita, aquí se usa.
//   node herramientas/sincroniza.mjs             copia
//   node herramientas/sincroniza.mjs --revisar   solo dice si la copia se quedó vieja (sale con 1)
import { createHash } from 'node:crypto';
import { existsSync, mkdirSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

const AQUI = dirname(dirname(fileURLToPath(import.meta.url))), ARMA = join(AQUI, '../../../../arma-tu-servidor'), DEST = join(AQUI, 'pagina', 'escena');
const revisar = process.argv.includes('--revisar'), sha = (b) => createHash('sha256').update(b).digest('hex');
const three = JSON.parse(readFileSync(join(ARMA, 'vendor/three/version-proyectos.json'), 'utf8'));
const copia = [['site/proyectos/motor.js', 'proyectos/motor.js'], ['site/proyectos/laser-soldadura.js', 'proyectos/laser-soldadura.js'], [`vendor/three/${three.archivo}`, `vendor/three/${three.archivo}`]];
if (!readFileSync(join(ARMA, copia[0][0]), 'utf8').includes(three.archivo)) throw new Error(`motor.js no importa ${three.archivo}`);

const origen = {}; let viejos = 0;
if (!revisar) rmSync(DEST, { recursive: true, force: true });
for (const [de, a] of copia) {
  const b = readFileSync(join(ARMA, de)), d = join(DEST, a); origen[a] = { de: `apps/arma-tu-servidor/${de}`, sha256: sha(b) };
  if (revisar) { if (!existsSync(d) || sha(readFileSync(d)) !== sha(b)) { viejos++; console.log(`[visor] se quedó vieja: ${a}`); } } else { mkdirSync(dirname(d), { recursive: true }); writeFileSync(d, b); }
}
if (!revisar) writeFileSync(join(DEST, 'ORIGEN.json'), `${JSON.stringify({ nota: 'Copia exacta. No se edita aquí: se cambia en Arma tu servidor y se corre herramientas/sincroniza.mjs.', archivos: origen }, null, 2)}\n`);
console.log(viejos ? '[visor] corre: node herramientas/sincroniza.mjs' : `[visor] ${copia.length} archivos al día`); process.exit(viejos ? 1 : 0);
