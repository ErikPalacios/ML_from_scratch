// «¿Qué servidor necesito?»: el resultado y la memoria de cálculo como HTML, a partir de lo que devuelve
// motor/dimensionar.mjs. Sin DOM: lo usan tools/build.mjs (el resultado de las respuestas típicas, para que la página
// se vea completa sin JavaScript) y site/calculadora.js (cada vez que cambia una respuesta).
//
//   vista(x, T, tx, { lang, build, enlace, hoy }) → { html, titulo }
//     x   lo que devuelve dimensionar(T, respuestas)
//     T   las tablas horneadas (dist/calculadora/tablas.json)
//     tx  los textos de la calculadora en el idioma de la página, ya en HTML (el build pasó el Markdown y el glosario);
//         los {marcadores} los llena llenar() con valores escapados
//
// Ningún número sale de aquí: todos vienen de x (el motor) o de T (los datos con fuente).

const ESC = { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' };
export const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ESC[c]);
// {k} → valor (escapado si no viene ya marcado como HTML con { html: '…' })
export function llenar(s, vars = {}) {
  return String(s ?? '').replace(/\{([a-z0-9_]+)\}/g, (m, k) => (k in vars ? (vars[k] && typeof vars[k] === 'object' && 'html' in vars[k] ? vars[k].html : esc(vars[k])) : m));
}
// los números: separador de miles y decimales como en México y en EE. UU. (1,234.5)
export function num(x, d = null) {
  if (x === null || x === undefined || Number.isNaN(x)) return '—';
  if (!Number.isFinite(x)) return '∞';
  const a = Math.abs(x);
  const dd = d !== null ? d : a >= 100 ? 0 : a >= 10 ? 1 : a >= 1 ? 2 : a === 0 ? 0 : 3;
  return x.toLocaleString('en-US', { minimumFractionDigits: dd, maximumFractionDigits: dd });
}
const pct = (x) => `${num(x * 100, Math.abs(x) < 0.1 ? 1 : 0)} %`;
const usd = (x) => (x === null || x === undefined ? '—' : `US$${num(x, x < 10 ? 2 : 0)}`);

const IA = 'https://ia.trueml.app';
let PRE = '';   // «/en» en las páginas en inglés: los enlaces a los simuladores llevan su idioma
// la fecha de hoy en la hora de quien imprime (AAAA-MM-DD), no en UTC: con toISOString, de noche en México ya era mañana
export function hoyLocal(d = new Date()) { const dos = (n) => String(n).padStart(2, '0'); return `${d.getFullYear()}-${dos(d.getMonth() + 1)}-${dos(d.getDate())}`; }
export function prefijo(p) { PRE = p || ''; }   // (la guía, site/guia-vista.js, pinta con las mismas fuentes)
// las calculadoras de IA Privada: su página
export const CALC_URL = {
  sizing: `${IA}/herramientas/sizing/`, velocidad: `${IA}/herramientas/velocidad/`, tco: `${IA}/herramientas/tco/`,
  'agentes-costo': `${IA}/agentes/`, 'rag-privado-indice': `${IA}/rag-privado/`, 'rag-privado-ingesta': `${IA}/rag-privado/`,
  'elegir-modelo-razonamiento': `${IA}/elegir-modelo/`, 'varias-gpus-comunicacion': `${IA}/varias-gpus/`,
};
const SPECS_ARMA = new Set(['kv-capas', 'sizing-modelo', 'moe-leido', 'tiempo-fijo', 'pp', 'ep']);
// el simulador de cada escalón (y los que se suman según el requisito)
export const SIMULADOR = {
  jetson: ['jetson'], compu: ['tu-compu'], unificada: ['memoria-unificada'], workstation: ['workstation', 'la-torre'],
  '4u': ['servidor-despacho'], escala: ['la-escala', 'dgx-por-dentro'], racks: ['fila-de-racks'],
};
const GRUPOS = [
  ['carga', ['usos_dia', 'agente_entrada', 'agente_prompt', 'razona', 'm_llegadas_b', 'm_sin_cache', 'llegadas', 'rag_extra', 'v_reescala', 'v_decod', 'v_teselas', 'v_inferencias']],
  ['imagen', ['vlm_px', 'vlm_tokens', 'vlm_prompt', 'vlm_vit']],
  ['audio', ['a_pico', 'a_rtfx_cpu', 'a_rtfx_cpu_lote', 'a_rtfx', 'a_rtfx_alta', 'a_diar', 'a_memoria', 'a_noche', 'a_caida']],
  ['lora', ['l_tokens', 'l_flops', 'l_pesos', 'l_entrenables', 'l_adam', 'l_act', 'l_mem', 'l_horas']],
  ['equipo', ['x_embed', 'x_whisper', 'x_detector', 'mem_gpu', 'vlm_ventana', 'pesos', 'm_pesos', 'kv_token', 'kv_conv', 'm_kv_*', 'm_kv', 'caben', 'fpre', 'tp_enlace', 'tp_prefill', 'vlm_t_vit', 'prefill', 'tp_decode', 'velocidad', 'm_tau', 'm_t_fijo', 'm_leido', 'm_cable', 'm_banda', 'a_la_vez', 'tp_blat', 'vlm_rho', 'vlm_blat', 'lugares', 'cola', 'ttft', 'ttft_caida', 'una_a_la_vez', 'espera', 'por_hora', 'noche', 'v_dec_cap', 'v_piso', 'v_ds', 'v_ds_cruce', 'v_tracker', 'v_t_dec', 'v_t_lote', 'v_t_inf', 'v_latencia', 'luz', 'empate']],
  ['red', ['v_bitrate', 'v_red', 'v_disco']],
  ['rag', ['rag_chunks', 'rag_indice', 'rag_parseo']],
  ['costo', ['api_mes', 'a_api_mes', 'renta_mes', 'renta_corrida', 'propio_mes', 'm_propio_millon', 'piloto']],
];

