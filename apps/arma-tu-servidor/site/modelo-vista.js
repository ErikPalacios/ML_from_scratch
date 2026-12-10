// «Corre tu modelo» (docs/plan-corre-tu-modelo.md, fase 3): el resultado y la memoria de cálculo de /calculadora/tu-modelo/.
// Es la vista de la calculadora (site/calculadora-vista.js) con lo que el camino «modelo» trae además, en sus ganchos:
//   cab        el modelo y su formato, los totales y los activos juntos, la receta contra la memoria, la línea de AMD
//   tras_res   la velocidad como banda (con la medición pública al lado), leer un contexto largo, la tabla del contexto,
//              las precisiones lado a lado y el reparto
//   sims       con un servidor de 8 GPUs para arriba, los tres simuladores con lo que enseña cada uno y lo que no
//   costo      cada millón de tokens en el propio contra la API
//   antes_memoria  la ficha del modelo con el origen de cada campo y los supuestos que más mueven el resultado
// Sin DOM: lo usan tools/build.mjs (el resultado de las respuestas típicas, para que se vea sin JavaScript) y site/modelo.js.
// Ningún número sale de aquí: todos vienen de x (el motor) o de T (los datos con fuente).
import { vista, llenar, esc, num, fuenteHtml, nombreGpu } from './calculadora-vista.js';

const usd = (x) => (x === null || x === undefined ? '—' : `US$${num(x, x < 10 ? 2 : 0)}`);
const pct = (x) => `${num(x * 100, x < 0.1 ? 1 : 0)} %`;
// los parámetros como las model cards: B (miles de millones) y T (billones, 10¹²)
export const params = (P) => (P >= 1e12 ? `${num(P / 1e12, 2)}T` : `${num(P / 1e9, P < 1e10 ? 2 : P < 1e11 ? 1 : 0)}B`);
const gb = (x) => `${num(x, x < 10 ? 2 : x < 100 ? 1 : 0)} GB`;
const enlace = (u, t) => (u ? `<a href="${esc(u)}" rel="noopener">${t}</a>` : t);
const fecha = (f) => (f ? ` <span class="guia-vigente">${esc(f)}</span>` : '');

// el nombre del modelo: el del catálogo, o el que escribiste (texto, siempre escapado)
export function nombreModelo(x, tm) {
  const M = x.modelo;
  return M.propio ? (M.nombre ? esc(M.nombre) : tm.sin_nombre) : esc(M.nombre);
}
// el formato: «4 bits · MXFP4, publicado» o «8 bits, estimado»
export function nombreFormato(tm, w) {
  // (los formatos del catálogo son todos publicados: traen su repositorio; los del motor dicen publicado o no)
  const pub = w.publicado ?? !!(w.url || w.repo);
  return llenar(pub ? tm.formato_pub : tm.formato_est, { b: w.bits, id: String(w.id).toUpperCase() });
}
// los grupos de capas: «48 con ventana de 512 tokens · 16 completas»
export function atencionTxt(tm, grupos) {
  return grupos.map((g) => {
    const base = /^comprimida_/.test(g.tipo) ? 'comprimida' : g.tipo;
    return llenar((tm.tipos[base] || {}).n || esc(g.tipo), { n: g.capas, w: g.w ?? g.ventana ?? '—', z: g.razon ?? '—', r: g.r !== undefined ? g.r + (g.rope || 0) : '—' });
  }).join(' · ');
}

