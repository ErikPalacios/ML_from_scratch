// «Ármalo a mano» (docs/plan-armalo-a-mano.md): lo que un simulador de la sección «Ármalo a mano» necesita para que
// alguien lo arme de verdad. Vive aparte de tools/build.mjs, que solo lo llama (paginaEquipo), porque otras ramas
// también cambian build.mjs.
//
// Fase 1: «Antes de empezar» y los avisos de paso.
//   content/equipos/<equipo>.json → «mano»:
//     personas     cuántas personas hacen falta (un entero);
//     dificultad   baja | media | alta;
//     tiempo       el id de un hecho: con su fuente, o con «estimado»: true (ningún fabricante lo publica);
//     herramientas [{ id, hechos, pasos }]: cada una con al menos un hecho con fuente y los pasos de «armado» donde se usa;
//     cuidados     [{ id, hechos }]: lo que dicen los manuales (la estática, desconectar, no forzar…), cada uno con su hecho;
//     manuales     [{ id, hecho }]: los documentos del fabricante (el hecho trae su nombre y su URL).
//   Cada paso de «armado.pasos» puede traer «quien» (site/armado.js → QUIENES) y «manual» ({ doc, pagina, hecho }).
//   Los textos: simuladores.<id>.mano (intro, por qué esa dificultad y esas personas, la nota del tiempo estimado,
//   herramientas.<id> { nombre, que } y cuidados.<id> { titulo, que }) y los rótulos comunes en sitio.mano.
//
// manoDe revisa todo eso (falla el build con fail) y devuelve:
//   antes  el HTML de «Antes de empezar» (se lee sin JavaScript), o '' si el simulador no lo tiene;
//   aviso  los textos de avisoPaso (site/armado.js) ya en HTML, o null.
import { QUIENES, avisoPaso } from '../site/armado.js';

export const DIFICULTADES = ['baja', 'media', 'alta'];
export { avisoPaso };

// Fase 2: lo eléctrico no se enseña a instalar (plan, decisión 6). Un paso con «quien»: «electricista» dice qué
// pedirle, nunca cómo se hace: su título, su texto y su «ojo» no pueden traer verbos de instalación (en los dos idiomas).
export const VETADAS = /\b(pela|pelar|pelas|empalm\w*|aprieta|apretar|atornill\w*|desforr\w*|ponch\w*|cablea|cablear|instálal\w*|instala el|instalar el|conecta el cable|conectar el cable|pasa el cable|pasar el cable|jala el cable|strip\w*|splic\w*|tighten\w*|screw\w*|wire (?:the|it)|(?:pull|run) the (?:cable|wire)|connect the wire|torque)\b/i;
export function vetadaEn(tx) {
  for (const k of ['titulo', 'que', 'ojo']) { const m = tx && typeof tx[k] === 'string' && tx[k].match(VETADAS); if (m) return `${k}: «${m[0]}»`; }
  return null;
}

// Fase 2: la línea de la tarjeta en la portada («3 a 5 horas, estimado · dificultad media»), de los mismos datos de
// «mano». '' si el equipo no tiene «mano» (Tu compu, todavía).
export function manoTarjeta(eq, S, tr, esc) {
  const M = eq && eq.mano;
  if (!M) return '';
  const h = eq.hechos.find((x) => x.id === M.tiempo);
  if (!h) throw new Error(`mano.tiempo usa el hecho «${M.tiempo}», que no es del equipo`);
  const t = h.unidad ? `${tr(h, 'valor')} ${tr(h, 'unidad')}` : String(tr(h, 'valor'));
  return `<span class="sim-t__mano">${esc((h.estimado ? S.tarjeta_estimado : S.tarjeta).replace('%t', t).replace('%d', S.dificultades[M.dificultad].toLowerCase()))}</span>`;
}

