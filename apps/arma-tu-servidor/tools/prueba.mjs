#!/usr/bin/env node
// Las pruebas del motor contra content/banco/esperados.json:
//   - la capa estática (las calculadoras de IA Privada, vía el adaptador) da las cifras de la ficha y la lección;
//   - la capa con tiempo (paso) da el TTFT y la velocidad de la herramienta con el servidor vacío, separa los repartos
//     como dice la meta, es determinista y respeta el reloj;
//   - la tanda reproduce la tabla del p95 de la lección.
// Además revisa que cada simulador y la ficha del despacho digan lo mismo. Sale con 1 si algo falla.
//   node tools/prueba.mjs
import { cargar, numeroDe } from './datos.mjs';
import { estatico } from '../motor/estatico.mjs';
import { nuevoEstado, paso, calentar, preguntar, lecturaTu, crearMedidor, medir } from '../motor/servidor.mjs';
import { tabla } from '../motor/tanda.mjs';
import { azar } from '../motor/azar.mjs';
import { crearReloj } from '../motor/reloj.mjs';

const { datos, despacho, simuladores, esperados: E } = cargar();
let fallas = 0, bien = 0;
const ok = (cond, msg) => { if (cond) { bien++; console.log(`  ✓ ${msg}`); } else { fallas++; console.error(`  ✗ ${msg}`); } };
const cerca = (x, v, tol) => Math.abs(x - v) <= tol + 1e-12;
const f = (x, d = 4) => (Number.isInteger(x) ? String(x) : x.toFixed(d));

console.log('Calculadoras (capa estática)');
for (const c of E.calculadora) {
  const y = estatico({ ...E.base, ...(c.estado || {}) }, datos).cifras[c.cifra];
  ok(cerca(y, c.valor, c.tol), `${c.id}: ${f(y)} ${c.unidad} (esperado ${c.valor} ± ${c.tol}) · ${c.fuente}`);
}

