// «¿Qué servidor necesito?», la guía en el navegador: lee las respuestas de la URL (la misma consulta que el enlace
// permanente de la calculadora), corre el motor en el Worker de la calculadora y pinta la guía con site/guia-vista.js
// (la misma vista que usó el build para la de las respuestas típicas).
//   - «Imprimir o guardar como PDF»: la impresión del navegador con document.title como nombre del archivo.
//   - Sin Worker (o si falla), el motor corre en la página.
import { llenar, hoyLocal } from './calculadora-vista.js';
import { vistaGuia } from './guia-vista.js';
import { guia, deConsulta } from './motor/guia.mjs';

const D = JSON.parse(document.getElementById('calc-datos').textContent);
const tx = D.tx;
const res = document.getElementById('calc-res');
const estado = document.querySelector('[data-calc-estado]');
document.documentElement.classList.add('con-js');

let T = null, titulo = document.title, tituloDoc = null, enPagina = null, consulta = null;
const tablas = fetch(new URL('./calculadora/tablas.json', import.meta.url)).then((r) => r.json()).then((t) => (T = t));

async function correrEnPagina() {
  try {
    enPagina = enPagina || (await import('./motor/dimensionar.mjs'));
    await tablas;
    recibir({ id: 1, x: enPagina.dimensionar(T, consulta.r) });
  } catch (err) { recibir({ id: 1, error: String((err && err.message) || err) }); }
}

async function recibir({ x, error }) {
  res.removeAttribute('aria-busy');
  if (error) { estado.textContent = llenar(tx.error, { e: error }); return; }
  await tablas;
  const hoy = hoyLocal();
  const q = location.search;
  // la vuelta: a la calculadora de tareas o, con «tarea=modelo», a «Corre tu modelo» con su consulta (sin «tarea»)
  let volver = `${D.pre}/calculadora/${q}`;
  if (consulta.modelo) { const p = new URLSearchParams(q); p.delete('tarea'); const s = p.toString(); volver = `${D.pre}/calculadora/tu-modelo/${s ? `?${s}` : ''}`; }
  const v = vistaGuia(x, guia(T, x), T, tx, { pre: D.pre, build: D.build, enlace: location.href, volver, volverT: consulta.modelo ? tx.guia.volver_modelo : '', hoy, tuyas: consulta.tuyas });
  res.innerHTML = v.html;
  tituloDoc = v.titulo;
  estado.textContent = consulta.ficha_mala ? `${tx.listo} ${tx.guia.ficha_mala}` : tx.listo;
}

addEventListener('beforeprint', () => { if (tituloDoc) document.title = tituloDoc; });
addEventListener('afterprint', () => { document.title = titulo; });
document.addEventListener('click', async (e) => {
  const b = e.target.closest('[data-calc]');
  if (!b) return;
  if (b.dataset.calc === 'imprimir') { if (tituloDoc) document.title = tituloDoc; window.print(); document.title = titulo; }
  else if (b.dataset.calc === 'copiar') {
    try { await navigator.clipboard.writeText(location.href); estado.textContent = tx.copiado; }
    catch (err) { estado.textContent = location.href; }
  }
});

// sin consulta, la guía del build ya es la de las respuestas típicas: solo se pone la fecha de hoy y el título de impresión
estado.textContent = location.search ? tx.calculando : '';
if (location.search) res.setAttribute('aria-busy', 'true');
tablas.then(() => {
  consulta = deConsulta(T, location.search);
  let w = null;
  if ('Worker' in window) {
    try {
      w = new Worker(new URL('./calculadora-worker.js', import.meta.url), { type: 'module' });
      w.onmessage = (e) => { recibir(e.data); w.terminate(); };
      w.onerror = () => { w = null; correrEnPagina(); };
    } catch (e) { w = null; }
  }
  if (w) w.postMessage({ id: 1, r: consulta.r });
  else correrEnPagina();
}).catch((err) => { estado.textContent = llenar(tx.error, { e: String((err && err.message) || err) }); });
