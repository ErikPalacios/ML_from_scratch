// Las estaciones donde la persona escribe cada función desde cero (la rama «Visión industrial»). Sus contratos, sus pistas
// y su prueba viven en el kit (kits/<slug>/taller/funciones.json: los leen verificar.py y pista.py) y la función de
// referencia en kits/<slug>-solucion/referencia.json (la saca herramientas/arma_kit.py del código probado). Aquí se leen
// para la página: nadie las vuelve a escribir en el JSON de la estación, que solo dice qué funciones van en cada paso.
// Lo usan build.mjs y validate.mjs.
import { existsSync, readFileSync } from 'node:fs';
import { join } from 'node:path';

/** { funciones: Map id → contrato con su `referencia`, revisiones: [...] }, o null si el kit no es de éstos. */
export function leerFunciones(root, slug) {
  const f = join(root, 'kits', slug, 'taller', 'funciones.json');
  if (!existsSync(f)) return null;
  const d = JSON.parse(readFileSync(f, 'utf8')), r = join(root, 'kits', `${slug}-solucion`, 'referencia.json');
  const ref = existsSync(r) ? JSON.parse(readFileSync(r, 'utf8')) : {};
  return { funciones: new Map(d.funciones.map((x) => [x.id, { ...x, referencia: ref[x.id] || '' }])), revisiones: d.revisiones };
}

/** Lo que tienen que cumplir la estación y su kit juntos. Devuelve los errores. */
export function revisarFunciones(e, F) {
  const usa = e.guiado.some((g) => g.funciones);
  if (!F) return usa ? ['guiado.funciones: el kit no trae taller/funciones.json'] : [];
  if (!usa) return ['el kit trae taller/funciones.json y ningún paso del guiado dice sus «funciones»'];
  const errs = [], vistas = new Map();
  if (e.mundo.python !== 'uv run') errs.push('mundo.python: en estos kits es «uv run»');
  for (const g of e.guiado) for (const x of g.funciones || []) {
    const f = F.funciones.get(x);
    if (!f) { errs.push(`guiado.${g.id}: no hay función «${x}» en funciones.json`); continue; }
    if (vistas.has(x)) errs.push(`guiado.${g.id}: «${x}» ya está en el paso ${vistas.get(x)}`);
    vistas.set(x, g.n);
    if (f.paso !== g.n) errs.push(`«${x}» está en el paso ${g.n} de la página y en el ${f.paso} de funciones.json`);
  }
  const nombre = (f) => f.donde.split('.').at(-1);
  for (const [id, f] of F.funciones) {
    if (!vistas.has(id)) errs.push(`la función «${id}» no está en ningún paso del guiado`);
    if (f.pistas.length !== 3 || f.pistas.some((p) => !p.trim())) errs.push(`«${id}»: son tres pistas (la idea, los pasos, casi el código)`);
    if (!f.referencia) errs.push(`«${id}»: falta su referencia (corre kits/vision-mundo/herramientas/arma_kit.py)`);
    // la solución no se enseña en el código del paso: ahí van ejemplos con otros nombres
    for (const g of e.guiado) for (const c of g.codigo) if (f.archivo.endsWith('.py') && nombre(f) !== '__init__' && new RegExp(`\\bdef ${nombre(f)}\\(`).test(c.code)) errs.push(`guiado.${g.id}.codigo: trae la solución de «${id}»`);
  }
  const ids = new Set([...F.funciones.keys(), ...F.revisiones.map((x) => x.id)]);
  e.solo.objetivos.forEach((o) => ids.has(o.check) || errs.push(`solo.objetivos: verificar.py no tiene el check «${o.check}»`));
  return errs;
}