console.log('Motor (capa con tiempo)');
const est = estatico(E.base, datos);
const sola = () => { const rng = azar(1), e = nuevoEstado({ coef: est.coef, replicas: 3, conversaciones: 1 }); calentar(e, rng); preguntar(e, rng); while (e.tu.fin === null) paso(e, 0.1, rng); return lecturaTu(e); };
const l = sola();
const porId = Object.fromEntries(E.motor.map((m) => [m.id, m]));
ok(cerca(l.ttft, porId.ttft_vacio_motor.valor, porId.ttft_vacio_motor.tol), `ttft_vacio_motor: ${f(l.ttft)} s (esperado ${porId.ttft_vacio_motor.valor} ± ${porId.ttft_vacio_motor.tol})`);
ok(cerca(l.tokS, porId.tok_s_motor.valor, porId.tok_s_motor.tol), `tok_s_motor: ${f(l.tokS, 2)} tokens/s (esperado ${porId.tok_s_motor.valor} ± ${porId.tok_s_motor.tol})`);
const ventana = (reparto, semilla) => {
  const rng = azar(semilla), e = nuevoEstado({ coef: est.coef, replicas: 3, conversaciones: 8, reparto });
  calentar(e, rng);
  const m = crearMedidor({ ttftVacio: est.cifras.ttft_vacio_s, desde: e.t });
  for (let k = 0; k < 600 / 0.5; k++) { paso(e, 0.5, rng); medir(m, e.eventos, est.coef.No); e.eventos.length = 0; }
  return m.fila / m.total;
};
const semillas = Array.from({ length: 10 }, (_, i) => i + 1);
const azarMin = Math.min(...semillas.map((s) => ventana('azar', s)));
const ocupMax = Math.max(...semillas.map((s) => ventana('menos-ocupada', s)));
ok(azarMin > porId.azar_peor.valor, `azar_peor: al azar, la mejor suerte deja ${f(azarMin * 100, 1)} % en fila (> ${porId.azar_peor.valor * 100} %)`);
ok(ocupMax < porId.ocupada_mejor.valor, `ocupada_mejor: a la menos ocupada, la peor suerte deja ${f(ocupMax * 100, 1)} % en fila (< ${porId.ocupada_mejor.valor * 100} %)`);
// determinismo: misma semilla, mismos eventos; otra semilla, otros
const huella = (s) => { const rng = azar(s), e = nuevoEstado({ coef: est.coef, replicas: 3, conversaciones: 6, reparto: 'azar' }); const ev = []; for (let k = 0; k < 200; k++) { paso(e, 0.5, rng); ev.push(...e.eventos.map((x) => `${x.tipo}${x.id}@${x.t.toFixed(6)}`)); e.eventos.length = 0; } return ev.join(','); };
ok(huella(3) === huella(3) && huella(3) !== huella(4), 'determinista: la misma semilla repite cada evento; otra semilla cambia las llegadas');
// el paso no depende del tamaño de dt: los eventos caen en su instante exacto
const conDt = (dt) => { const rng = azar(5), e = nuevoEstado({ coef: est.coef, replicas: 3, conversaciones: 4, reparto: 'azar' }); const ev = []; for (let t = 0; t < 120 - 1e-9; t += dt) { paso(e, dt, rng); ev.push(...e.eventos.map((x) => `${x.tipo}${x.id}@${x.t.toFixed(6)}`)); e.eventos.length = 0; } return ev.join(','); };
ok(conDt(0.05) === conDt(2) && conDt(2) === conDt(10), 'el resultado no depende del tamaño del paso de tiempo (×1, ×10 y ×600 ven lo mismo)');
const r = crearReloj(1);
const dts = [0, 1, 10, 600].map((v) => { r.poner(v); return r.avanzar(0.1); });
ok(dts.join() === [0, 0.1, 1, 60].map((x) => x).join() || dts.every((x, i) => cerca(x, [0, 0.1, 1, 60][i], 1e-9)), `reloj: 0.1 s reales = ${dts.map((x) => f(x, 2)).join(' / ')} s simulados con pausa, ×1, ×10 y ×600`);
r.poner(600);
ok(cerca(r.avanzar(5), 150, 1e-9), 'reloj: un salto de 5 s (pestaña oculta) se recorta a 0.25 s reales');

console.log('Tanda del p95 (200,000 llegadas)');
const lam = estatico(E.base, datos).cifras.llegadas_s;
const T = E.tanda;
for (const fila of tabla(T.filas, lam, { n: T.n, semilla: T.semilla, escribe: T.escribe_s })) {
  for (const [rep, v] of Object.entries(fila.p95)) ok(cerca(fila.p95[rep], T.filas.find((x) => x.servidor === fila.servidor).p95[rep], T.tol), `${fila.servidor}, ${rep}: ${f(v)} s (lección ${T.filas.find((x) => x.servidor === fila.servidor).p95[rep]})`);
}

console.log('El simulador contra la ficha del despacho');
for (const reto of simuladores) {
  for (const [k, hecho] of Object.entries(reto.despacho || {})) {
    if (!despacho[hecho]) { ok(false, `${reto.id}: la ficha no tiene «${hecho}»`); continue; }
    if (k === 'modelo') { ok(despacho[hecho].valor.startsWith(reto.estado.modelo), `${reto.id}: modelo «${reto.estado.modelo}» = ficha «${despacho[hecho].valor}»`); continue; }
    if (!(k in reto.estado)) continue;
    ok(numeroDe(despacho[hecho]) === reto.estado[k], `${reto.id}: ${k} = ${reto.estado[k]} (ficha, «${hecho}»: ${despacho[hecho].valor.slice(0, 40)})`);
  }
}

console.log(`\n${fallas ? '✗' : '✓'} ${bien} bien · ${fallas} mal`);
process.exit(fallas ? 1 : 0);