export function manoDe({ sim, enMano, eq, A, t, Ts, H, inline, esc, tr, enlaces, fuenteDe, fail }) {
  const M = eq.mano, tm = t.mano, S = Ts.mano;
  const donde = `${sim.equipo}.json`;
  // los campos de los pasos se revisan aunque el simulador no muestre «Antes de empezar» (un equipo de otro simulador)
  const manuales = Object.fromEntries(((M && M.manuales) || []).map((m) => [m.id, m]));
  for (const p of (A && A.pasos) || []) {
    if (p.quien !== undefined && !QUIENES.includes(p.quien)) fail(`${donde}: el paso ${p.id} dice quien «${p.quien}»; puede ser ${QUIENES.join(' o ')}`);
    if (p.quien && !(S && S.quien && S.quien[p.quien])) fail(`textos sitio.mano.quien.${p.quien} no existe (paso ${p.id})`);
    if (p.quien === 'electricista') { const v = vetadaEn(((t.armado || {}).pasos || {})[p.id]); if (v) fail(`simuladores.${sim.id}.armado.pasos.${p.id} (${v}): un paso de electricista dice qué pedirle, no cómo se instala`); }
    if (p.manual !== undefined) {
      if (!p.manual || !manuales[p.manual.doc]) fail(`${donde}: el paso ${p.id} cita el manual «${p.manual && p.manual.doc}», que no está en mano.manuales`);
      if (p.manual.hecho !== undefined && !H[p.manual.hecho]) fail(`${donde}: el manual del paso ${p.id} usa el hecho «${p.manual.hecho}», que no existe`);
      if (p.manual.pagina !== undefined && !/^[\w.,–-][\w .,–-]*$/.test(String(p.manual.pagina))) fail(`${donde}: la página del manual del paso ${p.id} («${p.manual.pagina}») no es una página`);
    }
  }
  for (const m of (M && M.manuales) || []) if (!H[m.hecho] || !H[m.hecho].fuente) fail(`${donde}: el manual ${m.id} usa el hecho «${m.hecho}», que no existe o no tiene fuente`);
  if (!M || !A || !tm) {
    if (M && A && enMano) fail(`simuladores.${sim.id}.mano no existe (${donde} trae «mano»)`);
    return { antes: '', aviso: M && A && S ? avisoTx() : null };
  }
  if (!S) fail('textos sitio.mano no existe');

  // ---------------- la revisión
  if (!Number.isInteger(M.personas) || M.personas < 1) fail(`${donde}: mano.personas tiene que ser un entero de 1 o más`);
  if (!DIFICULTADES.includes(M.dificultad)) fail(`${donde}: mano.dificultad «${M.dificultad}»; puede ser ${DIFICULTADES.join(', ')}`);
  const ht = H[M.tiempo];
  if (!ht) fail(`${donde}: mano.tiempo usa el hecho «${M.tiempo}», que no existe`);
  // todo número sale de un hecho con fuente o lleva la etiqueta «estimado» (y su nota en los dos idiomas)
  if (!ht.fuente && ht.estimado !== true) fail(`${donde}: el tiempo («${M.tiempo}») no tiene fuente: márcalo «estimado»: true`);
  if (ht.estimado && !tm.tiempo_nota) fail(`simuladores.${sim.id}.mano.tiempo_nota no existe: un tiempo estimado dice cómo se estimó`);
  for (const k of ['intro', 'dificultad', 'personas']) if (!tm[k]) fail(`simuladores.${sim.id}.mano.${k} no existe`);
  const pasoDe = Object.fromEntries(A.pasos.map((p) => [p.id, p]));
  const revisarLista = (lista, clave, campos) => {
    const vistos = new Set();
    for (const x of lista || []) {
      if (!x.id || vistos.has(x.id)) fail(`${donde}: mano.${clave}: id vacío o repetido («${x.id}»)`);
      vistos.add(x.id);
      const tx = (tm[clave] || {})[x.id];
      for (const c of campos) if (!tx || !tx[c]) fail(`simuladores.${sim.id}.mano.${clave}.${x.id}.${c} no existe`);
      // todo dato real lleva su fuente: al menos un hecho, y cada hecho existe y tiene fuente (o es un estimado)
      if (!(x.hechos || []).length) fail(`${donde}: mano.${clave}.${x.id} no tiene hechos (todo dato real lleva su fuente)`);
      for (const h of x.hechos) {
        if (!H[h]) fail(`${donde}: mano.${clave}.${x.id} usa el hecho «${h}», que no existe`);
        if (!H[h].fuente && H[h].estimado !== true) fail(`${donde}: mano.${clave}.${x.id} usa el hecho «${h}», que no tiene fuente ni es estimado`);
      }
      for (const p of x.pasos || []) if (!pasoDe[p]) fail(`${donde}: la herramienta ${x.id} se usa en el paso «${p}», que no existe en armado.pasos`);
    }
    for (const k of Object.keys(tm[clave] || {})) if (!vistos.has(k)) fail(`simuladores.${sim.id}.mano.${clave}.${k} no es de ${donde}`);
  };
  revisarLista(M.herramientas, 'herramientas', ['nombre', 'que']);
  revisarLista(M.cuidados, 'cuidados', ['titulo', 'que']);
  if (!(M.herramientas || []).length || !(M.cuidados || []).length) fail(`${donde}: mano necesita herramientas y cuidados`);

  // ---------------- el HTML: datos arriba, herramientas, cuidados y el manual que manda (sin JavaScript)
  const valor = (h) => (h.unidad ? `${tr(h, 'valor')} ${tr(h, 'unidad')}` : String(tr(h, 'valor')));
  const titulo = (id) => inline(t.armado.pasos[id].titulo);
  const personas = (M.personas === 1 ? S.persona : S.personas_n).replace('%n', String(M.personas));
  const estimado = ht.estimado ? ` <span class="chip chip--estimado">${esc(S.estimado)}</span>` : '';
  const datos = `<dl class="antes__datos">
  <div><dt>${esc(S.tiempo)}</dt><dd><b>${esc(valor(ht))}</b>${estimado}${ht.estimado ? `<small>${inline(tm.tiempo_nota)}</small>` : ''}${enlaces(fuenteDe([M.tiempo]))}</dd></div>
  <div><dt>${esc(S.dificultad)}</dt><dd><b>${esc(S.dificultades[M.dificultad])}</b><small>${inline(tm.dificultad)}</small></dd></div>
  <div><dt>${esc(S.personas)}</dt><dd><b>${esc(personas)}</b><small>${inline(tm.personas)}</small></dd></div>
</dl>`;
  const herramientas = `<ul class="antes__lista">${M.herramientas.map((x) => {
    const tx = tm.herramientas[x.id];
    const pasos = (x.pasos || []).length ? `<span class="antes__pasos">${esc(S.en_pasos)} ${x.pasos.map(titulo).join(' · ')}</span>` : '';
    return `<li><b>${inline(tx.nombre)}.</b> ${inline(tx.que)}${pasos}${enlaces(fuenteDe(x.hechos))}</li>`;
  }).join('')}</ul>`;
  const cuidados = `<ul class="antes__lista">${M.cuidados.map((x) => {
    const tx = tm.cuidados[x.id];
    return `<li><b>${inline(tx.titulo)}.</b> ${inline(tx.que)}${enlaces(fuenteDe(x.hechos))}</li>`;
  }).join('')}</ul>`;
  const lista = (M.manuales || []).map((m) => `<li><a href="${esc(H[m.hecho].fuente)}" rel="noopener" target="_blank">${esc(tr(H[m.hecho], 'valor'))}</a></li>`).join('');
  const antes = `<section class="seccion antes" id="antes-de-empezar" aria-labelledby="ae-t">
  <h2 id="ae-t">${esc(S.titulo)}</h2>
  <p>${inline(tm.intro)}</p>
  ${datos}
  <h3>${esc(S.herramientas)}</h3>
  ${herramientas}
  <h3>${esc(S.cuidados)}</h3>
  ${cuidados}
  <div class="antes__manda"><p><b>${esc(S.manda_t)}</b> ${inline(S.manda)}</p>${lista ? `<ul>${lista}</ul>` : ''}</div>
</section>`;
  return { antes, aviso: avisoTx() };

  // los textos de avisoPaso, ya en HTML (los usan equipo.js y la lista sin JavaScript)
  function avisoTx() {
    return {
      quien: Object.fromEntries(Object.entries(S.quien).map(([k, x]) => [k, { titulo: inline(x.titulo), texto: inline(x.texto) }])),
      manual: esc(S.manual), pagina: esc(S.pagina), antes: tm ? inline(S.ir_antes) : null,
      manuales: Object.fromEntries(Object.values(manuales).map((m) => [m.id, { nombre: esc(tr(H[m.hecho], 'valor')), url: esc(H[m.hecho].fuente) }])),
    };
  }
}
