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
//   Cada paso de «armado.pasos» puede traer «quien» (site/armado.js → QUIENES) y «manual» ({ doc, pagina, hecho }),
//   o «sin_manual: true» cuando no hay un manual del fabricante a la vista (fase 5).
//   «pagina» es la página, la sección o el artículo de una norma («Art. 240-15(b)», fase 7).
//   Los textos: simuladores.<id>.mano (intro, por qué esa dificultad y esas personas, la nota del tiempo estimado,
//   herramientas.<id> { nombre, que } y cuidados.<id> { titulo, que }) y los rótulos comunes en sitio.mano.
//
// manoDe revisa todo eso (falla el build con fail) y devuelve:
//   antes  el HTML de «Antes de empezar» (se lee sin JavaScript), o '' si el simulador no lo tiene;
//   aviso  los textos de avisoPaso (site/armado.js) ya en HTML, o null.
import { QUIENES, avisoPaso } from '../site/armado.js';

export const DIFICULTADES = ['baja', 'media', 'alta'];
export { avisoPaso };
// el punto tras un título, salvo si ya termina en ?, ! o . («¿Cuáles GPUs?», fase 9)
export const punto = (h) => (/[?!.]$/.test(String(h).replace(/<[^>]*>/g, '').trim()) ? h : `${h}.`);

// Fase 2: lo eléctrico no se enseña a instalar (plan, decisión 6). Un paso con «quien»: «electricista» dice qué
// pedirle, nunca cómo se hace: su título, su texto y su «ojo» no pueden traer verbos de instalación (en los dos idiomas).
export const VETADAS = /\b(pela|pelar|pelas|empalm\w*|aprieta|apretar|atornill\w*|desforr\w*|ponch\w*|cablea|cablear|instálal\w*|instala el|instalar el|conecta el cable|conectar el cable|pasa el cable|pasar el cable|jala el cable|strip\w*|splic\w*|tighten\w*|screw\w*|wire (?:the|it)|(?:pull|run) the (?:cable|wire)|connect the wire|torque)\b/i;
export function vetadaEn(tx) {
  for (const k of ['titulo', 'que', 'ojo', 'sim']) { const m = tx && typeof tx[k] === 'string' && tx[k].match(VETADAS); if (m) return `${k}: «${m[0]}»`; }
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
      if (p.manual.pagina !== undefined && !/^[\w.,–-][\w .,()–-]*$/.test(String(p.manual.pagina))) fail(`${donde}: la página del manual del paso ${p.id} («${p.manual.pagina}») no es una página`);
    }
    if (p.sin_manual !== undefined && (p.sin_manual !== true || p.manual !== undefined)) fail(`${donde}: el paso ${p.id} trae «sin_manual»: va solo y vale true (o el paso cita su manual)`);
    if (p.sin_manual && !(S && S.sin_manual)) fail('textos sitio.mano.sin_manual no existe');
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
    return `<li><b>${punto(inline(tx.nombre))}</b> ${inline(tx.que)}${pasos}${enlaces(fuenteDe(x.hechos))}</li>`;
  }).join('')}</ul>`;
  const cuidados = `<ul class="antes__lista">${M.cuidados.map((x) => {
    const tx = tm.cuidados[x.id];
    return `<li><b>${punto(inline(tx.titulo))}</b> ${inline(tx.que)}${enlaces(fuenteDe(x.hechos))}</li>`;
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
      manual: esc(S.manual), pagina: esc(S.pagina), secciones: Object.fromEntries(Object.entries(S.secciones || {}).map(([k, v]) => [k, esc(v)])), sin_manual: S.sin_manual ? inline(S.sin_manual) : null, antes: tm ? inline(S.ir_antes) : null,
      manuales: Object.fromEntries(Object.values(manuales).map((m) => [m.id, { nombre: esc(tr(H[m.hecho], 'valor')), url: esc(H[m.hecho].fuente) }])),
    };
  }
}