export function nombreGpu(T, tx, id) {
  if (tx.equipos[id]) return tx.equipos[id];
  const g = T.gpus.gpus.find((x) => x.id === id);
  return g ? esc(g.nombre.replace(/^NVIDIA /, '')) : esc(id);
}
// el nombre de una configuración: «2 × RTX PRO 6000 Blackwell Server Edition», «Jetson Orin Nano Super», «4 × HGX B200»
export function nombreConfig(T, tx, esc_, c) {
  if (!c) return '—';
  if (c.grande) return nombreGrande(tx, c);
  if (esc_ === 'racks') return llenar(tx.r.racks_config, { n: c.nodos, g: c.gabinetes });
  if (c.equipo) return tx.equipos[c.equipo] || esc(c.equipo);
  const base = llenar(tx.r.n_por, { n: c.gpus, gpu: { html: nombreGpu(T, tx, c.gpu) } });
  return c.n > 1 ? `${base} ${llenar(tx.r.tp, { n: c.n })}` : base;
}

// «Corre tu modelo»: un DGX B200 o B300, varias copias, una copia repartida en varios servidores, o un rack NVL72
export function nombreGrande(tx, c) {
  const t = tx.tu_modelo || {}, E = t.equipos || {};
  const eq = E[c.equipo] || esc(c.equipo);
  if (/nvl72/.test(c.equipo)) return llenar(t.config_rack, { eq: { html: eq }, n: c.gpus });
  if ((c.servidores || 1) > 1) { const n = Math.round(c.nodos / c.servidores); return llenar(n > 1 ? t.config_varios : t.config_varios_una, { c: n, s: c.servidores, eq: { html: eq }, rep: { html: (t.reparto || {})[c.reparto] || esc(c.reparto) } }); }
  if ((c.nodos || 1) > 1) return llenar(t.config_copias, { c: c.nodos, eq: { html: eq } });
  return llenar(t.config_uno, { eq: { html: eq }, n: c.gpus });
}

// «de el despacho» → «del despacho» (los nombres de los casos llevan artículo; en inglés no cambia nada)
// el nombre de un escalón a media frase: «un servidor 4U» (la Jetson, HGX y DGX conservan sus mayúsculas)
const minus = (s) => s.charAt(0).toLowerCase() + s.slice(1);
const contrae = (s) => s.replace(/\b([Dd])e el /g, '$1el ').replace(/\b([Aa]) el /g, '$1l ');

const fuenteHtml = (T, tx, f) => {
  if (!f) return '';
  const chip = (cls, t) => `<span class="fuente fuente--${cls}">${t}</span>`;
  const a = (u, t) => `<a href="${u}"${u.startsWith('http') ? ' rel="noopener"' : ''}>${t}</a>`;
  if (f.tipo === 'ficha') { const c = T.casos[f.ficha]; return `${chip('medido', tx.f.ficha_chip)} ${a(`${PRE}/simuladores/${c ? c.sim : ''}/`, contrae(llenar(tx.f.ficha, { caso: { html: tx.casos[f.ficha] || esc(f.ficha) } })))}`; }
  // (las specs propias de «Corre tu modelo» viven en content/calculadora/calc/: son de esta app, en el formato de IA
  // Privada; la de sizing extiende la herramienta de sizing de IA Privada y enlaza a ella. Revisión final, fase 6)
  if (f.tipo === 'calculadora' && SPECS_ARMA.has(f.calc)) return `${chip('herramienta', tx.f.calc_chip)} ${f.calc === 'sizing-modelo' ? a(CALC_URL.sizing, llenar(tx.f.calc_arma, { calc: { html: tx.calcs[f.calc] || esc(f.calc) } })) : llenar(tx.f.calc_arma, { calc: { html: tx.calcs[f.calc] || esc(f.calc) } })}`;
  if (f.tipo === 'calculadora') return `${chip('herramienta', tx.f.calc_chip)} ${a(CALC_URL[f.calc] || IA, llenar(tx.f.calc, { calc: { html: tx.calcs[f.calc] || esc(f.calc) } }))}`;
  if (f.tipo === 'sizing') { const c = Object.values(T.casos).find((x) => x.sim === f.sim); return `${chip('herramienta', tx.f.calc_chip)} ${a(`${PRE}/simuladores/${f.sim}/`, contrae(llenar(tx.f.sizing, { caso: { html: c ? tx.casos[Object.keys(T.casos).find((k) => T.casos[k] === c)] : esc(f.sim) }, op: f.opcion })))}`; }
  if (f.tipo === 'hecho' && !f.hecho) return `${chip('medido', tx.f.hecho_chip)} ${f.url ? a(f.url, tx.f.hecho_enlace) : tx.f.hecho_enlace}${f.fecha ? ` <span class="guia-vigente">${esc(f.fecha)}</span>` : ''}`;
  if (f.tipo === 'hecho') return `${chip('medido', tx.f.hecho_chip)} ${f.url ? a(f.url, tx.hechos[f.hecho] || esc(f.hecho)) : tx.hechos[f.hecho] || esc(f.hecho)}`;
  if (f.tipo === 'medicion') return `${chip('herramienta', tx.f.medicion_chip)} ${f.url ? a(f.url, tx.f.medicion) : tx.f.medicion}`;
  if (f.tipo === 'simulacion') return `${chip('simulacion', tx.f.sim_chip)} ${f.tanda ? tx.f.tanda : f.lote ? tx.f.lote : tx.f.motor}`;
  if (f.tipo === 'equipo') return `${chip(f.fuente === 'medido' || f.fuente === 'publicada' ? 'medido' : 'herramienta', tx.f.equipo_chip)} ${tx.f.equipo}`;
  if (f.tipo === 'regla') return `${chip('herramienta', tx.f.regla_chip)} ${tx.f.regla}`;
  if (f.tipo === 'supuesto') return `${chip('simulacion', tx.f.supuesto_chip)}`;
  if (f.tipo === 'tuya') return `${chip('simulacion', tx.f.tuya_chip)}`;
  return '';
};
export { fuenteHtml };