export function vistaModelo(x, T, tx, opts = {}) {
  const tm = tx.tu_modelo, M = x.modelo, m = x.mejor, k = x.carga, R = x.respuestas, TM = T.tu_modelo;
  const grande = !!(m && m.grande);
  const nombre = nombreModelo(x, tm);
  const eqNombre = (id) => (tm.equipos[id] || esc(id));
  // ---------------------------------------------------------------- la cabeza: el modelo, la receta, AMD, la otra puerta
  const cab = [`<p class="res__modelo"><span class="chip">${M.propio ? tm.tu_modelo_chip : tm.modelo_chip}</span> <b>${nombre}</b> · ${nombreFormato(tm, M.pesos)} · ${gb(M.pesos.gb)}</p>`];
  cab.push(`<p class="res__linea">${llenar(M.moe ? tm.cab_moe : tm.cab_denso, { tot: params(M.P), act: params(M.A), e: M.moe ? M.moe.expertos : '—', k: M.moe ? M.moe.por_token : '—' })}</p>`);
  if (grande && m.receta && m.n_memoria !== undefined && m.receta.gpus > m.n_memoria) cab.push(`<p class="res__linea">${llenar(tm.receta_dos, { mem: m.n_memoria, rec: m.receta.gpus, gpu: m.receta.gpu, motor: { html: enlace(m.receta.url, tm.motores[m.receta.motor] || esc(m.receta.motor)) } })}</p>`);
  if (x.amd && x.amd.cabe && (grande || !x.elegido)) cab.push(`<p class="res__linea">${llenar(tm.amd, { n: x.amd.gpus, gpu: x.amd.gpu, c: num(x.amd.caben, 0) })}</p>`);
  if (opts.puerta) cab.push(`<p class="res__linea"><a href="${esc(opts.puerta)}" data-puerta-tarea>${M.en_calculadora ? tm.puerta_tarea_con : tm.puerta_tarea} →</a></p>`);

  const secs = [];
  // el equipo de la tabla del contexto y de las precisiones: «un DGX B200» o «2 servidores DGX B200 unidos por InfiniBand»
  const eqT = x.contexto_equipo ? llenar(x.contexto_servidores > 1 ? tm.eq_varios : tm.eq_uno, { s: x.contexto_servidores, eq: { html: eqNombre(x.contexto_equipo) } }) : '';
  // ---------------------------------------------------------------- la velocidad, como banda (5.3)
  if (grande && m.banda) {
    const B = m.banda, med = m.medicion;
    const fila = (l, d, v, cls = '') => `<tr${cls ? ` class="${cls}"` : ''}><th scope="row">${l}<small>${d}</small></th><td>${num(v, 1)}</td></tr>`;
    secs.push(`<section class="seccion" aria-labelledby="tm-banda-t" id="tm-banda"><h2 id="tm-banda-t">${tm.banda_t}</h2><p>${llenar(tm.banda_d, { b: B.b })}</p>
<div class="tabla"><table class="tabla--costo"><thead><tr><th scope="col">${tm.th_caso}</th><th scope="col">${tm.th_tok_s}</th></tr></thead><tbody>
${fila(tm.techo, tm.techo_d, B.techo)}${fila(tm.esperado, tm.esperado_d, B.esperado, 'is-elegida')}${fila(tm.piso, tm.piso_d, B.piso)}
${med ? `<tr><th scope="row">${tm.medido}<small>${llenar(tm.medido_d, { b: B.b })} ${enlace(med.url, tm.medido_fuente)}${fecha(med.fecha)}</small></th><td>${num(med.tok_s, 1)}</td></tr>` : ''}
</tbody></table></div>
<p class="nota">${med ? tm.banda_con_med : tm.banda_sin_med}</p></section>`);
  }
  // ---------------------------------------------------------------- leer un contexto largo (5.4)
  const pl = x.primera_lectura;
  if (pl) {
    const lenta = k.ttft && pl.s > k.ttft;
    secs.push(`<section class="seccion" aria-labelledby="tm-lect-t"><h2 id="tm-lect-t">${tm.lectura_t}</h2><p>${llenar(tm.lectura_d, { n: num(pl.tokens, 0), s: `${num(pl.s, pl.s < 10 ? 2 : 0)} s`, a: pct(pl.frac_atencion) })}</p>${lenta ? `<p class="res__creces">${llenar(tm.lectura_meta, { s: `${num(pl.s, pl.s < 10 ? 2 : 0)} s`, m: `${num(k.ttft, 1)} s` })}</p>` : ''}<p class="nota">${R.prefix_caching ? tm.lectura_cache : tm.lectura_sin_cache}</p></section>`);
  }
  // ---------------------------------------------------------------- la tabla del contexto (5.2)
  if (x.contexto_tabla && x.contexto_tabla.length) {
    const filas = x.contexto_tabla.map((r) => `<tr><th scope="row">${num(r.N, 0)}${r.N === M.contexto_max ? `<small>${tm.ctx_max}</small>` : ''}</th><td>${gb(r.kv_gb)}${r.sin_dato ? ` <span class="chip chip--limite">${tm.piso_chip}</span>` : ''}</td><td>${r.cabe_modelo ? num(r.caben, 0) : tm.no_cabe}</td></tr>`).join('');
    secs.push(`<section class="seccion" aria-labelledby="tm-ctx-t" id="tm-contexto"><h2 id="tm-ctx-t">${tm.ctx_t}</h2><p>${llenar(tm.ctx_d, { eq: { html: eqT } })}</p>
<div class="tabla"><table class="tabla--costo"><thead><tr><th scope="col">${tm.th_tokens}</th><th scope="col">${tm.th_kv}</th><th scope="col">${tm.th_caben}</th></tr></thead><tbody>${filas}</tbody></table></div>
<p class="nota">${llenar(tm.ctx_tuyo, { n: num(k.contexto, 0), kv: gb(M.kv_tuyo_gb) })}${x.contexto_tabla.some((r) => r.sin_dato) ? ` ${tm.ctx_piso}` : ''}</p></section>`);
  }
  // ---------------------------------------------------------------- las precisiones lado a lado (5.1)
  if (x.precisiones && x.precisiones.length) {
    const filas = x.precisiones.map((w) => `<tr${w.elegido ? ' class="is-elegida"' : ''}><th scope="row">${nombreFormato(tm, w)}${w.nativo ? `<small>${tm.nativo}</small>` : ''}</th><td>${gb(w.gb)}</td><td class="tabla__txt">${w.publicado ? enlace(w.url, tm.publicado) : tm.estimado}</td><td>${gb(w.disco_gb)}</td><td>${num(w.caben, 0)}</td></tr>`).join('');
    secs.push(`<section class="seccion" aria-labelledby="tm-prec-t" id="tm-precisiones"><h2 id="tm-prec-t">${tm.prec_t}</h2><p>${llenar(tm.prec_d, { eq: { html: eqT }, n: num(k.contexto, 0) })}</p>
<div class="tabla"><table class="tabla--prec"><thead><tr><th scope="col">${tm.th_formato}</th><th scope="col">${tm.th_pesos}</th><th scope="col">${tm.th_existe}</th><th scope="col">${tm.th_disco}</th><th scope="col">${tm.th_caben_tuyo}</th></tr></thead><tbody>${filas}</tbody></table></div>
<p class="nota">${tm.prec_nota}</p></section>`);
  }
  // ---------------------------------------------------------------- el reparto (5.5)
  if (grande) {
    const rack = /nvl72/.test(m.equipo), s = m.servidores || 1;
    const como = rack ? tm.rep_rack : s > 1 ? llenar(tm.rep_varios, { s, n: m.n, rep: { html: tm.reparto_d[m.reparto] || esc(m.reparto) } }) : llenar(tm.rep_uno, { n: m.n });
    const cable = m.cable ? llenar(tm.rep_cable, { a: num(m.cable.alfa_us, 0), g: num(m.cable.gbs, 0), t: `${num((m.cable.t0 + m.cable.tb) * 1000, 2)} ms` }) : tm.rep_nvlink;
    const motores = (TM.gigantes.recetas || []).filter((r) => r.modelo === M.id);
    const recetas = motores.length ? `<ul class="guia-lista">${motores.map((r) => `<li>${enlace(r.url, llenar(tm.receta_de, { motor: { html: tm.motores[r.motor] || esc(r.motor) } }))}${fecha(r.fecha)}: ${r.minimo.map((x2) => llenar(x2.servidores > 1 ? tm.receta_min_varios : tm.receta_min, { n: x2.gpus, gpu: x2.gpu, s: x2.servidores })).join(' · ')}</li>`).join('')}</ul>` : `<p>${M.propio ? tm.sin_receta_tuyo : tm.sin_receta}</p>`;
    secs.push(`<section class="seccion" aria-labelledby="tm-rep-t" id="tm-reparto"><h2 id="tm-rep-t">${tm.rep_t}</h2><p>${tm.rep_d}</p><p>${como}</p><p>${cable}</p>
<p>${llenar(tm.rep_motor, { motor: { html: tm.motores[R.motor] || esc(R.motor) }, c: m.copias || 1 })}</p><h3>${tm.recetas_t}</h3>${recetas}</section>`);
  }

  // ---------------------------------------------------------------- los simuladores: qué enseña cada uno y qué no
  let sims;
  if (grande) {
    const pre = opts.pre || '';
    // «El modelo gigante» (fase 5) va primero y con tus números: la consulta de tu enlace permanente («calc»), la caja
    // del resultado (o el rack, o tus servidores) y tus conversaciones a la vez (site/gigante.js los lee)
    const calc = (() => { try { return opts.enlace ? new URL(opts.enlace, 'https://x.invalid').search.slice(1) : ''; } catch { return ''; } })();
    const qg = new URLSearchParams({ desde: 'tu-modelo', calc, equipo: m.equipo, b: String(Math.max(1, Math.ceil((k.b_pedido || m.a_la_vez || 1) - 1e-9))) });
    // varios servidores (parte B): cuántos lleva una copia, cuántos van en total y su reparto (abren «Dos cajas» o «Se cae una»)
    if (m.servidores > 1 || m.nodos > 1) { qg.set('s', String(m.servidores || 1)); qg.set('nodos', String(m.nodos || 1)); if (m.reparto) qg.set('rep', m.reparto); }
    const href = (id) => (id === 'modelo-gigante' ? `${pre}/simuladores/${id}/?${qg.toString()}` : `${pre}/simuladores/${id}/`);
    const li = (id, i) => `<li><a class="btn${i === 0 ? ' btn--primario' : ''}" href="${esc(href(id))}"${id === 'modelo-gigante' ? ' data-tm-gigante' : ''}>${tx.sims[id] || esc(id)} →</a><span class="tm-sim__d">${tm.sims[id]}</span></li>`;
    sims = `<div class="res__sims tm-sims"><p class="res__sims-t">${tm.sims_t}</p><ul>${['modelo-gigante', 'dgx-por-dentro', 'la-escala', 'fila-de-racks'].map(li).join('')}${/b300/.test(m.equipo) ? `<li><a class="btn" href="${pre}/simuladores/dgx-por-dentro/#b300">${tm.b300_card} →</a><span class="tm-sim__d">${tm.b300_card_d}</span></li>` : ''}</ul><p class="nota">${tm.sims_honesto}</p></div>`;
  }

  // ---------------------------------------------------------------- lo que cuesta: el millón de tokens en el propio
  const c = x.costo;
  const api = M.api;
  const costo = [];
  if (c.propio_millon !== null && c.propio_millon !== undefined) costo.push(llenar(api ? tm.millon_api : tm.millon_sin_api, { v: usd(c.propio_millon), e: api ? usd(api.entrada) : '—', s: api ? usd(api.salida) : '—' }));
  else if (api) costo.push(llenar(tm.api_precio, { e: usd(api.entrada), s: usd(api.salida) }));
  if (!api) costo.push(M.propio ? tm.sin_api_tuyo : tm.sin_api);
  if (c.sin_precio_publico) costo.push(tm.sin_precio);
  const costoHtml = costo.length ? `<p class="tm-millon">${costo.join(' ')}</p>` : '';

  // ---------------------------------------------------------------- el piloto rentado
  const p = x.piloto;
  const piloto = grande && p.costo !== null ? llenar(tm.piloto_rentado, { h: num(p.horas, 0), n: p.gpus, gpu: { html: nombreGpu(T, tx, p.gpu) }, v: usd(p.costo) }) : undefined;

  // ---------------------------------------------------------------- la ficha del modelo, campo por campo, con su origen
  const F = (k.mm && k.mm.ficha) || {};
  const C = F.campos || {};
  const del = !M.propio ? TM.modelos.find((y) => y.id === M.id) : null;
  const ORIG = { config: del ? enlace(F.config && F.config.url, tm.o_config_pub) : tm.o_config, contado: tm.o_contado, supuesto: tx.f.supuesto_chip, mano: tm.o_mano, declarado: tm.o_declarado };
  const chip = (o) => `<span class="fuente fuente--${o === 'mano' ? 'simulacion' : o === 'supuesto' ? 'simulacion' : o === 'config' || o === 'declarado' ? 'medido' : 'herramienta'}">${ORIG[o] || esc(o)}</span>`;
  const fila = (l, v, o) => `<tr><th scope="row">${l}</th><td class="tabla__txt">${v}</td><td class="tabla__txt">${o}</td></tr>`;
  const filas = [];
  const decl = del && del.declarado;
  filas.push(fila(tm.f_P, params(M.P), del ? `${chip('contado')} ${decl ? enlace(decl.url, llenar(tm.o_card, { v: params(decl.P) })) : ''}` : chip(F.origen_P || 'contado')));
  if (M.moe) filas.push(fila(tm.f_A, params(M.A), del ? chip('contado') : chip(F.origen_A || 'contado')));
  filas.push(fila(tm.f_E, params(F.E || 0), chip(M.propio && F.de === 'mano' ? 'contado' : 'contado')));
  const cv = (id) => (C[id] ? num(C[id].valor, 0) : '—');
  const co = (id) => (C[id] ? chip(C[id].origen) : '');
  filas.push(fila(tm.f_forma, llenar(tm.f_forma_v, { capas: cv('capas'), h: cv('ancho'), q: cv('cabezas') }), co('capas')));
  if (C.kv) filas.push(fila(tm.f_kv, llenar(tm.f_kv_v, { g: cv('kv'), d: cv('cabeza') }), co('kv')));
  filas.push(fila(tm.f_atencion, atencionTxt(tm, M.grupos_kv), M.propio && F.de === 'mano' ? chip('mano') : chip('contado')));
  if (M.moe) filas.push(fila(tm.f_moe, llenar(tm.f_moe_v, { e: M.moe.expertos, k: M.moe.por_token, s: M.moe.compartidos || 0, d: M.moe.capas_densas || 0 }), M.propio && F.de === 'mano' ? chip('mano') : chip('config')));
  const nat = (M.formatos || []).find((w) => w.nativo);
  filas.push(fila(tm.f_formato, nat ? `${nombreFormato(tm, { ...nat, publicado: true })} · ${gb(nat.gb)}` : llenar(tm.f_formato_bits, { b: (F.formato && F.formato.bits) || 16 }), nat ? enlace(nat.url, tm.o_hf) + fecha(nat.fecha) : chip(M.propio && F.de === 'mano' ? 'mano' : 'config')));
  filas.push(fila(tm.f_ctx, M.contexto_max ? num(M.contexto_max, 0) : tx.r.sin_dato, del && del.contexto ? enlace(del.contexto.url, tm.o_card_ctx) + fecha(del.contexto.fecha) : co('contexto')));
  filas.push(fila(tm.f_licencia, M.licencia ? `${enlace(M.licencia.url, tm.licencias[M.id] || esc(M.licencia.nombre))}${M.licencia.condiciones ? ` <span class="chip chip--limite">${tm.con_condiciones}</span>` : ''}` : tm.licencia_tuya, M.licencia ? fecha(M.licencia.fecha) : ''));
  filas.push(fila(tm.f_api, api ? llenar(tm.api_precio_corto, { e: usd(api.entrada), s: usd(api.salida) }) : tm.sin_api_corto, api ? (api.url ? enlace(api.url, tm.o_api) + fecha(api.fecha) : fuenteHtml(T, tx, { tipo: 'tuya' })) : ''));
  if (F.cruce && !F.cruce.cuadra) filas.push(fila(tm.f_cruce, llenar(tm.f_cruce_v, { c: params(F.cruce.declarado), d: pct(F.cruce.diferencia) }), chip('declarado')));
  const fichaHtml = `<section class="seccion" aria-labelledby="tm-ficha-t" id="tm-ficha"><h2 id="tm-ficha-t">${tm.ficha_t}</h2><p>${tm.ficha_d}</p>
<div class="tabla"><table class="tabla--resp"><thead><tr><th scope="col">${tm.th_dato}</th><th scope="col">${tx.r.th_valor}</th><th scope="col">${tx.r.th_fuente}</th></tr></thead><tbody>${filas.join('')}</tbody></table></div></section>`;

  // ---------------------------------------------------------------- los supuestos que más mueven el resultado
  const ent = (spec, id) => { const e = (TM.calc[spec] || { entradas: [] }).entradas.find((y) => y.id === id); return e ? e.valor : null; };
  const sup = [llenar(tm.s_eficiencias, { em: pct(ent('sizing-modelo', 'em')), ec: pct(ent('sizing-modelo', 'ec')) })];
  if (M.moe) sup.push(tm.s_parejo);
  if (M.moe && M.tau !== null) sup.push(llenar(tm.s_tau, { t: num(M.tau, 3) }));
  if (grande && (m.servidores || 1) > 1) sup.push(llenar(tm.s_alfa, { a: num(m.cable ? m.cable.alfa_us : ent('pp', 'a'), 0) }));
  if (M.grupos_kv.some((g) => g.tipo === 'mla' || g.tipo === 'dispersa')) sup.push(tm.s_mla);
  if (M.grupos_kv.some((g) => ['gated_deltanet', 'kda', 'lineal'].includes(g.tipo))) sup.push(tm.s_lineal);
  if (!M.pesos.publicado) sup.push(tm.s_formato);
  const supHtml = `<section class="seccion" aria-labelledby="tm-sup-t" id="tm-supuestos"><h2 id="tm-sup-t">${tm.sup_t}</h2><p>${tm.sup_d}</p><ol class="piloto__lista">${sup.map((s) => `<li>${s}</li>`).join('')}</ol></section>`;

  // ---------------------------------------------------------------- tus respuestas, con los textos de esta página
  const valor = (q, v) => {
    if (v === null || v === undefined) return null;
    if (q.id === 'modelo') return nombre;
    if (q.id === 'formato') return (tm.op.formato || {})[v] || esc(v);
    if (['kv_bits', 'conocer', 'motor'].includes(q.id)) return ((tm.op[q.id] || {})[v]) || esc(v);
    if (q.id === 'lugar') return (tx.op.lugar || {})[v] || esc(v);
    if (q.tipo === 'booleano') return v ? tx.op.si : tx.op.no;
    if (q.tipo === 'numero' && tm.q[q.id]) return `${num(v, Number.isInteger(v) ? 0 : null)}${tm.q[q.id].u ? ` ${tm.q[q.id].u}` : ''}`;
    return null;
  };
  // las cuentas por grupo de capas (m_kv_ventana, m_kv_comprimida_4…): su título con el tipo
  const cuentas = { ...tx.cuentas };
  for (const q of x.cuentas) if (/^m_kv_/.test(q.id) && q.id !== 'm_kv' && !cuentas[q.id]) {
    const t = q.id.slice(5), base = /^comprimida_/.test(t) ? 'comprimida' : t;
    cuentas[q.id] = { t: llenar(tm.kv_grupo_t, { tipo: { html: ((tm.tipos[base] || {}).t) || esc(t) } }), d: (tm.tipos[base] || {}).d || '', u: 'GB' };
  }
  const tx2 = { ...tx, cuentas };
  return vista(x, T, tx2, { ...opts, preguntas: opts.preguntas, valor, guiaQ: 'tarea=modelo', extra: { cab: cab.join(''), tras_res: secs.join('\n'), sims, costo: costoHtml, piloto, antes_memoria: `${fichaHtml}\n${supHtml}` } });
}
