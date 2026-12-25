// Une las piezas: lo que llega (flujo.js), la escena 3D (escena.js) y los paneles (paneles.js).
import { crearFlujo } from './flujo.js';
import { colorDe, crearEscena, largoDe } from './escena.js';
import { crearPaneles } from './paneles.js';

const $ = (s) => document.querySelector(s), hazte = (t, txt, clase) => { const e = document.createElement(t); if (txt !== undefined) e.textContent = txt; if (clase) e.className = clase; return e; };
const DICE = { esperando: () => 'Esperando a tu programa', corriendo: (M) => `Conectado: ${M.programa}`, termino: (M) => `${M.programa} terminó`, se_corto: (M) => `${M.programa} se cortó a la mitad`, sin_servidor: () => 'Se cerró el visor. Ábrelo otra vez en tu terminal.' };
const NOMBRE = { alto: 'alto', ancho: 'ancho', socavado: 'socavado', poro: 'poro', sin_soldar: 'sin soldar', largo: 'largo' };
const paneles = crearPaneles({ foto: $('#foto'), lupa: $('#lupa'), perfil: $('#perfil') }), medidas = { latencias: [], fotos: 0 };
let escena = null, separa = []; const abierta = Date.now();       // lo repetido de antes de abrir no cuenta como tardanza

const flujo = crearFlujo({
  alEstado(M) { const e = $('#estado'); e.dataset.e = M.estado; e.lastElementChild.textContent = M.avisos.length ? `Ojo: ${M.avisos[M.avisos.length - 1]}` : DICE[M.estado](M); if (M.estado === 'corriendo') $('#espera').hidden = true; const q = $('#dice .sigue'); if (q && M.estado !== 'corriendo') q.textContent = 'Tu programa acabó y no contestó.'; },
  alEmpezar(p) {
    if (escena) escena.empieza(p); $('#fallo').hidden = true; separa = [];
    if (!p) { paneles.limpia(); $('#historia').replaceChildren(); $('#rotulo').hidden = true; $('#separa').textContent = ''; $('#dice').replaceChildren(hazte('p', 'Todavía nada.')); return; }
    document.querySelectorAll('.con-real').forEach((e) => { e.style.visibility = p.real ? '' : 'hidden'; }); $('#rotulo').hidden = false; $('#rotulo b').textContent = p.nombre; $('#dice').replaceChildren(hazte('p', 'Tu programa sigue midiendo.', 'sigue'));
  },
  alFila(p, f) { if (escena) escena.fila(p, f); },
  alToma(p, t) {
    if (p.real && !(t.r >= 0 && t.r <= p.largo)) return;                    // la banda vacía, antes y después de la pieza
    const real = p.real && t.r !== null && t.r !== undefined ? (y) => escena.alturaReal(p, t.r, y) : null, d = paneles.pinta(t, real);
    if (d !== null) { separa.push(d); if (separa.length > 15) separa.shift(); const m = [...separa].sort((a, b) => a - b)[separa.length >> 1]; $('#separa').textContent = `95 % a menos de ${m.toFixed(2)} mm.`; }
    medidas.fotos++; if (t.t > abierta) requestAnimationFrame(() => { medidas.latencias.push(Date.now() - t.t); if (medidas.latencias.length > 2000) medidas.latencias.shift(); });
  },
  alVeredicto(p, x) {
    const c = p.muda ? 'duda' : colorDe(p), t = p.muda ? 'NADIE CONTESTÓ' : p.veredicto ? p.veredicto.resultado : x.resultado, cual = p.nombre;
    if (x && p.tarde) { $('#dice').replaceChildren(hazte('b', 'Llegó tarde', 'es-duda'), hazte('p', `Contestaste ${x.resultado}, pero la pieza ya se había apartado.`)); return; }
    const causas = p.muda ? ['La pieza llegó a su límite sin respuesta. El PLC la trata como mala.'] : x.causas, d = $('#dice'); d.replaceChildren(hazte('b', t, `es-${c}`)); for (const s of causas) d.append(hazte('p', s));
    if (x && Object.keys(x.medidas).length) { const l = hazte('dl'); for (const [k, v] of Object.entries(x.medidas)) if (NOMBRE[k]) { const g = hazte('div'); g.append(hazte('dt', NOMBRE[k]), hazte('dd', v === null ? 'NaN' : v.toFixed(k === 'largo' ? 1 : 2))); l.append(g); } d.append(l); }
    const f = $('#fallo'); f.className = `fallo es-${c}`; f.replaceChildren(hazte('b', t), hazte('span', p.pasa ? 'El PLC la deja pasar.' : p.muda ? `${flujo.estado === 'se_corto' ? 'Tu programa se cortó antes de contestar' : 'Tu programa no dijo nada'}. Se aparta.` : !/^(OK|BUENA|NG|MALA|SIN MEDIDA)$/.test(t) ? 'El PLC no conoce esa palabra: solo deja pasar «OK» o «BUENA». Se aparta.' : causas[0] ? `${causas[0]}. Se aparta.` : 'Se aparta.')); f.hidden = false;
    const li = hazte('li', `${cual}: ${t}`, `es-${c}`), h = $('#historia'); h.prepend(li); while (h.children.length > 8) h.lastChild.remove();
  },
});

