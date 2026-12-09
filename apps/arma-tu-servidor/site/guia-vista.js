// «¿Qué servidor necesito?», la guía (fase 7) como HTML, a partir de lo que devuelven motor/dimensionar.mjs (x) y
// motor/guia.mjs (g). Sin DOM: la usan tools/build.mjs (la guía de las respuestas típicas, para verla sin JavaScript) y
// site/guia.js (con las respuestas de la URL). Ningún número sale de aquí: todos vienen de x, de g o de T.
//
//   vistaGuia(x, g, T, tx, { pre, build, enlace, volver, hoy, tuyas }) → { html, titulo }
import * as CV from './calculadora-vista.js';
// (como espacio de nombres: quien volvió con el service worker de antes trae una calculadora-vista.js vieja en caché, sin
// prefijo(); así la guía igual se pinta y solo los enlaces de las fuentes pierden el /en/ hasta que el service worker se
// actualiza, en vez de que el módulo entero no cargue)
const { esc, llenar, num, nombreConfig, nombreGpu, fuenteHtml } = CV;

const usd = (x) => (x === null || x === undefined ? '—' : `US$${num(x, x < 10 ? 2 : 0)}`);
// un número de una prueba: entero sin decimales; si no, los de num()
const f = (v) => (typeof v === 'number' ? num(v, Number.isInteger(v) ? 0 : null) : v);
const minus = (s) => s.charAt(0).toLowerCase() + s.slice(1);
const chip = (cls, t) => `<span class="fuente fuente--${cls}">${t}</span>`;
const a = (u, t) => `<a href="${esc(u)}"${/^https?:/.test(u) ? ' rel="noopener"' : ''}>${t}</a>`;

// la fuente de una respuesta: «tuya» si la cambiaste; si no, la del valor típico (como en la memoria de cálculo)
function fuenteRespuesta(T, tx, x, id, tuyas) {
  if (tuyas.includes(id)) return fuenteHtml(T, tx, { tipo: 'tuya' });
  const R = x.respuestas || {};
  const sobre = ((T.sobre || {})[R.tarea] || {})[id];
  // («Corre tu modelo»: sus preguntas, con su típico y su fuente)
  const q = sobre || [...(R.tarea === 'modelo' ? (T.tu_modelo || {}).preguntas || [] : []), ...T.comunes, ...(T.tareas[R.tarea] || [])].find((qq) => qq.id === id);
  return q && q.fuente ? fuenteHtml(T, tx, q.fuente) : '';
}
// de qué respuesta sale el umbral de cada prueba
const DE_RESPUESTA = {
  ttft_p95: ['ttft_meta'], ttft_p95_jornada: ['ttft_meta'], ttft_p95_dias: ['ttft_meta'], api_ttft: ['ttft_meta'], api_ttft_jornada: ['ttft_meta'],
  tok_s_n: ['vel_meta'], tumbar_una: ['ttft_meta'], ventana: ['ventana_h'], ventana_caida: ['ventana_h'], prefill_jetson: ['ttft_meta'],
  v_sin_perder: ['camaras', 'fps'], v_latencia: ['latencia_ms'], v_red: ['red_mbps'], v_disco: ['dias'],
  a_noche: ['ventana_h'], a_caida: ['ventana_h'], l_horas: ['plazo_h'],
  // «Corre tu modelo»
  m_caben: ['a_la_vez', 'contexto'], m_tok_s: ['vel_meta'], m_tok_s_banda: ['vel_meta'], m_ttft: ['ttft_meta'], m_ttft_sin_cache: ['ttft_meta'],
};
// las pruebas que usan el plan de la prueba de carga del despacho (cuántas peticiones, repeticiones, calentamiento)
const DE_PLAN = ['ttft_p95', 'ttft_p95_jornada', 'ttft_p95_dias', 'api_ttft', 'api_ttft_jornada', 'tok_s_n', 'm_tok_s', 'm_tok_s_banda'];
// el nombre de tu modelo («Corre tu modelo»): el del catálogo o el que escribiste (texto, siempre escapado)
const nombreModelo = (x, tx) => { const M = x.modelo || {}; return M.propio ? (M.nombre ? esc(M.nombre) : tx.tu_modelo.sin_nombre) : esc(M.nombre || ''); };
const formatoModelo = (x, tx) => { const w = (x.modelo || {}).pesos || {}; return llenar(w.publicado ? tx.tu_modelo.formato_pub : tx.tu_modelo.formato_est, { b: w.bits, id: String(w.id || '').toUpperCase() }); };