// ================================================================ fase 3: la lista de piezas
// content/compras/piezas.json (docs/plan-afiliados.md §4): una fila por cosa que se compra en «Ármalo a mano»
//   { id, equipo, pieza | cable, tipo: modelo | especificacion, cuantas, modelo?, hechos?, opciones?, regla?, busca?,
//     link, revisado }
// El nombre sale de la pieza o del cable (simuladores.<id>.piezas|cables) y el modelo, del hecho «modelo» o del «real»
// de la pieza o del cable. «para» y los nombres de las opciones: simuladores.<id>.compras.filas.<fila>; los rótulos,
// sitio.compras. Las reglas de afiliados (plan, decisión 4), que el build hace cumplir:
//   - la fila sale aunque no tenga link; el botón «Búscala en Mercado Libre» sale solo con link, y nunca en inglés;
//   - lo de centro de datos (regla «integrador», o un modelo de centro de datos) nunca lleva link;
//   - ningún precio; la línea de la comisión solo si la lista tiene al menos un link (y nunca en inglés).
export const TIPOS = ['modelo', 'especificacion'];
export const REGLAS = ['integrador', 'electricista'];
// los links de Mercado Libre (el generador de links del programa da mercadolibre.com/sec/… o meli.la/…)
export const LINK_ML = /^https:\/\/(?:www\.)?(?:mercadolibre\.com\.mx|mercadolibre\.com|meli\.la)\/\S+$/;
// lo que nunca se compra suelto aunque nadie le haya puesto «integrador» (plan-afiliados §1, regla 4)
export const CENTRO_DE_DATOS = /\b(DGX|HGX|InfiniBand|Server Edition|SuperChassis|SC747|NVIDIA T4|NVIDIA L4)\b/i;
// un precio, en cualquier idioma
export const PRECIO = /(?:US\$|MX\$|\$)\s?\d|\b\d[\d,.]*\s?(?:MXN|USD|pesos|dólares|dollars)\b|\bprecio de\b/i;