const quieto = matchMedia('(prefers-reduced-motion: reduce)').matches;
try { escena = crearEscena($('#escena'), flujo, { quieto }); } catch (e) { console.error(e); $('#espera').hidden = false; $('#espera').replaceChildren(hazte('h2', 'Tu navegador no pudo abrir la escena 3D'), hazte('p', 'Los paneles sí funcionan. Prueba con Chrome y la aceleración gráfica encendida.')); escena = { E3: null, empieza() {}, fila() {}, ver() {}, altura() {}, alturaReal: () => NaN }; }

if (escena.color) { // qué altura es cada color
  const tramo = [[1.75, '1.75 mm'], [1, '1 mm'], [0, '0: la placa'], [-1, '−1 mm'], [-6, '−6: la banda']], l = $('#leyenda'); l.firstElementChild.style.background = `linear-gradient(${tramo.map(([h]) => escena.color(h)).join(',')})`; l.append(...tramo.map(([, s]) => hazte('span', s))); l.hidden = false;
}
document.querySelectorAll('[data-vista]').forEach((b) => b.addEventListener('click', () => { escena.ver(b.dataset.vista); document.querySelectorAll('[data-vista]').forEach((o) => o.setAttribute('aria-pressed', String(o === b))); }));
$('#altura').addEventListener('input', (e) => { escena.altura(Number(e.target.value)); $('#altura-n').textContent = `× ${e.target.value}`; });
addEventListener('resize', () => paneles.otra());

let antes = performance.now(), cuadros = 0, t0 = antes, porSeg = 0;
(function reloj(ahora) {
  requestAnimationFrame(reloj); const dt = Math.min(0.1, Math.max(0, (ahora - antes) / 1000)); antes = ahora; flujo.avanza(dt, ahora / 1000); cuadros++;
  if (ahora - t0 > 500) { porSeg = Math.round((cuadros * 1000) / (ahora - t0)); cuadros = 0; t0 = ahora; const l = medidas.latencias.slice(-20).sort((a, b) => a - b); $('#cuenta').textContent = `${porSeg} cuadros por segundo${l.length && flujo.estado === 'corriendo' ? ` · la foto tarda ${Math.round(l[l.length >> 1])} ms en llegar` : ''}`; }
  const p = flujo.piezas[flujo.piezas.length - 1]; if (p) $('#rotulo span').textContent = `${largoDe(p).toFixed(1)} mm medidos${p.largo ? ` de ${p.largo.toFixed(0)}` : ''}`;
})(antes);
$('#estado').lastElementChild.textContent = DICE.esperando(); flujo.conecta();
globalThis.__visor = { flujo, escena, medidas, get porSeg() { return porSeg; } };
