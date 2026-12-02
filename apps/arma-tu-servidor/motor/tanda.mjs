// La tanda del p95: la simulación de la lección «De requisitos a hardware» (apps/ia-privada/content/lecciones/
// requisitos-hardware.md, «El p95, con una simulación»), portada línea por línea de Python. Con el azar de motor/azar.mjs
// (el Mersenne Twister de Python) y la misma semilla, da los mismos números que la lección.
//
// El p95 sale siempre de aquí, de una tanda aparte de muchas llegadas, nunca de la animación: con unas decenas de
// preguntas el p95 no separa dos repartos.
//
// Modelo (el de la lección): llegadas de Poisson a λ por segundo; cada GPU lee un prompt a la vez y tarda siempre
// «prefill» segundos; después escribe «escribe» segundos sin frenar la lectura; TTFT = espera + prefill, sin red ni
// búsqueda. Repartos: «al azar», «menos abiertas», «por turno» y «viendo la fila» (menos prompts por leer).
import { azar } from './azar.mjs';

export const REPARTOS = ['al azar', 'menos abiertas', 'por turno', 'viendo la fila'];

export function p95({ prefill, copias, reparto, lam, n = 200000, escribe = 25.0, semilla = 7 }) {
  if (!REPARTOS.includes(reparto)) throw new Error(`reparto «${reparto}» no existe`);
  const rnd = azar(semilla);
  let t = 0, turno = 0;
  const ttft = new Float64Array(n);
  const lee = new Array(copias).fill(0);                   // cuándo termina cada GPU de leer los prompts que tiene
  const abiertas = Array.from({ length: copias }, () => []); // cuándo termina cada respuesta abierta (ordenadas)
  for (let i = 0; i < n; i++) {
    t += rnd.expovariate(lam);
    for (const a of abiertas) { let k = 0; while (k < a.length && a[k] <= t) k++; if (k) a.splice(0, k); }
    let j;
    if (reparto === 'al azar') j = rnd.randrange(copias);
    else if (reparto === 'por turno') { j = turno % copias; turno++; }
    else if (reparto === 'menos abiertas') j = argmin(copias, (q) => abiertas[q].length);
    else j = argmin(copias, (q) => lee[q]);
    lee[j] = Math.max(t, lee[j]) + prefill;
    ttft[i] = lee[j] - t;
    insertar(abiertas[j], lee[j] + escribe);
  }
  ttft.sort();
  return ttft[Math.floor(n * 0.95)];
}

// min(range(k), key=f) de Python: en empate gana el primero.
function argmin(k, f) { let j = 0, m = f(0); for (let q = 1; q < k; q++) { const y = f(q); if (y < m) { m = y; j = q; } } return j; }
// heapq de Python guarda un montículo; aquí basta una lista ordenada (solo se consulta el más chico y el tamaño).
function insertar(a, x) { let k = a.length; a.push(x); while (k > 0 && a[k - 1] > x) { a[k] = a[k - 1]; k--; } a[k] = x; }

// La tabla de la lección: una fila por servidor, una columna por reparto.
export function tabla(filas, lam, opciones = {}) {
  return filas.map((f) => ({ ...f, p95: Object.fromEntries(REPARTOS.map((r) => [r, p95({ ...opciones, prefill: f.prefill, copias: f.copias, reparto: r, lam })])) }));
}