// la métrica más apretada, para el «pasa con X de margen»
const lectura = (l, v, m, cls = '') => `<div class="lectura${cls ? ` lectura--${cls}` : ''}"><span class="lectura__l">${l}</span><span class="lectura__v">${v}</span>${m ? `<span class="lectura__m">${m}</span>` : ''}</div>`;

function motivos(tx, e) {
  if (e.descartado) return tx.descartes[e.descartado] || esc(e.descartado);
  const vistos = [];
  for (const c of e.configs || []) for (const f of c.fallas) { const k = `${f.filtro}:${f.porque}`; if (!vistos.includes(k)) vistos.push(k); }
  return vistos.map((k) => tx.fallas[k] || esc(k)).join(' · ');
}

export function vista(x, T, tx, { build = '', enlace = '', hoy = '', pre = '', tuyas = [], extra = {}, preguntas = null, valor = null, sinGuia = false, guiaQ = '' } = {}) {
  PRE = pre;
  const r = tx.r, k = x.carga, m = x.mejor, eleg = x.elegido;
  const api = x.principal === 'api', renta = x.principal === 'renta';
  const tarea = k ? k.tarea : null, aud = tarea === 'audio', lor = tarea === 'lora';
  const rm = x.costo && x.costo.renta_min;
  const titEsc = eleg ? tx.escalones[eleg].t : r.ninguno_t;
  const conf = m ? nombreConfig(T, tx, eleg, m) : '';
  // los avisos de la carga y los del equipo elegido (se cae una copia y la meta no se sostiene; el calor frena el prefill)
  const avisos = [...x.avisos, ...((m && m.avisos) || []).filter((a) => !x.avisos.includes(a))];
  const out = [];

  // ---------------------------------------------------------------- el resultado
  const cab = renta
    ? `<p class="eyebrow">${r.eyebrow_api}</p><h2 class="res__t">${tx.escalones.renta.t}</h2><p class="res__conf">${llenar(r.renta_conf, { conf: { html: nombreConfig(T, tx, rm.escalon, rm) }, h: num(rm.horas, 1), v: usd(rm.costo) })}</p><p class="res__linea">${tx.escalones.renta.d}</p>${eleg ? `<p class="res__alt">${llenar(r.alternativa_compra, { esc: { html: minus(titEsc) }, conf: { html: conf } })}</p>` : ''}`
    : api
    ? `<p class="eyebrow">${r.eyebrow_api}</p><h2 class="res__t">${tx.escalones.api.t}</h2><p class="res__linea">${tx.escalones.api.d}</p>${eleg ? `<p class="res__alt">${llenar(r.alternativa, { esc: { html: minus(titEsc) }, conf: { html: conf } })}</p>` : ''}`
    : eleg
      ? `<p class="eyebrow">${r.eyebrow}</p><h2 class="res__t">${titEsc}</h2><p class="res__conf">${conf}</p><p class="res__linea">${tx.escalones[eleg].d}</p>`
      : `<p class="eyebrow">${r.eyebrow}</p><h2 class="res__t">${r.ninguno_t}</h2><p class="res__linea">${r[`ninguno_d_${tarea}`] || r.ninguno_d}</p>`;
  const req = m && m.requisito ? `<p class="res__req"><span class="chip chip--req">${r.requisito}</span> ${tx.requisitos[m.requisito] || esc(m.requisito)}</p>` : '';

  // las lecturas: lo medido contra la meta
  const lect = [];
  if (m) {
    const mt = m.metricas || {};
    const cls = (q) => (!q ? '' : q.margen >= T.margen ? 'verde' : q.margen >= 0 ? 'ambar' : '');
    if (mt.ttft && m.ttft_p95 !== null && m.ttft_p95 !== undefined) lect.push(lectura(r.l_ttft, `${num(m.ttft_p95, 2)} s`, llenar(r.l_meta_max, { v: `${num(k.ttft, 1)} s` }), cls(mt.ttft)));
    else if (mt.ttft && m.espera_p95 !== undefined) lect.push(lectura(r.l_espera, `${num(m.espera_p95, 2)} s`, r.l_sin_prefill, cls(mt.ttft)));
    if (mt.velocidad) lect.push(lectura(r.l_vel, `${num(mt.velocidad.valor, 1)}`, llenar(r.l_meta_min, { v: num(mt.velocidad.meta, 0) }), cls(mt.velocidad)));
    if (mt.lugares) lect.push(lectura(r.l_lugares, num(mt.lugares.valor, 0), llenar(r.l_lugares_m, { v: num(mt.lugares.meta, 1) }), cls(mt.lugares)));
    if (mt.decodificar) lect.push(lectura(r.l_decod, num(mt.decodificar.valor, 0), llenar(r.l_cap, { v: num(mt.decodificar.meta, 0) }), cls(mt.decodificar)));
    if (mt.inferir) lect.push(lectura(r.l_inferir, num(mt.inferir.valor, 0), llenar(m.vision && m.vision.base === 'ds' ? r.l_cap_ds : r.l_cap_piso, { v: num(mt.inferir.meta, 0) }), cls(mt.inferir)));
    if (mt.latencia) lect.push(lectura(r.l_latencia, `${num(mt.latencia.valor, 0)} ms`, llenar(r.l_meta_max, { v: `${num(mt.latencia.meta, 0)} ms` }), cls(mt.latencia)));
    if (mt.plazo) lect.push(lectura(r.l_plazo, `${num(mt.plazo.valor, 1)} h`, llenar(r.l_meta_max, { v: `${num(mt.plazo.meta, 0)} h` }), cls(mt.plazo)));
    if (lor && m.lora) lect.push(lectura(r.l_mem_lora, `${num(m.lora.total, 1)} GB`, llenar(r.l_mem_de, { v: `${num(m.lora.vram, 0)} GB` }), m.lora.total <= m.lora.vram * (1 - T.margen) ? 'verde' : 'ambar'));
    if (k.vlm) lect.push(lectura(r.l_tokens_img, num(k.vlm.tokens, 0), llenar(r.l_tokens_img_m, { n: num(k.vlm.total / k.vlm.tokens, 0), p: num(k.Np, 0) })));
    if (mt.ventana) lect.push(lectura(r.l_ventana, `${num(mt.ventana.valor, 2)} h`, llenar(r.l_meta_max, { v: `${num(mt.ventana.meta, 1)} h` }), cls(mt.ventana)));
    if (k.red !== undefined && k.red !== null) lect.push(lectura(r.l_red, `${num(k.red, 0)} Mbps`, llenar(r.l_red_m, { v: `${num(x.respuestas.red_mbps, 0)} Mbps` }), k.red > x.respuestas.red_mbps ? '' : k.red > x.respuestas.red_mbps * (1 - T.margen) ? 'ambar' : 'verde'));
    if (k.disco_tb !== undefined) lect.push(lectura(r.l_disco, `${num(k.disco_tb, 1)} TB`, llenar(r.l_disco_m, { d: num(x.respuestas.dias, 0) })));
    if (x.margen !== null) lect.push(lectura(r.l_margen, pct(x.margen), x.margen < T.margen ? llenar(r.l_margen_bajo, { v: pct(T.margen) }) : llenar(r.l_margen_ok, { v: pct(T.margen) }), x.margen >= T.margen ? 'verde' : 'ambar'));
  }
  out.push(`<section class="seccion res" aria-labelledby="res-t" id="resultado">
<div class="res__cab" id="res-t">${cab}${extra.cab || ''}</div>
${req}
${lect.length ? `<div class="lecturas__grid res__lecturas">${lect.join('')}</div>` : ''}
${m && m.precio ? `<p class="nota">${llenar(r.precio, { v: usd(m.precio) })}</p>` : ''}
${x.si_creces ? `<p class="res__creces"><b>${r.si_creces_t}</b> ${llenar(x.si_creces.escalon === eleg ? r.si_creces_mismo : r.si_creces_otro, { conf: { html: nombreConfig(T, tx, x.si_creces.escalon, x.si_creces.config) }, esc: { html: minus(tx.escalones[x.si_creces.escalon].t) } })}</p>` : ''}
${avisos.length ? `<ul class="avisos-calc">${avisos.map((a) => `<li>${llenar(tx.avisos[a] || esc(a), a === 'un_prompt_pasa_la_meta' && x.prompt_solo ? { t: `${num(x.prompt_solo.t, 2)} s`, meta: `${num(x.prompt_solo.meta, 1)} s`, n: x.prompt_solo.n || 1, gpu: { html: nombreGpu(T, tx, x.prompt_solo.gpu) } } : varsAviso(T, tx, x))}</li>`).join('')}</ul>` : ''}
${extra.sims !== undefined ? extra.sims : simuladores(T, tx, x, calcDe(enlace))}
</section>`);
  if (extra.tras_res) out.push(extra.tras_res);

  // ---------------------------------------------------------------- por qué este y no otro: la banda y la escalera
  if (eleg) {
    const banda = x.banda.map((c) => `<li class="${c === m ? 'is-elegida' : ''}"><b>${nombreConfig(T, tx, eleg, c)}</b> <span class="chip${c.estado === 'pasa' ? ' chip--gratis' : ' chip--limite'}">${c === m ? r.recomendada : c.estado === 'pasa' ? r.pasa : r.al_limite}</span></li>`).join('');
    out.push(`<section class="seccion" aria-labelledby="banda-t"><h2 id="banda-t">${r.banda_t}</h2><p>${r.banda_d}</p><ul class="banda">${banda}</ul></section>`);
  }
  const filas = T.escalones.filter((id) => id !== 'api').map((id) => {
    const e = x.escalones[id];
    const est = id === eleg ? `<span class="chip chip--gratis">${r.elegido}</span>` : e.descartado ? `<span class="chip">${r.descartado}</span>` : e.pasa ? `<span class="chip">${r.pasa}</span>` : `<span class="chip chip--no">${r.no_pasa}</span>`;
    const pq = id === eleg ? r.porque_elegido : e.pasa ? (ESC_ORDEN(T, id) > ESC_ORDEN(T, eleg) ? r.porque_arriba : r.porque_tambien) : motivos(tx, e);
    return `<tr><th scope="row">${tx.escalones[id].t}</th><td>${est}</td><td class="tabla__txt">${pq}</td></tr>`;
  }).join('');
  out.push(`<section class="seccion" aria-labelledby="esc-t"><h2 id="esc-t">${r.escalera_t}</h2><p>${r.escalera_d}</p><div class="tabla"><table class="tabla--esc"><thead><tr><th scope="col">${r.th_escalon}</th><th scope="col">${r.th_estado}</th><th scope="col">${r.th_porque}</th></tr></thead><tbody>${filas}</tbody></table></div></section>`);

  // ---------------------------------------------------------------- lo que cuesta, lado a lado
  const c = x.costo;
  const cfila = (l, v, f, d) => `<tr><th scope="row">${l}<small>${d}</small></th><td>${v}</td><td class="tabla__txt">${f}</td></tr>`;
  const rentaF = c.renta_fuente && c.renta_fuente.url ? `<a href="${c.renta_fuente.url}" rel="noopener">${llenar(r.c_renta_f, { v: num(c.renta_fuente.usd_h, 2) })}</a>` : '';
  const cfilas = (c.lora ? [
    cfila(r.c_corrida, c.renta !== null ? usd(c.renta) : r.sin_dato, rentaF, c.renta_min ? llenar(r.c_corrida_d, { conf: { html: nombreConfig(T, tx, c.renta_min.escalon, c.renta_min) }, h: num(c.renta_min.horas, 1) }) : r.c_corrida_sin),
    cfila(r.c_compra, c.propio !== null ? usd(c.propio) : r.sin_dato, '', eleg ? llenar(r.c_compra_d, { conf: { html: conf } }) : ''),
  ] : [
    c.vision ? '' : cfila(r.c_api, c.api !== null ? usd(c.api) : r.sin_api, c.api_fuente ? fuenteHtml(T, tx, c.api_fuente.tipo ? c.api_fuente : c.api_fuente.id || c.api_fuente.url ? { tipo: 'hecho', hecho: c.api_fuente.id, url: c.api_fuente.url } : { tipo: 'tuya' }) : '', c.audio ? r.c_api_audio_d : r.c_api_d),
    cfila(r.c_renta, c.renta !== null ? usd(c.renta) : r.sin_dato, rentaF, c.audio ? r.c_renta_audio_d : r.c_renta_d),
    cfila(r.c_propio, c.propio !== null ? usd(c.propio) : r.sin_dato, fuenteHtml(T, tx, { tipo: 'calculadora', calc: 'tco' }), r.c_propio_d),
  ]).join('');
  const costoD = c.vision ? r.costo_d_vision : c.audio ? llenar(r.costo_d_audio, { h: num(x.respuestas.audio_dia, 0), d: num(c.dias, 0) }) : c.lora ? r.costo_d_lora : llenar(api ? r.costo_d_api : r.costo_d, { m: num(c.tokens_mes_millones, 0) });
  out.push(`<section class="seccion" aria-labelledby="costo-t"><h2 id="costo-t">${r.costo_t}</h2><p>${costoD}</p><div class="tabla"><table class="tabla--costo"><thead><tr><th scope="col">${r.th_opcion}</th><th scope="col">${c.lora ? r.th_costo : r.th_mes}</th><th scope="col">${r.th_fuente}</th></tr></thead><tbody>${cfilas}</tbody></table></div>${extra.costo || ''}<p class="nota">${c.lora ? r.costo_nota_lora : r.costo_nota}</p></section>`);

  // ---------------------------------------------------------------- piloto primero y el caso parecido
  const p = x.piloto;
  const dojo = { ttft_p95: p.dojo.carga, tok_s_n: p.dojo.carga, tumbar_una: p.dojo.observabilidad, examen: p.dojo.evals, ventana: p.dojo.carga, prefill: p.dojo.carga };
  const vis = k.tarea === 'vision';
  const cta = Object.fromEntries(x.cuentas.map((q) => [q.id, q.valor]));
  const medir = p.medir.map((id) => {
    const link = dojo[id] || (vis || aud || lor ? null : p.dojo.carga);
    return `<li>${llenar(tx.medir[id] || esc(id), { ttft: k.ttft ? `${num(k.ttft, 1)} s` : '—', v: k.v ? num(k.v, 0) : '—', c: m && m.a_la_vez ? num(m.a_la_vez, 1) : '—', h: k.lote ? `${num(k.lote.ventana_h, 1)} h` : aud ? `${num(k.ventana_h, 1)} h` : lor ? `${num(x.respuestas.plazo_h, 0)} h` : '—', cam: vis ? num(k.camaras, 0) : '—', fps: vis ? num(k.fps, 0) : '—', lat: vis ? `${num(x.respuestas.latencia_ms, 0)} ms` : '—', lo: cta.a_rtfx !== undefined ? num(cta.a_rtfx, 0) : cta.a_rtfx_cpu !== undefined ? num(cta.a_rtfx_cpu, 1) : '—', hi: cta.a_rtfx_alta !== undefined ? num(cta.a_rtfx_alta, 0) : cta.a_rtfx_cpu_lote !== undefined ? num(cta.a_rtfx_cpu_lote, 1) : '—', mem: cta.l_mem !== undefined ? `${num(cta.l_mem, 1)} GB` : '—', t: k.vlm ? num(k.vlm.tokens, 0) : '—' })}${link ? ` <a href="${link}" rel="noopener">${r.en_dojo}</a>` : ''}</li>`;
  }).join('');
  const caso = x.caso && T.casos[x.caso.id];
  out.push(`<section class="seccion piloto" aria-labelledby="piloto-t"><h2 id="piloto-t">${r.piloto_t}</h2><p>${r[`piloto_d_${tarea}`] || r.piloto_d}</p><ol class="piloto__lista">${medir}</ol>
<p>${extra.piloto ? extra.piloto : p.corrida ? (p.costo !== null ? llenar(r.piloto_corrida, { h: num(p.horas, 1), gpu: { html: nombreGpu(T, tx, p.gpu) }, v: usd(p.costo) }) : r.piloto_corrida_sin) : p.costo !== null ? llenar(r.piloto_costo, { h: num(p.horas, 0), gpu: { html: nombreGpu(T, tx, p.gpu) }, v: usd(p.costo) }) : llenar(r.piloto_sin_renta, { h: num(p.horas, 0) })}</p>
${caso ? `<p class="piloto__caso"><b>${r.caso_t}</b> ${llenar(r.caso_d, { caso: { html: `<a href="${PRE}/simuladores/${caso.sim}/">${tx.casos[x.caso.id]}</a>` }, porque: { html: tx.caso_porque[x.caso.porque] || '' } })}</p>` : ''}
</section>`);

  // ---------------------------------------------------------------- la guía (fase 7): las partes, lo verificado y las
  // pruebas de aceptación de este resultado, en su propia página con las mismas respuestas en la URL
  // («Corre tu modelo» antepone «tarea=modelo»: la guía lee su consulta con sus preguntas)
  // (guiaQ primero, «tarea=modelo»; lo de tu enlace después, sin repetir una llave que ya va)
  const cq = new URLSearchParams(guiaQ);
  for (const [k2, v2] of new URLSearchParams(calcDe(enlace))) if (!cq.has(k2)) cq.append(k2, v2);
  const consulta = cq.toString();
  if (!sinGuia) out.push(`<section class="seccion guia-cta" aria-labelledby="guia-cta-t"><h2 id="guia-cta-t">${r.guia_t}</h2><p>${r.guia_d}</p><p><a class="btn btn--primario" data-guia href="${esc(`${PRE}/calculadora/guia/${consulta ? `?${consulta}` : ''}`)}">${r.guia_btn} →</a></p></section>`);

  // ---------------------------------------------------------------- las cuentas, paso a paso
  const porId = Object.fromEntries(x.cuentas.map((q) => [q.id, q]));
  const grupos = GRUPOS.map(([g, ids]) => {
    const qs = ids.flatMap((id) => (id.endsWith('*') ? x.cuentas.filter((q) => q.id.startsWith(id.slice(0, -1))) : [porId[id]])).filter(Boolean);
    if (!qs.length) return '';
    return `<h3 class="cuentas__g">${tx.grupos[g]}</h3>${qs.map((q) => cuenta(T, tx, q, x)).join('')}`;
  }).join('');
  out.push(`<section class="seccion cuentas" aria-labelledby="cuentas-t" id="cuentas"><h2 id="cuentas-t">${r.cuentas_t}</h2><p>${r.cuentas_d}</p>${grupos}</section>`);

  // ---------------------------------------------------------------- la memoria: tus respuestas, la fecha y el enlace
  if (extra.antes_memoria) out.push(extra.antes_memoria);
  out.push(`<section class="seccion memoria" aria-labelledby="mem-t"><h2 id="mem-t">${r.memoria_t}</h2>
${respuestas(T, tx, x, tuyas, preguntas, valor)}
<p class="memoria__pie">${llenar(r.memoria_pie, { fecha: T.revisado, build: build || '—', hoy: hoy || '—' })}</p>
${enlace ? `<p class="memoria__enlace">${r.memoria_enlace} <a href="${esc(enlace)}" class="enlace-largo">${esc(enlace)}</a></p>` : ''}
<p class="nota">${r.memoria_nota}</p>
</section>`);

  const titulo = llenar(r.doc_titulo, { esc: (api ? tx.escalones.api.t : titEsc).replace(/<[^>]+>/g, ''), fecha: hoy || T.revisado });
  return { html: out.join('\n'), titulo };
}