export function vistaGuia(x, g, T, tx, { pre = '', build = '', enlace = '', volver = '', volverT = '', hoy = '', tuyas = [] } = {}) {
  if (typeof CV.prefijo === 'function') CV.prefijo(pre);
  const G = tx.guia, k = x.carga || {}, m = x.mejor, e = x.elegido;
  const api = x.principal === 'api', renta = x.principal === 'renta';
  const out = [];

  // ---------------------------------------------------------------- para qué resultado es
  const titEsc = api ? tx.escalones.api.t : renta ? tx.escalones.renta.t : e ? tx.escalones[e].t : tx.r.ninguno_t;
  const conf = m && e ? nombreConfig(T, tx, e, m) : '';
  const alt = (api || renta) && e ? `<p class="res__alt">${llenar(api ? tx.r.alternativa : tx.r.alternativa_compra, { esc: { html: minus(tx.escalones[e].t) }, conf: { html: conf } })}</p>` : '';
  out.push(`<section class="seccion res guia-res" aria-labelledby="g-res-t"><p class="eyebrow">${G.res_eyebrow}</p>
<h2 class="res__t" id="g-res-t">${titEsc}</h2>${!api && !renta && conf ? `<p class="res__conf">${conf}</p>` : ''}${alt}
<p class="res__linea">${k.tarea === 'modelo' && x.modelo ? llenar(G.res_d_modelo, { modelo: { html: `<b>${nombreModelo(x, tx)}</b>` }, formato: { html: formatoModelo(x, tx) } }) : llenar(G.res_d, { tarea: { html: tx.tareas[k.tarea] ? tx.tareas[k.tarea].t : esc(k.tarea || '') } })}</p>
${volver ? `<p class="guia-volver"><a class="btn" href="${esc(volver)}">← ${volverT || G.volver}</a></p>` : ''}
</section>`);

  // ---------------------------------------------------------------- 1. las partes de referencia
  const P = g.partes, filas = P.filas.map((p) => parte(T, tx, x, p)).join('');
  // el servidor del integrador es otra cotización: su total y la suma de las partes no tienen por qué cuadrar (se dice)
  const altP = P.filas.some((f) => f.id === 'chasis') && P.filas.find((f) => f.alternativa && f.total !== null);
  const partesD = !e ? G.partes_ninguno : api ? G.partes_api : renta ? G.partes_renta : G.partes_d;
  out.push(`<section class="seccion" aria-labelledby="g-partes-t"><h2 id="g-partes-t"><span class="paso-num">1</span> ${G.partes_t}</h2><p>${partesD}</p>
${P.filas.length ? `<div class="tabla"><table class="tabla--partes"><thead><tr><th scope="col">${G.th_pieza}</th><th scope="col">${G.th_cuantas}</th><th scope="col">${G.th_precio}</th><th scope="col">${G.th_total}</th><th scope="col">${G.th_fuente}</th></tr></thead><tbody>${filas}</tbody>${P.total !== null ? `<tfoot><tr><th scope="row" colspan="3">${G.total}</th><td data-l="${esc(G.th_total)}"><b>${usd(P.total)}</b></td><td class="tabla__txt">${G.total_d}</td></tr></tfoot>` : ''}</table></div>` : ''}
${altP && P.total !== null && Math.round(altP.total) !== Math.round(P.total) ? `<p class="nota" data-dos-cotizaciones>${llenar(G.dos_cotizaciones, { partes: usd(P.total), armado: usd(altP.total), dif: usd(Math.abs(P.total - altP.total)) })}</p>` : ''}
${P.sin_publico ? `<p class="nota">${G.partes_sin_publico}</p>` : ''}
${P.sim ? `<p class="nota">${llenar(G.partes_sim, { sim: { html: a(`${pre}/simuladores/${P.sim}/#lista-completa`, tx.sims[P.sim] || esc(P.sim)) } })}</p>` : ''}
${renta && x.costo && x.costo.renta_min ? `<p>${llenar(tx.r.renta_conf, { conf: { html: nombreConfig(T, tx, x.costo.renta_min.escalon, x.costo.renta_min) }, h: num(x.costo.renta_min.horas, 1), v: usd(x.costo.renta_min.costo) })}</p>` : ''}
</section>`);

  // ---------------------------------------------------------------- 2. el índice de lo verificado
  const I = g.indice;
  const arm = I.armado.map((it) => `<li>${a(`${pre}/simuladores/${it.sim}/#${it.ancla}`, `<b>${tx.sims[it.sim] || esc(it.sim)}</b> · ${G.a[it.id] || esc(it.id)}`)}</li>`).join('');
  const dojo = I.dojo.map((d) => `<li>${a(d.url, `<b>${G.dojo[d.id] || esc(d.id)}</b>`)}${G.dojo_d[d.id] ? ` · ${G.dojo_d[d.id]}` : ''}</li>`).join('');
  // (las recetas oficiales de tu modelo, de «Corre tu modelo»: «La receta oficial de vLLM para tu modelo»)
  const docNombre = (d) => (d.receta ? llenar(G.docs_receta, { motor: (tx.tu_modelo.motores || {})[d.receta] || esc(d.receta) }) : G.docs[d.id] || esc(d.id));
  const docs = I.docs.map((d) => `<li>${a(d.fuente, `<b>${docNombre(d)}</b>`)} <span class="guia-vigente">${llenar(G.vigente, { fecha: d.consultado })}</span></li>`).join('');
  out.push(`<section class="seccion" aria-labelledby="g-ind-t"><h2 id="g-ind-t"><span class="paso-num">2</span> ${G.indice_t}</h2><p>${G.indice_d}</p>
${arm ? `<h3>${G.armado_t}</h3><p>${G.armado_d}</p><ul class="guia-lista">${arm}</ul>` : `<h3>${G.armado_t}</h3><p>${G.armado_sin}</p>`}
${dojo ? `<h3>${G.dojo_t}</h3><p>${G.dojo_intro}</p><ul class="guia-lista">${dojo}</ul>` : ''}
${docs ? `<h3>${G.docs_t}</h3><p>${G.docs_intro}</p><ul class="guia-lista">${docs}</ul>` : ''}
</section>`);

  // ---------------------------------------------------------------- 3. las pruebas de aceptación
  const pr = g.pruebas.map((p, i) => prueba(T, tx, x, g, p, i + 1, tuyas, pre)).join('');
  const planF = fuenteHtml(T, tx, T.guia.prueba_fuentes.n);
  out.push(`<section class="seccion guia-pruebas" aria-labelledby="g-pr-t"><h2 id="g-pr-t"><span class="paso-num">3</span> ${G.pruebas_t}</h2><p>${G.pruebas_d}</p>
${g.pruebas.some((p) => DE_PLAN.includes(p.id)) ? `<p class="nota">${G.plan_d} ${planF}</p>` : ''}
${pr ? `<ol class="guia-pr">${pr}</ol>` : `<p>${G.sin_pruebas}</p>`}
</section>`);

  // ---------------------------------------------------------------- el pie: la fecha de los datos, el BUILD y el enlace
  out.push(`<section class="seccion memoria" aria-labelledby="g-mem-t"><h2 id="g-mem-t">${G.pie_t}</h2>
<p class="memoria__pie">${llenar(G.pie, { fecha: T.revisado, guia: g.revisado, build: build || '—', hoy: hoy || '—' })}</p>
${enlace ? `<p class="memoria__enlace">${G.enlace} <a href="${esc(enlace)}" class="enlace-largo">${esc(enlace)}</a></p>` : ''}
<p class="nota">${G.pie_nota}</p>
</section>`);

  const titulo = llenar(G.doc_titulo, { esc: titEsc.replace(/<[^>]+>/g, ''), fecha: hoy || T.revisado });
  return { html: out.join('\n'), titulo };
}

// una fila de la lista de partes: qué es, cuántas, el precio con su fecha (o «sin precio en la app»)
function parte(T, tx, x, p) {
  const G = tx.guia, m = x.mejor || {};
  const nombre = (() => {
    if (p.id === 'gpu' || p.id === 'gpu_implicita') return llenar(G.p[p.id], { gpu: { html: nombreGpu(T, tx, p.tarjeta || p.gpu) } });
    if (p.id === 'jetson' || p.id === 'caja' || p.id === 'tu_compu') return llenar(G.p[p.id], { equipo: { html: tx.equipos[p.equipo] || esc(p.equipo || '') } });
    if (p.id === 'servidor' || p.id === 'rack') return llenar(G.p[p.id], { equipo: { html: (tx.tu_modelo.equipos || {})[p.equipo] || esc(p.equipo || '') } });
    if (p.id === 'integrador' || p.id === 'nodos') return llenar(G.p[p.id], { nombre: esc(p.nombre).replace(/ con /g, ` ${G.con} `) });
    if (p.id === 'disco') return llenar(G.p.disco, { tb: num(p.tb, 1), dias: num(p.dias, 0) });
    if (p.id === 'resto_fila') return llenar(G.p.resto_fila, { g: num(p.gabinetes || 1, 0) });
    return G.p[p.id] || esc(p.id);
  })();
  const d = G.p_d[p.id] ? `<small>${G.p_d[p.id]}${p.supuesto ? ` ${G.p_supuesto}` : ''}</small>` : '';
  const precio = p.usd !== null && p.usd !== undefined ? usd(p.usd) : p.id === 'tu_compu' ? G.ya_la_tienes : p.sin_publico ? G.sin_precio_publico : G.sin_precio;
  const total = p.total !== null && p.total !== undefined ? usd(p.total) : '—';
  // (un equipo sin precio público: su ficha, con la fecha en que se revisó)
  const fuente = p.fuente && p.fuente.url ? `${chip('medido', G.precio_chip)} ${a(p.fuente.url, llenar(G.precio_fecha, { fecha: p.fuente.fecha || '—' }))}` : p.hecho && p.hecho.url ? `${a(p.hecho.url, G.ficha_equipo)} <span class="guia-vigente">${llenar(G.vigente, { fecha: p.hecho.fecha || '—' })}</span>` : '';
  // (data-l: el nombre de la columna, para la tabla apilada de un celular)
  return `<tr${p.alternativa ? ' class="is-alt"' : ''}><th scope="row">${nombre}${d}</th><td data-l="${esc(G.th_cuantas)}">${num(p.n || 1, 0)}</td><td data-l="${esc(G.th_precio)}">${precio}</td><td${p.alternativa ? '' : ` data-l="${esc(G.th_total)}"`}>${p.alternativa ? `<small>${G.alternativa}</small> ${total}` : total}</td><td class="tabla__txt">${fuente}</td></tr>`;
}

// una prueba de aceptación: el umbral con tus números, cómo medirla, lo que espera la calculadora y dónde anotar
function prueba(T, tx, x, g, p, i, tuyas, pre) {
  const G = tx.guia, t = G.t[p.id] || { t: esc(p.id), u: '', c: '' };
  const V = Object.fromEntries(Object.entries(p.vars).map(([kk, v]) => [kk, f(v)]));
  // un umbral con variante (el UPS no alcanza, la torre en su circuito dedicado, la API a tasas bajas…)
  const u = (p.id === 'ups' && !p.vars.cabe && t.u_no) || (p.id === 'luz_torre' && p.vars.dedicado && t.u_ded) || t.u;
  const deR = (DE_RESPUESTA[p.id] || []).map((id) => fuenteRespuesta(T, tx, x, id, tuyas)).filter(Boolean);
  const umbral = u ? `<p class="guia-pr__u"><b>${G.umbral}</b> ${llenar(u, V)}${deR.length ? ` <span class="guia-pr__f">${[...new Set(deR)].join(' ')}</span>` : ''}</p>` : '';
  const como = t.c ? `<p class="guia-pr__c"><b>${G.como}</b> ${llenar(t.c, V)}</p>` : '';
  // lo que espera la calculadora, con la fuente de su cuenta
  let espera = '';
  if (p.esperado && t.e) {
    const q = p.esperado.cuenta ? (x.cuentas || []).find((c) => c.id === p.esperado.cuenta) : null;
    const veredicto = p.pasa === true ? `<span class="chip chip--gratis">${G.cuenta_pasa}</span>` : p.pasa === false ? `<span class="chip chip--no">${G.cuenta_no}</span>` : '';
    espera = `<p class="guia-pr__e"><b>${G.espera}</b> ${llenar(p.vars.pl === null && t.e_sin_pl ? t.e_sin_pl : t.e, { ...V, v: f(p.esperado.valor) })} ${veredicto}${q ? ` <span class="guia-pr__f">${fuenteHtml(T, tx, q.fuente)}</span>` : ''}</p>`;
  } else if (p.pasa === true || p.pasa === false) {
    espera = `<p class="guia-pr__e">${p.pasa ? `<span class="chip chip--gratis">${G.cuenta_pasa}</span>` : `<span class="chip chip--no">${G.cuenta_no}</span>`}</p>`;
  }
  if (p.pasa === false && t.no) espera += `<p class="guia-pr__no">${llenar(t.no, V)}</p>`;
  // con qué: la documentación (vigente al…), una estación del Dojo o un simulador de la app
  const con = (p.con || []).map((c) => {
    if (c.startsWith('d:')) { const d = T.guia.dojo.find((z) => z.id === c.slice(2)); return d ? a(d.url, `${G.dojo_chip} ${G.dojo[d.id]}`) : ''; }
    if (c.startsWith('s:')) { const s = c.slice(2); return a(`${pre}/simuladores/${s}/`, `${G.sim_chip} ${tx.sims[s] || esc(s)}`); }
    const d = T.guia.docs.find((z) => z.id === c);
    return d ? `${a(d.fuente, G.docs[d.id] || esc(d.id))} <span class="guia-vigente">${llenar(G.vigente, { fecha: d.consultado })}</span>` : '';
  }).filter(Boolean);
  return `<li class="guia-pr__i" data-prueba="${esc(p.id)}"><h3 class="guia-pr__t"><span class="guia-pr__n">${i}</span> ${llenar(t.t, V)}</h3>
${umbral}${como}${espera}
${con.length ? `<p class="guia-pr__con"><b>${G.con_t}</b> ${con.join(' · ')}</p>` : ''}
<p class="guia-pr__anota">${G.medido} <span class="guia-pr__raya" aria-hidden="true"></span> <span class="guia-pr__caja" aria-hidden="true"></span> ${G.pasa} <span class="guia-pr__caja" aria-hidden="true"></span> ${G.no_pasa}</p>
</li>`;
}
