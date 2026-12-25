#!/usr/bin/env node
// El build de «Arma tu servidor»: páginas estáticas en dist/ que se ven completas sin JavaScript y abren sin conexión.
//   node tools/build.mjs
// Por cada simulador: los textos (content/textos/es.json) con sus {marcadores} llenos con las cifras del motor (la capa
// estática evalúa las calculadoras de IA Privada), el SVG del estado inicial del flujo (dibujado por vendor/ronda/
// diagram.js en Node con un DOM mínimo), las cuentas, la tabla de la tanda del p95 y los datos que app.js anima.
// Falla si un marcador no existe, si un término del glosario no existe o si un número no sale de los datos.
import { cargarProyectos, paginaProyecto, indiceProyectos, tarjetasProyectos } from './proyectos.mjs';
import { paginaCableado } from './cableado.mjs';   // el plano eléctrico de cada proyecto
import { construirVision } from './vision.mjs';   // /vision/: programar los proyectos desde cero
import { writeFileSync, mkdirSync, copyFileSync, rmSync, readdirSync, existsSync, readFileSync } from 'node:fs';
import { join } from 'node:path';
import { createHash } from 'node:crypto';
import { ROOT, leer, json, cargar, numeroDe, numeroRef, idsDe, datosCorrer, datosEnchufar, datosServir, datosCuarto, datosCaja, datosTaller, datosEscala, datosFila, datosCaminos, hechosDe, datosCalculadora, datosVisionSim } from './datos.mjs';
import * as CA from '../motor/camaras.mjs';
import { instalarDom } from './dom-min.mjs';
import { estatico } from '../motor/estatico.mjs';
import { tabla, p95, REPARTOS } from '../motor/tanda.mjs';
import { capaReplicas } from '../motor/vista.mjs';
import * as JM from '../motor/jetson.mjs';
import * as EL from '../motor/electrico.mjs';
import * as CU from '../motor/cuarto.mjs';
import * as SV from '../motor/servidor.mjs';
import * as CJ from '../motor/caja.mjs';
import * as WS from '../motor/workstation.mjs';
import * as ES from '../motor/escala.mjs';
import * as FI from '../motor/fila.mjs';
import * as CM from '../motor/caminos.mjs';
import * as GI from '../motor/gigante.mjs';
import { azar } from '../motor/azar.mjs';
import { valoresDe } from '../site/armado.js';
import { marca, donar } from '../vendor/trueml/lib.mjs';
import { revisarHechos, numerosAMano } from './revisar.mjs';
import { manoDe, avisoPaso, manoTarjeta, comprasDe, pendientesMd, hojaDe, hojaIr, punto } from './mano.mjs';   // «Ármalo a mano»: «Antes de empezar», los avisos de paso, la lista de piezas y la hoja para imprimir
import { revisarIngles } from './idiomas.mjs';
import { dimensionar, preguntasModelo } from '../motor/dimensionar.mjs';
import { vistaModelo, params as paramsTm, atencionTxt as atencionTm, nombreFormato as formatoTm } from '../site/modelo-vista.js';
import { aMano } from '../motor/tu-ficha.mjs';
import { vista as vistaCalc, fuenteHtml as fuenteCalc, num as numCalc } from '../site/calculadora-vista.js';
import { vistaGuia } from '../site/guia-vista.js';
import { guia as guiaDe, deConsulta as guiaConsulta } from '../motor/guia.mjs';
// los casos del camino del modelo que la guía revisa al armarse (y tools/prueba.mjs con sus números)
const CASOS_GUIA_MODELO = ['tarea=modelo&modelo=ergo', 'tarea=modelo&modelo=ergo&formato=bf16', 'tarea=modelo&modelo=kimi_k3', 'tarea=modelo&modelo=kimi_k3&caida=n1', 'tarea=modelo&modelo=qwen32&conocer=personas&personas=300',
  'tarea=modelo&modelo=gptoss120&conocer=personas&personas=30', 'tarea=modelo&modelo=llama8&lugar=borde&conocer=personas&personas=3&entrada=800&salida=200&formato=int4',
  'tarea=modelo&modelo=llama8&tu_compu=rtx-4090&conocer=personas&personas=2&caida=no&entrada=1000&formato=int4', 'tarea=modelo&modelo=qwen32&conocer=personas&personas=2&caida=no&entrada=1000&formato=int4',
  'tarea=modelo&modelo=llama70&prefix_caching=0&contexto=65536', 'tarea=modelo&modelo=deepseek_v3&salir=si'];

const OUT = process.env.ARMA_DIST || join(ROOT, 'dist');   // ARMA_DIST: otra carpeta, para construir varios a la vez
const CLAVE = 'arma';
// «Proyectos de visión» (tools/proyectos.mjs, content/proyectos/): su propio motor 3D, sus hechos y su código
const PROY = (await cargarProyectos(ROOT, process.env.ARMA_PROY)).lista;   // ARMA_PROY=<id>: solo ese, mientras otros siguen a medias
const cProy = () => ({ LANG, T, esc, crearTexto, globos, pie, pagina, PRE, errores, VER });
const { datos, despacho, casos, fichas: fichasCasos, simuladores, equipos, galeria, textos, glosario } = cargar();
// Dos idiomas (fase 8B): el español en la raíz (ninguna URL cambia) y el inglés en /en/…, con los mismos simuladores.
// T son los textos del idioma que se está armando; PRE, el prefijo de sus rutas. Los textos en inglés: en.json (las
// mismas llaves que es.json) y en-datos.json (lo que en español vive en los datos: los hechos que se ven, el glosario,
// el diagrama del flujo y las filas de la tanda). tools/idiomas.mjs revisa que cuadren.
const EN = existsSync(join(ROOT, 'content', 'textos', 'en.json'));
const ENd = EN && existsSync(join(ROOT, 'content', 'textos', 'en-datos.json')) ? json('content', 'textos', 'en-datos.json') : { hechos: {}, glosario: {}, flujos: {}, tanda: {} };
if (EN) textos.en = json('content', 'textos', 'en.json');
// ARMA_BORRADOR=1: para probar el inglés a medias (lo que falta sale en español y los errores solo se listan). Nunca se publica así.
const BORRADOR = process.env.ARMA_BORRADOR === '1';
if (BORRADOR && EN) textos.en = mezclar(textos.es, textos.en);
const IDIOMAS = EN ? ['es', 'en'] : ['es'];
let LANG = 'es', T = textos.es, PRE = '';
const otro = () => (LANG === 'es' ? 'en' : 'es');
// el valor de un hecho, su unidad o el «real» de una pieza en el idioma que se arma (los números son los mismos)
const tr = (o, k) => (LANG === 'en' && o && o[`${k}_en`] !== undefined ? o[`${k}_en`] : o[k]);
// cada hecho que se ve, con su inglés al lado (valor_en, unidad_en, real_en): el motor sigue leyendo «valor»
(function ponerIngles() {
  const poner = (lista, nombre) => { const E = ENd.hechos[nombre] || {}; for (const h of lista || []) { const e = E[h.id]; if (e) for (const k of ['dato', 'valor', 'unidad']) if (e[k] !== undefined) h[`${k}_en`] = e[k]; } };
  const piezas = (lista, nombre) => { const E = ENd.hechos[nombre] || {}; for (const p of lista || []) { const e = E[`pieza:${p.id}`]; if (e && e.real !== undefined) p.real_en = e.real; } };
  for (const [id, e] of Object.entries(equipos)) { poner(e.hechos, `equipos/${id}`); piezas(e.piezas, `equipos/${id}`); piezas(e.cables, `equipos/${id}`); }
  for (const s of simuladores) { poner(s.hechos, `simuladores/${s.id}`); piezas((s.extra || {}).piezas, `simuladores/${s.id}`); piezas((s.extra || {}).cables, `simuladores/${s.id}`); }
  poner(casos.hechos, 'casos');
  poner(Object.values(despacho), 'datos/despacho');
  for (const [id, f] of Object.entries(fichasCasos)) poner(Object.values(f), `datos/${id}`);
})();
// el término del glosario en el idioma que se arma (las definiciones de IA Privada están en español)
const glo = (id) => (LANG === 'en' && glosario[id] && ENd.glosario[id] ? { ...glosario[id], termino: ENd.glosario[id].termino, corto: ENd.glosario[id].corto, en: null } : glosario[id]);
// una frase corta que arma el build con un número («{n} minutos»): sitio.u de los textos
const U = (k, vars) => { const f = T.sitio.u && T.sitio.u[k]; if (!f) fail(`textos sitio.u.${k} no existe (${LANG})`); return f.replace(/\{([a-z]+)\}/g, (m, x) => (x in vars ? vars[x] : m)); };
// tus propias mediciones («Tu compu»: el hueco «por medir en tu máquina»)
const miCompu = existsSync(join(ROOT, 'content', 'banco', 'mi-compu.json')) ? json('content', 'banco', 'mi-compu.json') : null;
const URL_SITIO = T.sitio.url;   // https://armaservidor.trueml.app (el host *.vercel.app redirige ahí: vercel.json)
// la revisión de hechos (fase 8A): hechos bien formados y con fecha, el mismo hecho sin dos valores, ningún número a mano
// la calculadora «¿Qué servidor necesito?»: sus hechos se revisan como los demás, sus tablas se hornean en
// dist/calculadora/tablas.json (motor/dimensionar.mjs las carga en el navegador) y su página es /calculadora/
const CALC = json('content', 'calculadora', 'calculadora.json');
const COMPRAS = json('content', 'compras', 'piezas.json').filas;   // «Ármalo a mano», fase 3: la lista de piezas (tools/mano.mjs)
const VISION_J = json('content', 'calculadora', 'vision.json');
// (las tablas, de ida y vuelta por JSON: lo mismo que lee el navegador; el build pinta con ellas el resultado típico)
const TABLAS = JSON.stringify(datosCalculadora(CALC, { datos, equipos, simuladores, fichas: fichasCasos, casos }, { EL }));
const TT = JSON.parse(TABLAS);
const errores = [...revisarHechos({ equipos, simuladores, casos, otros: [['content/calculadora/calculadora.json', CALC], ['content/calculadora/modelos.json', json('content', 'calculadora', 'modelos.json')], ['content/calculadora/gigantes.json', json('content', 'calculadora', 'gigantes.json')]] }), ...numerosAMano(textos.es), ...(EN ? revisarIngles().errores : [])];
const fail = (m) => { console.error(`[build] ✗ ${m}`); process.exit(1); };

// ================================================================ texto: Markdown en línea, glosario y marcadores
const esc = (s) => String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
const fmt = (x, d = 2) => x.toLocaleString('en-US', { minimumFractionDigits: d, maximumFractionDigits: d });
const int = (x) => Math.round(x).toLocaleString('en-US');

// {marcador} → su valor; [[id|texto]] → globo del glosario; **negritas**; `código`. «usados» junta los términos.
// Con «estricto» en falso, un marcador desconocido se queda tal cual: es de los que app.js llena en vivo ({ttft}, {n}…).
function crearTexto(V, usados, donde, estricto = true) {
  const marcar = (s) => s.replace(/\{([a-z0-9_]+)\}/g, (m, k) => { if (!(k in V)) { if (estricto) errores.push(`${donde}: el marcador {${k}} no existe`); return m; } return V[k]; });
  const inline = (s) => {
    let h = esc(marcar(s));
    h = h.replace(/`([^`]+)`/g, '<code>$1</code>').replace(/\*\*([^*]+)\*\*/g, '<b>$1</b>').replace(/\*([^*]+)\*/g, '<i>$1</i>');
    return h.replace(/\[\[([a-z0-9-]+)(?:\|([^\]]+))?\]\]/g, (_, id, t) => {
      const g = glo(id);
      if (!g) { errores.push(`${donde}: el término [[${id}]] no está en el glosario de IA Privada`); return t || id; }
      usados.add(id);
      return `<button type="button" class="glo" popovertarget="glo-${id}">${t || esc(g.termino)}</button>`;
    }).replace(/\[([^\]]+)\]\(((?:https:\/\/|\/|#)[^)\s]*)\)/g, (_, t, u) => `<a href="${u}"${u.startsWith('http') ? ' rel="noopener"' : ''}>${t}</a>`);   // [texto](url)
  };
  return { marcar, inline };
}

// El globo de un término: su nombre, el inglés, la definición corta de IA Privada y el enlace a su glosario.
function globos(usados) {
  const plano = (s) => esc(s.replace(/\[\[([a-z0-9-]+)(?:\|([^\]]+))?\]\]/g, (_, id, t) => t || (glo(id) ? glo(id).termino : id)).replace(/\\\(|\\\)/g, ''))
    .replace(/\*\*([^*]+)\*\*/g, '<b>$1</b>').replace(/`([^`]+)`/g, '<code>$1</code>');
  return [...usados].sort().map((id) => {
    const g = glo(id);
    return `<div class="glo-pop" popover id="glo-${id}"><p class="glo-pop__t">${esc(g.termino)}${g.en ? ` <span>${esc(g.en)}</span>` : ''}</p><p>${plano(g.corto)}</p><p class="glo-pop__pie"><a href="${g.url}"${LANG === 'es' ? '' : ' hreflang="es"'}>${esc(T.sitio.glosario_ver)} →</a> <button type="button" popovertarget="glo-${id}" popovertargetaction="hide">${esc(T.sitio.glosario_cerrar)}</button></p></div>`;
  }).join('\n');
}

// ================================================================ piezas comunes
const marcaChica = marca();
const TEMA = () => `<div class="tema" role="group" aria-label="${esc(T.sitio.tema)}">${[['auto', T.sitio.tema_auto], ['light', T.sitio.tema_claro], ['dark', T.sitio.tema_oscuro]]
  .map(([t, l]) => `<button type="button" data-tema="${t}" aria-pressed="false">${esc(l)}</button>`).join('')}</div>`;
// el selector de idioma: la misma página en el otro idioma (un enlace de verdad: sirve sin JS y sin conexión)
const IDIOMA = (path) => (IDIOMAS.length < 2 ? '' : `<a class="idioma" href="${otro() === 'es' ? '' : `/${otro()}`}${path}" hreflang="${otro()}" lang="${otro()}" aria-label="${esc(textos[otro()].sitio.idioma_aria)}">${esc(textos[otro()].sitio.idioma_corto)}</a>`);
const barra = (path) => `<header class="barra"><a class="marca" href="${PRE}/"><span class="marca__t">${marcaChica}</span><span class="marca__txt"><span class="marca__n">${esc(T.sitio.nombre)}</span><span class="marca__s">${esc(T.sitio.sello)}</span></span></a><span class="barra__d">${IDIOMA(path)}${TEMA()}</span></header>`;

function pie(inline) {
  return `<footer class="pie">
  <p>${inline(T.sitio.pie_fuentes)}</p>
  <p>${esc(T.sitio.pie_hecho)} <a href="https://ia.trueml.app"${LANG === 'es' ? '' : ' hreflang="es"'}>${esc(T.sitio.pie_ia)}</a> · <a href="https://trueml.app">TrueML</a> · <a href="https://github.com/erikpalacios587/ML_from_scratch/issues">${esc(T.sitio.pie_error)}</a></p>
  <p>${esc(T.sitio.pie_sinconexion)}</p>
  <p>${esc(T.sitio.pie_donar)} ${donar({ texto: T.sitio.donar })}</p>
</footer>`;
}

// el CSS y el JS de cada página van en /v/<BUILD>/ (vercel.json y el servidor de check.mjs lo reescriben a la raíz; el
// service worker lo busca en su caché sin el prefijo): así un service worker viejo no sirve JS viejo a una página nueva
const VER = '/v/__BUILD__';
function pagina({ path, title, desc, contenido, datosPagina = '', app = false, robots = '' }) {
  return `<!doctype html>
<html lang="${LANG}" data-tm-herramienta="${esc(T.sitio.nombre)}" data-tm-inicio="${PRE}/" data-tm-clave="${CLAVE}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>${esc(title)}</title>
<script>try { var t = localStorage.getItem('${CLAVE}-tema'); if (t === 'light' || t === 'dark') document.documentElement.setAttribute('data-theme', t); } catch (e) {}</script>
<meta name="description" content="${esc(desc)}">
${robots ? `<meta name="robots" content="${robots}">\n` : ''}<link rel="canonical" href="${URL_SITIO}${PRE}${path}">
${IDIOMAS.length > 1 ? `<link rel="alternate" hreflang="es" href="${URL_SITIO}${path}">\n<link rel="alternate" hreflang="en" href="${URL_SITIO}/en${path}">\n<link rel="alternate" hreflang="x-default" href="${URL_SITIO}${path}">\n` : ''}<meta property="og:type" content="website"><meta property="og:locale" content="${LANG === 'es' ? 'es_MX' : 'en_US'}">${IDIOMAS.length > 1 ? `<meta property="og:locale:alternate" content="${LANG === 'es' ? 'en_US' : 'es_MX'}">` : ''}<meta property="og:site_name" content="${esc(T.sitio.nombre)} · TrueML">
<meta property="og:title" content="${esc(title)}"><meta property="og:description" content="${esc(desc)}"><meta property="og:url" content="${URL_SITIO}${PRE}${path}">
<meta name="theme-color" content="#EDEFF7" media="(prefers-color-scheme: light)">
<meta name="theme-color" content="#0A0F22" media="(prefers-color-scheme: dark)">
<link rel="manifest" href="/manifest.webmanifest">
<link rel="icon" href="/icon.svg" type="image/svg+xml">
<link rel="stylesheet" href="${VER}/arma.css">
</head>
<body>
<a class="skip" href="#contenido">${esc(T.sitio.saltar)}</a>
${barra(path)}
<main class="main" id="contenido" tabindex="-1">
${contenido}
</main>
${datosPagina}
<script src="${VER}/piezas${LANG === 'es' ? '' : `-${LANG}`}.js" defer></script>
<script src="${VER}/tema.js" defer></script>
${app === 'calculadora' ? `<script type="module" src="${VER}/calculadora.js"></script>` : app === 'modelo' ? `<script type="module" src="${VER}/modelo.js"></script>` : app === 'guia' ? `<script type="module" src="${VER}/guia.js"></script>` : app === 'proyecto' ? `<script type="module" src="${VER}/proy/pagina.js"></script>` : app === 'equipo' ? `<script type="module" src="${VER}/equipo.js"></script>` : app ? `<script src="${VER}/diagram${LANG === 'es' ? '' : `-${LANG}`}.js" defer></script>\n<script type="module" src="${VER}/app.js"></script>` : ''}
</body>
</html>
`;
}

// ================================================================ las cifras de cada simulador
const tPorGpu = (base, gpu) => estatico({ ...base, gpu }, datos).cifras.ttft_vacio_s;

function cifrasDe(sim) {
  const est = estatico(sim.estado, datos);
  const c = est.cifras;
  const sz = est.sizing;
  const hecho = (k) => { const h = despacho[sim.despacho[k]]; if (!h) fail(`${sim.id}: la ficha del despacho no tiene «${sim.despacho[k]}»`); return numeroDe(h); };
  for (const k of ['replicas', 'prompt', 'respuesta']) if (hecho(k) !== sim.estado[k]) fail(`${sim.id}: estado.${k} = ${sim.estado[k]} pero la ficha dice ${hecho(k)}`);
  const lam = c.llegadas_s;
  const filas = tabla(sim.tanda.filas.map((f) => ({ ...f, prefill: tPorGpu(sim.estado, f.gpu) })), lam, { n: sim.tanda.n, semilla: sim.tanda.semilla, escribe: sim.tanda.escribe_s });
  const g = datos.gpus.gpus.find((x) => x.id === sim.estado.gpu);
  const V = {
    num: String(sim.num),
    prompt: int(sim.estado.prompt), respuesta: int(sim.estado.respuesta), replicas: String(sim.estado.replicas),
    gpu: g.nombre.replace(/^NVIDIA /, ''), modelo: despacho[sim.despacho.modelo].valor,
    ttft_vacio: `${fmt(c.ttft_vacio_s)} s`, tok_s_sola: fmt(c.tok_s_sola, 1),
    meta_ttft: String(hecho('meta_ttft')), meta_tok_s: String(hecho('meta_tok_s')),
    pesos: `${fmt(c.pesos_gb)} GB`, caben: String(c.caben_memoria), rapidas: String(c.rapidas), copias: String(c.copias),
    a_la_vez: fmt(c.a_la_vez, 1), llegadas: fmt(lam, 3), params: fmt(sz.A, 1), tflops: fmt(sz.F16, 0),
    n_llegadas: int(sim.tanda.n), semilla: String(sim.tanda.semilla),
    minutos: String(sim.metas.find((m) => m.id === 'reparto').cuando.minutos),
    max_pct: `${Math.round(sim.metas.find((m) => m.id === 'reparto').cuando.max_fila * 100)} %`,
    // para las ventanitas de detalle y los casos
    presupuesto: int(sim.motor.presupuesto), max_seqs: String(sim.motor.max_seqs), vram: `${fmt(sz.M, 0)} GB`, programa: `${fmt(sz.prog, 0)} GB`,
    kv_token: `${fmt(sz.mtok / 1e6, 2)} MB`, tokens_conv: int(sz.Nmax), kv_conv: `${fmt((sz.Nmax * sz.mtok) / 1e9, 1)} GB`,
    // (los umbrales de las metas y la apuesta, de su JSON: ningún número a mano en los textos; fase 8A)
    espera_s: String(sim.metas.find((m) => m.id === 'fila').cuando.espera_s), conv_reparto: String(sim.metas.find((m) => m.id === 'reparto').cuando.conversaciones),
    lenta_min: String(sim.controles.lentas[0]), lenta_inv: String(Math.round(1 / sim.controles.lentas[0])),
    lugares: String(sim.estado.replicas * sim.motor.max_seqs), sat_n: String(sim.casos.saturado.conversaciones),
  };
  const p = (i, r) => filas[i].p95[r];
  V.p95_3_azar = `${fmt(p(0, 'al azar'), 1)} s`; V.p95_4_azar = `${fmt(p(1, 'al azar'), 1)} s`; V.p95_3_fila = `${fmt(p(0, 'viendo la fila'))} s`;
  V.diferencia = `${fmt(p(0, 'al azar') - p(0, 'viendo la fila'), 1)} s`; V.cuarta = `${fmt(p(0, 'al azar') - p(1, 'al azar'), 1)} s`;
  return { est, V, filas, lam };
}

// ================================================================ el SVG del estado inicial (el escenario sin WebGL)
instalarDom();
new Function('window', leer('vendor', 'ronda', 'diagram.js'))(window);
// diagram.js es de la Ronda (en español): las páginas en inglés usan una copia con sus etiquetas en inglés
// (los tipos de caja y de flecha, que salen en el aria-label de cada caja, y los botones de ampliar y cerrar).
const DIAGRAMA_EN = [['Cliente', 'Client'], ['Entrada', 'Entry point'], ['Servicio', 'Service'], ['Modelo', 'Model'], ['Almacenamiento', 'Storage'], ['Cola', 'Queue'],
  ['Observabilidad', 'Observability'], ['Externo', 'External'], ['Humanos', 'People'], ['Camino online', 'Online path'], ['Camino offline', 'Offline path'], ['Monitoreo', 'Monitoring'],
  ['Asíncrono', 'Async'], ['Otro', 'Other'], ['Diagrama', 'Diagram'], ['Ampliar', 'Expand'], ['Ver el diagrama a tamaño completo', 'View the diagram full size'], ['Tipos de flecha', 'Arrow types'],
  ['Selecciona un componente para ver por qué está ahí.', 'Select a component to see why it is there.'], [' Desliza para ver todo el diagrama.', ' Swipe to see the whole diagram.'],
  ['Cerrar la explicación', 'Close the explanation'], ['Por qué está aquí', 'Why it is here'], ['Por qué está aquí: ', 'Why it is here: '], ['Cerrar', 'Close'], ['Volver al tamaño normal (Esc)', 'Back to normal size (Esc)']];
let diagramaEn = leer('vendor', 'ronda', 'diagram.js');
for (const [a, b] of DIAGRAMA_EN) { if (!diagramaEn.includes(`'${a}'`)) fail(`vendor/ronda/diagram.js ya no dice '${a}': revisa DIAGRAMA_EN en tools/build.mjs`); diagramaEn = diagramaEn.split(`'${a}'`).join(`'${b}'`); }
const ventanaEn = Object.create(window);
new Function('window', diagramaEn)(ventanaEn);
const buscarSvg = (n) => (n.tagName === 'svg' ? n : (n.children || []).map(buscarSvg).find(Boolean));
function svgInicial(flujo, titulo, textosVista, replicas) {
  const fig = (LANG === 'es' ? window : ventanaEn).MSD.Diagram.render(flujo, { id: 'flujo', title: titulo });
  const svg = buscarSvg(fig);
  if (!svg) fail('diagram.js no devolvió un SVG');
  const cajas = Object.fromEntries(flujo.nodes.map((n) => [n.id, { x: n.x * 10, y: n.y * 10, w: n.w * 10, h: n.h * 10 }]));
  const vacio = Array.from({ length: replicas }, () => ({ fila: 0, lee: null, escriben: 0, tuya: null }));
  return svg.outerHTML.replace(/<\/svg>$/, `${capaReplicas(cajas, vacio, textosVista)}</svg>`);
}

// La ilustración de una tarjeta de la portada: content/ilustraciones/<id>.svg, en línea para que tome los colores del tema.
function ilustracion(id) {
  const f = join(ROOT, 'content', 'ilustraciones', `${id}.svg`);
  if (!existsSync(f)) fail(`falta la ilustración content/ilustraciones/${id}.svg`);
  const svg = leer('content', 'ilustraciones', `${id}.svg`).replace(/<\?xml[^>]*>\s*/, '').trim();
  // (la tarjeta la marca aria-hidden: en inglés, sin su <title>/<desc> en español)
  return LANG === 'es' ? svg : svg.replace(/<title>[^<]*<\/title>|<desc>[^<]*<\/desc>/g, '');
}

// Junta dos árboles de textos: lo de «b» encima de lo de «a», objeto por objeto (las listas se reemplazan enteras).
function mezclar(a, b) {
  if (!a || typeof a !== 'object' || Array.isArray(a) || !b || typeof b !== 'object' || Array.isArray(b)) return b === undefined ? a : b;
  const r = { ...a };
  for (const [k, v] of Object.entries(b)) r[k] = mezclar(a[k], v);
  return r;
}

// ================================================================ la página de un simulador
const PROCESOS = ['personas', 'tu', 'cable', 'balanceador', 'fila', 'prefill', 'tokens', 'memoria', 'gpu'];
// las piezas del servidor que se pueden tocar en la escena (sin botón propio: su texto va en «Qué pasa aquí»)
const PIEZAS = ['cpu', 'ram', 'discos', 'red', 'ventiladores', 'fuentes'];

function paginaSimulador(sim) {
  const t = T.simuladores[sim.id];
  if (!t) fail(`content/textos/es.json no tiene simuladores.${sim.id}`);
  const { est, V, filas } = cifrasDe(sim);
  const usados = new Set();
  const { inline, marcar } = crearTexto(V, usados, `simuladores.${sim.id}`);
  const c = est.cifras, sz = est.sizing;
  const flujo = json('content', 'flujos', `${sim.flujo}.json`);
  // (en inglés, los nombres de las cajas del diagrama vienen de en-datos.json: flujos.<id>.<nodo>)
  if (LANG === 'en') for (const n of flujo.nodes) { const e = (ENd.flujos[sim.flujo] || {})[n.id]; if (!e) errores.push(`en-datos.json: flujos.${sim.flujo}.${n.id} no existe`); else Object.assign(n, e); }
  const vistaT = { sinFila: U('sin_fila', {}), sinEscribir: U('nadie_escribe', {}) };
  const E = t.escena, R = t.retos;
  const svg = svgInicial(flujo, E.titulo, vistaT, sim.estado.replicas);
  const fuente = (k) => `<span class="fuente fuente--${k}">${esc(T.sitio[`fuente_${k}`])}</span>`;
  for (const k of [...PROCESOS, ...PIEZAS]) if (!E.info[k]) fail(`simuladores.${sim.id}.escena.info.${k} no existe`);

  // ---------------- el escenario: la escena 3D (la pone app.js) sobre el SVG 2D del build, que se queda sin WebGL
  const gpusHtml = `<div class="gpus" data-gpus aria-hidden="true"><p class="gpus__t">${esc(E.gpus_titulo)}</p>${Array.from({ length: sim.estado.replicas }, (_, i) => `<div class="gpu-t" data-gpu="${i}"><p class="gpu-t__n">${esc(E.gpu.replace('{n}', i + 1))} <span>${esc(V.gpu)}</span></p><div class="gpu-t__cuerpo"></div></div>`).join('')}</div>`;
  // El simulador a pantalla completa: la escena llena la pantalla y encima flotan la cabecera, los controles con las
  // lecturas (izquierda), las GPUs con tu monitor (derecha) y la frase con los procesos (abajo). Cada panel lateral se
  // pliega. En el celular todo va en columna debajo de la escena. Se arma al final porque usa los bloques de abajo.
  const H = E.hud;
  const plegar = (lado) => `<button type="button" class="hud__plegar" data-plegar="${lado}" aria-expanded="true" disabled><span class="hud__flecha" aria-hidden="true"></span><span class="hud__plegar-t">${esc(H[lado])}</span></button>`;
  const escenarioDe = () => `<section class="simpant" data-escenario data-simpant aria-label="${esc(E.titulo)}">
  <div class="escenario__lienzo" data-lienzo role="img" aria-label="${esc(marcar(E.aria))}">
    <div class="escenario__svg" data-flujo-svg>${svg}</div>
    <div class="vistas" role="group" aria-label="${esc(E.vistas_titulo)}" data-vistas hidden>${Object.entries(E.vistas).map(([k, l], i) => `<button type="button" data-vista="${k}" aria-pressed="${i === 0}">${esc(l)}</button>`).join('')}</div>
    <p class="escenario__cargando" data-cargando hidden>${esc(E.cargando)}</p>
    <div class="globito" data-globito hidden><button type="button" class="globito__x" data-globito-cerrar aria-label="${esc(T.sitio.glosario_cerrar)}">×</button><div data-globito-cuerpo></div></div>
  </div>
  <header class="sim__cab hud hud--cab">
    <p class="eyebrow"><a href="/">← ${esc(T.sitio.volver)}</a> · ${esc(marcar(t.eyebrow))}</p>
    <h1>${esc(t.titulo)}</h1>
    <p class="sim__linea">${inline(t.linea)}</p>
  </header>
  <aside class="hud hud--izq" data-hud="izq" aria-label="${esc(H.izq)}">${plegar('izq')}<div class="hud__cuerpo">${controles}${lecturas}</div></aside>
  <aside class="hud hud--der" data-hud="der" aria-label="${esc(H.der)}">${plegar('der')}<div class="hud__cuerpo">${gpusHtml}${pantalla}</div></aside>
  <div class="hud hud--abajo" data-hud="abajo">
    <p class="frase" data-frase aria-live="polite">${inline(t.frases.inicio)}</p>
    <div class="procesos" role="group" aria-label="${esc(E.procesos_titulo)}">${PROCESOS.map((k) => `<button type="button" class="proceso proceso--${k}" data-info="${k}" disabled><i aria-hidden="true"></i>${inline(E.info[k].titulo).replace(/<\/?i>/g, '')}</button>`).join('')}</div>
    <p class="escenario__cap"><b>${esc(E.titulo)}</b> · <span data-reparto-texto>${esc(sim.controles.reparto.valor === 'azar' ? E.balanceador_azar : E.balanceador_ocupada)}</span><span class="escenario__toca" data-toca hidden> · ${esc(E.toca)}</span><span class="escenario__toca" data-toca-mouse hidden> · ${esc(E.toca_mouse)}</span> · <span class="escenario__pie">${inline(E.pie)}</span></p>
  </div>
  <a class="simpant__bajar" href="#retos">${esc(H.bajar)}</a>
</section>`;

  // ---------------- la pantalla: tu monitor, con la respuesta escribiéndose
  const pantalla = `<section class="pantalla" aria-labelledby="pan-t">
  <div class="pantalla__barra"><span class="pantalla__luces" aria-hidden="true"><i></i><i></i><i></i></span><h2 id="pan-t">${esc(t.pantalla.titulo)}</h2><span class="pantalla__estado" data-pantalla-estado></span></div>
  <div class="pantalla__cuerpo" data-pantalla-cuerpo>
    <p class="pantalla__tu"><b>${esc(E.tu)}</b> ${esc(t.pantalla.pregunta)}</p>
    <p class="pantalla__resp" data-pantalla-resp aria-live="off">${esc(marcar(t.pantalla.sin_js))}</p>
  </div>
</section>`;

  // ---------------- los controles: pocos y grandes
  const ctl = t.controles, cc = sim.controles.conversaciones;
  const controles = `<section class="mando" aria-labelledby="ctl-t">
  <h2 id="ctl-t" class="vh">${esc(ctl.titulo)}</h2>
  <div class="casos" role="group" aria-label="${esc(ctl.casos_titulo)}">${['una', 'normal', 'saturado'].map((k) => `<button type="button" class="caso caso--${k}" data-caso="${k}" aria-pressed="false" disabled><b>${esc(ctl.casos[k].titulo)}</b><span>${inline(ctl.casos[k].linea)}</span></button>`).join('')}</div>
  <div class="mando__fila">
    <div class="campo campo--conv"><span class="campo__l" id="conv-l">${esc(ctl.conversaciones)}</span>
      <div class="paso-n"><button type="button" class="paso-n__b" data-conv="-1" aria-label="${esc(ctl.menos)}" disabled>−</button><output data-out="conversaciones" aria-labelledby="conv-l">${cc.valor}</output><button type="button" class="paso-n__b" data-conv="1" aria-label="${esc(ctl.mas)}" disabled>+</button></div>
      <input type="range" data-control="conversaciones" aria-labelledby="conv-l" min="${cc.min}" max="${cc.max}" step="1" value="${cc.valor}" disabled>
      <small>${inline(ctl.conversaciones_ayuda)}</small></div>
    <fieldset class="campo"><legend class="campo__l">${esc(ctl.reparto)}</legend>
      <div class="seg">${sim.controles.reparto.opciones.map((o) => `<button type="button" data-reparto="${o}" aria-pressed="${o === sim.controles.reparto.valor}" disabled>${esc(o === 'azar' ? ctl.reparto_azar : ctl.reparto_ocupada)}</button>`).join('')}</div></fieldset>
  </div>
  <div class="campo campo--lenta" data-lenta hidden><span class="campo__l" id="lenta-l">${esc(ctl.lenta_vel)} <output data-out="lenta"></output></span>
    <input type="range" data-control="lenta" aria-labelledby="lenta-l" min="0" max="${sim.controles.lentas.length - 1}" step="1" value="${sim.controles.lentas.indexOf(sim.casos.una.reloj)}" disabled>
    <small>${inline(ctl.lenta_vel_ayuda)}</small></div>
  <div class="acciones"><button type="button" class="btn btn--primario btn--grande" data-accion="preguntar" disabled>${esc(ctl.preguntar)}</button><button type="button" class="btn" data-accion="otra" title="${esc(ctl.otra_ayuda)}" disabled>${esc(ctl.otra)}</button></div>
  <fieldset class="campo campo--reloj"><legend class="campo__l">${esc(ctl.reloj)} <output data-out="reloj"></output></legend>
    <div class="seg seg--reloj">${sim.controles.reloj.map((v) => `<button type="button" data-reloj="${v}" aria-pressed="${v === sim.controles.reloj_valor}" disabled>${v === 0 ? esc(ctl.pausa) : `×${v}`}</button>`).join('')}</div></fieldset>
  <p class="sinjs">${esc(ctl.sin_js)}</p>
</section>`;

  // ---------------- las lecturas: 4 números con color
  const tl = t.telemetria;
  const lectura = (id, l, meta, valor, estado) => `<div class="lectura lectura--${estado}" data-lectura="${id}"><span class="lectura__l">${esc(l)}</span><b class="lectura__v" data-valor>${valor}</b><span class="lectura__m">${inline(meta)}</span></div>`;
  const lecturas = `<section class="lecturas" aria-labelledby="tel-t">
  <h2 id="tel-t" class="vh">${esc(tl.titulo)}</h2>
  <div class="lecturas__grid">
  ${lectura('ttft', tl.ttft, tl.ttft_meta, esc(V.ttft_vacio), 'ambar')}
  ${lectura('tok_s', tl.tok_s, tl.tok_s_meta, `${esc(V.tok_s_sola)} <small>tokens/s</small>`, 'verde')}
  ${lectura('fila', tl.fila, tl.fila_meta, esc(tl.sin_dato), 'neutro')}
  ${lectura('lentas', tl.lentas, tl.lentas_meta, esc(tl.sin_dato), 'neutro')}
  </div>
  <p class="lecturas__pie">${fuente('herramienta')} <span data-reloj-sim>${esc(tl.sin_dato)}</span></p>
</section>`;

  // ---------------- los retos: opcionales y plegados
  const ap = R.apuesta, tr = R.transferencia;
  const retosHtml = `<details class="tarjeta retos" id="retos" data-retos>
  <summary><span class="retos__t">${esc(R.titulo)} <span class="chip">${esc(R.opcional)}</span></span><span class="metas__n" data-metas-n>${esc(R.metas.lista.replace('{n}', '0').replace('{total}', String(sim.metas.length)))}</span></summary>
  <p class="retos__bajada">${inline(R.bajada)}</p>
  <div class="retos__grid">
  <section class="reto apuesta" aria-labelledby="apuesta-t">
    <h3 id="apuesta-t">${esc(ap.titulo)}</h3>
    <p>${inline(ap.pregunta)}</p>
    <div class="opciones" role="group" aria-labelledby="apuesta-t">${sim.apuesta.opciones.map((o) => `<button type="button" class="opcion" data-apuesta="${o}" disabled>${inline(ap.opciones[o])}</button>`).join('')}</div>
    <p class="apuesta__msg" data-apuesta-msg aria-live="polite">${esc(ap.sin_js)}</p>
  </section>
  <section class="reto metas" aria-labelledby="metas-t">
    <h3 id="metas-t">${esc(R.metas.titulo)}</h3>
    <ol class="metas__lista">${sim.metas.map((m) => `<li data-meta="${m.id}"><span class="meta__ico" aria-hidden="true"></span><span><b>${esc(R.metas[m.id].titulo)}</b><br><span data-meta-texto>${inline(R.metas[m.id].como)}</span></span></li>`).join('')}</ol>
  </section>
  <section class="reto transferencia" id="transferencia" aria-labelledby="tr-t">
    <h3 id="tr-t">${esc(tr.titulo)}</h3>
    <p>${inline(tr.pregunta)}</p>
    <div class="opciones" role="group" aria-labelledby="tr-t">${Object.entries(tr.opciones).map(([k, o]) => `<button type="button" class="opcion" data-transfer="${k}" disabled>${inline(o)}</button>`).join('')}</div>
    <details class="transferencia__resp" data-transfer-resp><summary>${esc(tr.ver)}</summary><p><b>${inline(tr.opciones[tr.correcta])}.</b> ${inline(tr.explica)}</p></details>
  </section>
  </div>
</details>`;

  // ---------------- lo largo, plegado al final
  const queEs = `<details class="tarjeta plegable"><summary>${esc(t.que_es.titulo)}</summary>${t.que_es.parrafos.map((p) => `<p>${inline(p)}</p>`).join('')}</details>`;
  const procesosTxt = `<details class="tarjeta plegable" id="procesos"><summary>${esc(E.procesos_titulo)}</summary><dl class="procesos-txt">${[...PROCESOS, ...PIEZAS].map((k) => `<div data-info-texto="${k}"><dt>${inline(E.info[k].titulo)}</dt><dd>${inline(E.info[k].texto)}</dd></div>`).join('')}</dl></details>`;
  const piezas = `<details class="tarjeta plegable piezas"><summary>${esc(E.lista_titulo)}</summary><ul data-piezas aria-live="polite">${Array.from({ length: sim.estado.replicas }, (_, i) => `<li>${esc(E.replica_texto.replace('{n}', i + 1).replace('{fila}', '0').replace('{lee}', E.replica_no_lee).replace('{escriben}', '0'))}</li>`).join('')}</ul></details>`;

  const cu = t.cuentas;
  const filaC = (l, v, f, nota) => `<tr><th scope="row">${inline(l)}${nota ? `<small>${inline(nota)}</small>` : ''}</th><td>${v}<br>${fuente(f)}</td></tr>`;
  const cuentas = `<details class="tarjeta plegable" id="cuentas"><summary>${esc(cu.titulo)}</summary>
  <p>${inline(cu.bajada)}</p>
  <div class="tabla"><table><tbody>
  ${filaC(cu.pesos, esc(V.pesos), 'herramienta')}
  ${filaC(cu.ttft, esc(V.ttft_vacio), 'herramienta', cu.ttft_cuenta)}
  ${filaC(cu.tok_s, `${esc(V.tok_s_sola)} tokens/s`, 'herramienta')}
  ${filaC(cu.caben, esc(V.caben), 'herramienta')}
  ${filaC(cu.rapidas, esc(V.rapidas), 'herramienta', cu.rapidas_cuenta)}
  ${filaC(cu.llegadas, esc(V.llegadas), 'herramienta')}
  ${filaC(cu.a_la_vez, esc(V.a_la_vez), 'herramienta')}
  ${filaC(cu.copias, esc(V.copias), 'herramienta')}
  </tbody></table></div>
  <p><a class="btn" href="${sim.enlaces.sizing}">${esc(cu.abrir)} →</a></p>
</details>`;

  const ta = t.tanda;
  const tandaHtml = `<details class="tarjeta plegable" id="tanda"><summary>${esc(ta.titulo)}</summary>
  <p>${inline(ta.bajada)}</p>
  <div class="tabla"><table class="tabla--p95"><thead><tr><th scope="col">${esc(ta.servidor)}</th>${REPARTOS.map((r) => `<th scope="col">${esc(ta.repartos[r])}</th>`).join('')}</tr></thead><tbody>
  ${filas.map((f, i) => `<tr><th scope="row">${esc(LANG === 'en' ? ((ENd.tanda[sim.id] || [])[i] ?? (errores.push(`en-datos.json: tanda.${sim.id}[${i}] no existe`), f.etiqueta)) : f.etiqueta)}</th>${REPARTOS.map((r) => `<td class="${f.p95[r] <= numeroDe(despacho[sim.despacho.meta_ttft]) ? 'cumple' : 'no-cumple'}">${fmt(f.p95[r])} s</td>`).join('')}</tr>`).join('')}
  </tbody></table></div>
  <p class="nota">${fuente('simulacion')} ${inline(ta.nota)}</p>
  <p>${inline(ta.conclusion)}</p>
</details>`;

  const sg = t.sigue;
  const sigue = `<section class="seccion" aria-labelledby="sg-t"><h2 id="sg-t">${esc(sg.titulo)}</h2><ul class="sigue">
  <li><a href="${sim.enlaces.leccion}">${inline(sg.leccion)}</a></li>
  <li><a href="${sim.enlaces.dojo}">${inline(sg.dojo)}</a></li>
  <li><a href="${sim.enlaces.sensei}">${inline(sg.sensei)}</a></li></ul></section>`;

  const contenido = `<article class="sim">
${escenarioDe()}
${retosHtml}
<div class="glo-pop detalle-pop" popover id="detalle" data-detalle-pop>${Object.entries(E.detalle).map(([k, d]) => `<section data-detalle-k="${k}" hidden><p class="glo-pop__t">${inline(d.titulo)}</p>${d.parrafos.map((x) => `<p>${inline(x)}</p>`).join('')}</section>`).join('')}<p class="glo-pop__pie"><span></span><button type="button" popovertarget="detalle" popovertargetaction="hide">${esc(T.sitio.glosario_cerrar)}</button></p></div>
${queEs}
${procesosTxt}
${piezas}
${cuentas}
${tandaHtml}
${sigue}
</article>
${pie(inline)}
${globos(usados)}`;

  // lo que necesita app.js: los coeficientes del paso, las cifras, los textos vivos (con los marcadores fijos ya puestos)
  const vivo = crearTexto(V, usados, `simuladores.${sim.id} (en vivo)`, false).inline;
  const vivos = (o) => JSON.parse(JSON.stringify(o), (k, v) => (typeof v === 'string' ? vivo(v) : v));
  const respuesta = t.pantalla.respuesta.match(/\s*[\p{L}\p{N}]{1,6}|\s*[^\p{L}\p{N}\s]/gu);
  const respuestaCorta = t.pantalla.respuesta_corta.match(/\s*[\p{L}\p{N}]{1,6}|\s*[^\p{L}\p{N}\s]/gu);
  if (sim.casos.normal.conversaciones !== 'a_la_vez') fail(`${sim.id}: casos.normal.conversaciones tiene que ser «a_la_vez» (sale de la herramienta)`);
  const cajas = Object.fromEntries(flujo.nodes.map((n) => [n.id, { x: n.x * 10, y: n.y * 10, w: n.w * 10, h: n.h * 10 }]));
  const payload = {
    reto: { id: sim.id, estado: sim.estado, motor: sim.motor, controles: sim.controles, apuesta: sim.apuesta, metas: sim.metas, lento_tok_s: sim.lento_tok_s, transferencia: R.transferencia.correcta },
    coef: est.coef, ttftVacio: c.ttft_vacio_s, meta: { ttft: Number(V.meta_ttft), tokS: Number(V.meta_tok_s) }, flujo, cajas,
    // la memoria de una GPU, para las barras de la escena: todo de la herramienta de sizing (GB y bytes por token)
    memoria: { total_gb: sz.M, pesos_gb: c.pesos_gb, programa_gb: sz.prog, kv_token_b: sz.mtok, caben: sz.bmem, tokens_conv: sz.Nmax },
    // los casos: «normal» toma las conversaciones de la hora pico de la herramienta; «una» usa la respuesta corta
    casos: { una: { ...sim.casos.una, respuesta: respuestaCorta.length }, normal: { ...sim.casos.normal, conversaciones: Math.round(c.a_la_vez) }, saturado: sim.casos.saturado },
    respuestaCorta,
    textos: vivos({ fuente_sim: T.sitio.fuente_simulacion, apuesta: R.apuesta, escena: { gpu: E.gpu, tu: E.tu, panel: E.panel, senales: E.senales, partes: E.partes, prompt: V.prompt, gente: E.gente, detalle_ver: E.detalle_ver, balanceador_azar: E.balanceador_azar, balanceador_ocupada: E.balanceador_ocupada, replica_texto: E.replica_texto, replica_lee: E.replica_lee, replica_no_lee: E.replica_no_lee, vistas: E.vistas }, pantalla: { ...t.pantalla, respuesta: undefined, sin_js: undefined }, telemetria: t.telemetria, frases: t.frases, metas: R.metas, controles: { reparto_azar: ctl.reparto_azar, reparto_ocupada: ctl.reparto_ocupada } }),
    vista: vistaT,
    pregunta: t.pantalla.pregunta,
    respuesta,
  };
  if (respuesta.length < sim.estado.respuesta) avisos.push(`${sim.id}: la respuesta de la pantalla tiene ${respuesta.length} tokens para ${sim.estado.respuesta}; se repite al final`);
  return {
    html: pagina({ path: `/simuladores/${sim.id}/`, title: `${t.titulo} · ${T.sitio.nombre}`, desc: marcar(t.resumen).replace(/\[\[[^|\]]+\|([^\]]+)\]\]/g, '$1'), contenido, app: true,
      datosPagina: `<script type="application/json" id="datos-reto">${JSON.stringify(payload).replace(/</g, '\\u003c')}</script>` }),
    V,
  };
}
const avisos = [];

// ================================================================ «Córrele un modelo» (la Jetson)
// Convierte la sección «correr» de content/equipos/jetson.json (que solo nombra hechos) en los números que usa
// motor/jetson.mjs, y agrega a V los marcadores que salen de cuentas (la carga desde la microSD, la proporción del
// cable contra la memoria…). Falla si un hecho no existe o si un texto falta.
function correrDe(sim, eq, H, V) {
  const C = eq.correr, t = T.simuladores[sim.id].correr;
  if (!t) fail(`simuladores.${sim.id}.correr no existe`);
  const D = datosCorrer(eq);
  for (const [k, lista] of [['jetsons', C.jetsons], ['modelos', C.modelos], ['formatos', C.formatos], ['almacenes', C.almacenes]]) for (const x of lista) if (!t[k] || !t[k][x.id]) fail(`simuladores.${sim.id}.correr.${k}.${x.id} no existe`);
  for (const x of D.medidas) if (!D.jetsons[x.jetson] || !D.modelos[x.modelo] || !D.formatos[x.formato]) fail(`${sim.equipo}.json: la medición ${x.hecho} nombra algo que no existe`);
  // los marcadores que salen de cuentas (cada uno con la fórmula de motor/jetson.mjs; la página dice «cuenta»)
  const ctx = C.inicial.contexto;
  const gb = (x) => (x >= 10 ? fmt(x, 0) : fmt(x, 1));
  for (const [jid, j] of Object.entries(D.jetsons)) {
    V[`veces_${jid}`] = int(j.bw_gbs / j.red_gbs);
    V[`red_gbs_${jid}`] = fmt(j.red_gbs, 3).replace(/0+$/, '').replace(/\.$/, '');
    const ef = JM.eficiencia(D, jid, ctx);
    if (ef) { V[`ef_min_${jid}`] = `${int(100 * ef.min)} %`; V[`ef_max_${jid}`] = `${int(100 * ef.max)} %`; V[`ef_${jid}`] = `${int(100 * ef.promedio)} %`; }
  }
  const sp = D.apilar.spark;
  V.veces_spark = int(sp.bw_gbs / sp.red_gbs); V.red_gbs_spark = fmt(sp.red_gbs, 0); V.mem_spark_par = int(sp.n * sp.memoria_gb);
  for (const [mid, m] of Object.entries(D.modelos)) for (const [fid, f] of Object.entries(D.formatos)) {
    V[`pesos_${mid}_${fid}`] = `${gb(JM.pesosGB(m, f))} GB`;
    for (const aid of Object.keys(D.almacenes)) { const s = JM.carga(D, { modelo: mid, formato: fid, almacen: aid }).segundos; V[`carga_${mid}_${fid}_${aid}`] = s >= 90 ? `${fmt(s / 60, 1)} min` : `${fmt(s, s < 10 ? 1 : 0)} s`; }
  }
  for (const [mid, m] of Object.entries(D.modelos)) V[`kv_${mid}`] = `${fmt(JM.kvGB(m, ctx), 2)} GB`;
  V.contexto = int(ctx);
  const J0 = D.jetsons[C.inicial.jetson];
  V.sistema_mas_escritorio = `${fmt(J0.sistema_gb + J0.escritorio_gb, 1)} GB`;
  V.sistema_gb = `${fmt(J0.sistema_gb, 1)} GB`; V.escritorio_gb = `${fmt(J0.escritorio_gb, 1)} GB`;
  V.libre_con = `${fmt(J0.memoria_gb - J0.sistema_gb - J0.escritorio_gb, 1)} GB`; V.libre_sin = `${fmt(J0.memoria_gb - J0.sistema_gb, 1)} GB`;
  V.sd_vs_nvme = int(D.almacenes.nvme.mbs / D.almacenes.microsd.mbs);
  return D;
}

// ================================================================ «Enchúfalo» (el banco eléctrico)
// Convierte la sección «enchufar» de content/equipos/enchufalo.json en los números de motor/electrico.mjs y agrega a V
// los marcadores que salen de cuentas (los amperes y porcentajes de cada caso, los de la lección «El cuarto»).
function enchufarDe(sim, eq, H, V) {
  const t = T.simuladores[sim.id].correr;
  if (!t) fail(`simuladores.${sim.id}.correr no existe`);
  const D = EL && datosEnchufar(eq);
  for (const k of Object.keys(D.instalaciones)) if (!t.instalaciones[k]) fail(`simuladores.${sim.id}.correr.instalaciones.${k} no existe`);
  for (const k of Object.keys(D.gpus)) if (!t.gpus[k]) fail(`simuladores.${sim.id}.correr.gpus.${k} no existe`);
  for (const k of Object.keys(D.cargas)) if (!t.cargas[k]) fail(`simuladores.${sim.id}.correr.cargas.${k} no existe`);
  const pct = (x) => `${int(x)} %`, amp = (x) => `${fmt(x, 1)} A`;
  // cada combinación: los watts del servidor y lo que pasa en cada instalación
  for (const g of Object.keys(D.gpus)) for (const c of Object.keys(D.cargas)) {
    const est = { gpus: g, carga: c };
    V[`w_${g}_${c}`] = `${int(EL.cargaServidor(D, est).total)} W`;
    for (const i of Object.keys(D.instalaciones)) {
      const r = EL.conectar(D, { ...est, instalacion: i });
      r.circuitos.forEach((x) => { V[`a_${i}_${x.id}_${g}_${c}`] = amp(x.amp); V[`pct_${i}_${x.id}_${g}_${c}`] = pct(x.pct); });
      const sin = EL.conectar(D, { ...est, instalacion: i, caidos: { [r.circuitos[0].id]: true } }).fuentes.find((f) => f.luz);
      if (sin && r.circuitos.length > 1) V[`sin_uno_${i}_${g}_${c}`] = pct(sin.pide);
      V[`fuente_${i}_${g}_${c}`] = pct(r.fuentes[0].pide);
    }
  }
  // la curva: la banda de cada punto, ya en texto
  const tt = (s) => (s < 90 ? `${s < 10 ? fmt(s, 1) : int(s)} s` : s < 5400 ? `${fmt(s / 60, s < 600 ? 1 : 0)} min` : `${fmt(s / 3600, 1)} h`);
  D.textoBanda = (p) => (p.max_s == null ? t.curva.abierta.replace('{min}', tt(p.min_s)) : t.curva.de_a.replace('{min}', tt(p.min_s)).replace('{max}', tt(p.max_s)));
  for (const [k, c] of Object.entries(D.curvas)) for (const p of c.puntos) { V[`${k}_${int(p.veces * 100)}`] = D.textoBanda(p); V[`${k}_${int(p.veces * 100)}_x`] = `${int(p.veces * 100)} %`; }
  for (const [k, c] of Object.entries(D.curvas)) { V[`${k}_inst`] = U('veces', { a: fmt(c.instantaneo[0], 1), b: fmt(c.instantaneo[1], 1) }); }
  // la lección «El cuarto»: su servidor de 4 L40S a 127 V en un breaker de 15 A, y con un circuito caído
  const L = D.leccion, aL = (w) => w / (L.v * D.fp);
  for (const k of ['reposo', 'uso', 'pico']) { V[`leccion_a_${k}`] = amp(aL(L[k])); V[`leccion_pct_${k}`] = pct((100 * aL(L[k])) / L.breaker); }
  V.leccion_quedan_w = `${int(2 * L.fuente_baja)} W`; V.leccion_quedan_w_alta = `${int(2 * L.fuente_alta)} W`;
  V.regla_a_pared = amp(D.regla * D.instalaciones.pared.circuitos[0].breaker); V.regla_a_ab = amp(D.regla * D.instalaciones.ab220.circuitos[0].breaker);
  V.resto_w = `${int(D.resto_w)} W`;
  V.fp_v = String(D.fp);
  return D;
}

// ================================================================ «El cuarto» (el fin de semana del cuarto de TI)
// La sección «cuarto» de content/simuladores/el-cuarto.json en los números de motor/cuarto.mjs (datosCuarto) y, en V,
// los marcadores que salen de cuentas: los watts de cada caso, la autonomía del UPS, lo que saca cada minisplit, la
// capacidad del aire del cuarto, lo que le quitan las superficies y cuánto tarda en pasar cada umbral (como banda).
const tiempoTxt = (s) => (!Number.isFinite(s) ? null : s < 90 ? `${int(s)} s` : s < 5400 ? `${fmt(s / 60, s < 600 ? 1 : 0)} min` : `${fmt(s / 3600, 1)} h`);
function cuartoDe(sim, eq, V) {
  const t = T.simuladores[sim.id].correr;
  if (!t) fail(`simuladores.${sim.id}.correr no existe`);
  // (las fichas que toma de «Enchúfalo» usan sus marcadores: los amperes y las curvas de los breakers)
  enchufarDe({ id: sim.textos_de }, eq, null, V);
  const D = datosCuarto(sim, eq, EL);
  for (const k of Object.keys(D.servidores)) if (!t.servidores[k]) fail(`simuladores.${sim.id}.correr.servidores.${k} no existe`);
  for (const k of Object.keys(D.aires)) if (!t.aires[k]) fail(`simuladores.${sim.id}.correr.aires.${k} no existe`);
  for (const k of D.cargas) if (!t.cargas[k]) fail(`simuladores.${sim.id}.correr.cargas.${k} no existe`);
  const S = CU.sala(D), W = (x) => `${int(x)} W`, gr = (x) => `${fmt(x, 1)} °C`;
  for (const [sv, cs] of Object.entries(D.servidores)) for (const [c, w] of Object.entries(cs)) {
    V[`w_${sv}_${c}`] = W(w); V[`calor_${sv}_${c}`] = W(w + D.otros_w);
    V[`ups_min_${sv}_${c}`] = `${fmt(CU.autonomiaMin(D, w), 1)} min`;
    V[`techo_sin_${sv}_${c}`] = gr(CU.techoLento(D, w + D.otros_w));
  }
  const [chico] = D.aires.uno.minisplits, [grande] = D.aires.dos.minisplits;
  Object.assign(V, {
    util_uno: W(CU.utilMinisplit(D, chico)), util_dos: W(CU.utilMinisplit(D, grande)), util_dos_juntos: W(2 * CU.utilMinisplit(D, grande)),
    c_aire: U('j_por_c', { n: int(S.C) }), ha: U('w_por_c', { n: int(S.hA) }), area_paredes: `${int(S.paredes)} m²`, area_techo: `${int(S.techo)} m²`,
    tau: `${int(S.C / S.hA)} s`, vol: `${fmt(D.sala.largo * D.sala.ancho * D.sala.alto, 1)} m³`,
    // la cota de la lección: el servidor de la lección solo, y con lo que ya estaba
    sube_leccion: U('c_por_min', { n: fmt((D.servidores.leccion.pico / S.C) * 60, 1) }), sube_leccion_todo: U('c_por_min', { n: fmt(((D.servidores.leccion.pico + D.otros_w) / S.C) * 60, 1) }),
    sube_server_reposo: U('c_por_min', { n: fmt(((D.servidores.server.reposo + D.otros_w) / S.C) * 60, 1) }),
    fin_h: U('horas', { n: int(D.fin_s / 3600) }),
    ups_quedan: U('minutos', { n: int(D.ups.apagar_min) }),
  });
  // cuánto tarda en pasar 27 °C, sin aire y con el minisplit de 1 t, con el servidor de la lección en el pico
  const neto = (sv, c, util) => D.servidores[sv][c] + D.otros_w - util;
  const banda = (n, T) => { const r = CU.tiempoA(D, n, T); return r.lo === Infinity ? t.tabla.desde.replace('{hi}', tiempoTxt(r.hi)) : t.tabla.entre.replace('{hi}', tiempoTxt(r.hi)).replace('{lo}', tiempoTxt(r.lo)); };
  V.reco_sin_leccion = banda(neto('leccion', 'pico', 0), D.temp.reco_max);
  V.reco_uno_leccion = banda(neto('leccion', 'pico', CU.utilMinisplit(D, chico)), D.temp.reco_max);
  V.techo_uno_leccion = gr(CU.techoLento(D, neto('leccion', 'pico', CU.utilMinisplit(D, chico))));
  V.neto_uno_leccion = W(neto('leccion', 'pico', CU.utilMinisplit(D, chico)));
  V.neto_uno_server = W(neto('server', 'pico', CU.utilMinisplit(D, chico)));
  V.chasis_sin_leccion = banda(neto('leccion', 'pico', 0), D.temp.chasis_max);
  // la batería: con señal, cuánto rato va en batería antes de apagar
  for (const [sv, cs] of Object.entries(D.servidores)) for (const [c, w] of Object.entries(cs)) V[`en_bateria_${sv}_${c}`] = `${fmt(Math.max(0, CU.autonomiaMin(D, w) - D.ups.apagar_min), 1)} min`;
  // el UPS lleno, a 220 V: sus VA entre el voltaje (contra el breaker de los circuitos A y B)
  const H0 = Object.fromEntries([...eq.hechos, ...sim.hechos].map((h) => [h.id, h]));
  V.ups_a_lleno = `${fmt(numeroDe(H0.ups_va) / numeroDe(H0.volt_fases), 1)} A`;
  D.sala_calc = { C: S.C, hA: S.hA };
  return D;
}

// El HTML de «Pásale el fin de semana»: los controles (izquierda), las lecturas con el termómetro de la banda (derecha),
// la bitácora (abajo), las tablas que se leen sin JavaScript (la autonomía del UPS y qué tan rápido se calienta), lo
// explicado desde cero y los retos. site/finde.js lo prende.
function htmlCuarto(D, t, inline, fuenteDe, enlaces, V, sim) {
  const I = D.inicial;
  const btns = (attr, lista, nombre, sel, clase = '') => lista.map((id) => `<button type="button" class="${clase}" data-c-${attr}="${id}" aria-pressed="${id === sel}" disabled>${nombre(id)}</button>`).join('');
  const campo = (l, ayuda, cuerpo) => `<fieldset class="campo"><legend class="campo__l">${esc(l)}</legend>${cuerpo}${ayuda ? `<small>${inline(ayuda)}</small>` : ''}</fieldset>`;
  const caso = (o) => (id) => `<b>${inline(o[id].corto)}</b><small>${inline(o[id].linea)}</small>`;
  const casilla = (k, l) => `<label class="cuarto__casilla"><input type="checkbox" data-c-${k} ${I[k] ? 'checked' : ''} disabled> ${inline(l)}</label>`;
  const izq = `<section class="mando correr enchufar cuarto" data-correr aria-labelledby="cu-t">
  <h2 id="cu-t" class="correr__t">${esc(t.titulo)}</h2>
  ${campo(t.l_aire, t.ayuda_aire, `<div class="lista__b enchufar__casos">${btns('aire', Object.keys(D.aires), caso(t.aires), I.aire)}</div>${casilla('arranque', t.arranque)}`)}
  ${campo(t.l_ups, t.ayuda_ups, `<div class="lista__b enchufar__casos">${btns('ups', ['no', 'sin_senal', 'senal'], caso(t.upss), I.ups)}</div>`)}
  ${campo(t.l_bmc, t.ayuda_bmc, `<div class="seg">${btns('bmc', ['oficina', 'internet', 'vlan'], (id) => inline(t.bmcs[id]), I.bmc)}</div>`)}
  ${campo(t.l_servidor, t.ayuda_servidor, `<div class="seg">${btns('servidor', Object.keys(D.servidores), (id) => inline(t.servidores[id]), I.servidor)}</div><div class="seg">${btns('carga', D.cargas, (id) => inline(t.cargas[id]), I.carga)}</div>${casilla('sensor', t.sensor)}`)}
  ${campo(t.l_romper, t.ayuda_romper, `<p class="enchufar__acciones"><button type="button" class="btn btn--falla" data-c-accion="luz" disabled>${esc(t.apagon)}</button><button type="button" class="btn btn--falla" data-c-accion="roto" disabled>${esc(t.romper_ms)}</button><button type="button" class="btn" data-c-accion="escanear" disabled>${esc(t.escanear)}</button></p>`)}
  ${campo(t.l_reloj, t.ayuda_reloj, `<div class="seg enchufar__reloj">${[0, 1, 60, 600, 3600].map((v) => `<button type="button" data-c-vel="${v}" aria-pressed="${v === I.vel}" disabled>${v ? `×${v}` : '⏸'}</button>`).join('')}</div><p class="enchufar__hora">${esc(t.l_hora)} <b data-c-reloj>${esc(t.vivo.dias[D.inicio.dia])} ${String(D.inicio.hora).padStart(2, '0')}:00</b> <button type="button" class="btn btn--chico" data-c-accion="otra" disabled>${esc(t.otra)}</button></p>`)}
  <p class="sinjs">${esc(t.sin_js)}</p>
</section>`;
  const lectura = (k, l) => `<div class="lectura" data-c-lect="${k}"><span class="lectura__l">${esc(l)}</span><b class="lectura__v" data-valor>—</b><span class="lectura__m" data-meta></span></div>`;
  // el termómetro: de lo recomendado (abajo) a lo que aguanta la tarjeta (arriba), con la banda encima
  const lo = D.temp.reco_min, hi = Math.max(...Object.values(D.temp.tarjeta_max));
  const pos = (x) => `${fmt((100 * (x - lo)) / (hi - lo), 1)}%`;
  const marcas = [['reco', D.temp.reco_max], ['a1', D.temp.a1_max], ['chasis', D.temp.chasis_max]].map(([k, x]) => `<span class="termo__m termo__m--${k}" style="left:${pos(x)}" title="${esc(t.termo[k])}">${int(x)}</span>`).join('');
  const der = `<section class="lecturas correr__lect" aria-labelledby="cul-t">
  <h2 id="cul-t" class="lista__h">${esc(t.lecturas)}</h2>
  <p class="correr__cabe" data-c-frase aria-live="polite"></p>
  <div class="termo" data-c-termo data-lo="${lo}" data-hi="${hi}"><p class="termo__t">${inline(t.termo.titulo)}</p><div class="termo__barra"><i class="termo__reco" style="left:0;width:${pos(D.temp.reco_max)}"></i><i class="termo__banda" data-c-banda style="left:${pos(D.temp.inicio)};width:0.8%"></i>${marcas}</div><p class="termo__ley">${inline(t.termo.ley)}</p></div>
  <div class="lecturas__grid">${lectura('temp', t.l_temp)}${lectura('aire', t.l_aire_lect)}${lectura('ups', t.l_ups_lect)}${lectura('servidor', t.l_servidor_lect)}</div>
</section>`;
  const abajo = `<section class="pantalla correr__pantalla enchufar__pantalla" aria-labelledby="cup-t">
  <div class="pantalla__barra"><span class="pantalla__luces" aria-hidden="true"><i></i><i></i><i></i></span><h2 id="cup-t">${esc(t.bitacora.titulo)}</h2></div>
  <div class="pantalla__cuerpo"><ol class="bitacora" data-c-bitacora aria-live="polite"><li>${inline(t.bitacora.sin_js)}</li></ol></div>
</section>`;
  // la tabla del UPS: cada servidor y carga, sus watts, los minutos de la tabla del fabricante y lo que pasa con y sin señal
  const filasU = Object.entries(D.servidores).flatMap(([sv, cs]) => D.cargas.map((c) => {
    const w = cs[c], min = CU.autonomiaMin(D, w);
    return `<tr><th scope="row">${inline(t.servidores[sv])} · ${esc(t.cargas[c])}</th><td>${int(w)} W</td><td>${fmt(min, 1)} min${CU.enTabla(D, w) ? '' : ` <small>${esc(t.tabla_ups.fuera)}</small>`}</td><td class="cumple">${esc(t.tabla_ups.bien.replace('{m}', fmt(Math.max(0, min - D.ups.apagar_min), 1)))}</td><td class="no-cumple">${esc(t.tabla_ups.golpe.replace('{m}', fmt(min, 1)))}</td></tr>`;
  })).join('');
  const tablaUps = `<section class="seccion" id="el-ups" aria-labelledby="tu-t">
  <h2 id="tu-t">${esc(t.tabla_ups.titulo)}</h2>
  <p>${inline(t.tabla_ups.intro)}</p>
  <div class="tabla-envoltura"><table class="tabla tabla--cuarto"><thead><tr><th>${esc(t.tabla_ups.caso)}</th><th>${esc(t.tabla_ups.watts)}</th><th>${esc(t.tabla_ups.minutos)}</th><th>${esc(t.tabla_ups.con)}</th><th>${esc(t.tabla_ups.sin)}</th></tr></thead><tbody>${filasU}</tbody></table></div>
  <p class="nota">${inline(t.tabla_ups.nota)}</p>
  ${enlaces(fuenteDe(t.tabla_ups.hechos || []))}
</section>`;
  // qué tan rápido se calienta: cada servidor y carga, sin aire, con el minisplit de 1 t y con uno de 2 t (el otro descompuesto)
  const util = { sin: 0, uno: CU.utilMinisplit(D, D.aires.uno.minisplits[0]), dos: CU.utilMinisplit(D, D.aires.dos.minisplits[0]) };
  const celda = (n) => {
    if (n <= 0) return `<td class="cumple">${esc(t.tabla.se_queda.replace('{t}', int(D.temp.inicio)))}</td>`;
    const r = CU.tiempoA(D, n, D.temp.reco_max), techo = CU.techoLento(D, n);
    const txt = r.lo === Infinity ? t.tabla.desde.replace('{hi}', tiempoTxt(r.hi)) : t.tabla.entre.replace('{hi}', tiempoTxt(r.hi)).replace('{lo}', tiempoTxt(r.lo));
    return `<td class="${techo > D.temp.reco_max ? 'no-cumple' : 'ambar'}">${esc(t.tabla.pasa.replace('{reco}', int(D.temp.reco_max)))} ${esc(txt)}<br><small>${esc(t.tabla.techo.replace('{t}', fmt(techo, 1)))}</small></td>`;
  };
  const filasT = Object.entries(D.servidores).flatMap(([sv, cs]) => D.cargas.map((c) => `<tr><th scope="row">${inline(t.servidores[sv])} · ${esc(t.cargas[c])}<small>${int(cs[c] + D.otros_w)} W</small></th>${['sin', 'uno', 'dos'].map((k) => celda(cs[c] + D.otros_w - util[k])).join('')}</tr>`)).join('');
  const tabla = `<section class="seccion" id="cada-caso" aria-labelledby="cc-t">
  <h2 id="cc-t">${esc(t.tabla.titulo)}</h2>
  <p>${inline(t.tabla.intro)}</p>
  <div class="tabla-envoltura"><table class="tabla tabla--cuarto"><thead><tr><th>${esc(t.tabla.caso)}</th>${['sin', 'uno', 'dos'].map((k) => `<th>${inline(t.tabla.cols[k])}</th>`).join('')}</tr></thead><tbody>${filasT}</tbody></table></div>
  <p class="nota">${inline(t.tabla.nota)}</p>
  ${enlaces(fuenteDe(t.tabla.hechos || []))}
</section>`;
  const cero = `<details class="tarjeta plegable" id="desde-cero"><summary>${esc(t.cero.titulo)}</summary>${t.cero.bloques.map((b) => `<h3>${inline(b.titulo)}</h3>${b.parrafos.map((p) => `<p>${inline(p)}</p>`).join('')}`).join('')}${enlaces(fuenteDe(t.cero.hechos || []))}</details>`;
  const R = t.retos;
  const retos = `<details class="tarjeta retos" id="retos">
  <summary><span class="retos__t">${esc(R.titulo)} <span class="chip">${esc(R.opcional)}</span></span><span class="metas__n" data-c-metas-n>${esc(R.contador.replace('{n}', '0').replace('{total}', String(Object.keys(R.metas).length)))}</span></summary>
  <p class="retos__bajada">${inline(R.bajada)}</p>
  <div class="retos__grid retos__grid--2">
  <section class="reto apuesta" aria-labelledby="cua-t"><h3 id="cua-t">${esc(R.apuesta.titulo)}</h3><p>${inline(R.apuesta.pregunta)}</p>
    <p class="seg">${Object.entries(R.apuesta.opciones).map(([k, l]) => `<button type="button" data-c-apuesta="${k}" aria-pressed="false" disabled>${esc(l)}</button>`).join('')}</p>
    <div data-c-apuesta-res hidden><p data-c-apuesta-v></p><p>${inline(R.apuesta.explica)}</p></div></section>
  <section class="reto metas" aria-labelledby="cum-t"><h3 id="cum-t">${esc(R.metas_titulo)}</h3>
    <ol class="metas__lista">${Object.entries(R.metas).map(([k, m]) => `<li data-c-meta="${k}"><span class="meta__ico" aria-hidden="true"></span><span><b>${inline(m.titulo)}</b><br>${inline(m.como)}</span></li>`).join('')}</ol></section>
  <section class="reto transferencia" aria-labelledby="cut-t"><h3 id="cut-t">${esc(R.otro.titulo)}</h3><p>${inline(R.otro.pregunta)}</p>
    <details class="transferencia__resp"><summary>${esc(R.otro.ver)}</summary>${R.otro.respuesta.map((p) => `<p>${inline(p)}</p>`).join('')}${enlaces(fuenteDe(R.otro.hechos || []))}</details></section>
  </div>
</details>`;
  return { izq, der, abajo, tabla: `${tablaUps}\n${tabla}`, cero, retos };
}

// El HTML de «Enchúfalo»: los controles (izquierda), las lecturas con el calor de cada breaker (derecha), la bitácora
// del tablero (abajo), la tabla de cada caso (se lee sin JavaScript), lo explicado desde cero y los retos.
function htmlEnchufar(D, t, inline, H, fuenteDe, enlaces, V) {
  const I = D.inicial;
  const btns = (attr, lista, nombre, sel, clase = '') => lista.map((id) => `<button type="button" class="${clase}" data-e-${attr}="${id}" aria-pressed="${id === sel}" disabled>${nombre(id)}</button>`).join('');
  const campo = (l, ayuda, cuerpo) => `<fieldset class="campo"><legend class="campo__l">${esc(l)}</legend>${cuerpo}${ayuda ? `<small>${inline(ayuda)}</small>` : ''}</fieldset>`;
  const izq = `<section class="mando correr enchufar" data-correr aria-labelledby="en-t">
  <h2 id="en-t" class="correr__t">${esc(t.titulo)}</h2>
  ${campo(t.l_instalacion, t.ayuda_instalacion, `<div class="lista__b enchufar__casos">${btns('instalacion', Object.keys(D.instalaciones), (id) => `<b>${inline(t.instalaciones[id].corto)}</b><small>${inline(t.instalaciones[id].linea)}</small>`, I.instalacion)}</div>`)}
  ${campo(t.l_gpus, t.ayuda_gpus, `<div class="seg">${btns('gpus', Object.keys(D.gpus), (id) => inline(t.gpus[id]), I.gpus)}</div>`)}
  ${campo(t.l_carga, t.ayuda_carga, `<div class="seg">${btns('carga', Object.keys(D.cargas), (id) => inline(t.cargas[id]), I.carga)}</div>`)}
  <p class="enchufar__acciones"><button type="button" class="btn btn--falla" data-e-accion="tumbar" disabled>${esc(t.tumbar_ini)}</button><button type="button" class="btn" data-e-accion="prender" disabled hidden>${esc(t.prender)}</button></p>
  ${campo(t.l_reloj, t.ayuda_reloj, `<div class="seg enchufar__reloj">${[0, 1, 10, 60, 600].map((v) => `<button type="button" data-e-vel="${v}" aria-pressed="${v === 0}" disabled>${v ? `×${v}` : '⏸'}</button>`).join('')}</div><p class="enchufar__hora">${esc(t.l_hora)} <b data-e-reloj>0:00:00</b></p>`)}
  <p class="sinjs">${esc(t.sin_js)}</p>
</section>`;
  const lectura = (k, l, m) => `<div class="lectura" data-e-lect="${k}"><span class="lectura__l">${esc(l)}</span><b class="lectura__v" data-valor>—</b><span class="lectura__m" data-meta>${m ? inline(m) : ''}</span></div>`;
  const der = `<section class="lecturas correr__lect" aria-labelledby="enl-t">
  <h2 id="enl-t" class="lista__h">${esc(t.lecturas)}</h2>
  <p class="correr__cabe" data-e-frase aria-live="polite"></p>
  <div class="lecturas__grid">${lectura('c0', t.circuitos.pared, '')}${lectura('c1', t.circuitos.b, '')}${lectura('fuentes', t.l_fuentes, '')}${lectura('servidor', t.l_servidor, '')}</div>
  ${['pared', 'a', 'b'].map((id) => `<div class="calor" data-e-calor="${id}" hidden><p class="calor__t" data-e-calor-t></p><div class="calor__barra"><i></i></div></div>`).join('')}
</section>`;
  const abajo = `<section class="pantalla correr__pantalla enchufar__pantalla" aria-labelledby="enp-t">
  <div class="pantalla__barra"><span class="pantalla__luces" aria-hidden="true"><i></i><i></i><i></i></span><h2 id="enp-t">${esc(t.bitacora.titulo)}</h2></div>
  <div class="pantalla__cuerpo"><ol class="bitacora" data-e-bitacora aria-live="polite"><li>${inline(t.bitacora.sin_js)}</li></ol></div>
</section>`;
  // la tabla de cada caso (sin JavaScript se lee igual): las tarjetas elegidas, cada carga, cada instalación
  const celda = (i, c) => {
    const r = EL.conectar(D, { instalacion: i, gpus: I.gpus, carga: c });
    const sinUno = EL.aguantaSinUno(D, { instalacion: i, gpus: I.gpus, carga: c });
    const peor = r.circuitos.reduce((a, x) => (x.pct > a.pct ? x : a));
    const td = EL.tiempoDisparo(D, peor.veces, peor.curva);
    const mal = peor.pct > 100 || sinUno === false;
    const nota = peor.pct > 100 ? (Number.isFinite(td.max) ? t.tabla.se_bota.replace('{min}', tiempoTxt(td.min)).replace('{max}', tiempoTxt(td.max)) : t.tabla.puede) : !peor.regla ? t.tabla.regla : sinUno === false ? t.tabla.mentira : sinUno ? t.tabla.aguanta : t.tabla.bien;
    return `<td class="${mal ? 'no-cumple' : 'cumple'}">${fmt(peor.amp, 1)} A · ${int(peor.pct)} %<br><small>${inline(nota)}</small></td>`;
  };
  const tabla = `<section class="seccion" id="cada-caso" aria-labelledby="cc-t">
  <h2 id="cc-t">${esc(t.tabla.titulo)}</h2>
  <p>${inline(t.tabla.intro)}</p>
  <div class="tabla-envoltura"><table class="tabla tabla--enchufar"><thead><tr><th>${esc(t.tabla.instalacion)}</th>${Object.keys(D.cargas).map((c) => `<th>${esc(t.cargas[c])}<small>${esc(V[`w_${I.gpus}_${c}`])}</small></th>`).join('')}</tr></thead><tbody>${Object.keys(D.instalaciones).map((i) => `<tr><th scope="row">${inline(t.instalaciones[i].corto)}</th>${Object.keys(D.cargas).map((c) => celda(i, c)).join('')}</tr>`).join('')}</tbody></table></div>
  <p class="nota">${inline(t.tabla.nota)}</p>
</section>`;
  // las curvas de los breakers, en una tabla (los puntos leídos de la gráfica del fabricante)
  const ks = Object.keys(D.curvas), filasV = [...new Set(ks.flatMap((k) => D.curvas[k].puntos.map((p) => p.veces)))].sort((a, b) => a - b);
  const curva = `<section class="seccion" id="la-curva" aria-labelledby="cu-t">
  <h2 id="cu-t">${esc(t.curva.titulo)}</h2>
  <p>${inline(t.curva.intro)}</p>
  <div class="tabla-envoltura"><table class="tabla tabla--curva"><thead><tr><th>${esc(t.curva.veces)}</th>${ks.map((k) => `<th>${inline(t.curva.nombres[k])}</th>`).join('')}</tr></thead><tbody>${filasV.map((x) => `<tr><td>${int(x * 100)} %</td>${ks.map((k) => { const p = D.curvas[k].puntos.find((q) => q.veces === x); return `<td>${p ? esc(D.textoBanda(p)) : '—'}</td>`; }).join('')}</tr>`).join('')}<tr><td>${esc(t.curva.instantaneo)}</td>${ks.map((k) => `<td>${esc(V[`${k}_inst`])}</td>`).join('')}</tr></tbody></table></div>
  <p>${inline(t.curva.cierre)}</p>
  ${enlaces(fuenteDe(ks.map((k) => D.curvas[k].hecho).concat(t.curva.hechos || [])))}
</section>`;
  const cero = `<details class="tarjeta plegable" id="desde-cero"><summary>${esc(t.cero.titulo)}</summary>${t.cero.bloques.map((b) => `<h3>${inline(b.titulo)}</h3>${b.parrafos.map((p) => `<p>${inline(p)}</p>`).join('')}`).join('')}${enlaces(fuenteDe(t.cero.hechos || []))}</details>`;
  const R = t.retos;
  const retos = `<details class="tarjeta retos" id="retos">
  <summary><span class="retos__t">${esc(R.titulo)} <span class="chip">${esc(R.opcional)}</span></span><span class="metas__n" data-e-metas-n>${esc(R.contador.replace('{n}', '0').replace('{total}', String(Object.keys(R.metas).length)))}</span></summary>
  <p class="retos__bajada">${inline(R.bajada)}</p>
  <div class="retos__grid retos__grid--2">
  <section class="reto apuesta" aria-labelledby="ena-t"><h3 id="ena-t">${esc(R.apuesta.titulo)}</h3><p>${inline(R.apuesta.pregunta)}</p>
    <p class="seg">${Object.entries(R.apuesta.opciones).map(([k, l]) => `<button type="button" data-e-apuesta="${k}" aria-pressed="false" disabled>${esc(l)}</button>`).join('')}</p>
    <div data-e-apuesta-res hidden><p data-e-apuesta-v></p><p>${inline(R.apuesta.explica)}</p></div></section>
  <section class="reto metas" aria-labelledby="enm-t"><h3 id="enm-t">${esc(R.metas_titulo)}</h3>
    <ol class="metas__lista">${Object.entries(R.metas).map(([k, m]) => `<li data-e-meta="${k}"><span class="meta__ico" aria-hidden="true"></span><span><b>${inline(m.titulo)}</b><br>${inline(m.como)}</span></li>`).join('')}</ol></section>
  <section class="reto transferencia" aria-labelledby="ent-t"><h3 id="ent-t">${esc(R.otro.titulo)}</h3><p>${inline(R.otro.pregunta)}</p>
    <details class="transferencia__resp"><summary>${esc(R.otro.ver)}</summary>${R.otro.respuesta.map((p) => `<p>${inline(p)}</p>`).join('')}${enlaces(fuenteDe(R.otro.hechos || []))}</details></section>
  </div>
</details>`;
  return { izq, der, abajo, tabla: `${tabla}\n${curva}`, cero, retos };
}

// El HTML de «Córrele un modelo»: los controles (panel izquierdo), las lecturas con la barra de memoria y la ficha de la
// Jetson (derecho), la pantalla (abajo), la tabla de lo que corre en cada Jetson (se lee sin JavaScript), lo explicado
// desde cero y los retos (con «¿y si apilo varias?»). correr.js lo prende.
// los simuladores que reciben tus números de la calculadora (motor/precarga.mjs; visión tiene la suya en camaras.js)
const PRECARGA = new Set(['jetson', 'tu-compu', 'memoria-unificada', 'workstation', 'servidor-despacho', 'vision', 'modelo-gigante']);
function htmlCorrer(D, t, inline, H, fuenteDe, enlaces) {
  const esc2 = esc;
  const btns = (attr, lista, nombre, sel, extra = () => '') => lista.map((id) => `<button type="button" data-c-${attr}="${id}" aria-pressed="${id === sel}" disabled>${nombre(id)}${extra(id)}</button>`).join('');
  const I = D.inicial;
  const modelosJ = Object.keys(D.modelos).filter((m) => D.modelos[m].jetson);
  const campo = (l, ayuda, cuerpo, clase = '') => `<fieldset class="campo ${clase}"><legend class="campo__l">${esc2(l)}</legend>${cuerpo}${ayuda ? `<small>${inline(ayuda)}</small>` : ''}</fieldset>`;
  const izq = `<section class="mando correr" data-correr aria-labelledby="cr-t">
  <h2 id="cr-t" class="correr__t">${esc2(t.titulo)}</h2>
  <div class="precarga" data-precarga hidden></div>
  ${campo(t.l_jetson, t.ayuda_jetson, `<div class="lista__b correr__jetsons">${btns('jetson', Object.keys(D.jetsons), (id) => inline(t.jetsons[id].corto), I.jetson)}</div>`)}
  ${campo(t.l_modelo, t.ayuda_modelo, `<div class="lista__b">${btns('modelo', modelosJ, (id) => inline(t.modelos[id]), I.modelo)}</div>`)}
  ${campo(t.l_formato, t.ayuda_formato, `<div class="seg">${btns('formato', Object.keys(D.formatos), (id) => esc2(t.formatos[id]), I.formato)}</div>`)}
  ${campo(t.l_almacen, t.ayuda_almacen, `<div class="seg">${btns('almacen', Object.keys(D.almacenes), (id) => esc2(t.almacenes[id]), I.almacen)}</div>`)}
  ${campo(t.l_escritorio, t.ayuda_escritorio, `<div class="seg">${btns('escritorio', ['si', 'no'], (id) => esc2(id === 'si' ? t.escritorio_si : t.escritorio_no), I.escritorio ? 'si' : 'no')}</div>`)}
  ${campo(t.l_contexto, t.ayuda_contexto, `<div class="seg">${btns('contexto', D.contextos.map(String), (id) => int(Number(id)), String(I.contexto))}</div>`)}
  <button type="button" class="btn btn--primario btn--grande" data-c-accion="preguntar" disabled>${esc2(t.preguntar)}</button>
  <p class="sinjs">${esc2(t.sin_js)}</p>
</section>`;
  const der = `<section class="lecturas correr__lect" aria-labelledby="crl-t">
  <h2 id="crl-t" class="lista__h">${esc2(t.lecturas)}</h2>
  <div class="membar" data-c-mem aria-hidden="true">${['sistema', 'escritorio', 'pesos', 'kv'].map((k) => `<i class="membar__${k}"></i>`).join('')}</div>
  <p class="membar__ley">${['sistema', 'escritorio', 'pesos', 'kv', 'libre'].map((k) => `<span class="membar__l membar__l--${k}"><i aria-hidden="true"></i>${esc2(t.mem[k])} <b data-c-memv="${k}"></b></span>`).join('')}</p>
  <p class="correr__cabe" data-c-cabe aria-live="polite"></p>
  <div class="lecturas__grid">
    <div class="lectura" data-c-lect="tok_s"><span class="lectura__l">${esc2(t.l_tok_s)}</span><b class="lectura__v" data-valor>—</b><span class="lectura__m" data-c-fuente></span></div>
    <div class="lectura" data-c-lect="carga"><span class="lectura__l">${esc2(t.l_carga)}</span><b class="lectura__v" data-valor>—</b><span class="lectura__m">${inline(t.l_carga_m)}</span></div>
    <div class="lectura" data-c-lect="techo"><span class="lectura__l">${esc2(t.l_techo)}</span><b class="lectura__v" data-valor>—</b><span class="lectura__m">${inline(t.l_techo_m)}</span></div>
    <div class="lectura" data-c-lect="pesos"><span class="lectura__l">${esc2(t.l_pesos)}</span><b class="lectura__v" data-valor>—</b><span class="lectura__m">${inline(t.l_pesos_m)}</span></div>
  </div>
</section>
<section class="correr__ficha" aria-labelledby="crf-t"><h2 id="crf-t" class="lista__h">${esc2(t.ficha_titulo)}</h2>${Object.entries(D.jetsons).map(([id, j]) => `<div data-c-ficha="${id}"${id === I.jetson ? '' : ' hidden'}><p class="correr__fn">${inline(t.jetsons[id].nombre)}</p><dl class="correr__dl">${j.hechos.map((h) => `<div><dt>${esc2(tr(H[h], 'dato'))}</dt><dd>${esc2(H[h].unidad ? `${tr(H[h], 'valor')} ${tr(H[h], 'unidad')}` : tr(H[h], 'valor'))}</dd></div>`).join('')}</dl>${enlaces(fuenteDe(j.hechos))}</div>`).join('')}</section>`;
  const abajo = `<section class="pantalla correr__pantalla" aria-labelledby="crp-t">
  <div class="pantalla__barra"><span class="pantalla__luces" aria-hidden="true"><i></i><i></i><i></i></span><h2 id="crp-t">${esc2(t.pantalla.titulo)}</h2><span class="pantalla__estado" data-c-estado></span></div>
  <div class="correr__carga" data-c-carga hidden><i></i></div>
  <div class="pantalla__cuerpo" data-c-cuerpo>
    <p class="pantalla__tu"><b>${esc2(t.pantalla.tu)}</b> ${esc2(t.pantalla.pregunta)}</p>
    <p class="pantalla__resp" data-c-resp aria-live="off">${inline(t.pantalla.sin_js)}</p>
  </div>
</section>`;
  // la tabla de lo que corre en cada Jetson (sin JavaScript se lee igual): INT4, con el escritorio, el contexto inicial
  const celda = (jid, mid) => {
    const est = { jetson: jid, modelo: mid, formato: I.formato, almacen: I.almacen, escritorio: true, contexto: I.contexto };
    const r = JM.correr(D, est);
    if (!r.memoria.cabe) return `<td class="no-cumple">${esc2(t.tabla.no_cabe)}</td>`;
    const v = r.velocidad;
    return `<td class="cumple">${fmt(v.tok_s, v.tok_s < 10 ? 1 : 0)} <small>tok/s</small><br><span class="fuente fuente--${v.fuente === 'medido' ? 'medido' : 'herramienta'}">${esc2(t.fuentes[v.fuente])}</span></td>`;
  };
  const tabla = `<section class="seccion" id="que-corre" aria-labelledby="qc-t">
  <h2 id="qc-t">${esc2(t.tabla.titulo)}</h2>
  <p>${inline(t.tabla.intro)}</p>
  <div class="tabla-envoltura"><table class="tabla tabla--correr"><thead><tr><th>${esc2(t.tabla.modelo)}</th>${Object.keys(D.jetsons).map((j) => `<th>${inline(t.jetsons[j].corto)}</th>`).join('')}</tr></thead><tbody>${Object.keys(D.modelos).map((m) => `<tr><th scope="row">${inline(t.modelos[m])}<small>${esc2(t.tabla.pesos)} ${esc2(JM.pesosGB(D.modelos[m], D.formatos[I.formato]) >= 10 ? fmt(JM.pesosGB(D.modelos[m], D.formatos[I.formato]), 0) : fmt(JM.pesosGB(D.modelos[m], D.formatos[I.formato]), 1))} GB</small></th>${Object.keys(D.jetsons).map((j) => celda(j, m)).join('')}</tr>`).join('')}</tbody></table></div>
  <p class="nota">${inline(t.tabla.nota)}</p>
  ${enlaces(fuenteDe(D.medidas.map((x) => x.hecho)))}
</section>`;
  const cero = `<details class="tarjeta plegable" id="desde-cero"><summary>${esc2(t.cero.titulo)}</summary>${t.cero.bloques.map((b) => `<h3>${inline(b.titulo)}</h3>${b.parrafos.map((p) => `<p>${inline(p)}</p>`).join('')}`).join('')}</details>`;
  // los retos (opcionales y plegados): las metas y «¿y si apilo varias?»
  const R = t.retos, A = D.apilar;
  const modelosA = Object.keys(D.modelos).filter((m) => D.modelos[m].apilar);
  const retos = `<details class="tarjeta retos" id="retos" data-c-retos>
  <summary><span class="retos__t">${esc2(R.titulo)} <span class="chip">${esc2(R.opcional)}</span></span><span class="metas__n" data-c-metas-n>${esc2(R.contador.replace('{n}', '0').replace('{total}', String(Object.keys(R.metas).length)))}</span></summary>
  <p class="retos__bajada">${inline(R.bajada)}</p>
  <div class="retos__grid retos__grid--2">
  <section class="reto metas" aria-labelledby="crm-t"><h3 id="crm-t">${esc2(R.metas_titulo)}</h3>
    <ol class="metas__lista">${Object.entries(R.metas).map(([k, m]) => `<li data-c-meta="${k}"><span class="meta__ico" aria-hidden="true"></span><span><b>${inline(m.titulo)}</b><br>${inline(m.como)}</span></li>`).join('')}</ol></section>
  <section class="reto apilar" id="apilar" aria-labelledby="ap-t" data-c-apilar><h3 id="ap-t">${esc2(R.apilar.titulo)}</h3>
    <p>${inline(R.apilar.pregunta)}</p>
    ${campo(R.apilar.l_jetson, '', `<div class="lista__b correr__jetsons">${btns('a-jetson', Object.keys(D.jetsons), (id) => inline(t.jetsons[id].corto), A.inicial.jetson)}</div>`)}
    ${campo(R.apilar.l_n, '', `<div class="seg">${btns('a-n', Array.from({ length: A.n_max }, (_, k) => String(k + 1)), (id) => id, String(A.inicial.n))}</div>`)}
    ${campo(R.apilar.l_modelo, '', `<div class="lista__b">${btns('a-modelo', modelosA, (id) => inline(t.modelos[id]), A.inicial.modelo)}</div>`)}
    <div class="apilar__dibujo" data-c-a-dibujo aria-hidden="true"></div>
    <p class="apilar__res" data-c-a-res aria-live="polite">${inline(R.apilar.sin_js)}</p>
    <details class="transferencia__resp"><summary>${esc2(R.apilar.ver)}</summary>${R.apilar.explica.map((p) => `<p>${inline(p)}</p>`).join('')}</details>
  </section>
  </div>
</details>`;
  return { izq, der, abajo, tabla, cero, retos };
}

// ================================================================ «Tu compu» y «La caja de memoria unificada»
// Convierte la sección «caja» del equipo (que solo nombra hechos y GPUs de gpus.json) en los números de motor/caja.mjs
// y agrega a V los marcadores que salen de cuentas (el offload del 8B en la RTX 2060, la mitad, lo que tarda en leer el
// 32B del despacho en cada caja…). Falla si un hecho no existe o si un texto falta.
function cajaDe(sim, eq, H, V) {
  const t = T.simuladores[sim.id].correr;
  if (!t) fail(`simuladores.${sim.id}.correr no existe`);
  const D = datosCaja(eq, datos.gpus, miCompu);
  for (const [k, lista] of [['equipos', D.equipos], ['modelos', D.modelos], ['formatos', D.formatos], ...(D.unificada ? [] : [['rams', D.rams]])]) for (const id of Object.keys(lista)) if (!t[k] || !t[k][id]) fail(`simuladores.${sim.id}.correr.${k}.${id} no existe`);
  for (const k of Object.keys(t.retos.metas)) if (!(eq.caja.metas || []).includes(k)) fail(`simuladores.${sim.id}.correr.retos.metas.${k} no está en caja.metas`);
  const gbF = (x) => `${x >= 10 ? fmt(x, 0) : fmt(x, 1)} GB`, tokS = (x) => fmt(x, x < 10 ? 1 : 0), seg = (s) => (s >= 90 ? `${fmt(s / 60, 1)} min` : `${fmt(s, s < 10 ? 1 : 0)} s`);
  const I = D.inicial, X = eq.caja.cuentas || {};
  D.tg_hechos = eq.caja.equipos.map((e) => (e.como ? e.como.tg : e.tg));
  const base = (o) => ({ ...I, ...o });
  // los pesos de cada modelo en cada formato, y el KV del contexto inicial
  for (const [mid, m] of Object.entries(D.modelos)) {
    for (const [fid, f] of Object.entries(D.formatos)) V[`pesos_${mid}_${fid}`] = gbF(CJ.pesosGB(m, f));
    V[`kv_${mid}`] = gbF(CJ.kvGB(m, I.contexto)); V[`capas_${mid}`] = int(m.capas);
  }
  // la eficiencia medida de cada máquina (de su llama-bench) y su velocidad de lectura con el modelo de referencia
  for (const [id0, e] of Object.entries(D.equipos)) {
    const id = id0.replace(/-/g, '_'), bw = D.unificada ? e.mem_bw : e.vram_bw;
    V[`ef_${id}`] = `${int(100 * CJ.eficiencia(e.tg, bw, D.ref.gb))} %`;
    if (!D.unificada) { V[`x16_${id}`] = `${fmt(e.pcie.x16, 1)} GB/s`; V[`x4_${id}`] = `${fmt(e.pcie.x4, 1)} GB/s`; }
  }
  V.ref_gb = `${fmt(D.ref.gb, 2)} GB`;
  // los formatos: cuánto pesa Q2_K menos que Q4_K_M y cuánto escribe más rápido (de la tabla de llama-quantize)
  if (D.formatos.q2k) { V.q2_menos = `${int(100 * (1 - D.formatos.q2k.bits / D.formatos.q4km.bits))} %`; V.q2_mas = `${int(100 * ((D.formatos.q2k.k * D.formatos.q4km.bits) / D.formatos.q2k.bits - 1))} %`; }
  V.op_offload_corto = U('op_offload', {});
  // el contexto más chico donde cabe el prompt del despacho (con 4,096 no cabe ni con un solo lugar)
  const ctxLargo = D.contextos.find((c) => c >= D.prompts.largo);
  V.contexto_largo = int(ctxLargo);
  V.contexto = int(I.contexto); V.prompt_largo = int(D.prompts.largo); V.prompt_corto = int(D.prompts.corto);
  if (!D.unificada) {
    V.ef_cpu = `${int(100 * CJ.eficiencia(D.cpu.tg, D.cpu.bw, D.cpu.gb))} %`;
    // el offload que pedía el plan, recalculado: el 8B en Q4_K_M en la máquina de X.offload, todo en la GPU, la mitad y todo en la RAM
    const O = X.offload, L = D.modelos[O.modelo].capas;
    const v = (capas) => CJ.correr(D, base({ ...O, capas })).escribir.tok_s;
    V.offload_todo = tokS(v(L)); V.offload_mitad = tokS(v(Math.round(L / 2))); V.offload_cpu = tokS(v(0));
    V.offload_capas_mitad = int(Math.round(L / 2));
    const md = CJ.mitad(D, base(O));
    V.mitad_capas = int(md.capas_ram); V.mitad_de = int(L); V.mitad_pct = `${int((100 * md.capas_ram) / L)} %`;
    // el derrame: el 8B en Q8_0 en la tarjeta de X.derrame, todo en la GPU, en Windows
    const R = X.derrame, rD = CJ.correr(D, base({ ...R, capas: D.modelos[R.modelo].capas }));
    V.derrame_gb = gbF(rD.memoria.derrame); V.derrame_tok_s = tokS(rD.escribir.tok_s);
    const capasOk = (() => { for (let n = D.modelos[R.modelo].capas; n >= 0; n--) { const r = CJ.correr(D, base({ ...R, capas: n, so: 'linux' })); if (r.arranca.ok) return { n, r }; } return null; })();
    V.derrame_capas_ok = int(capasOk.n); V.derrame_offload_tok_s = tokS(capasOk.r.escribir.tok_s);
    // -np: el lugar de cada conversación
    V.np_lugar = int(Math.floor(ctxLargo / X.np.np)); V.np_n = int(X.np.np);
    // la ranura: la carga en x16 y en x4 (ya en caché), y que escribir no cambia
    const P = X.ranura, r16 = CJ.correr(D, base({ ...P, ranura: 'x16' })), r4 = CJ.correr(D, base({ ...P, ranura: 'x4' }));
    V.ranura_tok_s = tokS(r16.escribir.tok_s); V.ranura_cache_x16 = seg(r16.carga.cache); V.ranura_cache_x4 = seg(r4.carga.cache);
    V.ranura_primera_x16 = seg(r16.carga.primera); V.ranura_primera_x4 = seg(r4.carga.primera);
    const ro16 = CJ.correr(D, base({ ...P, capas: Math.round(D.modelos[P.modelo].capas / 2), prompt: D.prompts.largo, contexto: ctxLargo, ranura: 'x16' })), ro4 = CJ.correr(D, base({ ...P, capas: Math.round(D.modelos[P.modelo].capas / 2), prompt: D.prompts.largo, contexto: ctxLargo, ranura: 'x4' }));
    V.ranura_ttft_x16 = seg(ro16.leer.s); V.ranura_ttft_x4 = seg(ro4.leer.s);
    V.disco = `${fmt(D.disco_gbs, 1)} GB/s`;
  } else {
    // el 32B del despacho en cada caja: cuánto tarda en leer el prompt largo y a cuánto escribe
    const Q = X.despacho;
    for (const id of Object.keys(D.equipos)) {
      const r = CJ.correr(D, base({ ...Q, equipo: id, prompt: D.prompts.largo, contexto: ctxLargo }));
      const k = id.replace(/-/g, '_'); V[`ttft32_${k}`] = r.leer ? seg(r.leer.s) : '—'; V[`tok32_${k}`] = r.escribir ? tokS(r.escribir.tok_s) : '—';
    }
    for (const [id, e] of Object.entries(D.equipos)) V[`limite_${id.replace(/-/g, '_')}`] = gbF(e.limite_gb);
  }
  return D;
}

// El HTML de «Tu compu» y de «La caja»: los controles (panel izquierdo), la memoria y las lecturas (derecho), la
// pantalla (abajo), la tabla de lo que corre (se lee sin JavaScript), lo explicado desde cero, «mide tu máquina» y los
// retos. caja.js lo prende.
function htmlCaja(D, t, inline, H, fuenteDe, enlaces, V) {
  const U = D.unificada, I = D.inicial;
  const btns = (attr, lista, nombre, sel) => lista.map((id) => `<button type="button" data-k-${attr}="${id}" aria-pressed="${String(id) === String(sel)}" disabled>${nombre(id)}</button>`).join('');
  const campo = (l, ayuda, cuerpo) => `<fieldset class="campo"><legend class="campo__l">${esc(l)}</legend>${cuerpo}${ayuda ? `<small>${inline(ayuda)}</small>` : ''}</fieldset>`;
  const L0 = D.modelos[I.modelo].capas;
  const izq = `<section class="mando correr caja" data-correr aria-labelledby="cj-t">
  <h2 id="cj-t" class="correr__t">${esc(t.titulo)}</h2>
  <div class="precarga" data-precarga hidden></div>
  ${campo(t.l_equipo, t.ayuda_equipo, `<div class="lista__b correr__jetsons">${btns('equipo', Object.keys(D.equipos), (id) => inline(t.equipos[id].corto), I.equipo)}</div>`)}
  ${campo(t.l_modelo, t.ayuda_modelo, `<div class="lista__b">${btns('modelo', Object.keys(D.modelos), (id) => inline(t.modelos[id]), I.modelo)}</div>`)}
  ${campo(t.l_formato, t.ayuda_formato, `<div class="seg">${btns('formato', Object.keys(D.formatos), (id) => esc(t.formatos[id]), I.formato)}</div>`)}
  ${U ? '' : `<div class="campo"><span class="campo__l" id="cj-capas-l">${esc(t.l_capas)}</span><input type="range" data-k-capas aria-labelledby="cj-capas-l" min="0" max="${L0}" step="1" value="${L0}" disabled><b class="caja__capas" data-k-capas-v>${esc(t.vivo.capas_v.replace('{n}', String(L0)).replace('{L}', String(L0)).replace('{ram}', '0'))}</b><small>${inline(t.ayuda_capas)}</small></div>
  ${campo(t.l_ram, t.ayuda_ram, `<div class="seg">${btns('ram', Object.keys(D.rams), (id) => esc(t.rams[id]), I.ram)}</div>`)}
  ${campo(t.l_ranura, t.ayuda_ranura, `<div class="seg">${btns('ranura', ['x16', 'x4'], (id) => esc(t.ranuras[id]), I.ranura)}</div>`)}
  ${campo(t.l_so, t.ayuda_so, `<div class="seg">${btns('so', ['windows', 'linux'], (id) => esc(t.so[id]), I.so)}</div>`)}`}
  ${campo(t.l_contexto, t.ayuda_contexto, `<div class="seg">${btns('contexto', D.contextos, (id) => int(Number(id)), I.contexto)}</div>`)}
  ${U ? '' : `${campo(t.l_np, t.ayuda_np, `<div class="seg">${btns('np', [1, 4], (id) => `-np ${id}`, I.np)}</div>`)}
  ${campo(t.l_fuente, t.ayuda_fuente, `<div class="seg">${btns('fuente_w', D.fuentes, (w) => `${int(w)} W`, I.fuente_w)}</div>`)}`}
  ${campo(t.l_prompt, t.ayuda_prompt, `<div class="seg">${btns('prompt', [D.prompts.corto, D.prompts.largo], (id) => inline(t.prompts[id === D.prompts.corto ? 'corto' : 'largo']), I.prompt)}</div>`)}
  <button type="button" class="btn btn--primario btn--grande" data-k-accion="preguntar" disabled>${esc(t.preguntar)}</button>
  <p class="sinjs">${esc(t.sin_js)}</p>
</section>`;
  const barras = U ? ['reservado', 'pesos', 'kv'] : ['pesos', 'kv', 'bufer'];
  const der = `<section class="lecturas correr__lect" aria-labelledby="cjl-t">
  <h2 id="cjl-t" class="lista__h">${esc(t.lecturas)}</h2>
  <p class="caja__mem-t">${esc(U ? t.mem_titulo_u : t.mem_titulo)}</p>
  <div class="membar" data-k-mem aria-hidden="true">${barras.map((k) => `<i class="membar__${k}"></i>`).join('')}</div>
  <p class="membar__ley">${[...barras, 'libre', ...(U ? [] : ['derrame'])].map((k) => `<span class="membar__l membar__l--${k}"${k === 'derrame' ? ' hidden' : ''}><i aria-hidden="true"></i>${esc(t.mem[k])} <b data-k-memv="${k}"></b></span>`).join('')}</p>
  ${U ? '' : `<p class="caja__mem-t">${esc(t.ram_titulo)}</p><div class="caja__ram" data-k-rambar aria-hidden="true"><i></i></div><p class="membar__ley"><span data-k-ramv></span></p>`}
  <p class="correr__cabe" data-k-cabe aria-live="polite"></p>
  <div class="lecturas__grid">
    ${['tok_s', 'ttft', 'carga', U ? 'pesos' : 'fuente'].map((k) => `<div class="lectura" data-k-lect="${k}"><span class="lectura__l">${esc(t.l[k])}</span><b class="lectura__v" data-valor>—</b><span class="lectura__m" data-nota>${inline(t.l_m[k] || '')}</span></div>`).join('')}
  </div>
</section>
<section class="correr__ficha" aria-labelledby="cjf-t"><h2 id="cjf-t" class="lista__h">${esc(t.ficha_titulo)}</h2>${Object.entries(D.equipos).map(([id, e]) => `<div data-k-ficha="${id}"${id === I.equipo ? '' : ' hidden'}><p class="correr__fn">${inline(t.equipos[id].nombre)}</p><dl class="correr__dl">${e.ficha.map((h) => `<div><dt>${esc(tr(H[h], 'dato'))}</dt><dd>${esc(H[h].unidad ? `${tr(H[h], 'valor')} ${tr(H[h], 'unidad')}` : tr(H[h], 'valor'))}</dd></div>`).join('')}</dl>${enlaces(fuenteDe(e.ficha))}</div>`).join('')}</section>`;
  const abajo = `<section class="pantalla correr__pantalla" aria-labelledby="cjp-t">
  <div class="pantalla__barra"><span class="pantalla__luces" aria-hidden="true"><i></i><i></i><i></i></span><h2 id="cjp-t">${esc(t.pantalla.titulo)}</h2><span class="pantalla__estado" data-k-estado></span></div>
  <div class="correr__carga" data-k-carga hidden><i></i></div>
  <div class="pantalla__cuerpo" data-k-cuerpo>
    <p class="pantalla__tu"><b>${esc(t.pantalla.tu)}</b> ${esc(t.pantalla.pregunta)}</p>
    <p class="pantalla__resp" data-k-resp aria-live="off">${inline(t.pantalla.sin_js)}</p>
  </div>
</section>`;
  // la tabla de lo que corre (sin JavaScript se lee igual): cada modelo en el formato inicial, en cada máquina
  const celda = (eid, mid) => {
    const L = D.modelos[mid].capas;
    const ctxL = D.contextos.find((c) => c >= D.prompts.largo);
    const r = CJ.correr(D, { ...I, equipo: eid, modelo: mid, capas: L, prompt: D.prompts.largo, contexto: ctxL, so: 'linux' });
    if (r.arranca.ok) return `<td class="cumple">${fmt(r.escribir.tok_s, r.escribir.tok_s < 10 ? 1 : 0)} <small>tok/s</small>${r.leer ? `<br><small>${esc(t.tabla.lee)} ${r.leer.s >= 90 ? `${fmt(r.leer.s / 60, 1)} min` : `${fmt(r.leer.s, r.leer.s < 10 ? 1 : 0)} s`}</small>` : ''}</td>`;
    if (U) return `<td class="no-cumple">${esc(t.tabla.no_cabe)}</td>`;
    // no cabe: con cuántas capas en la GPU sí arranca, y a cuánto escribe así
    for (let n = L - 1; n >= 0; n--) { const q = CJ.correr(D, { ...I, equipo: eid, modelo: mid, capas: n, prompt: D.prompts.largo, contexto: ctxL, so: 'linux' }); if (q.arranca.ok) return `<td class="no-cumple">${esc(t.tabla.no_cabe)}<br><small>${esc(t.tabla.con_offload.replace('{n}', String(n)).replace('{L}', String(L)))} ${fmt(q.escribir.tok_s, q.escribir.tok_s < 10 ? 1 : 0)} tok/s</small></td>`; }
    return `<td class="no-cumple">${esc(t.tabla.no_cabe)}</td>`;
  };
  const tabla = `<section class="seccion" id="que-corre" aria-labelledby="cjq-t">
  <h2 id="cjq-t">${esc(t.tabla.titulo)}</h2>
  <p>${inline(t.tabla.intro)}</p>
  <div class="tabla-envoltura"><table class="tabla tabla--correr"><thead><tr><th>${esc(t.tabla.modelo)}</th>${Object.keys(D.equipos).map((e) => `<th>${inline(t.equipos[e].corto)}</th>`).join('')}</tr></thead><tbody>${Object.keys(D.modelos).map((m) => `<tr><th scope="row">${inline(t.modelos[m])}<small>${esc(t.tabla.pesos)} ${esc(V[`pesos_${m}_${I.formato}`])}</small></th>${Object.keys(D.equipos).map((e) => celda(e, m)).join('')}</tr>`).join('')}</tbody></table></div>
  <p class="nota">${inline(t.tabla.nota)}</p>
  ${enlaces(fuenteDe(D.tg_hechos))}
</section>`;
  const cero = `<details class="tarjeta plegable" id="desde-cero"><summary>${esc(t.cero.titulo)}</summary>${t.cero.bloques.map((b) => `<h3>${inline(b.titulo)}</h3>${b.parrafos.map((p) => `<p>${inline(p)}</p>`).join('')}`).join('')}${enlaces(fuenteDe(t.cero.hechos || []))}</details>`;
  // «mide tu máquina»: el hueco para tus propios números (content/banco/mi-compu.json) y los comandos
  const mio = t.mio ? `<details class="tarjeta plegable caja__mio" id="tu-maquina"><summary>${esc(t.mio.titulo)} <span class="chip chip--pendiente">${esc(D.mias && Object.keys(D.mias).length ? t.mio.chip_medido : t.mio.chip)}</span></summary>${t.mio.parrafos.map((p) => `<p>${inline(p)}</p>`).join('')}<pre class="caja__cmd"><code>${esc(t.mio.comandos.join('\n'))}</code></pre>${t.mio.despues.map((p) => `<p>${inline(p)}</p>`).join('')}</details>` : '';
  const R = t.retos;
  const retos = `<details class="tarjeta retos" id="retos">
  <summary><span class="retos__t">${esc(R.titulo)} <span class="chip">${esc(R.opcional)}</span></span><span class="metas__n" data-k-metas-n>${esc(R.contador.replace('{n}', '0').replace('{total}', String(Object.keys(R.metas).length)))}</span></summary>
  <p class="retos__bajada">${inline(R.bajada)}</p>
  <section class="reto metas" aria-labelledby="cjm-t"><h3 id="cjm-t">${esc(R.metas_titulo)}</h3>
    <ol class="metas__lista">${Object.entries(R.metas).map(([k, m]) => `<li data-k-meta="${k}"><span class="meta__ico" aria-hidden="true"></span><span><b>${inline(m.titulo)}</b><br>${inline(m.como)}</span></li>`).join('')}</ol></section>
  ${R.pregunta ? `<section class="reto transferencia"><h3>${esc(R.pregunta.titulo)}</h3><p>${inline(R.pregunta.texto)}</p><details class="transferencia__resp"><summary>${esc(R.pregunta.ver)}</summary>${R.pregunta.respuesta.map((p) => `<p>${inline(p)}</p>`).join('')}</details></section>` : ''}
</details>`;
  return { izq, der, abajo, tabla: `${tabla}\n${mio}`, cero, retos };
}

// «La workstation» (simulador 6): la sección «taller» del simulador en los números de motor/workstation.mjs (datosTaller)
// y, en V, los marcadores que salen de cuentas: réplicas contra TP=2, el cable con cada ranura, TP=3, la luz con 1 y 2
// GPUs de cada tarjeta, el microondas y el calor.
function tallerDe(sim, eq, H, V, otros) {
  const t = T.simuladores[sim.id].correr;
  if (!t) fail(`simuladores.${sim.id}.correr no existe`);
  const D = datosTaller(sim, eq, datos, otros);
  for (const [k, lista] of [['tarjetas', D.tarjetas], ['modelos', D.modelos], ['enlaces', D.enlaces], ['circuitos', D.circuitos]]) for (const id of Object.keys(lista)) if (!t[k] || !t[k][id]) fail(`simuladores.${sim.id}.correr.${k}.${id} no existe`);
  for (const k of Object.keys(t.retos.metas)) if (!(sim.taller.metas || []).includes(k)) fail(`simuladores.${sim.id}.correr.retos.metas.${k} no está en taller.metas`);
  const I = D.inicial, X = sim.taller.cuentas;
  const seg = (s) => `${fmt(s, s < 10 ? 2 : 1)} s`, tok = (x) => fmt(x, x < 10 ? 1 : 0), gb = (x) => `${fmt(x, x >= 10 ? 1 : 2)} GB`, amp = (a) => `${fmt(a, 1)} A`, pct = (p) => `${int(p)} %`;
  const base = (o) => ({ ...I, ...o });
  // réplicas contra TP=2: el despacho (Qwen3 32B) en las dos tarjetas de la torre, por la ranura de la WRX90E
  const R0 = X.replicas;
  const rep = WS.correr(D, base({ ...R0, modo: 'replicas' })), tp = WS.correr(D, base({ ...R0, modo: 'tp' }));
  Object.assign(V, { rep_lee: seg(rep.mejor.prefill_s), tp_lee: seg(tp.mejor.prefill_s), tp_calculo: seg(tp.mejor.calculo_s), tp_cable: seg(tp.mejor.cable_s),
    rep_tok: tok(rep.mejor.tok_s), tp_tok: tok(tp.mejor.tok_s), rep_caben: int(rep.caben), tp_caben: int(tp.caben), rep_caben_una: int(rep.reparto.mem.caben), b_ocho: int(D.conversaciones[D.conversaciones.length - 1]) });
  const rep8 = WS.correr(D, base({ ...R0, modo: 'replicas', conversaciones: D.conversaciones[D.conversaciones.length - 1] })), tp8 = WS.correr(D, base({ ...R0, modo: 'tp', conversaciones: D.conversaciones[D.conversaciones.length - 1] }));
  Object.assign(V, { rep8_tok: tok(rep8.mejor.tok_s), tp8_tok: tok(tp8.mejor.tok_s) });
  // el 70B: en una sola 5090 no cabe; con TP=2, sí
  const G7 = X.grande;
  const g1 = WS.correr(D, base({ ...G7, gpus: 1, modo: 'replicas' })), g2 = WS.correr(D, base({ ...G7, gpus: 2, modo: 'tp' }));
  Object.assign(V, { grande_pesos: gb(g1.reparto.mem.pesos_gb), grande_vram: `${int(D.tarjetas[G7.tarjeta].vram_gb)} GB`, grande_tp_caben: int(g2.caben), grande_tp_gpu: gb(g2.reparto.mem.pesos_gpu_gb) });
  if (g1.reparto.arranca.ok || !g2.reparto.arranca.ok) fail('taller.cuentas.grande: el modelo grande tendría que no caber en una y sí en dos');
  // el cable con cada ranura: lo que cruza en el prefill de TP=2 y lo que tarda
  for (const e of Object.keys(D.enlaces)) {
    const r = WS.correr(D, base({ ...R0, modo: 'tp', enlace: e }));
    V[`cable_${e}`] = seg(r.mejor.cable_s); V[`lee_${e}`] = seg(r.mejor.prefill_s); V[`enl_${e}`] = `${fmt(D.enlaces[e], 1)} GB/s`;
  }
  V.tp_gb = `${fmt(tp.mejor.bytes_prefill / 1e9, 2)} GB`; V.prompt = int(D.prompt); V.ar_mb = `${fmt(tp.mejor.bytes_ar / 1e6, 1)} MB`;
  // TP=3: cuántas cabezas tiene el modelo, y qué n sí las dividen
  const t3 = WS.reparto(D, base({ ...R0, gpus: 3, modo: 'tp' }));
  if (t3.arranca.ok) fail('taller: TP=3 tendría que no arrancar');
  V.cabezas = int(t3.mem.cabezas);
  V.tp3_rep_caben = int(WS.correr(D, base({ ...R0, gpus: 3, modo: 'replicas' })).caben);
  // la luz: cada tarjeta con 1 y con 2, en el contacto de la pared (con todo a fondo, como el presupuesto de la torre)
  for (const tid of Object.keys(D.tarjetas)) V[`vram_${tid}`] = `${int(D.tarjetas[tid].vram_gb)} GB`;
  V.alfa_us = `${int(D.calc.com.entradas.find((x) => x.id === 'a').valor)} µs`;
  V.divisores = Array.from({ length: 8 }, (_, i) => i + 1).filter((k) => t3.mem.cabezas % k === 0).join(', ');
  for (const tid of Object.keys(D.tarjetas)) for (const n of [1, 2, 3, 4]) {
    const l = WS.luz(D, base({ tarjeta: tid, gpus: n, circuito: 'pared', microondas: false })), ld = WS.luz(D, base({ tarjeta: tid, gpus: n, circuito: 'dedicado', microondas: false }));
    V[`w_${tid}_${n}`] = `${int(l.torre_w)} W`; V[`a_${tid}_${n}`] = amp(l.amp); V[`pct_${tid}_${n}`] = pct(l.pct); V[`ded_${tid}_${n}`] = pct(ld.pct); V[`fuente_${tid}_${n}`] = pct(l.fuente_pct);
  }
  V.limite_regla = amp(WS.luz(D, base({ circuito: 'pared' })).limite_regla_a);
  V.limite_regla_ded = amp(WS.luz(D, base({ circuito: 'dedicado' })).limite_regla_a);
  V.resto_w = `${int(D.resto_w)} W`; V.micro_w = `${int(D.microondas_w)} W`; V.micro_a = amp(D.microondas_w / (D.v * D.fp));
  // el microondas con una sola tarjeta de la torre: cuándo se bota (la banda de la curva y el medio que usa el simulador)
  const lm = WS.luz(D, base({ ...X.microondas, circuito: 'pared', microondas: true }));
  if (!Number.isFinite(lm.disparo.medio)) fail('taller.cuentas.microondas: con el microondas tendría que botarse');
  Object.assign(V, { micro_total_a: amp(lm.amp), micro_pct: pct(lm.pct), micro_min: tiempoTxt(lm.disparo.min), micro_max: tiempoTxt(lm.disparo.max), micro_medio: tiempoTxt(lm.disparo.medio) });
  // el calor: con turbinas pegadas, con ventiladores pegados y con la pasiva; y lo que tarda la copia que frena
  const fr = WS.correr(D, base({ ...X.apiladas, modo: 'tp' })), frR = WS.correr(D, base({ ...X.apiladas, modo: 'replicas' }));
  Object.assign(V, { frena_tp_lee: seg(fr.mejor.prefill_s), frena_rep_mejor: seg(frR.mejor.prefill_s), frena_rep_peor: seg(frR.peor.prefill_s), frena_x: fmt(D.frena, 0) });
  D.tablaTarjetas = Object.keys(D.tarjetas);
  return D;
}

// El HTML de «La workstation»: los controles (panel izquierdo), cada GPU y las lecturas (derecho), la pantalla (abajo),
// las tablas (se leen sin JavaScript), lo explicado desde cero y los retos. taller.js lo prende.
function htmlTaller(D, t, inline, H, fuenteDe, enlaces, V) {
  const I = D.inicial;
  const btns = (attr, lista, nombre, sel) => lista.map((id) => `<button type="button" data-w-${attr}="${id}" aria-pressed="${String(id) === String(sel)}" disabled>${nombre(id)}</button>`).join('');
  const campo = (l, ayuda, cuerpo, extra = '') => `<fieldset class="campo"${extra}><legend class="campo__l">${esc(l)}</legend>${cuerpo}${ayuda ? `<small>${inline(ayuda)}</small>` : ''}</fieldset>`;
  const izq = `<section class="mando correr taller" data-correr aria-labelledby="ws-t">
  <h2 id="ws-t" class="correr__t">${esc(t.titulo)}</h2>
  <div class="precarga" data-precarga hidden></div>
  ${campo(t.l_tarjeta, t.ayuda_tarjeta, `<div class="lista__b correr__jetsons">${btns('tarjeta', Object.keys(D.tarjetas), (id) => inline(t.tarjetas[id].corto), I.tarjeta)}</div>`)}
  ${campo(t.l_gpus, t.ayuda_gpus, `<div class="seg">${btns('gpus', [1, 2, 3], (n) => String(n), I.gpus)}</div>`)}
  ${campo(t.l_posicion, t.ayuda_posicion, `<div class="seg">${btns('posicion', ['separadas', 'pegadas'], (id) => esc(t.posiciones[id]), I.posicion)}</div>`, ' data-w-solo2')}
  ${campo(t.l_modelo, t.ayuda_modelo, `<div class="lista__b">${btns('modelo', Object.keys(D.modelos), (id) => inline(t.modelos[id]), I.modelo)}</div>`)}
  ${campo(t.l_modo, t.ayuda_modo, `<div class="seg">${btns('modo', ['replicas', 'tp'], (id) => esc(t.modos[id]), I.modo)}</div>`)}
  ${campo(t.l_enlace, t.ayuda_enlace, `<div class="lista__b">${btns('enlace', Object.keys(D.enlaces), (id) => esc(t.enlaces[id]), I.enlace)}</div>`)}
  ${campo(t.l_conversaciones, t.ayuda_conversaciones, `<div class="seg">${btns('conversaciones', D.conversaciones, (n) => String(n), I.conversaciones)}</div>`)}
  ${campo(t.l_circuito, t.ayuda_circuito, `<div class="seg">${btns('circuito', Object.keys(D.circuitos), (id) => esc(t.circuitos[id]), I.circuito)}</div>`)}
  <div class="taller__acciones">
    <button type="button" class="btn btn--primario btn--grande" data-w-accion="preguntar" disabled>${esc(t.preguntar)}</button>
    <button type="button" class="btn btn--grande" data-w-accion="microondas" disabled>${esc(t.microondas)}</button>
    <button type="button" class="btn" data-w-accion="breaker" hidden>${esc(t.subir_breaker)}</button>
  </div>
  <p class="sinjs">${esc(t.sin_js)}</p>
</section>`;
  const der = `<section class="lecturas correr__lect" aria-labelledby="wsl-t">
  <h2 id="wsl-t" class="lista__h">${esc(t.lecturas)}</h2>
  <p class="correr__cabe" data-w-frase aria-live="polite">${inline(t.frase_inicial)}</p>
  <div class="taller__gpus" data-w-cadagpu></div>
  <div class="lecturas__grid">
    ${['tok_s', 'lee', 'caben', 'circuito', 'fuente', 'cable'].map((k) => `<div class="lectura" data-w-lect="${k}"><span class="lectura__l">${esc(t.l[k])}</span><b class="lectura__v" data-valor>—</b><span class="lectura__m" data-nota>${inline(t.l_m[k] || '')}</span></div>`).join('')}
  </div>
  <div class="taller__breaker" data-w-breaker hidden><span>${esc(t.breaker_t)}</span><i><b></b></i><small data-w-breaker-n></small></div>
</section>
<section class="correr__ficha" aria-labelledby="wsf-t"><h2 id="wsf-t" class="lista__h">${esc(t.ficha_titulo)}</h2>${Object.entries(D.tarjetas).map(([id, x]) => `<div data-w-ficha="${id}"${id === I.tarjeta ? '' : ' hidden'}><p class="correr__fn">${inline(t.tarjetas[id].nombre)}</p><p>${inline(t.tarjetas[id].que)}</p><dl class="correr__dl">${x.ficha.map((h) => `<div><dt>${esc(tr(H[h], 'dato'))}</dt><dd>${esc(H[h].unidad ? `${tr(H[h], 'valor')} ${tr(H[h], 'unidad')}` : tr(H[h], 'valor'))}</dd></div>`).join('')}</dl>${enlaces(fuenteDe(x.ficha))}</div>`).join('')}</section>`;
  const abajo = `<section class="pantalla correr__pantalla" aria-labelledby="wsp-t">
  <div class="pantalla__barra"><span class="pantalla__luces" aria-hidden="true"><i></i><i></i><i></i></span><h2 id="wsp-t">${esc(t.pantalla.titulo)}</h2><span class="pantalla__estado" data-w-estado></span></div>
  <div class="correr__carga" data-w-carga hidden><i></i></div>
  <div class="pantalla__cuerpo">
    <p class="pantalla__tu"><b>${esc(t.pantalla.tu)}</b> ${esc(t.pantalla.pregunta)}</p>
    <p class="pantalla__resp" data-w-resp aria-live="off">${inline(t.pantalla.sin_js)}</p>
  </div>
</section>`;
  // las tablas (sin JavaScript se leen igual): réplicas contra TP con cada tarjeta, el cable con cada ranura y la luz
  const celda = (r) => !r.reparto.arranca.ok ? `<td class="no-cumple">${esc(t.tabla.no_arranca[r.reparto.arranca.porque])}</td>` : !r.ok ? `<td class="no-cumple">${esc(t.tabla.apagada)}</td>`
    : `<td${r.calor.some((c) => c.estado !== 'bien') ? ' class="no-cumple"' : ' class="cumple"'}>${esc(t.tabla.lee)} ${fmt(r.mejor.prefill_s, 2)} s<br><small>${fmt(r.mejor.tok_s, 0)} tok/s · ${esc(t.tabla.caben.replace('{n}', int(r.caben)))}</small></td>`;
  const filas = [];
  for (const mid of Object.keys(D.modelos)) for (const modo of ['replicas', 'tp']) filas.push(`<tr><th scope="row">${inline(t.modelos[mid])}<small>${esc(t.modos[modo])} · 2 GPUs</small></th>${Object.keys(D.tarjetas).map((tid) => celda(WS.correr(D, { ...I, tarjeta: tid, gpus: 2, posicion: 'separadas', modelo: mid, modo, conversaciones: 1 }))).join('')}</tr>`);
  const tabla = `<section class="seccion" id="que-corre" aria-labelledby="wsq-t">
  <h2 id="wsq-t">${esc(t.tabla.titulo)}</h2>
  <p>${inline(t.tabla.intro)}</p>
  <div class="tabla-envoltura"><table class="tabla tabla--correr"><thead><tr><th>${esc(t.tabla.modelo)}</th>${Object.keys(D.tarjetas).map((id) => `<th>${inline(t.tarjetas[id].corto)}</th>`).join('')}</tr></thead><tbody>${filas.join('')}</tbody></table></div>
  <p class="nota">${inline(t.tabla.nota)}</p>
  <h3>${esc(t.tabla.cable_titulo)}</h3>
  <div class="tabla-envoltura"><table class="tabla"><thead><tr><th>${esc(t.tabla.enlace)}</th><th class="num">${esc(t.tabla.por_sentido)}</th><th class="num">${esc(t.tabla.cable)}</th><th class="num">${esc(t.tabla.lee_total)}</th></tr></thead><tbody>${Object.keys(D.enlaces).map((e) => `<tr><td>${esc(t.enlaces[e])}</td><td class="num">${esc(V[`enl_${e}`])}</td><td class="num">${esc(V[`cable_${e}`])}</td><td class="num">${esc(V[`lee_${e}`])}</td></tr>`).join('')}</tbody></table></div>
  <p class="nota">${inline(t.tabla.cable_nota)}</p>
  <h3>${esc(t.tabla.luz_titulo)}</h3>
  <div class="tabla-envoltura"><table class="tabla"><thead><tr><th>${esc(t.tabla.tarjeta)}</th><th class="num">1 GPU</th><th class="num">2 GPUs</th><th class="num">${inline(t.tabla.ded)}</th></tr></thead><tbody>${Object.keys(D.tarjetas).map((tid) => `<tr><td>${inline(t.tarjetas[tid].corto)}</td>${[1, 2].map((n) => `<td class="num">${esc(V[`w_${tid}_${n}`])}<br><small>${esc(V[`a_${tid}_${n}`])} · ${esc(V[`pct_${tid}_${n}`])}</small></td>`).join('')}<td class="num">${esc(V[`ded_${tid}_2`])}</td></tr>`).join('')}</tbody></table></div>
  <p class="nota">${inline(t.tabla.luz_nota)}</p>
  ${enlaces(fuenteDe(t.tabla.hechos || []))}
</section>`;
  const cero = `<details class="tarjeta plegable" id="desde-cero"><summary>${esc(t.cero.titulo)}</summary>${t.cero.bloques.map((b) => `<h3>${inline(b.titulo)}</h3>${b.parrafos.map((p) => `<p>${inline(p)}</p>`).join('')}`).join('')}${enlaces(fuenteDe(t.cero.hechos || []))}</details>`;
  const R = t.retos;
  const retos = `<details class="tarjeta retos" id="retos">
  <summary><span class="retos__t">${esc(R.titulo)} <span class="chip">${esc(R.opcional)}</span></span><span class="metas__n" data-w-metas-n>${esc(R.contador.replace('{n}', '0').replace('{total}', String(Object.keys(R.metas).length)))}</span></summary>
  <p class="retos__bajada">${inline(R.bajada)}</p>
  ${R.apuesta ? `<section class="reto apuesta" aria-labelledby="wsa-t"><h3 id="wsa-t">${esc(R.apuesta.titulo)}</h3><p>${inline(R.apuesta.pregunta)}</p><div class="seg" data-w-apuesta>${R.apuesta.opciones.map((o, i) => `<button type="button" data-w-apuesta-o="${i}" aria-pressed="false" disabled>${esc(o)}</button>`).join('')}</div><p class="apuesta__resp" data-w-apuesta-r hidden>${inline(R.apuesta.explica)}</p></section>` : ''}
  <section class="reto metas" aria-labelledby="wsm-t"><h3 id="wsm-t">${esc(R.metas_titulo)}</h3>
    <ol class="metas__lista">${Object.entries(R.metas).map(([k, m]) => `<li data-w-meta="${k}"><span class="meta__ico" aria-hidden="true"></span><span><b>${inline(m.titulo)}</b><br>${inline(m.como)}</span></li>`).join('')}</ol></section>
  ${R.pregunta ? `<section class="reto transferencia"><h3>${esc(R.pregunta.titulo)}</h3><p>${inline(R.pregunta.texto)}</p><details class="transferencia__resp"><summary>${esc(R.pregunta.ver)}</summary>${R.pregunta.respuesta.map((p) => `<p>${inline(p)}</p>`).join('')}</details></section>` : ''}
</details>`;
  return { izq, der, abajo, tabla, cero, retos };
}

// «La escala» (simulador 12): la sección «escala» en los números de motor/escala.mjs (datosEscala, con el cuarto de
// «El cuarto») y, en V, los marcadores de las tres paradas: el HGX en el cuarto, el radio de la falla y el NVL72.
function escalaDe(sim, H, V, otros) {
  const t = T.simuladores[sim.id].correr;
  if (!t) fail(`simuladores.${sim.id}.correr no existe`);
  const sc = simuladores.find((x) => x.id === sim.extra_de);
  // (las fichas que toma de «El cuarto» y de «Enchúfalo» usan sus marcadores: se llenan igual que allá; V es de esta página)
  cuartoDe(sc, equipos[sc.equipo], V);
  const D = datosEscala(sim, datos, otros, datosCuarto(sc, equipos[sc.equipo], EL));
  for (const k of Object.keys(t.retos.metas)) if (!(sim.escala.metas || []).includes(k)) fail(`simuladores.${sim.id}.correr.retos.metas.${k} no está en escala.metas`);
  for (const r of Object.keys(D.nvl72)) if (!t.gens || !t.gens[r]) fail(`simuladores.${sim.id}.correr.gens.${r} no existe`);
  for (const m of Object.keys(D.modelos)) if (!t.modelos || !t.modelos[m]) fail(`simuladores.${sim.id}.correr.modelos.${m} no existe`);
  const seg = (s) => `${fmt(s, s < 10 ? 2 : 1)} s`, amp = (a) => `${int(a)} A`, pct = (p) => `${int(p)} %`, pct1 = (p) => `${Number.isInteger(Math.round(p * 10) / 10) ? int(p) : fmt(p, 1)} %`;
  // 1. el HGX en el cuarto
  const h = ES.hgx(D);
  Object.assign(V, { hgx_kw: `${fmt(h.P / 1000, 1)} kW`, hgx_a: amp(h.amp), hgx_pide: amp(h.pide), hgx_circ: amp(h.porCircuito), hgx_pct: pct(h.pct),
    hgx_min: tiempoTxt(h.disparo.min) || '—', hgx_max: tiempoTxt(h.disparo.max) || '—', hgx_medio: tiempoTxt(h.disparo.medio) || '—',
    hgx_t: `${fmt(h.toneladas, 1)} t`, hgx_aire: `${int(h.aire)} W`, hgx_neto: `${int(h.neto)} W`, hgx_minisplits: int(h.hacen_falta), hgx_n1: int(h.n_mas_1),
    hgx_27_hi: tiempoTxt(h.a27.hi), hgx_27_lo: tiempoTxt(h.a27.lo) || t.vivo.nunca, hgx_35_hi: tiempoTxt(h.a35.hi), hgx_s27_hi: tiempoTxt(h.s27.hi), hgx_s27_lo: tiempoTxt(h.s27.lo) || t.vivo.nunca,
    hgx_v: int(D.electrico.v), hgx_breaker: amp(D.electrico.breaker), hgx_circuitos: int(D.electrico.circuitos) });
  // 2. el radio de la falla: cada modelo con cada reparto
  const filas = {};
  for (const m of Object.keys(D.modelos)) {
    filas[m] = D.repartos.map((tp) => ({ tp, r: ES.falla(D, { modelo: m, tp, caida: 0 }), r0: ES.falla(D, { modelo: m, tp, caida: null }) }));
    const min = ES.minimoTp(D, m);
    V[`min_${m}`] = min === null ? '—' : int(min);
    V[`pesos_${m}`] = `${fmt(filas[m][0].r0.mem.pesos_gb, 1)} GB`;
  }
  V.b200_vram = `${int(D.b200.vram_gb)} GB`; V.b200_w = `${int(D.b200.w)} W`; V.gpus = int(D.gpus);
  V.nvlink = `${int(D.enlaces.nvlink)} GB/s`; V.pcie = `${fmt(D.enlaces.pcie, 1)} GB/s`; V.nv_veces = fmt(D.enlaces.nvlink / D.enlaces.pcie, 0);
  const M0 = sim.escala.cuentas.modelo;
  const f8 = ES.falla(D, { modelo: M0, tp: D.gpus, caida: 0 }), f1 = ES.falla(D, { modelo: M0, tp: 1, caida: 0 });
  Object.assign(V, { r8_pierde: pct1(100 * f8.perdida_frac), r1_pierde: pct1(100 * f1.perdida_frac), r8_quedan: int(f8.caben), r1_quedan: int(f1.caben), r1_todas: int(f1.caben_todas), r8_todas: int(f8.caben_todas),
    r8_lee: seg(f8.t.prefill_s), r8_cable_nv: seg(f8.t.cable_s), r8_cable_pcie: seg(f8.tPcie.cable_s), r8_lee_pcie: seg(f8.tPcie.prefill_s), r1_lee: seg(f1.t.prefill_s) });
  // 3. el NVL72 de cada generación
  for (const g of Object.keys(D.nvl72)) {
    const r = ES.rack(D, { gen: g });
    Object.assign(V, { [`kw_${g}`]: `${int(r.kw)} kW`, [`m3s_${g}`]: `${fmt(r.caudal, 1)} m³/s`, [`cfm_${g}`]: int(r.cfm), [`renueva_${g}`]: `${fmt(r.renueva_s, 1)} s`, [`mini_${g}`]: int(r.minisplits), [`t_${g}`]: `${int(r.toneladas)} t`, [`xhgx_${g}`]: fmt(r.veces_hgx, 0) });
  }
  V.aire_cfm_kw = int(D.aire.cfm_kw);
  D.minimos = Object.fromEntries(Object.keys(D.modelos).map((m) => [m, ES.minimoTp(D, m)]));
  D.metas_de = { grande: sim.escala.cuentas.grande };
  Object.defineProperty(D, 'filas', { value: filas, enumerable: false });   // (solo para la tabla: no va en la página)
  return D;
}

function htmlEscala(D, t, inline, H, fuenteDe, enlaces, V) {
  const I = D.inicial;
  const btns = (attr, lista, nombre, sel) => lista.map((id) => `<button type="button" data-e-${attr}="${id}" aria-pressed="${String(id) === String(sel)}" disabled>${nombre(id)}</button>`).join('');
  const campo = (l, ayuda, cuerpo) => `<fieldset class="campo"><legend class="campo__l">${esc(l)}</legend>${cuerpo}${ayuda ? `<small>${inline(ayuda)}</small>` : ''}</fieldset>`;
  const PAR = ['hgx', 'falla', 'rack'];
  const izq = `<section class="mando correr visita" data-correr aria-labelledby="es-t">
  <h2 id="es-t" class="correr__t">${esc(t.titulo)}</h2>
  ${campo(t.l_parada, t.ayuda_parada, `<div class="lista__b correr__jetsons">${btns('parada', PAR, (id) => esc(t.paradas[id].corto), I.parada)}</div>`)}
  <div data-e-sec="hgx"${I.parada === 'hgx' ? '' : ' hidden'}>
    <p>${inline(t.paradas.hgx.que)}</p>
    ${campo(t.l_aire, t.ayuda_aire, `<div class="seg">${btns('aire', ['con', 'sin'], (id) => esc(t.aires[id]), I.aire)}</div>`)}
    <button type="button" class="btn btn--primario btn--grande" data-e-accion="enchufar" disabled>${esc(t.enchufar)}</button>
  </div>
  <div data-e-sec="falla"${I.parada === 'falla' ? '' : ' hidden'}>
    <p>${inline(t.paradas.falla.que)}</p>
    ${campo(t.l_modelo, t.ayuda_modelo, `<div class="lista__b">${btns('modelo', Object.keys(D.modelos), (id) => inline(t.modelos[id]), I.modelo)}</div>`)}
    ${campo(t.l_tp, t.ayuda_tp, `<div class="seg">${btns('tp', D.repartos, (n) => esc(t.repartos[n]), I.tp)}</div>`)}
    ${campo(t.l_enlace, t.ayuda_enlace, `<div class="seg">${btns('enlace', ['nvlink', 'pcie'], (id) => esc(t.enlaces[id]), I.enlace)}</div>`)}
    ${campo(t.l_caida, t.ayuda_caida, `<div class="seg visita__gpus">${btns('caida', ['', ...Array.from({ length: D.gpus }, (_, i) => i)], (i) => (i === '' ? esc(t.ninguna) : String(i + 1)), '')}</div>`)}
  </div>
  <div data-e-sec="rack"${I.parada === 'rack' ? '' : ' hidden'}>
    <p>${inline(t.paradas.rack.que)}</p>
    ${campo(t.l_gen, t.ayuda_gen, `<div class="lista__b">${btns('gen', Object.keys(D.nvl72), (id) => esc(t.gens[id].corto), I.gen)}</div>`)}
  </div>
  <p class="sinjs">${esc(t.sin_js)}</p>
</section>`;
  const LECT = { hgx: ['kw', 'amp', 'circuito', 'toneladas', 'aire', 'calor'], falla: ['copias', 'pierde', 'caben', 'lee'], rack: ['kw', 'toneladas', 'caudal', 'renueva', 'minisplits'] };
  const der = `<section class="lecturas correr__lect" aria-labelledby="esl-t">
  <h2 id="esl-t" class="lista__h">${esc(t.lecturas)}</h2>
  <p class="correr__cabe" data-e-frase aria-live="polite">${inline(t.frase_inicial)}</p>
  ${PAR.map((p) => `<div class="lecturas__grid" data-e-lects="${p}"${p === I.parada ? '' : ' hidden'}>${LECT[p].map((k) => `<div class="lectura" data-e-lect="${p}-${k}"><span class="lectura__l">${esc(t.l[p][k])}</span><b class="lectura__v" data-valor>—</b><span class="lectura__m" data-nota>${inline((t.l_m[p] || {})[k] || '')}</span></div>`).join('')}</div>`).join('')}
  <div class="taller__breaker" data-e-breaker hidden><span>${esc(t.breaker_t)}</span><i><b></b></i><small data-e-breaker-n></small></div>
</section>`;
  const abajo = `<section class="pantalla correr__pantalla visita__nota" aria-labelledby="esp-t">
  <div class="pantalla__barra"><span class="pantalla__luces" aria-hidden="true"><i></i><i></i><i></i></span><h2 id="esp-t">${esc(t.pantalla.titulo)}</h2><span class="pantalla__estado" data-e-estado></span></div>
  <div class="pantalla__cuerpo"><p class="pantalla__resp" data-e-nota aria-live="polite">${inline(t.pantalla.sin_js)}</p></div>
</section>`;
  // las tablas (se leen sin JavaScript)
  const tablaFalla = Object.keys(D.modelos).map((m) => `<h3>${inline(t.modelos[m])} <small>${esc(V[`pesos_${m}`])}</small></h3><div class="tabla-envoltura"><table class="tabla"><thead><tr><th>${esc(t.tabla.reparto)}</th><th class="num">${esc(t.tabla.copias)}</th><th class="num">${esc(t.tabla.caben)}</th><th class="num">${esc(t.tabla.si_falla)}</th><th class="num">${esc(t.tabla.lee)}</th></tr></thead><tbody>${D.filas[m].map(({ tp, r, r0 }) => r0.arranca ? `<tr><td>${esc(t.repartos[tp])}</td><td class="no-cumple" colspan="4">${esc(t.tabla.no_arranca[r0.arranca])}</td></tr>` : `<tr><td>${esc(t.repartos[tp])}</td><td class="num">${int(r0.copias)}</td><td class="num">${int(r0.caben_todas)}</td><td class="num">${esc(t.tabla.pierde.replace('{pct}', `${fmt(100 * r.perdida_frac, Number.isInteger(100 * r.perdida_frac) ? 0 : 1)} %`).replace('{gpus}', r.perdidas === 1 ? '1 GPU' : `${int(r.perdidas)} GPUs`))}</td><td class="num">${fmt(r0.t.prefill_s, 2)} s</td></tr>`).join('')}</tbody></table></div>`).join('');
  const tabla = `<section class="seccion" id="la-escala" aria-labelledby="esq-t">
  <h2 id="esq-t">${esc(t.tabla.titulo)}</h2>
  <p>${inline(t.tabla.intro)}</p>
  <h3>${esc(t.tabla.hgx_titulo)}</h3>
  <ul class="pasos-lista">${t.tabla.hgx.map((x) => `<li>${inline(x)}</li>`).join('')}</ul>
  <h3>${esc(t.tabla.falla_titulo)}</h3>
  <p>${inline(t.tabla.falla_intro)}</p>
  ${tablaFalla}
  <h3>${esc(t.tabla.rack_titulo)}</h3>
  <div class="tabla-envoltura"><table class="tabla"><thead><tr><th>${esc(t.tabla.gen)}</th><th class="num">${esc(t.tabla.kw)}</th><th class="num">${esc(t.tabla.caudal)}</th><th class="num">${esc(t.tabla.minisplits)}</th></tr></thead><tbody>${Object.entries(D.nvl72).map(([g, r]) => `<tr><td>${inline(t.gens[g].nombre)}</td><td class="num">${esc(V[`kw_${g}`])}${r.oficial ? '' : ` <small>${esc(t.tabla.no_oficial)}</small>`}</td><td class="num">${esc(V[`m3s_${g}`])}<br><small>${esc(V[`cfm_${g}`])} ${esc(t.tabla.cfm)}</small></td><td class="num">${esc(V[`mini_${g}`])}</td></tr>`).join('')}</tbody></table></div>
  <p class="nota">${inline(t.tabla.rack_nota)}</p>
  ${enlaces(fuenteDe(t.tabla.hechos || []))}
</section>`;
  const cero = `<details class="tarjeta plegable" id="desde-cero"><summary>${esc(t.cero.titulo)}</summary>${t.cero.bloques.map((b) => `<h3>${inline(b.titulo)}</h3>${b.parrafos.map((p) => `<p>${inline(p)}</p>`).join('')}`).join('')}${enlaces(fuenteDe(t.cero.hechos || []))}</details>`;
  const R = t.retos;
  const retos = `<details class="tarjeta retos" id="retos">
  <summary><span class="retos__t">${esc(R.titulo)} <span class="chip">${esc(R.opcional)}</span></span><span class="metas__n" data-e-metas-n>${esc(R.contador.replace('{n}', '0').replace('{total}', String(Object.keys(R.metas).length)))}</span></summary>
  <p class="retos__bajada">${inline(R.bajada)}</p>
  ${R.apuesta ? `<section class="reto apuesta" aria-labelledby="esa-t"><h3 id="esa-t">${esc(R.apuesta.titulo)}</h3><p>${inline(R.apuesta.pregunta)}</p><div class="seg">${R.apuesta.opciones.map((o, i) => `<button type="button" data-e-apuesta-o="${i}" aria-pressed="false" disabled>${esc(o)}</button>`).join('')}</div><p class="apuesta__resp" data-e-apuesta-r hidden>${inline(R.apuesta.explica)}</p></section>` : ''}
  <section class="reto metas" aria-labelledby="esm-t"><h3 id="esm-t">${esc(R.metas_titulo)}</h3>
    <ol class="metas__lista">${Object.entries(R.metas).map(([k, m]) => `<li data-e-meta="${k}"><span class="meta__ico" aria-hidden="true"></span><span><b>${inline(m.titulo)}</b><br>${inline(m.como)}</span></li>`).join('')}</ol></section>
  ${R.pregunta ? `<section class="reto transferencia"><h3>${esc(R.pregunta.titulo)}</h3><p>${inline(R.pregunta.texto)}</p><details class="transferencia__resp"><summary>${esc(R.pregunta.ver)}</summary>${R.pregunta.respuesta.map((p) => `<p>${inline(p)}</p>`).join('')}</details></section>` : ''}
</details>`;
  return { izq, der, abajo, tabla, cero, retos };
}

// «La fila de racks» (simulador 13): la sección «pod» en los números de motor/fila.mjs (datosFila) y, en V, los marcadores
// de sus textos: el pod, servir (cada caso y cada falla), entrenar (el paso, los rieles a medias) y la luz y el calor
// (cada gabinete contra sus PDU, un busway caído, el aire y el agua). También los números del encendido de «Ármala».
function podDe(sim, H, V) {
  const t = T.simuladores[sim.id].correr;
  if (!t) fail(`simuladores.${sim.id}.correr no existe`);
  const D = datosFila(sim, datos, H, { estatico });
  for (const k of Object.keys(t.retos.metas)) if (!(sim.pod.metas || []).includes(k)) fail(`simuladores.${sim.id}.correr.retos.metas.${k} no está en pod.metas`);
  for (const k of Object.keys(D.casos)) if (!t.casos[k]) fail(`simuladores.${sim.id}.correr.casos.${k} no existe`);
  for (const k of D.fallas) if (!t.fallas[k] || (k !== 'ninguna' && !t.vivo.falla[k])) fail(`simuladores.${sim.id}.correr.fallas.${k} (o vivo.falla.${k}) no existe`);
  const S = D.servir, seg = (x) => `${fmt(x, x < 10 ? 2 : 1)} s`, kw = (w, d = 1) => `${fmt(w / 1000, d)} kW`, pct = (x) => `${int(x)} %`;
  const gpus = D.nodos * D.gpus_nodo;
  Object.assign(V, { pod_n: int(D.nodos), pod_gpus: int(gpus), pod_racks: int(D.racks), pod_por: int(D.por_rack), pod_gpus_nodo: int(D.gpus_nodo), pod_rieles_n: int(D.rieles),
    pod_rapidas: int(S.rapidas), pod_caben: int(S.rapidas * gpus), pod_caben_mem: int(S.caben), pod_tpre: seg(S.tpre), pod_tok: `${int(S.tok_s_sola)} tok/s`, pod_v: `${int(S.v)} tok/s`,
    pod_dura: seg(S.duracion_s), pod_pesos: `${fmt(S.pesos_gb, 1)} GB`, pod_prompt: `${int(S.prompt)} tokens`, pod_respuesta: `${int(S.respuesta)} tokens`, pod_enlace: `${int(D.enlace_gbs)} GB/s` });
  for (const [k, c] of Object.entries(D.casos)) if (c.lam) Object.assign(V, { [`pod_${k}_personas`]: `${int(c.personas)} personas`, [`pod_${k}_lam`]: fmt(c.lam, 1), [`pod_${k}_alavez`]: int(c.lam * S.duracion_s) });
  // cada falla, al servir y al entrenar
  const filas = D.fallas.filter((f) => f !== 'ninguna').map((f) => ({ f, bien: FI.dominio(D, f, { ab: 'bien' }), misma: FI.dominio(D, f, { ab: 'misma' }) }));
  for (const { f, bien } of filas) Object.assign(V, { [`pod_${f}_pierde`]: int(bien.perdidas), [`pod_${f}_pct`]: `${fmt(100 * bien.frac, Number.isInteger(100 * bien.frac) ? 0 : 1)} %` });
  V.pod_pdu_misma_pierde = int(FI.dominio(D, 'pdu', { ab: 'misma' }).perdidas);
  // entrenar
  const tr = FI.entrenar(D, {}), tm = FI.entrenar(D, { rieles: 'mitad' }), it = FI.interrupciones(D);
  Object.assign(V, { pod_paso: seg(tr.paso_s), pod_calculo: seg(tr.comp_s), pod_cable: seg(tr.comm_s), pod_cable_mitad: seg(tm.comm_s), pod_paso_mitad: seg(tm.paso_s),
    pod_grad: `${int(tr.S_gb)} GB`, pod_bw: `${int(tr.bw_gbs)} GB/s`, pod_bw_mitad: `${int(tm.bw_gbs)} GB/s`, pod_frac_cable: pct(100 * tr.frac_comm), pod_dias_falla: fmt(it.dias_entre, 0),
    pod_params: `${fmt(D.entrenar.params / 1e9, 1)} mil millones`, pod_tokens_paso: `${fmt(D.entrenar.tokens_paso / 1e6, 0)} millones`, pod_mfu: pct(100 * D.entrenar.mfu) });
  // la luz y el calor
  const eB = FI.energia(D, {}), eC = FI.energia(D, { pdu: 'chica' }), eM = FI.energia(D, { ab: 'misma' }), eA = FI.energia(D, { caido: 'a' });
  Object.assign(V, { pod_rack_kw: kw(eB.rack_w), pod_fila_kw: kw(eB.fila_w, 0), pod_pdu_kw: kw(eB.pdu_w), pod_pdu_chica_kw: kw(eC.pdu_w), pod_pct_bien: pct(eB.pct_a), pod_pct_chica: pct(eC.pct_a),
    pod_pct_misma: pct(eM.pct_a), pod_pct_caido: pct(eA.pct_b), pod_da_kw: kw(eA.da_nodo), pod_nodo_kw: kw(D.nodo_w), pod_frac: pct(100 * eA.nodo_frac), pod_fuentes_vivas: int(eA.fuentes_vivas),
    pod_cfm: `${int(eB.cfm)} CFM`, pod_cfm_pide: `${int(eB.cfm_kw)} CFM`, pod_toneladas: `${fmt(eB.toneladas, 1)} t`,
    pod_amp: `${int(eB.amp(eB.a))} A`, pod_hojas_n: int(D.hojas), pod_spines_n: int(D.spines), pod_gpu_pct: pct(100 * eA.gpu_frac), pod_nodo_topado: kw(eA.da_nodo) });
  const eD = FI.energia(D, { aire: 'denso' }), eDA = FI.energia(D, { aire: 'denso', caido: 'a' }), eW = FI.energia(D, { aire: 'agua' });
  Object.assign(V, { pod_denso_kw: kw(eD.rack_w), pod_denso_gab: int(eD.gabinetes), pod_denso_cfm: `${int(eD.cfm)} CFM`, pod_denso_caido_pct: pct(eDA.pct_b), 
    pod_agua_kw: kw(eW.rack_w), pod_agua_gab: int(eW.gabinetes), pod_cdu_pct: pct(eW.cdu_pct), pod_agua_resto: kw(eW.aire_resto_w), pod_agua_pdus: int(eW.pdus_lado), pod_gab: int(eB.gabinetes) });
  D.racks_idx = sim.pod.racks_idx;
  D.respuesta = null;
  D.armado = { rack_kw: fmt(eB.rack_w / 1000, 1), pdu_kw: fmt(eB.pdu_w / 1000, 1), pdu_chica_kw: fmt(eC.pdu_w / 1000, 1), pct_bien: int(eB.pct_a), pct_chica: int(eC.pct_a), pct_misma: int(eM.pct_a),
    misma_sobre: eM.sobre, da_kw: fmt(eA.da_nodo / 1000, 1), nodo_kw: fmt(D.nodo_w / 1000, 1), frac: Math.round(100 * eA.gpu_frac), bw: int(tr.bw_gbs), bw_mitad: int(tm.bw_gbs),
    puertos: int(gpus), puertos_mitad: int(gpus / 2) };
  Object.defineProperty(D, 'filas', { value: filas, enumerable: false });
  return D;
}

function htmlPod(D, t, inline, H, fuenteDe, enlaces, V) {
  const I = D.inicial;
  const btns = (attr, lista, nombre, sel) => lista.map((id) => `<button type="button" data-f-${attr}="${id}" aria-pressed="${String(id) === String(sel)}" disabled>${nombre(id)}</button>`).join('');
  const campo = (l, ayuda, cuerpo) => `<fieldset class="campo"><legend class="campo__l">${esc(l)}</legend>${cuerpo}${ayuda ? `<small>${inline(ayuda)}</small>` : ''}</fieldset>`;
  const PAR = ['servir', 'entrenar', 'energia'];
  const izq = `<section class="mando correr visita pod" data-correr aria-labelledby="fi-t">
  <h2 id="fi-t" class="correr__t">${esc(t.titulo)}</h2>
  ${campo(t.l_parada, t.ayuda_parada, `<div class="lista__b correr__jetsons">${btns('parada', PAR, (id) => esc(t.paradas[id].corto), I.parada)}</div>`)}
  <div data-f-sec="servir"${I.parada === 'servir' ? '' : ' hidden'}>
    <p>${inline(t.paradas.servir.que)}</p>
    ${campo(t.l_caso, t.ayuda_caso, `<div class="seg">${btns('caso', Object.keys(D.casos), (id) => esc(t.casos[id]), I.caso)}</div>`)}
    ${campo(t.l_vel, t.ayuda_vel, `<div class="seg">${btns('vel', D.velocidades, (v) => esc(t.vels[String(v)]), I.vel)}</div><div class="campo pod__lenta" data-f-lenta-caja hidden><span class="campo__l" id="fl-l">${esc(t.l_lenta)} <b data-f-lenta-v></b></span><input type="range" data-f-lenta aria-labelledby="fl-l" min="0" max="${D.lentas.length - 1}" step="1" value="0" disabled></div>`)}
  </div>
  <div data-f-sec="entrenar"${I.parada === 'entrenar' ? '' : ' hidden'}>
    <p>${inline(t.paradas.entrenar.que)}</p>
    ${campo(t.l_rieles, t.ayuda_rieles, `<div class="seg">${btns('rieles', ['bien', 'mitad'], (id) => esc(t.rieles[id]), I.rieles)}</div>`)}
  </div>
  <div data-f-sec="servir entrenar"${I.parada === 'energia' ? ' hidden' : ''}>
    ${campo(t.l_falla, t.ayuda_falla, `<div class="lista__b">${btns('falla', D.fallas, (id) => esc(t.fallas[id]), I.falla)}</div>`)}
  </div>
  <div data-f-sec="energia"${I.parada === 'energia' ? '' : ' hidden'}>
    <p>${inline(t.paradas.energia.que)}</p>
    ${campo(t.l_pdu, t.ayuda_pdu, `<div class="seg">${btns('pdu', ['grande', 'chica'], (id) => esc(t.pdus[id]), I.pdu)}</div>`)}
    ${campo(t.l_caido, t.ayuda_caido, `<div class="seg">${btns('caido', ['nada', 'a'], (id) => esc(t.caidos[id]), I.caido)}</div>`)}
    ${campo(t.l_aire, t.ayuda_aire, `<div class="seg">${btns('aire', ['contencion', 'aire', 'denso', 'agua'], (id) => esc(t.aires[id]), I.aire)}</div>`)}
  </div>
  <div data-f-sec="servir energia"${I.parada === 'entrenar' ? ' hidden' : ''}>
    ${campo(t.l_ab, t.ayuda_ab, `<div class="seg">${btns('ab', ['bien', 'misma'], (id) => esc(t.abs[id]), I.ab)}</div>`)}
  </div>
  <p class="sinjs">${esc(t.sin_js)}</p>
</section>`;
  const LECT = { servir: ['replicas', 'alavez', 'caben', 'fila', 'tu', 'toks'], entrenar: ['paso', 'calculo', 'cable', 'fallas'], energia: ['rack', 'a', 'b', 'nodo', 'aire'] };
  const der = `<section class="lecturas correr__lect" aria-labelledby="fil-t">
  <h2 id="fil-t" class="lista__h">${esc(t.lecturas)}</h2>
  <p class="correr__cabe" data-f-frase aria-live="polite">${inline(t.frase_inicial)}</p>
  ${PAR.map((p) => `<div class="lecturas__grid" data-f-lects="${p}"${p === I.parada ? '' : ' hidden'}>${LECT[p].map((k) => `<div class="lectura" data-f-lect="${p}-${k}"><span class="lectura__l">${esc(t.l[p][k])}</span><b class="lectura__v" data-valor>—</b><span class="lectura__m" data-nota>${inline((t.l_m[p] || {})[k] || '')}</span></div>`).join('')}${p === 'entrenar' ? `<div class="pod__barra" data-f-barra><span class="pod__b pod__b--c" data-f-barra-c style="width:${(100 * (1 - FI.entrenar(D, {}).frac_comm)).toFixed(1)}%">${esc(t.barra.calculo)}</span><span class="pod__b pod__b--r" data-f-barra-r style="width:${(100 * FI.entrenar(D, {}).frac_comm).toFixed(1)}%"></span></div><p class="pod__leyenda"><i class="pod__i pod__b--c"></i>${esc(t.barra.calculo)} <i class="pod__i pod__b--r"></i>${esc(t.barra.cable)}</p>` : ''}</div>`).join('')}
</section>`;
  const abajo = `<section class="pantalla correr__pantalla" aria-labelledby="fip-t">
  <div class="pantalla__barra"><span class="pantalla__luces" aria-hidden="true"><i></i><i></i><i></i></span><h2 id="fip-t">${esc(t.pantalla.titulo)}</h2><span class="pantalla__estado" data-f-estado></span></div>
  <div class="pantalla__cuerpo"><p class="pantalla__resp" data-f-pantalla aria-live="polite">${inline(t.pantalla.sin_js)}</p><p class="visita__nota pod__nota" data-f-nota></p></div>
</section>`;
  // las tablas (se leen sin JavaScript)
  const T2 = t.tabla;
  const tFallas = `<div class="tabla-envoltura"><table class="tabla"><thead><tr><th>${esc(T2.falla)}</th><th>${esc(T2.servir)}</th><th>${esc(T2.entrenar)}</th></tr></thead><tbody>${D.filas.map(({ f, bien }) => `<tr><td>${esc(t.fallas[f])}</td><td>${bien.perdidas ? esc(T2.pierde.replace('{n}', int(bien.perdidas)).replace('{pct}', `${fmt(100 * bien.frac, Number.isInteger(100 * bien.frac) ? 0 : 1)} %`)) : esc(T2.nada)}</td><td class="${bien.entrenar === 'se_detiene' ? 'no-cumple' : ''}">${esc(T2[bien.entrenar])}</td></tr>`).join('')}</tbody></table></div>`;
  const tabla = `<section class="seccion" id="la-fila" aria-labelledby="fiq-t">
  <h2 id="fiq-t">${esc(T2.titulo)}</h2>
  <p>${inline(T2.intro)}</p>
  <h3>${esc(T2.servir_titulo)}</h3>
  <ul class="pasos-lista">${T2.servir_lista.map((x) => `<li>${inline(x)}</li>`).join('')}</ul>
  <h3>${esc(T2.fallas_titulo)}</h3>
  <p>${inline(T2.fallas_intro)}</p>
  ${tFallas}
  <h3>${esc(T2.entrenar_titulo)}</h3>
  <ul class="pasos-lista">${T2.entrenar_lista.map((x) => `<li>${inline(x)}</li>`).join('')}</ul>
  <h3>${esc(T2.energia_titulo)}</h3>
  <ul class="pasos-lista">${T2.energia_lista.map((x) => `<li>${inline(x)}</li>`).join('')}</ul>
  ${enlaces(fuenteDe(T2.hechos || []))}
</section>`;
  const cero = `<details class="tarjeta plegable" id="desde-cero"><summary>${esc(t.cero.titulo)}</summary>${t.cero.bloques.map((b) => `<h3>${inline(b.titulo)}</h3>${b.parrafos.map((p) => `<p>${inline(p)}</p>`).join('')}`).join('')}${enlaces(fuenteDe(t.cero.hechos || []))}</details>`;
  const R = t.retos;
  const retos = `<details class="tarjeta retos" id="retos">
  <summary><span class="retos__t">${esc(R.titulo)} <span class="chip">${esc(R.opcional)}</span></span><span class="metas__n" data-f-metas-n>${esc(R.contador.replace('{n}', '0').replace('{total}', String(Object.keys(R.metas).length)))}</span></summary>
  <p class="retos__bajada">${inline(R.bajada)}</p>
  <section class="reto apuesta" aria-labelledby="fia-t"><h3 id="fia-t">${esc(R.apuesta.titulo)}</h3><p>${inline(R.apuesta.pregunta)}</p><div class="seg">${R.apuesta.opciones.map((o, i) => `<button type="button" data-f-apuesta-o="${i}" aria-pressed="false" disabled>${esc(o)}</button>`).join('')}</div><p class="apuesta__resp" data-f-apuesta-r hidden>${inline(R.apuesta.explica)}</p></section>
  <section class="reto metas" aria-labelledby="fim-t"><h3 id="fim-t">${esc(R.metas_titulo)}</h3>
    <ol class="metas__lista">${Object.entries(R.metas).map(([k, m]) => `<li data-f-meta="${k}"><span class="meta__ico" aria-hidden="true"></span><span><b>${inline(m.titulo)}</b><br>${inline(m.como)}</span></li>`).join('')}</ol></section>
  <section class="reto transferencia"><h3>${esc(R.pregunta.titulo)}</h3><p>${inline(R.pregunta.texto)}</p><details class="transferencia__resp"><summary>${esc(R.pregunta.ver)}</summary>${R.pregunta.respuesta.map((p) => `<p>${inline(p)}</p>`).join('')}</details></section>
</details>`;
  return { izq, der, abajo, tabla, cero, retos };
}

// «El DGX por dentro» (simulador 13), «Hazlo trabajar»: la sección «caminos» en los números de motor/caminos.mjs
// (datosCaminos) y, en V, los marcadores de sus textos: lo que da cada tramo y lo que tarda cada viaje (con Llama 3.1
// 70B), para la tabla sin JavaScript, lo explicado desde cero y los retos.
const segCaminos = (s) => (s < 1 ? `${int(s * 1000)} ms` : `${fmt(s, s < 10 ? 2 : 1)} s`);
const ESTADOS_CAMINOS = [
  ['cargar_u2', { viaje: 'cargar', origen: 'u2' }], ['cargar_u2_nogds', { viaje: 'cargar', origen: 'u2', gds: 'no' }], ['cargar_red', { viaje: 'cargar', origen: 'red' }],
  ['cargar_ram', { viaje: 'cargar', origen: 'ram' }], ['juntar_nvlink', { viaje: 'juntar', enlace: 'nvlink' }], ['juntar_pcie', { viaje: 'juntar', enlace: 'pcie' }],
  ['hablar_propia', { viaje: 'hablar', tarjetas: 'propia' }], ['hablar_cpu1', { viaje: 'hablar', tarjetas: 'cpu1' }], ['guardar_u2', { viaje: 'guardar', destino: 'u2' }],
  ['guardar_u2_adam', { viaje: 'guardar', destino: 'u2', que: 'adam' }], ['guardar_red', { viaje: 'guardar', destino: 'red' }], ['guardar_red_adam', { viaje: 'guardar', destino: 'red', que: 'adam' }],
];
function caminosDe(sim, H, V) {
  const t = T.simuladores[sim.id].correr;
  if (!t) fail(`simuladores.${sim.id}.correr no existe`);
  const D = datosCaminos(sim, datos, H, { estatico });
  for (const k of Object.keys(t.retos.metas)) if (!D.metas.includes(k)) fail(`simuladores.${sim.id}.correr.retos.metas.${k} no está en caminos.metas`);
  for (const k of D.metas) if (!t.retos.metas[k]) fail(`simuladores.${sim.id}.correr.retos.metas.${k} no existe`);
  for (const k of D.fallas) if (!t.fallas[k]) fail(`simuladores.${sim.id}.correr.fallas.${k} no existe`);
  for (const k of Object.keys(D.modelos)) if (!t.modelos[k]) fail(`simuladores.${sim.id}.correr.modelos.${k} no existe`);
  for (const k of CM.VIAJES) if (!t.viajes[k]) fail(`simuladores.${sim.id}.correr.viajes.${k} no existe`);
  const I = { ...D.inicial, falla: 'ninguna' }, gbs = (x, d = 0) => `${fmt(x, d)} GB/s`, gb = (b) => `${int(b / 1e9)} GB`;
  const filas = ESTADOS_CAMINOS.map(([k, e]) => ({ k, e: { ...I, ...e }, r: CM.viaje(D, { ...I, ...e }) }));
  for (const { k, r } of filas) for (const tr of r.tramos) if (!t.tramos[tr.id]) fail(`simuladores.${sim.id}.correr.tramos.${tr.id} no existe (${k})`);
  for (const { k, r } of filas) Object.assign(V, { [`dgxc_${k}_s`]: segCaminos(r.s), [`dgxc_${k}_gbs`]: gbs(r.cuello_gbs, Number.isInteger(r.cuello_gbs) ? 0 : 1) });
  const R = Object.fromEntries(filas.map(({ k, r }) => [k, r]));
  const jn = R.juntar_nvlink, l405 = CM.cargar(D, { ...I, modelo: 'l405', origen: 'red' });
  // otro almacenamiento, que diera el doble de lo que pide NVIDIA (la pregunta de los retos), con las dos BlueField-3 y con una
  const D2 = { ...D, red: { ...D.red, almacen_gbs: 2 * D.red.almacen_gbs } };
  const d2 = CM.cargar(D2, { ...I, origen: 'red' }), d2b = CM.cargar(D2, { ...I, origen: 'red', falla: 'bf3' });
  Object.assign(V, {
    dgxc_l70_gb: gb(CM.bytesModelo(D, 'l70')), dgxc_l405_gb: gb(CM.bytesModelo(D, 'l405')), dgxc_l405_red_s: segCaminos(l405.s),
    dgxc_u2_lee: gbs(D.u2.n * D.u2.lee_gbs, 1), dgxc_u2_escribe: gbs(D.u2.n * D.u2.escribe_gbs, 1), dgxc_u2_tb: `${fmt(D.u2.n * D.u2.tb, 2)} TB`, dgxc_u2_n: int(D.u2.n),
    dgxc_red: gbs(D.red.almacen_gbs), dgxc_bf3: gbs(D.red.bf3 * D.red.puertos * D.red.puerto_gbs), dgxc_bf3_una: gbs((D.red.bf3 - 1) * D.red.puertos * D.red.puerto_gbs),
    dgxc_ram: gbs(D.ram.gbs), dgxc_ram_canales: int(D.ram.canales), dgxc_ram_rebote: gbs(D.ram.gbs / 2), dgxc_ram_extra: gb(R.cargar_u2_nogds.ram_bytes),
    dgxc_pcie: gbs(D.pcie_gbs, 2), dgxc_pcie8: gbs(D.gpus * D.pcie_gbs), dgxc_nvlink: gbs(D.nvlink_gbs), dgxc_cx7: gbs(D.cx7_gbs), dgxc_cx7_mitad: gbs(D.cx7_gbs / R.hablar_cpu1.comparten),
    dgxc_prompt: `${int(D.tp.prompt)} tokens`, dgxc_msg: `${int(jn.msg / 1e6)} MB`, dgxc_veces: int(jn.veces), dgxc_juntar_gb: gb(jn.bytes), dgxc_por_gpu: gb(jn.por_gpu),
    dgxc_pcie_x: int(R.juntar_pcie.s / jn.s), dgxc_hablar_gpu: gb(R.hablar_propia.por_gpu),
    dgxc_adam_gb: gb(R.guardar_u2_adam.bytes), dgxc_405_adam: `${fmt(CM.guardar(D, { ...I, modelo: 'l405', que: 'adam' }).bytes / 1e12, 1)} TB`,
    dgxc_doble: gbs(D2.red.almacen_gbs), dgxc_doble_s: segCaminos(d2.s), dgxc_doble_bf3_s: segCaminos(d2b.s),
  });
  Object.defineProperty(D, 'filas', { value: filas, enumerable: false });
  return D;
}

// el camino de un viaje, tramo por tramo (lo pinta igual site/caminos.js)
function tramosHtml(r, t) {
  const max = Math.max(...r.tramos.map((x) => x.gbs || 0));
  return r.tramos.map((x) => `<li class="caminos__tramo${x.id === r.cuello ? ' is-cuello' : ''}"><span class="caminos__tn">${esc(t.tramos[x.id])}</span><span class="caminos__tb"><i style="width:${x.gbs ? Math.max(3, (100 * x.gbs) / max).toFixed(1) : 100}%"${x.gbs ? '' : ' class="is-cruza"'}></i></span><span class="caminos__tv">${x.gbs ? `${fmt(x.gbs, Number.isInteger(x.gbs) ? 0 : 1)} GB/s` : esc(t.cruza)}</span></li>`).join('');
}
function htmlCaminos(D, t, inline, H, fuenteDe, enlaces, V) {
  const I = D.inicial;
  const btns = (attr, lista, nombre, sel) => lista.map((id) => `<button type="button" data-k-${attr}="${id}" aria-pressed="${String(id) === String(sel)}" disabled>${nombre(id)}</button>`).join('');
  const campo = (l, ayuda, cuerpo) => `<fieldset class="campo"><legend class="campo__l">${esc(l)}</legend>${cuerpo}${ayuda ? `<small>${inline(ayuda)}</small>` : ''}</fieldset>`;
  const sec = (viajes, cuerpo) => `<div data-k-sec="${viajes}"${viajes.split(' ').includes(I.viaje) ? '' : ' hidden'}>${cuerpo}</div>`;
  const O = CM.OPCIONES;
  const izq = `<section class="mando correr visita pod caminos" data-correr aria-labelledby="dc-t">
  <h2 id="dc-t" class="correr__t">${esc(t.titulo)}</h2>
  ${campo(t.l_viaje, t.ayuda_viaje, `<div class="lista__b correr__jetsons">${btns('viaje', CM.VIAJES, (id) => esc(t.viajes[id].corto), I.viaje)}</div>`)}
  ${CM.VIAJES.map((v) => sec(v, `<p>${inline(t.viajes[v].que)}</p>`)).join('\n  ')}
  ${campo(t.l_modelo, t.ayuda_modelo, `<div class="seg">${btns('modelo', Object.keys(D.modelos), (id) => esc(t.modelos[id]), I.modelo)}</div>`)}
  ${sec('cargar', campo(t.l_origen, t.ayuda_origen, `<div class="seg">${btns('origen', O.origen, (id) => esc(t.origenes[id]), I.origen)}</div>`))}
  ${sec('guardar', campo(t.l_destino, t.ayuda_destino, `<div class="seg">${btns('destino', O.destino, (id) => esc(t.destinos[id]), I.destino)}</div>`) + campo(t.l_que, t.ayuda_que, `<div class="seg">${btns('que', O.que, (id) => esc(t.ques[id]), I.que)}</div>`))}
  ${sec('cargar guardar', campo(t.l_gds, t.ayuda_gds, `<div class="seg">${btns('gds', O.gds, (id) => esc(t.gdss[id]), I.gds)}</div>`))}
  ${sec('juntar', campo(t.l_enlace, t.ayuda_enlace, `<div class="seg">${btns('enlace', O.enlace, (id) => esc(t.enlaces[id]), I.enlace)}</div>`))}
  ${sec('hablar', campo(t.l_tarjetas, t.ayuda_tarjetas, `<div class="seg">${btns('tarjetas', O.tarjetas, (id) => esc(t.tarjetas[id]), I.tarjetas)}</div>`))}
  ${campo(t.l_falla, t.ayuda_falla, `<div class="lista__b">${btns('falla', D.fallas, (id) => esc(t.fallas[id]), I.falla)}</div>`)}
  <p class="sinjs">${esc(t.sin_js)}</p>
</section>`;
  const r0 = CM.viaje(D, I);
  const der = `<section class="lecturas correr__lect" aria-labelledby="dcl-t">
  <h2 id="dcl-t" class="lista__h">${esc(t.lecturas)}</h2>
  <p class="correr__cabe" data-k-frase aria-live="polite">${inline(t.frase_inicial)}</p>
  <div class="lecturas__grid">${['tiempo', 'cuello', 'mueve', 'extra'].map((k) => `<div class="lectura" data-k-lect="${k}"><span class="lectura__l" data-k-l>${esc(k === 'extra' ? t.l_extra[I.viaje] : t.l[k])}</span><b class="lectura__v" data-valor>—</b><span class="lectura__m" data-nota></span></div>`).join('')}</div>
  <p class="lista__g caminos__h">${esc(t.tramos_titulo)}</p>
  <ol class="caminos__tramos" data-k-tramos>${tramosHtml(r0, t)}</ol>
  <p class="pod__leyenda caminos__leyenda"><i class="pod__i caminos__i--ok"></i>${esc(t.leyenda.camino)} <i class="pod__i caminos__i--cuello"></i>${esc(t.leyenda.cuello)} <i class="pod__i caminos__i--caido"></i>${esc(t.leyenda.caido)}</p>
</section>`;
  const abajo = `<section class="pantalla correr__pantalla" aria-labelledby="dcp-t">
  <div class="pantalla__barra"><span class="pantalla__luces" aria-hidden="true"><i></i><i></i><i></i></span><h2 id="dcp-t">${esc(t.pantalla.titulo)}</h2><span class="pantalla__estado" data-k-estado></span></div>
  <div class="pantalla__cuerpo"><p class="pantalla__resp" data-k-pantalla aria-live="polite">${inline(t.pantalla.sin_js)}</p><div class="pod__barra caminos__barra" data-k-barra aria-hidden="true"><span class="pod__b pod__b--c" data-k-barra-c style="width:0%"></span></div><p class="visita__nota pod__nota" data-k-nota></p></div>
</section>`;
  // la tabla (se lee sin JavaScript): cada viaje con Llama 3.1 70B, su tramo más angosto y lo que tarda
  const T2 = t.tabla;
  const filaT = ({ k, r }) => `<tr><td>${esc(t.viajes[r.viaje].corto)}</td><td>${inline(T2.como[k])}</td><td>${esc(t.tramos[r.cuello])} <small>(${fmt(r.cuello_gbs, Number.isInteger(r.cuello_gbs) ? 0 : 1)} GB/s)</small></td><td class="num">${segCaminos(r.s)}</td></tr>`;
  const tabla = `<section class="seccion" id="los-caminos" aria-labelledby="dcq-t">
  <h2 id="dcq-t">${esc(T2.titulo)}</h2>
  <p>${inline(T2.intro)}</p>
  <div class="tabla-envoltura"><table class="tabla tabla--caminos"><thead><tr><th>${esc(T2.viaje)}</th><th>${esc(T2.camino)}</th><th>${esc(T2.angosto)}</th><th class="num">${esc(T2.tarda)}</th></tr></thead><tbody>${D.filas.map(filaT).join('')}</tbody></table></div>
  <h3>${esc(T2.fallas_titulo)}</h3>
  <ul class="pasos-lista">${T2.fallas_lista.map((x) => `<li>${inline(x)}</li>`).join('')}</ul>
  ${enlaces(fuenteDe(T2.hechos || []))}
</section>`;
  const cero = `<details class="tarjeta plegable" id="desde-cero"><summary>${esc(t.cero.titulo)}</summary>${t.cero.bloques.map((b) => `<h3>${inline(b.titulo)}</h3>${b.parrafos.map((p) => `<p>${inline(p)}</p>`).join('')}`).join('')}${enlaces(fuenteDe(t.cero.hechos || []))}</details>`;
  const R = t.retos;
  const retos = `<details class="tarjeta retos" id="retos">
  <summary><span class="retos__t">${esc(R.titulo)} <span class="chip">${esc(R.opcional)}</span></span><span class="metas__n" data-k-metas-n>${esc(R.contador.replace('{n}', '0').replace('{total}', String(Object.keys(R.metas).length)))}</span></summary>
  <p class="retos__bajada">${inline(R.bajada)}</p>
  <section class="reto apuesta" aria-labelledby="dca-t"><h3 id="dca-t">${esc(R.apuesta.titulo)}</h3><p>${inline(R.apuesta.pregunta)}</p><div class="seg">${R.apuesta.opciones.map((o, i) => `<button type="button" data-k-apuesta-o="${i}" aria-pressed="false" disabled>${esc(o)}</button>`).join('')}</div><p class="apuesta__resp" data-k-apuesta-r hidden>${inline(R.apuesta.explica)}</p></section>
  <section class="reto metas" aria-labelledby="dcm-t"><h3 id="dcm-t">${esc(R.metas_titulo)}</h3>
    <ol class="metas__lista">${Object.entries(R.metas).map(([k, m]) => `<li data-k-meta="${k}"><span class="meta__ico" aria-hidden="true"></span><span><b>${inline(m.titulo)}</b><br>${inline(m.como)}</span></li>`).join('')}</ol></section>
  <section class="reto transferencia"><h3>${esc(R.pregunta.titulo)}</h3><p>${inline(R.pregunta.texto)}</p><details class="transferencia__resp"><summary>${esc(R.pregunta.ver)}</summary>${R.pregunta.respuesta.map((p) => `<p>${inline(p)}</p>`).join('')}</details></section>
</details>`;
  return { izq, der, abajo, tabla, cero, retos };
}


// ================================================================ «Visión en tiempo real» (simulador 15)
// La sección «vision» del simulador en los números de motor/camaras.mjs (datosVisionSim: los de la calculadora, con sus
// hechos) y, en V, los marcadores de los escenarios (el inicial y las seis fallas) que dicen los textos y la tabla que
// se lee sin JavaScript. Falla si un escenario, un equipo, una etapa o una meta no tiene su texto.
const ESCENARIOS_V = ['inicial', 'decodificador', 'lote', 'cuatro_k', 'red', 'disco', 'fps30', 'poe', 'nvr', 'teselas', 'fila'];
const cuadrosV = (x) => `${int(x)} ${LANG === 'en' ? 'frames/s' : 'cuadros/s'}`;
const msV = (x) => (Number.isFinite(x) ? `${int(x)} ms` : '∞');
const mbpsV = (x) => `${fmt(x, x < 10 ? 1 : 0)} Mbps`;
const tbV = (x) => `${fmt(x, x < 10 ? 1 : 0)} TB`;
const diasV = (x) => `${fmt(x, x < 10 ? 1 : 0)} ${LANG === 'en' ? 'days' : 'días'}`;
function estadoV(D, k) { return { ...D.inicial, ...(k === 'inicial' ? {} : D.fallas[k]) }; }
function visionDe(sim, H, V) {
  const t = T.simuladores[sim.id].correr;
  if (!t) fail(`simuladores.${sim.id}.correr no existe`);
  const D = datosVisionSim(sim, VISION_J, { equipos, gpus: datos.gpus });
  for (const k of ESCENARIOS_V) if (!t.escenarios[k]) fail(`simuladores.${sim.id}.correr.escenarios.${k} no existe`);
  for (const k of Object.keys(D.fallas)) if (!ESCENARIOS_V.includes(k)) fail(`${sim.id}: la falla «${k}» no está en ESCENARIOS_V`);
  for (const id of D.orden) if (!t.equipos[id]) fail(`simuladores.${sim.id}.correr.equipos.${id} no existe`);
  for (const k of D.metas) if (!t.retos.metas[k]) fail(`simuladores.${sim.id}.correr.retos.metas.${k} no existe`);
  for (const k of Object.keys(t.retos.metas)) if (!D.metas.includes(k)) fail(`simuladores.${sim.id}.correr.retos.metas.${k} no está en vision.metas`);
  for (const k of ['decodificar', 'inferir', 'latencia', 'red', 'disco', 'sin_nvdec', 'sin_inferencia', 'poe', 'nvr']) if (!t.vivo.porque[k]) fail(`simuladores.${sim.id}.correr.vivo.porque.${k} no existe`);
  const filas = ESCENARIOS_V.map((k) => ({ k, e: estadoV(D, k), r: CA.flujo(D, estadoV(D, k)) }));
  for (const { k, e, r } of filas) Object.assign(V, {
    [`vis_${k}_camaras`]: int(e.camaras), [`vis_${k}_dec_dem`]: cuadrosV(r.dec_dem), [`vis_${k}_dec_cap`]: cuadrosV(r.dec_cap), [`vis_${k}_inf_dem`]: cuadrosV(r.inf_dem), [`vis_${k}_inf_cap`]: cuadrosV(r.inf_cap),
    [`vis_${k}_lat`]: msV(r.lat_sin_fila), [`vis_${k}_espera`]: msV(r.t_espera), [`vis_${k}_inf_ms`]: msV(r.t_inf), [`vis_${k}_red`]: mbpsV(r.red_dem), [`vis_${k}_tb`]: tbV(r.disco_dem), [`vis_${k}_dias`]: diasV(r.dias_caben),
    [`vis_${k}_dec_pct`]: int(100 * r.dec_uso), [`vis_${k}_inf_pct`]: int((100 * r.inf_llega) / r.inf_cap), [`vis_${k}_lote`]: int(r.lote), [`vis_${k}_disco_tb`]: `${int(e.disco_tb)} TB`, [`vis_${k}_red_cap`]: mbpsV(e.red),
  });
  const R = Object.fromEntries(filas.map(({ k, r }) => [k, r]));
  const caben = Object.fromEntries(D.orden.map((id) => [id, CA.caben(D, { ...D.inicial, equipo: id, gpus: 1 })]));
  for (const [id, n] of Object.entries(caben)) V[`vis_caben_${id}`] = int(n);
  // la misma falla, arreglada: el lote de una vuelta, a 5 cuadros/s, con H.265, a 1 GbE, el disco que alcanza
  const fps5 = CA.flujo(D, { ...estadoV(D, 'fps30'), fps: D.inicial.fps }), lote1 = CA.flujo(D, { ...estadoV(D, 'lote'), lote: 1 });
  const k265 = CA.flujo(D, { ...estadoV(D, 'disco'), codec: 'h265' }), l4dec = CA.flujo(D, { ...estadoV(D, 'decodificador'), equipo: 't4' });
  const E4 = D.equipos.t4, EL4 = D.equipos.l4, EN = D.equipos.nano;
  Object.assign(V, {
    vis_meta_lat: msV(D.inicial.latencia_ms), vis_entrada: `${int(D.entrada)} × ${int(D.entrada)}`, vis_k4: fmt(D.bitrate.k4, 2), vis_k265: fmt(D.bitrate.k265, 2),
    vis_px_4k: int(R.cuatro_k.px), vis_reescala_1080: fmt(R.inicial.reescala, 1), vis_reescala_4k: fmt(R.cuatro_k.reescala, 1),
    vis_bitrate: mbpsV(R.inicial.bitrate), vis_bitrate_4k: mbpsV(R.cuatro_k.bitrate),
    vis_t4_motores: int(E4.nvdec.motores), vis_l4_motores: int(EL4.nvdec.motores), vis_turing_motor: cuadrosV(E4.nvdec.por_motor.h264), vis_ada_motor: cuadrosV(EL4.nvdec.por_motor.h264),
    vis_t4_dec: cuadrosV(E4.nvdec.fps.h264), vis_l4_dec: cuadrosV(EL4.nvdec.fps.h264), vis_nano_dec: cuadrosV(EN.nvdec.fps.h264), vis_nano_dec_265: cuadrosV(EN.nvdec.fps.h265),
    vis_t4_ms: `${fmt(E4.piso.ms.s, 1)} ms`, vis_nano_ms: `${fmt(EN.piso.ms.s, 2)} ms`, vis_t4_inf: cuadrosV(1000 / E4.piso.ms.s), vis_nano_inf: cuadrosV(1000 / EN.piso.ms.s), vis_l4_inf: cuadrosV(EL4.ds.fps),
    vis_k_trk: fmt(EL4.ds.fps_nvdcf / EL4.ds.fps, 2), vis_l4_trk: cuadrosV(EL4.ds.fps_nvdcf),
    vis_fps5_inf: cuadrosV(fps5.inf_dem), vis_fps30_veces: int(R.fps30.inf_dem / fps5.inf_dem), vis_lote1_lat: msV(lote1.lat_sin_fila), vis_lote1_espera: msV(lote1.t_espera),
    vis_h265_tb: tbV(k265.disco_dem), vis_h265_dias: diasV(k265.dias_caben), vis_t4_dec_pct16: int(100 * l4dec.dec_uso),
    vis_4k_veces_red: fmt(R.cuatro_k.red_dem / R.disco.red_dem, 2), vis_red_100: mbpsV(100),
  });
  // la parte B: el PoE, el NVR, las teselas, la fila (modelo M/D/1) y los dos 4U
  const P = D.poe, N = D.nvr, wV = (x) => `${fmt(x, Number.isInteger(x) ? 0 : 1)} W`;
  const t4_40 = CA.flujo(D, { ...D.inicial, equipo: 't4', gpus: 1, camaras: 40 });
  const l4_1 = CA.flujo(D, { ...estadoV(D, 'teselas'), gpus: 1 });
  let dosL4 = 1; while (dosL4 < D.max_gpus && !CA.flujo(D, { ...D.inicial, equipo: 'l4', gpus: dosL4, camaras: D.camaras_max, teselas: 'si', grabar: false }).sin_perder) dosL4++;
  const dosR = CA.flujo(D, { ...D.inicial, equipo: 'l4', gpus: dosL4, camaras: D.camaras_max, teselas: 'si', grabar: false });
  const nvr1080 = CA.flujo(D, { ...estadoV(D, 'nvr'), resolucion: '1080p' });
  Object.assign(V, {
    vis_poe_puertos: int(P.switches.grande.puertos), vis_poe_reserva: wV(P.clase_w), vis_poe_cam_w: wV(P.cam_w), vis_poe_pide: wV(P.switches.grande.puertos * P.clase_w),
    vis_poe_cam_suma: wV(P.switches.grande.puertos * P.cam_w), vis_poe_grande_w: wV(P.switches.grande.w), vis_poe_chico_w: wV(P.switches.chico.w),
    vis_poe_prenden: int(R.poe.poe.prenden), vis_poe_apagadas: int(R.poe.poe.apagadas),
    vis_nvr_canales: int(N.canales), vis_nvr_cap: mbpsV(N.mbps), vis_nvr_tb: `${int(N.bahias * N.tb_disco)} TB`, vis_nvr_mbps: mbpsV(R.nvr.nvr.mbps), vis_nvr_1080: mbpsV(nvr1080.nvr.mbps),
    vis_nvr_dias_1080: diasV(Math.min(D.inicial.disco_tb, N.bahias * N.tb_disco) / R.decodificador.tb_dia),
    vis_teselas_n: int(R.teselas.teselas), vis_teselas_inf: cuadrosV(R.teselas.inf_dem), vis_teselas_cap: cuadrosV(R.teselas.inf_cap), vis_teselas_sin: cuadrosV(R.teselas.inf_dem / R.teselas.teselas), vis_teselas_l4: int(Math.ceil(R.teselas.inf_dem / l4_1.inf_cap)),
    vis_fila_pct: int(100 * R.fila.dec_uso), vis_fila_ms: msV(R.fila.t_fila), vis_fila_lat: msV(R.fila.lat_sin_fila), vis_fila_con: msV(R.fila.lat_fila), vis_fila_40: fmt(t4_40.t_fila, 1) + ' ms', vis_fila_40_pct: int(100 * t4_40.dec_uso),
    vis_dos_l4: int(dosL4), vis_dos_servidores: int(dosR.servidores), vis_dos_inf: cuadrosV(dosR.inf_dem), vis_por_4u: int(D.por_4u), vis_camaras_max: int(D.camaras_max),
  });
  // «Ármala»: el borde de 16 cámaras con un switch u otro, analizado en una T4 o en la Orin Nano (site/armado.js, encenderVision)
  const NA = D.inicial.disco_tb, resumen = (x) => ({ dec: x.dec_dem, dec_cap: x.dec_cap, inf: x.inf_llega, analiza: Math.min(x.inf_llega, x.inf_cap || 0), lat: x.lat, dec_uso: x.dec_uso, inf_uso: x.inf_cap ? x.inf_llega / x.inf_cap : Infinity, red_uso: x.red_uso, mbps: x.red_dem });
  const enArmado = (eq, sw) => CA.flujo(D, { ...D.inicial, equipo: eq, gpus: 1, camaras: P.switches.grande.puertos, switch: sw, graba: 'servidor' });
  const armado = { camaras: P.switches.grande.puertos, clase_w: P.clase_w, mbps_cam: R.inicial.bitrate, srv_tb: NA, nvr: { canales: N.canales, mbps: N.mbps, tb: N.bahias * N.tb_disco }, sw: {}, t4: {}, nano: {}, tb_dia: {} };
  for (const sw of Object.keys(P.switches)) {
    const a = enArmado('t4', sw);
    armado.sw[sw] = { w: P.switches[sw].w, prenden: a.poe.prenden };
    armado.t4[sw] = resumen(a); armado.nano[sw] = resumen(enArmado('nano', sw)); armado.tb_dia[sw] = a.tb_dia;
  }
  Object.assign(V, { vis_armado_chico: int(armado.sw.chico.prenden), vis_armado_nano_pct: int(100 * armado.nano.grande.dec_uso), vis_armado_t4_pct: int(100 * armado.t4.grande.dec_uso) });
  Object.defineProperty(D, 'armado', { value: JSON.parse(JSON.stringify(armado, (k, v) => (v === Infinity ? null : v))), enumerable: false });
  Object.defineProperty(D, 'filas', { value: filas, enumerable: false });
  return D;
}

// las etapas del cuadro (lo pinta igual site/camaras.js): de las cámaras al disco, con lo que pide contra lo que da
function etapasHtml(r, t) {
  const fila = (id, uso, txt) => `<li class="caminos__tramo vision__etapa${uso > 1 ? ' is-caido' : uso > 0.8 ? ' is-cuello' : ''}" data-v-etapa="${id}"><span class="caminos__tn">${esc(t.etapas[id])}</span><span class="caminos__tb"><i style="width:${uso === null ? 100 : Math.max(3, Math.min(100, 100 * uso)).toFixed(1)}%"${uso === null ? ' class="is-cruza"' : ''}></i></span><span class="caminos__tv">${txt}</span></li>`;
  return [
    fila('poe', r.poe.uso, `${fmt(r.poe.dem, 1)} / ${int(r.poe.cap)} W${r.poe.switches > 1 ? ` × ${r.poe.switches}` : ''}`),
    fila('red', r.red_uso, `${mbpsV(r.red_dem)} / ${mbpsV(r.red_cap)}`),
    fila('decodificar', r.dec_uso, `${int(100 * r.dec_uso)} %`),
    fila('preparar', null, `${fmt(r.reescala, 1)} → 1`),
    fila('inferir', r.inf_uso, `${int(100 * r.inf_uso)} %`),
    fila('grabar', r.disco_uso, `${tbV(r.disco_dem)} / ${int(r.disco_cap)} TB`),
  ].join('');
}
function latHtml(r, t, meta) {
  const tot = Math.max(meta, Number.isFinite(r.lat_fila) ? r.lat_fila : r.lat_sin_fila) * 1.08;
  const seg = (k, v) => `<span class="vision__lat-s vision__lat-s--${k}" style="width:${((100 * v) / tot).toFixed(2)}%" title="${esc(t.lat[k])}"></span>`;
  return `<div class="vision__lat" data-v-lat aria-hidden="true">${seg('dec', r.t_dec)}${seg('espera', r.t_espera)}${seg('inf', r.t_inf)}${seg('trk', r.t_trk)}${seg('fila', Number.isFinite(r.t_fila) ? r.t_fila : 0)}<i class="vision__lat-meta" style="left:${((100 * meta) / tot).toFixed(2)}%"></i></div>
  <p class="pod__leyenda vision__leyenda">${['dec', 'espera', 'inf', 'trk', 'fila'].map((k) => `<i class="pod__i vision__lat-s--${k}"></i>${esc(t.lat[k])}`).join(' ')} <i class="pod__i vision__i--meta"></i>${esc(t.lat.meta)}</p>`;
}
function htmlVision(D, t, inline, H, fuenteDe, enlaces, V) {
  const I = D.inicial, O = CA.OPCIONES;
  const btns = (attr, lista, nombre, sel) => lista.map((id) => `<button type="button" data-v-${attr}="${id}" aria-pressed="${String(id) === String(sel)}" disabled>${nombre(id)}</button>`).join('');
  const campo = (l, ayuda, cuerpo, extra = '') => `<fieldset class="campo"${extra}><legend class="campo__l">${esc(l)}</legend>${cuerpo}${ayuda ? `<small>${inline(ayuda)}</small>` : ''}</fieldset>`;
  const izq = `<section class="mando correr visita pod caminos vision" data-correr aria-labelledby="vc-t">
  <h2 id="vc-t" class="correr__t">${esc(t.titulo)}</h2>
  <div class="precarga" data-precarga hidden></div>
  ${campo(t.l_escenario, t.ayuda_escenario, `<div class="lista__b correr__jetsons">${btns('escenario', ESCENARIOS_V, (k) => esc(t.escenarios[k].corto), 'inicial')}</div>`)}
  ${campo(t.l_equipo, t.ayuda_equipo, `<div class="lista__b">${btns('equipo', D.orden, (id) => esc(t.equipos[id]), I.equipo)}</div>`)}
  ${campo(t.l_gpus, t.ayuda_gpus, `<div class="seg seg--gpus">${btns('gpus', Array.from({ length: D.max_gpus }, (_, i) => i + 1), (n) => String(n), I.gpus)}</div>`, ` data-v-solo-gpus${D.equipos[I.equipo].tipo === 'gpu' ? '' : ' hidden'}`)}
  <div class="campo campo--conv"><span class="campo__l" id="vcam-l">${esc(t.l_camaras)}</span>
    <div class="paso-n"><button type="button" class="paso-n__b" data-v-mas="-1" aria-label="${esc(t.menos)}" disabled>−</button><output data-v-out="camaras" aria-labelledby="vcam-l">${int(I.camaras)}</output><button type="button" class="paso-n__b" data-v-mas="1" aria-label="${esc(t.mas)}" disabled>+</button></div>
    <input type="range" data-v-camaras aria-labelledby="vcam-l" min="1" max="${D.camaras_max}" step="1" value="${I.camaras}" disabled>
    <small>${inline(t.ayuda_camaras)}</small></div>
  ${campo(t.l_fps, t.ayuda_fps, `<div class="seg">${btns('fps', O.fps, (v) => String(v), I.fps)}</div>`)}
  ${campo(t.l_resolucion, t.ayuda_resolucion, `<div class="seg">${btns('resolucion', O.resolucion, (v) => esc(t.resoluciones[v]), I.resolucion)}</div>`)}
  ${campo(t.l_lote, t.ayuda_lote, `<div class="seg">${btns('lote', O.lote, (v) => esc(t.lotes[v]), I.lote)}</div>`)}
  <details class="vision__mas"><summary>${esc(t.mas_camara)}</summary>
  ${campo(t.l_codec, t.ayuda_codec, `<div class="seg">${btns('codec', O.codec, (v) => esc(t.codecs[v]), I.codec)}</div>`)}
  ${campo(t.l_fps_cam, t.ayuda_fps_cam, `<div class="seg">${btns('fps_cam', O.fps_cam, (v) => String(v), I.fps_cam)}</div>`)}
  ${campo(t.l_modelo, t.ayuda_modelo, `<div class="seg">${btns('modelo', O.modelo, (v) => `YOLO26${v}`, I.modelo)}</div>`)}
  ${campo(t.l_tracker, t.ayuda_tracker, `<div class="seg">${btns('tracker', O.tracker, (v) => esc(t.trackers[v]), I.tracker)}</div>`)}
  ${campo(t.l_teselas, t.ayuda_teselas, `<div class="seg">${btns('teselas', O.teselas, (v) => esc(t.teselas[v]), I.teselas)}</div>`)}
  ${campo(t.l_reid, t.ayuda_reid, `<div class="seg">${btns('reid', O.reid, (v) => esc(t.reids[v]), I.reid)}</div>`)}
  </details>
  <details class="vision__mas"><summary>${esc(t.mas_red)}</summary>
  ${campo(t.l_red, t.ayuda_red, `<div class="seg">${btns('red', O.red, (v) => esc(t.redes[v]), I.red)}</div>`)}
  ${campo(t.l_dias, t.ayuda_dias, `<div class="seg">${btns('dias', O.dias, (v) => String(v), I.dias)}</div>`)}
  ${campo(t.l_disco, t.ayuda_disco, `<div class="seg">${btns('disco_tb', O.disco_tb, (v) => `${v} TB`, I.disco_tb)}</div>`)}
  ${campo(t.l_switch, t.ayuda_switch, `<div class="seg">${btns('switch', O.switch, (v) => esc(t.switches[v]), I.switch)}</div>`)}
  ${campo(t.l_graba, t.ayuda_graba, `<div class="seg">${btns('graba', O.graba, (v) => esc(t.grabas[v]), I.graba)}</div>`)}
  </details>
  <p class="sinjs">${esc(t.sin_js)}</p>
</section>`;
  const r0 = CA.flujo(D, I);
  const lectura = (k, v, cl, n) => `<div class="lectura lectura--${cl}" data-v-lect="${k}"><span class="lectura__l">${esc(t.l[k])}</span><b class="lectura__v" data-valor>${v}</b><span class="lectura__m" data-nota>${n}</span></div>`;
  const der = `<section class="lecturas correr__lect" aria-labelledby="vcl-t">
  <h2 id="vcl-t" class="lista__h">${esc(t.lecturas)}</h2>
  <p class="correr__cabe is-bien" data-v-frase aria-live="polite">${inline(t.frase_inicial)}</p>
  <div class="lecturas__grid">
  ${lectura('decodificar', `${int(100 * r0.dec_uso)} %`, 'ambar', `${cuadrosV(r0.dec_dem)} / ${cuadrosV(r0.dec_cap)}`)}
  ${lectura('inferir', `${int(100 * r0.inf_uso)} %`, 'verde', `${cuadrosV(r0.inf_dem)} / ${cuadrosV(r0.inf_cap)}`)}
  ${lectura('latencia', msV(r0.lat), 'verde', `${esc(t.meta)} ${msV(I.latencia_ms)}`)}
  ${lectura('disco', diasV(r0.dias_caben), 'verde', `${esc(t.pides)} ${diasV(I.dias)}`)}
  ${lectura('poe', `${int(r0.poe.prenden)} / ${int(I.camaras)}`, 'verde', `${fmt(r0.poe.dem, 1)} / ${int(r0.poe.cap)} W`)}
  </div>
  <p class="lista__g caminos__h">${esc(t.lat_titulo)}</p>
  ${latHtml(r0, t, I.latencia_ms)}
  <p class="lista__g caminos__h">${esc(t.etapas_titulo)}</p>
  <ol class="caminos__tramos" data-v-etapas>${etapasHtml(r0, t)}</ol>
</section>`;
  const abajo = `<section class="pantalla correr__pantalla" aria-labelledby="vcp-t">
  <div class="pantalla__barra"><span class="pantalla__luces" aria-hidden="true"><i></i><i></i><i></i></span><h2 id="vcp-t">${esc(t.pantalla.titulo)}</h2><span class="pantalla__estado" data-v-estado></span></div>
  <div class="pantalla__cuerpo"><p class="pantalla__resp" data-v-pantalla aria-live="polite">${inline(t.pantalla.sin_js)}</p><p class="visita__nota pod__nota" data-v-nota></p></div>
</section>`;
  // la tabla (se lee sin JavaScript): el inicial y las seis fallas, con lo que pide cada etapa y lo que falla
  const T2 = t.tabla;
  const celda = (dem, cap, f) => `<td class="num${dem > cap ? ' no-cumple' : ''}">${f(dem)}<br><small>${f(cap)}</small></td>`;
  const filaT = ({ k, e, r }) => `<tr><td><b>${esc(t.escenarios[k].corto)}</b><br><small>${esc(t.equipos[e.equipo])}${D.equipos[e.equipo].tipo === 'gpu' ? ` × ${e.gpus}` : ''} · ${int(e.camaras)} ${esc(T2.camaras)}</small></td><td class="num${r.poe.apagadas ? ' no-cumple' : ''}">${fmt(r.poe.dem, 0)}<br><small>${fmt(r.poe.cap, 0)}${r.poe.switches > 1 ? ` × ${r.poe.switches}` : ''}</small></td>${celda(r.dec_dem, r.dec_cap, (x) => int(x))}${celda(r.inf_dem, r.inf_cap, (x) => int(x))}<td class="num${r.lat_sin_fila > e.latencia_ms ? ' no-cumple' : ''}">${msV(r.lat_sin_fila)}${r.t_fila >= 1 && Number.isFinite(r.t_fila) ? `<br><small>${esc(T2.fila.replace('{ms}', msV(r.t_fila)))}</small>` : ''}</td>${celda(r.red_dem, e.red, (x) => fmt(x, 0))}${celda(r.disco_dem, r.disco_cap, (x) => fmt(x, 1))}<td>${r.fallas.length ? r.fallas.map((f) => esc(T2.falla[f])).join(', ') : esc(T2.ok)}</td></tr>`;
  const tabla = `<section class="seccion" id="los-escenarios" aria-labelledby="vcq-t">
  <h2 id="vcq-t">${esc(T2.titulo)}</h2>
  <p>${inline(T2.intro)}</p>
  <div class="tabla-envoltura"><table class="tabla tabla--caminos tabla--vision"><thead><tr><th>${esc(T2.escenario)}</th><th class="num">${esc(T2.poe)}</th><th class="num">${esc(T2.dec)}</th><th class="num">${esc(T2.inf)}</th><th class="num">${esc(T2.lat)}</th><th class="num">${esc(T2.red)}</th><th class="num">${esc(T2.disco)}</th><th>${esc(T2.que)}</th></tr></thead><tbody>${D.filas.map(filaT).join('')}</tbody></table></div>
  <p class="nota">${inline(T2.nota)}</p>
  <h3>${esc(T2.fallas_titulo)}</h3>
  <ul class="pasos-lista">${ESCENARIOS_V.filter((k) => k !== 'inicial').map((k) => `<li><b>${esc(t.escenarios[k].corto)}.</b> ${inline(t.escenarios[k].que)}</li>`).join('')}</ul>
  ${enlaces(fuenteDe(T2.hechos || []))}
</section>`;
  const cero = `<details class="tarjeta plegable" id="desde-cero"><summary>${esc(t.cero.titulo)}</summary>${t.cero.bloques.map((b) => `<h3>${inline(b.titulo)}</h3>${b.parrafos.map((p) => `<p>${inline(p)}</p>`).join('')}`).join('')}${enlaces(fuenteDe(t.cero.hechos || []))}</details>`;
  const R = t.retos;
  const retos = `<details class="tarjeta retos" id="retos">
  <summary><span class="retos__t">${esc(R.titulo)} <span class="chip">${esc(R.opcional)}</span></span><span class="metas__n" data-v-metas-n>${esc(R.contador.replace('{n}', '0').replace('{total}', String(Object.keys(R.metas).length)))}</span></summary>
  <p class="retos__bajada">${inline(R.bajada)}</p>
  <section class="reto apuesta" aria-labelledby="vca-t"><h3 id="vca-t">${esc(R.apuesta.titulo)}</h3><p>${inline(R.apuesta.pregunta)}</p><div class="seg">${R.apuesta.opciones.map((o, i) => `<button type="button" data-v-apuesta-o="${i}" aria-pressed="false" disabled>${esc(o)}</button>`).join('')}</div><p class="apuesta__resp" data-v-apuesta-r hidden>${inline(R.apuesta.explica)}</p></section>
  <section class="reto metas" aria-labelledby="vcm-t"><h3 id="vcm-t">${esc(R.metas_titulo)}</h3>
    <ol class="metas__lista">${Object.entries(R.metas).map(([k, m]) => `<li data-v-meta="${k}"><span class="meta__ico" aria-hidden="true"></span><span><b>${inline(m.titulo)}</b><br>${inline(m.como)}</span></li>`).join('')}</ol></section>
  <section class="reto transferencia"><h3>${esc(R.pregunta.titulo)}</h3><p>${inline(R.pregunta.texto)}</p><details class="transferencia__resp"><summary>${esc(R.pregunta.ver)}</summary>${R.pregunta.respuesta.map((p) => `<p>${inline(p)}</p>`).join('')}</details></section>
</details>`;
  return { izq, der, abajo, tabla, cero, retos };
}

// ================================================================ «El modelo gigante» (simulador 16, partes A y B)
// La sección «gigante» del simulador (el inicial, los escenarios, los modelos de las tablas y las metas) en los números de
// motor/gigante.mjs, que son los de la calculadora «Corre tu modelo» (las tablas horneadas, TT). En V, los marcadores de
// sus textos: cada escenario, las tablas de los gigantes y la apuesta, y los hechos de las paradas 3 a 5 (la fibra, el
// NVLink, la luz de cada equipo, la carga de los pesos) con su fuente. Falla si un escenario, un modelo, una parada o
// una meta no tiene su texto, o si un modelo de las tablas no está en el catálogo.
const ESCENARIOS_G = ['inicial', 'millon', 'ocho_bits', 'no_cabe', 'receta', 'b300', 'expertos', 'denso', 'dos_kimi', 'dos_bf16', 'dos_ep', 'cae_una', 'cae_n1', 'rack_millon'];
const gbG = (x) => `${fmt(x, x < 10 ? 2 : x < 100 ? 1 : 0)} GB`;
const tokG = (x) => `${fmt(x, x < 100 ? 1 : 0)} tokens/s`;
const pctG = (x) => `${int(100 * x)} %`;
const msG = (s) => (s * 1000 < 0.1 ? `${fmt(s * 1e6, 1)} µs` : `${fmt(s * 1000, s * 1000 < 10 ? 2 : 1)} ms`);
const segG = (s) => `${fmt(s, s < 10 ? 1 : 0)} s`;
const kwG = (x) => `${fmt(x, Number.isInteger(x) ? 0 : 1)} kW`;
function estadoG(D, k) { return { ...D.inicial, ...(k === 'inicial' ? {} : D.escenarios[k]) }; }
const rG = (e) => ({ modelo: e.modelo, formato: e.formato, contexto: e.contexto, kv_bits: e.kv_bits });
// el estado de una parada, como lo corre el panel (site/gigante.js: correr)
const correrG = (e) => e.parada === 'dos' ? GI.dosCajas(TT, rG(e), { caja: e.equipo, servidores: e.servidores, reparto: e.reparto, b: e.b })
  : e.parada === 'cae' ? GI.seCae(TT, rG(e), { montaje: e.montaje, caja: e.equipo, reparto: e.reparto, b: e.b })
  : e.parada === 'rack' ? GI.rack(TT, rG(e), { equipo: e.rack, b: e.b })
  : GI.caja(TT, rG(e), { equipo: e.equipo, b: e.b });
// los hechos de las paradas 3 a 5 (content/calculadora/gigantes.json), con su fuente y su fecha: { id, hecho, n, x } →
// el número n del hecho (por x); los de la carga, de la guía (los caminos de «El DGX por dentro»)
const HECHOS_GB = [
  ['red_b200', 'dgx_b200_red', 0, 'gbps'], ['red_b300', 'dgx_b300_red', 0, 'gbps'], ['nvlink_b200', 'dgx_b200_nvlink', 0, 'gbs'], ['nvlink_b300', 'b300_nvlink', 0, 'gbs'],
  ['nvlink_gb200', 'gb200_nvl72_nvlink', 0, 'gbs'], ['nvlink_gb300', 'gb300_nvl72_nvlink', 0, 'gbs'], ['kw_b200', 'dgx_b200_kw', 0, 'kw'], ['kw_b300', 'dgx_b300_kw_max', 0, 'kw'],
  ['fuentes_b300', 'dgx_b300_fuentes', 0, 'n'], ['kw_gb200', 'gb200_nvl72_kw', 0, 'kw'], ['kw_gb300', 'gb300_nvl72_kw', 0, 'kw'], ['mem_gb200', 'gb200_nvl72_memoria', 0, 'gb'], ['mem_gb300', 'gb300_nvl72_memoria_gpu', 0, 'gb'],
  ['gpus_gb200', 'gb200_nvl72_gpus', 0, 'n'], ['bandejas_gb300', 'gb300_nvl72_bandejas', 0, 'n'],
];
function giganteDe(sim, H, V) {
  const t = T.simuladores[sim.id].correr;
  if (!t) fail(`simuladores.${sim.id}.correr no existe`);
  const G0 = sim.gigante, TM = TT.tu_modelo;
  const D = { inicial: G0.inicial, escenarios: G0.escenarios, tabla: G0.tabla, tabla_b: G0.tabla_b, metas: G0.metas, equipos: GI.EQUIPOS, formatos: GI.FORMATOS, contextos: GI.CONTEXTOS, conversaciones: GI.CONVERSACIONES,
    paradas: GI.PARADAS, repartos: GI.REPARTOS, servidores: GI.SERVIDORES, montajes: GI.MONTAJES, racks: GI.RACKS };
  for (const k of ESCENARIOS_G) if (!t.escenarios[k]) fail(`simuladores.${sim.id}.correr.escenarios.${k} no existe`);
  for (const k of Object.keys(G0.escenarios)) if (!ESCENARIOS_G.includes(k)) fail(`${sim.id}: el escenario «${k}» no está en ESCENARIOS_G`);
  for (const k of G0.metas) if (!t.retos.metas[k]) fail(`simuladores.${sim.id}.correr.retos.metas.${k} no existe`);
  for (const k of Object.keys(t.retos.metas)) if (!G0.metas.includes(k)) fail(`simuladores.${sim.id}.correr.retos.metas.${k} no está en gigante.metas`);
  for (const id of [...G0.tabla, ...G0.tabla_b]) if (!TM.modelos.some((m) => m.id === id)) fail(`${sim.id}: el modelo «${id}» de la tabla no está en modelos.json`);
  for (const id of GI.EQUIPOS) if (!t.equipos[id]) fail(`simuladores.${sim.id}.correr.equipos.${id} no existe`);
  for (const id of GI.RACKS) if (!t.racks[id]) fail(`simuladores.${sim.id}.correr.racks.${id} no existe`);
  for (const id of GI.REPARTOS) if (!t.repartos[id]) fail(`simuladores.${sim.id}.correr.repartos.${id} no existe`);
  for (const id of GI.MONTAJES) if (!t.montajes[id]) fail(`simuladores.${sim.id}.correr.montajes.${id} no existe`);
  for (const id of GI.PARADAS) if (!t.paradas[id]) fail(`simuladores.${sim.id}.correr.paradas.${id} no existe`);
  for (const k of ['contexto', 'receta', 'pesos', 'una_conversacion', 'cabezas', 'esperan', 'lenta', 'reparto_ep', 'reparto_motor']) if (!t.vivo.porque[k]) fail(`simuladores.${sim.id}.correr.vivo.porque.${k} no existe`);
  for (const [id] of HECHOS_GB) if (!t.hechos_b.filas[id]) fail(`simuladores.${sim.id}.correr.hechos_b.filas.${id} no existe`);
  const R = Object.fromEntries(ESCENARIOS_G.map((k) => [k, correrG(estadoG(D, k))]));
  for (const [k, r] of Object.entries(R)) {
    Object.assign(V, {
      [`gg_${k}_pesos`]: gbG(r.pesos.gb), [`gg_${k}_gpu`]: gbG(r.pesos_gpu + r.prog_gpu), [`gg_${k}_util`]: gbG(r.util_gpu), [`gg_${k}_kv`]: gbG(r.kv_gb), [`gg_${k}_caben`]: int(r.caben), [`gg_${k}_b`]: int(r.b),
      [`gg_${k}_esperan`]: int(r.esperan), [`gg_${k}_n`]: int(r.n), [`gg_${k}_copias`]: int(r.copias), [`gg_${k}_contexto`]: `${int(r.contexto)} tokens`,
      [`gg_${k}_vel`]: r.banda ? tokG(r.banda.esperado) : '—', [`gg_${k}_piso`]: r.banda ? tokG(r.banda.piso) : '—', [`gg_${k}_techo`]: r.banda ? tokG(r.banda.techo) : '—',
      [`gg_${k}_frac`]: r.moe ? pctG(r.moe.frac) : '—', [`gg_${k}_leido`]: r.moe ? gbG(r.moe.leido_gb) : '—', [`gg_${k}_receta`]: r.receta ? int(r.receta.gpus) : '—',
      [`gg_${k}_kw`]: r.kw ? kwG(r.kw) : '—', [`gg_${k}_gpus`]: int(r.gpus.length),
    });
    if (r.cable) Object.assign(V, { [`gg_${k}_cable`]: msG(r.cable.paso), [`gg_${k}_veces`]: int(r.cable.veces), [`gg_${k}_lat`]: msG(r.cable.latencia), [`gg_${k}_ancho`]: msG(r.cable.ancho) });
    if (r.una) Object.assign(V, { [`gg_${k}_una_vel`]: r.una.banda ? tokG(r.una.banda.esperado) : '—', [`gg_${k}_una_caben`]: int(r.una.caben) });
    if (r.caida) Object.assign(V, { [`gg_${k}_cortadas`]: int(r.caida.cortadas), [`gg_${k}_quedan`]: int(r.caida.quedan), [`gg_${k}_caben_despues`]: int(r.caida.caben_despues), [`gg_${k}_parte`]: gbG(r.vuelve.parte_gb), [`gg_${k}_u2`]: r.vuelve.u2 ? segG(r.vuelve.u2.s) : '—', [`gg_${k}_red`]: r.vuelve.red ? segG(r.vuelve.red.s) : '—', [`gg_${k}_n1_kw`]: r.n1.kw ? kwG(r.n1.kw) : '—' });
    if (r.rack) Object.assign(V, { [`gg_${k}_libres`]: int(r.libres) });
  }
  // lo que se repite en los textos: la memoria de cada GPU, la apuesta (Ergo de 1 a 32 conversaciones) y el KV en 8 bits
  const caja = (e) => GI.caja(TT, rG(e), { equipo: e.equipo, b: e.b });
  const e1 = R.inicial, e32 = caja({ ...D.inicial, b: 32 }), kv8 = caja({ ...estadoG(D, 'millon'), kv_bits: 8 });
  const ds1 = caja({ ...estadoG(D, 'expertos'), b: 1 }), kb1c = TM.gigantes.mediciones.find((m) => m.id === TM.gigantes.ajuste.t_fijo.medicion).cruce,
    kb1 = caja({ ...estadoG(D, 'b300'), contexto: kb1c.isl + kb1c.osl, b: 1 });   // en las condiciones de la medición (revisión final, fase 6)
  Object.assign(V, {
    gg_b200_mem: gbG(TT.tu_modelo.gigantes.equipos.find((e) => e.id === 'dgx_b200').memoria_gpu_gb.valor), gg_b300_mem: gbG(TT.tu_modelo.gigantes.equipos.find((e) => e.id === 'dgx_b300').memoria_gpu_gb.valor),
    gg_b300_util_gpu: gbG(R.b300.util_gpu), gg_margen: pctG(e1.margen), gg_prog: gbG(e1.prog),
    gg_ergo_leido1: gbG(e1.moe.leido_gb), gg_ergo_leido32: gbG(e32.moe.leido_gb), gg_ergo_frac32: pctG(e32.moe.frac), gg_ergo_frac1: pctG(e1.moe.frac), gg_ergo_veces: fmt(e32.moe.leido_gb / e1.moe.leido_gb, 1),
    gg_ergo_e: int(e1.moe.expertos), gg_ergo_k: int(e1.moe.por_token), gg_ergo_vel32: tokG(e32.banda.esperado), gg_ergo_p: `${fmt(e1.modelo.P / 1e12, 1)}`, gg_ergo_a: `${int(e1.modelo.A / 1e9)}`,
    gg_kv8_caben: int(kv8.caben), gg_kv8_kv: gbG(kv8.kv_gb),
    gg_ds_frac1: pctG(ds1.moe.frac), gg_ds_leido1: gbG(ds1.moe.leido_gb), gg_ds_vel1: tokG(ds1.banda.esperado), gg_ds_e: int(ds1.moe.expertos), gg_ds_k: int(ds1.moe.por_token), gg_ds_encendidos: int(Math.round(R.expertos.moe.encendidos)),
    gg_kimi_receta_motor: R.receta.receta ? (T.calculadora.tu_modelo.motores[R.receta.receta.motor] || R.receta.receta.motor) : '—', gg_kimi_b1_vel: tokG(kb1.banda.esperado), gg_kimi_med_isl: fmt(kb1c.isl, 0), gg_kimi_med_osl: fmt(kb1c.osl, 0), gg_kimi_med: kb1.medicion ? tokG(kb1.medicion.tok_s) : '—',
  });
  // los hechos de las paradas 3 a 5 (con su fuente, en la tabla «Los números de la parte B»)
  const nH = (id, n = 0) => numeroRef(GIGANTES_H, { hecho: id, n }, `${sim.id}.hechos_b.${id}`);
  const red2 = MO_equipo('dgx_b200').red_gbs, red3 = MO_equipo('dgx_b300').red_gbs, nvl = nH('dgx_b200_nvlink');
  const alfa = TT.calc.com.entradas.find((e) => e.id === 'a').valor, CG = TT.guia.carga;
  Object.assign(V, {
    gg_red_b200: `${int(nH('dgx_b200_red'))} Gb/s`, gg_red_b300: `${int(nH('dgx_b300_red'))} Gb/s`, gg_red_b200_gbs: `${int(red2)} GB/s`, gg_red_b300_gbs: `${int(red3)} GB/s`,
    gg_nvlink: `${int(nvl)} GB/s`, gg_nvlink_sentido: `${int(nvl / 2)} GB/s`, gg_menos_b200: int(nvl / 2 / red2), gg_menos_b300: int(nvl / 2 / red3), gg_alfa: `${int(alfa)} µs`,
    gg_b200_kw: kwG(nH('dgx_b200_kw')), gg_b300_kw: kwG(nH('dgx_b300_kw_max')), gg_b300_fuentes: int(nH('dgx_b300_fuentes')), gg_gb200_kw: kwG(nH('gb200_nvl72_kw')), gg_gb300_kw: kwG(nH('gb300_nvl72_kw')),
    gg_gb200_mem: gbG(nH('gb200_nvl72_memoria')), gg_gb300_mem: gbG(nH('gb300_nvl72_memoria_gpu')), gg_rack_gpus: int(nH('gb200_nvl72_gpus')), gg_rack_bandejas: int(nH('gb300_nvl72_bandejas')),
    gg_carga_u2: `${fmt(CG.u2_gbs, 1)} GB/s`, gg_carga_red: `${int(CG.red_gbs)} GB/s`,
  });
  D.hechos_b = HECHOS_GB.map(([id, hecho, n, u]) => { const h = GIGANTES_H[hecho]; return { id, hecho, valor: nH(hecho, n), u, url: h.fuente, fecha: h.consultado }; });
  D.hechos_b.push({ id: 'carga_u2', valor: CG.u2_gbs, u: 'gbs', url: CG.u2.url, fecha: CG.u2.fecha }, { id: 'carga_red', valor: CG.red_gbs, u: 'gbs', url: CG.red.url, fecha: CG.red.fecha }, { id: 'alfa', valor: alfa, u: 'us', url: null, fecha: null });
  // la tabla de los gigantes (se lee sin JavaScript): cada modelo de la lista en las dos cajas, en su formato nativo, con
  // el contexto y una conversación del inicial; los expertos, con una y con 32
  const filas = G0.tabla.flatMap((m) => GI.EQUIPOS.map((eq) => {
    const e = { ...D.inicial, modelo: m, equipo: eq };
    return { m, eq, r: caja(e), r32: caja({ ...e, b: 32 }) };
  }));
  // la de la parte B: cada modelo en dos DGX B200 (por pipeline), en dos DGX B300 y en los dos racks, en su formato nativo
  const MONTAJES_B = [['dos_b200', { parada: 'dos', equipo: 'dgx_b200', reparto: 'tp_pp', servidores: 2 }], ['dos_b300', { parada: 'dos', equipo: 'dgx_b300', reparto: 'tp_pp', servidores: 2 }], ['gb200', { parada: 'rack', rack: 'gb200_nvl72' }], ['gb300', { parada: 'rack', rack: 'gb300_nvl72' }]];
  const filasB = G0.tabla_b.flatMap((m) => MONTAJES_B.map(([id, e]) => ({ m, id, r: correrG({ ...D.inicial, modelo: m, ...e }) })));
  Object.defineProperty(D, 'filas', { value: filas, enumerable: false });
  Object.defineProperty(D, 'filasB', { value: filasB, enumerable: false });
  Object.defineProperty(D, 'R', { value: R, enumerable: false });
  return D;
}
const MO_equipo = (id) => GI.equipoDe(TT, id);
// las columnas de memoria de cada GPU, agrupadas por caja (8) o por bandeja del rack (4); lo mismo pinta site/gigante.js
function columnasG(r, t) {
  const col = (x, g) => {
    if (x.copia === null) return `<li class="gg-col is-libre" data-g-col="${g}"><span class="gg-col__b"></span><span class="gg-col__n">${g}</span></li>`;
    const pct = (v) => `${Math.max(0, Math.min(100, (100 * v) / x.total)).toFixed(1)}%`;
    const ocupa = x.pesos + x.prog + x.kv;
    return `<li class="gg-col${ocupa > x.util ? ' is-rebasa' : ''}" data-g-col="${g}"><span class="gg-col__b"><i class="gg-col__p" style="height:${pct(Math.min(x.pesos + x.prog, x.util))}"></i><i class="gg-col__k" style="height:${pct(Math.max(0, Math.min(ocupa, x.util) - Math.min(x.pesos + x.prog, x.util)))}"></i><i class="gg-col__r" style="height:${pct(Math.max(0, Math.min(ocupa, x.total) - x.util))}"></i><i class="gg-col__u" style="bottom:${pct(x.util)}"></i></span><span class="gg-col__n">${g}</span></li>`;
  };
  return `<div class="gg-caja"><ol class="gg-cols" aria-label="${esc(t.columnas_t)}">${r.gpus.map(col).join('')}</ol></div>`;
}
function htmlGigante(D, t, inline, H, fuenteDe, enlaces, V) {
  const I = D.inicial, TM = TT.tu_modelo, r0 = D.R.inicial;
  const btns = (attr, lista, nombre, sel) => lista.map((id) => `<button type="button" data-g-${attr}="${id}" aria-pressed="${String(id) === String(sel)}" disabled>${nombre(id)}</button>`).join('');
  const para = (ps) => ` data-g-para="${ps}"${ps.split(' ').includes(I.parada) ? '' : ' hidden'}`;
  const campo = (l, ayuda, cuerpo, extra = '') => `<fieldset class="campo"${extra}><legend class="campo__l">${esc(l)}</legend>${cuerpo}${ayuda ? `<small>${inline(ayuda)}</small>` : ''}</fieldset>`;
  const PAR = GI.PARADAS;
  // el catálogo en tres grupos, como «Corre tu modelo»
  const grupo = (m) => (m.ficha.P < 40e9 ? 'chicos' : m.ficha.P < 500e9 ? 'medianos' : 'gigantes');
  const opciones = ['gigantes', 'medianos', 'chicos'].map((g) => `<optgroup label="${esc(t.grupos[g])}">${TM.modelos.filter((m) => grupo(m) === g).map((m) => `<option value="${esc(m.id)}"${m.id === I.modelo ? ' selected' : ''}>${esc(m.nombre)}</option>`).join('')}</optgroup>`).join('');
  // los escenarios de cada parada (los de la parte A son de «Una caja» y «Los expertos»)
  const paraDe = (k) => { const p = (D.escenarios[k] || {}).parada; return ['dos', 'cae', 'rack'].includes(p) ? p : 'caja expertos'; };
  const escBtns = ESCENARIOS_G.map((k) => `<button type="button" data-g-escenario="${k}" aria-pressed="${k === 'inicial'}"${para(paraDe(k))} disabled>${esc(t.escenarios[k].corto)}</button>`).join('');
  const izq = `<section class="mando correr visita pod caminos gigante" data-correr aria-labelledby="gg-t">
  <h2 id="gg-t" class="correr__t">${esc(t.titulo)}</h2>
  <div class="precarga" data-precarga hidden></div>
  ${campo(t.l_parada, t.ayuda_parada, `<div class="lista__b correr__jetsons gg-paradas">${btns('parada', PAR, (id) => esc(t.paradas[id].corto), I.parada)}</div>`)}
  ${PAR.map((id) => `<div data-g-sec="${id}"${I.parada === id ? '' : ' hidden'}><p>${inline(t.paradas[id].que)}</p></div>`).join('\n  ')}
  ${campo(t.l_escenario, t.ayuda_escenario, `<div class="lista__b">${escBtns}</div>`)}
  <div class="campo"><label class="campo__l" for="gg-modelo">${esc(t.l_modelo)}</label><select id="gg-modelo" data-g-modelo disabled>${opciones}</select><small>${inline(t.ayuda_modelo)}</small></div>
  ${campo(t.l_equipo, t.ayuda_equipo, `<div class="seg">${btns('equipo', GI.EQUIPOS, (id) => esc(t.equipos[id]), I.equipo)}</div>`, para('caja expertos dos cae'))}
  ${campo(t.l_rack, t.ayuda_rack, `<div class="seg">${btns('rack', GI.RACKS, (id) => esc(t.racks[id]), I.rack)}</div>`, para('rack'))}
  ${campo(t.l_montaje, t.ayuda_montaje, `<div class="seg seg--vert">${btns('montaje', GI.MONTAJES, (id) => esc(t.montajes[id]), I.montaje)}</div>`, para('cae'))}
  ${campo(t.l_servidores, t.ayuda_servidores, `<div class="seg">${btns('servidores', GI.SERVIDORES, (v) => int(v), I.servidores)}</div>`, para('dos'))}
  ${campo(t.l_reparto, t.ayuda_reparto, `<div class="seg">${btns('reparto', GI.REPARTOS, (id) => esc(t.repartos[id]), I.reparto)}</div>`, para('dos cae-dos'))}
  ${campo(t.l_formato, t.ayuda_formato, `<div class="seg">${btns('formato', GI.FORMATOS, (id) => esc(t.formatos[id]), I.formato)}</div>`)}
  <div class="campo campo--conv"><span class="campo__l" id="ggc-l">${esc(t.l_contexto)}</span>
    <output data-g-out="contexto" aria-labelledby="ggc-l">${int(I.contexto)}</output>
    <input type="range" data-g-contexto aria-labelledby="ggc-l" min="0" max="${GI.CONTEXTOS.length - 1}" step="1" value="${GI.CONTEXTOS.indexOf(I.contexto)}" disabled>
    <small>${inline(t.ayuda_contexto)}</small></div>
  <div class="campo campo--conv"><span class="campo__l" id="ggb-l">${esc(t.l_b)}</span>
    <div class="paso-n"><button type="button" class="paso-n__b" data-g-mas="-1" aria-label="${esc(t.menos)}" disabled>−</button><output data-g-out="b" aria-labelledby="ggb-l">${int(I.b)}</output><button type="button" class="paso-n__b" data-g-mas="1" aria-label="${esc(t.mas)}" disabled>+</button></div>
    <input type="range" data-g-b aria-labelledby="ggb-l" min="0" max="${GI.CONVERSACIONES.length - 1}" step="1" value="${GI.CONVERSACIONES.indexOf(I.b)}" disabled>
    <small>${inline(t.ayuda_b)}</small></div>
  <details class="vision__mas"><summary>${esc(t.mas_opciones)}</summary>
  ${campo(t.l_kv, t.ayuda_kv, `<div class="seg">${btns('kv_bits', [16, 8], (v) => esc(t.kvs[v]), I.kv_bits)}</div>`)}
  </details>
  <p class="sinjs">${esc(t.sin_js)}</p>
</section>`;
  // las lecturas y las columnas de memoria de cada GPU (también sin WebGL: en HTML), con el estado inicial; las de la
  // parte B se ven en su parada (site/gigante.js: LECTURAS)
  const lectura = (k, v, cl, n, ps = 'caja expertos dos cae rack') => `<div class="lectura lectura--${cl}" data-g-lect="${k}"${para(ps)}><span class="lectura__l">${esc(t.l[k])}</span><b class="lectura__v" data-valor>${v}</b><span class="lectura__m" data-nota>${n}</span></div>`;
  const der = `<section class="lecturas correr__lect" aria-labelledby="ggl-t">
  <h2 id="ggl-t" class="lista__h">${esc(t.lecturas)}</h2>
  <p class="correr__cabe is-bien" data-g-frase aria-live="polite">${inline(t.frase_inicial)}</p>
  <div class="lecturas__grid">
  ${lectura('pesos', gbG(r0.pesos_gpu + r0.prog_gpu), 'verde', `${esc(t.de)} ${gbG(r0.util_gpu)}`, 'caja expertos dos rack')}
  ${lectura('kv', gbG(r0.kv_gb), 'verde', `${int(r0.contexto)} tokens`, 'caja expertos')}
  ${lectura('caben', int(r0.caben), 'verde', `${esc(t.pides)} ${int(r0.b)}`)}
  ${lectura('velocidad', tokG(r0.banda.esperado), 'verde', `${tokG(r0.banda.piso)} – ${tokG(r0.banda.techo)}`, 'caja expertos dos rack')}
  ${lectura('expertos', pctG(r0.moe.frac), 'verde', `${fmt(r0.moe.encendidos, 0)} / ${int(r0.moe.expertos)}`, 'caja expertos')}
  ${['cable', 'una_caja'].map((k) => lectura(k, '—', 'verde', '', 'dos')).join('')}
  ${['caida', 'vuelve', 'n1'].map((k) => lectura(k, '—', 'verde', '', 'cae')).join('')}
  ${['luz', 'nvlink'].map((k) => lectura(k, '—', 'verde', '', 'rack')).join('')}
  </div>
  <p class="lista__g caminos__h">${esc(t.columnas_t)}</p>
  <div class="gg-cajas" data-g-cols>${columnasG(r0, t)}</div>
  <p class="pod__leyenda gg-leyenda"><i class="pod__i gg-i--p"></i>${esc(t.leyenda.pesos)} <i class="pod__i gg-i--k"></i>${esc(t.leyenda.kv)} <i class="pod__i gg-i--r"></i>${esc(t.leyenda.rebasa)} <i class="pod__i gg-i--u"></i>${esc(t.leyenda.util)}<span data-g-para="cae" hidden> <i class="pod__i gg-i--c"></i>${esc(t.leyenda.caida)}</span></p>
  <div class="gg-exp" data-g-exp${I.parada === 'expertos' ? '' : ' hidden'}><p class="lista__g caminos__h">${esc(t.expertos_t)}</p><div class="gg-exp__rejilla" data-g-rejilla aria-hidden="true"></div><p class="nota" data-g-exp-nota>${inline(t.expertos_nota)}</p></div>
</section>`;
  const abajo = `<section class="pantalla correr__pantalla" aria-labelledby="ggp-t">
  <div class="pantalla__barra"><span class="pantalla__luces" aria-hidden="true"><i></i><i></i><i></i></span><h2 id="ggp-t">${esc(t.pantalla.titulo)}</h2><span class="pantalla__estado" data-g-estado></span></div>
  <div class="pantalla__cuerpo"><p class="pantalla__resp" data-g-pantalla aria-live="polite">${inline(t.pantalla.sin_js)}</p><p class="visita__nota pod__nota" data-g-nota></p></div>
</section>`;
  // la tabla (se lee sin JavaScript): los gigantes del catálogo en las dos cajas
  const T2 = t.tabla, nombreM = (id) => esc(TM.modelos.find((m) => m.id === id).nombre);
  const que = (r) => r.fallas.length ? r.fallas.map((f) => esc(T2.falla[f.id])).join(', ') : esc(T2.ok);
  const filaT = ({ m, eq, r, r32 }) => `<tr><td><b>${nombreM(m)}</b><br><small>${esc(t.equipos[eq])}</small></td><td class="num">${gbG(r.pesos.gb)}<br><small>${r.pesos.publicado ? esc(T2.publicado) : esc(T2.estimado)}</small></td><td class="num${r.pesos_gpu + r.prog_gpu > r.util_gpu ? ' no-cumple' : ''}">${gbG(r.pesos_gpu + r.prog_gpu)}<br><small>${gbG(r.util_gpu)}</small></td><td class="num">${gbG(r.kv_gb)}${r.kv_sin_dato ? `<br><small>${esc(T2.piso)}</small>` : ''}</td><td class="num${r.caben < 1 ? ' no-cumple' : ''}">${int(r.caben)}</td><td class="num">${r.banda ? tokG(r.banda.esperado) : '—'}</td><td class="num">${r.moe ? `${pctG(r.moe.frac)} → ${pctG(r32.moe.frac)}` : '—'}</td><td>${que(r)}</td></tr>`;
  const urls = [...new Set(D.filas.flatMap(({ r }) => [r.pesos.url, r.receta && r.receta.url].filter(Boolean)))];
  // la de la parte B: dos cajas y el rack
  const TB = t.tabla_b;
  const filaB = ({ m, id, r }) => `<tr><td><b>${nombreM(m)}</b><br><small>${esc(TB.montajes[id])}</small></td><td class="num${r.pesos_gpu + r.prog_gpu > r.util_gpu ? ' no-cumple' : ''}">${gbG(r.pesos_gpu + r.prog_gpu)}<br><small>${gbG(r.util_gpu)}</small></td><td class="num">${int(r.n)} × ${int(r.copias)}</td><td class="num${r.caben < 1 ? ' no-cumple' : ''}">${int(r.caben)}</td><td class="num">${r.banda ? tokG(r.banda.esperado) : '—'}</td><td class="num">${r.cable ? msG(r.cable.paso) : esc(TB.nvlink)}</td><td class="num">${r.kw ? kwG(r.kw) : '—'}</td><td>${que(r)}</td></tr>`;
  const HB = t.hechos_b, uni = (u, v) => (u === 'gbps' ? `${int(v)} Gb/s` : u === 'gbs' ? `${fmt(v, Number.isInteger(v) ? 0 : 1)} GB/s` : u === 'kw' ? kwG(v) : u === 'gb' ? `${int(v)} GB` : u === 'us' ? `${int(v)} µs` : int(v));
  const filaH = (h) => `<tr><th scope="row">${inline(HB.filas[h.id])}</th><td class="num">${uni(h.u, h.valor)}</td><td>${h.url ? `<a href="${esc(h.url)}" rel="noopener" target="_blank">${esc(HB.fuente)} ↗</a> <small>${esc(h.fecha || '')}</small>` : esc(HB.supuesto)}</td></tr>`;
  const tabla = `<section class="seccion" id="los-gigantes" aria-labelledby="ggq-t">
  <h2 id="ggq-t">${esc(T2.titulo)}</h2>
  <p>${inline(T2.intro)}</p>
  <div class="tabla-envoltura"><table class="tabla tabla--caminos tabla--gigante"><thead><tr><th>${esc(T2.modelo)}</th><th class="num">${esc(T2.pesos)}</th><th class="num">${esc(T2.por_gpu)}</th><th class="num">${esc(T2.kv)}</th><th class="num">${esc(T2.caben)}</th><th class="num">${esc(T2.vel)}</th><th class="num">${esc(T2.expertos)}</th><th>${esc(T2.que)}</th></tr></thead><tbody>${D.filas.map(filaT).join('')}</tbody></table></div>
  <p class="nota">${inline(T2.nota)}</p>
  <h3>${esc(T2.escenarios_titulo)}</h3>
  <ul class="pasos-lista">${ESCENARIOS_G.filter((k) => k !== 'inicial').map((k) => `<li><b>${esc(t.escenarios[k].corto)}.</b> ${inline(t.escenarios[k].que)}</li>`).join('')}</ul>
  ${enlaces(urls)}
</section>
<section class="seccion" id="dos-cajas-y-el-rack" aria-labelledby="ggb-t">
  <h2 id="ggb-t">${esc(TB.titulo)}</h2>
  <p>${inline(TB.intro)}</p>
  <div class="tabla-envoltura"><table class="tabla tabla--caminos tabla--gigante tabla--gigante-b"><thead><tr><th>${esc(TB.montaje)}</th><th class="num">${esc(TB.por_gpu)}</th><th class="num">${esc(TB.gpus)}</th><th class="num">${esc(TB.caben)}</th><th class="num">${esc(TB.vel)}</th><th class="num">${esc(TB.cable)}</th><th class="num">${esc(TB.luz)}</th><th>${esc(TB.que)}</th></tr></thead><tbody>${D.filasB.map(filaB).join('')}</tbody></table></div>
  <p class="nota">${inline(TB.nota)}</p>
  <h3 id="los-numeros">${esc(HB.titulo)}</h3>
  <p>${inline(HB.intro)}</p>
  <div class="tabla-envoltura"><table class="tabla tabla--gigante-h"><thead><tr><th>${esc(HB.dato)}</th><th class="num">${esc(HB.valor)}</th><th>${esc(HB.de_donde)}</th></tr></thead><tbody>${D.hechos_b.map(filaH).join('')}</tbody></table></div>
  <p class="nota">${inline(HB.nota)}</p>
</section>`;
  const cero = `<details class="tarjeta plegable" id="desde-cero"><summary>${esc(t.cero.titulo)}</summary>${t.cero.bloques.map((b) => `<h3>${inline(b.titulo)}</h3>${b.parrafos.map((p) => `<p>${inline(p)}</p>`).join('')}`).join('')}</details>`;
  const R = t.retos;
  const retos = `<details class="tarjeta retos" id="retos">
  <summary><span class="retos__t">${esc(R.titulo)} <span class="chip">${esc(R.opcional)}</span></span><span class="metas__n" data-g-metas-n>${esc(R.contador.replace('{n}', '0').replace('{total}', String(Object.keys(R.metas).length)))}</span></summary>
  <p class="retos__bajada">${inline(R.bajada)}</p>
  <section class="reto apuesta" aria-labelledby="gga-t"><h3 id="gga-t">${esc(R.apuesta.titulo)}</h3><p>${inline(R.apuesta.pregunta)}</p><div class="seg">${R.apuesta.opciones.map((o, i) => `<button type="button" data-g-apuesta-o="${i}" aria-pressed="false" disabled>${esc(o)}</button>`).join('')}</div><p class="apuesta__resp" data-g-apuesta-r hidden>${inline(R.apuesta.explica)}</p></section>
  <section class="reto metas" aria-labelledby="ggm-t"><h3 id="ggm-t">${esc(R.metas_titulo)}</h3>
    <ol class="metas__lista">${Object.entries(R.metas).map(([k, m]) => `<li data-g-meta="${k}"><span class="meta__ico" aria-hidden="true"></span><span><b>${inline(m.titulo)}</b><br>${inline(m.como)}</span></li>`).join('')}</ol></section>
  <section class="reto transferencia"><h3>${esc(R.pregunta.titulo)}</h3><p>${inline(R.pregunta.texto)}</p><details class="transferencia__resp"><summary>${esc(R.pregunta.ver)}</summary>${R.pregunta.respuesta.map((p) => `<p>${inline(p)}</p>`).join('')}</details></section>
</details>`;
  return { izq, der, abajo, tabla, cero, retos };
}

// ================================================================ un equipo en 3D a detalle (la torre de dos GPUs)
// La página se lee completa sin JavaScript: la lista de piezas, cada cable con sus hilos y de dónde a dónde va, el
// presupuesto de energía y las fuentes. equipo.js prende la escena 3D (torre.js) y elegir piezas o cables.
// «El servidor del despacho» (simulador 8): la sección «servir» de su JSON en los números de motor/servidor.mjs
// (datosServir) y, en V, los marcadores que salen de cuentas: la memoria y los lugares de cada opción, la tabla del p95
// de la tanda (con todas las GPUs y con una caída), la capacidad por la ley de Little y lo del expediente.
function servirDe(sim, H, V, t) {
  if (!t) fail(`simuladores.${sim.id}.correr no existe`);
  const ficha = sim.ficha ? fichasCasos[sim.ficha] : despacho;
  if (!ficha) fail(`${sim.id}: no existe la ficha «${sim.ficha}»`);
  const D = datosServir(sim, datos, ficha, { estatico, p95, REPARTOS, motor: { nuevoEstado: SV.nuevoEstado, paso: SV.paso, azar } }, casos.hechos);
  for (const k of Object.keys(D.opciones)) if (!t.opciones[k]) fail(`simuladores.${sim.id}.correr.opciones.${k} no existe`);
  for (const k of Object.keys(D.repartos)) if (!t.repartos[k]) fail(`simuladores.${sim.id}.correr.repartos.${k} no existe`);
  for (const k of D.cargas) if (!t.cargas[k]) fail(`simuladores.${sim.id}.correr.cargas.${k} no existe`);
  const s = (x) => `${fmt(x, 2)} s`, g = (x) => `${fmt(x, 1)} GB`, h = (x) => U('preguntas_h', { n: int(x) });
  // (los marcadores van en minúsculas: {kv_gb_a}, {p95_b_turno}, {p95_d_menos_ocupada}…)
  for (const [id0, o] of Object.entries(D.opciones)) {
    const id = id0.toLowerCase();
    V[`n_${id}`] = String(o.copias);
    if (o.descartada) continue;
    Object.assign(V, { [`kv_gb_${id}`]: g(o.kv_gb), [`kv_tok_${id}`]: `${int(o.kv_tokens)} tokens`, [`kv_rec_gb_${id}`]: g(o.kv_rec_gb), [`kv_rec_tok_${id}`]: `${int(o.kv_tokens_rec)} tokens`,
      [`caben_${id}`]: String(o.caben), [`rapidas_${id}`]: String(o.rapidas), [`tpre_${id}`]: s(o.tpre), [`vram_${id}`]: `${int(o.vram_gb)} GB`, [`util_${id}`]: g(o.util_gb), [`util_rec_${id}`]: g(o.util_rec_gb),
      [`lugares_${id}`]: String(o.rapidas * o.copias), [`lugares_caida_${id}`]: String(o.rapidas * (o.copias - 1)),
      [`cap_${id}`]: h((o.rapidas * o.copias * 3600) / o.duracion_s), [`cap_caida_${id}`]: h((o.rapidas * (o.copias - 1) * 3600) / o.duracion_s),
      [`tok_s_sola_${id}`]: `${fmt(o.tok_s_sola, 1)} tokens/s`, [`pesos_gb_${id}`]: g(o.pesos_gb), [`gpu_${id}`]: o.nombre.replace(/^NVIDIA /, '') });
    if (o.tpre_calor) V[`tpre_calor_${id}`] = s(o.tpre_calor);
    for (const r of Object.keys(D.repartos)) { const [a, b] = D.p95[id0][r], rr = r.replace(/-/g, '_'); V[`p95_${id}_${rr}`] = a < 0 ? t.sin_dato : s(a); V[`p95_caida_${id}_${rr}`] = b === null ? t.sin_servicio : b < 0 ? t.sin_dato : s(b); }
  }
  if (sim.caso) {
    // «Los 6 casos»: los marcadores comunes, de la primera opción que se arma (el prompt, la respuesta y la carga son de la ficha)
    const P = Object.values(D.opciones).find((o) => !o.descartada);
    Object.assign(V, { prompt_tokens: `${int(D.prompt)} tokens`, respuesta_tokens: `${int(D.respuesta)} tokens`, llegadas_s: U('preguntas_s', { n: fmt(D.lam, 3) }), demanda_h: h(D.demanda_h),
      ttft_meta: D.ttft_meta === null ? '' : `${int(D.ttft_meta)} s`, vel_meta: D.vel_meta === null ? '' : `${int(D.vel_meta)} tokens/s`, max_seqs: String(D.max_seqs), novena: String(D.max_seqs + 1),
      contexto_ficha: D.contexto.ficha ? `${int(D.contexto.ficha)} tokens` : '', duracion_s: `${int(P.duracion_s)} s`, umbral_pct: `${int(D.umbral * 100)} %`, ventana_min: U('minutos', { n: D.ventana_min }),
      kv_token_kb: `${int(P.kv_token_b / 1024)} KB`, conv_tokens: `${int(D.prompt + D.respuesta)} tokens` });
    if (D.expediente) Object.assign(V, { expediente: `${int(D.expediente)} tokens`, exp_kv: g((D.expediente * P.kv_token_b) / 1e9) });
    for (const o of Object.values(D.opciones)) if (!o.descartada && D.expediente) V[`exp_tpre_${o.id.toLowerCase()}`] = `${fmt(estatico({ gpu: o.gpu, ids: { ...idsDe(sim.servir.opciones.find((x) => x.id === o.id).sizing), Np: D.expediente } }, datos).sizing.tpre, 1)} s`;
    if (D.calor) V.calor_factor = String(D.calor);
    V.pico_a_la_vez = fmt(D.lam * P.duracion_s, 2);
    // (y con la opción C, la que gana en la clínica: su propia duración; fase 8A)
    const OC = D.opciones.C; if (OC && !OC.descartada) V.pico_a_la_vez_c = fmt(D.lam * OC.duracion_s, 2);
    // una opción descartada puede traer su techo de velocidad: el ancho de banda de su ficha (otro equipo) entre los
    // pesos del modelo de otra opción («la Thor con el 27B»)
    for (const o of sim.servir.opciones.filter((x) => x.descartada && x.techo)) {
      const h = (equipos[o.techo.equipo].hechos || []).find((x) => x.id === o.techo.hecho);
      if (!h) fail(`${sim.id}: el techo de «${o.id}» usa ${o.techo.equipo}.${o.techo.hecho}, que no existe`);
      V[`techo_${o.id.toLowerCase()}`] = `${fmt(numeroDe(h) / D.opciones[o.techo.modelo_de].pesos_gb, 1)} tokens/s`;
      V[`techo_bw_${o.id.toLowerCase()}`] = `${tr(h, 'valor')} ${tr(h, 'unidad') || ''}`.trim();
    }
    if (D.vecino) for (const x of D.vecino.topes) Object.assign(V, { [`vecino_n_${x.id}`]: int(x.n), [`vecino_p95_${x.id}`]: s(x.espera_p95), [`vecino_min_${x.id}`]: U('minutos', { n: int(x.espera_p95 / 60) }) });
    if (D.vecino) Object.assign(V, { vecino_prompt: `${int(D.vecino.prompt)} tokens`, vecino_salida: `${int(D.vecino.salida)} tokens` });
    if (D.lote) {
      const L = D.lote;
      Object.assign(V, { lote_n: String(L.a_la_vez), lote_llamadas: int(L.llamadas), lote_pico: int(L.llamadas * L.factor_pico), lote_audio: U('horas', { n: int(L.audio_h) }), lote_ventana: `${fmt(L.ventana_h, 1)} h` });
      for (const [gpu, x] of Object.entries(L.por_gpu)) { const k = gpu === 'l40s' ? 'l40s' : 'se'; Object.assign(V, { [`lote_h_${k}`]: U('llamadas_h', { n: int(x.llamadas_h) }), [`lote_llm_h_${k}`]: `${fmt(L.llamadas / x.llamadas_h, 2)} h`, [`lote_asr_lo_${k}`]: `${fmt(L.audio_h / x.rtfx[0], 2)} h`, [`lote_asr_hi_${k}`]: `${fmt(L.audio_h / x.rtfx[1], 2)} h` }); }
      for (const o of Object.values(D.opciones)) for (const [dia, f] of [['normal', 1], ['pico', L.factor_pico]]) for (const c of [0, 1]) V[`noche_${o.id.toLowerCase()}_${dia}_${c ? 'alta' : 'baja'}`] = `${fmt(SV.horasNoche(L, o.gpu, o.copias, c, f), 2)} h`;
    }
    return D;
  }
  const A = D.opciones.A, C = D.opciones.C;
  const conPrompt = (gpu, prompt) => estatico({ ...sim.estado, gpu, prompt }, datos).sizing.tpre;
  Object.assign(V, {
    prompt_tokens: `${int(D.prompt)} tokens`, pesos_gb: g(A.pesos_gb), prog_gb: `${int(A.prog_gb)} GB`, margen_pct: `${int(A.margen * 100)} %`, kv_token_kb: `${int(A.kv_token_b / 1024)} KB`, kv_conv_gb: g(((D.prompt + D.respuesta) * A.kv_token_b) / 1e9),
    conv_tokens: `${int(D.prompt + D.respuesta)} tokens`, llegadas_s: U('preguntas_s', { n: fmt(D.lam, 2) }), demanda_h: h(D.demanda_h), ttft_meta: `${int(D.ttft_meta)} s`, vel_meta: `${int(D.vel_meta)} tokens/s`,
    max_seqs: String(D.max_seqs), novena: String(D.max_seqs + 1), contexto_ficha: `${int(D.contexto.ficha)} tokens`, contexto_largo_v: `${int(D.contexto.largo)} tokens`, duracion_s: `${int(D.duracion_s)} s`,
    expediente: `${int(D.expediente)} tokens`, expediente_min: `${int(D.expediente_min)} tokens`, exp_kv: g((D.expediente * A.kv_token_b) / 1e9), exp_kv_min: g((D.expediente_min * A.kv_token_b) / 1e9),
    exp_tpre_l40s: `${fmt(conPrompt(A.gpu, D.expediente), 1)} s`, exp_tpre_se: `${fmt(conPrompt(C.gpu, D.expediente), 1)} s`, util_recortada_v: String(D.util_recortada), presupuesto_v: int(D.presupuesto),
    rec_pct: `${int(D.util_recortada * 100)} %`, conv_en_rec_l40s: String(Math.floor(A.kv_tokens_rec / (D.prompt + D.respuesta))), ocho_tokens: `${int(D.max_seqs * (D.prompt + D.respuesta))} tokens`,
    ventana_min: U('minutos', { n: D.ventana_min }), umbral_pct: `${int(D.umbral * 100)} %`,
  });
  // la pregunta de transferencia: el piloto mide una sola L40S a un tercio de la llegada (la ficha: 0.21 ÷ 3)
  const tercio = D.lam / A.copias;
  V.piloto_lam = U('preguntas_s', { n: fmt(tercio, 2) });
  V.piloto_p95 = s(p95({ prefill: A.tpre, copias: 1, reparto: 'al azar', lam: tercio, semilla: D.semilla }));
  return D;
}

// «Las tres preguntas» con que cierra cada caso (§3 del plan): a cuántas personas atiende, cuánto cuesta por persona al
// mes, y qué pasa si lo rentas o lo mandas a colocation. Todo sale de la ficha del caso (el costo propio y el de la API,
// que calculó la herramienta de TCO de IA Privada), del motor (los lugares, por la ley de Little; en la financiera, las
// horas de la noche) y de los hechos comunes de content/casos.json (la renta por hora y el precio por kW, con su fecha).
// «resto_w»: lo que pide el chasis sin las GPUs (el presupuesto de energía del rack).
function cuentasDe(sim, D, V, resto_w) {
  const C = sim.cuentas;
  if (!C) return null;
  const ficha = sim.ficha ? fichasCasos[sim.ficha] : despacho;
  const HC = Object.fromEntries(casos.hechos.map((h) => [h.id, h]));
  const ref = (r, donde) => (r === null || r === undefined ? null : numeroRef(ficha, r, `${sim.id}.cuentas.${donde}`));
  const comun = (id) => numeroRef(HC, id, `casos.hechos.${id}`);
  const U = ref(C.usuarios, 'usuarios'), divisor = C.divisor ? ref(C.divisor, 'divisor') : U;
  const horasMes = comun('horas_mes'), col = String(HC.colocation_qro.valor).match(/\d+/g).map(Number);
  const filas = Object.values(D.opciones).filter((o) => !o.descartada).map((o) => {
    const rentas = (C.renta || casos.renta)[o.gpu];
    if (!rentas) fail(`${sim.id}: no hay renta para «${o.gpu}» en content/casos.json`);
    const gpus = o.copias;
    // a cuántos atiende: en el pico, los lugares rápidos entre lo que pide cada persona (Little); en la financiera, las
    // llamadas que caben en la ventana de la noche (día normal, la cota baja de la transcripción)
    const atiende = D.lote ? (D.lote.llamadas * D.lote.ventana_h) / SV.horasNoche(D.lote, o.gpu, gpus, 0, 1) : (U * ((o.rapidas * gpus * 3600) / o.duracion_s)) / D.demanda_h;
    const mes = C.mes && C.mes[o.id] !== undefined ? ref(C.mes[o.id], `mes.${o.id}`) : null;
    const kw = (gpus * o.potencia_w + resto_w) / 1000;
    return { id: o.id, gpus, atiende, mes, por: mes === null ? null : mes / divisor, renta: rentas.map((r) => gpus * horasMes * comun(r)), kw, colocation: col.map((c) => kw * c) };
  });
  const api = C.api ? ref(C.api, 'api') : null;
  const usd = (x, d = 0) => `US$${fmt(x, d)}`;
  Object.assign(V, { c_usuarios: int(U), c_horas_mes: int(horasMes), c_col_lo: usd(col[0]), c_col_hi: usd(col[col.length - 1]), c_api: api === null ? '' : usd(api, Number.isInteger(api) ? 0 : 2), c_api_por: api === null ? '' : usd(api / divisor, 2) });
  for (const f of filas) {
    const k = f.id.toLowerCase();
    Object.assign(V, { [`c_atiende_${k}`]: int(f.atiende), [`c_mes_${k}`]: f.mes === null ? '' : usd(f.mes), [`c_por_${k}`]: f.por === null ? '' : usd(f.por, f.por < 1 ? 3 : 2), [`c_renta_lo_${k}`]: usd(f.renta[0]), [`c_renta_hi_${k}`]: usd(f.renta[1]),
      [`c_kw_${k}`]: `${fmt(f.kw, 1)} kW`, [`c_col_${k}`]: `${usd(f.colocation[0])}–${int(f.colocation[1])}` });
  }
  return { filas, api, U, divisor };
}

// El HTML de «Sírvelo»: los controles (izquierda), las lecturas, la frase y cada GPU con su memoria (derecha), la
// bitácora (abajo), las tablas del p95 y de la memoria (se leen sin JavaScript), lo explicado desde cero y los retos.
function htmlServir(D, t, inline, fuenteDe, enlaces, V, CU = null) {
  const I = D.inicial, K = new Set(D.controles);
  const btns = (attr, lista, nombre, sel, clase = '') => lista.map((id) => `<button type="button" class="${clase}" data-s-${attr}="${id}" aria-pressed="${id === sel}" disabled>${nombre(id)}</button>`).join('');
  const campo = (l, ayuda, cuerpo) => `<fieldset class="campo"><legend class="campo__l">${esc(l)}</legend>${cuerpo}${ayuda ? `<small>${inline(ayuda)}</small>` : ''}</fieldset>`;
  const romper = [K.has('caer') ? `<button type="button" class="btn btn--falla" data-s-accion="caer" aria-pressed="false" disabled>${esc(t.caer_ini)}</button>` : '',
    K.has('largo') ? `<button type="button" class="btn" data-s-accion="expediente" disabled>${esc(t.expediente)}</button>` : '',
    K.has('calor') ? `<button type="button" class="btn btn--falla" data-s-accion="calor" aria-pressed="false" disabled>${esc(t.calor)}</button>` : ''].join('');
  const izq = `<section class="mando correr servir" data-correr aria-labelledby="sv-t">
  <h2 id="sv-t" class="correr__t">${esc(t.titulo)}</h2>
  <div class="precarga" data-precarga hidden></div>
  ${campo(t.l_opcion, t.ayuda_opcion, `<div class="lista__b servir__opciones">${btns('opcion', Object.keys(D.opciones), (id) => `<b>${inline(t.opciones[id].corto)}</b><small>${inline(t.opciones[id].linea)}</small>`, I.opcion)}</div>`)}
  ${K.has('reparto') ? campo(t.l_reparto, t.ayuda_reparto, `<div class="seg">${btns('reparto', Object.keys(D.repartos), (id) => inline(t.repartos[id]), I.reparto)}</div>`) : ''}
  ${D.cargas.length > 1 ? campo(t.l_carga, t.ayuda_carga, `<div class="seg">${btns('carga', D.cargas, (id) => inline(t.cargas[id]), I.carga)}</div>`) : ''}
  ${D.lote ? campo(t.l_dia, t.ayuda_dia, `<div class="seg">${btns('dia', ['normal', 'pico'], (id) => inline(t.dias[id]), I.dia)}</div><p class="servir__l">${esc(t.l_cota)}</p><div class="seg">${btns('cota', ['0', '1'], (id) => inline(t.cotas[id]), String(I.cota))}</div>`) : ''}
  ${D.vecino ? campo(t.l_vecino, t.ayuda_vecino, `<div class="seg">${btns('vecino', D.vecino.topes.map((x) => x.id), (id) => inline(t.vecinos[id]), I.vecino)}</div>`) : ''}
  ${romper || K.has('memoria') || K.has('contexto') ? campo(t.l_romper, t.ayuda_romper, `${romper ? `<p class="enchufar__acciones">${romper}</p>` : ''}
    ${K.has('memoria') ? `<p class="servir__l">${esc(t.l_memoria)}</p><div class="seg">${btns('memoria', ['ficha', 'recortada'], (id) => inline(t.memorias[id]), I.memoria)}</div>` : ''}
    ${K.has('contexto') ? `<p class="servir__l">${esc(t.l_contexto)}</p><div class="seg">${btns('contexto', ['ficha', 'largo'], (id) => inline(t.contextos[id]), I.contexto)}</div>` : ''}`) : ''}
  ${campo(t.l_reloj, t.ayuda_reloj, `<div class="seg enchufar__reloj">${[0, 1, 10, 60].map((v) => `<button type="button" data-s-vel="${v}" aria-pressed="${v === I.vel}" disabled>${v ? `×${v}` : '⏸'}</button>`).join('')}</div><p class="enchufar__hora">${esc(t.l_hora)} <b data-s-reloj>0:00:00</b></p>`)}
  <p class="sinjs">${esc(t.sin_js)}</p>
</section>`;
  const lectura = (k, l) => `<div class="lectura" data-s-lect="${k}"><span class="lectura__l">${esc(l)}</span><b class="lectura__v" data-valor>—</b><span class="lectura__m" data-meta></span></div>`;
  const der = `<section class="lecturas correr__lect" aria-labelledby="svl-t">
  <h2 id="svl-t" class="lista__h">${esc(t.lecturas)}</h2>
  <p class="correr__cabe" data-s-frase aria-live="polite"></p>
  <div class="lecturas__grid">${lectura('p95', D.lote ? t.l_noche : t.l_p95)}${lectura('cap', D.lote ? t.l_cap_lote : t.l_cap)}${lectura('rapidas', D.lote ? t.l_hechas : t.l_rapidas)}${lectura('fila', t.l_fila)}</div>
  <div class="servir__gpus" data-s-gpus><p>${inline(t.gpus_sin_js)}</p></div>
  <p class="servir__ley"><i class="m-pesos"></i>${esc(t.ley.pesos)} <i class="m-prog"></i>${esc(t.ley.prog)} <i class="m-kv"></i>${esc(t.ley.kv)} <i class="m-uso"></i>${esc(t.ley.uso)} <i class="m-libre"></i>${esc(t.ley.libre)}</p>
</section>`;
  const abajo = `<section class="pantalla correr__pantalla enchufar__pantalla" aria-labelledby="svp-t">
  <div class="pantalla__barra"><span class="pantalla__luces" aria-hidden="true"><i></i><i></i><i></i></span><h2 id="svp-t">${esc(t.bitacora.titulo)}</h2></div>
  <div class="pantalla__cuerpo"><ol class="bitacora" data-s-bitacora aria-live="polite"><li>${inline(t.bitacora.sin_js)}</li></ol></div>
</section>`;
  // las tablas (sin JavaScript se leen igual): el p95 de la tanda y la memoria y los lugares de cada opción
  const ids = Object.keys(D.opciones).filter((id) => !D.opciones[id].descartada);
  const val = (x) => (x === null ? esc(t.sin_servicio) : x < 0 ? esc(t.sin_dato) : `${fmt(x, 2)} s`);
  // (data-p95: la precarga de la calculadora la recalcula en el navegador con tu hora pico; site/servir.js)
  const celda = (id, r) => { const [a, b] = D.p95[id][r]; return `<td class="${a >= 0 && a <= D.ttft_meta ? 'cumple' : a < 0 ? '' : 'no-cumple'}" data-p95="${id}|${r}"><span data-p95-a>${val(a)}</span><br><small>${esc(t.tabla.con_caida)} <span data-p95-b>${val(b)}</span></small></td>`; };
  const tablaP95 = D.lote ? '' : `<section class="seccion" id="el-p95" aria-labelledby="sp-t">
  <h2 id="sp-t">${esc(t.tabla.titulo)}</h2>
  <p>${inline(t.tabla.intro)}</p>
  <p class="nota precarga__tabla" data-p95-tuya hidden></p>
  <div class="tabla-envoltura"><table class="tabla tabla--servir"><thead><tr><th>${esc(t.tabla.opcion)}</th>${Object.keys(D.repartos).map((r) => `<th>${inline(t.repartos[r])}</th>`).join('')}</tr></thead><tbody>${ids.map((id) => `<tr><th scope="row">${inline(t.opciones[id].corto)}</th>${Object.keys(D.repartos).map((r) => celda(id, r)).join('')}</tr>`).join('')}</tbody></table></div>
  <p class="nota">${inline(t.tabla.nota)}</p>
</section>`;
  const M = t.memoria_tabla;
  // (la financiera, un lote de noche, no tiene hora pico: sin las columnas de lugares rápidos y preguntas por hora; fase 8A)
  const tablaMem = `<section class="seccion" id="la-memoria" aria-labelledby="sm-t">
  <h2 id="sm-t">${esc(M.titulo)}</h2>
  <p>${inline(M.intro)}</p>
  <div class="tabla-envoltura"><table class="tabla tabla--servir"><thead><tr><th>${esc(t.tabla.opcion)}</th><th>${esc(M.reserva)}</th><th>${esc(M.caben)}</th>${D.lote ? '' : `<th>${esc(M.rapidas)}</th><th>${esc(M.cap)}</th><th>${esc(M.cap_caida)}</th>`}</tr></thead><tbody>${ids.map((id) => { const o = D.opciones[id], cap = (o.rapidas * o.copias * 3600) / o.duracion_s, capC = (o.rapidas * (o.copias - 1) * 3600) / o.duracion_s; return `<tr><th scope="row">${inline(t.opciones[id].corto)}</th><td>${fmt(o.kv_gb, 1)} GB<br><small>${int(o.kv_tokens)} tokens</small></td><td>${o.caben}</td>${D.lote ? '' : `<td>${o.rapidas} × ${o.copias} = ${o.rapidas * o.copias}</td><td class="${cap >= D.demanda_h ? 'cumple' : 'no-cumple'}" data-cap="${cap}">${int(cap)}</td><td class="${capC >= D.demanda_h ? 'cumple' : 'no-cumple'}" data-cap="${capC}">${int(capC)}</td>`}</tr>`; }).join('')}</tbody></table></div>
  <p class="nota">${inline(M.nota)}</p>
  ${enlaces(fuenteDe(M.hechos || []))}
</section>`;
  // la financiera: las horas de la noche de cada opción, un día normal y el pico, con las dos cotas de la transcripción
  const tablaNoche = !D.lote ? '' : `<section class="seccion" id="la-noche" aria-labelledby="sn-t">
  <h2 id="sn-t">${esc(t.noche_tabla.titulo)}</h2>
  <p>${inline(t.noche_tabla.intro)}</p>
  <div class="tabla-envoltura"><table class="tabla tabla--servir"><thead><tr><th>${esc(t.tabla.opcion)}</th>${['normal', 'pico'].flatMap((d) => [0, 1].map((c) => `<th>${inline(t.dias[d])}<br><small>${inline(t.cotas[c])}</small></th>`)).join('')}</tr></thead><tbody>${ids.map((id) => { const o = D.opciones[id]; return `<tr><th scope="row">${inline(t.opciones[id].corto)}</th>${['normal', 'pico'].flatMap((d) => [0, 1].map((c) => { const x = SV.horasNoche(D.lote, o.gpu, o.copias, c, d === 'pico' ? D.lote.factor_pico : 1); return `<td class="${x <= D.lote.ventana_h ? 'cumple' : 'no-cumple'}">${fmt(x, 2)} h</td>`; })).join('')}</tr>`; }).join('')}</tbody></table></div>
  <p class="nota">${inline(t.noche_tabla.nota)}</p>
</section>`;
  // «Las tres preguntas» del final de cada caso
  const C3 = t.cuentas;
  const usd = (x, d = 0) => `US$${fmt(x, d)}`;
  const tablaCuentas = !CU ? '' : `<section class="seccion cuentas3" id="las-cuentas" aria-labelledby="c3-t">
  <h2 id="c3-t">${esc(C3.titulo)}</h2>
  <p>${inline(C3.intro)}</p>
  <div class="tabla-envoltura"><table class="tabla tabla--cuentas"><thead><tr><th>${esc(t.tabla.opcion)}</th><th>${inline(C3.atiende)}</th><th>${inline(C3.mes)}</th><th>${inline(C3.por)}</th><th>${inline(C3.renta)}<br><small>${inline(C3.renta_sub)}</small></th><th>${inline(C3.colocation)}<br><small>${inline(C3.colocation_sub)}</small></th></tr></thead><tbody>${CU.filas.map((f) => `<tr data-cuentas-op="${f.id}"${f.id === I.opcion ? ' class="is-elegida"' : ''}><th scope="row">${inline(t.opciones[f.id].corto)}</th><td>${int(f.atiende)}</td><td>${f.mes === null ? '—' : usd(f.mes)}</td><td>${f.por === null ? '—' : usd(f.por, f.por < 1 ? 3 : 2)}</td><td>${usd(f.renta[0])}–${int(f.renta[1])}</td><td>${usd(f.colocation[0])}–${int(f.colocation[1])}<br><small>${fmt(f.kw, 1)} kW</small></td></tr>`).join('')}</tbody></table></div>
  <p class="nota">${inline(C3.nota)}</p>
  <div class="cuentas3__resp">${C3.respuestas.map((x) => `<h3>${inline(x.pregunta)}</h3>${x.parrafos.map((q) => `<p>${inline(q)}</p>`).join('')}`).join('')}</div>
  ${enlaces(fuenteDe(C3.hechos || []))}
</section>`;
  const cero = `<details class="tarjeta plegable" id="desde-cero"><summary>${esc(t.cero.titulo)}</summary>${t.cero.bloques.map((b) => `<h3>${inline(b.titulo)}</h3>${b.parrafos.map((p) => `<p>${inline(p)}</p>`).join('')}`).join('')}${enlaces(fuenteDe(t.cero.hechos || []))}</details>`;
  const R = t.retos;
  const retos = `<details class="tarjeta retos" id="retos">
  <summary><span class="retos__t">${esc(R.titulo)} <span class="chip">${esc(R.opcional)}</span></span><span class="metas__n" data-s-metas-n>${esc(R.contador.replace('{n}', '0').replace('{total}', String(Object.keys(R.metas).length)))}</span></summary>
  <p class="retos__bajada">${inline(R.bajada)}</p>
  <div class="retos__grid retos__grid--2">
  <section class="reto apuesta" aria-labelledby="sva-t"><h3 id="sva-t">${esc(R.apuesta.titulo)}</h3><p>${inline(R.apuesta.pregunta)}</p>
    <p class="seg">${Object.entries(R.apuesta.opciones).map(([k, l]) => `<button type="button" data-s-apuesta="${k}" aria-pressed="false" disabled>${esc(l)}</button>`).join('')}</p>
    <div data-s-apuesta-res hidden><p data-s-apuesta-v></p><p>${inline(R.apuesta.explica)}</p></div></section>
  <section class="reto metas" aria-labelledby="svm-t"><h3 id="svm-t">${esc(R.metas_titulo)}</h3>
    <ol class="metas__lista">${Object.entries(R.metas).map(([k, m]) => `<li data-s-meta="${k}"><span class="meta__ico" aria-hidden="true"></span><span><b>${inline(m.titulo)}</b><br>${inline(m.como)}</span></li>`).join('')}</ol></section>
  <section class="reto transferencia" aria-labelledby="svt-t"><h3 id="svt-t">${esc(R.otro.titulo)}</h3><p>${inline(R.otro.pregunta)}</p>
    <details class="transferencia__resp"><summary>${esc(R.otro.ver)}</summary>${R.otro.respuesta.map((p) => `<p>${inline(p)}</p>`).join('')}${enlaces(fuenteDe(R.otro.hechos || []))}</details></section>
  </div>
</details>`;
  return { izq, der, abajo, tabla: `${tablaCuentas}\n${tablaNoche}\n${tablaP95}\n${tablaMem}`, cero, retos };
}

// «El DGX B300: qué cambia» («Corre tu modelo», fase 4): una tabla B200 contra B300 en «El DGX por dentro»; cada celda
// es un hecho con su fuente (los del B300, de content/calculadora/gigantes.json), y su texto no lleva números a mano
const GIGANTES_H = Object.fromEntries(json('content', 'calculadora', 'gigantes.json').hechos.map((h) => [h.id, h]));
function tarjetaB300(sim, H, t, inline) {
  if (!sim.b300) return '';
  const tb = t.b300 || fail(`textos simuladores.${sim.id}.b300: falta (${LANG})`);
  const nf = (v) => (Number.isInteger(v) ? int(v) : String(v));
  const celda = (ref, HH, fila, lado) => {
    const id = typeof ref === 'string' ? ref : ref.hecho;
    const h = HH[id] || fail(`${sim.id}.b300.${fila.id}.${lado}: el hecho «${id}» no existe`);
    const v = fila.texto ? esc(String(tr(h, 'valor'))) : nf(Math.round(numeroRef(HH, typeof ref === 'string' ? ref : { hecho: ref.hecho, n: ref.n }, `${sim.id}.b300.${fila.id}`) * (ref.x || 1) * 100) / 100);
    const fecha = h.consultado || sim.revisado;
    return `${v}${h.fuente ? ` <a class="b300__f" href="${esc(h.fuente)}" rel="noopener" target="_blank" title="${esc(tb.fuente)} · ${esc(fecha)}">↗</a>` : ''}`;
  };
  const filas = sim.b300.filas.map((f) => {
    if (!tb.filas[f.id]) fail(`textos simuladores.${sim.id}.b300.filas.${f.id}: falta (${LANG})`);
    return `<tr><th scope="row">${inline(tb.filas[f.id])}</th><td>${celda(f.b200, H, f, 'b200')}</td><td>${celda(f.b300, GIGANTES_H, f, 'b300')}</td></tr>`;
  }).join('');
  return `<section class="seccion" id="b300" aria-labelledby="b300-t">
  <h2 id="b300-t">${esc(tb.titulo)}</h2>
  <p>${inline(tb.intro)}</p>
  <div class="tabla-envoltura"><table class="tabla"><thead><tr><th>${esc(tb.col_que)}</th><th>${esc(tb.col_b200)}</th><th>${esc(tb.col_b300)}</th></tr></thead><tbody>${filas}</tbody></table></div>
  <p class="nota">${inline(tb.nota_fuentes)}</p>
  <ul class="pasos-lista">${tb.cambia.map((x) => `<li>${inline(x)}</li>`).join('')}</ul>
</section>`;
}

function paginaEquipo(sim) {
  if (!T.simuladores[sim.id]) fail(`content/textos/es.json no tiene simuladores.${sim.id}`);
  // un simulador sobre el equipo de otro («El servidor del despacho» sobre el rack) toma de aquel los textos de las
  // piezas, los cables y la ficha; lo suyo (títulos, «correr», avisos…) lo pone encima
  // (las piezas, los cables y los grupos se juntan: «El cuarto» agrega los suyos a los de «Enchúfalo»)
  // («La escala» toma los de dos: textos_de puede ser una lista, y lo de atrás va encima)
  const T0 = [].concat(sim.textos_de || []).map((id) => T.simuladores[id] || {}).reduce((a, x) => ({ ...a, ...x, piezas: { ...a.piezas, ...x.piezas }, cables: { ...a.cables, ...x.cables }, grupos: { ...a.grupos, ...x.grupos } }), {});
  const T1 = sim.caso ? mezclar(T.casos.comun, T.simuladores[sim.id]) : T.simuladores[sim.id];
  const t = sim.textos_de ? { ...T0, ...T1, piezas: { ...T0.piezas, ...T1.piezas }, cables: { ...T0.cables, ...T1.cables }, grupos: { ...T0.grupos, ...T1.grupos } } : T1;
  const eq0 = equipos[sim.equipo];
  if (!eq0) fail(`${sim.id}: no existe content/equipos/${sim.equipo}.json`);
  // un simulador puede sumarle piezas, cables y medidas al equipo de otro («extra»)
  // («La escala» suma también las de «El cuarto»: extra_de)
  const XD = sim.extra_de ? (simuladores.find((x) => x.id === sim.extra_de) || fail(`${sim.id}: extra_de «${sim.extra_de}» no existe`)).extra : {};
  const X = { piezas: [...(XD.piezas || []), ...((sim.extra || {}).piezas || [])], cables: [...(XD.cables || []), ...((sim.extra || {}).cables || [])], medidas: { ...(XD.medidas || {}), ...((sim.extra || {}).medidas || {}) } };
  const eq = sim.extra || sim.extra_de ? { ...eq0, piezas: [...eq0.piezas, ...X.piezas], cables: [...eq0.cables, ...X.cables], medidas: { ...eq0.medidas, ...X.medidas } } : eq0;
  // cada hecho de la ficha del equipo es un {marcador}: su valor con su unidad, tal cual
  // (y los hechos propios del simulador, si trae: los del despacho)
  // (un caso: también los hechos comunes de content/casos.json y los de su ficha, como {f_<id>})
  const ficha = sim.servir ? (sim.ficha ? fichasCasos[sim.ficha] : despacho) : null;
  // (y los que toma de otros equipos o simuladores sin copiarlos: hechos_de; «La escala», también los de «El cuarto»)
  const otros = [...hechosDe(sim, equipos, simuladores, { casos: casos.hechos, vision: VISION_J.hechos }), ...(sim.extra_de ? simuladores.find((x) => x.id === sim.extra_de).hechos || [] : [])];
  const todos = [...eq.hechos, ...otros, ...(sim.servir ? casos.hechos : []), ...(sim.hechos || []), ...(ficha ? Object.values(ficha).map((h) => ({ ...h, id: `f_${h.id}`, fuente: h.fuente || null })) : [])];
  const H = Object.fromEntries(todos.map((h) => [h.id, h]));
  // (en inglés, valor_en y unidad_en cuando el hecho tiene palabras: los mismos números; tools/idiomas.mjs lo revisa)
  const V = Object.fromEntries(todos.map((h) => [h.id, h.unidad ? `${tr(h, 'valor')} ${tr(h, 'unidad')}` : tr(h, 'valor')]));
  // y el valor solo, sin su unidad ({id_v}), para las frases cortas
  for (const h of todos) V[`${h.id}_v`] = String(tr(h, 'valor'));
  // el presupuesto de energía: la suma de lo que pide cada pieza contra lo que da la fuente
  const watts = (id) => numeroDe(H[id]) * (/^kW/.test(String(H[id].unidad || '')) ? 1000 : 1);   // (la fila: los kW del DGX B200)
  const filasE = eq.energia.map((e) => ({ ...e, w: watts(e.hecho) * (e.cuantas || 1) }));
  const sumaW = filasE.reduce((a, e) => a + e.w, 0);
  V.suma_w = int(sumaW);
  // (la Jetson no tiene fuente_w: NVIDIA no publica los watts de su fuente de 19 V)
  if (eq.fuente_w) V.margen_pct = int(100 * (1 - sumaW / watts(eq.fuente_w)));
  // lo que le toca a una sola fuente con todo a fondo, y contra otras capacidades (la misma fuente a 127 V…)
  if (eq.fuente_w) V.carga_una = int((100 * sumaW) / watts(eq.fuente_w));
  for (const id of eq.comparar_w || []) V[`carga_${id}`] = int((100 * sumaW) / watts(id));
  // lo que calcula «Ármala» (los canales de RAM y la carga de la fuente), de los mismos hechos
  const A = sim.sin_armado ? null : eq.armado, tA = t.armado;
  // el rack: lo que pide con las GPUs pasivas en vez de las Max-Q, y la carga de cada fuente con las dos trabajando
  const numRack = () => {
    const sumaPasiva = sumaW + 2 * (watts('gpu_server_w') - watts('gpu_w'));
    const n = { suma_w: sumaW, suma_pasiva: sumaPasiva, gpus_w: 2 * watts('gpu_w'), fuente_w: watts(eq.fuente_w), fuente_w_baja: watts('fuente_w_baja') };
    Object.assign(V, { suma_w_pasiva: int(sumaPasiva), carga_pasiva: int((100 * sumaPasiva) / n.fuente_w), carga_mitad: int((100 * sumaW) / (2 * n.fuente_w)),
      carga_mitad_baja: int((100 * sumaW) / (2 * n.fuente_w_baja)), adaptador_w: `${int(2 * watts('pcie_8p_w'))} W` });
    return n;
  };
  // el DGX B200: los topes de cada GPU según cuántas fuentes tienen luz (la tabla de NVIDIA), cuántos DIMMs y ventiladores
  const numDgx = () => ({ gpus: watts('hgx_gpus'), gpu_w: watts('pod_dgx_psu_pierde_1'), gpu_w_baja: watts('pod_dgx_psu_pierde_2_3'), psus: watts('pod_dgx_psu_cantidad'),
    psu_min: watts('dgx_psu_arranca'), apaga: watts('pod_psu_apaga'), dimm_gb: watts('dgx_dimm_gb'), dimms: Math.round((watts('dgx_ram') * 1024) / watts('dgx_dimm_gb')),
    ventiladores: watts('dgx_ventiladores'), enlaces: watts('dgx_nvlink_enlaces') });
  const num = A && sim.equipo === 'rack' ? numRack() : A && sim.equipo === 'dgx' ? numDgx() : A && sim.equipo === 'tu-compu' ? { fuente_chica_w: watts('fuente_chica_w'), ram_bw: watts('ddr5_bw') } : A && (sim.equipo === 'jetson' || sim.equipo === 'enchufalo' || sim.equipo === 'fila' || sim.equipo === 'vision') ? {} : A ? (() => {
    const canales = watts('cpu_canales'), bw = watts('ram_bw_modulo'), [oppMin, oppMax] = String(H.fuente_opp.valor).match(/\d+/g).map(Number);
    const n = { suma_w: sumaW, fuente_w: watts(eq.fuente_w), fuente_chica_w: watts('fuente_chica_w'), ram_bw_modulo: bw, cpu_canales: canales, opp_min: oppMin, opp_max: oppMax };
    Object.assign(V, { canales_n: String(canales), ram_mitad: String(canales / 2), ram_bw_total: fmt(canales * bw, 1), ram_bw_mitad: fmt((canales / 2) * bw, 1),
      carga_pct: int((100 * sumaW) / n.fuente_w), carga_pct_chica: int((100 * sumaW) / n.fuente_chica_w) });
    return n;
  })() : null;
  // la Jetson: «Córrele un modelo» (memoria, carga y tokens/s), con los números de sus hechos
  const CR = sim.gigante ? giganteDe(sim, H, V) : sim.vision ? visionDe(sim, H, V) : sim.caminos ? caminosDe(sim, H, V) : sim.pod ? podDe(sim, H, V) : sim.taller ? tallerDe(sim, eq, H, V, otros) : sim.escala ? escalaDe(sim, H, V, otros) : sim.cuarto ? cuartoDe(sim, eq0, V) : sim.servir ? servirDe(sim, H, V, t.correr) : eq.caja ? cajaDe(sim, eq, H, V) : eq.correr ? correrDe(sim, eq, H, V) : eq.enchufar ? enchufarDe(sim, eq, H, V) : null;
  // Tu compu: la fuente, el cable de la tarjeta de video y la carga cambian con la tarjeta que se elige en «Córrele un modelo»
  if (A && sim.equipo === 'tu-compu') {
    const gs = Object.keys(CR.equipos);
    for (const g of gs) if (!(A.gpus || {})[g]) fail(`${sim.equipo}.json: armado.gpus no trae la tarjeta «${g}» de la caja`);
    for (const [g, x] of Object.entries(A.gpus)) {
      if (!CR.equipos[g]) fail(`${sim.equipo}.json: armado.gpus.${g} no es una tarjeta de la caja`);
      for (const [paso, hs] of Object.entries(x.hechos || {})) { if (!A.pasos.some((p) => p.id === paso)) fail(`${sim.equipo}.json: armado.gpus.${g}.hechos.${paso} no es un paso`); for (const h of hs) if (!H[h]) fail(`${sim.equipo}.json: armado.gpus.${g} usa el hecho «${h}», que no existe`); }
      for (const [paso, os] of Object.entries(x.sin || {})) for (const o of os) if (!((A.pasos.find((p) => p.id === paso) || {}).opciones || []).slice(1).includes(o)) fail(`${sim.equipo}.json: armado.gpus.${g}.sin.${paso} quita «${o}», que no es una falla de ese paso`);
    }
    num.gpu_inicial = CR.inicial.equipo;
    num.por_gpu = Object.fromEntries(gs.map((g) => [g, { sistema_w: CR.equipos[g].sistema_w, pcie_x16: CR.equipos[g].pcie.x16, pcie_x4: CR.equipos[g].pcie.x4 }]));
  }
  // la fila de racks: el encendido de «Ármala» cuenta con los números del pod (motor/fila.mjs)
  if (A && sim.pod) Object.assign(num, CR.armado);
  // «Visión en tiempo real»: los números del borde armado (motor/camaras.mjs, en visionDe)
  if (A && sim.vision) Object.assign(num, CR.armado);
  // las tres preguntas (el despacho y los casos): lo que pide el chasis sin las GPUs, del presupuesto de energía del rack
  const CU3 = sim.servir ? cuentasDe(sim, CR, V, filasE.filter((e) => e.id !== 'gpus').reduce((a, e) => a + e.w, 0)) : null;
  // «Conéctalo» («Enchúfalo» armado): el encendido cuenta con los mismos números del banco eléctrico (motor/electrico.mjs)
  if (A && sim.equipo === 'enchufalo') {
    if (!tA || !tA.nombres || !tA.linea) fail(`simuladores.${sim.id}.armado necesita nombres y linea`);
    const { textoBanda, ...Dn } = CR;
    Object.assign(num, { D: JSON.parse(JSON.stringify(Dn)), gpus: CR.inicial.gpus, multi_a: watts(A.multi_a), nombres: tA.nombres, linea: tA.linea });
  }
  const usados = new Set();
  const { inline, marcar } = crearTexto(V, usados, `simuladores.${sim.id}`);
  const P = t.piezas, C = t.cables, F = t.ficha;
  for (const p of eq.piezas) if (!P[p.id]) fail(`simuladores.${sim.id}.piezas.${p.id} no existe`);
  for (const c of eq.cables) {
    if (!C[c.id]) fail(`simuladores.${sim.id}.cables.${c.id} no existe`);
    for (const lado of ['de', 'a']) if (!eq.piezas.find((p) => p.id === c[lado].pieza)) fail(`${sim.equipo}.json: el cable ${c.id} va ${lado} «${c[lado].pieza}», que no es una pieza`);
    for (const f of c.pines || []) if (!t.hilos[f]) fail(`simuladores.${sim.id}.hilos.${f} no existe (cable ${c.id})`);
  }
  for (const e of eq.energia) if (!t.energia.filas[e.id]) fail(`simuladores.${sim.id}.energia.filas.${e.id} no existe`);
  for (const e of eq.energia) if (!H[e.hecho]) fail(`${sim.equipo}.json: energía usa el hecho «${e.hecho}», que no existe`);
  if (A) {
    if (!tA) fail(`simuladores.${sim.id}.armado no existe`);
    for (const p of A.pasos) {
      if (p.pieza && !eq.piezas.find((x) => x.id === p.pieza)) fail(`${sim.equipo}.json: el paso ${p.id} usa la pieza «${p.pieza}», que no existe`);
      if (p.cable && !eq.cables.find((x) => x.id === p.cable)) fail(`${sim.equipo}.json: el paso ${p.id} usa el cable «${p.cable}», que no existe`);
      for (const h of p.hechos || []) if (!H[h]) fail(`${sim.equipo}.json: el paso ${p.id} usa el hecho «${h}», que no existe`);
      if (!tA.pasos[p.id]) fail(`simuladores.${sim.id}.armado.pasos.${p.id} no existe`);
      for (const o of p.opciones || []) if (!(tA.opciones[p.id] || {})[o]) fail(`simuladores.${sim.id}.armado.opciones.${p.id}.${o} no existe`);
      for (const i of p.intentos || []) if (!tA.intentos[i] || !A.intentos[i]) fail(`el intento «${i}» del paso ${p.id} no tiene datos o texto`);
    }
    // (los cables que ya estaban en el cuarto antes de armar, como el circuito del contacto de pared, no tienen paso)
    for (const c of eq.cables) if (!A.pasos.some((p) => p.cable === c.id) && !(A.ya_estan || []).includes(c.id)) fail(`${sim.equipo}.json: el cable ${c.id} no tiene paso de armado`);
    for (const p of A.pasos) if (p.si && !A.pasos.slice(0, A.pasos.indexOf(p)).some((q) => q.id === p.si.paso && [].concat(p.si.valor).every((x) => valoresDe(q).includes(x)))) fail(`${sim.equipo}.json: el paso ${p.id} depende de «${p.si.paso}» = «${p.si.valor}», que no va antes o no existe`);
    for (const [k, ids] of Object.entries(A.fallas || {})) for (const id of ids) if (!A.pasos.some((p) => p.id === id)) fail(`${sim.equipo}.json: la falla ${k} se arregla en «${id}», que no es un paso`);
    const E2 = tA.encendido;
    for (const k of Object.keys(A.fallas || {})) if (!(E2.avisos[k] || (E2.alto || {})[k])) fail(`simuladores.${sim.id}.armado.encendido no explica la falla «${k}»`);
    for (const h of [...(A.post || []), ...A.encendido, ...(A.hechos_fallas || [])]) if (!H[h]) fail(`${sim.equipo}.json: armado usa el hecho «${h}», que no existe`);
  }
  // los pasos del camino bueno (sin JavaScript se lista ese): si un paso depende de otro, ese otro con su primera opción
  const caminoBueno = (p) => { if (!p.si) return true; const d = A.pasos.find((q) => q.id === p.si.paso); return [].concat(p.si.valor).includes(d.opciones ? d.opciones[0] : 'ok') && caminoBueno(d); };
  const fuenteDe = (ids) => [...new Set(ids.flatMap((id) => (H[id] && H[id].fuente ? [H[id].fuente] : [])))];
  const enlaces = (urls) => urls.length ? `<p class="ficha__fuentes">${esc(F.fuente)} ${urls.map((u, i) => `<a href="${esc(u)}" rel="noopener" target="_blank">${i + 1}</a>`).join(' · ')}</p>` : '';
  const nombreP = (id) => inline(P[id].nombre);
  const enMano = galeria.orden.some((g) => g.id === sim.id && g.grupo === 'mano');
  const MANO = manoDe({ sim, enMano, eq, A, t, Ts: T.sitio, H, inline, esc, tr, enlaces, fuenteDe, fail });
  const COMPRA = enMano ? comprasDe({ sim, eq, filas: COMPRAS, t, Ts: T.sitio, H, inline, esc, tr, enlaces, fuenteDe, lang: LANG, fail }) : '';
  // fase 4: la hoja para imprimir, /simuladores/<id>/hoja/ (los que tienen armado y «Antes de empezar»), con sus propios globos
  const HOJA = enMano && A && eq.mano ? (() => { const uh = new Set(), th = crearTexto(V, uh, `simuladores.${sim.id}.hoja`); return { ir: hojaIr({ sim, A, S: T.sitio.hoja, inline, esc }), html: `${hojaDe({ sim, eq, A, t, Ts: T.sitio, H, inline: th.inline, esc, tr, filas: COMPRAS, lang: LANG, aviso: MANO.aviso, fail })}\n${pie(th.inline)}\n${globos(uh)}` }; })() : null;

  // ---------------- la ficha de cada pieza y de cada cable (la escena y las listas abren la misma)
  const chipsHilos = (c) => {
    const cuenta = {};
    for (const f of c.pines || []) if (f !== 'nc') cuenta[f] = (cuenta[f] || 0) + 1;
    return Object.entries(cuenta).map(([f, n]) => `<span class="hilo hilo--${f}"><i aria-hidden="true"></i>${n} × ${esc(t.hilos[f])}</span>`).join('');
  };
  const fichas = {};
  for (const p of eq.piezas) {
    const tp = P[p.id];
    const cables = eq.cables.filter((c) => c.de.pieza === p.id || c.a.pieza === p.id);
    fichas[`pieza:${p.id}`] = `<p class="ficha__t">${inline(tp.nombre)}${p.cuantas > 1 ? ` <span class="ficha__n">× ${p.cuantas}</span>` : ''}</p>
<p>${inline(tp.que)}</p>${tp.dato ? `<p class="ficha__dato">${inline(tp.dato)}</p>` : ''}${tp.ojo ? `<p class="ficha__ojo"><b>${esc(F.ojo)}</b> ${inline(tp.ojo)}</p>` : ''}
${cables.length ? `<p class="ficha__l">${esc(F.conecta)}</p><p class="ficha__ir">${cables.map((c) => `<button type="button" data-ir="cable:${c.id}">${inline(C[c.id].nombre)}</button>`).join('')}</p>` : ''}
${enlaces(fuenteDe(p.hechos || []))}<p class="ficha__pie"><button type="button" class="ficha__soltar" data-soltar>${esc(F.soltar)}</button></p>`;
  }
  for (const c of eq.cables) {
    const tc = C[c.id];
    fichas[`cable:${c.id}`] = `<p class="ficha__t">${inline(tc.nombre)}${c.cuantos > 1 ? ` <span class="ficha__n">× ${c.cuantos}</span>` : ''}</p>
<p class="ficha__ruta"><button type="button" data-ir="pieza:${c.de.pieza}">${nombreP(c.de.pieza)}</button> <span aria-hidden="true">→</span> <button type="button" data-ir="pieza:${c.a.pieza}">${nombreP(c.a.pieza)}</button></p>
<p>${inline(tc.que)}</p>${c.pines ? `<p class="ficha__l">${esc(F.hilos)}${c.awg ? ` · ${esc(F.calibre.replace('{awg}', c.awg))}` : ''}</p><p class="hilos">${chipsHilos(c)}</p>` : ''}
${tc.ojo ? `<p class="ficha__ojo"><b>${esc(F.ojo)}</b> ${inline(tc.ojo)}</p>` : ''}${enlaces(fuenteDe(c.hechos || []))}<p class="ficha__pie"><button type="button" class="ficha__soltar" data-soltar>${esc(F.soltar)}</button></p>`;
  }

  // ---------------- las listas del panel derecho: piezas por grupo y cables
  const grupos = [...new Set(eq.piezas.map((p) => p.grupo))];
  const listaPiezas = grupos.map((g) => `<p class="lista__g">${esc(t.grupos[g])}</p><div class="lista__b">${eq.piezas.filter((p) => p.grupo === g).map((p) => `<button type="button" data-elegir="pieza:${p.id}" aria-pressed="false">${inline(P[p.id].corto || P[p.id].nombre)}${p.cuantas > 1 ? ` <span>× ${p.cuantas}</span>` : ''}</button>`).join('')}</div>`).join('');
  const listaCables = `<div class="lista__b lista__b--cables">${eq.cables.map((c) => `<button type="button" data-elegir="cable:${c.id}" aria-pressed="false"><i class="lista__punto lista__punto--${c.tipo}" aria-hidden="true"></i>${inline(C[c.id].corto || C[c.id].nombre)}${c.cuantos > 1 ? ` <span>× ${c.cuantos}</span>` : ''}</button>`).join('')}</div>`;

  // ---------------- el presupuesto de energía
  const E = t.energia;
  const tablaE = `<table class="tabla tabla--energia"><thead><tr><th>${esc(E.pieza)}</th><th class="num">${esc(E.watts)}</th></tr></thead><tbody>${filasE.map((e) => `<tr><td>${inline(E.filas[e.id])}${e.nota ? ` <small>${inline(E.notas[e.nota])}</small>` : ''}</td><td class="num">${int(e.w)} W</td></tr>`).join('')}<tr class="tabla__total"><td>${esc(E.suma)}</td><td class="num">${int(sumaW)} W</td></tr>${eq.fuente_w ? `<tr><td>${nombreP(eq.fuente_pieza || 'fuente')}</td><td class="num">${esc(V[eq.fuente_w])}</td></tr>` : ''}</tbody></table>`;

  // ---------------- la escena a pantalla completa, con los paneles flotando encima (como «Hazle una pregunta»)
  const HC = CR ? (sim.gigante ? htmlGigante(CR, t.correr, inline, H, fuenteDe, enlaces, V) : sim.vision ? htmlVision(CR, t.correr, inline, H, fuenteDe, enlaces, V) : sim.caminos ? htmlCaminos(CR, t.correr, inline, H, fuenteDe, enlaces, V) : sim.pod ? htmlPod(CR, t.correr, inline, H, fuenteDe, enlaces, V) : sim.taller ? htmlTaller(CR, t.correr, inline, H, fuenteDe, enlaces, V) : sim.escala ? htmlEscala(CR, t.correr, inline, H, fuenteDe, enlaces, V) : sim.cuarto ? htmlCuarto(CR, t.correr, inline, fuenteDe, enlaces, V, sim) : sim.servir ? htmlServir(CR, t.correr, inline, fuenteDe, enlaces, V, CU3) : eq.caja ? htmlCaja(CR, t.correr, inline, H, fuenteDe, enlaces, V) : eq.enchufar ? htmlEnchufar(CR, t.correr, inline, H, fuenteDe, enlaces, V) : htmlCorrer(CR, t.correr, inline, H, fuenteDe, enlaces)) : null;
  const Hd = t.hud;
  const plegar = (lado) => `<button type="button" class="hud__plegar" data-plegar="${lado}" aria-expanded="true" disabled><span class="hud__flecha" aria-hidden="true"></span><span class="hud__plegar-t">${esc(Hd[lado])}</span></button>`;
  const ctl = t.controles;
  const seg = (attr, opciones, l) => `<fieldset class="campo"><legend class="campo__l">${esc(l)}</legend><div class="seg">${opciones.map(([v, txt]) => `<button type="button" data-${attr}="${v}" aria-pressed="false" disabled>${esc(txt)}</button>`).join('')}</div></fieldset>`;
  const controles = `<section class="mando mando--equipo" aria-labelledby="ctl-t">
  <h2 id="ctl-t" class="vh">${esc(ctl.titulo)}</h2>
  ${ctl.tapas ? seg('tapas', [['quitadas', ctl.tapas_quitadas], ['puestas', ctl.tapas_puestas]], ctl.tapas) : ''}
  <div class="solo-recorrer">${seg('cables', [['si', ctl.cables_si], ['no', ctl.cables_no]], ctl.cables)}</div>
  ${ctl.rieles ? `<div class="solo-recorrer">${seg('rieles', [['dentro', ctl.rieles_dentro], ['fuera', ctl.rieles_fuera]], ctl.rieles)}</div>` : ''}
  <div class="campo solo-recorrer"><span class="campo__l" id="desp-l">${esc(ctl.despiece)}</span>
    <input type="range" data-control="despiece" aria-labelledby="desp-l" min="0" max="1" step="0.01" value="0" disabled>
    <small>${inline(ctl.despiece_ayuda)}</small></div>
</section>
<section class="energia-hud" aria-labelledby="en-t"><h2 id="en-t" class="lista__g">${esc(E.titulo)}</h2><p>${inline(E.resumen)}</p></section>`;
  const contenido = `<article class="sim sim--equipo${CR ? ' sim--correr' : ''}">
<section class="simpant${CR ? ' is-corriendo' : ''}" data-escenario data-simpant aria-label="${esc(t.titulo)}">
  <div class="escenario__lienzo escenario__lienzo--equipo" data-lienzo role="img" aria-label="${esc(marcar(t.aria))}">
    <div class="escenario__svg escenario__svg--il" aria-hidden="true">${ilustracion(sim.ilustracion || sim.id)}</div>
    <div class="vistas" role="group" aria-label="${esc(t.vistas_titulo)}" data-solo3d hidden>${Object.entries(t.vistas).map(([k, l], i) => `<button type="button" data-vista="${k}" aria-pressed="${i === 0}">${esc(l)}</button>`).join('')}</div>
    <div class="girar" role="group" aria-label="${esc(t.girar.titulo)}" data-solo3d hidden>${['izq', 'der', 'mas', 'menos'].map((k) => `<button type="button" data-girar="${k}" aria-label="${esc(t.girar[k])}" title="${esc(t.girar[k])}">${{ izq: '⟲', der: '⟳', mas: '+', menos: '−' }[k]}</button>`).join('')}</div>
    <p class="escenario__cargando" data-cargando hidden>${esc(t.cargando)}</p>
  </div>
  <header class="sim__cab hud hud--cab">
    <p class="eyebrow"><a href="/">← ${esc(T.sitio.volver)}</a> · ${esc(marcar(t.eyebrow))}</p>
    <h1>${esc(t.titulo)}</h1>
    <p class="sim__linea">${inline(t.linea)}</p>
    ${A && !CR ? `<div class="modo seg" role="group" aria-label="${esc(tA.modo.titulo)}" data-solo3d hidden><button type="button" data-modo="recorrer" aria-pressed="true">${esc(tA.modo.recorrer)}</button><button type="button" data-modo="armar" aria-pressed="false">${esc(tA.modo.armar)}</button></div>` : ''}
    ${CR ? `<div class="modo seg" role="group" aria-label="${esc(t.correr.modo.titulo)}"><button type="button" data-modo="correr" aria-pressed="true">${esc(t.correr.modo.correr)}</button><button type="button" data-modo="recorrer" aria-pressed="false">${esc(t.correr.modo.recorrer)}</button>${A ? `<button type="button" data-modo="armar" aria-pressed="false" data-solo3d hidden>${esc(tA.modo.armar)}</button>` : ''}</div>` : ''}
  </header>
  <aside class="hud hud--izq" data-hud="izq" aria-label="${esc(Hd.izq)}">${plegar('izq')}<div class="hud__cuerpo">${HC ? HC.izq : ''}<div class="solo-ver">${controles}</div></div></aside>
  <aside class="hud hud--der" data-hud="der" aria-label="${esc(Hd.der)}">${plegar('der')}<div class="hud__cuerpo">${HC ? HC.der : ''}<nav class="lista" data-lista aria-label="${esc(t.lista_titulo)}"><p class="lista__h">${esc(t.lista_titulo)}</p>${listaPiezas}<p class="lista__h">${esc(t.cables_titulo)}</p>${listaCables}</nav>${A ? `<div class="pasos-armado" data-pasos hidden><p class="lista__h">${esc(tA.lista_titulo)}</p><ol>${A.pasos.map((p) => `<li data-paso="${p.id}">${inline(tA.pasos[p.id].titulo)}</li>`).join('')}</ol></div>` : ''}</div></aside>
  <div class="hud hud--abajo" data-hud="abajo">
    <div class="real" data-real hidden><div class="real__txt"><p class="real__l" data-real-t></p><p class="real__n" data-real-n></p></div><a class="btn btn--chico real__a" data-real-a href="#" target="_blank" rel="noopener" title="${esc(t.real.ayuda)}">${esc(t.real.buscar)} <span aria-hidden="true">↗</span></a></div>
    ${HC ? HC.abajo : ''}
    <div class="ficha" data-ficha aria-live="polite"><p>${inline(t.frases.inicio)}</p></div>
    ${A ? '<div class="armar" data-armar hidden aria-live="polite"></div>' : ''}
    <p class="escenario__cap"><span class="escenario__toca" data-toca hidden>${esc(t.toca)}</span><span class="escenario__toca" data-toca-mouse hidden>${esc(t.toca_mouse)}</span></p>
  </div>
  <a class="simpant__bajar" href="#lista-completa">${esc(Hd.bajar)}</a>
</section>
${HC ? `${HC.retos}\n${HC.tabla}\n${HC.cero}` : ''}
<section class="seccion" id="lista-completa" aria-labelledby="lc-t">
  <h2 id="lc-t">${esc(t.completa.titulo)}</h2>
  <p>${inline(t.completa.intro)}</p>
  <div class="tabla-envoltura"><table class="tabla tabla--piezas"><thead><tr><th>${esc(t.completa.pieza)}</th><th>${esc(t.completa.que)}</th><th>${esc(t.completa.fuente)}</th></tr></thead><tbody>${eq.piezas.map((p) => `<tr><td><b>${nombreP(p.id)}</b>${p.cuantas > 1 ? ` × ${p.cuantas}` : ''}</td><td>${inline(P[p.id].dato || P[p.id].que)}</td><td>${fuenteDe(p.hechos || []).map((u, i) => `<a href="${esc(u)}" rel="noopener" target="_blank">${i + 1}</a>`).join(' · ')}</td></tr>`).join('')}</tbody></table></div>
</section>
<section class="seccion" aria-labelledby="cb-t">
  <h2 id="cb-t">${esc(t.completa.cables_titulo)}</h2>
  <p>${inline(t.completa.cables_intro)}</p>
  <div class="tabla-envoltura"><table class="tabla tabla--cables"><thead><tr><th>${esc(t.completa.cable)}</th><th>${esc(t.completa.de)}</th><th>${esc(t.completa.a)}</th><th>${esc(F.hilos)}</th></tr></thead><tbody>${eq.cables.map((c) => `<tr><td><b>${inline(C[c.id].nombre)}</b>${c.cuantos > 1 ? ` × ${c.cuantos}` : ''}</td><td>${nombreP(c.de.pieza)}</td><td>${nombreP(c.a.pieza)}</td><td class="hilos">${c.pines ? chipsHilos(c) : '—'}</td></tr>`).join('')}</tbody></table></div>
</section>
${MANO.antes}
${A ? `<section class="seccion" aria-labelledby="ar-t">
  <h2 id="ar-t">${esc(tA.sinjs.titulo)}</h2>
  <p>${inline(tA.sinjs.intro)}</p>
  <ol class="pasos-lista">${A.pasos.filter(caminoBueno).map((p) => `<li><b>${punto(inline(tA.pasos[p.id].titulo))}</b> ${inline(tA.pasos[p.id].que)}${avisoPaso(p, MANO.aviso)}</li>`).join('')}</ol>
</section>` : ''}
${COMPRA}
${HOJA ? HOJA.ir : ''}
<section class="seccion" aria-labelledby="en2-t">
  <h2 id="en2-t">${esc(E.titulo)}</h2>
  <p>${inline(E.intro)}</p>
  <div class="tabla-envoltura">${tablaE}</div>
  <p>${inline(E.cierre)}</p>
</section>
${tarjetaB300(sim, H, t, inline)}
${t.avisos ? `<section class="seccion" aria-labelledby="av-t">
  <h2 id="av-t">${esc(t.avisos.titulo)}</h2>
  <p>${inline(t.avisos.intro)}</p>
  <ul class="pasos-lista avisos-lista">${t.avisos.lista.map((x) => `<li>${inline(x)}</li>`).join('')}</ul>
</section>` : ''}
<section class="seccion" aria-labelledby="sg-t"><h2 id="sg-t">${esc(t.sigue.titulo)}</h2><p>${inline(t.sigue.texto)}</p></section>
</article>
${pie(inline)}
${globos(usados)}`;
  if (errores.length && !BORRADOR) return { html: '', V };
  // «Ármala»: los pasos, los números y sus textos ya con sus marcadores y fuentes
  const enHtml = (x) => (typeof x === 'string' ? inline(x) : Object.fromEntries(Object.entries(x).map(([k, v]) => [k, enHtml(v)])));
  const armado = A ? { pasos: A.pasos, intentos: A.intentos || {}, fallas: A.fallas || {}, num, ...(A.gpus ? { gpus: A.gpus } : {}), motor: A.motor || null, post: (A.post || []).map((id) => ({ id, codigo: H[id].valor })),
    // (Tu compu: las fuentes de los pasos que cambian con la tarjeta de video, «fuentes_gpu»)
    tx: { ...enHtml(tA), aviso: MANO.aviso, fuentes: Object.fromEntries(A.pasos.map((p) => [p.id, enlaces(fuenteDe(p.hechos || []))])),
      ...(A.gpus ? { fuentes_gpu: Object.fromEntries(Object.entries(A.gpus).map(([g, x]) => [g, Object.fromEntries(Object.entries(x.hechos || {}).map(([paso, hs]) => [paso, enlaces(fuenteDe([...(A.pasos.find((p) => p.id === paso).hechos || []).filter((h) => !Object.values(A.gpus).some((y) => (y.hechos[paso] || []).includes(h))), ...hs]))]))])) } : {}), fuentes_encendido: enlaces(fuenteDe([...A.encendido, ...(A.post || []), ...(A.hechos_fallas || [])])) } } : null;
  // la ventanita de la pieza real: su nombre y la búsqueda de imágenes (no se guardan fotos de los fabricantes)
  const real = Object.fromEntries([...eq.piezas.filter((p) => p.busca).map((p) => [`pieza:${p.id}`, { t: t.real.titulo, n: inline(tr(p, 'real')), q: p.busca }]),
    ...eq.cables.filter((c) => c.busca).map((c) => [`cable:${c.id}`, { t: t.real.titulo_cable, n: inline(C[c.id].nombre), q: c.busca }])]);
  const vivos = (o) => JSON.parse(JSON.stringify(o), (k, v) => (typeof v === 'string' ? crearTexto(V, usados, `simuladores.${sim.id}.correr.vivo`, false).inline(v) : v));
  const tokensDe = (txt) => txt.match(/\s*[\p{L}\p{N}]{1,6}|\s*[^\p{L}\p{N}\s]/gu);
  const correr = !CR ? null : sim.gigante ? { ...CR, id: sim.id, modulo: 'gigante', textos: { ...vivos(t.correr.vivo), motores: T.calculadora.tu_modelo.motores }, nombres: { equipos: t.correr.equipos, racks: t.correr.racks, repartos: t.correr.repartos, montajes: t.correr.montajes, formatos: t.correr.formatos, kvs: t.correr.kvs, escenarios: Object.fromEntries(Object.entries(t.correr.escenarios).map(([k, x]) => [k, x.corto])), paradas: Object.fromEntries(Object.entries(t.correr.paradas).map(([k, x]) => [k, x.corto])), l: t.correr.l, de: t.correr.de, pides: t.correr.pides }, metas: Object.keys(t.correr.retos.metas), contador: t.correr.retos.contador, apuesta: { respuesta: t.correr.retos.apuesta.respuesta } }
    : sim.vision ? { ...CR, id: sim.id, modulo: 'camaras', textos: { ...vivos(t.correr.vivo), meta: t.correr.meta, pides: t.correr.pides }, nombres: { equipos: t.correr.equipos, escenarios: Object.fromEntries(Object.entries(t.correr.escenarios).map(([k, x]) => [k, x.corto])), etapas: t.correr.etapas }, metas: Object.keys(t.correr.retos.metas), contador: t.correr.retos.contador, apuesta: { respuesta: t.correr.retos.apuesta.respuesta } }
    : sim.caminos ? { ...CR, id: sim.id, modulo: 'caminos', textos: vivos(t.correr.vivo), nombres: { tramos: t.correr.tramos, cruza: t.correr.cruza, l_extra: t.correr.l_extra }, metas: Object.keys(t.correr.retos.metas), contador: t.correr.retos.contador, apuesta: { respuesta: t.correr.retos.apuesta.respuesta } }
    : sim.pod ? { ...CR, id: sim.id, modulo: 'pod', textos: vivos(t.correr.vivo), respuesta: tokensDe(t.correr.pantalla.respuesta), metas: Object.keys(t.correr.retos.metas), contador: t.correr.retos.contador, apuesta: { respuesta: t.correr.retos.apuesta.respuesta } }
    : sim.taller ? { ...CR, id: sim.id, modulo: 'taller', textos: vivos(t.correr.vivo), respuesta: tokensDe(t.correr.pantalla.respuesta), metas: Object.keys(t.correr.retos.metas), contador: t.correr.retos.contador, apuesta: t.correr.retos.apuesta ? { respuesta: t.correr.retos.apuesta.respuesta } : null }
    : sim.escala ? { ...CR, id: sim.id, modulo: 'visita', textos: vivos(t.correr.vivo), metas: Object.keys(t.correr.retos.metas), contador: t.correr.retos.contador, apuesta: t.correr.retos.apuesta ? { respuesta: t.correr.retos.apuesta.respuesta } : null }
    : sim.cuarto ? { ...CR, modulo: 'finde', textos: vivos(t.correr.vivo), metas: Object.keys(t.correr.retos.metas), contador: t.correr.retos.contador, apuesta: { respuesta: t.correr.retos.apuesta.respuesta } }
    : sim.servir ? { ...CR, modulo: 'servir', textos: vivos(t.correr.vivo), metas: Object.keys(t.correr.retos.metas), contador: t.correr.retos.contador, apuesta: { respuesta: t.correr.retos.apuesta.respuesta } }
    : eq.caja ? { ...CR, id: sim.id, modulo: 'caja', textos: vivos(t.correr.vivo), respuesta: t.correr.pantalla.respuesta.match(/\s*[\p{L}\p{N}]{1,6}|\s*[^\p{L}\p{N}\s]/gu), metas: Object.keys(t.correr.retos.metas), contador: t.correr.retos.contador }
    : eq.enchufar ? { ...CR, textoBanda: undefined, modulo: 'enchufar', textos: vivos(t.correr.vivo), metas: Object.keys(t.correr.retos.metas), contador: t.correr.retos.contador, apuesta: { respuesta: t.correr.retos.apuesta.respuesta } }
    : { ...CR, textos: vivos(t.correr.vivo), respuesta: t.correr.pantalla.respuesta.match(/\s*[\p{L}\p{N}]{1,6}|\s*[^\p{L}\p{N}\s]/gu), metas: Object.keys(t.correr.retos.metas), contador: t.correr.retos.contador };
  // la precarga desde la calculadora (fase 6): solo los simuladores con motor continuo, más «Visión en tiempo real» (su
  // vuelta a la calculadora); la caja de site/precarga.js dice lo que llegó y lleva de vuelta con tus respuestas
  if (correr && PRECARGA.has(sim.id)) {
    const tP = crearTexto({}, new Set(), 'sitio.precarga', false);
    correr.precarga = { tx: JSON.parse(JSON.stringify(T.sitio.precarga), (k, v) => (typeof v === 'string' ? tP.inline(v) : v)), calc: `${PRE}/calculadora/`, ...(sim.servir ? { modelo: sim.estado.modelo } : {}) };
  }
  const payload = { id: sim.id, escena: sim.escena || sim.equipo, equipo: { medidas: eq.medidas, piezas: eq.piezas.map((p) => ({ ...p, real: tr(p, 'real'), real_en: undefined })), cables: eq.cables.map((c) => ({ ...c, real: tr(c, 'real'), real_en: undefined })) }, fichas, armado, real, correr, textos: { piezas: Object.fromEntries(eq.piezas.map((p) => [p.id, marcar(P[p.id].corto || P[p.id].nombre).replace(/\*/g, '')])), cables: Object.fromEntries(eq.cables.map((c) => [c.id, marcar(C[c.id].corto || C[c.id].nombre).replace(/\*/g, '')])) } };
  const hoja = HOJA && pagina({ path: `/simuladores/${sim.id}/hoja/`, title: `${T.sitio.hoja.titulo.replace('%s', t.titulo)} · ${T.sitio.nombre}`, desc: marcar(T.sitio.hoja.desc.replace('%s', t.titulo)), contenido: HOJA.html, robots: 'noindex, follow' });
  return { V, hoja, html: pagina({ path: `/simuladores/${sim.id}/`, title: `${t.titulo} · ${T.sitio.nombre}`, desc: marcar(t.resumen).replace(/\[\[[^|\]]+\|([^\]]+)\]\]/g, '$1'), contenido, app: 'equipo',
    datosPagina: `<script type="application/json" id="datos-equipo">${JSON.stringify(payload).replace(/</g, '\\u003c')}</script>` }) };
}

// ================================================================ la portada: una galería de simuladores
function portada(vSim) {
  const usados = new Set();
  const P = T.portada;
  const { inline } = crearTexto(vSim, usados, 'portada');
  const hechos = Object.fromEntries(simuladores.map((s) => [s.id, s]));
  // tres secciones (content/galeria.json, «grupo» en cada tarjeta): «Ármalo a mano» (lo compras y lo armas tú; los que
  // además corren un modelo llevan la etiqueta «+ ponlo a trabajar»), «Ponlo a trabajar» (la máquina ya armada) y
  // «El centro de datos» (no se arma a mano)
  const GRUPOS = ['mano', 'trabajar', 'centro'];
  const grupoDe = (g) => {
    if (!GRUPOS.includes(g.grupo)) fail(`galeria.json: «${g.id}» necesita «grupo»: ${GRUPOS.join(', ')}`);
    return g.grupo;
  };
  const tarjeta = (g, k) => {
    const n = String(k + 1).padStart(2, '0');
    // «Los 6 casos»: una sola tarjeta con su índice (/casos/), no seis
    if (g.ruta) {
      const tc = T.casos;
      return `<li class="sim-t"><a href="${g.ruta}"><span class="sim-t__img" aria-hidden="true">${ilustracion(g.id)}</span><span class="sim-t__txt"><span class="sim-t__n">${n}</span><b class="sim-t__titulo">${esc(tc.titulo)}</b><span class="sim-t__linea">${inline(tc.linea)}</span></span><span class="chip chip--gratis">${esc(P.gratis)}</span></a></li>`;
    }
    if (g.hecho && !hechos[g.id]) fail(`galeria.json: «${g.id}» está marcado como hecho y no hay content/simuladores/${g.id}.json`);
    if (g.hecho && hechos[g.id].num !== k + 1) fail(`galeria.json: «${g.id}» va en el lugar ${k + 1} pero su JSON dice num ${hechos[g.id].num}`);
    const t = g.hecho ? T.simuladores[g.id] : P.pronto[g.id];
    if (!t) fail(`es.json no tiene el título de «${g.id}»`);
    const tambien = g.hecho && grupoDe(g) === 'mano' && !hechos[g.id].sin_armado && equipos[hechos[g.id].equipo]?.armado && T.simuladores[g.id].correr ? `<span class="chip chip--tambien">${esc(P.grupos.tambien)}</span>` : '';
    const cuerpo = `<span class="sim-t__img" aria-hidden="true">${ilustracion(g.id)}</span><span class="sim-t__txt"><span class="sim-t__n">${n}</span><b class="sim-t__titulo">${esc(t.titulo)}</b><span class="sim-t__linea">${inline(t.linea).replace(/<button[^>]*>([^<]*)<\/button>/g, '$1')}</span>${g.hecho && grupoDe(g) === 'mano' ? manoTarjeta(equipos[hechos[g.id].equipo], T.sitio.mano, tr, esc) : ''}</span><span class="chip${g.hecho ? (hechos[g.id].gratis === false ? ' chip--pago' : ' chip--gratis') : ''}">${esc(g.hecho ? (hechos[g.id].gratis === false ? P.pago : P.gratis) : P.proximamente)}</span>${tambien}`;
    return g.hecho ? `<li class="sim-t"><a href="/simuladores/${g.id}/">${cuerpo}</a></li>` : `<li class="sim-t is-pronto">${cuerpo}</li>`;
  };
  const secciones = GRUPOS.map((gr) => {
    const tg = P.grupos[gr];
    const lis = galeria.orden.map((g, k) => (grupoDe(g) === gr ? tarjeta(g, k) : '')).join('');
    if (!lis) fail(`la portada: la sección «${gr}» quedó vacía`);
    return `<section class="portada__grupo" aria-labelledby="gal-${gr}"><div class="portada__grupo-cab"><h2 id="gal-${gr}">${esc(tg.titulo)}</h2><p>${inline(tg.linea)}</p></div><ol class="galeria">${lis}</ol></section>`;
  }).join('\n');
  const contenido = `<section class="portada__cab">
  <div><p class="eyebrow">TrueML</p><h1>${esc(P.titulo)}</h1><p class="bajada">${inline(P.bajada)}</p></div>
  <span class="portada__t" aria-hidden="true">${marca({ maxAltura: '84px', clave: 'p' })}</span>
</section>
<a class="portada__calc" href="/calculadora/"><span class="portada__calc-il" aria-hidden="true">${ilustracion('calculadora')}</span><span class="portada__calc-txt"><span class="eyebrow">${esc(T.calculadora.portada_cta)}</span><b class="portada__calc-t">${esc(T.calculadora.titulo)}</b><span>${inline(T.calculadora.linea)}</span></span><span class="chip chip--gratis">${esc(P.gratis)}</span></a>
<p class="portada__calc2"><a class="btn" href="/calculadora/tu-modelo/">${inline(T.calculadora.tu_modelo.portada_cta)} →</a></p>
${PROY.length ? `<section class="portada__grupo" aria-labelledby="gal-proy"><div class="portada__grupo-cab"><h2 id="gal-proy"><a href="/proyectos/">${esc(T.proyectos.titulo)}</a></h2><p>${inline(T.proyectos.portada)}</p></div><ol class="proy-gal">${tarjetasProyectos(PROY, cProy())}</ol></section>` : ''}
${secciones}
<p class="portada__como">${inline(P.como)}</p>
<details class="pie__no"><summary>${esc(P.honesto_titulo)}</summary><p>${inline(P.honesto)}</p></details>
${pie(inline)}
${globos(usados)}`;
  return pagina({ path: '/', title: `${T.sitio.nombre} · TrueML`, desc: T.sitio.descripcion, contenido });
}

// ================================================================ «Los 6 casos»: el índice
function indiceCasos(vSim) {
  const usados = new Set();
  const tc = T.casos;
  const { inline } = crearTexto(vSim, usados, 'casos');
  const sims = Object.fromEntries(simuladores.map((s) => [s.id, s]));
  const tarjetas = casos.orden.map((c, k) => {
    if (!sims[c.sim]) fail(`content/casos.json: el caso «${c.id}» apunta a «${c.sim}», que no es un simulador`);
    const x = tc.lista[c.id];
    if (!x) fail(`es.json no tiene casos.lista.${c.id}`);
    return `<li class="caso-t"><a href="/simuladores/${c.sim}/"><span class="caso-t__n">${String(k + 1).padStart(2, '0')}</span><b class="caso-t__titulo">${esc(x.titulo)}</b><span class="caso-t__quien">${inline(x.quien)}</span><span class="caso-t__linea">${inline(x.linea)}</span><span class="caso-t__falla"><b>${esc(tc.la_falla)}</b> ${inline(x.falla)}</span></a></li>`;
  }).join('');
  const contenido = `<section class="portada__cab casos__cab">
  <div><p class="eyebrow"><a href="/">← ${esc(T.sitio.volver)}</a> · ${esc(tc.eyebrow)}</p><h1>${esc(tc.titulo)}</h1><p class="bajada">${inline(tc.bajada)}</p></div>
</section>
<ol class="casos">${tarjetas}</ol>
<section class="seccion" aria-labelledby="cc-t"><h2 id="cc-t">${esc(tc.como.titulo)}</h2>${tc.como.parrafos.map((p) => `<p>${inline(p)}</p>`).join('')}</section>
${pie(inline)}
${globos(usados)}`;
  return pagina({ path: '/casos/', title: `${tc.titulo} · ${T.sitio.nombre}`, desc: tc.resumen, contenido });
}

// ================================================================ «¿Qué servidor necesito?»: la calculadora
// Las preguntas (con su valor típico y su fuente o su supuesto) van en el HTML; el resultado de los valores típicos
// también, pintado aquí con el mismo site/calculadora-vista.js que usa el navegador: sin JavaScript la página se ve
// completa. site/calculadora.js lee las respuestas, corre el motor en un Web Worker y vuelve a pintar.
// Las preguntas que casi nadie sabe van plegadas en «Más preguntas».
const AVANZADAS = ['programa_gb', 'presupuesto_usd', 'entrada_p95', 'residentes_gb', 'chunk', 'traslape', 'tokens_pagina', 'parseo_pag_s', 'noche_h', 'red_ms', 'busqueda_ms', 'audio_h', 'max_pixels', 'rango', 'micro_lote', 'mfu', 'extras_cuando'];
const TAREAS_PRONTO = [];   // fase 5: ya no queda ninguna «próximamente»
function paginaCalculadora() {
  const usados = new Set();
  const C = T.calculadora;
  const { inline } = crearTexto({}, usados, 'calculadora', false);
  // los textos del resultado, ya en HTML (Markdown y glosario): los mismos en el build y en el navegador
  const aHtml = (o, k) => (typeof o === 'string' ? (k === 'nota' ? o : inline(o)) : Array.isArray(o) ? o.map((x) => aHtml(x)) : o && typeof o === 'object' ? Object.fromEntries(Object.entries(o).map(([kk, v]) => [kk, aHtml(v, kk)])) : o);
  const tx = aHtml(C);
  delete tx.nota;
  tx.sims = Object.fromEntries(Object.entries(T.simuladores).map(([id, s]) => [id, esc(s.titulo)]));
  const tq = (tarea, id) => ({ ...(tx.q[id] || {}), ...((tx.qt[tarea] || {})[id] || {}) });
  const valorTxt = (q, v, t) => {
    if (v === null || v === undefined) return '';
    if (q.tipo === 'si_no') return v ? tx.op.si : tx.op.no;
    if (q.id === 'modelo' || q.id === 'modelo_vlm') return tx.modelos[v];
    if (q.id === 'tu_compu') return v === 'ninguna' ? tx.op.ninguna : tx.equipos[v];
    if (q.tipo === 'opcion') return (tx.op[q.id] || {})[v] || esc(v);
    return `${numCalc(v)}${t.u ? ` ${t.u}` : ''}`;
  };
  // una pregunta: su etiqueta, su control, su ayuda y su típico con la fuente (o el supuesto)
  const pregunta = (q, tarea) => {
    const t = tq(tarea, q.id), idc = `q-${tarea || 'c'}-${q.id}`;
    if (!t.l) fail(`textos calculadora.q.${q.id}: falta la etiqueta (${LANG})`);
    let control;
    if (q.tipo === 'si_no') control = `<input type="checkbox" id="${idc}" name="${q.id}" data-tipico="${q.tipico ? 1 : 0}"${q.tipico ? ' checked' : ''}>`;
    else if (q.tipo === 'opcion') {
      const ops = q.id === 'modelo' ? Object.keys(TT.modelos).filter((id) => !TT.modelos[id].solo_vlm) : q.id === 'tu_compu' ? ['ninguna', ...Object.keys(TT.compu.equipos)] : q.opciones;
      control = `<select id="${idc}" name="${q.id}" data-tipico="${esc(q.tipico)}">${ops.map((o) => `<option value="${esc(o)}"${o === q.tipico ? ' selected' : ''}>${valorTxt(q, o, t)}</option>`).join('')}</select>`;
    } else control = `<span class="cq__num"><input type="number" inputmode="decimal" step="any" min="0" id="${idc}" name="${q.id}" data-tipico="${q.tipico ?? ''}" value="${q.tipico ?? ''}">${t.u ? `<span class="cq__u">${t.u}</span>` : ''}</span>`;
    // la línea del típico: con su fuente, o el supuesto
    const linea = (qq) => {
      const fuente = qq.fuente && qq.fuente.tipo === 'supuesto' ? `<span class="fuente fuente--simulacion">${tx.supuesto}</span> ${t.s || ''}` : fuenteCalc(TT, tx, qq.fuente);
      return `${qq.tipico !== null && qq.tipico !== undefined ? `${U2(tx.tipico, { v: valorTxt(qq, qq.tipico, t) })} · ` : ''}${fuente}`;
    };
    // una común cuyo típico cambia con la tarea (TT.sobre): el control lleva {tarea: típico} y una línea por tarea
    const sobre = tarea ? {} : Object.fromEntries(Object.entries(TT.sobre || {}).filter(([, o]) => o[q.id]).map(([ta, o]) => [ta, o[q.id]]));
    if (Object.keys(sobre).length) control = control.replace(' data-tipico=', ` data-sobre="${esc(JSON.stringify(Object.fromEntries(Object.entries(sobre).map(([ta, qq]) => [ta, q.tipo === 'si_no' ? (qq.tipico ? 1 : 0) : qq.tipico]))))}" data-base="${esc(q.tipo === 'si_no' ? (q.tipico ? 1 : 0) : q.tipico ?? '')}" data-tipico=`);
    const lineas = `<small class="cq__t"${Object.keys(sobre).length ? ' data-tip="*"' : ''}>${linea(q)}</small>${Object.entries(sobre).map(([ta, qq]) => `<small class="cq__t" data-tip="${ta}" hidden>${linea(qq)}</small>`).join('')}`;
    const otro = q.id === 'modelo' ? `<small class="cq__a"><a href="/calculadora/tu-modelo/" data-puerta-modelo>${tx.tu_modelo.puerta_pregunta} →</a></small>` : '';
    return `<div class="cq${q.tipo === 'si_no' ? ' cq--si' : ''}" data-q="${q.id}"${q.si ? ` data-si="${esc(q.si)}"` : ''}${q.no_en ? ` data-no="${esc(q.no_en.join(' '))}"` : ''}>${q.tipo === 'si_no' ? `<label class="cq__l cq__l--si" for="${idc}">${control} ${t.l}</label>` : `<label class="cq__l" for="${idc}">${t.l}</label>${control}`}${t.a ? `<small class="cq__a">${t.a}</small>` : ''}${otro}${lineas}</div>`;
  };
  const U2 = (s, vars) => s.replace(/\{([a-z]+)\}/g, (m, k) => (k in vars ? vars[k] : m));
  const bloque = (qs, tarea) => {
    const vis = qs.filter((q) => !AVANZADAS.includes(q.id)), mas = qs.filter((q) => AVANZADAS.includes(q.id));
    return `<div class="cq-grid">${vis.map((q) => pregunta(q, tarea)).join('')}</div>${mas.length ? `<details class="cq-mas"><summary>${tx.mas_t}</summary><div class="cq-grid">${mas.map((q) => pregunta(q, tarea)).join('')}</div></details>` : ''}`;
  };
  const comunes = TT.comunes.filter((q) => !['salir', 'tarea'].includes(q.id));
  const salir = TT.comunes.find((q) => q.id === 'salir'), tareaQ = TT.comunes.find((q) => q.id === 'tarea');
  const radio = (name, v, t, d, on, off = false) => `<label class="elige__o${off ? ' is-pronto' : ''}"><input type="radio" name="${name}" value="${v}"${on ? ' checked' : ''}${off ? ' disabled' : ''}><span class="elige__t">${t}${off ? ` <span class="chip">${tx.pronto}</span>` : ''}</span><span class="elige__d">${d}</span></label>`;
  const tareasHtml = [...tareaQ.opciones.map((id) => radio('tarea', id, tx.tareas[id].t, tx.tareas[id].d, id === tareaQ.tipico)), ...TAREAS_PRONTO.map((id) => radio('tarea', id, tx.tareas[id].t, tx.tareas[id].d, false, true))].join('');
  const porTarea = tareaQ.opciones.map((id) => `<div class="cq-tarea" data-tarea="${id}"${id === tareaQ.tipico ? '' : ' hidden'}><h3>${tx.tareas[id].t}</h3>${bloque(TT.tareas[id], id)}</div>`).join('');
  // el resultado de los valores típicos (el chat del despacho): el mismo motor y la misma vista que en el navegador
  const x = dimensionar(TT, {});
  const { html: resHtml } = vistaCalc(x, TT, tx, { pre: PRE, build: '__BUILD__', enlace: `${URL_SITIO}${PRE}/calculadora/`, hoy: TT.revisado });
  const datos = { tx, pre: PRE, lang: LANG, build: '__BUILD__' };
  const contenido = `<section class="portada__cab calc__cab">
  <div><p class="eyebrow"><a href="/">← ${esc(T.sitio.volver)}</a> · ${esc(C.eyebrow)}</p><h1>${esc(C.titulo)}</h1><p class="bajada">${inline(C.bajada)}</p></div>
  <span class="calc__il" aria-hidden="true">${ilustracion('calculadora')}</span>
</section>
<details class="seccion tarjeta calc__no"><summary>${tx.no_es_t}</summary><p>${tx.no_es}</p></details>
${puertas(tx.tu_modelo, 'tarea')}
<form class="calc-form" id="calc-form" novalidate>
<fieldset class="seccion elige elige--salir"><legend><span class="paso-num">1</span> ${tx.paso1_t}</legend><p>${tx.paso1_d}</p><div class="elige__g">${salir.opciones.map((id) => radio('salir', id, tx.salir[id].t, tx.salir[id].d, id === salir.tipico)).join('')}</div></fieldset>
<fieldset class="seccion elige"><legend><span class="paso-num">2</span> ${tx.paso2_t}</legend><p>${tx.paso2_d}</p><div class="elige__g elige__g--tareas">${tareasHtml}</div></fieldset>
<fieldset class="seccion"><legend><span class="paso-num">3</span> ${tx.paso3_t}</legend><p>${tx.paso3_d}</p>
${porTarea}
<h3>${tx.comunes_t}</h3>${bloque(comunes, '')}
<p class="calc-acciones"><button type="button" class="btn" data-calc="restaurar">${tx.restaurar}</button></p>
</fieldset>
</form>
<p class="calc-estado" data-calc-estado role="status" aria-live="polite"><noscript>${tx.sin_js}</noscript></p>
<div class="calc-barra"><button type="button" class="btn btn--primario" data-calc="imprimir">${tx.imprimir}</button><button type="button" class="btn" data-calc="copiar">${tx.copiar}</button><p class="nota">${tx.imprimir_d}</p></div>
<div id="calc-res" class="calc-res">
${resHtml}
</div>
<details class="seccion tarjeta calc__saber" id="desde-cero"><summary>${tx.saber_t}</summary><ul>${tx.saber.map((p) => `<li>${p}</li>`).join('')}</ul></details>
<details class="seccion tarjeta calc__fuera"><summary>${tx.fuera_t}</summary><p>${tx.fuera}</p></details>
${pie(inline)}
${globos(usados)}`;
  const datosPagina = `<script type="application/json" id="calc-datos">${JSON.stringify(datos).replace(/</g, '\\u003c')}</script>`;
  return pagina({ path: '/calculadora/', title: `${C.titulo} · ${T.sitio.nombre}`, desc: C.resumen, contenido, datosPagina, app: 'calculadora' });
}

// las dos puertas de la calculadora (docs/plan-corre-tu-modelo.md, sección 3): «Tengo una tarea» y «Ya tengo un modelo»,
// del mismo tamaño; la de la página en la que estás va marcada. Sin JS son dos enlaces; con JS llevan tus respuestas.
function puertas(tm, aqui) {
  const una = (id, href, t, d) => `<a class="puerta${id === aqui ? ' is-aqui' : ''}" href="${href}"${id === aqui ? ' aria-current="page"' : ''}${id === 'modelo' ? ' data-puerta-modelo' : ' data-puerta-tarea'}><b class="puerta__t">${t}</b><span class="puerta__d">${d}</span></a>`;
  return `<nav class="puertas" aria-label="${esc(tm.puertas_aria.replace(/<[^>]+>/g, ''))}">${una('tarea', aqui === 'tarea' ? '#calc-form' : '/calculadora/', tm.puerta_tarea_t, tm.puerta_tarea_d)}${una('modelo', aqui === 'modelo' ? '#calc-form' : '/calculadora/tu-modelo/', tm.puerta_modelo_t, tm.puerta_modelo_d)}</nav>`;
}

// ================================================================ «Corre tu modelo» (docs/plan-corre-tu-modelo.md, fase 3)
// /calculadora/tu-modelo/: el modelo (del catálogo, pegando su config.json o a mano), cómo lo vas a usar y el resultado
// con la vista de la calculadora (site/modelo-vista.js). El build pinta el resultado de las respuestas típicas (sin
// JavaScript ya se ve completo); site/modelo.js lee el formulario, corre el motor en el Worker y vuelve a pintar.
const AVANZADAS_TM = ['kv_bits', 'motor', 'programa_gb', 'presupuesto_usd', 'tu_compu'];
const SI_TM = { a_la_vez: 'conocer=a_la_vez', personas: 'conocer=personas', preguntas_dia: 'conocer=personas', horas: 'conocer=personas', pico: 'conocer=personas', tokens_razon: 'razona' };
// el campo de «a mano»: [id, tipo] (los textos en tu_modelo.mano)
const MANO_TM = [['P', 'n'], ['A', 'n'], ['capas', 'n'], ['ancho', 'n'], ['cabezas', 'n'], ['kv', 'n'], ['cabeza', 'n'], ['vocab', 'n'], ['contexto', 'n'], ['bits', 'bits'], ['atada', 'si'], ['expertos', 'n'], ['por_token', 'n'], ['compartidos', 'n'], ['densas', 'n'], ['completas', 'n'], ['ventana', 'n'], ['w', 'n'], ['mla', 'n'], ['r', 'n'], ['rope', 'n'], ['lineales', 'n']];
function paginaModelo() {
  const usados = new Set();
  const C = T.calculadora;
  const { inline } = crearTexto({}, usados, 'calculadora', false);
  const aHtml = (o, k) => (typeof o === 'string' ? (k === 'nota' ? o : inline(o)) : Array.isArray(o) ? o.map((x) => aHtml(x)) : o && typeof o === 'object' ? Object.fromEntries(Object.entries(o).map(([kk, v]) => [kk, aHtml(v, kk)])) : o);
  const tx = aHtml(C);
  delete tx.nota;
  tx.sims = Object.fromEntries(Object.entries(T.simuladores).map(([id, s]) => [id, esc(s.titulo)]));
  const tm = tx.tu_modelo, TM = TT.tu_modelo;
  const U2 = (s, vars) => s.replace(/\{([a-z]+)\}/g, (m, k) => (k in vars ? vars[k] : m));
  const qs = preguntasModelo(TT);
  // los botones del contexto (supuestos de modelos.json → contextos; el contrato, con los tokens por página de la tarea RAG)
  const CJ = json('content', 'calculadora', 'modelos.json').contextos, tp = TT.tareas.rag.find((q) => q.id === 'tokens_pagina');
  if (!CJ || !tp) fail('modelos.json → contextos o la pregunta tokens_pagina de RAG no existen');
  TM.contextos = { correo: CJ.correo.valor, contrato: CJ.contrato.paginas * tp.tipico, repo: CJ.repo.valor, paginas: CJ.contrato.paginas, tp: tp.tipico, tp_fuente: tp.fuente };
  for (const q of qs) if (!(tm.q[q.id] && tm.q[q.id].l) && !(tx.q[q.id] && tx.q[q.id].l)) fail(`textos calculadora.tu_modelo.q.${q.id}: falta la etiqueta (${LANG})`);
  for (const m of TM.modelos) if (!tm.licencias[m.id]) fail(`textos calculadora.tu_modelo.licencias.${m.id}: falta (${LANG})`);
  for (const e of TM.gigantes.equipos) if (!tm.equipos[e.id]) fail(`textos calculadora.tu_modelo.equipos.${e.id}: falta (${LANG})`);
  const lbl = (id) => (tm.q[id] && tm.q[id].l) || tx.q[id].l;
  const tq = (id) => ({ ...(tx.q[id] || {}), ...(tm.q[id] || {}) });
  const valorTxt = (q, v, t) => {
    if (v === null || v === undefined) return '';
    if (q.tipo === 'si_no' || q.tipo === 'booleano') return v ? tx.op.si : tx.op.no;
    if (q.id === 'tu_compu') return v === 'ninguna' ? tx.op.ninguna : tx.equipos[v];
    if (q.id === 'formato' || q.id === 'kv_bits' || q.id === 'conocer' || q.id === 'motor') return (tm.op[q.id] || {})[v] || esc(v);
    if (q.tipo === 'opcion') return (tx.op[q.id] || {})[v] || esc(v);
    return `${numCalc(v, Number.isInteger(Number(v)) ? 0 : null)}${t.u ? ` ${t.u}` : ''}`;
  };
  const pregunta = (q) => {
    const t = tq(q.id), idc = `q-m-${q.id}`, check = q.tipo === 'si_no' || q.tipo === 'booleano';
    let control;
    if (check) control = `<input type="checkbox" id="${idc}" name="${q.id}" data-tipico="${q.tipico ? 1 : 0}"${q.tipico ? ' checked' : ''}>`;
    else if (q.tipo === 'opcion') {
      const ops = q.id === 'tu_compu' ? ['ninguna', ...Object.keys(TT.compu.equipos)] : q.opciones;
      control = `<select id="${idc}" name="${q.id}" data-tipico="${esc(q.tipico)}">${ops.map((o) => `<option value="${esc(o)}"${String(o) === String(q.tipico) ? ' selected' : ''}>${valorTxt(q, o, t)}</option>`).join('')}</select>`;
    } else control = `<span class="cq__num"><input type="number" inputmode="decimal" step="any" min="0" id="${idc}" name="${q.id}" data-tipico="${q.tipico ?? ''}" value="${q.tipico ?? ''}">${t.u ? `<span class="cq__u">${t.u}</span>` : ''}</span>`;
    const fuente = q.fuente && q.fuente.tipo === 'supuesto' ? `<span class="fuente fuente--simulacion">${tx.supuesto}</span> ${t.s || ''}` : fuenteCalc(TT, tx, q.fuente);
    const linea = `<small class="cq__t">${q.tipico !== null && q.tipico !== undefined ? `${U2(tx.tipico, { v: valorTxt(q, q.tipico, t) })} · ` : ''}${fuente}</small>`;
    const ctx = q.id === 'contexto' ? `<div class="tm-ctx" role="group" aria-label="${esc(tm.ctx_botones_aria.replace(/<[^>]+>/g, ''))}">${[['correo', TM.contextos.correo], ['contrato', TM.contextos.contrato], ['repo', TM.contextos.repo], ['max', 'max']].map(([id, v]) => `<button type="button" class="btn btn--chico" data-ctx="${v}">${tm.ctx_b[id]}</button>`).join('')}</div><small class="cq__a">${U2(tm.ctx_b_d, { c: numCalc(TM.contextos.correo), pg: numCalc(TM.contextos.paginas, 0), t: numCalc(TM.contextos.tp, 0), p: numCalc(TM.contextos.contrato), r: numCalc(TM.contextos.repo), f: fuenteCalc(TT, tx, TM.contextos.tp_fuente) })}</small>` : '';
    const si = SI_TM[q.id] || q.si;
    return `<div class="cq${check ? ' cq--si' : ''}" data-q="${q.id}"${si ? ` data-si="${esc(si)}"` : ''}>${check ? `<label class="cq__l cq__l--si" for="${idc}">${control} ${t.l}</label>` : `<label class="cq__l" for="${idc}">${t.l}</label>${control}`}${t.a ? `<small class="cq__a">${t.a}</small>` : ''}${ctx}${linea}</div>`;
  };
  const paso3 = qs.filter((q) => !['modelo', 'salir'].includes(q.id));
  const vis = paso3.filter((q) => !AVANZADAS_TM.includes(q.id)), mas = paso3.filter((q) => AVANZADAS_TM.includes(q.id));
  const salir = qs.find((q) => q.id === 'salir'), modeloQ = qs.find((q) => q.id === 'modelo');
  const radio = (name, v, t, d, on) => `<label class="elige__o"><input type="radio" name="${name}" value="${v}"${on ? ' checked' : ''}><span class="elige__t">${t}</span><span class="elige__d">${d}</span></label>`;
  // el catálogo, por tamaño (los parámetros totales), con los totales y los activos de cada uno
  const grupos = [['chicos', (m) => m.ficha.P < 4e10], ['medianos', (m) => m.ficha.P >= 4e10 && m.ficha.P < 5e11], ['gigantes', (m) => m.ficha.P >= 5e11]];
  const opcion = (m) => `<option value="${m.id}"${m.id === modeloQ.tipico ? ' selected' : ''}>${esc(m.nombre)} · ${m.ficha.moe ? U2(tm.op_moe, { tot: paramsTm(m.ficha.P), act: paramsTm(m.ficha.A) }) : paramsTm(m.ficha.P)}</option>`;
  const catalogoSel = `<select id="q-m-modelo" name="modelo" data-tipico="${esc(modeloQ.tipico)}">${grupos.map(([g, f]) => `<optgroup label="${esc(tm.cat_grupos[g].replace(/<[^>]+>/g, ''))}">${TM.modelos.filter(f).map(opcion).join('')}</optgroup>`).join('')}</select>`;
  const empiezaSel = `<select id="tm-empieza" name="empieza">${TM.modelos.map((m) => `<option value="${m.id}"${m.id === 'llama70' ? ' selected' : ''}>${esc(m.nombre)}</option>`).join('')}</select>`;
  const m0 = TM.modelos.find((m) => m.id === modeloQ.tipico);
  const fm0 = m0.formatos.map((w) => `${formatoTm(tm, w)} ${numCalc(w.gb, 0)} GB`).join(' · ');
  const resumen0 = U2(m0.ficha.moe ? tm.resumen_moe : tm.resumen_denso, { tot: paramsTm(m0.ficha.P), act: paramsTm(m0.ficha.A), at: atencionTm(tm, m0.ficha.grupos_kv), f: fm0 || '—', c: m0.contexto ? numCalc(m0.contexto.tokens, 0) : '—' });
  // «a mano»: cada campo con su explicación y, de ejemplo, el valor de Llama 3.3 70B
  const ej = aMano(TM.modelos.find((m) => m.id === 'llama70').ficha);
  const manoCampo = ([id, tipo]) => {
    const t = tm.mano[id], idc = `tm-mano-${id}`;
    if (!t) fail(`textos calculadora.tu_modelo.mano.${id}: falta (${LANG})`);
    const c = tipo === 'si' ? `<input type="checkbox" id="${idc}" data-mano="${id}">` : tipo === 'bits' ? `<select id="${idc}" data-mano="${id}">${[16, 8, 4].map((b) => `<option value="${b}">${U2(tm.bits, { b })}</option>`).join('')}</select>` : `<span class="cq__num"><input type="number" inputmode="decimal" step="any" min="0" id="${idc}" data-mano="${id}"${ej[id] !== null && ej[id] !== undefined && typeof ej[id] === 'number' ? ` placeholder="${ej[id]}"` : ''}>${t.u ? `<span class="cq__u">${t.u}</span>` : ''}</span>`;
    return `<div class="cq${tipo === 'si' ? ' cq--si' : ''}">${tipo === 'si' ? `<label class="cq__l cq__l--si" for="${idc}">${c} ${t.l}</label>` : `<label class="cq__l" for="${idc}">${t.l}</label>${c}`}${t.a ? `<small class="cq__a">${t.a}</small>` : ''}</div>`;
  };
  const manoGrupo = (ids, titulo) => `<h4 class="tm-mano__g">${titulo}</h4><div class="cq-grid">${MANO_TM.filter(([id]) => ids.includes(id)).map(manoCampo).join('')}</div>`;
  const nombreCampo = (via) => `<div class="cq"><label class="cq__l" for="tm-nombre-${via}">${tm.nombre_l}</label><span class="cq__num"><input type="text" id="tm-nombre-${via}" name="nombre_${via}" maxlength="60" autocomplete="off" spellcheck="false"></span><small class="cq__a">${tm.nombre_a}</small></div>`;
  // el resultado de los valores típicos (Amazon Ergo): el mismo motor y la misma vista que en el navegador
  const x = dimensionar(TT, { tarea: 'modelo' });
  const preguntas = qs.map((q) => ({ ...q, l: lbl(q.id) }));
  const { html: resHtml } = vistaModelo(x, TT, tx, { pre: PRE, build: '__BUILD__', enlace: `${URL_SITIO}${PRE}/calculadora/tu-modelo/`, hoy: TT.revisado, preguntas, puerta: '/calculadora/' });
  const datos = { tx, pre: PRE, lang: LANG, build: '__BUILD__', preguntas: qs.map((q) => q.id) };
  const contenido = `<section class="portada__cab calc__cab">
  <div><p class="eyebrow"><a href="/calculadora/">← ${esc(C.titulo)}</a> · ${esc(C.tu_modelo.eyebrow)}</p><h1>${esc(C.tu_modelo.titulo)}</h1><p class="bajada">${inline(C.tu_modelo.bajada)}</p></div>
  <span class="calc__il" aria-hidden="true">${ilustracion('calculadora')}</span>
</section>
${puertas(tm, 'modelo')}
<details class="seccion tarjeta calc__no"><summary>${tm.no_es_t}</summary><p>${tm.no_es}</p></details>
<section class="seccion tm-palabras" aria-labelledby="tm-pal-t"><h2 id="tm-pal-t">${tm.palabras_t}</h2><ul>${tm.palabras.map((p) => `<li>${p}</li>`).join('')}</ul></section>
<form class="calc-form" id="calc-form" novalidate>
<fieldset class="seccion elige elige--salir"><legend><span class="paso-num">1</span> ${tx.paso1_t}</legend><p>${tx.paso1_d}</p><div class="elige__g">${salir.opciones.map((id) => radio('salir', id, tx.salir[id].t, tx.salir[id].d, id === salir.tipico)).join('')}</div></fieldset>
<fieldset class="seccion elige"><legend><span class="paso-num">2</span> ${tm.paso2_t}</legend><p>${tm.paso2_d}</p>
<div class="elige__g">${['catalogo', 'config', 'mano'].map((id) => radio('camino', id, tm.caminos[id].t, tm.caminos[id].d, id === 'catalogo')).join('')}</div>
<div class="tm-panel" data-camino-panel="catalogo"><div class="cq"><label class="cq__l" for="q-m-modelo">${lbl('modelo')}</label>${catalogoSel}<small class="cq__a" data-tm-resumen>${resumen0}</small><small class="cq__t">${tm.cat_fuente}</small></div></div>
<div class="tm-panel" data-camino-panel="config" hidden><p>${tm.pegar_d}</p>
<div class="cq"><label class="cq__l" for="tm-config">${tm.pegar_l}</label><textarea id="tm-config" name="config" rows="8" spellcheck="false" autocomplete="off" maxlength="200000" placeholder="{ &quot;model_type&quot;: … }"></textarea><small class="cq__a">${tm.pegar_a}</small></div>
<div class="cq-grid">${nombreCampo('config')}<div class="cq"><label class="cq__l" for="tm-declarado">${tm.declarado_l}</label><span class="cq__num"><input type="number" inputmode="decimal" step="any" min="0" id="tm-declarado" name="declarado"><span class="cq__u">${tm.declarado_u}</span></span><small class="cq__a">${tm.declarado_a}</small></div></div>
<p class="calc-acciones"><button type="button" class="btn btn--primario" data-tm="leer">${tm.leer}</button></p>
<div class="tm-leido" data-tm-leido aria-live="polite"></div></div>
<div class="tm-panel" data-camino-panel="mano" hidden><p>${tm.mano_d}</p>
<div class="tm-empieza"><label class="cq__l" for="tm-empieza">${tm.empieza_l}</label>${empiezaSel}<button type="button" class="btn" data-tm="empieza">${tm.empieza_b}</button></div>
<div class="cq-grid">${nombreCampo('mano')}</div>
${manoGrupo(['P', 'A', 'bits'], tm.mano_g.tamano)}${manoGrupo(['capas', 'ancho', 'cabezas', 'kv', 'cabeza', 'vocab', 'atada', 'contexto'], tm.mano_g.forma)}${manoGrupo(['expertos', 'por_token', 'compartidos', 'densas'], tm.mano_g.moe)}${manoGrupo(['completas', 'ventana', 'w', 'mla', 'r', 'rope', 'lineales'], tm.mano_g.atencion)}
<p class="tm-faltan" data-tm-faltan hidden></p></div>
<div class="tm-api" data-tm-api hidden><h3>${tm.api_t}</h3><p>${tm.api_d}</p><div class="cq-grid"><div class="cq"><label class="cq__l" for="tm-api-e">${tm.api_e}</label><span class="cq__num"><input type="number" inputmode="decimal" step="any" min="0" id="tm-api-e" name="api_e"><span class="cq__u">${tm.api_u}</span></span></div><div class="cq"><label class="cq__l" for="tm-api-s">${tm.api_s}</label><span class="cq__num"><input type="number" inputmode="decimal" step="any" min="0" id="tm-api-s" name="api_s"><span class="cq__u">${tm.api_u}</span></span></div></div></div>
</fieldset>
<fieldset class="seccion" data-paso3><legend><span class="paso-num">3</span> ${tm.paso3_t}</legend><p>${tm.paso3_d}</p>
<div class="cq-grid">${vis.map(pregunta).join('')}</div>
<details class="cq-mas"><summary>${tx.mas_t}</summary><div class="cq-grid">${mas.map(pregunta).join('')}</div></details>
<p class="calc-acciones"><button type="button" class="btn" data-calc="restaurar">${tx.restaurar}</button></p>
</fieldset>
</form>
<p class="calc-estado" data-calc-estado role="status" aria-live="polite"><noscript>${tm.sin_js}</noscript></p>
<div class="calc-barra"><button type="button" class="btn btn--primario" data-calc="imprimir">${tx.imprimir}</button><button type="button" class="btn" data-calc="copiar">${tx.copiar}</button><p class="nota">${tm.imprimir_d}</p></div>
<div id="calc-res" class="calc-res">
${resHtml}
</div>
<details class="seccion tarjeta calc__saber" id="desde-cero"><summary>${tm.saber_t}</summary><ul>${tm.saber.map((p) => `<li>${p}</li>`).join('')}</ul></details>
<details class="seccion tarjeta calc__fuera"><summary>${tx.fuera_t}</summary><p>${tm.fuera}</p></details>
${pie(inline)}
${globos(usados)}`;
  const datosPagina = `<script type="application/json" id="calc-datos">${JSON.stringify(datos).replace(/</g, '\\u003c')}</script>`;
  return pagina({ path: '/calculadora/tu-modelo/', title: `${C.tu_modelo.titulo} · ${T.sitio.nombre}`, desc: C.tu_modelo.resumen, contenido, datosPagina, app: 'modelo' });
}

// ================================================================ la guía de la calculadora (fase 7)
// /calculadora/guia/: las partes de referencia, el índice de lo verificado y las pruebas de aceptación del resultado que
// trae la URL (la misma consulta que el enlace permanente de la calculadora). El build pinta la de las respuestas típicas
// (sin JavaScript ya se ve completa); site/guia.js la rehace con la consulta. Se imprime como la memoria de cálculo.
function paginaGuia() {
  const usados = new Set();
  const C = T.calculadora;
  const { inline } = crearTexto({}, usados, 'calculadora', false);
  const aHtml = (o, k) => (typeof o === 'string' ? (k === 'nota' ? o : inline(o)) : Array.isArray(o) ? o.map((x) => aHtml(x)) : o && typeof o === 'object' ? Object.fromEntries(Object.entries(o).map(([kk, v]) => [kk, aHtml(v, kk)])) : o);
  const tx = aHtml(C);
  delete tx.nota;
  tx.sims = Object.fromEntries(Object.entries(T.simuladores).map(([id, s]) => [id, esc(s.titulo)]));
  const G = C.guia;
  // cada enlace del índice existe: el simulador y, en su página, el ancla (las páginas ya están armadas en «de»)
  for (const lista of Object.values(TT.guia.armado)) for (const a of lista) {
    if (!T.simuladores[a.sim]) fail(`guia.armado: «${a.sim}» no tiene textos`);
    if (!tx.guia.a[a.id]) fail(`textos calculadora.guia.a.${a.id}: falta (${LANG})`);
  }
  for (const d of TT.guia.dojo) if (!tx.guia.dojo[d.id]) fail(`textos calculadora.guia.dojo.${d.id}: falta (${LANG})`);
  for (const d of TT.guia.docs) if (!tx.guia.docs[d.id]) fail(`textos calculadora.guia.docs.${d.id}: falta (${LANG})`);
  const x = dimensionar(TT, {});
  const g = guiaDe(TT, x);
  for (const p of g.pruebas) if (!tx.guia.t[p.id]) fail(`textos calculadora.guia.t.${p.id}: falta (${LANG})`);
  // «Corre tu modelo» (fase 4): el camino del modelo, en casos que cubren cada escalón (el gigante en un servidor y
  // en varios, el B300, uno mediano y uno chico), con todos sus textos y sin huecos en lo que se pinta
  for (const q of CASOS_GUIA_MODELO) {
    const c = guiaConsulta(TT, q);
    const xm = dimensionar(TT, c.r);
    const gm = guiaDe(TT, xm);
    for (const p of gm.pruebas) if (!tx.guia.t[p.id]) fail(`textos calculadora.guia.t.${p.id}: falta (${LANG}) · ${q}`);
    for (const d of gm.indice.docs) if (!d.receta && !tx.guia.docs[d.id]) fail(`textos calculadora.guia.docs.${d.id}: falta (${LANG}) · ${q}`);
    for (const d of gm.indice.docs) if (d.receta && !tx.tu_modelo.motores[d.receta]) fail(`textos calculadora.tu_modelo.motores: falta el motor de «${d.id}» (${LANG}) · ${q}`);
    const h = vistaGuia(xm, gm, TT, tx, { pre: PRE, build: '__BUILD__', enlace: `${URL_SITIO}${PRE}/calculadora/guia/`, volver: `${PRE}/calculadora/`, hoy: TT.revisado }).html;
    const plano = h.replace(/<[^>]+>/g, ' ').replace(/\s+/g, ' ');
    const malo = plano.match(/undefined|NaN|null|\{[a-z_0-9]+\}|\*\*/);
    if (malo) fail(`/calculadora/guia/?${q}: «${malo[0]}» en lo que se pinta (${LANG}): …${plano.slice(Math.max(0, malo.index - 160), malo.index + 60)}…`);
  }
  const { html: resHtml } = vistaGuia(x, g, TT, tx, { pre: PRE, build: '__BUILD__', enlace: `${URL_SITIO}${PRE}/calculadora/guia/`, volver: `${PRE}/calculadora/`, hoy: TT.revisado });
  const datos = { tx, pre: PRE, lang: LANG, build: '__BUILD__' };
  const contenido = `<section class="portada__cab calc__cab guia__cab">
  <div><p class="eyebrow"><a href="/calculadora/">← ${esc(G.eyebrow)}</a></p><h1>${esc(G.titulo)}</h1><p class="bajada">${inline(G.bajada)}</p></div>
  <span class="calc__il" aria-hidden="true">${ilustracion('calculadora')}</span>
</section>
<details class="seccion tarjeta calc__no"><summary>${tx.guia.no_es_t}</summary><p>${tx.guia.no_es}</p></details>
<p class="calc-estado" data-calc-estado role="status" aria-live="polite"><noscript>${tx.sin_js}</noscript></p>
<div class="calc-barra"><button type="button" class="btn btn--primario" data-calc="imprimir">${tx.imprimir}</button><button type="button" class="btn" data-calc="copiar">${tx.copiar}</button><p class="nota">${tx.imprimir_d}</p></div>
<div id="calc-res" class="calc-res guia">
${resHtml}
</div>
${pie(inline)}
${globos(usados)}`;
  const datosPagina = `<script type="application/json" id="calc-datos">${JSON.stringify(datos).replace(/</g, '\\u003c')}</script>`;
  return pagina({ path: '/calculadora/guia/', title: `${G.titulo} · ${T.sitio.nombre}`, desc: G.resumen, contenido, datosPagina, app: 'guia' });
}

// ================================================================ lo que quedó en español en una página en inglés
// El texto que se ve (sin etiquetas ni scripts) y los textos del JSON de la página (los que pinta app.js o equipo.js):
// un trozo con acentos, ñ, ¿¡ o dos palabras cortas del español es un resto. Se permiten los nombres propios de
// México y de IA Privada (RESTOS_OK), y el enlace al español del selector de idioma. No se revisan las specs de las
// calculadoras de IA Privada (calc: el motor las evalúa, no se ven), ni las notas ni lo que se busca en la web (busca, q).
const RESTOS_OK = /\b(Querétaro|México|Español|español|IA Privada|NOM-001-SEDE-2012|NOM|Ciudad de México|CDMX|tinaco|licitación pública|Unidad de Transparencia|Volteck|Truper|Dojo|Sensei|Ley de Instituciones de Crédito|Comisión Nacional Bancaria y de Valores|adjudicación directa|invitación a cuando menos tres)\b/g;
const PALABRAS_ES = /(?<![\p{L}\d_-])(de|del|la|las|el|los|con|por|para|una|que|cada|más|sin|desde|hasta|según|pero|también|y|o)(?![\p{L}\d_-])/giu;
function restosEs(html) {
  const malos = new Set();
  const revisar = (txt) => {
    for (const trozo of String(txt).split(/\n|(?<=[.!?:;])\s+/)) {
      const t = trozo.replace(RESTOS_OK, '').replace(/https?:\/\/\S+/g, '').replace(/`[^`]*`/g, '').replace(/\{[a-z0-9_]+\}/g, '');
      if (/[áéíóúñ¿¡]/i.test(t) || (t.match(PALABRAS_ES) || []).length >= 2) malos.add(trozo.trim().slice(0, 140));
    }
  };
  for (const m of html.matchAll(/<script type="application\/json"[^>]*>([^]*?)<\/script>/g)) {
    (function walk(o, k) {
      if (typeof o === 'string') { if (/\s/.test(o) && !/^(https?:|\/)/.test(o)) revisar(o.replace(/<[^>]+>/g, ' ')); }
      else if (Array.isArray(o)) o.forEach((x) => walk(x, k));
      else if (o && typeof o === 'object') for (const kk in o) if (!['busca', 'q', 'nota', 'flujo', 'calc'].includes(kk)) walk(o[kk], kk);
    })(JSON.parse(m[1]), '');
  }
  const visible = html.replace(/<pre class="proy-cod[^]*?<\/pre>/g, ' ').replace(/<script[^]*?<\/script>/g, ' ').replace(/<style[^]*?<\/style>/g, ' ').replace(/<a class="idioma"[^>]*>[^<]*<\/a>/g, ' ')
    .replace(/<(p|li|h[1-6]|td|th|div|button|summary|label|span|small|b|figcaption|caption|text|tspan|title|option)\b/g, '\n<$1').replace(/<[^>]+>/g, '')
    .replace(/&amp;/g, '&').replace(/&lt;/g, '<').replace(/&gt;/g, '>').replace(/&quot;/g, '"');
  revisar(visible);
  // y los atributos que se leen (aria-label, title, alt, placeholder)
  for (const m of html.replace(/<a class="idioma"[^>]*>/g, '').matchAll(/\b(?:aria-label|title|alt|placeholder)="([^"]*)"/g)) revisar(m[1]);
  return [...malos].filter(Boolean);
}

// ================================================================ escribir dist/
rmSync(OUT, { recursive: true, force: true });
mkdirSync(OUT, { recursive: true });
const pages = {};
// las rutas de la app (sin idioma): en inglés, cada enlace a una de ellas lleva /en/ delante
const RUTAS = new Set(['/', '/casos/', '/calculadora/', '/calculadora/guia/', '/calculadora/tu-modelo/', ...simuladores.map((s) => `/simuladores/${s.id}/`), '/proyectos/', ...PROY.map((p) => `/proyectos/${p.id}/`)]);
// (menos el selector de idioma, que va a la otra versión: se protege con § mientras se reescribe)
const conPrefijo = (html) => html.replace(/<a class="idioma" href="/g, '<a class="idioma" href="§')
  .replace(/(href="|href=\\"|\]\()\/(#[^"\\)]*)?(?=["\\)])/g, (m, a, h) => `${a}${PRE}/${h || ''}`)
  .replace(/(href="|href=\\"|\]\(|"|\()\/(?!proyectos\/[a-z0-9-]+\/(?:kit\/|portada\.webp))((?:simuladores\/[a-z0-9-]+|proyectos\/[a-z0-9-]+|proyectos|casos|calculadora)\/)/g, (m, a, r) => (RUTAS.has(`/${r}`) ? `${a}${PRE}/${r}` : m))
  .replace(/<a class="idioma" href="§/g, '<a class="idioma" href="');
for (const L of IDIOMAS) {
  LANG = L; T = textos[L]; PRE = L === 'es' ? '' : `/${L}`;
  const de = {};
  let vPrimero = null, vEquipos = {};
  for (const s of simuladores) {
    if (s.tipo === 'equipo') { const { html, V, hoja } = paginaEquipo(s); de[`/simuladores/${s.id}/`] = html; if (hoja) de[`/simuladores/${s.id}/hoja/`] = hoja; vEquipos = { ...vEquipos, ...V }; continue; }
    const { html, V } = paginaSimulador(s); de[`/simuladores/${s.id}/`] = html; vPrimero ??= V;
  }
  de['/'] = portada({ ...vEquipos, ...vPrimero });
  de['/casos/'] = indiceCasos({});
  de['/calculadora/'] = paginaCalculadora();
  de['/calculadora/guia/'] = paginaGuia();
  de['/calculadora/tu-modelo/'] = paginaModelo();
  if (PROY.length) { de['/proyectos/'] = indiceProyectos(PROY, cProy()); for (const p of PROY) { de[`/proyectos/${p.id}/`] = paginaProyecto(p, PROY, cProy()); if (p.cableado) de[`/proyectos/${p.id}/cableado/`] = paginaCableado(p, cProy()); } }
  // cada enlace del índice de la guía lleva a un ancla que existe en su página (#ar-t, #lista-completa)
  for (const lista of Object.values(TT.guia.armado)) for (const a of lista) if (de[`/simuladores/${a.sim}/`] && !de[`/simuladores/${a.sim}/`].includes(`id="${a.ancla}"`)) errores.push(`guia.armado.${a.id}: /simuladores/${a.sim}/ no tiene id="${a.ancla}" (${L})`);
  // (en inglés, el porcentaje va pegado: «40%», como se escribe allá; en español, «40 %»)
  for (const [path, html] of Object.entries(de)) pages[`${PRE}${path}`] = PRE ? conPrefijo(html).replace(/(\d|\}|%[a-z_]+) %(?![\w])/g, '$1%') : html;
}
LANG = 'es'; T = textos.es; PRE = '';
// «Ármalo a mano», fase 3: cada fila de compra es de un simulador de la sección, los seis tienen su lista, ningún link
// de compra en inglés; y content/compras/pendientes.md, lo que el dueño buscará en Mercado Libre
{
  const simDe = Object.fromEntries(galeria.orden.filter((g) => g.grupo === 'mano').map((g) => [simuladores.find((s) => s.id === g.id).equipo, g.id]));
  for (const r of COMPRAS) if (!simDe[r.equipo]) errores.push(`content/compras/piezas.json: ${r.equipo}/${r.id}: ${r.equipo} no es de un simulador de «Ármalo a mano»`);
  for (const [e, s] of Object.entries(simDe)) if (!COMPRAS.some((r) => r.equipo === e)) errores.push(`content/compras/piezas.json: ${s} no tiene lista de compra`);
  for (const [path, html] of Object.entries(pages)) if (path.startsWith('/en/') && /rel="sponsored|mercadolibre\.com|meli\.la/.test(html)) errores.push(`${path}: un link de compra en inglés (plan-afiliados §5)`);
  if (!errores.length && !process.env.ARMA_DIST) writeFileSync(join(ROOT, 'content', 'compras', 'pendientes.md'), pendientesMd({ filas: COMPRAS, simDe, titulos: Object.fromEntries(Object.values(simDe).map((s) => [s, textos.es.simuladores[s].titulo])), H: Object.fromEntries(Object.keys(simDe).map((e) => [e, Object.fromEntries(equipos[e].hechos.map((h) => [h.id, h]))])), equipos }) + '\n');
}
// lo que quedó en español en las páginas en inglés (un texto armado en el código, un dato sin su inglés…)
if (EN) for (const [path, html] of Object.entries(pages)) if (path.startsWith('/en/')) for (const r of restosEs(html)) errores.push(`${path}: parece español: «${r}»`);
if (errores.length && BORRADOR) console.log(`[build] BORRADOR: ${new Set(errores).size} error(es):\n  ${[...new Set(errores)].join('\n  ')}`);
else if (errores.length) fail('\n  ' + [...new Set(errores)].join('\n  '));
for (const [path, html] of Object.entries(pages)) { mkdirSync(join(OUT, path), { recursive: true }); writeFileSync(join(OUT, path, 'index.html'), html); console.log(`[build] ${path}`); }

// la escena de cada equipo: site/<equipo>.js (sobre motor3d.js)
const EQUIPOS_JS = [...new Set(simuladores.filter((s) => s.tipo === 'equipo').map((s) => `${s.escena || s.equipo}.js`))];
for (const f of EQUIPOS_JS) if (!existsSync(join(ROOT, 'site', f))) fail(`falta site/${f}, la escena del equipo`);
const CSS = [['vendor', 'trueml', 'tokens.css'], ['vendor', 'trueml', 'piezas.css'], ['vendor', 'ronda', 'components.css'], ['site', 'arma.css'], ['site', 'proyectos', 'proyectos.css'], ['site', 'proyectos', 'cableado.css']].map((p) => leer(...p)).join('\n');
writeFileSync(join(OUT, 'arma.css'), CSS);
for (const f of ['calculadora.js', 'calculadora-vista.js', 'calculadora-worker.js', 'guia.js', 'guia-vista.js', 'modelo.js', 'modelo-vista.js']) copyFileSync(join(ROOT, 'site', f), join(OUT, f));
for (const f of ['app.js', 'escena.js', 'equipo.js', 'motor3d.js', 'wrx90.js', ...EQUIPOS_JS, 'armado.js', 'correr.js', 'caja.js', 'enchufar.js', 'servir.js', 'finde.js', 'taller.js', 'visita.js', 'pod.js', 'caminos.js', 'camaras.js', 'gigante.js', 'precarga.js', 'tema.js', 'manifest.webmanifest']) copyFileSync(join(ROOT, 'site', f), join(OUT, f));
// three.js empaquetado y fijado (vendor/three/LEEME.md): va en su propia caché del service worker, con la versión como llave
const THREE = json('vendor', 'three', 'version.json');
mkdirSync(join(OUT, 'vendor', 'three'), { recursive: true });
copyFileSync(join(ROOT, 'vendor', 'three', THREE.archivo), join(OUT, 'vendor', 'three', THREE.archivo));
if (createHash('sha256').update(readFileSync(join(ROOT, 'vendor', 'three', THREE.archivo))).digest('hex') !== THREE.sha256) fail(`vendor/three/${THREE.archivo} no coincide con el sha256 de version.json`);
for (const f of ['escena.js', 'motor3d.js']) if (!leer('site', f).includes(`./vendor/three/${THREE.archivo}`)) fail(`site/${f} no importa ./vendor/three/${THREE.archivo}`);
// cada THREE.<Clase> que usan las escenas tiene que estar en entrada.mjs (si no, el paquete rehecho no la trae y la escena se cae a la ilustración)
{
  const entrada = leer('vendor', 'three', 'entrada.mjs');
  const exportadas = new Set([...entrada.matchAll(/export\s*\{([^}]*)\}/g)].flatMap((m) => m[1].split(',').map((x) => x.trim()).filter(Boolean)));
  const usadas = new Set(readdirSync(join(ROOT, 'site')).filter((f) => f.endsWith('.js')).flatMap((f) => [...leer('site', f).matchAll(/\bTHREE\.([A-Z][A-Za-z0-9]*)/g)].map((m) => m[1])));
  const faltan = [...usadas].filter((c) => !exportadas.has(c));
  if (faltan.length) fail(`vendor/three/entrada.mjs no exporta ${faltan.join(', ')} (las usa site/): agrégalas y rehaz el paquete (vendor/three/LEEME.md)`);
}
copyFileSync(join(ROOT, 'vendor', 'ronda', 'diagram.js'), join(OUT, 'diagram.js'));
if (EN) writeFileSync(join(OUT, 'diagram-en.js'), diagramaEn);
copyFileSync(join(ROOT, 'vendor', 'trueml', 'piezas.js'), join(OUT, 'piezas.js'));
// piezas.js es de TrueML (apps/trueml, en español); las páginas en inglés cargan una copia con sus textos en inglés
const PIEZAS_EN = [['aria-label\': \'Volver\'', 'aria-label\': \'Back\''], ['Volver a la portada de TrueML, todas las herramientas', 'Back to the TrueML home page, all the tools'], ['<small>Volver a</small>', '<small>Back to</small>'], ['\'Ir a la portada de \' + herramienta', '\'Go to the home page of \' + herramienta']];
let piezasEn = leer('vendor', 'trueml', 'piezas.js');
for (const [a, b] of PIEZAS_EN) { if (!piezasEn.includes(a)) fail(`vendor/trueml/piezas.js ya no dice «${a}»: revisa PIEZAS_EN en tools/build.mjs`); piezasEn = piezasEn.split(a).join(b); }
if (EN) writeFileSync(join(OUT, 'piezas-en.js'), piezasEn);
mkdirSync(join(OUT, 'calculadora'), { recursive: true });
writeFileSync(join(OUT, 'calculadora', 'tablas.json'), TABLAS);
mkdirSync(join(OUT, 'motor'), { recursive: true });
const MOTOR = readdirSync(join(ROOT, 'motor')).filter((f) => f.endsWith('.mjs'));
for (const f of MOTOR) copyFileSync(join(ROOT, 'motor', f), join(OUT, 'motor', f));
mkdirSync(join(OUT, 'vendor', 'ia-privada'), { recursive: true });
copyFileSync(join(ROOT, 'vendor', 'ia-privada', 'evaluar.mjs'), join(OUT, 'vendor', 'ia-privada', 'evaluar.mjs'));
// el ícono: la T de TrueML sobre azul marino
// (como el de IA Privada: la T anidada con su caja; sin el width="100%" ni el style de la marca, que no valen en un ícono)
const tIcono = marca({ clave: 'i' }).replace(/ width="100%"/, '').replace(/ style="[^"]*"/, '').replace(/ role="img" aria-label="TrueML"/, '').replace(/^<svg/, '<svg x="124.9" y="61.4" width="262.2" height="409.6"');
writeFileSync(join(OUT, 'icon.svg'), `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 512 512"><title>TrueML · Arma tu servidor</title><rect width="512" height="512" rx="112" fill="#0E1530"/>${tIcono}</svg>\n`);

// los proyectos de visión: su motor 3D, su escena, su motor de números, su imagen y su kit de código
const PROY_JS = ['pagina.js', 'motor.js', ...PROY.map((p) => `${p.id}.js`)], PROY_HASH = [];
{
  const T3 = json('vendor', 'three', 'version-proyectos.json'), b = readFileSync(join(ROOT, 'vendor', 'three', T3.archivo));
  if (createHash('sha256').update(b).digest('hex') !== T3.sha256) fail(`vendor/three/${T3.archivo} no coincide con version-proyectos.json`);
  if (!leer('site', 'proyectos', 'motor.js').includes(`../vendor/three/${T3.archivo}`)) fail(`site/proyectos/motor.js no importa ${T3.archivo}`);
  copyFileSync(join(ROOT, 'vendor', 'three', T3.archivo), join(OUT, 'vendor', 'three', T3.archivo));
  mkdirSync(join(OUT, 'proy'), { recursive: true }); mkdirSync(join(OUT, 'motor', 'proyectos'), { recursive: true });
  for (const f of PROY_JS) { copyFileSync(join(ROOT, 'site', 'proyectos', f), join(OUT, 'proy', f)); PROY_HASH.push(leer('site', 'proyectos', f)); }
  for (const p of PROY) {
    copyFileSync(join(ROOT, 'motor', 'proyectos', `${p.id}.mjs`), join(OUT, 'motor', 'proyectos', `${p.id}.mjs`)); PROY_HASH.push(leer('motor', 'proyectos', `${p.id}.mjs`));
    if (p.portada) copyFileSync(p.portada, join(OUT, 'proyectos', p.id, 'portada.webp'));
    for (const [r, f] of Object.entries(p.kit)) { const d = join(OUT, 'proyectos', p.id, 'kit', r); mkdirSync(join(d, '..'), { recursive: true }); copyFileSync(f, d); }
  }
}
// «Visión industrial» (/vision/): solo en español y con su propio diseño, por eso no pasa por pagina() ni por /en/
let VISION; try { VISION = construirVision(OUT); } catch (e) { fail(e.message); }
for (const [p, html] of Object.entries(VISION.paginas)) { mkdirSync(join(OUT, p), { recursive: true }); console.log(`[build] ${p}`); }
const urls = Object.keys(pages);
const core = [...urls, '/arma.css', '/app.js', '/escena.js', '/equipo.js', '/motor3d.js', '/wrx90.js', ...EQUIPOS_JS.map((f) => `/${f}`), '/armado.js', '/correr.js', '/caja.js', '/enchufar.js', '/servir.js', '/finde.js', '/taller.js', '/visita.js', '/pod.js', '/caminos.js', '/camaras.js', '/gigante.js', '/precarga.js', '/tema.js', '/piezas.js', ...(EN ? ['/piezas-en.js', '/diagram-en.js'] : []), '/diagram.js', '/icon.svg', '/manifest.webmanifest', ...MOTOR.map((f) => `/motor/${f}`), '/vendor/ia-privada/evaluar.mjs', '/calculadora.js', '/calculadora-vista.js', '/calculadora-worker.js', '/guia.js', '/guia-vista.js', '/modelo.js', '/modelo-vista.js', '/calculadora/tablas.json', ...PROY_JS.map((f) => `/proy/${f}`), ...PROY.map((p) => `/motor/proyectos/${p.id}.mjs`), '/vision/', '/vision/vision.css', '/vision/estacion.js'];
const hash = createHash('sha256');
for (const p of urls.sort()) hash.update(p).update(pages[p]);
for (const f of EQUIPOS_JS) hash.update(leer('site', f));
hash.update(piezasEn).update(diagramaEn).update(CSS).update(leer('site', 'app.js')).update(leer('site', 'escena.js')).update(leer('site', 'equipo.js')).update(leer('site', 'motor3d.js')).update(leer('site', 'wrx90.js')).update(leer('site', 'armado.js')).update(leer('site', 'correr.js')).update(leer('site', 'caja.js')).update(leer('site', 'enchufar.js')).update(leer('site', 'servir.js')).update(leer('site', 'finde.js')).update(leer('site', 'taller.js')).update(leer('site', 'visita.js')).update(leer('site', 'pod.js')).update(leer('site', 'caminos.js')).update(leer('site', 'camaras.js')).update(leer('site', 'gigante.js')).update(leer('site', 'precarga.js')).update(leer('site', 'tema.js')).update(leer('vendor', 'ronda', 'diagram.js'));
for (const f of MOTOR) hash.update(leer('motor', f));
for (const x of [...PROY_HASH, ...VISION.propio, ...Object.values(VISION.paginas)]) hash.update(x);
hash.update(TABLAS);
for (const f of ['calculadora.js', 'calculadora-vista.js', 'calculadora-worker.js', 'guia.js', 'guia-vista.js', 'modelo.js', 'modelo-vista.js']) hash.update(leer('site', f));
const BUILD = hash.digest('hex').slice(0, 12);
// la calculadora imprime el BUILD en su memoria de cálculo: el hash se sacó con «__BUILD__» y aquí se pone el de verdad,
// y cada página carga su CSS y su JS desde /v/<BUILD>/… (vercel.json lo reescribe a la raíz): un service worker de un
// deploy anterior no tiene esas rutas en su caché y los pide a la red, así que nunca junta JS viejo con una página nueva
for (const [p, html] of Object.entries({ ...pages, ...VISION.paginas })) writeFileSync(join(OUT, p, 'index.html'), html.split('__BUILD__').join(BUILD));
writeFileSync(join(OUT, 'sw.js'), leer('site', 'sw.js').replace("'__BUILD__';", `'${BUILD}';`).replace('= __PAGES__;', `= ${JSON.stringify(core)};`).replace("'__THREE__';", `'${THREE.cache || THREE.version}';`).replace("'__THREE_URL__';", `'/vendor/three/${THREE.archivo}';`));
writeFileSync(join(OUT, 'robots.txt'), `User-agent: *\nAllow: /\nSitemap: ${URL_SITIO}/sitemap.xml\n`);
// el sitemap con las dos versiones de cada página (hreflang); sin las hojas para imprimir, que llevan noindex porque
// repiten lo del simulador (plan «Ármalo a mano», fase 4); sí van en el service worker, para abrir sin conexión
const alternas = (p) => { const base = p.replace(/^\/en\//, '/'); return EN ? `\n    <xhtml:link rel="alternate" hreflang="es" href="${URL_SITIO}${base}"/>\n    <xhtml:link rel="alternate" hreflang="en" href="${URL_SITIO}/en${base}"/>\n    <xhtml:link rel="alternate" hreflang="x-default" href="${URL_SITIO}${base}"/>\n  ` : ''; };
writeFileSync(join(OUT, 'sitemap.xml'), `<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" xmlns:xhtml="http://www.w3.org/1999/xhtml">\n${urls.filter((p) => !p.endsWith('/hoja/')).map((p) => `  <url><loc>${URL_SITIO}${p}</loc>${alternas(p)}</url>`).join('\n')}\n${Object.keys(VISION.paginas).map((p) => `  <url><loc>${URL_SITIO}${p}</loc></url>`).join('\n')}\n</urlset>\n`);
if (avisos.length) console.log(`[build] avisos:\n  ${avisos.join('\n  ')}`);
console.log(`[build] listo: ${urls.length + Object.keys(VISION.paginas).length} páginas · ${simuladores.length} simulador(es) · BUILD ${BUILD}`);
