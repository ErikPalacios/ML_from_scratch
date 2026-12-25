// Las estaciones de «Visión industrial» y sus kits. Las lee de content/vision/estaciones/, las revisa contra su molde
// (tools/estacion-molde.mjs) y contra su kit (tools/funciones.mjs), y arma el .zip que se baja. Lo usa tools/vision.mjs.
import { existsSync, lstatSync, readFileSync, readdirSync, statSync } from 'node:fs';
import { dirname, join, relative } from 'node:path';
import { fileURLToPath } from 'node:url';
import { cruzadas, estacion as molde } from './estacion-molde.mjs';
import { leerFunciones, revisarFunciones } from './funciones.mjs';
import { zip } from './zip.mjs';

const ROOT = join(dirname(fileURLToPath(import.meta.url)), '..');
export const slugDe = (id) => `vision-industrial-${id}`;

/** La estación completa: su JSON, sus funciones, sus prompts leídos y las carpetas de su kit. Truena con la lista de errores. */
export function cargarEstacion(id) {
  const f = join(ROOT, 'content', 'vision', 'estaciones', `${id}.json`), e = JSON.parse(readFileSync(f, 'utf8')), slug = slugDe(id), F = leerFunciones(ROOT, slug);
  const errs = molde(e, ''); if (!errs.length) errs.push(...cruzadas(e), ...revisarFunciones(e, F));
  if (e.id !== id) errs.push(`id: dice «${e.id}»`);
  for (const r of [...Object.values(e.prompts || {}), ...(e.guiado || []).flatMap((g) => (g.figuras || []).map((x) => x.svg))]) if (!existsSync(join(ROOT, r))) errs.push(`no existe ${r}`);
  if (errs.length) throw new Error(`content/vision/estaciones/${id}.json\n  ${errs.join('\n  ')}`);
  const kit = join(ROOT, 'kits', slug);
  return { ...e, slug, funciones: F.funciones, kit, solucion: `${kit}-solucion`, prompts: Object.fromEntries(Object.entries(e.prompts).map(([k, r]) => [k, readFileSync(join(ROOT, r), 'utf8').trim()])) };
}

// ---------------------------------------------------------------- lo que el kit lleva escrito: GUION.md y OBJETIVOS.md
const sinHtml = (s) => s.replace(/<b>(.*?)<\/b>/g, '**$1**').replace(/<code>(.*?)<\/code>/g, '`$1`').replace(/<[^>]+>/g, '').replace(/&lt;/g, '<').replace(/&gt;/g, '>').replace(/&amp;/g, '&');
const cerca = (lang, code) => ['```' + lang, code, '```'], nota = (n) => (n ? ['', sinHtml(n)] : []);
function guion(e) {
  const out = [`# Guion · ${e.titulo}`, '', `Ronda «Construir con ayuda». ${sinHtml(e.pregunta)}`, '', 'Las salidas de ejemplo, los dibujos y los conceptos están en la página de la estación.', ''];
  for (const p of e.guiado) {
    if (p.n === 1) {
      out.push('## Cuentas a mano', '', sinHtml(e.precalculos.intro), '');
      e.precalculos.cuentas.forEach((x, i) => out.push(`### ${i + 1}. ${sinHtml(x.pregunta)}`, '', `**Fórmula:** ${x.formula}`, '', `- **Otro ejemplo:** ${sinHtml(x.ref.cuenta)} → ${sinHtml(x.ref.valor)}`, `- **Tu cuenta:** ${sinHtml(x.taller.cuenta)} → ${sinHtml(x.taller.valor)}`, '', `**Qué decides:** ${sinHtml(x.decide)}`, '',
        ...(x.comprueba ? [...cerca('bash', x.comprueba.code), ...nota(x.comprueba.nota), ''] : []), ...(x.confirma ? [`**Lo confirmas en:** ${sinHtml(x.confirma)}`, ''] : [])));
    }
    out.push(`## Paso ${p.n} · ${p.titulo}`, '', `**Objetivo:** ${sinHtml(p.objetivo)}`, '', sinHtml(p.explica), '');
    for (const f of p.figuras || []) out.push(`> **Figura de la página:** ${sinHtml(f.alt)} ${sinHtml(f.pie)}`, '');
    for (const f of (p.funciones || []).map((x) => e.funciones.get(x))) out.push(`### Escribe \`${f.id}\``, '', `\`${f.firma}\` en \`pipeline/${f.archivo}\``, '', `- **Hace:** ${f.hace}`, `- **Entra:** ${f.entra}`, `- **Sale:** ${f.sale}`, `- **Su prueba:** ${f.prueba}`, `- **Error típico:** ${f.error}`, '', ...cerca('bash', `uv run verificar.py ${f.id}\nuv run pista.py ${f.id}     # si te atoras`), '');
    for (const c of p.codigo) out.push(`\`${c.path || c.lang}\``, '', ...cerca(c.lang, c.code), ...nota(c.nota), '');
    for (const c of p.comandos) out.push(...(c.titulo ? [`En la ${c.titulo}:`, ''] : []), ...cerca('bash', c.code), ...nota(c.nota), '');
    out.push(`**Listo cuando:** ${sinHtml(p.verifica)}`, '', ...(p.ojo ? [`**Ojo:** ${sinHtml(p.ojo)}`, ''] : []));
  }
  return out.join('\n');
}
const objetivos = (e) => [`# Objetivos · ${e.titulo}`, '', 'Ronda «Construir solo». Sin código: cada objetivo tiene su revisión en verificar.py.', '', ...e.solo.reglas.map((r) => `- ${sinHtml(r)}`), '', ...e.solo.objetivos.map((o) => `${o.n}. ${sinHtml(o.objetivo)} → \`uv run verificar.py ${o.check}\``), ''].join('\n');

