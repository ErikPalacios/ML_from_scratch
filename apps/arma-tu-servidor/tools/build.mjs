#!/usr/bin/env node
// El build de «Arma tu servidor»: páginas estáticas en dist/ que se ven completas sin JavaScript y abren sin conexión.
//   node tools/build.mjs
// Por cada reto: los textos (content/textos/es.json) con sus {marcadores} llenos con las cifras del motor (la capa
// estática evalúa las calculadoras de IA Privada), el SVG del estado inicial del flujo (dibujado por vendor/ronda/
// diagram.js en Node con un DOM mínimo), las cuentas, la tabla de la tanda del p95 y los datos que app.js anima.
// Falla si un marcador no existe, si un término del glosario no existe o si un número no sale de los datos.
import { writeFileSync, mkdirSync, copyFileSync, rmSync, readdirSync, existsSync } from 'node:fs';
import { join } from 'node:path';
import { createHash } from 'node:crypto';
import { ROOT, leer, json, cargar, numeroDe } from './datos.mjs';
import { instalarDom } from './dom-min.mjs';
import { estatico } from '../motor/estatico.mjs';
import { tabla, REPARTOS } from '../motor/tanda.mjs';
import { capaReplicas } from '../motor/vista.mjs';
import { marca, donar } from '../vendor/trueml/lib.mjs';

const OUT = join(ROOT, 'dist');
const CLAVE = 'arma';
const { datos, despacho, retos, textos, glosario } = cargar();
const T = textos.es;
const URL_SITIO = T.sitio.url;   // https://armaservidor.trueml.app (el host *.vercel.app redirige ahí: vercel.json)
const errores = [];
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
      const g = glosario[id];
      if (!g) { errores.push(`${donde}: el término [[${id}]] no está en el glosario de IA Privada`); return t || id; }
      usados.add(id);
      return `<button type="button" class="glo" popovertarget="glo-${id}">${t || esc(g.termino)}</button>`;
    });
  };
  return { marcar, inline };
}

// El globo de un término: su nombre, el inglés, la definición corta de IA Privada y el enlace a su glosario.
function globos(usados) {
  const plano = (s) => esc(s.replace(/\[\[([a-z0-9-]+)(?:\|([^\]]+))?\]\]/g, (_, id, t) => t || (glosario[id] ? glosario[id].termino : id)).replace(/\\\(|\\\)/g, ''))
    .replace(/\*\*([^*]+)\*\*/g, '<b>$1</b>').replace(/`([^`]+)`/g, '<code>$1</code>');
  return [...usados].sort().map((id) => {
    const g = glosario[id];
    return `<div class="glo-pop" popover id="glo-${id}"><p class="glo-pop__t">${esc(g.termino)}${g.en ? ` <span>${esc(g.en)}</span>` : ''}</p><p>${plano(g.corto)}</p><p class="glo-pop__pie"><a href="${g.url}">${esc(T.sitio.glosario_ver)} →</a> <button type="button" popovertarget="glo-${id}" popovertargetaction="hide">${esc(T.sitio.glosario_cerrar)}</button></p></div>`;
  }).join('\n');
}

// ================================================================ piezas comunes
const marcaChica = marca();
const TEMA = `<div class="tema" role="group" aria-label="${esc(T.sitio.tema)}">${[['auto', T.sitio.tema_auto], ['light', T.sitio.tema_claro], ['dark', T.sitio.tema_oscuro]]
  .map(([t, l]) => `<button type="button" data-tema="${t}" aria-pressed="false">${esc(l)}</button>`).join('')}</div>`;
const barra = `<header class="barra"><a class="marca" href="/"><span class="marca__t">${marcaChica}</span><span class="marca__txt"><span class="marca__n">${esc(T.sitio.nombre)}</span><span class="marca__s">${esc(T.sitio.sello)}</span></span></a>${TEMA}</header>`;

function pie(inline) {
  return `<footer class="pie">
  <p>${inline(T.sitio.pie_fuentes)}</p>
  <p>${esc(T.sitio.pie_hecho)} <a href="https://ia.trueml.app">${esc(T.sitio.pie_ia)}</a> · <a href="https://trueml.app">TrueML</a> · <a href="https://github.com/erikpalacios587/ML_from_scratch/issues">${esc(T.sitio.pie_error)}</a></p>
  <p>${esc(T.sitio.pie_sinconexion)}</p>
  <p>${esc(T.sitio.pie_donar)} ${donar({ texto: T.sitio.donar })}</p>