const ESC_ORDEN = (T, id) => T.escalones.indexOf(id);

// lo que llena los avisos: la red de las cámaras, y los enlaces a los casos (con el idioma de la página)
function varsAviso(T, tx, x) {
  const k = x.carga || {}, R = x.respuestas || {};
  const caso = (id) => (T.casos[id] ? { html: `<a href="${PRE}/simuladores/${T.casos[id].sim}/">${tx.casos[id]}</a>` } : '');
  return {
    red: `${num(k.red)} Mbps`, obj: num(R.objetos, 0), h: num(R.audio_dia, 0), plazo: `${num(R.plazo_h, 0)} h`,
    saas: caso('saas'), financiera: caso('financiera'), clinica: caso('clinica'),
    t: k.vlm && k.vlm.ttft_chico ? `${num(k.vlm.ttft_chico.t, 0)} s` : '—', ttft: k.ttft ? `${num(k.ttft, 1)} s` : '—',
    conf: k.vlm && k.vlm.ttft_chico ? { html: nombreConfig(T, tx, k.vlm.ttft_chico.esc, (x.escalones[k.vlm.ttft_chico.esc].configs || []).find((c) => c.etiqueta === k.vlm.ttft_chico.etiqueta)) } : '—',
    gb: k.residentes_gb !== undefined ? `${num(k.residentes_gb, 1)} GB` : '—',
    ctx_max: k.ctx_max ? `${num(k.ctx_max, 0)} tokens` : '—', ctx: k.contexto ? `${num(k.contexto, 0)} tokens` : '—',
    usado: k.formato_escalon ? `${num(k.formato_escalon.usado, Number.isInteger(k.formato_escalon.usado) ? 0 : 1)} bits` : '—', tuyo: k.formato_escalon ? `${num(k.formato_escalon.tuyo, Number.isInteger(k.formato_escalon.tuyo) ? 0 : 1)} bits` : '—',
  };
}