// ---------------------------------------------------------------- el .zip
// lo que deja una corrida de la persona (o la mía al probar) no viaja en el zip
const FUERA = /(^|\/)(datos_generados|mis_fotos|instalacion|\.taller|\.venv|registros|\.respaldo|__pycache__|\.pytest_cache|\.ruff_cache)(\/|$)|\.pyc$|\.DS_Store$/;
const juntar = (e) => {
  const archivos = new Map();
  const meter = (raiz, a = '', sin = null) => { const ir = (dir) => { for (const n of readdirSync(dir).sort()) {
    const p = join(dir, n), rel = relative(raiz, p); if (FUERA.test(rel) || (sin && rel.split('/').includes(sin))) continue;
    if (lstatSync(p).isSymbolicLink()) throw new Error(`${e.slug}/${rel} es un enlace: en el .zip se vuelve una copia`);
    if (statSync(p).isDirectory()) ir(p); else archivos.set(a + rel, readFileSync(p));
  } }; ir(raiz); };
  meter(e.kit);
  // comparte.json: carpetas que varios kits llevan iguales (el visor 3D, la planta en Docker) y que en el repo están una vez.
  // herramientas/ es lo que solo usa quien mantiene el kit
  const c = archivos.get('comparte.json'); if (c) { archivos.delete('comparte.json'); for (const x of JSON.parse(c)) meter(join(ROOT, 'kits', x.de), `${x.a}/`, 'herramientas'); }
  meter(join(e.kit, 'mundo', 'esqueleto'));   // los archivos por llenar, en su lugar: el kit abre listo para el paso 0
  archivos.set('GUION.md', Buffer.from(guion(e))); archivos.set('OBJETIVOS.md', Buffer.from(objetivos(e)));
  return [...archivos].sort(([a], [b]) => a.localeCompare(b));
};
/** Los nombres de lo que trae el .zip, sin armarlo. */
export const zipNombres = (e) => juntar(e).map(([rel]) => `${e.slug}/${rel}`);
export function zipDe(e) {
  return zip(juntar(e).map(([rel, data]) => ({ name: `${e.slug}/${rel}`, data, mode: /\.(py|sh)$/.test(rel) && data.slice(0, 2).toString() === '#!' ? 0o755 : 0o644 })));
}