</footer>`;
}

function pagina({ path, title, desc, contenido, datosPagina = '', app = false }) {
  return `<!doctype html>
<html lang="es" data-tm-herramienta="${esc(T.sitio.nombre)}" data-tm-inicio="/" data-tm-clave="${CLAVE}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>${esc(title)}</title>
<script>try { var t = localStorage.getItem('${CLAVE}-tema'); if (t === 'light' || t === 'dark') document.documentElement.setAttribute('data-theme', t); } catch (e) {}</script>
<meta name="description" content="${esc(desc)}">
<link rel="canonical" href="${URL_SITIO}${path}">
<meta property="og:type" content="website"><meta property="og:locale" content="es_MX"><meta property="og:site_name" content="${esc(T.sitio.nombre)} · TrueML">
<meta property="og:title" content="${esc(title)}"><meta property="og:description" content="${esc(desc)}"><meta property="og:url" content="${URL_SITIO}${path}">
<meta name="theme-color" content="#EDEFF7" media="(prefers-color-scheme: light)">
<meta name="theme-color" content="#0A0F22" media="(prefers-color-scheme: dark)">
<link rel="manifest" href="/manifest.webmanifest">
<link rel="icon" href="/icon.svg" type="image/svg+xml">
<link rel="stylesheet" href="/arma.css">
</head>
<body>
<a class="skip" href="#contenido">${esc(T.sitio.saltar)}</a>
${barra}
<main class="main" id="contenido" tabindex="-1">
${contenido}
</main>
${datosPagina}
<script src="/piezas.js" defer></script>
<script src="/tema.js" defer></script>
${app ? '<script src="/diagram.js" defer></script>\n<script type="module" src="/app.js"></script>' : ''}
</body>
</html>
`;
}

// ================================================================ las cifras de cada reto
const tPorGpu = (base, gpu) => estatico({ ...base, gpu }, datos).cifras.ttft_vacio_s;

function cifrasDe(reto) {
  const est = estatico(reto.estado, datos);
  const c = est.cifras;
  const sz = est.sizing;
  const hecho = (k) => { const h = despacho[reto.despacho[k]]; if (!h) fail(`${reto.id}: la ficha del despacho no tiene «${reto.despacho[k]}»`); return numeroDe(h); };
  for (const k of ['replicas', 'prompt', 'respuesta']) if (hecho(k) !== reto.estado[k]) fail(`${reto.id}: estado.${k} = ${reto.estado[k]} pero la ficha dice ${hecho(k)}`);
  const lam = c.llegadas_s;
  const filas = tabla(reto.tanda.filas.map((f) => ({ ...f, prefill: tPorGpu(reto.estado, f.gpu) })), lam, { n: reto.tanda.n, semilla: reto.tanda.semilla, escribe: reto.tanda.escribe_s });
  const g = datos.gpus.gpus.find((x) => x.id === reto.estado.gpu);
  const V = {
    prompt: int(reto.estado.prompt), respuesta: int(reto.estado.respuesta), replicas: String(reto.estado.replicas),
    gpu: g.nombre.replace(/^NVIDIA /, ''), modelo: despacho[reto.despacho.modelo].valor,
    ttft_vacio: `${fmt(c.ttft_vacio_s)} s`, tok_s_sola: fmt(c.tok_s_sola, 1),
    meta_ttft: String(hecho('meta_ttft')), meta_tok_s: String(hecho('meta_tok_s')),
    pesos: `${fmt(c.pesos_gb)} GB`, caben: String(c.caben_memoria), rapidas: String(c.rapidas), copias: String(c.copias),
    a_la_vez: fmt(c.a_la_vez, 1), llegadas: fmt(lam, 3), params: fmt(sz.A, 1), tflops: fmt(sz.F16, 0),
    n_llegadas: int(reto.tanda.n), semilla: String(reto.tanda.semilla),
    minutos: String(reto.metas.find((m) => m.id === 'reparto').cuando.minutos),
    max_pct: `${Math.round(reto.metas.find((m) => m.id === 'reparto').cuando.max_fila * 100)} %`,
  };
  const p = (i, r) => filas[i].p95[r];
  V.p95_3_azar = `${fmt(p(0, 'al azar'), 1)} s`; V.p95_4_azar = `${fmt(p(1, 'al azar'), 1)} s`; V.p95_3_fila = `${fmt(p(0, 'viendo la fila'))} s`;
  V.diferencia = `${fmt(p(0, 'al azar') - p(0, 'viendo la fila'), 1)} s`; V.cuarta = `${fmt(p(0, 'al azar') - p(1, 'al azar'), 1)} s`;
  return { est, V, filas, lam };
}

// ================================================================ el SVG del estado inicial
instalarDom();
new Function('window', leer('vendor', 'ronda', 'diagram.js'))(window);
const buscarSvg = (n) => (n.tagName === 'svg' ? n : (n.children || []).map(buscarSvg).find(Boolean));
function svgInicial(flujo, titulo, textosVista, replicas) {
  const fig = window.MSD.Diagram.render(flujo, { id: 'flujo', title: titulo });
  const svg = buscarSvg(fig);
  if (!svg) fail('diagram.js no devolvió un SVG');
  const cajas = Object.fromEntries(flujo.nodes.map((n) => [n.id, { x: n.x * 10, y: n.y * 10, w: n.w * 10, h: n.h * 10 }]));
  const vacio = Array.from({ length: replicas }, () => ({ fila: 0, lee: null, escriben: 0, tuya: null }));
  return svg.outerHTML.replace(/<\/svg>$/, `${capaReplicas(cajas, vacio, textosVista)}</svg>`);
}

// ================================================================ la página de un reto
function paginaReto(reto) {
  const t = T.retos[reto.id];
  if (!t) fail(`content/textos/es.json no tiene retos.${reto.id}`);
  const { est, V, filas, lam } = cifrasDe(reto);
  const usados = new Set();
  const { inline, marcar } = crearTexto(V, usados, `retos.${reto.id}`);
  const c = est.cifras;
  const flujo = json('content', 'flujos', `${reto.flujo}.json`);
  const vistaT = { sinFila: 'sin fila', sinEscribir: 'nadie escribe' };
  const svg = svgInicial(flujo, t.escenario.titulo, vistaT, reto.estado.replicas);
  const fuente = (k) => `<span class="fuente fuente--${k}">${esc(T.sitio[`fuente_${k}`])}</span>`;

  const apuesta = `<section class="tarjeta apuesta" id="apuesta" aria-labelledby="apuesta-t">
  <h2 id="apuesta-t">${esc(t.apuesta.titulo)}</h2>
  <p>${inline(t.apuesta.pregunta)}</p>
  <div class="opciones" role="group" aria-labelledby="apuesta-t">${reto.apuesta.opciones.map((o) => `<button type="button" class="opcion" data-apuesta="${o}" disabled>${inline(t.apuesta.opciones[o])}</button>`).join('')}</div>
  <p class="apuesta__msg" data-apuesta-msg aria-live="polite">${esc(t.apuesta.sin_js)}</p>