// revisa una fila contra su equipo y sus textos; falla con fail. «H» son los hechos del simulador.
export function revisarFila(r, { eq, H, tc, donde = 'content/compras/piezas.json', fail }) {
  const yo = `${donde}: ${r.equipo}/${r.id}`;
  if (!r.id || !r.equipo) fail(`${donde}: una fila sin id o sin equipo`);
  if (!!r.pieza === !!r.cable) fail(`${yo}: lleva «pieza» o «cable» (uno de los dos)`);
  const de = r.pieza ? eq.piezas.find((p) => p.id === r.pieza) : eq.cables.find((c) => c.id === r.cable);
  if (!de) fail(`${yo}: ${r.pieza ? 'la pieza' : 'el cable'} «${r.pieza || r.cable}» no es de ${r.equipo}.json`);
  if (!TIPOS.includes(r.tipo)) fail(`${yo}: tipo «${r.tipo}»; puede ser ${TIPOS.join(' o ')}`);
  if (!Number.isInteger(r.cuantas) || r.cuantas < 1) fail(`${yo}: «cuantas» tiene que ser un entero de 1 o más`);
  if (r.regla !== undefined && !REGLAS.includes(r.regla)) fail(`${yo}: regla «${r.regla}»; puede ser ${REGLAS.join(' o ')}`);
  if (!/^\d{4}-\d{2}-\d{2}$/.test(String(r.revisado || ''))) fail(`${yo}: «revisado» tiene que ser AAAA-MM-DD`);
  for (const h of [...(r.modelo ? [r.modelo] : []), ...(r.hechos || [])]) if (!H[h]) fail(`${yo}: usa el hecho «${h}», que no existe`);
  if (r.modelo && !H[r.modelo].fuente) fail(`${yo}: el modelo («${r.modelo}») no tiene fuente`);
  if (!r.modelo && !de.real && !r.regla) fail(`${yo}: no tiene «modelo» ni la ${r.pieza ? 'pieza' : 'cable'} su «real»: ¿qué se compra?`);
  const tf = tc && tc.filas && tc.filas[r.id];
  if (!tf || !tf.para) fail(`${yo}: falta su texto «para» (simuladores.<id>.compras.filas.${r.id})`);
  const ops = r.opciones || [];
  const vistas = new Set();
  for (const o of ops) {
    if (!o.id || vistas.has(o.id)) fail(`${yo}: una opción sin id o repetida («${o.id}»)`);
    vistas.add(o.id);
    if (o.regla !== undefined && !REGLAS.includes(o.regla)) fail(`${yo}/${o.id}: regla «${o.regla}»`);
    for (const h of o.hechos || []) if (!H[h]) fail(`${yo}/${o.id}: usa el hecho «${h}», que no existe`);
    if (!(tf.opciones || {})[o.id]) fail(`${yo}: falta el nombre de la opción «${o.id}» (simuladores.<id>.compras.filas.${r.id}.opciones)`);
  }
  for (const k of Object.keys((tf && tf.opciones) || {})) if (!vistas.has(k)) fail(`${yo}: el texto de la opción «${k}» sobra`);
  // los links: del programa, y nunca en lo que se cotiza con un integrador ni en lo de centro de datos
  const conValores = (x) => String(x).replace(/\{([a-z0-9_]+)\}/g, (m, k) => (H[k] ? String(H[k].valor) : m));
  const nombreDe = (o) => conValores([r.modelo && H[r.modelo].valor, de.real, o && (tf.opciones || {})[o.id], ...(o ? o.hechos || [] : r.hechos || []).map((h) => H[h].valor)].filter(Boolean).join(' '));
  for (const [x, o] of [[r, null], ...ops.map((o) => [o, o])]) {
    if (x.link === undefined) fail(`${yo}${o ? `/${o.id}` : ''}: falta «link» (vacío mientras no haya)`);
    if (!x.link) continue;
    if (!LINK_ML.test(x.link)) fail(`${yo}${o ? `/${o.id}` : ''}: el link no es de Mercado Libre: «${x.link}»`);
    if ((o ? o.regla || r.regla : r.regla) === 'integrador') fail(`${yo}${o ? `/${o.id}` : ''}: se cotiza con un integrador y trae link: lo de centro de datos no lleva link de compra`);
    if (CENTRO_DE_DATOS.test(nombreDe(o))) fail(`${yo}${o ? `/${o.id}` : ''}: «${nombreDe(o).match(CENTRO_DE_DATOS)[0]}» es de centro de datos y trae link: márcalo «integrador» y quítale el link`);
    if (ops.length && !o) fail(`${yo}: con opciones, el link va en cada opción, no en la fila`);
  }
  return de;
}

