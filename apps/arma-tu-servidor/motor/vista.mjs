// Lo que el flujo dibuja encima del diagrama: debajo de cada réplica, su fila (○), el prompt que lee (◐, con barra) y
// las conversaciones que escriben (●). Es una función pura que devuelve SVG en texto: el build la usa para el estado
// inicial (la página se ve completa sin JavaScript) y el navegador para cada cuadro.
//
//   resumenReplicas(e) → [{ fila, lee, escriben, tuya }]   (del estado del motor)
//   capaReplicas(cajas, resumen, textos) → '<g class="fv">…</g>'
//   cajas: { r0: {x, y, w, h}, … } en unidades del SVG de diagram.js (1 unidad de grilla = 10 px)
const esc = (s) => String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');

export function resumenReplicas(e) {
  return e.replicas.map((r) => {
    const leyendo = r.corriendo.filter((p) => p.computados < p.prompt);
    const lee = leyendo.length ? leyendo[0].computados / leyendo[0].prompt : null;
    const tu = e.tu && e.tu.fin === null && e.tu.replica === r.id;
    return {
      fila: r.espera.length + Math.max(0, leyendo.length - 1),
      lee,
      escriben: r.corriendo.length - leyendo.length,
      tuya: tu ? (e.tu.primer !== null ? 'escribe' : e.tu.admitida !== null && leyendo[0] === e.tu ? 'lee' : 'fila') : null,
    };
  });
}

export function capaReplicas(cajas, resumen, t = {}) {
  const partes = resumen.map((s, i) => {
    const b = cajas[`r${i}`];
    if (!b) return '';
    const x0 = b.x + 6, y0 = b.y + b.h + 12, ancho = b.w - 12;
    const fila = [];
    const nFila = Math.min(s.fila, 6);
    for (let k = 0; k < nFila; k++) fila.push(`<circle class="fv-fila${s.tuya === 'fila' && k === nFila - 1 ? ' is-tu' : ''}" cx="${x0 + 5 + k * 12}" cy="${y0}" r="4"/>`);
    if (s.fila > 6) fila.push(`<text class="fv-mas" x="${x0 + 5 + 6 * 12}" y="${y0 + 4}">+${s.fila - 6}</text>`);
    if (!s.fila) fila.push(`<text class="fv-cero" x="${x0}" y="${y0 + 4}">${esc(t.sinFila || 'sin fila')}</text>`);
    const yb = y0 + 14;
    const barra = s.lee === null
      ? `<rect class="fv-barra" x="${x0}" y="${yb - 3}" width="${ancho}" height="6" rx="3"/>`
      : `<rect class="fv-barra" x="${x0}" y="${yb - 3}" width="${ancho}" height="6" rx="3"/><rect class="fv-lee${s.tuya === 'lee' ? ' is-tu' : ''}" x="${x0}" y="${yb - 3}" width="${(ancho * Math.max(0.04, s.lee)).toFixed(1)}" height="6" rx="3"/>`;
    const ye = yb + 15, esc8 = [];
    const nEsc = Math.min(s.escriben, 8);
    const paso = Math.min(12, (ancho - 8) / Math.max(1, nEsc - 1));
    for (let k = 0; k < nEsc; k++) esc8.push(`<circle class="fv-esc${s.tuya === 'escribe' && k === nEsc - 1 ? ' is-tu' : ''}" cx="${(x0 + 4 + k * paso).toFixed(1)}" cy="${ye}" r="4"/>`);
    if (!s.escriben) esc8.push(`<text class="fv-cero" x="${x0}" y="${ye + 4}">${esc(t.sinEscribir || 'nadie escribe')}</text>`);
    return `<g class="fv-r" data-r="${i}">${fila.join('')}${barra}${esc8.join('')}</g>`;
  });
  return `<g class="fv" aria-hidden="true">${partes.join('')}</g>`;
}