</section>`;

  const ctl = t.controles;
  const controles = `<section class="tarjeta controles" aria-labelledby="ctl-t">
  <h2 id="ctl-t">${esc(ctl.titulo)}</h2>
  <label class="campo"><span class="campo__l">${esc(ctl.conversaciones)} <output data-out="conversaciones">${reto.controles.conversaciones.valor}</output></span>
    <input type="range" data-control="conversaciones" min="${reto.controles.conversaciones.min}" max="${reto.controles.conversaciones.max}" step="1" value="${reto.controles.conversaciones.valor}" disabled>
    <small>${inline(ctl.conversaciones_ayuda)}</small></label>
  <fieldset class="campo"><legend class="campo__l">${esc(ctl.reparto)}</legend>
    <div class="seg">${reto.controles.reparto.opciones.map((o) => `<button type="button" data-reparto="${o}" aria-pressed="${o === reto.controles.reparto.valor}" disabled>${esc(o === 'azar' ? ctl.reparto_azar : ctl.reparto_ocupada)}</button>`).join('')}</div>
    <small>${inline(ctl.reparto_ayuda)}</small></fieldset>
  <div class="acciones"><button type="button" class="btn btn--primario" data-accion="preguntar" disabled>${esc(ctl.preguntar)}</button><button type="button" class="btn" data-accion="otra" title="${esc(ctl.otra_ayuda)}" disabled>${esc(ctl.otra)}</button></div>
  <fieldset class="campo"><legend class="campo__l">${esc(ctl.reloj)} <output data-out="reloj"></output></legend>
    <div class="seg seg--reloj">${reto.controles.reloj.map((v) => `<button type="button" data-reloj="${v}" aria-pressed="${v === reto.controles.reloj_valor}" disabled>${v === 0 ? esc(ctl.pausa) : `×${v}`}</button>`).join('')}</div></fieldset>
  <p class="sinjs">${esc(ctl.sin_js)}</p>
