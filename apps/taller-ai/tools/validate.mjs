#!/usr/bin/env node
// Valida content/ramas.json y cada estación de content/estaciones/*.json contra el molde (schema.mjs) y su línea
// (tools/lineas.mjs: el tronco C01 o una rama), y revisa que existan sus prompts y que no quede ningún @@HUECO@@ sin llenar.
//   node tools/validate.mjs
import { readFileSync, readdirSync, existsSync } from 'node:fs';
import { dirname, join, relative } from 'node:path';
import { fileURLToPath } from 'node:url';
import { estacion, cruzadas, practica, cruzadasPractica } from './schema.mjs';
import { RAMAS, revisarRamas, cruzadasLinea } from './lineas.mjs';
import { leerFunciones, revisarFunciones } from './funciones.mjs';

const ROOT = join(dirname(fileURLToPath(import.meta.url)), '..');
const DIR = join(ROOT, 'content', 'estaciones');

// Los moldes traen huecos como @@TITULO@@. En lo publicado no puede quedar ninguno: ni en el JSON, ni en los prompts, ni en la carpeta de la estación.
const huecos = (rels) => [...new Set(rels)].filter((rel) => existsSync(join(ROOT, rel))).flatMap((rel) =>
  [...new Set(readFileSync(join(ROOT, rel), 'utf8').match(/@@[\p{Lu}\d_]+@@/gu) || [])].map((h) => `${rel}: quedó sin llenar ${h}`));
const carpeta = (rel) => !existsSync(join(ROOT, rel)) ? [] : readdirSync(join(ROOT, rel), { recursive: true, withFileTypes: true })
  .filter((x) => x.isFile() && /\.(md|json|svg|html|txt)$/.test(x.name)).map((x) => relative(ROOT, join(x.parentPath, x.name)));

let total = 0;
{
  const errs = revisarRamas();
  errs.forEach((x) => console.error('  ✗ ' + x));
  console.log(`${errs.length ? '✗' : '✓'} ramas.json: ${RAMAS.map((r) => `${r.nombre} (${r.estaciones.length} estaciones)`).join(', ')}`);
  total += errs.length;
}
for (const f of readdirSync(DIR).filter((f) => f.endsWith('.json')).sort()) {
  const e = JSON.parse(readFileSync(join(DIR, f), 'utf8'));
  const errs = estacion(e, f.replace('.json', ''));
  if (!errs.length) {
    errs.push(...cruzadas(e), ...cruzadasLinea(e), ...revisarFunciones(e, leerFunciones(ROOT, `${e.rama || e.caso}-${e.id}`)));
    if (`${e.rama || e.caso}-${e.id}.json` !== f) errs.push(`el archivo debería llamarse ${e.rama || e.caso}-${e.id}.json`);
    for (const [k, rel] of Object.entries(e.prompts)) if (!existsSync(join(ROOT, rel))) errs.push(`prompts.${k}: no existe ${rel}`);
    for (const g of e.guiado) for (const x of g.figuras || []) if (!existsSync(join(ROOT, x.svg))) errs.push(`guiado.${g.id}.figuras: no existe ${x.svg}`);
  }
  // Las prácticas desde cero: su molde, y que sus conceptos existan en la estación o en alguna práctica.
  const ps = errs.length ? [] : (e.practicas || []).map((rel) => JSON.parse(readFileSync(join(ROOT, rel), 'utf8')));
  ps.forEach((p, i) => errs.push(...practica(p, e.practicas[i])));
  if (!errs.length && ps.length) {
    const conocidos = new Set([...e.conceptos.map((c) => c.id), ...ps.flatMap((p) => p.conceptos.map((c) => c.id))]);
    ps.forEach((p) => errs.push(...cruzadasPractica(p, conocidos, (rel) => existsSync(join(ROOT, rel)))));
  }
  errs.push(...huecos([`content/estaciones/${f}`, ...carpeta(`content/estaciones/${f.replace('.json', '')}`), ...Object.values(e.prompts || {}), ...(e.practicas || []), ...ps.flatMap((p) => Object.values(p.prompts || {}))]));
  errs.forEach((x) => console.error('  ✗ ' + x));
  console.log(`${errs.length ? '✗' : '✓'} ${f}: ${e.conceptos?.length ?? 0} conceptos, ${e.guiado?.length ?? 0} pasos, ${e.fallas?.length ?? 0} fallas, ${ps.length} prácticas desde cero`);
  total += errs.length;
}
process.exit(total ? 1 : 0);