function cuenta(T, tx, q, x) {
  const t = tx.cuentas[q.id] || { t: esc(q.id), d: '' };
  const valor = `${num(q.valor)}${t.u ? ` ${t.u}` : ''}`;
  const meta = q.meta !== undefined && q.meta !== null ? `<span class="cuenta__meta">${llenar(tx.r.contra_meta, { v: num(q.meta) })}</span>` : '';
  const aviso = q.aviso && tx.avisos[q.aviso] ? `<p class="cuenta__aviso">${llenar(tx.avisos[q.aviso], varsAviso(T, tx, x))}</p>` : '';   // con sus marcadores llenos, como los avisos de arriba
  return `<article class="cuenta" data-cuenta="${q.id}"><h4 class="cuenta__t">${t.t}</h4>
<p class="cuenta__f"><code>${esc(q.formula)}</code></p>
<p class="cuenta__s"><code>${esc(q.sustituida)}</code> = <b>${valor}</b>${meta}</p>
${t.d ? `<p class="cuenta__d">${t.d}</p>` : ''}${aviso}
<p class="cuenta__fuente">${fuenteHtml(T, tx, q.fuente)}</p></article>`;
}

function respuestas(T, tx, x, tuyas, preguntas = null, valor = null) {
  const R = x.respuestas;
  const sobre = (T.sobre || {})[R.tarea] || {};             // el típico de una común que cambia con la tarea
  // («Corre tu modelo» trae sus preguntas y sus textos: preguntas = [q], valor(q, v) → HTML, o null para lo de siempre)
  const qs = (preguntas || [...T.comunes.map((q) => sobre[q.id] || q), ...(T.tareas[R.tarea] || [])]).filter((q) => {
    if (q.no_en && q.no_en.includes(R.tarea)) return false;
    if (q.si) { const [a, b] = q.si.split('='); if (b === undefined ? !R[a] : R[a] !== b) return false; }
    return R[q.id] !== null && R[q.id] !== undefined;
  });
  const val = (q) => {
    const v = R[q.id];
    const propio = valor ? valor(q, v) : null;
    if (propio !== null && propio !== undefined) return propio;
    if (q.tipo === 'si_no') return v ? tx.op.si : tx.op.no;
    if (q.id === 'modelo' || q.id === 'modelo_vlm') return tx.modelos[v] || esc(v);
    if (q.id === 'tarea') return tx.tareas[v] ? tx.tareas[v].t : esc(v);
    if (q.id === 'tu_compu') return v === 'ninguna' ? tx.op.ninguna : tx.equipos[v] || esc(v);
    if (q.tipo === 'opcion') return (tx.op[q.id] && tx.op[q.id][v]) || esc(v);
    const u = tx.q[q.id] && tx.q[q.id].u;
    return `${num(v, Number.isInteger(v) ? 0 : null)}${u ? ` ${u}` : ''}`;
  };
  const filas = qs.map((q) => {
    const tuya = tuyas.includes(q.id);
    return `<tr><th scope="row">${(q.l !== undefined ? q.l : tx.q[q.id] && tx.q[q.id].l) || esc(q.id)}</th><td>${val(q)}</td><td class="tabla__txt">${tuya ? fuenteHtml(T, tx, { tipo: 'tuya' }) : fuenteHtml(T, tx, q.fuente)}</td></tr>`;
  }).join('');
  return `<h3>${tx.r.tus_respuestas}</h3><div class="tabla"><table class="tabla--resp"><thead><tr><th scope="col">${tx.r.th_pregunta}</th><th scope="col">${tx.r.th_valor}</th><th scope="col">${tx.r.th_fuente}</th></tr></thead><tbody>${filas}</tbody></table></div>`;
}