</section>`;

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
  <p class="frase" data-frase aria-live="polite">${inline(t.frases.inicio)}</p>
</section>`;

  const pantalla = `<section class="pantalla" aria-labelledby="pan-t">
  <div class="pantalla__barra"><span class="pantalla__luces" aria-hidden="true"><i></i><i></i><i></i></span><h2 id="pan-t">${esc(t.pantalla.titulo)}</h2><span class="pantalla__estado" data-pantalla-estado></span></div>
  <div class="pantalla__cuerpo">
    <p class="pantalla__tu"><b>Tú</b> ${esc(t.pantalla.pregunta)}</p>
    <p class="pantalla__resp" data-pantalla-resp aria-live="off">${esc(marcar(t.pantalla.sin_js))}</p>
  </div>
</section>`;

  const metas = `<section class="tarjeta metas" aria-labelledby="metas-t">
  <h2 id="metas-t">${esc(t.metas.titulo)} <span class="metas__n" data-metas-n>${esc(t.metas.lista.replace('{n}', '0').replace('{total}', String(reto.metas.length)))}</span></h2>
  <ol class="metas__lista">${reto.metas.map((m) => `<li data-meta="${m.id}"><span class="meta__ico" aria-hidden="true"></span><span><b>${esc(t.metas[m.id].titulo)}</b><br><span data-meta-texto>${inline(t.metas[m.id].como)}</span></span></li>`).join('')}</ol>
</section>`;

  const piezas = `<details class="tarjeta piezas"><summary>${esc(t.escenario.lista_titulo)}</summary><ul data-piezas aria-live="polite">${Array.from({ length: reto.estado.replicas }, (_, i) => `<li>${esc(t.escenario.replica_texto.replace('{n}', i + 1).replace('{fila}', '0').replace('{lee}', t.escenario.replica_no_lee).replace('{escriben}', '0'))}</li>`).join('')}</ul></details>`;

  const cu = t.cuentas;
  const filaC = (l, v, f, nota) => `<tr><th scope="row">${inline(l)}${nota ? `<small>${inline(nota)}</small>` : ''}</th><td>${v}<br>${fuente(f)}</td></tr>`;
  const cuentas = `<section class="seccion" id="cuentas" aria-labelledby="cu-t">
  <h2 id="cu-t">${esc(cu.titulo)}</h2>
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
  <p><a class="btn" href="${reto.enlaces.sizing}">${esc(cu.abrir)} →</a></p>
</section>`;

  const ta = t.tanda;
  const tandaHtml = `<section class="seccion" id="tanda" aria-labelledby="ta-t">
  <h2 id="ta-t">${esc(ta.titulo)}</h2>
  <p>${inline(ta.bajada)}</p>
  <div class="tabla"><table class="tabla--p95"><thead><tr><th scope="col">${esc(ta.servidor)}</th>${REPARTOS.map((r) => `<th scope="col">${esc(ta.repartos[r])}</th>`).join('')}</tr></thead><tbody>
  ${filas.map((f) => `<tr><th scope="row">${esc(f.etiqueta)}</th>${REPARTOS.map((r) => `<td class="${f.p95[r] <= numeroDe(despacho[reto.despacho.meta_ttft]) ? 'cumple' : 'no-cumple'}">${fmt(f.p95[r])} s</td>`).join('')}</tr>`).join('')}
  </tbody></table></div>
  <p class="nota">${fuente('simulacion')} ${inline(ta.nota)}</p>
  <p>${inline(ta.conclusion)}</p>
</section>`;

  const tr = t.transferencia;
  const transferencia = `<section class="tarjeta transferencia" id="transferencia" aria-labelledby="tr-t">
  <h2 id="tr-t">${esc(tr.titulo)}</h2>
  <p>${inline(tr.pregunta)}</p>
  <div class="opciones" role="group" aria-labelledby="tr-t">${Object.entries(tr.opciones).map(([k, o]) => `<button type="button" class="opcion" data-transfer="${k}" disabled>${inline(o)}</button>`).join('')}</div>
  <details class="transferencia__resp" data-transfer-resp><summary>${esc(tr.ver)}</summary><p><b>${inline(tr.opciones[tr.correcta])}.</b> ${inline(tr.explica)}</p></details>
</section>`;

  const sg = t.sigue;
  const sigue = `<section class="seccion" aria-labelledby="sg-t"><h2 id="sg-t">${esc(sg.titulo)}</h2><ul class="sigue">
  <li><a href="${reto.enlaces.leccion}">${inline(sg.leccion)}</a></li>
  <li><a href="${reto.enlaces.dojo}">${inline(sg.dojo)}</a></li>
  <li><a href="${reto.enlaces.sensei}">${inline(sg.sensei)}</a></li></ul></section>`;

  const contenido = `<article class="reto">
<header class="reto__cab">
  <p class="eyebrow"><a href="/">${esc(T.sitio.volver_retos)}</a> · ${esc(t.eyebrow)}</p>
  <h1>${esc(t.titulo)}</h1>
  <p class="bajada">${inline(t.resumen)}</p>
  ${t.intro.map((p) => `<p>${inline(p)}</p>`).join('\n  ')}
  <p class="objetivo"><b>${esc(t.objetivo_titulo)}:</b> ${inline(t.objetivo)}</p>
</header>
${apuesta}
<div class="banco">
  <div class="banco__principal">
    <figure class="flujo" data-flujo><figcaption><b>${esc(t.escenario.titulo)}</b> · <span data-reparto-texto>${esc(reto.controles.reparto.valor === 'azar' ? t.escenario.balanceador_azar : t.escenario.balanceador_ocupada)}</span></figcaption>
      <div class="flujo__svg" data-flujo-svg>${svg}</div>
      <p class="flujo__pie">${inline(t.escenario.pie)}</p></figure>
    ${pantalla}
  </div>
  <div class="banco__lado">
    ${controles}
    ${lecturas}
    ${metas}
  </div>
</div>
${piezas}
${cuentas}
${tandaHtml}
${transferencia}
${sigue}
</article>
${pie(inline)}
${globos(usados)}`;

  // lo que necesita app.js: los coeficientes del paso, las cifras, los textos vivos (con los marcadores fijos ya puestos)
  const vivo = crearTexto(V, usados, `retos.${reto.id} (en vivo)`, false).inline;
  const vivos = (o) => JSON.parse(JSON.stringify(o), (k, v) => (typeof v === 'string' ? vivo(v) : v));
  const respuesta = t.pantalla.respuesta.match(/\s*[\p{L}\p{N}]{1,6}|\s*[^\p{L}\p{N}\s]/gu);
  const payload = {
    reto: { id: reto.id, estado: reto.estado, motor: reto.motor, controles: reto.controles, apuesta: reto.apuesta, metas: reto.metas, lento_tok_s: reto.lento_tok_s, transferencia: t.transferencia.correcta },
    coef: est.coef, ttftVacio: c.ttft_vacio_s, meta: { ttft: Number(V.meta_ttft), tokS: Number(V.meta_tok_s) }, flujo, cajas: Object.fromEntries(flujo.nodes.map((n) => [n.id, { x: n.x * 10, y: n.y * 10, w: n.w * 10, h: n.h * 10 }])),
    textos: vivos({ apuesta: t.apuesta, escenario: t.escenario, pantalla: { ...t.pantalla, respuesta: undefined, sin_js: undefined }, telemetria: t.telemetria, frases: t.frases, metas: t.metas, controles: { reparto_azar: ctl.reparto_azar, reparto_ocupada: ctl.reparto_ocupada } }),
    vista: vistaT,
    respuesta,
  };
  if (respuesta.length < reto.estado.respuesta) avisos.push(`${reto.id}: la respuesta de la pantalla tiene ${respuesta.length} tokens para ${reto.estado.respuesta}; se repite al final`);
  return {
    html: pagina({ path: `/retos/${reto.id}/`, title: `${t.titulo} · ${T.sitio.nombre}`, desc: marcar(t.resumen).replace(/\[\[[^|\]]+\|([^\]]+)\]\]/g, '$1'), contenido, app: true,
      datosPagina: `<script type="application/json" id="datos-reto">${JSON.stringify(payload).replace(/</g, '\\u003c')}</script>` }),
    V,
  };
}
const avisos = [];