// la sección «Lo que necesitas para armarla» de un simulador: HTML horneado (se lee sin JavaScript y sin conexión)
export function comprasDe({ sim, eq, filas, t, Ts, H, inline, esc, tr, enlaces, fuenteDe, lang, fail }) {
  const S = Ts.compras, tc = t.compras, propias = filas.filter((r) => r.equipo === sim.equipo);
  if (!propias.length) { if (tc) fail(`simuladores.${sim.id}.compras sobra: ${sim.equipo} no tiene filas en content/compras/piezas.json`); return ''; }
  if (!S) fail('textos sitio.compras no existe');
  if (!tc || !tc.intro) fail(`simuladores.${sim.id}.compras.intro no existe`);
  for (const k of Object.keys(tc.filas || {})) if (!propias.some((r) => r.id === k)) fail(`simuladores.${sim.id}.compras.filas.${k} no es una fila de ${sim.equipo}`);
  const ids = new Set();
  for (const r of propias) { if (ids.has(r.id)) fail(`content/compras/piezas.json: ${r.equipo}/${r.id} repetida`); ids.add(r.id); }
  const conLink = (x) => lang === 'es' && !!x.link;   // en inglés, nunca (plan-afiliados §5)
  const boton = (x) => (conLink(x) ? ` <a class="btn btn--chico compras__ir" href="${esc(x.link)}" rel="sponsored noopener" target="_blank">${esc(S.boton)} <span aria-hidden="true">↗</span></a>` : '');
  const regla = (k) => (k ? `<p class="compras__regla compras__regla--${k}">${inline(S.regla[k])}</p>` : '');
  let links = 0;
  const lis = propias.map((r) => {
    const de = revisarFila(r, { eq, H, tc, donde: 'content/compras/piezas.json', fail });
    const tf = tc.filas[r.id];
    // (el nombre: el de la pieza o el cable, o el de la fila cuando son varias o dos filas comparten pieza: «Las PDU»)
    const nombre = inline(tf.nombre || (r.pieza ? t.piezas[r.pieza].nombre : t.cables[r.cable].nombre));
    const ops = r.opciones || [];
    // (con opciones, el «real» de la pieza es una de ellas: no se repite arriba)
    const modelo = r.modelo ? esc(tr(H[r.modelo], 'valor')) : de.real && !ops.length ? inline(tr(de, 'real')) : '';
    links += [r, ...ops].filter(conLink).length;
    const opciones = ops.length ? `<p class="compras__l">${esc(S.opciones)}</p><ul class="compras__ops">${ops.map((o) => `<li><span>${inline(tf.opciones[o.id])}</span>${o.regla && o.regla !== r.regla ? regla(o.regla) : ''}${boton(o)}</li>`).join('')}</ul>` : '';
    const fuentes = fuenteDe([...new Set([...(r.modelo ? [r.modelo] : []), ...(r.hechos || []), ...ops.flatMap((o) => o.hechos || [])])]);
    return `<li class="compras__fila" id="compra-${esc(r.id)}">
  <p class="compras__t"><b>${nombre}</b>${r.cuantas > 1 ? ` <span class="compras__n">× ${r.cuantas}</span>` : ''} <span class="chip compras__tipo compras__tipo--${r.tipo}">${esc(S[r.tipo])}</span></p>
  ${modelo ? `<p class="compras__m">${modelo}</p>` : ''}
  <p class="compras__para">${inline(tf.para)}</p>${opciones}${regla(r.regla)}${ops.length ? '' : boton(r)}${enlaces(fuentes)}
</li>`;
  }).join('');
  const html = `<section class="seccion compras" id="lo-que-necesitas" aria-labelledby="lq-t">
  <h2 id="lq-t">${esc(S.titulo)}</h2>
  <p>${inline(tc.intro)}</p>
  <p class="compras__intro">${inline(S.intro)}</p>
  <details class="tarjeta plegable compras__plegable"><summary>${esc(S.ver.replace('%n', String(propias.length)))}</summary>
  <ul class="compras__lista">${lis}</ul>
  ${links ? `<p class="compras__comision">${inline(S.comision)}</p>` : ''}
  </details>
</section>`;
  // ningún precio en la lista (las cifras de la app viven en sus hechos, con fecha y fuente; plan-afiliados §1, regla 3)
  const precio = html.replace(/<[^>]+>/g, ' ').match(PRECIO);
  if (precio) fail(`/simuladores/${sim.id}/: la lista de compra trae un precio: «${precio[0]}»`);
  if (lang !== 'es' && /rel="sponsored/.test(html)) fail(`/simuladores/${sim.id}/ (${lang}): un link de compra en inglés`);
  return html;
}

// content/compras/pendientes.md: lo que el dueño tiene que buscar en Mercado Libre cuando tenga su alta
export function pendientesMd({ filas, simDe, titulos, H, equipos }) {
  const L = ['# Pendientes: los links de Mercado Libre', '', 'Lo genera `node tools/build.mjs` desde `content/compras/piezas.json`: no lo edites a mano. Cada casilla es una fila (u opción) sin link que sí puede llevarlo; lo que se cotiza con un integrador y lo que no se compra en una tienda (los circuitos que pone la persona calificada) no están. Genera el link en el programa de afiliados de Mercado Libre y pégalo en el campo `link` de esa fila de `piezas.json` (docs/plan-afiliados.md §6, punto 5). Sin precios.', ''];
  let n = 0;
  for (const [equipo, sim] of Object.entries(simDe)) {
    const propias = filas.filter((r) => r.equipo === equipo);
    if (!propias.length) continue;
    L.push(`## ${titulos[sim]} (\`${equipo}\`)`, '');
    for (const r of propias) {
      const eq = equipos[equipo], de = r.pieza ? eq.piezas.find((p) => p.id === r.pieza) : eq.cables.find((c) => c.id === r.cable);
      const modelo = r.modelo ? H[equipo][r.modelo].valor : (de.real || '').replace(/\{([a-z0-9_]+)\}/g, (m, k) => (H[equipo][k] ? H[equipo][k].valor : m));
      const tipo = r.tipo === 'modelo' ? 'modelo exacto' : 'especificación';
      const items = r.opciones ? r.opciones.map((o) => [`${r.id}/${o.id}`, o]) : [[r.id, r]];
      for (const [id, x] of items) {
        if ((x.regla || r.regla) === 'integrador' || x.link || !(x.busca || r.busca)) continue;   // (sin «busca» no es algo que se compre en una tienda: los circuitos, el cable de la pared)
        n++;
        L.push(`- [ ] \`${id}\` × ${r.cuantas} — ${modelo || '(ver el texto de la fila)'} — busca: «${x.busca || r.busca || modelo}» (${tipo})${(x.regla || r.regla) === 'electricista' ? ' · lo instala una persona calificada' : ''}`);
      }
    }
    L.push('');
  }
  L.splice(4, 0, `**${n} por buscar.**`, '');
  return L.join('\n');
}

// ================================================================ fase 4: la hoja para imprimir
// /simuladores/<id>/hoja/ (y /en/…): «Antes de empezar», la lista de piezas con casillas y los pasos numerados con su
// casilla, en el orden real, y al final las fuentes y la fecha de revisión. Hecha en el build, sin JavaScript (el botón
// «Imprimir la hoja» lo prende site/tema.js; sin él, Ctrl + P). Los pasos son los del camino bueno, los mismos que lista
// la página sin JavaScript (pasosHoja). Si algún paso es de una persona calificada («quien»: «electricista»), la hoja
// se parte en dos: «Para tu electricista» (qué pedirle, con el artículo de la NOM-001-SEDE-2012) y «Lo que haces tú».
// Textos: sitio.hoja (es.json y en.json). Reglas de impresión: site/arma.css (.hoja, @page hoja).

// los pasos del camino bueno: si un paso depende de otro («si»), ese otro con su primera opción (u «ok» si no tiene)
export function pasosHoja(A) {
  const bueno = (p) => { if (!p.si) return true; const d = A.pasos.find((q) => q.id === p.si.paso); return !!d && [].concat(p.si.valor).includes(d.opciones ? d.opciones[0] : 'ok') && bueno(d); };
  return A.pasos.filter(bueno);
}
// el artículo de la NOM-001-SEDE-2012 en el «dato» de un hecho del DOF: «Conductores chicos (artículo 240-4(d))» → 240-4(d)
export function articuloDe(h) {
  if (!h || !/dof\.gob\.mx/.test(h.fuente || '')) return null;
  const m = String(h.dato || '').match(/art[íi]culo\s+(\d{3}(?:-\d+)?(?:\([a-z0-9]+\))*)|\b(\d{3}-\d+(?:\([a-z0-9]+\))*)/i);
  return m ? m[1] || m[2] : null;
}
const FECHA = /\d{4}-\d{2}-\d{2}/g;
const ultima = (...xs) => xs.flatMap((x) => String(x || '').match(FECHA) || []).sort().pop() || null;

// el botón de la página del simulador: lleva a la hoja (un enlace de verdad: sirve sin JavaScript)
export function hojaIr({ sim, A, S, inline, esc }) {
  const partida = A.pasos.some((p) => p.quien === 'electricista');
  return `<section class="seccion hoja-ir" id="hoja-para-imprimir" aria-labelledby="hi-t">
  <h2 id="hi-t">${esc(S.ir_titulo)}</h2>
  <p>${inline(S.ir_texto)}${partida ? ` ${inline(S.ir_electricista)}` : ''}</p>
  <p><a class="btn btn--primario" href="/simuladores/${esc(sim.id)}/hoja/">${esc(S.boton)} <span aria-hidden="true">→</span></a></p>
</section>`;
}

export function hojaDe({ sim, eq, A, t, Ts, H, inline, esc, tr, filas, lang, aviso, fail }) {
  const S = Ts.hoja, SM = Ts.mano, SC = Ts.compras, M = eq.mano, tm = t.mano, tA = t.armado;
  if (!S) fail('textos sitio.hoja no existe');
  if (!M || !tm) fail(`${sim.id}: la hoja necesita «Antes de empezar» (mano)`);
  for (const k of ['eyebrow', 'volver', 'titulo', 'bajada', 'boton', 'sin_boton', 'pasos', 'pasos_intro', 'electricista_t', 'electricista', 'tuyo_t', 'tuyo', 'norma', 'ojo', 'tengo', 'hecho', 'fuentes', 'fuentes_intro', 'revision', 'rev_pasos', 'rev_antes', 'rev_lista', 'version', 'se_usa', 'en_linea', 'ir_titulo', 'ir_texto', 'ir_electricista']) if (!S[k]) fail(`textos sitio.hoja.${k} no existe (${lang})`);
  const pasos = pasosHoja(A);
  const num = Object.fromEntries(pasos.map((p, i) => [p.id, i + 1]));
  // las fuentes, numeradas por orden de aparición; cada cosa dice las suyas entre corchetes
  const urls = [];
  const refs = (ids) => {
    const ns = [...new Set(ids.flatMap((id) => (H[id] && H[id].fuente ? [H[id].fuente] : [])))].map((u) => { if (!urls.includes(u)) urls.push(u); return urls.indexOf(u) + 1; });
    return ns.length ? ` <span class="hoja__f">[${ns.join(', ')}]</span>` : '';
  };
  const plano = (s) => String(s).replace(/<[^>]+>/g, '').replace(/&quot;/g, '"').replace(/&amp;/g, '&').replace(/&lt;/g, '<').replace(/&gt;/g, '>');
  const caja = (que) => `<input type="checkbox" class="hoja__caja" aria-label="${esc(que)}">`;
  const valor = (h) => (h.unidad ? `${tr(h, 'valor')} ${tr(h, 'unidad')}` : String(tr(h, 'valor')));
  const fecha = (d) => new Intl.DateTimeFormat(lang === 'es' ? 'es-MX' : 'en-US', { dateStyle: 'long', timeZone: 'UTC' }).format(new Date(`${d}T00:00:00Z`));

  // ---------------- «Antes de empezar», en corto
  const ht = H[M.tiempo];
  const personas = (M.personas === 1 ? SM.persona : SM.personas_n).replace('%n', String(M.personas));
  const datos = `<dl class="hoja__datos">
  <div><dt>${esc(SM.tiempo)}</dt><dd><b>${esc(valor(ht))}</b>${ht.estimado ? ` <span class="chip chip--estimado">${esc(SM.estimado)}</span>` : ''}${refs([M.tiempo])}</dd></div>
  <div><dt>${esc(SM.dificultad)}</dt><dd><b>${esc(SM.dificultades[M.dificultad])}</b></dd></div>
  <div><dt>${esc(SM.personas)}</dt><dd><b>${esc(personas)}</b></dd></div>
</dl>${ht.estimado ? `<p class="hoja__nota">${inline(tm.tiempo_nota)}</p>` : ''}`;
  const herramientas = `<ul class="hoja__lista">${M.herramientas.map((x) => {
    const tx = tm.herramientas[x.id];
    const ns = (x.pasos || []).filter((p) => num[p]).map((p) => num[p]);
    return `<li class="hoja__item">${caja(S.tengo.replace('%s', plano(inline(tx.nombre))))}<div><b>${punto(inline(tx.nombre))}</b> ${inline(tx.que)}${ns.length ? ` <span class="hoja__usa">${esc((ns.length === 1 && S.se_usa_uno ? S.se_usa_uno : S.se_usa).replace('%n', ns.join(', ')))}</span>` : ''}${refs(x.hechos)}</div></li>`;
  }).join('')}</ul>`;
  const cuidados = `<ul class="hoja__puntos">${M.cuidados.map((x) => { const tx = tm.cuidados[x.id]; return `<li><b>${punto(inline(tx.titulo))}</b> ${inline(tx.que)}${refs(x.hechos)}</li>`; }).join('')}</ul>`;
  const manuales = (M.manuales || []).map((m) => `<li>${esc(tr(H[m.hecho], 'valor'))}: <a href="${esc(H[m.hecho].fuente)}" rel="noopener">${esc(H[m.hecho].fuente)}</a></li>`).join('');
  const antes = `<section class="seccion hoja__sec" aria-labelledby="ha-t">
  <h2 id="ha-t">${esc(SM.titulo)}</h2>
  ${datos}
  <h3>${esc(SM.herramientas)}</h3>
  ${herramientas}
  <h3>${esc(SM.cuidados)}</h3>
  ${cuidados}
  <div class="hoja__manda"><p><b>${esc(SM.manda_t)}</b> ${inline(SM.manda)}</p>${manuales ? `<ul>${manuales}</ul>` : ''}</div>
</section>`;

  // ---------------- la lista de piezas, con casillas (sin botones de compra: en papel no sirven)
  const tc = t.compras, propias = filas.filter((r) => r.equipo === sim.equipo);
  const compras = !propias.length ? '' : `<section class="seccion hoja__sec" aria-labelledby="hc-t">
  <h2 id="hc-t">${esc(SC.titulo)}</h2>
  <ul class="hoja__lista">${propias.map((r) => {
    const de = r.pieza ? eq.piezas.find((p) => p.id === r.pieza) : eq.cables.find((c) => c.id === r.cable);
    const tf = tc.filas[r.id], ops = r.opciones || [];
    const nombre = inline(tf.nombre || (r.pieza ? t.piezas[r.pieza].nombre : t.cables[r.cable].nombre));
    const modelo = r.modelo ? esc(tr(H[r.modelo], 'valor')) : de.real && !ops.length ? inline(tr(de, 'real')) : '';
    const opciones = ops.length ? ` <span class="hoja__ops">${esc(SC.opciones)} ${ops.map((o) => inline(tf.opciones[o.id])).join(' · ')}</span>` : '';
    const regla = r.regla ? ` <span class="hoja__regla">${inline(SC.regla[r.regla])}</span>` : '';
    return `<li class="hoja__item" data-fila="${esc(r.id)}">${caja(S.tengo.replace('%s', plano(nombre)))}<div><b>${nombre}</b>${r.cuantas > 1 ? ` × ${r.cuantas}` : ''} <span class="chip compras__tipo compras__tipo--${r.tipo}">${esc(SC[r.tipo])}</span>${modelo ? `<br><span class="hoja__m">${modelo}</span>` : ''}<br>${inline(tf.para)}${refs([...(r.modelo ? [r.modelo] : []), ...(r.hechos || []), ...ops.flatMap((o) => o.hechos || [])])}${opciones}${regla}</div></li>`;
  }).join('')}</ul>
</section>`;

  // ---------------- los pasos, numerados, con su casilla; los de la persona calificada, aparte
  const paso = (p, enElectricista) => {
    const tx = tA.pasos[p.id];
    let extra = '';
    if (tx.ojo) extra += `<p class="hoja__ojo"><b>${esc(S.ojo)}</b> ${inline(tx.ojo)}</p>`;
    if (enElectricista) {
      const arts = [...new Set((p.hechos || []).map((h) => articuloDe(H[h])).filter(Boolean))];
      if (!arts.length) fail(`${eq.id || sim.equipo}.json: el paso ${p.id} es de electricista y ninguno de sus hechos cita un artículo de la NOM-001-SEDE-2012 (la hoja lo imprime)`);
      extra += `<p class="hoja__norma">${esc(S.norma.replace('%a', arts.join(', ')))}</p>`;
      extra += avisoPaso({ ...p, quien: undefined }, aviso);   // (el aviso de quién lo hace ya es el título de la parte)
    } else extra += avisoPaso(p, aviso);
    return `<li class="hoja__item hoja__paso" data-paso="${esc(p.id)}">${caja(S.hecho.replace('%n', String(num[p.id])).replace('%s', plano(inline(tx.titulo))))}<div><p class="hoja__paso-t"><span class="hoja__n">${num[p.id]}.</span> <b>${inline(tx.titulo)}</b></p><p>${inline(tx.que)}${refs(p.hechos || [])}</p>${extra}</div></li>`;
  };
  const lista = (ps, el) => `<ol class="hoja__lista hoja__pasos">${ps.map((p) => paso(p, el)).join('')}</ol>`;
  const deElectricista = pasos.filter((p) => p.quien === 'electricista');
  const pasosHtml = deElectricista.length
    ? `<h3 class="hoja__parte hoja__parte--electricista">${esc(S.electricista_t)}</h3>
  <p>${inline(S.electricista)}</p>
  ${lista(deElectricista, true)}
  <h3 class="hoja__parte hoja__parte--tuyo">${esc(S.tuyo_t)}</h3>
  <p>${inline(S.tuyo)}</p>
  ${lista(pasos.filter((p) => p.quien !== 'electricista'), false)}`
    : lista(pasos, false);
  const pasosSec = `<section class="seccion hoja__sec${deElectricista.length ? ' hoja__sec--partida' : ''}" aria-labelledby="hp-t">
  <h2 id="hp-t">${esc(S.pasos)}</h2>
  <p>${inline(S.pasos_intro)}</p>
  ${pasosHtml}
</section>`;

  // ---------------- al final: las fuentes y la fecha de revisión
  const fPasos = ultima(eq.revisado, A.revisado, eq.armado_revisado), fAntes = ultima(M.nota, ...[M.tiempo, ...M.herramientas.flatMap((x) => x.hechos), ...M.cuidados.flatMap((x) => x.hechos)].map((id) => H[id] && H[id].revisado));
  const fLista = ultima(...propias.map((r) => r.revisado));
  if (!fPasos) fail(`${sim.equipo}.json: sin fecha de revisión (revisado) para la hoja`);
  const fin = `<section class="seccion hoja__sec hoja__fin" aria-labelledby="hf-t">
  <h2 id="hf-t">${esc(S.fuentes)}</h2>
  <p>${inline(S.fuentes_intro)}</p>
  <ol class="hoja__fuentes">${urls.map((u) => `<li><a href="${esc(u)}" rel="noopener">${esc(u)}</a></li>`).join('')}</ol>
  <h3>${esc(S.revision)}</h3>
  <ul class="hoja__puntos hoja__rev">
    <li>${esc(S.rev_pasos.replace('%f', fecha(fPasos)))}</li>
    ${fAntes ? `<li>${esc(S.rev_antes.replace('%f', fecha(fAntes)))}</li>` : ''}
    ${fLista ? `<li>${esc(S.rev_lista.replace('%f', fecha(fLista)))}</li>` : ''}
    <li>${inline(S.version.replace('%b', '__BUILD__'))}</li>
  </ul>
</section>`;

  const html = `<article class="hoja" data-hoja="${esc(sim.id)}">
<header class="hoja__cab">
  <p class="eyebrow hoja__volver"><a href="/simuladores/${esc(sim.id)}/">← ${esc(S.volver)}</a> · ${esc(S.eyebrow)}</p>
  <h1>${esc(S.titulo.replace('%s', t.titulo))}</h1>
  <p class="bajada">${inline(S.bajada)}</p>
  <p class="hoja__url">${esc(S.en_linea)} <span>${esc(String(Ts.url).replace(/^https?:\/\//, ''))}${lang === 'es' ? '' : `/${lang}`}/simuladores/${esc(sim.id)}/hoja/</span></p>
  <div class="hoja__barra"><button type="button" class="btn btn--primario" data-imprimir hidden>${esc(S.boton)}</button><p class="nota">${inline(S.sin_boton)}</p></div>
</header>
${antes}
${compras}
${pasosSec}
${fin}
</article>`;
  if (pasos.length !== (html.match(/class="hoja__item hoja__paso"/g) || []).length) fail(`/simuladores/${sim.id}/hoja/: la hoja no trae todos los pasos`);
  return html;
}