// visión: «Visión en tiempo real» con tus números en la URL (el simulador los redondea a sus opciones y lo dice) y el
// equipo elegido, si es una Jetson, una T4 o una L4
export function urlVision(x, calc = '') {
  const R = x.respuestas || {}, k = x.carga, c = x.mejor;
  const q = new URLSearchParams({ camaras: String(Math.round(k.camaras)), fps: String(k.fps) });
  for (const [a, b] of [['resolucion', 'resolucion'], ['codec', 'codec'], ['fps_cam', 'fps_cam'], ['modelo', 'modelo_v'], ['red', 'red_mbps']]) if (R[b] !== undefined && R[b] !== null) q.set(a, String(R[b]));
  if (R.tarea_v === 'seguir') q.set('tracker', 'si');
  if (R.tiling) q.set('teselas', 'si');
  if (R.reid) q.set('reid', 'si');
  if (R.grabar && R.dias) q.set('dias', String(R.dias));
  const eq = c && c.vision && c.vision.eq;
  if (eq && ['nano', 'nx', 'agx', 'thor', 't4', 'l4'].includes(eq)) { q.set('equipo', eq); if (c.gpus > 1 && !c.equipo) q.set('gpus', String(c.gpus)); }
  if (calc) q.set('calc', calc);
  return `${PRE}/simuladores/vision/?${q.toString()}`;
}