// ================================================================ la portada
function portada(vReto) {
  const usados = new Set();
  const P = T.portada;
  const { inline } = crearTexto(vReto, usados, 'portada');
  const tarjetas = retos.map((r) => { const t = T.retos[r.id]; return `<li class="reto-t"><a href="/retos/${r.id}/"><span class="reto-t__n">${String(r.num).padStart(2, '0')}</span><span class="reto-t__c"><b>${esc(t.titulo)}</b><span>${inline(t.resumen).replace(/<button[^>]*>([^<]*)<\/button>/g, '$1')}</span></span><span class="chip chip--gratis">${esc(P.gratis)}</span></a></li>`; }).join('')
    + P.siguientes.map((s, k) => `<li class="reto-t is-pronto"><span class="reto-t__n">${String(retos.length + k + 1).padStart(2, '0')}</span><span class="reto-t__c"><b>${esc(s.titulo)}</b><span>${inline(s.resumen)}</span></span><span class="chip">${esc(P.proximamente)}</span></li>`).join('');
  const contenido = `<section class="hero">
  <div class="hero__txt"><p class="eyebrow">TrueML</p><h1>${esc(P.titulo)}</h1><p class="bajada">${inline(P.bajada)}</p>
  <p><a class="btn btn--primario" href="/retos/${retos[0].id}/">${esc(P.entrar)}: ${esc(T.retos[retos[0].id].titulo)} →</a></p></div>
  <div class="hero__t" aria-hidden="true">${marca({ maxAltura: '260px', clave: 'p' })}</div>
</section>
<section class="seccion" aria-labelledby="retos-t"><h2 id="retos-t">${esc(P.retos_titulo)}</h2><ol class="retos">${tarjetas}</ol></section>
<section class="seccion" aria-labelledby="como-t"><h2 id="como-t">${esc(P.como_titulo)}</h2><ol class="como">${P.como.map((x) => `<li>${inline(x)}</li>`).join('')}</ol></section>
<section class="seccion" aria-labelledby="hon-t"><h2 id="hon-t">${esc(P.honesto_titulo)}</h2><p>${inline(P.honesto)}</p></section>
${pie(inline)}
${globos(usados)}`;
  return pagina({ path: '/', title: `${T.sitio.nombre} · TrueML`, desc: T.sitio.descripcion, contenido });
}

