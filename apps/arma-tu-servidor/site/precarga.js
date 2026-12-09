// La caja «Vienes de la calculadora» de los cuatro simuladores con precarga (fase 6 de la calculadora): dice lo que
// llegó y lo que se redondeó (de motor/precarga.mjs), que lo de abajo de la página es el escenario de siempre del
// simulador, y lleva de vuelta a la calculadora con tus respuestas (su enlace permanente, en «calc»).
// P = D.precarga del build: { tx: los textos de sitio.precarga, calc: '/calculadora/' o '/en/calculadora/' }.
const $ = (s, el = document) => el.querySelector(s);
const esc = (s) => String(s).replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const num = (x) => (Number.isInteger(x) ? x.toLocaleString('en-US') : x.toLocaleString('en-US', { maximumFractionDigits: x < 10 ? 2 : 1 }));
const llenar = (t, o) => Object.entries(o).reduce((s, [k, v]) => s.split(`{${k}}`).join(v ?? ''), t || '');

// el nombre de una opción, como lo dice su botón (la parte en negritas si trae una línea abajo)
export function etiqueta(pre, attr, id) {
  const b = document.querySelector(`[data-${pre}-${attr}="${CSS.escape(String(id))}"]`);
  if (!b) return esc(id);
  const fuerte = b.querySelector('b');
  return esc((fuerte || b).textContent.trim());
}

// la calculadora con tus respuestas: solo su propia página, con la consulta que mandó (sin nada que no sea consulta)
// (si vienes de «Corre tu modelo», «desde=tu-modelo»: su página, /calculadora/tu-modelo/, con su consulta)
export function urlVolver(P, q) {
  const c = q.has('calc') ? new URLSearchParams(q.get('calc')).toString() : '';
  const base = q.get('desde') === 'tu-modelo' ? `${P.calc}tu-modelo/` : P.calc;
  return `${base}${c ? `?${c}` : ''}`;
}

// lo que dice cada cosa que llegó; «extra» llena lo propio de un simulador (el nombre del modelo del despacho…)
export function frases(P, items, pre, extra = {}) {
  const X = P.tx.items;
  return items.map((it) => {
    const e = it.attr ? etiqueta(pre, it.attr, it.id) : '';
    const o = { e, n: it.n !== undefined && it.n !== null ? num(it.n) : '', de: typeof it.de === 'number' ? num(it.de) : esc(it.de ?? ''), a: typeof it.a === 'number' ? num(it.a) : e, ...extra };
    if (it.k === 'tarjetas') return llenar(X.tarjetas, { ...o, modo: P.tx.modos[it.modo] });
    if (it.k === 'demanda') return llenar(it.personas ? X.demanda_p : X.demanda, { ...o, p: num(it.personas || 0) });
    if (it.k === 'opcion_r') return llenar(X.opcion_r, o) + (it.tp ? X.opcion_tp : '');
    if (it.k === 'fijo') {
      const tu = [it.modelo ? esc(it.modelo) : '', it.entrada ? llenar(X.tu_prompt, { n: num(it.entrada) }) : '', it.salida ? llenar(X.tu_salida, { n: num(it.salida) }) : ''].filter(Boolean).join(', ');
      return llenar(X.fijo, { ...o, tu });
    }
    return llenar(X[it.k] || '', o);
  }).filter(Boolean);
}

// pinta la caja (en el lugar que dejó el build: [data-precarga]) y devuelve el elemento
export function pintarPrecarga(P, items, pre, { q = new URLSearchParams(location.search), extra = {}, escenario = P.tx.escenario } = {}) {
  const caja = $('[data-precarga]');
  if (!caja || !items.length) return null;
  // dos párrafos: lo que llegó, y el escenario de abajo con la vuelta como enlace en el mismo renglón (a 375 px la caja
  // con un botón aparte medía seis renglones y empujaba el panel)
  const tm = q.get('desde') === 'tu-modelo';
  caja.innerHTML = `<p class="precarga__t">${llenar(tm ? P.tx.frase_modelo : P.tx.frase, { lista: frases(P, items, pre, extra).join('; ') })}</p>
<p class="precarga__e">${llenar(escenario, extra)} <a class="precarga__v" href="${esc(urlVolver(P, q))}" data-precarga-volver>← ${tm ? P.tx.volver_modelo : P.tx.volver}</a></p>`;
  caja.hidden = false;
  return caja;
}