// La precarga (fase 6): los cuatro simuladores con motor continuo reciben tus números en la URL, con los nombres de sus
// propias opciones; allá motor/precarga.mjs redondea a la opción más cercana y la página lo dice. Solo las tareas de
// texto (las demás corren otra cosa: un VLM, Whisper, un entrenamiento) y solo el simulador del escalón que salió.
// «calc» es tu consulta (el enlace permanente) para volver a la calculadora con tus respuestas.
const TEXTO = new Set(['chat', 'rag', 'documentos', 'agentes', 'codigo']);
const plano = (h) => String(h).replace(/<[^>]+>/g, '').replace(/&times;/g, '×').replace(/&amp;/g, '&').trim();
const sinNota = (h) => plano(h).replace(/\s*\([^)]*\)$/, '');      // «Llama 3.1 8B (chico)» → «Llama 3.1 8B»
export const PRECARGA = { jetson: 'jetson', 'tu-compu': 'compu', 'memoria-unificada': 'unificada', workstation: 'workstation', 'servidor-despacho': '4u' };
export function urlPrecarga(id, x, T, tx, calc = '') {
  const k = x.carga, m = x.mejor, R = x.respuestas || {};
  // «Corre tu modelo» (fase 4 de docs/plan-corre-tu-modelo.md) también precarga: tu modelo, o el más cercano por
  // parámetros que el simulador tenga (con tu nombre, para que lo diga), y la vuelta a /calculadora/tu-modelo/
  const desde = !!(k && k.tarea === 'modelo' && x.modelo);
  if (!m || !k || !(TEXTO.has(k.tarea) || desde) || PRECARGA[id] !== x.elegido) return null;
  const M = T.modelos[R.modelo], q = new URLSearchParams(), n = (v, d = 0) => String(Number(v.toFixed(d)));
  const tuNombre = desde ? (x.modelo.propio ? (x.modelo.nombre ? String(x.modelo.nombre) : plano((tx.tu_modelo || {}).sin_nombre || '')) : x.modelo.nombre) : null;
  if (id === 'jetson' || id === 'tu-compu' || id === 'memoria-unificada') {
    const D = id === 'jetson' ? T.jetson : id === 'tu-compu' ? T.compu : T.unificada, cual = id === 'jetson' ? 'jetson' : 'caja';
    let mod, fmt;
    if (desde) {
      // lo que corrió la calculadora: el preajuste de uno de los 7, o «__tu» (tu modelo con la eficiencia de otro)
      const pre = k.M && k.M[cual] && D.modelos[k.M[cual].modelo] ? k.M[cual] : null;
      if (pre) ({ modelo: mod, formato: fmt } = pre);
      else {
        const P = x.modelo.P / 1e9, bits = x.modelo.pesos.bits;
        mod = Object.keys(D.modelos).filter((i) => D.modelos[i].jetson !== false).reduce((a, b) => (Math.abs(D.modelos[b].params - P) < Math.abs(D.modelos[a].params - P) ? b : a));
        fmt = Object.keys(D.formatos).filter((i) => !D.formatos[i].basura).reduce((a, b) => (Math.abs(D.formatos[b].bits - bits) < Math.abs(D.formatos[a].bits - bits) ? b : a));
        q.set('de_modelo', tuNombre);
      }
      // (con uno de los 7, la calculadora midió este equipo con el formato de su preajuste: se dice que es ese, no «el
      // más cercano»)
      if (Math.abs(D.formatos[fmt].bits - x.modelo.pesos.bits) > 1) q.set(pre ? 'de_formato_p' : 'de_formato', `${x.modelo.pesos.bits} bits`);
    } else {
      if (!M || !M[cual]) return null;
      ({ modelo: mod, formato: fmt } = M[cual]);
    }
    if (id === 'jetson') Object.entries({ jetson: m.equipo, modelo: mod, formato: fmt, escritorio: 'no', contexto: n(k.contexto) }).forEach(([a, b]) => q.set(a, b));
    else {
      Object.entries({ equipo: m.equipo, modelo: mod, formato: fmt, contexto: n(k.contexto), prompt: n(k.Np95) }).forEach(([a, b]) => q.set(a, b));
      if (id === 'tu-compu') q.set('so', 'linux');
      if (k.ttft) q.set('ttft', n(k.ttft, 1));
    }
  } else if (id === 'workstation') {
    // el modelo del taller más cercano al tuyo por parámetros (el taller sirve Qwen3 32B y Llama 3.3 70B)
    const propios = Object.keys(T.taller.modelos).filter((id2) => T.modelos[id2]);
    const P = desde ? x.modelo.P / 1e9 : M ? M.sizing.P : null;
    const va = T.taller.modelos[R.modelo] ? R.modelo : P === null ? propios[0] : propios.reduce((a, b) => (Math.abs(T.modelos[b].sizing.P - P) < Math.abs(T.modelos[a].sizing.P - P) ? b : a));
    Object.entries({ tarjeta: m.gpu, gpus: n(m.gpus), modo: (m.n || 1) > 1 ? 'tp' : 'replicas', modelo: va }).forEach(([a, b]) => q.set(a, b));
    if (va !== R.modelo) q.set('de_modelo', desde ? tuNombre : sinNota(tx.modelos[R.modelo] || R.modelo));
    if (m.a_la_vez !== undefined) q.set('conversaciones', n(Math.max(m.a_la_vez, 0.1), 1));
    q.set('prompt', n(k.Np));
    if (m.requisito === 'circuito_dedicado') q.set('circuito', 'dedicado');
  } else if (id === 'servidor-despacho') {
    Object.entries({ gpu: m.gpu, gpus: n(m.gpus), n: n(m.n || 1), de: plano(nombreConfig(T, tx, '4u', m)) }).forEach(([a, b]) => q.set(a, b));
    if (!k.lote && m.lam) {
      q.set('demanda', n(m.lam * 3600));
      if (k.U) q.set('personas', n(k.U));
      if (k.ttft) q.set('ttft', n(k.ttft, 1));
      if (k.v) q.set('vel', n(k.v, 1));
    }
    q.set('entrada', n(k.Np)); q.set('salida', n(k.No));
    const delCaso = T.casos.despacho && T.casos.despacho.respuestas.modelo;
    if (delCaso && R.modelo !== delCaso) q.set('de_modelo', desde ? tuNombre : sinNota(tx.modelos[R.modelo] || R.modelo));
  } else return null;
  if (desde) q.set('desde', 'tu-modelo');
  if (calc) q.set('calc', calc);
  return `${PRE}/simuladores/${id}/?${q.toString()}`;
}
// la consulta de tu enlace permanente («tarea=rag&personas=150»), para la vuelta
const calcDe = (enlace) => { try { return enlace ? new URL(enlace, 'https://x.invalid').search.slice(1) : ''; } catch { return ''; } };
function simuladores(T, tx, x, calc = '') {
  // visión: su simulador, «Visión en tiempo real», con tus números (la Jetson y el despacho corren LLMs)
  const vis = x.carga.tarea === 'vision';
  const ids = vis ? ['vision'] : [...(SIMULADOR[x.elegido] || [])];
  // audio por lote: primero la financiera (sus 800 horas de llamadas de cada noche)
  if (x.carga.tarea === 'audio' && T.casos.financiera && !ids.includes(T.casos.financiera.sim)) ids.unshift(T.casos.financiera.sim);
  if (!vis && x.elegido === '4u' && x.caso && T.casos[x.caso.id] && !ids.includes(T.casos[x.caso.id].sim)) ids.push(T.casos[x.caso.id].sim);
  if (x.mejor && x.mejor.requisito === 'cuarto') ids.push('el-cuarto', 'enchufalo');
  if (x.mejor && x.mejor.requisito === 'circuito_dedicado') ids.push('enchufalo');
  if (!ids.length) return '';
  const lleva = vis ? `<p class="res__sims-t">${tx.r.vision_sim}</p>` : '';
  return `<div class="res__sims">${lleva}<p class="res__sims-t">${tx.r.simuladores_t}</p><ul>${ids.map((id, i) => `<li><a class="btn${i === 0 ? ' btn--primario' : ''}" href="${id === 'vision' ? esc(urlVision(x, calc)) : esc(urlPrecarga(id, x, T, tx, calc) || `${PRE}/simuladores/${id}/`)}">${tx.sims[id] || esc(id)} →</a></li>`).join('')}</ul></div>`;
}