// ================================================================ escribir dist/
rmSync(OUT, { recursive: true, force: true });
mkdirSync(OUT, { recursive: true });
const pages = {};
let vPrimero = null;
for (const r of retos) { const { html, V } = paginaReto(r); pages[`/retos/${r.id}/`] = html; vPrimero ??= V; }
pages['/'] = portada(vPrimero);
if (errores.length) fail('\n  ' + [...new Set(errores)].join('\n  '));
for (const [path, html] of Object.entries(pages)) { mkdirSync(join(OUT, path), { recursive: true }); writeFileSync(join(OUT, path, 'index.html'), html); console.log(`[build] ${path}`); }

const CSS = [['vendor', 'trueml', 'tokens.css'], ['vendor', 'trueml', 'piezas.css'], ['vendor', 'ronda', 'components.css'], ['site', 'arma.css']].map((p) => leer(...p)).join('\n');
writeFileSync(join(OUT, 'arma.css'), CSS);
for (const f of ['app.js', 'tema.js', 'manifest.webmanifest']) copyFileSync(join(ROOT, 'site', f), join(OUT, f));
copyFileSync(join(ROOT, 'vendor', 'ronda', 'diagram.js'), join(OUT, 'diagram.js'));
copyFileSync(join(ROOT, 'vendor', 'trueml', 'piezas.js'), join(OUT, 'piezas.js'));
mkdirSync(join(OUT, 'motor'), { recursive: true });
const MOTOR = readdirSync(join(ROOT, 'motor')).filter((f) => f.endsWith('.mjs'));
for (const f of MOTOR) copyFileSync(join(ROOT, 'motor', f), join(OUT, 'motor', f));
mkdirSync(join(OUT, 'vendor', 'ia-privada'), { recursive: true });
copyFileSync(join(ROOT, 'vendor', 'ia-privada', 'evaluar.mjs'), join(OUT, 'vendor', 'ia-privada', 'evaluar.mjs'));
// el ícono: la T de TrueML sobre azul marino
// (como el de IA Privada: la T anidada con su caja; sin el width="100%" ni el style de la marca, que no valen en un ícono)
const tIcono = marca({ clave: 'i' }).replace(/ width="100%"/, '').replace(/ style="[^"]*"/, '').replace(/ role="img" aria-label="TrueML"/, '').replace(/^<svg/, '<svg x="124.9" y="61.4" width="262.2" height="409.6"');
writeFileSync(join(OUT, 'icon.svg'), `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 512 512"><title>TrueML · Arma tu servidor</title><rect width="512" height="512" rx="112" fill="#0E1530"/>${tIcono}</svg>\n`);

const urls = Object.keys(pages);
const core = [...urls, '/arma.css', '/app.js', '/tema.js', '/piezas.js', '/diagram.js', '/icon.svg', '/manifest.webmanifest', ...MOTOR.map((f) => `/motor/${f}`), '/vendor/ia-privada/evaluar.mjs'];
const hash = createHash('sha256');
for (const p of urls.sort()) hash.update(p).update(pages[p]);
hash.update(CSS).update(leer('site', 'app.js')).update(leer('site', 'tema.js')).update(leer('vendor', 'ronda', 'diagram.js'));
for (const f of MOTOR) hash.update(leer('motor', f));
const BUILD = hash.digest('hex').slice(0, 12);
writeFileSync(join(OUT, 'sw.js'), leer('site', 'sw.js').replace("'__BUILD__';", `'${BUILD}';`).replace('= __PAGES__;', `= ${JSON.stringify(core)};`));
writeFileSync(join(OUT, 'robots.txt'), `User-agent: *\nAllow: /\nSitemap: ${URL_SITIO}/sitemap.xml\n`);
writeFileSync(join(OUT, 'sitemap.xml'), `<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n${urls.map((p) => `  <url><loc>${URL_SITIO}${p}</loc></url>`).join('\n')}\n</urlset>\n`);
if (avisos.length) console.log(`[build] avisos:\n  ${avisos.join('\n  ')}`);
console.log(`[build] listo: ${urls.length} páginas · ${retos.length} reto(s) · BUILD ${BUILD}`);
