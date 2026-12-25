#!/usr/bin/env node
// Las pruebas del motor contra content/banco/esperados.json:
//   - la capa estática (las calculadoras de IA Privada, vía el adaptador) da las cifras de la ficha y la lección;
//   - la capa con tiempo (paso) da el TTFT y la velocidad de la herramienta con el servidor vacío, separa los repartos
//     como dice la meta, es determinista y respeta el reloj;
//   - la tanda reproduce la tabla del p95 de la lección.
// Además revisa que cada simulador y la ficha del despacho digan lo mismo. Sale con 1 si algo falla.
//   node tools/prueba.mjs
import { cargar, json, datosCalculadora, numeroDe, numeroRef, datosCorrer, datosEnchufar, datosServir, datosCuarto, datosCaja, datosTaller, datosEscala, datosFila, datosCaminos, datosVisionSim, hechosDe } from './datos.mjs';
import * as FI from '../motor/fila.mjs';
import * as CM from '../motor/caminos.mjs';
import * as WS from '../motor/workstation.mjs';
import * as ES from '../motor/escala.mjs';
import { memoria as memPar, tiempos as tiemposPar } from '../motor/paralelo.mjs';
import * as CJ from '../motor/caja.mjs';
import * as CU from '../motor/cuarto.mjs';
import * as EL from '../motor/electrico.mjs';
import * as JM from '../motor/jetson.mjs';
import { estatico } from '../motor/estatico.mjs';
import * as DM from '../motor/dimensionar.mjs';
import { readFileSync, readdirSync, existsSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { nuevoEstado, paso, calentar, preguntar, lecturaTu, crearMedidor, medir, tumbar, memoria, BLOQUE, horasNoche } from '../motor/servidor.mjs';
import { tabla, p95, REPARTOS } from '../motor/tanda.mjs';
import { azar } from '../motor/azar.mjs';
import { crearReloj } from '../motor/reloj.mjs';
import { nuevoArmado, pendiente, necesario, hacer, deshacer, arreglar, vistaDe, encender, encenderRack, encenderJetson, encenderEnchufalo, encenderFila, encenderDgx, encenderVision, encenderCompu } from '../site/armado.js';

const { datos, despacho, casos, fichas, simuladores, equipos, esperados: E } = cargar();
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
const dts = [0, 0.1, 1, 10, 600].map((v) => { r.poner(v); return r.avanzar(0.1); });
ok(dts.every((x, i) => cerca(x, [0, 0.01, 0.1, 1, 60][i], 1e-9)), `reloj: 0.1 s reales = ${dts.map((x) => f(x, 2)).join(' / ')} s simulados con pausa, ×0.1, ×1, ×10 y ×600`);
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

console.log('«Ármala»: la torre paso a paso, sus fallas y el encendido');
{
  const eq = equipos.torre, A = eq.armado, H = Object.fromEntries(eq.hechos.map((h) => [h.id, h]));
  const sumaW = eq.energia.reduce((a, e) => a + numeroDe(H[e.hecho]) * (e.cuantas || 1), 0);
  const [oppMin, oppMax] = String(H.fuente_opp.valor).match(/\d+/g).map(Number);
  const num = { suma_w: sumaW, fuente_w: numeroDe(H[eq.fuente_w]), fuente_chica_w: numeroDe(H.fuente_chica_w), ram_bw_modulo: numeroDe(H.ram_bw_modulo), cpu_canales: numeroDe(H.cpu_canales), opp_min: oppMin, opp_max: oppMax };
  const opts = { num, post: A.post };
  const armar = (fallas = {}) => { const e = nuevoArmado(); for (const p of A.pasos) hacer(e, A.pasos, p.id, fallas[p.id]); return e; };
  ok(eq.cables.every((c) => A.pasos.some((p) => p.cable === c.id)) && A.pasos.filter((p) => p.cable).length === eq.cables.length, `cada uno de los ${eq.cables.length} cables tiene su paso, y cada paso de cable es un cable`);
  ok(A.pasos.map((p) => p.id).join() .startsWith('cpu,pasta,disipador,ram,disco,madre,fuente,gpu1,gpu2'), 'el orden real: CPU, pasta, disipador, RAM, M.2, tarjeta a sus postes, fuente, GPUs y luego los cables');
  let fuera = false; try { hacer(nuevoArmado(), A.pasos, 'disipador'); } catch (e) { fuera = true; }
  let malValor = false; try { hacer(nuevoArmado(), A.pasos, 'cpu', 'sin'); } catch (e) { malValor = true; }
  ok(fuera && malValor, 'no se puede saltar el orden ni dejar sin hacer un paso que no lo permite');
  const sano = encender(armar(), A.pasos, opts);
  ok(sano.listo && sano.arranca && !sano.alto.length && !sano.avisos.length && sano.codigos.join() === A.post.join() && Object.values(sano.giran).every(Boolean) && sano.gpus === 2,
    `armada completa: arranca, los ${A.post.length} códigos Q del manual hasta ${H[A.post[A.post.length - 1]].valor}, giran todos los ventiladores y las 2 GPUs tienen energía`);
  ok(sano.carga.pct === Math.round((100 * sumaW) / num.fuente_w) && !sano.carga.opp && sano.ram.bw === Math.round(num.cpu_canales * num.ram_bw_modulo * 10) / 10, `con la fuente de ${num.fuente_w} W: ${sano.carga.pct} % a toda carga; RAM a ${sano.ram.bw} GB/s`);
  const fan = encender(armar({ cpu_fan: 'sin' }), A.pasos, opts);
  ok(!fan.arranca && fan.alto.join() === 'fan' && !fan.giran.cpu && fan.codigos[fan.codigos.length - 1] === 'q_97', 'sin CPU_FAN: se detiene con «CPU FAN Error» y el ventilador del CPU no gira');
  const p8 = encender(armar({ pcie8b: 'sin' }), A.pasos, opts);
  ok(!p8.arranca && p8.alto.join() === 'pcie8' && !p8.luces.pcie8, 'sin el PCIE_8P(2)_PWR: el aviso del BIOS (la luz solo vigila el (1))');
  const p8a = encender(armar({ pcie8a: 'sin' }), A.pasos, opts);
  ok(p8a.alto.join() === 'pcie8' && p8a.luces.pcie8, 'sin el PCIE_8P(1)_PWR: el aviso y la luz PLUG_8PIN_PCIE');
  const medio = encender(armar({ gpu1_12v: 'medio' }), A.pasos, opts);
  ok(medio.arranca && medio.avisos.join() === 'gpu1_12v' && !medio.giran.gpu1 && medio.giran.gpu2 && medio.gpus === 1, '12V-2x6 de la GPU 1 a medio entrar: arranca, pero esa GPU no recibe energía (0 W) y su turbina no gira');
  const ram4 = encender(armar({ ram: '4bien' }), A.pasos, opts), ram4m = encender(armar({ ram: '4mal' }), A.pasos, opts);
  ok(ram4.ram.bw === sano.ram.bw / 2 && ram4.avisos.join() === 'ram_4bien' && ram4m.avisos.join() === 'ram_4mal' && ram4m.ram.fueraDeTabla, `RAM con la mitad de los módulos: ${ram4.ram.bw} GB/s en vez de ${sano.ram.bw} (y fuera de la tabla del manual si van de un lado)`);
  const chica = encender(armar({ fuente: '850' }), A.pasos, opts);
  ok(chica.arranca && chica.carga.opp && chica.carga.pct === Math.round((100 * sumaW) / num.fuente_chica_w) && chica.carga.pct >= oppMin, `fuente de ${num.fuente_chica_w} W: enciende, pero a toda carga pide el ${chica.carga.pct} % (la OPP actúa desde el ${oppMin} %)`);
  const e = armar({ cpu_fan: 'sin', pcie8a: 'sin' });
  arreglar(e, A.pasos, 'cpu_fan'); arreglar(e, A.pasos, 'pcie8a');
  const sinCorriente = nuevoArmado(); for (const p of A.pasos.slice(0, -1)) hacer(sinCorriente, A.pasos, p.id);
  const sc = encender(sinCorriente, A.pasos, opts);
  ok(encender(e, A.pasos, opts).arranca && !sc.corriente && sc.fases.join() === 'sin_corriente', 'arreglar las fallas la deja arrancar; sin el cable de corriente no pasa nada');
  const d = armar(); deshacer(d, A.pasos);
  ok(pendiente(d, A.pasos) === A.pasos.length - 1 && vistaDe(d, A.pasos).cables.corriente === 'no' && vistaDe(armar({ gpu2_12v: 'medio' }), A.pasos).cables.gpu2_12v === 'medio', 'un paso atrás desconecta lo último; la escena sabe qué quedó a medias');
}

console.log('«Ármalo»: el servidor de rack paso a paso, sus fallas y el encendido desde el BMC');
{
  const eq = equipos.rack, A = eq.armado, H = Object.fromEntries(eq.hechos.map((h) => [h.id, h]));
  const w = (id) => numeroDe(H[id]);
  const sumaW = eq.energia.reduce((a, e) => a + w(e.hecho) * (e.cuantas || 1), 0);
  const num = { suma_w: sumaW, suma_pasiva: sumaW + 2 * (w('gpu_server_w') - w('gpu_w')), gpus_w: 2 * w('gpu_w'), fuente_w: w(eq.fuente_w), fuente_w_baja: w('fuente_w_baja') };
  const opts = { num };
  // armarlo completo (lo que no hace falta se brinca solo), con las fallas que se pidan
  const armar = (fallas = {}) => { const e = nuevoArmado(); for (const p of A.pasos) if (necesario(e, p)) hacer(e, A.pasos, p.id, fallas[p.id]); return e; };
  const ids = A.pasos.map((p) => p.id);
  ok(eq.cables.every((c) => A.pasos.some((p) => p.cable === c.id)) && A.pasos.filter((p) => p.cable).length === eq.cables.length, `cada uno de los ${eq.cables.length} cables tiene su paso`);
  const antes = (a, b) => ids.indexOf(a) < ids.indexOf(b);
  ok(ids[0] === 'riel_fuera' && ids[1] === 'riel_dentro' && antes('disco', 'madre') && antes('madre', 'gpu1') && antes('gpu2', 'fuente1') && antes('fuente2', 'atx24') && antes('cha_fan_atras', 'tapa') && antes('tapa', 'al_rack') && antes('al_rack', 'corriente_a') && ids[ids.length - 1] === 'red_bmc',
    'el orden real: rieles, la tarjeta sobre la mesa, a sus postes, GPUs, fuentes, cables y ventiladores, tapa, al rack, corriente, red y BMC');
  ok(['ventiladores', 'ventiladores_atras', 'gpu1', 'entrada_a', 'corriente_b', 'red_bmc'].every((id) => A.pasos.find((p) => p.id === id).opciones || A.pasos.find((p) => p.id === id).saltar), 'cada falla se provoca en su paso');
  const sano = encenderRack(armar(), A.pasos, opts);
  ok(sano.listo && sano.arranca && !sano.avisos.length && sano.prueba === 'ok' && sano.gpus === 2 && Object.values(sano.giran).every(Boolean) && sano.fases.join().startsWith('espera,bmc,remoto,pson,sensores'),
    `armado completo: 5 V de espera, el BMC, «Power On» a distancia, giran todos los ventiladores; al caerse el circuito A la fuente 2 sola queda al ${sano.carga.una} %`);
  ok(sano.carga.una === Math.round((100 * sumaW) / num.fuente_w) && sano.carga.cada === Math.round((100 * sumaW) / (2 * num.fuente_w)) && sano.giranFin && !sano.giranFin.fuente1, `${sumaW} W: cada fuente al ${sano.carga.cada} % con las dos; tras la prueba, la fuente 1 ya no gira`);
  const una = encenderRack(armar({ corriente_b: 'sin' }), A.pasos, opts);
  ok(una.arranca && una.avisos.join() === 'una_fuente' && !una.prueba && !una.giran.fuente2, 'una sola fuente conectada: arranca sin redundancia, el BMC avisa la fuente 2 sin corriente y no hay prueba');
  const misma = encenderRack(armar({ corriente_b: 'a' }), A.pasos, opts);
  ok(misma.arranca && misma.avisos.join() === 'misma_pdu' && misma.prueba === 'misma' && Object.keys(misma.giranFin).length === 0, 'las dos a la misma PDU: arranca y el BMC no ve nada, pero al caerse el circuito A se apaga todo');
  const baja = encenderRack(armar({ entrada_a: '127' }), A.pasos, opts);
  ok(baja.arranca && baja.prueba === 'baja' && baja.avisos.join() === 'v127' && baja.carga.una > 100 && baja.carga.una === Math.round((100 * sumaW) / num.fuente_w_baja) && baja.carga.cada <= 100,
    `a 127 V: con las dos cada una al ${baja.carga.cada} %, pero sola le piden el ${baja.carga.una} % de ${num.fuente_w_baja} W y se apaga`);
  const unaBaja = encenderRack(armar({ entrada_a: '127', corriente_b: 'sin' }), A.pasos, opts);
  ok(unaBaja.avisos.join() === 'una_fuente,sobrecarga', 'una sola fuente a 127 V: sin redundancia y, a toda carga, se pasa');
  const fan = encenderRack(armar({ ventiladores: '3' }), A.pasos, opts);
  ok(fan.arranca && fan.avisos.join() === 'ventilador', 'un ventilador de la pared fuera: arranca y el BMC lo marca');
  const sinAtras = armar({ gpu1: 'pasiva', ventiladores_atras: 'no' });
  const ps = encenderRack(sinAtras, A.pasos, opts);
  ok(!('cha_fan_atras' in sinAtras.hecho) && pendiente(sinAtras, A.pasos) === -1 && ps.avisos.join() === 'pasiva_sin_aire' && ps.fases.includes('gpu_frena') && ps.fases.indexOf('gpu_frena') < ps.fases.indexOf('gpu_apaga') && ps.gpus === 0 && !ps.giran.gpu1,
    'GPUs pasivas sin los ventiladores de atrás (su cable se brinca solo): se frenan, luego se apagan');
  const psBaja = encenderRack(armar({ gpu1: 'pasiva', ventiladores_atras: 'no', entrada_a: '127' }), A.pasos, opts);
  ok(psBaja.carga.pide === sumaW - num.gpus_w && psBaja.prueba === (psBaja.carga.una > 100 ? 'baja' : 'ok'), `con las pasivas ya apagadas, la prueba cuenta sin ellas: ${psBaja.carga.pide} W`);
  const maxqSinAtras = encenderRack(armar({ ventiladores_atras: 'no' }), A.pasos, opts);
  ok(maxqSinAtras.arranca && !maxqSinAtras.avisos.length && maxqSinAtras.gpus === 2, 'con las Max-Q (turbina), sin los de atrás no pasa nada: son opcionales');
  const pas = encenderRack(armar({ gpu1: 'pasiva' }), A.pasos, opts);
  ok(pas.avisos.join() === 'pasiva' && pas.gpus === 2 && pas.carga.pide === num.suma_pasiva && pas.carga.una === Math.round((100 * num.suma_pasiva) / num.fuente_w), `pasivas con aire: funcionan, pero el servidor pide ${num.suma_pasiva} W (una fuente sola al ${pas.carga.una} %)`);
  const sinBmc = encenderRack(armar({ red_bmc: 'sin' }), A.pasos, opts);
  ok(sinBmc.arranca && sinBmc.fases.includes('sin_red_bmc') && sinBmc.fases.includes('boton') && sinBmc.avisos.join() === 'sin_red_bmc', 'sin la red del BMC: alguien va al rack a oprimir el botón');
  // arreglarlo: los ventiladores de atrás se ponen y su cable queda conectado; luego, las Max-Q
  arreglar(sinAtras, A.pasos, 'ventiladores_atras');
  const ar1 = encenderRack(sinAtras, A.pasos, opts);
  arreglar(sinAtras, A.pasos, 'gpu1');
  ok(sinAtras.hecho.cha_fan_atras === 'ok' && ar1.avisos.join() === 'pasiva' && !encenderRack(sinAtras, A.pasos, opts).avisos.length, '«Arréglalo»: los de atrás (con su cable) y luego las Max-Q: todo bien');
  const todas = armar({ corriente_b: 'sin', entrada_a: '127', ventiladores: '3', gpu1: 'pasiva', ventiladores_atras: 'no', red_bmc: 'sin' });
  const r0 = encenderRack(todas, A.pasos, opts), vistas = new Set();
  let vueltas = 0;
  for (let r = r0; r.avisos.length && vueltas < 6; r = encenderRack(todas, A.pasos, opts), vueltas++) for (const k of r.avisos) { vistas.add(k); for (const id of A.fallas[k]) arreglar(todas, A.pasos, id); }
  ok(r0.avisos.length >= 4 && !encenderRack(todas, A.pasos, opts).avisos.length, `todas las fallas a la vez: con «Arréglalo» queda bien en ${vueltas} encendidos (${[...vistas].join(', ')})`);
  const sc = nuevoArmado(); for (const p of A.pasos) { if (p.id === 'corriente_a') break; if (necesario(sc, p)) hacer(sc, A.pasos, p.id); }
  ok(encenderRack(sc, A.pasos, opts).fases.join() === 'sin_corriente', 'sin los cables de corriente no pasa nada');
  const v = vistaDe(armar({ corriente_b: 'a' }), A.pasos);
  ok(v.cables.corriente_b === 'si' && v.hecho.corriente_b === 'a' && v.piezas.ventiladores_atras === 'si' && vistaDe(armar({ ventiladores_atras: 'no' }), A.pasos).cables.cha_fan_atras === 'no', 'la escena sabe a qué PDU va la fuente 2 y que los de atrás no se pusieron');
}

console.log('«Ármala»: la Jetson el primer día, sus fallas y cómo arranca (la guía de JetPack 7.2.1)');
{
  const eq = equipos.jetson, A = eq.armado;
  const armar = (fallas = {}) => { const e = nuevoArmado(); for (const p of A.pasos) if (necesario(e, p)) hacer(e, A.pasos, p.id, fallas[p.id]); return e; };
  const enc = (fallas) => encenderJetson(armar(fallas), A.pasos);
  const ids = A.pasos.map((p) => p.id), antes = (a, b) => ids.indexOf(a) < ids.indexOf(b);
  ok(eq.cables.every((c) => A.pasos.some((p) => p.cable === c.id)) && A.pasos.filter((p) => p.cable).length === eq.cables.length, `cada uno de los ${eq.cables.length} cables tiene su paso`);
  ok(antes('modulo', 'disipador') && antes('disipador', 'ventilador') && antes('nvme', 'memoria') && antes('microsd', 'memoria') && antes('video', 'memoria') && antes('teclado_usb', 'memoria') && ids[ids.length - 1] === 'corriente',
    'el orden de la guía: el disco antes del instalador, el monitor y el teclado antes, y la corriente al final (la prende sola)');
  const sano = enc();
  ok(sano.arranca && sano.destino === 'nvme' && !sano.alto.length && !sano.avisos.length && sano.fases.join() === 'luz,logo,instalador,capsula,instala_nvme,oem,escritorio' && sano.giran.ventilador && sano.giranFin.pantalla,
    `armada completa: ${sano.fases.join(' → ')}`);
  const sd = enc({ nvme: 'sin' });
  ok(sd.arranca && sd.destino === 'microsd' && sd.avisos.join() === 'sin_nvme', 'sin NVMe: se instala en la microSD y avisa que los modelos cargan lento');
  ok(enc({ nvme: 'sin', microsd: 'medio' }).alto.join() === 'sin_destino' && enc({ nvme: 'sin', microsd: 'sin' }).alto.join() === 'sin_destino' && enc({ microsd: 'sin' }).destino === 'nvme',
    'sin NVMe y con la microSD a medias (o sin ella) el instalador no ve un disco; con el NVMe, la microSD sobra');
  const u = enc({ corriente: 'usbc' });
  ok(!u.corriente && u.alto.join() === 'usbc' && !u.giran.luz && vistaDe(armar({ corriente: 'usbc' }), A.pasos).hecho.corriente === 'usbc', 'un cargador por el USB-C: no prende (es solo de datos)');
  const fw = enc({ modulo: 'viejo' });
  ok(fw.alto.join() === 'firmware_viejo' && fw.fases.join() === 'luz,logo,firmware_viejo' && !fw.arranca && !fw.giranFin.pantalla, 'con el firmware viejo de fábrica el instalador no arranca');
  ok(enc({ memoria: 'copiada' }).alto.join() === 'usb_copiada' && enc({ memoria: 'sin' }).alto.join() === 'sin_instalador', 'el ISO copiado como archivo, o sin la memoria USB: no hay de dónde arrancar');
  const tc = enc({ teclado_usb: 'sin' });
  ok(tc.alto.join() === 'sin_teclado' && tc.fases.includes('capsula_sin') && !tc.arranca, 'sin teclado nadie presiona «Y» y la instalación falla');
  ok(enc({ video: 'sin' }).alto.join() === 'sin_monitor' && !enc({ video: 'sin' }).giranFin.pantalla, 'sin monitor no hay cómo instalar');
  const f3 = enc({ ventilador: 'sin', red: 'sin' });
  ok(f3.arranca && f3.avisos.join() === 'sin_ventilador,sin_red' && !f3.giran.ventilador, 'sin ventilador y sin cable de red: arranca, con sus dos avisos');
  // todas las fallas a la vez: «Arréglalo» hasta que queda bien
  const todas = armar({ modulo: 'viejo', ventilador: 'sin', nvme: 'sin', microsd: 'medio', video: 'sin', teclado_usb: 'sin', memoria: 'copiada', red: 'sin', corriente: 'usbc' });
  let vueltas = 0; const vistas = new Set();
  for (let r = encenderJetson(todas, A.pasos); (r.alto.length || r.avisos.length) && vueltas < 12; r = encenderJetson(todas, A.pasos), vueltas++) for (const k of [...r.alto, ...r.avisos]) { vistas.add(k); for (const id of A.fallas[k]) arreglar(todas, A.pasos, id); }
  const fin = encenderJetson(todas, A.pasos);
  ok(fin.arranca && !fin.avisos.length && vistas.size === Object.keys(A.fallas).length - 1, `todas las fallas a la vez: con «Arréglalo» queda bien en ${vueltas} arranques (${[...vistas].join(', ')})`);
  ok(Object.keys(A.fallas).every((k) => A.fallas[k].every((id) => A.pasos.find((p) => p.id === id))), 'cada falla se arregla en un paso que existe');
}

console.log('«Ármala»: Tu compu (plan «Ármalo a mano», fase 8): el orden real, el encendido y una falla por conector');
{
  const eq = equipos['tu-compu'], A = eq.armado, Dc = datosCaja(eq, datos.gpus, null), Hc = Object.fromEntries(eq.hechos.map((h) => [h.id, h]));
  const TXc = { es: json('content', 'textos', 'es.json').simuladores['tu-compu'].armado, en: json('content', 'textos', 'en.json').simuladores['tu-compu'].armado };
  const numDe = (g) => ({ fuente_chica_w: numeroDe(Hc.fuente_chica_w), ram_bw: numeroDe(Hc.ddr5_bw), sistema_w: Dc.equipos[g].sistema_w, pcie_x16: Dc.equipos[g].pcie.x16, pcie_x4: Dc.equipos[g].pcie.x4 });
  const armar = (fallas = {}) => { const e = nuevoArmado(); for (const p of A.pasos) if (necesario(e, p)) hacer(e, A.pasos, p.id, fallas[p.id]); return e; };
  const enc = (fallas, g = 'rtx-2060') => encenderCompu(armar(fallas), A.pasos, { num: numDe(g), post: A.post });
  const ids = A.pasos.map((p) => p.id), antes = (a, b) => ids.indexOf(a) < ids.indexOf(b);
  ok(eq.cables.every((c) => A.pasos.some((p) => p.cable === c.id)) && A.pasos.filter((p) => p.cable).length === eq.cables.length, `cada uno de los ${eq.cables.length} cables tiene su paso`);
  ok(antes('cpu', 'pasta') && antes('pasta', 'disipador') && antes('disipador', 'ram') && antes('nvme', 'tarjeta') && antes('tarjeta', 'fuente') && antes('fuente', 'gpu')
    && A.pasos.filter((p) => p.cable).every((p) => antes('gpu', p.id)) && ids[ids.length - 1] === 'corriente',
    'el orden real: la tarjeta madre se arma afuera (CPU, pasta, disipador, RAM, disco), luego entra; la fuente y la tarjeta de video; los cables; la corriente al final');
  ok(A.pasos.every((p) => (p.manual && p.manual.doc && p.manual.pagina) || p.sin_manual) && A.pasos.filter((p) => p.sin_manual).map((p) => p.id).join() === 'pasta',
    'cada paso cita la página de su manual; solo la pasta no (la trae puesta el disipador, sin página que lo diga)');
  const sano = enc();
  ok(sano.arranca && !sano.alto.length && !sano.avisos.length && sano.fases.join() === 'espera,boton,pson,pwrok,post,sistema' && sano.codigos.join() === A.post.join() && sano.giran.cpu && sano.giran.cha && sano.giran.gpu,
    `armada completa: ${sano.fases.join(' → ')}; las cuatro luces Q-LED pasan`);
  const a24 = enc({ atx24: 'sin' }), bt = enc({ f_panel: 'sin' });
  ok(a24.alto.join() === 'atx24' && a24.fases.includes('sin_atx') && !a24.arranca && !a24.fases.includes('pson'), 'sin el ATX de 24 pines: no hay 5 V de espera ni PS_ON, el botón no hace nada');
  ok(bt.alto.join() === 'boton' && bt.fases.includes('sin_boton') && !bt.fases.includes('pson'), 'sin el cable del panel: oprimes el botón y no pasa nada (la tarjeta no trae botón propio)');
  const ep = enc({ eps: 'sin' }), gc = enc({ gpu_corriente: 'sin' }), fa = enc({ cpu_fan: 'sin' });
  ok(ep.alto.join() === 'eps' && ep.codigos[ep.codigos.length - 1] === 'qled_cpu' && !ep.arranca, 'sin el EPS: se queda prendida la luz CPU');
  ok(gc.alto.join() === 'gpu_corriente' && gc.codigos[gc.codigos.length - 1] === 'qled_vga' && !gc.giran.gpu && !gc.arranca, 'sin la corriente de la tarjeta de video: la luz VGA y sus ventiladores quietos');
  ok(fa.alto.join() === 'fan' && fa.fases.includes('fan_error') && !fa.giran.cpu && !fa.arranca, 'sin el ventilador en CPU_FAN: «CPU FAN Error» y el BIOS se detiene');
  const ch = enc({ cha_fan: 'sin' });
  ok(ch.arranca && ch.avisos.join() === 'cha_fan' && !ch.giran.cha, 'sin los ventiladores del gabinete: arranca, y avisa que nadie mueve el aire');
  const r1 = enc({ ram: 'un_canal' }), x4 = enc({ gpu: 'x4' });
  ok(r1.arranca && r1.avisos.join() === 'ram_un_canal' && cerca(Number(r1.cifras.ram_mitad) * 2, Number(r1.cifras.ram_bw), 0.11), `la RAM en un solo canal: ${r1.cifras.ram_mitad} GB/s en vez de ${r1.cifras.ram_bw}`);
  ok(x4.arranca && x4.avisos.join() === 'ranura_x4' && cerca(Number(x4.cifras.x4) * 4, Number(x4.cifras.x16), 0.45), `la tarjeta en la ranura de abajo: ${x4.cifras.x4} GB/s en vez de ${x4.cifras.x16} (x4 contra x16)`);
  const ch60 = enc({ fuente: 'chica' }, 'rtx-2060'), ch90 = enc({ fuente: 'chica' }, 'rtx-4090');
  ok(!ch60.avisos.length && ch90.arranca && ch90.avisos.join() === 'fuente_chica' && ch90.carga.pide > ch90.carga.da,
    `la RM650e alcanza para la 2060 (${numDe('rtx-2060').sistema_w} W) y no para la 4090 (${numDe('rtx-4090').sistema_w} W): arranca y avisa`);
  ok(Object.keys(A.gpus).sort().join() === Object.keys(Dc.equipos).sort().join() && ['rtx-2060', 'rtx-3060'].every((g) => A.gpus[g].sin.fuente.includes('chica')) && ['rtx-4090', 'rtx-5090'].every((g) => !A.gpus[g].sin)
    && Object.keys(A.gpus).every((g) => TXc.es.gpus[g] && TXc.en.gpus[g]), 'cada tarjeta de «Córrele un modelo» tiene su fuente y su cable; con la 2060 y la 3060 la «fuente chica» ya es la buena (no se ofrece)');
  // todas las fallas a la vez (con la 4090): «Arréglalo» hasta que queda bien
  const todas = armar({ ram: 'un_canal', fuente: 'chica', gpu: 'x4', eps: 'sin', gpu_corriente: 'sin', cpu_fan: 'sin', cha_fan: 'sin', f_panel: 'sin', atx24: 'sin' });
  let vueltas = 0; const vistas = new Set();
  const encT = () => encenderCompu(todas, A.pasos, { num: numDe('rtx-4090'), post: A.post });
  for (let r = encT(); (r.alto.length || r.avisos.length) && vueltas < 12; r = encT(), vueltas++) for (const k of [...r.alto, ...r.avisos]) { vistas.add(k); for (const id of A.fallas[k]) arreglar(todas, A.pasos, id); }
  ok(encT().arranca && !encT().avisos.length && vistas.size === Object.keys(A.fallas).length, `todas las fallas a la vez: con «Arréglalo» queda bien en ${vueltas} arranques (${[...vistas].join(', ')})`);
  // cada fase, cada alto y cada aviso tienen su texto en los dos idiomas
  const fases = new Set([sano, a24, bt, ep, gc, fa, ch, encenderCompu((() => { const e = armar(); delete e.hecho.corriente; return e; })(), A.pasos, { num: numDe('rtx-2060'), post: A.post })].flatMap((r) => r.fases));
  ok(['es', 'en'].every((L) => [...fases].every((f) => TXc[L].encendido.fases[f]) && Object.keys(A.fallas).every((k) => TXc[L].encendido.alto[k] || TXc[L].encendido.avisos[k])), `cada fase (${fases.size}) y cada falla tienen su texto en español y en inglés`);
}

console.log('«Córrele un modelo»: la Jetson (motor/jetson.mjs contra los hechos de jetson.json)');
{
  const J = datosCorrer(equipos.jetson), H = Object.fromEntries(equipos.jetson.hechos.map((h) => [h.id, h]));
  const base = { ...J.inicial };
  const est = (o) => ({ ...base, ...o });
  // 1. ninguna medición de NVIDIA pasa su techo (si pasara, los bits o los bytes leídos estarían mal)
  for (const m of J.medidas) { const t = JM.techo(J, { jetson: m.jetson, modelo: m.modelo, formato: m.formato, contexto: Math.min(...J.contextos) }); ok(m.tok_s <= t, `${m.hecho}: ${m.tok_s} tokens/s ≤ techo ${t.toFixed(2)} (${Math.round((100 * m.tok_s) / t)} %)`); }
  // 2. con el contexto más chico, la velocidad que escribe la pantalla es la medida, tal cual
  const r3 = JM.correr(J, est({ jetson: 'nano', modelo: 'l3b', formato: 'int4', escritorio: true }));
  ok(r3.memoria.cabe && r3.velocidad.fuente === 'medido' && r3.velocidad.tok_s === numeroDe(H.med_nano_l3b), `el 3B en INT4 en la Orin Nano Super cabe y escribe a ${r3.velocidad.tok_s} tokens/s, lo medido por NVIDIA`);
  const rc = JM.correr(J, est({ jetson: 'nano', modelo: 'l3b', formato: 'int4', contexto: Math.max(...J.contextos) }));
  ok(rc.velocidad.fuente === 'ajustado' && rc.velocidad.tok_s < r3.velocidad.tok_s, `con más contexto se lee más KV: ${rc.velocidad.tok_s.toFixed(1)} < ${r3.velocidad.tok_s} tokens/s`);
  // 3. los pesos: parámetros × bits ÷ 8 (el 8B en FP16 pesa 2 bytes por parámetro)
  ok(cerca(JM.pesosGB(J.modelos.l8b, J.formatos.fp16), (numeroDe(H.l8b_params) * 2) / 1e9, 1e-9), `Llama 3.1 8B en FP16: ${JM.pesosGB(J.modelos.l8b, J.formatos.fp16).toFixed(2)} GB = 2 bytes por parámetro`);
  // 4. «8 GB no son 8 GB»: el sistema (de la medición de JetPack 7.2) y el escritorio (Jetson AI Lab)
  const sis = numeroDe(H.sistema_mem) - (numeroDe(H.sistema_disponible) * 1024) / 1e9;
  ok(cerca(J.jetsons.nano.sistema_gb, sis, 1e-9) && cerca(J.jetsons.nano.escritorio_gb, numeroDe(H.escritorio_mb) / 1000, 1e-9), `sistema ${sis.toFixed(3)} GB y escritorio ${J.jetsons.nano.escritorio_gb} GB, de sus hechos`);
  const solo = Object.keys(J.modelos).flatMap((m) => J.contextos.map((c) => ({ m, c }))).filter(({ m, c }) => !JM.memoria(J, est({ jetson: 'nano', modelo: m, formato: 'int4', escritorio: true, contexto: c })).cabe && JM.memoria(J, est({ jetson: 'nano', modelo: m, formato: 'int4', escritorio: false, contexto: c })).cabe);
  ok(solo.length > 0, `la meta «8 GB no son 8 GB» se puede cumplir: ${solo.map(({ m, c }) => `${m} con ${c}`).join(', ')}`);
  ok(!JM.memoria(J, est({ jetson: 'nano', modelo: 'g9b', formato: 'fp16' })).cabe, 'Gemma 2 9B en FP16 no cabe en la Orin Nano Super');
  // 5. el disco: la microSD tarda sd_vs_nvme veces más
  const sd = JM.carga(J, { modelo: 'l8b', formato: 'int4', almacen: 'microsd' }).segundos, nv = JM.carga(J, { modelo: 'l8b', formato: 'int4', almacen: 'nvme' }).segundos;
  ok(cerca(sd / nv, J.almacenes.nvme.mbs / J.almacenes.microsd.mbs, 1e-9) && sd > 30, `el 8B en INT4: ${sd.toFixed(1)} s desde la microSD contra ${nv.toFixed(2)} s desde el NVMe`);
  // 6. las Jetson sin mediciones propias usan la eficiencia de las Orin, y una más grande escribe más rápido
  const agx = JM.correr(J, est({ jetson: 'agx', modelo: 'l8b' })), thor = JM.correr(J, est({ jetson: 'thor', modelo: 'l8b' }));
  ok(agx.velocidad.fuente === 'estimado_otras' && thor.velocidad.tok_s > agx.velocidad.tok_s && agx.velocidad.tok_s > JM.correr(J, est({ jetson: 'nano', modelo: 'l8b' })).velocidad.tok_s, `el 8B: Orin Nano < AGX Orin (${agx.velocidad.tok_s.toFixed(1)}) < Thor (${thor.velocidad.tok_s.toFixed(1)}) tokens/s`);
  // 7. apilar: la memoria se suma, el techo no sube; y un modelo que no cabe en una sí cabe en varias
  const a1 = JM.apilar(J, { jetson: 'nano', n: 1, modelo: 'q32b', formato: 'int4', contexto: base.contexto }), a4 = JM.apilar(J, { jetson: 'nano', n: 4, modelo: 'q32b', formato: 'int4', contexto: base.contexto });
  ok(!a1.cabe && a4.cabe && a4.memoriaTotal === 4 * a1.memoriaTotal && a4.techo === a1.techo, `Qwen3 32B: no cabe en una Orin Nano, sí en cuatro; el techo se queda en ${a4.techo.toFixed(1)} tokens/s`);
  ok(cerca(a1.veces, numeroDe(H.nano_bw) / (numeroDe(H.nano_red) / 8), 1e-9), `el cable de la Orin Nano es ${Math.round(a1.veces)} veces más lento que su memoria`);
  ok(JM.apilar(J, { jetson: 'agx', n: 4, modelo: 'l405b', formato: 'int4', contexto: base.contexto }).cabe && !JM.apilar(J, { jetson: 'thor', n: 1, modelo: 'l405b', formato: 'int4', contexto: base.contexto }).cabe, 'Llama 3.1 405B en INT4 no cabe en una Thor y sí en cuatro AGX Orin');
}

console.log('«Enchúfalo»: el banco eléctrico (motor/electrico.mjs contra los hechos de enchufalo.json)');
{
  const eq = equipos.enchufalo, D = datosEnchufar(eq), X = Object.fromEntries(E.enchufalo.map((x) => [x.id, x]));
  const H = Object.fromEntries(eq.hechos.map((h) => [h.id, h]));
  const esp = (id, y) => ok(cerca(y, X[id].valor, X[id].tol), `${id}: ${f(y, 2)} ${X[id].unidad} (esperado ${X[id].valor} ± ${X[id].tol}) · ${X[id].fuente}`);
  const L = D.leccion, aL = (w) => w / (L.v * D.fp);
  esp('leccion_a_pico', aL(L.pico));
  esp('leccion_pct_reposo', (100 * aL(L.reposo)) / L.breaker); esp('leccion_pct_uso', (100 * aL(L.uso)) / L.breaker); esp('leccion_pct_pico', (100 * aL(L.pico)) / L.breaker);
  const suma = eq.energia.reduce((a, e) => a + numeroDe(H[e.hecho]) * (e.cuantas || 1), 0);
  esp('servidor_pico_w', EL.cargaServidor(D, { gpus: 'server', carga: 'pico' }).total);
  ok(cerca(EL.cargaServidor(D, { gpus: 'server', carga: 'pico' }).total, suma, 1e-9), `el pico es la suma del presupuesto de energía de la página (${suma} W)`);
  const c = (est) => EL.conectar(D, est);
  const ofi = c({ instalacion: 'pared', gpus: 'server', carga: 'oficina' }).circuitos[0], pico = c({ instalacion: 'pared', gpus: 'server', carga: 'pico' }).circuitos[0];
  esp('pared_oficina_pct', ofi.pct); esp('pared_pico_pct', pico.pct);
  ok(!ofi.regla && !Number.isFinite(EL.tiempoDisparo(D, ofi.veces, ofi.curva).medio), 'oficina en la pared: rompe la regla del 80 % y la curva no lo bota nunca');
  // la curva: cada banda con su mínimo antes que su máximo, más rápida con más corriente, y dentro de lo que pide UL 489
  for (const [k, cu] of Object.entries(D.curvas)) {
    const P = cu.puntos, inf = (x) => (x == null ? Infinity : x);
    ok(P.every((p) => p.min_s <= inf(p.max_s)) && P.every((p, i) => !i || (p.min_s < P[i - 1].min_s && inf(p.max_s) <= inf(P[i - 1].max_s))) && cu.instantaneo[0] < cu.instantaneo[1], `${k}: cada banda en orden y más rápida con más corriente`);
    ok(inf(P.find((p) => p.veces === 1.35).max_s) <= 3600 && inf(P.find((p) => p.veces === 2).max_s) <= 120, `${k}: a 135 % se bota en menos de una hora y a 200 % en menos de 2 min (UL 489)`);
    ok(!Number.isFinite(EL.tiempoDisparo(D, 1, k).max) && EL.tiempoDisparo(D, cu.instantaneo[1] + 1, k).max === 0, `${k}: al 100 % no se bota nunca; arriba de su banda magnética, al instante`);
  }
  // en el pico, el contacto de pared se bota dentro de la banda de su curva, sin importar el tamaño del paso
  const botar = (dt) => { const b = EL.nuevoBanco({ instalacion: 'pared', gpus: 'server', carga: 'pico' }); for (let k = 0; k < 4000 && !b.botados.pared; k++) EL.paso(D, b, dt); return b.eventos.find((e) => e.tipo === 'botado'); };
  const td = EL.tiempoDisparo(D, pico.veces, pico.curva), e1 = botar(0.1), e2 = botar(150);
  ok(e1 && e1.t >= td.min && e1.t <= td.max && cerca(e1.t, td.medio, 0.11), `pico en la pared: se bota a los ${f(e1.t / 60, 1)} min (la banda: ${f(td.min, 0)} s a ${f(td.max / 60, 1)} min)`);
  ok(e2 && cerca(e1.t, e2.t, 0.11), 'el instante del disparo no depende del tamaño del paso (×1 y ×600 ven lo mismo)');
  const b0 = EL.nuevoBanco({ instalacion: 'pared', gpus: 'server', carga: 'pico' }); for (let k = 0; k < 40 && !b0.botados.pared; k++) EL.paso(D, b0, 30);
  ok(b0.apagado && b0.porque === 'sin_luz', 'al botarse el breaker del contacto, el servidor se queda sin luz');
  // la mitad del camino a una corriente y la otra mitad a otra (regla de Miner)
  const bm = EL.nuevoBanco({ instalacion: 'pared', gpus: 'server', carga: 'pico' }); EL.paso(D, bm, td.medio / 2);
  bm.carga = 'oficina'; EL.paso(D, bm, 3600); const quedo = bm.calor.pared;
  ok(quedo === 0 && !bm.botados.pared, 'si la corriente baja de lo que aguanta el breaker, el conteo vuelve a cero y no se bota');
  // la redundancia: a 127 V es de mentira, a 220 V aguanta
  ok(EL.aguantaSinUno(D, { instalacion: 'ab127', gpus: 'server', carga: 'oficina' }) === false && EL.aguantaSinUno(D, { instalacion: 'ab127', gpus: 'server', carga: 'reposo' }) === true, 'dos circuitos de 127 V: en reposo aguanta sin uno; en oficina, la fuente que queda no alcanza');
  ok(['reposo', 'oficina', 'pico'].every((k) => EL.aguantaSinUno(D, { instalacion: 'ab220', gpus: 'server', carga: k })), 'dos circuitos de 220 V: aguanta sin uno en reposo, oficina y pico');
  const br = EL.nuevoBanco({ instalacion: 'ab127', gpus: 'server', carga: 'pico' }); EL.tumbar(D, br, 'a');
  const ap = br.eventos.find((e) => e.tipo === 'apagado');
  ok(br.apagado && br.porque === 'fuente' && ap && cerca(ap.pide, (100 * EL.cargaServidor(D, br).total) / D.fuente_w[127], 1e-9), `a 127 V, sin el circuito A: la fuente B tendría que dar el ${f(ap.pide, 0)} % y se apaga`);
  const b2 = EL.nuevoBanco({ instalacion: 'ab220', gpus: 'server', carga: 'pico' }); EL.tumbar(D, b2, 'a'); const r2 = EL.conectar(D, b2);
  ok(!b2.apagado && r2.fuentes[1].pct < 100 && r2.circuitos[1].regla, `a 220 V, sin el circuito A: la fuente B queda al ${f(r2.fuentes[1].pct, 0)} % y su circuito al ${f(r2.circuitos[1].pct, 0)} %, dentro de la regla`);
  ok(!EL.prender(D, br).prendido && (EL.tumbar(D, br, 'a', false), EL.prender(D, br).prendido), 'sin el circuito A no prende; al subirlo, prende');
  // cada número de la página sale de un hecho: los marcadores de la curva y las PDU con su clavija
  ok(['curva_qo115', 'curva_qo120', 'curva_qo220', 'pdu_modelo', 'nom_125', 'regla_80', 'ul489_135'].every((id) => H[id] && H[id].fuente), 'las curvas, la PDU, la NOM y UL 489 tienen su fuente');
}

console.log('«Conéctalo»: el banco eléctrico armado paso a paso, sus fallas y el encendido (con motor/electrico.mjs)');
{
  const eq = equipos.enchufalo, A = eq.armado, D = datosEnchufar(eq), H = Object.fromEntries(eq.hechos.map((h) => [h.id, h]));
  const tA = json('content', 'textos', 'es.json').simuladores.enchufalo.armado;
  const num = { D, gpus: D.inicial.gpus, multi_a: numeroDe(H[A.multi_a]), nombres: tA.nombres, linea: tA.linea };
  const opts = { num, motor: EL };
  const prender = (e) => encenderEnchufalo(e, A.pasos, opts);
  // conectarlo completo (lo que no hace falta se brinca solo), con las fallas que se pidan
  const armar = (fallas = {}) => { const e = nuevoArmado(); for (const p of A.pasos) if (necesario(e, p)) hacer(e, A.pasos, p.id, fallas[p.id]); return e; };
  const ids = A.pasos.map((p) => p.id), antes = (a, b) => ids.indexOf(a) < ids.indexOf(b);
  // (fase 7 de «Ármalo a mano»: APC pide enchufar la PDU a la pared al final, ya montada y con todo conectado: hoja de seguridad 990-3433J, p. 1)
  ok(ids[0] === 'breaker_a' && antes('circuito_a', 'contacto_a') && antes('contacto_b', 'pdu_a') && antes('pdu_b', 'corriente_1') && antes('corriente_1', 'corriente_2') && antes('corriente_2', 'entrada_a') && antes('entrada_a', 'entrada_b'),
    'el orden real: breaker, cable y contacto (el electricista), luego las PDU, las fuentes a sus PDU y al final cada PDU a su contacto (APC, 990-3433J)');
  ok(eq.cables.every((c) => A.pasos.some((p) => p.cable === c.id) || A.ya_estan.includes(c.id)), 'cada cable tiene su paso, salvo los que ya estaban en el cuarto');
  const sano = armar();
  ok(['pdu_a', 'corriente_2'].every((id) => id in sano.hecho) && !('directo_1' in sano.hecho) && !('pared_1' in sano.hecho) && pendiente(sano, A.pasos) === -1, 'a 220 V: los pasos de 127 V y de la pared se brincan solos');
  const r = prender(sano);
  const sinA = EL.conectar(D, { instalacion: 'ab220', gpus: D.inicial.gpus, carga: 'pico', caidos: { a: true } });
  ok(r.arranca && !r.alto.length && !r.avisos.length && r.prueba === 'ok' && r.fases.join() === 'breakers,luz,reposo,oficina,pico,prueba,prueba_ok', `bien conectado a 220 V: reposo, oficina y pico sin botarse; sin el circuito A la fuente 2 queda al ${r.cifras.sola_pct} %`);
  ok(r.cifras.w_pico === EL.cargaServidor(D, { gpus: D.inicial.gpus, carga: 'pico' }).total.toLocaleString('en-US', { maximumFractionDigits: 0 }) && r.cifras.sola_pct === Math.round(sinA.fuentes[1].pide).toLocaleString('en-US') && /circuito A: [\d.]+ A \(\d+ %\) · circuito B/.test(r.cifras.lin_pico), 'las cifras del encendido son las del banco (motor/electrico.mjs)');
  ok(r.porFase.pico.circuitos.a.vivo && r.porFase.prueba_ok && !r.porFase.prueba_ok.circuitos.a.vivo && r.porFase.prueba_ok.prendido && r.giranFin.caido === 'a', 'la escena recibe cada fase: el pico con los dos circuitos y la prueba sin el A');
  // la pared: se bota en el pico, dentro de la banda de la curva del QO115
  const pared = prender(armar({ breaker_a: 'pared' }));
  const pPico = EL.conectar(D, { instalacion: 'pared', gpus: D.inicial.gpus, carga: 'pico' }).circuitos[0], td = EL.tiempoDisparo(D, pPico.veces, pPico.curva);
  ok(pared.alto.join() === 'pared' && pared.botado === 'pared' && pared.fases.includes('se_bota') && pared.fases[pared.fases.length - 1] === 'apagado' && !pared.prueba && Object.keys(armar({ breaker_a: 'pared' }).hecho).join() === 'breaker_a,pared_1,pared_2',
    `sin electricista: tres pasos, y en el pico el contacto de pared se bota (${pared.cifras.bota_pct} %, entre ${pared.cifras.bota_min} y ${pared.cifras.bota_max})`);
  ok(Number.isFinite(td.medio) && pared.giranFin.botado === 'pared' && !pared.giranFin.prendido, 'al botarse, la escena lo ve: el breaker con su banderita y el servidor apagado');
  const multi = prender(armar({ breaker_a: 'pared', pared_1: 'multi' }));
  const aMulti = EL.cargaServidor(D, { gpus: D.inicial.gpus, carga: 'pico' }).total / (D.instalaciones.pared.v * D.fp);
  ok(multi.avisos.includes('multi') && multi.alto.join() === 'pared' && multi.cifras.multi_pct === Math.round((100 * aMulti) / num.multi_a).toLocaleString('en-US'), `con un multicontacto: el mismo breaker se bota, y por él pasan ${multi.cifras.multi_a} A (${multi.cifras.multi_pct} % de lo que aguanta)`);
  const paredUna = prender(armar({ breaker_a: 'pared', pared_2: 'sin' }));
  ok(paredUna.alto.join() === 'sobrecarga' && paredUna.fases.includes('fuente_corta') && !paredUna.fases.includes('pico') && paredUna.avisos.includes('una_fuente'), 'una sola fuente en la pared: en el pico su protección la corta antes de que se bote el breaker');
  // a 127 V: redundancia de mentira
  const baja = prender(armar({ breaker_a: '127' }));
  ok(baja.arranca && baja.prueba === 'baja' && baja.avisos.join() === 'v127' && ['directo_1', 'directo_2'].every((id) => id in armar({ breaker_a: '127' }).hecho) && !('pdu_a' in armar({ breaker_a: '127' }).hecho),
    `a 127 V: sin PDU, cada fuente a su 5-20R; con las dos va bien, pero sin el circuito A la fuente 2 sola tendría que dar el ${baja.cifras.sola_pct} % y se apaga`);
  const bajaUna = prender(armar({ breaker_a: '127', directo_2: 'sin' }));
  ok(bajaUna.alto.join() === 'sobrecarga' && bajaUna.avisos.join() === 'una_fuente', 'una sola fuente a 127 V: no alcanza en cuanto el servidor trabaja');
  // la redundancia de mentira a 220 V: el contacto B del circuito A, o las dos fuentes a la PDU A
  const mismo = prender(armar({ breaker_b: 'mismo' }));
  ok(mismo.prueba === 'misma' && mismo.avisos.join() === 'mismo_circuito' && 'circuito_b' in armar({ breaker_b: 'mismo' }).hecho, 'el contacto B colgado del circuito A: todo funciona hasta que se cae el A, y se apaga todo');
  const pdu = prender(armar({ corriente_2: 'a' }));
  ok(pdu.prueba === 'misma' && pdu.avisos.join() === 'misma_pdu', 'las dos fuentes a la PDU A: al caerse el circuito A se apagan juntas');
  const una = prender(armar({ corriente_2: 'sin' }));
  ok(una.arranca && una.avisos.join() === 'una_fuente' && !una.prueba && !una.alto.length, 'una sola fuente a 220 V: aguanta el pico, pero sin redundancia (y sin prueba)');
  const delgado = prender(armar({ circuito_a: '14' }));
  ok(delgado.prueba === 'ok' && delgado.avisos.join() === 'awg14', 'cable 14 AWG en el breaker de 20 A: funciona, y el aviso lo dice (240-4(d))');
  // «Arréglalo» hasta que queda bien: de la pared con multicontacto y una fuente, a 220 V con todo
  const todas = armar({ breaker_a: 'pared', pared_1: 'multi', pared_2: 'sin' });
  const vistas = new Set();
  let vueltas = 0, rr = prender(todas);
  for (; (rr.avisos.length || rr.alto.length) && vueltas < 8; rr = prender(todas), vueltas++) for (const k of [...rr.alto, ...rr.avisos]) { vistas.add(k); for (const id of A.fallas[k]) arreglar(todas, A.pasos, id); }
  ok(!rr.avisos.length && !rr.alto.length && rr.prueba === 'ok' && todas.hecho.breaker_a === '220' && pendiente(todas, A.pasos) === -1, `de la pared a 220 V con «Arréglalo»: ${vueltas} encendidos (${[...vistas].join(', ')})`);
  const v = vistaDe(todas, A.pasos);
  ok(v.cables.pared_1 === 'no' && v.cables.corriente_2 === 'si' && v.piezas.pdu_a === 'ok', 'lo de la pared ya no se ve después de arreglarlo, aunque se haya hecho');
  // los intentos que no entran: el paso sigue pendiente
  ok(A.pasos.find((p) => p.id === 'entrada_a').intentos.includes('l630') && A.pasos.find((p) => p.id === 'corriente_1').intentos.includes('c515') && Object.values(A.intentos).every((it) => it.en === 'contacto_a'), 'la L6-30P y la 5-15P rebotan en el contacto A');
  ok(['nema_distintas', 'nom_400_8', 'nom_400_7', 'nom_210_21_b1', 'nom_240_15', 'multi_modelo', 'multi_a', 'multi_w'].every((id) => H[id] && H[id].fuente && /2026-12-(03|10)/.test(H[id].nota || '')), 'los hechos nuevos de «Conéctalo» tienen su fuente y su fecha (multi_modelo, revisado otra vez en la fase 9 de «Ármalo a mano»)');
}

console.log('«El servidor del despacho»: las opciones, la memoria en bloques, la fila, la caída y el expediente');
{
  const sim = simuladores.find((x) => x.id === 'servidor-despacho');
  const D = datosServir(sim, datos, despacho, { estatico, p95, REPARTOS });
  const X = E.despacho;
  const int = (x) => Math.round(x).toLocaleString('en-US');
  // la tabla del p95 del caso del despacho (A–D, al azar y por turno), con el motor de esta app
  for (const x of X.p95) for (const [r, v] of Object.entries(x.p95)) ok(cerca(D.p95[x.opcion][r][0], v, X.tol_p95), `p95 ${x.opcion} ${r}: ${f(D.p95[x.opcion][r][0], 3)} s (caso del despacho: ${v} s)`);
  ok(D.p95.C.turno[1] === null && D.p95.P.azar[1] === null, 'con una sola GPU caída no queda servicio (C y el piloto)');
  // la memoria de cada GPU: la reserva del KV cache de la herramienta y la recortada del Dojo
  const A = D.opciones.A, C = D.opciones.C;
  ok(cerca(A.kv_tokens, X.kv_l40s.valor, X.kv_l40s.tol), `reserva del KV cache en una L40S: ${A.kv_tokens} tokens (${X.kv_l40s.fuente})`);
  ok(cerca(A.kv_tokens_rec, X.kv_l40s_recortada.valor, X.kv_l40s_recortada.tol), `recortada a ${D.util_recortada}: ${A.kv_tokens_rec} tokens (${X.kv_l40s_recortada.fuente})`);
  ok(A.kv_tokens_rec < D.max_seqs * (D.prompt + D.respuesta) && C.kv_tokens_rec > D.max_seqs * (D.prompt + D.respuesta), `recortada: ${D.max_seqs} conversaciones no caben en una L40S y sí en una Server Edition`);
  ok(A.kv_tokens_rec < D.contexto.largo && A.kv_tokens >= D.contexto.largo, `con ${D.contexto.largo} de contexto y la memoria recortada, vLLM no arranca en una L40S; con la de la herramienta, sí`);
  ok(cerca((D.expediente_min * A.kv_token_b) / 1e9, X.exp_kv[0], 0.05) && cerca((D.expediente * A.kv_token_b) / 1e9, X.exp_kv[1], 0.05), `el expediente: ${f((D.expediente_min * A.kv_token_b) / 1e9, 2)}–${f((D.expediente * A.kv_token_b) / 1e9, 2)} GB de KV (${X.exp_kv_fuente})`);
  // la ley de Little con una GPU caída: lo de la lección de seguridad
  const cap = (o, n) => (o.rapidas * n * 3600) / D.duracion_s;
  ok(cerca(cap(A, A.copias - 1), X.cap_caida_a, 0.5) && cerca(cap(D.opciones.B, D.opciones.B.copias - 1), X.cap_caida_b, 0.5) && cerca(D.demanda_h, X.demanda_h, 0.01), `una GPU caída: A ${int(cap(A, 2))} < ${int(D.demanda_h)} preguntas por hora; B ${int(cap(D.opciones.B, 3))} (seguridad.md)`);
  // solo una combinación cumple la promesa con todas las GPUs
  const cumplen = Object.keys(D.opciones).flatMap((o) => Object.keys(D.repartos).filter((r) => D.p95[o][r][0] <= D.ttft_meta).map((r) => `${o} ${r}`));
  ok(cumplen.length && cumplen.every((x) => x.startsWith('D ')) && !cumplen.includes('D azar'), `la meta «La promesa» solo se cumple con D por turno o viendo la fila (${cumplen.join(', ')})`);
  // el motor: lo que hace cada falla
  const servidor = (op, { reparto = 'turno', carga = 'ocho', mem = 'ficha', ctx = 'ficha', semilla = 1 } = {}) => {
    const o = D.opciones[op], rng = azar(semilla);
    const e = nuevoEstado({ coef: o.coef, replicas: o.copias, conversaciones: carga === 'pico' ? 1 : D.max_seqs + (carga === 'nueve' ? 1 : 0) + 1, reparto, presupuesto: D.presupuesto, maxSeqs: D.max_seqs,
      pausa: [D.pausa, D.pausa], llegadas: carga === 'pico' ? D.lam : 0, kvTokens: mem === 'ficha' ? o.kv_tokens : o.kv_tokens_rec, maxModelLen: D.contexto[ctx] });
    return { e, rng, o };
  };
  const corre = (S, min) => { const m = { tot: 0, rap: 0, pre: 0, fila: 0, llega: new Map(), primer: new Map(), perdidas: 0, rechazos: [] }; for (let k = 0; k < min * 120; k++) { paso(S.e, 0.5, S.rng); for (const ev of S.e.eventos) {
    if (ev.tipo === 'llega') { const r = S.e.replicas[ev.replica]; if (r.corriendo.length >= D.max_seqs && r.libres * BLOQUE >= D.prompt + D.respuesta) m.fila++; }
    if (ev.tipo === 'primer') m.primer.set(ev.id, ev.t);
    if (ev.tipo === 'fin' && m.primer.has(ev.id)) { m.tot++; if ((D.respuesta - 1) / (ev.t - m.primer.get(ev.id)) >= D.vel_meta) m.rap++; }
    if (ev.tipo === 'preempt') m.pre++; if (ev.tipo === 'perdida') m.perdidas++; if (ev.tipo === 'rechazo') m.rechazos.push(ev.porque); } S.e.eventos.length = 0; } return m; };
  const veinte = (op, reparto) => { const S = servidor(op, { reparto }); calentar(S.e, S.rng); const m = corre(S, D.ventana_min); return m.rap / m.tot; };
  ok(veinte('D', 'turno') >= D.umbral && veinte('B', 'turno') >= D.umbral, `«${D.vel_meta} para cada quien»: con D o B por turno, el ${f(veinte('D', 'turno') * 100, 0)} % va rápido`);
  ok(veinte('C', 'turno') < D.umbral && veinte('P', 'turno') < D.umbral, `con ${D.max_seqs} a la vez en una sola GPU no se cumple (C: ${f(veinte('C', 'turno') * 100, 0)} %, el piloto: ${f(veinte('P', 'turno') * 100, 0)} %): caben, pero no van rápido`);
  { const S = servidor('P', { carga: 'nueve' }); calentar(S.e, S.rng); const m = corre(S, 5); ok(m.fila > 0 && m.pre === 0, `«La novena espera»: con ${D.max_seqs + 1} a la vez en una L40S, ${m.fila} preguntas esperan con memoria libre, sin preemption`); }
  { const S = servidor('P', { mem: 'recortada' }); calentar(S.e, S.rng); const m = corre(S, 5); const S2 = servidor('P'); calentar(S2.e, S2.rng); const m2 = corre(S2, 5);
    ok(m.pre > 0 && m2.pre === 0, `memoria recortada en una L40S con ${D.max_seqs} a la vez: ${m.pre} preemptions; con la de la herramienta, ${m2.pre}`); }
  { const S = servidor('A', { reparto: 'turno', carga: 'pico' }); calentar(S.e, S.rng); while (!S.e.replicas[0].corriendo.length) paso(S.e, 0.5, S.rng); S.e.eventos.length = 0;
    const antes = S.e.replicas[0].corriendo.length + S.e.replicas[0].espera.length;
    tumbar(S.e, 0, true, S.rng); const ev = S.e.eventos.filter((x) => x.tipo === 'perdida').length; S.e.eventos.length = 0;
    const m = corre(S, 10);
    ok(ev === antes && memoria(S.e.replicas[0]).usados === 0 && S.e.replicas[0].corriendo.length === 0 && m.tot > 0, `una GPU caída: se pierden sus ${antes} preguntas a medias y las nuevas van a las otras dos (${m.tot} respuestas en 10 min)`); }
  { const S = servidor('A', { carga: 'pico' }); calentar(S.e, S.rng); const p = preguntar(S.e, S.rng, D.expediente);
    ok(p.rechazo === 'contexto' && S.e.eventos.some((x) => x.tipo === 'rechazo'), `el expediente con ${D.contexto.ficha} de contexto: rechazado antes de llegar a una GPU (400)`);
    const L = servidor('A', { carga: 'pico', ctx: 'largo', reparto: 'turno' }); calentar(L.e, L.rng); const q = preguntar(L.e, L.rng, D.expediente);
    let maxKv = 0; while (q.primer === null) { paso(L.e, 0.5, L.rng); maxKv = Math.max(maxKv, memoria(L.e.replicas[q.replica]).tokens); }
    const tpre = estatico({ ...sim.estado, gpu: 'l40s', prompt: D.expediente }, datos).sizing.tpre;
    ok(q.primer - q.llegada >= tpre * 0.95 && maxKv >= D.expediente, `con ${D.contexto.largo}: entra, tarda ${f(q.primer - q.llegada, 1)} s en leerse (la herramienta: ${f(tpre, 1)} s sola) y su GPU llega a ${maxKv} tokens de KV en uso`); }
  // determinista también con llegadas abiertas y la caída
  const huellaS = (s) => { const S = servidor('D', { carga: 'pico', reparto: 'azar', semilla: s }); const out = []; for (let k = 0; k < 400; k++) { if (k === 100) tumbar(S.e, 0, true, S.rng); paso(S.e, 0.5, S.rng); out.push(...S.e.eventos.map((x) => `${x.tipo}${x.id || ''}@${x.t.toFixed(6)}`)); S.e.eventos.length = 0; } return out.join('|'); };
  ok(huellaS(3) === huellaS(3) && huellaS(3) !== huellaS(4), 'determinista con llegadas abiertas y una GPU caída');
  ok(['contexto_largo', 'qwen_nativo', 'vllm_util', 'vllm_recompute', 'litellm_omision', 'l40s_ficha', 'server_ficha', 'madre_x8'].every((id) => { const h = sim.hechos.find((x) => x.id === id); return h && h.fuente && /2026-12-03/.test(h.nota || ''); }), 'los hechos nuevos del despacho tienen su fuente y su fecha');
}

console.log('«El cuarto»: el calor como banda, el UPS con la tabla del fabricante, el apagón, el N+1 y la BMC');
{
  const sim = simuladores.find((x) => x.id === 'el-cuarto');
  const D = datosCuarto(sim, equipos.enchufalo, EL);
  const X = E.cuarto, S = CU.sala(D);
  // la cota de la lección: solo el aire
  for (const x of X.sube) { const v = (x.w / S.C) * 60; ok(cerca(v, x.valor, x.tol), `solo el aire, ${x.w} W: ${f(v, 2)} °C por minuto (${x.fuente})`); }
  for (const x of X.util) { const v = CU.utilMinisplit(D, x.t); ok(cerca(v, x.valor, x.tol), `un minisplit de ${x.t} t saca ${f(v, 0)} W (${x.fuente})`); }
  // los watts del servidor del simulador son los del banco eléctrico de «Enchúfalo»
  const DE = datosEnchufar(equipos.enchufalo);
  ok(D.cargas.every((c) => D.servidores.server[c] === EL.cargaServidor(DE, { gpus: 'server', carga: c }).total), `el servidor del simulador pide lo mismo que en «Enchúfalo»: ${D.cargas.map((c) => `${c} ${f(D.servidores.server[c], 0)} W`).join(', ')}`);
  // la tabla del UPS: en sus puntos da sus minutos, y entre ellos baja con la carga
  const T = D.ups.tabla;
  ok(T.every(([w, m]) => cerca(CU.autonomiaMin(D, w), m, 1e-9)), `el UPS da los minutos de la tabla en cada punto (${T.map(([w, m]) => `${w} W → ${m} min`).join(', ')})`);
  ok([600, 1000, 1794, 2500, 3500].every((w, i, a) => i === 0 || CU.autonomiaMin(D, w) < CU.autonomiaMin(D, a[i - 1])), 'entre los puntos, más carga da menos minutos');
  // la banda: la orilla lenta nunca va arriba de la rápida, y las dos arrancan en la temperatura fija
  const corre = (est, hasta, antes) => { const m = CU.nuevoCuarto(D, est); if (antes) antes(m); CU.paso(D, est, m, hasta); return m; };
  const base = { servidor: 'leccion', carga: 'pico', aire: 'edificio', ups: 'senal', bmc: 'vlan', sensor: true, arranque: true };
  { const m = CU.nuevoCuarto(D, base); let bienB = true; for (let k = 0; k < 600; k++) { CU.paso(D, base, m, 60); if (m.temp.lo > m.temp.hi + 1e-9) bienB = false; } ok(bienB, 'la orilla lenta nunca pasa a la rápida'); }
  // el aire del edificio: a las 19:00 del viernes se apaga y empieza a subir
  { const m = corre(base, 3600 - 60); ok(m.temp.hi === D.temp.inicio && m.temp.lo === D.temp.inicio, `con el aire del edificio prendido se queda en ${D.temp.inicio} °C hasta las ${D.horario.cierra}:00`);
    CU.paso(D, base, m, 120); ok(m.temp.hi > D.temp.inicio && m.eventos.some((e) => e.tipo === 'edificio_apaga'), 'a las 19:00 se apaga el aire del edificio y sube la temperatura'); }
  { const m = corre(base, D.fin_s); const techo = CU.techoLento(D, D.servidores.leccion.pico + D.otros_w);
    ok(cerca(m.temp.lo, techo, 0.01), `sin aire todo el fin de semana, la orilla lenta se queda en ${f(techo, 1)} °C (paredes que no se calientan)`);
    ok(m.temp.hi === D.temp.tarjeta_max.leccion && CU.throttling(D, base, m) === 'posible', `y la rápida se pasa de lo que aguanta la L40S (${D.temp.tarjeta_max.leccion} °C): puede haber throttling`);
    ok(m.fin && m.eventos.some((e) => e.tipo === 'lunes'), `el fin de semana dura ${D.fin_s / 3600} h simuladas y termina el lunes`);
    ok(m.eventos.some((e) => e.tipo === 'alerta'), 'con sensor, la alerta sale al pasar lo recomendado'); }
  { const m = corre({ ...base, sensor: false }, 2 * 3600); ok(!m.eventos.some((e) => e.tipo === 'alerta'), 'sin sensor no hay alerta: el throttling es silencioso'); }
  // los tiempos de la tabla (tiempoA) coinciden con el motor
  { const neto = D.servidores.leccion.pico + D.otros_w, r = CU.tiempoA(D, neto, D.temp.reco_max);
    const est = { ...base, aire: 'uno' }; const m = CU.nuevoCuarto(D, { ...base, aire: 'uno' }); m.roto[0] = true;
    let tHi = null, tLo = null; while (m.t < 3600 && (tHi === null || tLo === null)) { CU.paso(D, est, m, 1); if (tHi === null && m.temp.hi > D.temp.reco_max) tHi = m.t; if (tLo === null && m.temp.lo > D.temp.reco_max) tLo = m.t; }
    ok(Math.abs(tHi - r.hi) <= 6 && Math.abs(tLo - r.lo) <= 6, `sin aire pasa de ${D.temp.reco_max} °C entre ${f(r.hi, 0)} y ${f(r.lo, 0)} s, como la tabla (motor: ${tHi} y ${tLo} s)`); }
  // dos minisplits de 2 t: aguantan el pico de la lección, y con uno descompuesto también (N+1)
  { const est = { ...base, aire: 'dos' }; const m = corre(est, D.fin_s, (x) => { x.roto[0] = true; }); ok(m.max.hi <= D.temp.reco_max && m.servidor === 'prendido', `con dos de ${D.aires.dos.minisplits[0]} t y uno descompuesto, el pico de la lección pasa el fin de semana a ${f(m.max.hi, 1)} °C`); }
  // el de 1 t no alcanza el pico de la lección: falta calor por sacar
  { const b = CU.balance(D, { ...base, aire: 'uno' }, CU.nuevoCuarto(D, { ...base, aire: 'uno' })); ok(b.saca < b.entra, `el minisplit de 1 t saca ${f(b.saca, 0)} W contra ${f(b.entra, 0)} W que entran`); }
  // el apagón: sin UPS, de golpe; sin señal, de golpe cuando se acaba la batería; con señal, bien a los minutos de MINUTES
  const apagon = (ups, carga = 'pico', servidor = 'server') => { const est = { ...base, aire: 'dos', ups, carga, servidor }; const m = CU.nuevoCuarto(D, est); CU.paso(D, est, m, 600); CU.cortarLuz(D, est, m, true); const t0 = m.t; CU.paso(D, est, m, 3 * 3600); const ev = m.eventos.find((e) => ['apagado_bien', 'golpe_bateria', 'golpe_sin_ups'].includes(e.tipo)); return { m, ev, dur: ev ? (ev.t - t0) / 60 : null, min: CU.autonomiaMin(D, D.servidores[servidor][carga]) }; };
  { const r = apagon('no'); ok(r.m.servidor === 'golpe' && r.dur === 0, 'sin UPS: el apagón apaga el servidor de golpe, al instante'); }
  { const r = apagon('sin_senal'); ok(r.m.servidor === 'golpe' && r.ev.tipo === 'golpe_bateria' && Math.abs(r.dur - r.min) < 0.2, `UPS sin señal: sigue ${f(r.dur, 1)} min y se apaga de golpe (la tabla: ${f(r.min, 1)} min)`); }
  { const r = apagon('senal'); ok(r.m.servidor === 'apagado_bien' && Math.abs(r.dur - (r.min - D.ups.apagar_min)) < 0.2, `UPS con señal: se apaga bien a los ${f(r.dur, 1)} min, cuando le quedan ${D.ups.apagar_min} min`); }
  { const r = apagon('senal', 'pico', 'leccion'); ok(r.m.servidor === 'apagado_bien' && r.min > D.ups.apagar_min && r.min < 60, `el servidor de la lección en el pico: ${f(r.min, 1)} min de UPS, minutos y no horas`); }
  // al volver la luz: sin arranque automático, los minisplits se quedan apagados y se calienta
  { const est = { ...base, aire: 'dos', arranque: false, carga: 'reposo' }; const m = CU.nuevoCuarto(D, est); CU.cortarLuz(D, est, m, true); CU.paso(D, est, m, 60); CU.cortarLuz(D, est, m, false);
    ok(m.encendido.every((x) => !x) && m.eventos.some((e) => e.tipo === 'vuelve_sin_arranque'), 'sin arranque automático, al volver la luz los minisplits se quedan apagados');
    const est2 = { ...est, arranque: true }, m2 = CU.nuevoCuarto(D, est2); CU.cortarLuz(D, est2, m2, true); CU.cortarLuz(D, est2, m2, false); ok(m2.encendido.every(Boolean), 'con arranque automático, vuelven solos'); }
  // la BMC
  ok(CU.escanear(D, { bmc: 'internet' }) === 'expuesta' && CU.escanear(D, { bmc: 'vlan' }) === 'cerrada' && CU.escanear(D, { bmc: 'oficina' }) === 'oficina', 'quien busca BMCs en internet encuentra la de IP pública, no la de la VLAN de gestión');
  // determinista y sin depender del tamaño del paso (a un paso de 5 s)
  const huellaC = (dt) => { const est = { ...base, aire: 'uno' }; const m = CU.nuevoCuarto(D, est); for (let t = 0; t < 4 * 3600; t += dt) CU.paso(D, est, m, dt); return [m.temp.hi, m.temp.lo].map((x) => x.toFixed(6)).join(); };
  ok(huellaC(5) === huellaC(60) && huellaC(60) === huellaC(900), 'el mismo resultado con pasos de 5 s, 1 min y 15 min (×3600)');
  ok(sim.hechos.filter((h) => !['sala_largo', 'sala_ancho', 'sala_alto', 'rho_aire', 'cp_aire', 'tonelada_w', 'k_confort', 'minisplit_chico', 'minisplit_grande', 'temp_fija', 'hora_abre', 'hora_cierra'].includes(h.id)).every((h) => h.fuente && /^https:/.test(h.fuente)), 'cada hecho del cuarto tiene su fuente');
}

console.log('«Los 6 casos»: cada caso contra los números de su ficha');
{
  const MOTOR = { nuevoEstado, paso, azar };
  const datosDe = (id) => { const sim = simuladores.find((x) => x.id === id); return { sim, F: fichas[sim.ficha], D: datosServir(sim, datos, fichas[sim.ficha], { estatico, p95, REPARTOS, motor: MOTOR }, casos.hechos) }; };
  const n = (F, ref) => numeroRef(F, ref, 'prueba');
  // el índice: cada caso apunta a un simulador que existe, y el despacho es el simulador 8
  ok(casos.orden.length === 6 && casos.orden.every((c) => simuladores.some((s) => s.id === c.sim) && fichas[c.id]) && casos.orden[0].sim === 'servidor-despacho', 'los 6 casos tienen su simulador y su ficha (el despacho es el simulador 8)');
  ok(simuladores.filter((s) => s.caso).every((s) => s.equipo === 'rack' && s.escena === 'despacho' && s.sin_armado), 'los cinco casos nuevos van sobre el mismo chasis (el rack) y la misma escena');
  // los hechos comunes: con fuente y la fecha de la revisión
  ok(casos.hechos.filter((h) => h.id !== 'horas_mes').every((h) => /^https:/.test(h.fuente || '')) && casos.hechos.filter((h) => /^(renta|colocation)/.test(h.id) && h.id !== 'renta_mx').every((h) => /2026-12-03/.test(h.nota)), 'los precios de renta y de colocation tienen fuente y la fecha de la revisión (2026-12-03)');

  // la clínica: las cuentas de su lección y el p95 de su simulación
  { const { sim, D, F } = datosDe('caso-clinica');
    ok(cerca(D.opciones.C.tpre, 1.39, 0.005) && cerca(D.opciones.A.tpre, 3.84, 0.005), `clínica: lee un expediente típico en ${f(D.opciones.C.tpre, 2)} s (Server Edition) y ${f(D.opciones.A.tpre, 2)} s (L40S en INT4), como la ficha («${F.prefill.valor.slice(0, 60)}…»)`);
    ok(D.opciones.C.rapidas === n(F, 'capacidad') && D.opciones.A.rapidas === n(F, { hecho: 'capacidad', tras: 'tokens); ' }), `clínica: ${D.opciones.C.rapidas} lugares por Server Edition y ${D.opciones.A.rapidas} por L40S en INT4 (ficha)`);
    ok(cerca(D.lam * D.opciones.C.duracion_s, n(F, 'a_la_vez'), 0.05), `clínica: ${f(D.lam * D.opciones.C.duracion_s, 2)} resúmenes abiertos a la vez en el pico (ficha: ${F.a_la_vez.valor})`);
    const cumplen = Object.keys(D.opciones).filter((o) => D.p95[o]['menos-ocupada'][0] <= D.ttft_meta);
    ok(cumplen.join() === 'C,D' && D.p95.D['menos-ocupada'][1] <= D.ttft_meta && D.p95.C['menos-ocupada'][1] === null, `clínica: solo las Server Edition cumplen ${D.ttft_meta} s (${cumplen.join(', ')}); D sigue cumpliendo con una caída, C se queda sin servicio`);
    ok(D.expediente === n(F, sim.servir.largo) && D.opciones.D.kv_tokens > D.expediente, `clínica: el expediente del p95 (${D.expediente} tokens) cabe en la reserva de una Server Edition`); }

  // la fábrica: la Thor descartada, el calor y las dos opciones de su lección
  { const { sim, D, F } = datosDe('caso-fabrica');
    ok(cerca(D.opciones.B.tpre, 0.54, 0.005) && cerca(D.opciones.A.tpre, 0.56, 0.005) && D.opciones.B.rapidas === n(F, { hecho: 'sizing', tras: 'caben ' }) && D.opciones.A.rapidas === n(F, { hecho: 'sizing', tras: 'el 27B y ' }), `fábrica: primer token ${f(D.opciones.A.tpre, 2)} s (A) y ${f(D.opciones.B.tpre, 2)} s (B); ${D.opciones.B.rapidas} lugares por L40S y ${D.opciones.A.rapidas} por L4, como su ficha`);
    ok(cerca(D.lam * D.opciones.B.duracion_s, n(F, { hecho: 'sizing', tras: '(' }), 0.005), `fábrica: ${f(D.lam * D.opciones.B.duracion_s, 2)} conversaciones a la vez en el pico (ficha: ${F.sizing.valor.slice(0, 60)}…)`);
    ok(D.opciones.T.descartada && D.opciones.T.copias === 0, 'fábrica: la Jetson AGX Thor está descartada (no se arma)');
    const thor = numeroDe(equipos.jetson.hechos.find((h) => h.id === sim.servir.opciones.find((o) => o.id === 'T').techo.hecho));
    ok(thor / D.opciones.B.pesos_gb < D.vel_meta, `fábrica: el techo de la Thor con el 27B, ${f(thor / D.opciones.B.pesos_gb, 1)} tokens/s, queda abajo de los ${D.vel_meta} que se piden`);
    ok(D.calor === 2 && cerca(D.opciones.B.tpre_calor, 2 * D.opciones.B.tpre, 1e-9) && D.opciones.B.coef_calor.B === D.opciones.B.coef.B, 'fábrica: con el throttling, el reloj de los núcleos a la mitad dobla el prefill; la memoria no cambia'); }

  // gobierno: la L40S no llega a 20 tokens/s; la Server Edition sí
  { const { D, F } = datosDe('caso-gobierno');
    ok(cerca(D.lam, 0.071, 0.0005) && cerca(D.opciones.B.tpre, 0.68, 0.005) && cerca(D.opciones.A.tpre, 0.93, 0.005), `gobierno: λ ${f(D.lam, 3)}/s, primer token ${f(D.opciones.A.tpre, 2)} s (L40S) y ${f(D.opciones.B.tpre, 2)} s (Server Edition), como su ficha`);
    ok(D.opciones.A.tok_s_sola < D.vel_meta && D.opciones.A.rapidas === 0 && D.opciones.B.rapidas === n(F, { hecho: 'sizing', tras: 'atiende ' }), `gobierno: la L40S escribe a ${f(D.opciones.A.tok_s_sola, 1)} tokens/s, abajo de ${D.vel_meta}: 0 lugares; la Server Edition, ${D.opciones.B.rapidas}`);
    const rapidas = (op) => { const o = D.opciones[op], rng = azar(3); const e = nuevoEstado({ coef: o.coef, replicas: o.copias, conversaciones: D.max_seqs + 1, reparto: 'turno', presupuesto: D.presupuesto, maxSeqs: D.max_seqs, pausa: [0, 0] });
      let t = 0, r = 0; const pr = new Map(); paso(e, 60, rng); e.eventos.length = 0; paso(e, 300, rng); for (const ev of e.eventos) { if (ev.tipo === 'primer') pr.set(ev.id, ev.t); if (ev.tipo === 'fin' && pr.has(ev.id)) { t++; if ((D.respuesta - 1) / (ev.t - pr.get(ev.id)) >= D.vel_meta) r++; } } return r / t; };
    const ra = rapidas('A'), rb = rapidas('B');
    ok(ra < D.umbral && rb >= D.umbral, `gobierno, ${D.max_seqs} a la vez (motor): ${f(ra * 100, 0)} % rápidas con A, ${f(rb * 100, 0)} % con B (las metas «Por poco» y «${D.vel_meta} para cada quien»)`); }

  // la startup: el vecino ruidoso en el motor, y su tabla
  { const { D, F } = datosDe('caso-saas');
    ok(D.opciones.D.rapidas === n(F, 'capacidad') && cerca(D.lam * D.opciones.D.duracion_s, n(F, 'a_la_vez'), 0.05), `startup: ${D.opciones.D.rapidas} lugares por tarjeta y ${f(D.lam * D.opciones.D.duracion_s, 2)} a la vez en el pico (ficha)`);
    const espera = (tope, semilla = 5) => { const o = D.opciones.D, rng = azar(semilla); const t = D.vecino.topes.find((x) => x.id === tope);
      const e = nuevoEstado({ coef: o.coef, replicas: o.copias, conversaciones: 1, reparto: 'menos-ocupada', presupuesto: D.presupuesto, maxSeqs: D.max_seqs, llegadas: D.lam, vecino: t.n ? { n: t.n, prompt: D.vecino.prompt, salida: D.vecino.salida } : null });
      const ll = new Map(), w = []; paso(e, 60, rng); e.eventos.length = 0; paso(e, 600, rng);
      for (const ev of e.eventos) { if (ev.tipo === 'llega' && !ev.vecino) ll.set(ev.id, ev.t); if (ev.tipo === 'primer' && ll.has(ev.id)) { w.push(ev.t - ll.get(ev.id)); ll.delete(ev.id); } }
      for (const t0 of ll.values()) w.push(e.t - t0);     // (las que siguen sin primer token cuentan lo que llevan esperando)
      w.sort((a, b) => a - b); return w[Math.floor(w.length * 0.95)]; };
    const sin = espera('sin'), t4 = espera('t4'), golpe = espera('golpe');
    ok(sin <= D.ttft_meta && t4 <= D.ttft_meta && golpe > 10 * D.ttft_meta, `startup, 10 min en el motor: TTFT p95 de los demás ${f(sin, 2)} s sin vecino, ${f(t4, 2)} s con tope de ${D.vecino.topes.find((x) => x.id === 't4').n}, ${f(golpe, 0)} s con los ${D.vecino.topes.find((x) => x.id === 'golpe').n} de golpe`);
    ok(D.vecino.topes.find((x) => x.id === 'golpe').espera_p95 > 60 * D.ttft_meta && D.vecino.topes.find((x) => x.id === 't4').espera_p95 + D.opciones.D.tpre <= D.ttft_meta, 'startup: la tabla de su simulación (vecino.py) dice lo mismo: de golpe, minutos; con tope de 4, nada'); }

  // la financiera: las horas de la noche contra la tabla de su ficha
  { const { D, F } = datosDe('caso-financiera');
    const L = D.lote, tabla = { A: ['2 L40S ', 0], B: ['4 L40S ', 0], C: ['1 Server Edition ', 0], D: ['2 Server Edition ', 0] };
    for (const [op, [tras]] of Object.entries(tabla)) { const o = D.opciones[op], h = horasNoche(L, o.gpu, o.copias, 0, 1), fi = n(F, { hecho: 'opciones_ventana', tras });
      ok(cerca(h, fi, 0.06 * fi), `financiera ${op}: ${f(h, 2)} h un día normal con la cota baja (ficha: ${fi} h, ± 6 %)`); }
    ok(cerca(L.llamadas / L.por_gpu.l40s.llamadas_h, n(F, 'horas_llm'), 0.06 * n(F, 'horas_llm')), `financiera: el motor resume el día en ${f(L.llamadas / L.por_gpu.l40s.llamadas_h, 2)} h de una L40S (ficha: ${F.horas_llm.valor.slice(0, 40)}…)`);
    ok(horasNoche(L, 'l40s', 2, 0, L.factor_pico) > L.ventana_h && horasNoche(L, 'l40s', 4, 0, L.factor_pico) <= L.ventana_h && horasNoche(L, 'l40s', 3, 0, 1) <= L.ventana_h, `financiera: el día pico no cabe con A y sí con B; con una de las 4 caída, un día normal cabe (metas «El día pico» y «Una de menos»)`); }

  // las tres preguntas: el costo por persona sale de la ficha, la renta y la colocation de los hechos comunes
  { const { sim, D, F } = datosDe('caso-clinica');
    const mes = n(F, sim.cuentas.mes.D), U = n(F, sim.cuentas.usuarios);
    ok(cerca(mes / U, 3101 / 60, 0.01), `clínica, D: ${f(mes, 0)} US$ al mes entre ${U} médicos = ${f(mes / U, 2)} por médico`);
    const H = Object.fromEntries(casos.hechos.map((h) => [h.id, h]));
    ok(cerca(D.opciones.D.copias * numeroDe(H.horas_mes) * numeroDe(H.renta_server), 2 * 730 * 3.36312, 1e-6), 'rentar dos Server Edition en AWS todo el mes: tarjetas × 730 h × la renta por hora'); }
}

console.log('«Tu compu» y «La caja de memoria unificada» (motor/caja.mjs contra los hechos de su equipo)');
{
  const D = datosCaja(equipos['tu-compu'], datos.gpus, null), U = datosCaja(equipos['memoria-unificada'], datos.gpus, null);
  const H = Object.fromEntries(equipos['tu-compu'].hechos.map((h) => [h.id, h]));
  const nH = (id) => numeroDe(H[id]);
  const e = (o) => ({ ...D.inicial, ...o });
  const vel = (o) => CJ.correr(D, e(o)).escribir;
  // 1. cada máquina escribe por debajo de su techo con el modelo de referencia (eficiencia < 1), y la 2060 sale de la SUPER
  for (const [id, x] of [...Object.entries(D.equipos), ...Object.entries(U.equipos)]) { const bw = x.unificada ? x.mem_bw : x.vram_bw, ef = CJ.eficiencia(x.tg, bw, D.ref.gb); ok(ef > 0 && ef < 1, `${id}: ${f(x.tg, 2)} tokens/s con ${f(D.ref.gb, 2)} GB y ${bw} GB/s = ${Math.round(100 * ef)} % del techo`); }
  ok(cerca(D.equipos['rtx-2060'].tg, nH('s2060_tg') * nH('rtx2060_bw') / nH('s2060_bw'), 1e-9) && !D.equipos['rtx-2060'].medido, `la RTX 2060 se estima con la 2060 SUPER: ${f(D.equipos['rtx-2060'].tg, 2)} tokens/s (60.04 × 336 ÷ 448)`);
  ok(cerca(D.ref.gb, 3.56 * 1.073741824, 1e-9) && D.ref.params === 6.74, 'el modelo de referencia: 3.56 GiB y 6.74 B, de la fila de llama-bench');
  ok(D.formatos.q8.k > 1 && U.formatos.q2k.k < 1, `cada formato a su paso (README de llama-quantize): Q8_0 aprovecha ${f(D.formatos.q8.k, 2)}×, Q2_K ${f(U.formatos.q2k.k, 2)}× lo de Q4_K_M`);
  // 2. el 8B en Q4_K_M cabe completo en la 2060 con 4,096 de contexto y no con 8,192
  ok(CJ.correr(D, e({ contexto: 4096 })).arranca.ok && !CJ.correr(D, e({ contexto: 8192, so: 'linux' })).arranca.ok, 'Llama 3.1 8B Q4_K_M completo en la RTX 2060: cabe con 4,096 de contexto, no con 8,192 (meta «Todo en la VRAM»)');
  // 3. el offload: menos capas en la tarjeta, más lento; la cadena va al paso del más lento
  const L = D.modelos.l8b.capas, serie = [L, 24, L / 2, 8, 0].map((n) => vel({ capas: n }).tok_s);
  ok(serie.every((v, i) => i === 0 || v < serie[i - 1]), `offload del 8B en la 2060 con DDR4: ${serie.map((v) => f(v, 1)).join(' → ')} tokens/s`);
  const md = CJ.mitad(D, e({}));
  ok(md && md.capas_ram < L / 2, `con ${md.capas_ram} de ${L} capas en la RAM ya va a la mitad (meta «La mitad con poquitas»)`);
  ok(vel({ capas: L / 2, ram: 'ddr5' }).tok_s > vel({ capas: L / 2, ram: 'ddr4' }).tok_s, 'con DDR5 el offload va más rápido que con DDR4');
  // 4. el derrame de Windows: no truena, se arrastra; en Linux no arranca; offload honesto es más rápido que el derrame
  const w = CJ.correr(D, e({ formato: 'q8', so: 'windows' })), lx = CJ.correr(D, e({ formato: 'q8', so: 'linux' }));
  let mejor = null; for (let n = L; n >= 0 && !mejor; n--) { const r = CJ.correr(D, e({ formato: 'q8', so: 'linux', capas: n })); if (r.arranca.ok) mejor = r; }
  ok(w.arranca.ok && w.arranca.derrama && !lx.arranca.ok && lx.arranca.por === 'vram' && w.escribir.tok_s < mejor.escribir.tok_s, `8B en Q8_0 en la 2060: Windows derrama ${f(w.memoria.derrame, 2)} GB y escribe a ${f(w.escribir.tok_s, 1)}; Linux no arranca; con ${mejor.memoria.n} capas en la tarjeta, ${f(mejor.escribir.tok_s, 1)} (meta «No truena, se arrastra»)`);
  // 5. -np reparte el contexto: con 8,192 y -np 4, 2,048 por lugar (lo del Dojo) y el prompt del despacho regresa 400
  const r4 = CJ.correr(D, e({ contexto: 8192, np: 4, prompt: D.prompts.largo })), r1 = CJ.correr(D, e({ contexto: 8192, np: 1, prompt: D.prompts.largo, capas: 24 }));
  ok(r4.lugar.porLugar === 2048 && !r4.lugar.cabe && r4.leer === null && r1.lugar.cabe && r1.leer, '-np 4 con -c 8192: 2,048 tokens por lugar y HTTP 400 con el prompt del despacho; con -np 1 sí lee (meta «El 400»)');
  // 6. la ranura x4: escribir no cambia con todo en la tarjeta; cargar (ya en caché) y leer con offload, sí
  const a16 = CJ.correr(D, e({ equipo: 'rtx-3060', ranura: 'x16' })), a4 = CJ.correr(D, e({ equipo: 'rtx-3060', ranura: 'x4' }));
  const o16 = CJ.correr(D, e({ ranura: 'x16', capas: L / 2, contexto: 8192, prompt: D.prompts.largo })), o4 = CJ.correr(D, e({ ranura: 'x4', capas: L / 2, contexto: 8192, prompt: D.prompts.largo }));
  ok(a16.escribir.tok_s === a4.escribir.tok_s && a4.carga.cache > 3 * a16.carga.cache && o4.leer.s > o16.leer.s, `la ranura x4: escribe igual (${f(a16.escribir.tok_s, 1)}), carga desde la RAM ${f(a16.carga.cache, 2)} contra ${f(a4.carga.cache, 2)} s, y con offload lee el prompt en ${f(o16.leer.s, 1)} contra ${f(o4.leer.s, 1)} s (meta «La ranura x4»)`);
  // 7. la fuente: la de la 4090 con una 5090 queda abajo de lo que pide NVIDIA
  ok(!CJ.fuente(D, e({ equipo: 'rtx-5090', fuente_w: nH('rtx4090_sistema') })).ok && CJ.fuente(D, e({ equipo: 'rtx-5090', fuente_w: nH('rtx5090_sistema') })).ok, 'la RTX 5090 con la fuente de la 4090: fuera de lo que pide NVIDIA (meta «Fuera de lo probado»)');
  // 8. tus mediciones mandan cuando existen
  const Dm = datosCaja(equipos['tu-compu'], datos.gpus, { equipos: { 'rtx-2060': { tg: 50, pp: 1200 } } });
  ok(CJ.medicionDe(Dm, 'rtx-2060').fuente === 'tuya' && CJ.correr(Dm, e({ contexto: 4096 })).escribir.fuente === 'tuya' && CJ.medicionDe(datosCaja(equipos['tu-compu'], datos.gpus, json('content', 'banco', 'mi-compu.json')), 'rtx-2060').fuente === 'estimada', 'content/banco/mi-compu.json: vacío, la 2060 queda estimada; con tus números, dice «en tu máquina»');
  // 9. la caja: el 32B del despacho cabe, escribe bien y tarda en leer; la M4 Max tarda mucho más que la M5 Ultra
  const u = (o) => CJ.correr(U, { ...U.inicial, contexto: 8192, prompt: U.prompts.largo, ...o });
  const ult = u({ equipo: 'm5ultra' }), m4 = u({ equipo: 'm4max' });
  ok(ult.arranca.ok && ult.escribir.tok_s >= U.umbral_tok_s && ult.leer.s > U.umbral_ttft, `Qwen3 32B en la M5 Ultra: escribe a ${f(ult.escribir.tok_s, 1)} tokens/s y lee ${U.prompts.largo} tokens en ${f(ult.leer.s, 1)} s: cabe y escribe bien, pero tarda en leer`);
  ok(cerca(ult.leer.s, 6, 0.5) && cerca(m4.leer.s, 30, 4), `el prefill largo: ≈ 6 s en la M5 Ultra (${f(ult.leer.s, 1)}) y ≈ 30 s en la M4 Max (${f(m4.leer.s, 1)}), lo que decía el plan`);
  ok(!u({ equipo: 'mini', modelo: 'l70b', formato: 'q8' }).arranca.ok && cerca(U.equipos.mini.limite_gb, 0.75 * 64, 1e-9) && U.equipos.spark.limite_gb === 128, 'el 70B en Q8_0 no cabe en la Mac mini; macOS deja a la GPU el 75 % (48 de 64 GB); la DGX Spark no resta nada');
  const q2 = u({ formato: 'q2k' }), q4 = u({ formato: 'q4km' });
  ok(U.formatos.q2k.basura && q2.escribir.tok_s > q4.escribir.tok_s && q2.escribir.tok_s / q4.escribir.tok_s < U.formatos.q4km.bits / U.formatos.q2k.bits, `Q2_K escribe apenas más rápido (${f(q2.escribir.tok_s, 1)} contra ${f(q4.escribir.tok_s, 1)}), mucho menos de lo que pesa menos, y el Dojo le da 0/12 (meta «Q2 no es la salida»)`);
  for (const [id, x] of Object.entries(U.equipos)) { const r = u({ equipo: id }); ok(!r.escribir || r.escribir.tok_s <= r.escribir.techo, `${id}: el 32B escribe abajo de su techo`); }
}

console.log('«La workstation» (motor/workstation.mjs, las calculadoras de «Varias GPUs» y los hechos de la torre)');
{
  const sim = simuladores.find((x) => x.id === 'workstation');
  const otros = hechosDe(sim, equipos, simuladores, { casos: casos.hechos });
  const D = datosTaller(sim, equipos.torre, datos, otros);
  const H = Object.fromEntries([...equipos.torre.hechos, ...otros, ...sim.hechos].map((h) => [h.id, h]));
  const b = (o) => ({ ...D.inicial, ...o });
  // 1. las calculadoras de la lección dan lo que dice la lección (Qwen3 32B en L40S: 10, 29, 7.86 GB, 0.25 s)
  const m32 = D.modelos.qwen32, l40 = datos.gpus.gpus.find((g) => g.id === 'l40s');
  const g40 = { vram: l40.vram_gb, bw: l40.ancho_banda_gbs, F: l40.fp16_tflops_denso };
  ok(memPar(D, m32, g40, 1).caben === 10 && memPar(D, m32, g40, 2).caben === 29 && memPar(D, D.modelos.llama70, g40, 2).caben === 15, 'las calculadoras de «Varias GPUs»: Qwen3 32B cabe con 10 conversaciones en una L40S y 29 en dos con TP; Llama 3.3 70B, 15 en dos (la lección)');
  const t2 = tiemposPar(D, m32, g40, { n: 2, b: 1, T: D.prompt, enl: D.enlaces.g4x16 });
  ok(cerca(t2.bytes_prefill / 1e9, 7.86, 0.01) && cerca(t2.cable_s, 0.25, 0.005) && cerca(t2.prefill_s, 1.34, 0.01), `TP=2 en dos L40S por PCIe 4.0 x16: cruzan ${f(t2.bytes_prefill / 1e9, 2)} GB en ${f(t2.cable_s, 3)} s y el prefill tarda ${f(t2.prefill_s, 2)} s (la lección: 7.86 GB, 0.25 s, 1.34 s)`);
  // 2. el cable con cada ranura: 0.25 s en Gen4 x16, ≈ 1 s en Gen4 x4 y ≈ 2 s en Gen3 x4 (el plan)
  const cab = (e) => WS.correr(D, b({ modo: 'tp', enlace: e })).mejor.cable_s;
  ok(cerca(cab('g4x16'), 0.25, 0.01) && cerca(cab('g4x4'), 1, 0.02) && cerca(cab('g3x4'), 2, 0.03) && cab('g5x16') < cab('g4x16'), `el cable de TP=2 con el prompt del despacho: Gen5 x16 ${f(cab('g5x16'), 2)}, Gen4 x16 ${f(cab('g4x16'), 2)}, Gen4 x4 ${f(cab('g4x4'), 2)} y Gen3 x4 ${f(cab('g3x4'), 2)} s (meta «La ranura x4»)`);
  // 3. réplicas contra TP=2 en las Max-Q: TP lee más rápido y deja más lugar; réplicas no cruzan nada
  const rep = WS.correr(D, b({ modo: 'replicas' })), tp = WS.correr(D, b({ modo: 'tp' }));
  ok(tp.mejor.prefill_s < rep.mejor.prefill_s && tp.caben > rep.caben && rep.mejor.cable_s === 0 && tp.mejor.cable_s > 0, `réplicas contra TP=2 con dos Max-Q: lee en ${f(rep.mejor.prefill_s, 2)} contra ${f(tp.mejor.prefill_s, 2)} s; caben ${rep.caben} contra ${tp.caben} (meta «Réplicas contra tensor parallel»)`);
  ok(D.tarjetas.maxq.F_estimado && cerca(D.tarjetas.maxq.F, datos.gpus.gpus.find((g) => g.id === 'rtx-pro-6000-blackwell').fp16_tflops_denso * numeroDe(H.maxq_tops) / numeroDe(H.ws_tops), 1e-9), `la Max-Q: ${f(D.tarjetas.maxq.F, 1)} TFLOPS estimados con la razón de sus FP4 TOPS`);
  // 4. TP=3 no arranca: 64 cabezas; tres réplicas sí
  const r3 = WS.reparto(D, b({ gpus: 3, modo: 'tp' }));
  ok(!r3.arranca.ok && r3.arranca.porque === 'cabezas' && r3.mem.cabezas === numeroDe(H.qwen3_cabezas) && WS.reparto(D, b({ gpus: 3, modo: 'replicas' })).arranca.ok && /divisible by tensor parallel size \(3\)/.test(H.vllm_tp3.valor), `TP=3 no arranca (${r3.mem.cabezas} cabezas, el error de vLLM); tres réplicas sí (meta «Tensor parallel de 3»)`);
  // 5. el 70B no cabe en una 5090 y en dos con TP sí
  ok(!WS.reparto(D, b({ tarjeta: 'rtx5090', modelo: 'llama70', gpus: 2, modo: 'replicas' })).arranca.ok && WS.reparto(D, b({ tarjeta: 'rtx5090', modelo: 'llama70', gpus: 2, modo: 'tp' })).arranca.ok, 'Llama 3.3 70B: con réplicas no cabe en una RTX 5090; con TP=2, sí');
  // 6. el calor: turbinas pegadas bien; ventiladores pegados, la de arriba frena y la de abajo no; con TP frena toda la copia
  const cal = (t, g, p) => WS.calor(D, b({ tarjeta: t, gpus: g, posicion: p })).map((c) => c.estado).join(',');
  ok(cal('maxq', 3, 'pegadas') === 'bien,bien,bien' && cal('rtx5090', 2, 'separadas') === 'bien,bien' && cal('rtx5090', 2, 'pegadas') === 'frena,bien' && cal('rtx5090', 3, 'pegadas') === 'frena,frena,bien', 'el calor: turbinas pegadas bien (Puget, 3090); ventiladores separados bien; pegados, frena cada una que tiene otra abajo (Puget, 2080)');
  const ap = WS.correr(D, b({ tarjeta: 'rtx5090', posicion: 'pegadas', modo: 'tp' })), apR = WS.correr(D, b({ tarjeta: 'rtx5090', posicion: 'pegadas', modo: 'replicas' })), sep = WS.correr(D, b({ tarjeta: 'rtx5090', modo: 'tp' }));
  ok(cerca(D.frena, 1 / (1 - numeroDe(H.puget_caida) / 100), 1e-12) && ap.mejor.prefill_s > sep.mejor.prefill_s && apR.peor.prefill_s > apR.mejor.prefill_s && ap.mejor.tok_s === sep.mejor.tok_s, `pegadas: con TP la copia entera lee en ${f(ap.mejor.prefill_s, 2)} s (separadas ${f(sep.mejor.prefill_s, 2)}); con réplicas solo la de arriba (${f(apR.peor.prefill_s, 2)} contra ${f(apR.mejor.prefill_s, 2)}); escribir no cambia (meta «Pegadas»)`);
  ok(cal('server', 1, 'separadas') === 'apaga' && !WS.correr(D, b({ tarjeta: 'server' })).ok, 'la Server Edition en la torre se apaga: no hay copia viva (meta «Una pasiva en una torre»)');
  // 7. la luz: con una tarjeta se enchufa; con dos 5090, rompe la regla del 80 % sin botarse; dedicado, en regla
  const lz = (t, g, o = {}) => WS.luz(D, b({ tarjeta: t, gpus: g, ...o }));
  ok(lz('rtx5090', 1).veredicto === 'se_enchufa' && lz('rtx5090', 2).veredicto === 'electricista' && !Number.isFinite(lz('rtx5090', 2).disparo.medio) && lz('rtx5090', 2, { circuito: 'dedicado' }).veredicto === 'se_enchufa', `dos RTX 5090: ${f(lz('rtx5090', 2).amp, 1)} A, el ${f(lz('rtx5090', 2).pct, 0)} % de ${D.circuitos.pared.breaker} A: no se bota, pero pasa de ${f(lz('rtx5090', 2).limite_regla_a, 1)} A (meta «Llama al electricista»); en un circuito de 20 A, en regla`);
  ok(lz('maxq', 2).veredicto === 'se_enchufa' && lz('maxq', 2).torre_w === equipos.torre.energia.reduce((a, e) => a + numeroDe(H[e.hecho]) * (e.cuantas || 1), 0), `dos Max-Q (las de la torre) se enchufan: ${lz('maxq', 2).torre_w} W, lo mismo que el presupuesto de energía de la torre`);
  const mi = lz('maxq', 2, { microondas: true });
  ok(mi.micro_w === numeroDe(H.microondas_w) && Number.isFinite(mi.disparo.medio) && mi.disparo.min < mi.disparo.medio && mi.disparo.medio < mi.disparo.max && !lz('maxq', 2, { microondas: true, circuito: 'dedicado' }).micro_w, `con el microondas (${mi.micro_w} W) en el contacto: ${f(mi.amp, 1)} A, el ${f(mi.pct, 0)} %: se bota entre ${f(mi.disparo.min, 0)} y ${f(mi.disparo.max, 0)} s; en el circuito dedicado ni se entera (meta «El microondas»)`);
  ok(sim.hechos.every((h) => h.fuente && /2026-12-03/.test(h.nota || '')), `los ${sim.hechos.length} hechos nuevos de la workstation tienen su fuente y su fecha`);
}

console.log('«La escala» (motor/escala.mjs: el HGX en el cuarto, el radio de la falla y el NVL72)');
{
  const sim = simuladores.find((x) => x.id === 'la-escala'), sc = simuladores.find((x) => x.id === 'el-cuarto');
  const otros = [...hechosDe(sim, equipos, simuladores, {}), ...sc.hechos];
  const D = datosEscala(sim, datos, otros, datosCuarto(sc, equipos.enchufalo, EL));
  const h = ES.hgx(D);
  // 1. el HGX en el cuarto: 68 A y 4.1 toneladas (la lección «El cuarto»)
  ok(cerca(h.amp, 68, 0.5) && cerca(h.toneladas, 4.1, 0.05) && cerca(h.pide, 86, 0.6), `el HGX B200 (${f(h.P / 1000, 1)} kW) en el cuarto: ${f(h.amp, 1)} A a 220 V, ${f(h.pide, 1)} A con la regla del 80 % y ${f(h.toneladas, 2)} toneladas (la lección: 68 A, 86 A, 4.1 t)`);
  ok(Number.isFinite(h.disparo.medio) && h.pct > 100 && h.neto > 0 && h.hacen_falta > D.cuarto.minisplits.length, `repartido en los dos circuitos: ${f(h.pct, 0)} % cada uno, se botan entre ${f(h.disparo.min, 0)} y ${f(h.disparo.max, 0)} s; los minisplits no alcanzan (faltan ${f(h.neto, 0)} W; harían falta ${h.hacen_falta}) (meta «Enchúfalo»)`);
  ok(h.s27.hi < h.a27.hi && h.a27.hi <= h.a27.lo, `sin aire el cuarto pasa de 27 °C en ${f(h.s27.hi, 1)} s; con los minisplits, en ${f(h.a27.hi, 1)} a ${f(h.a27.lo, 1)} s (meta «Sin aire»)`);
  // 2. el radio de la falla: TP=8 pierde todo; ocho réplicas, 1/8; el 405B no baja de TP=4
  const f8 = ES.falla(D, { modelo: 'llama70', tp: 8, caida: 5 }), f1 = ES.falla(D, { modelo: 'llama70', tp: 1, caida: 5 }), f2 = ES.falla(D, { modelo: 'llama70', tp: 2, caida: 5 });
  ok(f8.perdida_frac === 1 && f8.caben === 0 && f1.perdida_frac === 1 / 8 && f1.vivas === 7 && f2.perdidas === 2, 'una GPU que falla: con TP=8 se cae todo; con ocho réplicas se pierde 1/8; con pares, dos GPUs (metas «Una tumba a las ocho» y «Una de ocho»)');
  ok(ES.minimoTp(D, 'llama70') === 1 && ES.minimoTp(D, 'l405b') === 4 && ES.falla(D, { modelo: 'l405b', tp: 4, caida: 0 }).perdida_frac === 0.5, `el 70B cabe en una B200; el 405B en FP8 (${f(ES.falla(D, { modelo: 'l405b', tp: 8, caida: null }).mem.pesos_gb, 0)} GB) necesita TP=4: si falla una, se va la mitad (meta «El radio más chico del 405B»)`);
  ok(f8.t.cable_s < f8.tPcie.cable_s / 10 && cerca(D.enlaces.nvlink, 900, 1e-9), `NVLink (${D.enlaces.nvlink} GB/s por sentido): el cable de TP=8 con el 70B es ${f(f8.t.cable_s, 3)} s contra ${f(f8.tPcie.cable_s, 2)} s por PCIe 5.0 x16 (meta «Sin NVLink»)`);
  // 3. el NVL72 de cada generación: la del GB200 y la del GB300 son de NVIDIA (revisión final de «Corre tu modelo», 2026-12-09); la de Vera Rubin, de Lenovo; el aire con lo que pide NVIDIA por kW
  const g2 = ES.rack(D, { gen: 'gb200' }), g3 = ES.rack(D, { gen: 'gb300' }), ru = ES.rack(D, { gen: 'rubin' });
  ok(g2.kw === 120 && g2.oficial && g3.oficial && !ru.oficial && g2.kw < g3.kw && g3.kw < ru.kw, `NVL72: GB200 ${g2.kw} kW y GB300 hasta ${g3.kw} kW (NVIDIA), Vera Rubin ${ru.kw} kW (Lenovo, en MaxP)`);
  ok(cerca(g2.cfm, 120 * 157, 1e-9) && cerca(g2.caudal, (120 * 4.445) / 60, 1e-9) && g2.minisplits > 20, `el aire para un GB200 NVL72: ${f(g2.caudal, 2)} m³/s (${f(g2.cfm, 0)} CFM), cambiar el aire del cuarto cada ${f(g2.renueva_s, 1)} s, ${g2.minisplits} minisplits (meta «Las tres NVL72»)`);
  ok(sim.hechos.every((x) => x.fuente && /2026-12-03/.test(x.nota || '')), `los ${sim.hechos.length} hechos nuevos de la escala tienen su fuente y su fecha`);
}

console.log('«La fila de racks» (motor/fila.mjs, el motor de turnos con 64 réplicas y «Ármala»)');
{
  const sim = simuladores.find((x) => x.id === 'fila-de-racks'), eq = equipos.fila;
  const H = Object.fromEntries([...eq.hechos, ...hechosDe(sim, equipos, simuladores, {}), ...(sim.hechos || [])].map((h) => [h.id, h]));
  const D = datosFila(sim, datos, H, { estatico });
  const G = D.nodos * D.gpus_nodo;
  ok(D.nodos === 8 && D.por_rack === 2 && G === 64 && D.racks === 4 && D.hojas === 8 && D.spines === 4, `el pod: ${D.nodos} DGX B200, ${D.por_rack} por gabinete (como el RA de NVIDIA), ${G} GPUs, ${D.hojas} hojas y ${D.spines} spines (la red de una SU completa)`);
  // servir: el mismo motor de turnos, una réplica por GPU; la hora pico normal cabe, la saturada no
  const S = D.servir, cabe = (c) => D.casos[c].lam * S.duracion_s <= G * S.rapidas;
  ok(cabe('normal') && !cabe('saturado'), `servir: caben ${G * S.rapidas} a buena velocidad; normal ${f(D.casos.normal.lam * S.duracion_s, 0)} a la vez, saturado ${f(D.casos.saturado.lam * S.duracion_s, 0)}`);
  const corre = (caso, falla) => { const rng = azar(5), e = nuevoEstado({ coef: S.coef, replicas: G, conversaciones: 1, reparto: 'menos-ocupada', presupuesto: S.presupuesto, maxSeqs: S.max_seqs, llegadas: D.casos[caso].lam }); for (const nd of FI.dominio(D, falla).nodos) for (let g = 0; g < D.gpus_nodo; g++) tumbar(e, nd * D.gpus_nodo + g, true, rng); calentar(e, rng, 60); paso(e, 30, rng); return e.replicas.reduce((a, r) => a + r.espera.length, 0); };
  ok(corre('normal', 'ninguna') === 0 && corre('saturado', 'ninguna') > 0, `con 64 réplicas: sin fila en la hora pico normal; ${corre('saturado', 'ninguna')} en fila saturado`);
  const sola = (() => { const rng = azar(1), e = nuevoEstado({ coef: S.coef, replicas: G, conversaciones: 1, presupuesto: S.presupuesto, maxSeqs: S.max_seqs }); preguntar(e, rng); while (e.tu.fin === null) paso(e, 0.05, rng); return lecturaTu(e); })();
  ok(cerca(sola.ttft, S.tpre, 0.06) && sola.tokS > S.v, `una pregunta sola: primera palabra en ${f(sola.ttft, 2)} s (la herramienta: ${f(S.tpre, 2)} s), ${f(sola.tokS, 0)} tok/s`);
  // los dominios de falla: servir pierde el servidor o el gabinete; una hoja no le hace nada; al entrenar, se detiene todo
  const d = (x, ab = 'bien') => FI.dominio(D, x, { ab });
  ok(d('servidor').perdidas === 8 && d('gabinete').perdidas === 16 && d('hoja').perdidas === 0 && d('spine').perdidas === 0 && d('pdu').perdidas === 0 && d('pdu', 'misma').perdidas === 16, 'servir: un servidor 8 réplicas, un gabinete 16, una hoja o un spine nada; una PDU nada con A y B, 16 con todo en la A');
  ok(d('hoja').entrenar === 'se_detiene' && d('servidor').entrenar === 'se_detiene' && d('spine').entrenar === 'sigue_menos' && d('pdu').entrenar === 'sigue', 'entrenar: una hoja o un servidor detienen el trabajo (NCCL aborta); un spine o una PDU con A y B, no');
  // entrenar: 6·N·D contra el all-reduce de nccl-tests por los rieles; un servidor a medias duplica el tiempo de juntar
  const t1 = FI.entrenar(D), t2 = FI.entrenar(D, { rieles: 'mitad' });
  ok(cerca(t1.comm_s, (2 * 7 / 8) * (D.entrenar.params * 2) / (8 * 50e9), 1e-9) && cerca(t2.comm_s, 2 * t1.comm_s, 1e-9) && t1.comp_s > 10 * t1.comm_s, `un paso: ${f(t1.comp_s, 1)} s de cálculo y ${f(t1.comm_s, 2)} s de juntar ${f(t1.S_gb, 0)} GB a ${t1.bw_gbs} GB/s; con un servidor a medias, ${f(t2.comm_s, 2)} s`);
  ok(cerca(FI.interrupciones(D).dias_entre, (54 * 16384) / (419 * 64), 1e-9), `a la tasa de Meta, una interrupción cada ${f(FI.interrupciones(D).dias_entre, 0)} días`);
  // la luz: 2 DGX = 28.6 kW; cada PDU trifásica de 34.5 kW al 41 %; la del simulador 7 se bota; sin el A, GPUs topadas
  const e0 = FI.energia(D, {}), eC = FI.energia(D, { pdu: 'chica' }), eA = FI.energia(D, { caido: 'a' }), eM = FI.energia(D, { ab: 'misma', caido: 'a' }), eD = FI.energia(D, { aire: 'denso', caido: 'a' }), eW = FI.energia(D, { aire: 'agua' });
  ok(cerca(e0.rack_w, 28600, 1e-6) && cerca(e0.pct_a, (100 * 14300) / 34500, 1e-9) && eC.sobre && !e0.sobre, `cada gabinete ${e0.rack_w} W: cada PDU al ${f(e0.pct_a, 0)} %; con las del simulador 7 (${eC.pdu_w} W) al ${f(eC.pct_a, 0)} %`);
  ok(eA.topado && eA.fuentes_vivas === 3 && eA.gpu_frac === 0.8 && !eA.sobre && eM.apagado && eD.sobre && !eW.sobre && eW.gabinetes === 1, 'sin el busway A: 3 fuentes y GPUs al 80 % (tabla de NVIDIA); todas en la A: se apaga; 4 por gabinete: la PDU B se bota; con agua, un gabinete');
  // «Ármala»: el orden real, cada cable con su paso, y el encendido con cada falla
  const A = eq.armado, num = { rack_kw: '28.6', pdu_kw: '34.5', pdu_chica_kw: '5.0', pct_bien: '41', pct_chica: '286', pct_misma: '83', misma_sobre: false, da_kw: '12.7', nodo_kw: '14.3', frac: 80, bw: '400', bw_mitad: '200', puertos: '64', puertos_mitad: '32' };
  ok(eq.cables.every((c) => A.pasos.some((p) => p.cable === c.id)) && A.pasos[0].id === 'gabinetes' && A.pasos.findIndex((p) => p.id === 'nodos') > A.pasos.findIndex((p) => p.id === 'hojas'), 'cada cable tiene su paso; primero los gabinetes, la luz y la red, y luego los servidores');
  const arma = (cambios = {}) => { const e = nuevoArmado(); for (let i = pendiente(e, A.pasos); i !== -1; i = pendiente(e, A.pasos)) { const p = A.pasos[i]; hacer(e, A.pasos, p.id, cambios[p.id]); } return encenderFila(e, A.pasos, { num }); };
  const sano = arma();
  ok(sano.arranca && !sano.alto.length && !sano.avisos.length && sano.fases.includes('nccl') && sano.fases.at(-1) === 'prueba_frena', `bien armada: arranca sin avisos, pasa NCCL y, sin el busway A, sigue con las GPUs topadas (${sano.fases.length} fases)`);
  const chica = arma({ pdus_a: 'chica' }), misma = arma({ fuentes_b: 'a' }), sinB = arma({ busway_b: 'sin' }), cruz = arma({ rieles: 'cruzado' }), mitad = arma({ rieles: 'mitad' }), sinC = arma({ contencion: 'no' }), sinBmc = arma({ bmc: 'sin' });
  ok(chica.alto.join() === 'pdu_chica' && misma.avisos.includes('misma_pdu') && misma.fases.at(-1) === 'prueba_misma' && sinB.avisos.includes('una_barra') && sinB.fases.at(-1) === 'prueba_una_barra' && !sinB.fases.includes('corriente_b'),
    'fallas: las PDU del simulador 7 se botan; todo a la A o sin busway B, se apaga en la prueba');
  ok(cruz.avisos.join() === 'riel_cruzado' && mitad.avisos.join() === 'media_banda' && mitad.cifras.bw === '200' && sinC.avisos.join() === 'sin_contencion' && sinBmc.fases.includes('sin_bmc') && sinBmc.avisos.includes('sin_bmc'),
    'fallas: una fibra en el riel de al lado, un servidor con la mitad (NCCL a la mitad), sin contención y sin la red del BMC');
  ok(eq.hechos.filter((h) => !h.fuente).every((h) => /supuesto|estimad/i.test(`${h.dato} ${h.nota || ''}`)) && eq.revisado === '2026-12-04', `los ${eq.hechos.length} hechos de la fila tienen fuente (o dicen que son un supuesto), revisados el 2026-12-04`);
}

console.log('«El DGX por dentro» (el DGX B200 pieza por pieza: «Ármalo» con la tabla de fuentes de NVIDIA, el POST y nvidia-smi)');
{
  const sim = simuladores.find((x) => x.id === 'dgx-por-dentro'), eq = equipos.dgx;
  const H = Object.fromEntries([...eq.hechos, ...hechosDe(sim, equipos, simuladores, {})].map((h) => [h.id, h]));
  const n = (id) => numeroDe(H[id]);
  const num = { gpus: n('hgx_gpus'), gpu_w: n('pod_dgx_psu_pierde_1'), gpu_w_baja: n('pod_dgx_psu_pierde_2_3'), psus: n('pod_dgx_psu_cantidad'), psu_min: n('dgx_psu_arranca'), apaga: n('pod_psu_apaga'),
    dimm_gb: n('dgx_dimm_gb'), dimms: Math.round((n('dgx_ram') * 1024) / n('dgx_dimm_gb')), ventiladores: n('dgx_ventiladores'), enlaces: n('dgx_nvlink_enlaces') };
  ok(num.gpus === 8 && num.psus === 6 && num.psu_min === 3 && num.dimms === 32 && num.ventiladores === 20 && num.enlaces === 18 && num.gpu_w === 1000 && num.gpu_w_baja === 800,
    `los números salen de los hechos: ${num.gpus} GPUs, ${num.psus} fuentes (arranca con ${num.psu_min}), ${num.dimms} DIMMs de ${num.dimm_gb} GB, ${num.ventiladores} módulos de ventilador, NV${num.enlaces}, tope ${num.gpu_w} / ${num.gpu_w_baja} W`);
  // el presupuesto de energía suma el máximo del sistema que publica NVIDIA
  const suma = eq.energia.reduce((a, e) => a + n(e.hecho) * (e.cuantas || 1), 0);
  ok(suma === n('dgx_b200_w') * 1000 && suma < n('pod_dgx_psu_util_kw') * 1000, `el presupuesto: ${suma} W = el máximo de NVIDIA (${H.dgx_b200_w.valor} ${H.dgx_b200_w.unidad}), menos que cinco fuentes (${H.pod_dgx_psu_util_kw.valor} kW)`);
  const A = eq.armado;
  ok(eq.cables.every((c) => A.pasos.some((p) => p.cable === c.id) || A.ya_estan.includes(c.id)) && A.pasos[0].id === 'repisa' && A.pasos.findIndex((p) => p.id === 'bandeja_gpu') > A.pasos.findIndex((p) => p.id === 'disipadores_gpu') && A.pasos.findIndex((p) => p.id === 'bandeja_mb') > A.pasos.findIndex((p) => p.id === 'tapa_mb') && A.pasos.at(-1).id === 'red_bmc',
    `el orden: ${A.pasos.length} pasos; la repisa primero, cada bandeja se cierra antes de entrar, el BMC al final; cada cable tiene su paso (o viene en la placa)`);
  const arma = (cambios = {}) => { const e = nuevoArmado(); for (let i = pendiente(e, A.pasos); i !== -1; i = pendiente(e, A.pasos)) { const p = A.pasos[i]; hacer(e, A.pasos, p.id, cambios[p.id]); } return encenderDgx(e, A.pasos, { num }); };
  const sano = arma();
  ok(sano.arranca && !sano.alto.length && !sano.avisos.length && sano.fases.join() === 'espera,bmc,post,sistema,health,smi,topo,carga,prueba,prueba_frena' && sano.cifras.gpu_w === 1000 && sano.cifras.gpu_w_prueba === 800 && sano.cifras.quedan === 3,
    'bien armado: BMC, POST, DGX OS, nvsm, nvidia-smi y NV18; al caerse la PDU A sigue con 3 fuentes y cada GPU a 800 W (la tabla de NVIDIA)');
  ok((sano.cifras.smi.match(/NVIDIA B200/g) || []).length === 8 && (sano.cifras.topo.match(/NV18/g) || []).length === 56, 'nvidia-smi lista las 8 B200 y topo -m dice NV18 en los 56 pares');
  const cuatro = arma({ fuentes: '4' }), dos = arma({ fuentes: '2' });
  ok(cuatro.arranca && cuatro.avisos.join() === 'psu_cuatro,prueba_apaga' && cuatro.cifras.gpu_w === 800 && cuatro.fases.at(-1) === 'prueba_apaga', 'con 4 fuentes: arranca, el BMC avisa, GPUs a 800 W; al caerse la A le queda una y se apaga');
  ok(!dos.arranca && dos.alto.join() === 'psu_pocas' && dos.fases.join() === 'espera,pocas', 'con 2 fuentes: solo prende el BMC (necesita 3)');
  const flojo = arma({ dimms: 'medio' }), mezcla = arma({ dimms: 'mezcla' }), gpu = arma({ gpus: 'medio' }), fan = arma({ ventiladores: '19' }), sinBmc = arma({ red_bmc: 'sin' });
  ok(flojo.avisos.join() === 'dimm_flojo' && flojo.cifras.ram_gb === 31 * 64 && mezcla.avisos.join() === 'dimm_mezcla' && mezcla.cifras.ram_gb === 2048, `un DIMM flojo: el POST cuenta ${flojo.cifras.ram_gb} GB; uno de otro número de parte arranca con todo y lo avisa`);
  ok(gpu.avisos.join() === 'gpu_medio' && gpu.fases.includes('xid79') && gpu.fases.indexOf('xid79') > gpu.fases.indexOf('carga'), 'una GPU sin asentar: arranca, y ya trabajando se cae del bus (Xid 79)');
  ok(fan.avisos.join() === 'ventilador' && fan.cifras.fans === 19 && sinBmc.fases[1] === 'sin_bmc' && sinBmc.avisos.join() === 'sin_bmc', 'un módulo de ventilador fuera y sin el cable del BMC (hay que ir al botón)');
  // «Arréglalo»: cada falla tiene su paso y, arreglada, todo queda bien
  const e = nuevoArmado(); const malos = { fuentes: '4', dimms: 'medio', gpus: 'medio', ventiladores: '19', red_bmc: 'sin' };
  for (let i = pendiente(e, A.pasos); i !== -1; i = pendiente(e, A.pasos)) hacer(e, A.pasos, A.pasos[i].id, malos[A.pasos[i].id]);
  const r1 = encenderDgx(e, A.pasos, { num });
  for (const k of [...r1.alto, ...r1.avisos]) for (const id of A.fallas[k]) arreglar(e, A.pasos, id);
  const r2 = encenderDgx(e, A.pasos, { num });
  ok(r1.avisos.length === 6 && r2.arranca && !r2.avisos.length && !r2.alto.length, `con cinco fallas a la vez salen ${r1.avisos.length} avisos; «Arréglalo» en cada uno lo deja bien`);
  ok(eq.hechos.every((h) => h.fuente || /estimad|cuenta|×/i.test(`${h.dato} ${h.nota || ''}`)) && eq.hechos.every((h) => h.revisado === '2026-12-05') && /^2026-12-05/.test(eq.revisado), `los ${eq.hechos.length} hechos del DGX tienen fuente (o son una cuenta) y su fecha de revisión`);
}

console.log('«El DGX por dentro», «Hazlo trabajar» (motor/caminos.mjs: los caminos de los datos y su tramo más angosto)');
{
  const sim = simuladores.find((x) => x.id === 'dgx-por-dentro'), eq = equipos.dgx;
  const H = Object.fromEntries([...eq.hechos, ...hechosDe(sim, equipos, simuladores, {})].map((h) => [h.id, h]));
  const D = datosCaminos(sim, datos, H, { estatico });
  const v = (e) => CM.viaje(D, { ...D.inicial, ...e });
  const GB = (x) => x / 1e9;
  ok(D.gpus === 8 && D.nvlink_gbs === 900 && D.pcie_gbs === 63.02 && D.u2.n === 8 && D.u2.tb === 3.84 && D.u2.lee_gbs === 6.9 && D.u2.escribe_gbs === 4.2 && D.red.almacen_gbs === 40 && D.red.bf3 === 2 && D.red.puerto_gbs === 50 && D.cx7_gbs === 50 && D.cx7_n === 8 && D.ram.canales === 16 && cerca(D.ram.gbs, 716.8, 1e-9),
    `los números salen de los hechos: NVLink ${D.nvlink_gbs} y PCIe ${D.pcie_gbs} GB/s por sentido, ${D.u2.n} U.2 de ${D.u2.tb} TB (${D.u2.lee_gbs}/${D.u2.escribe_gbs} GB/s), el almacenamiento ${D.red.almacen_gbs} GB/s, ${D.red.bf3} BlueField-3 de ${D.red.puerto_gbs} GB/s, RAM ${f(D.ram.gbs, 1)} GB/s en ${D.ram.canales} canales`);
  ok(cerca(GB(CM.bytesModelo(D, 'l70')), 141.107, 1e-3) && cerca(GB(CM.bytesModelo(D, 'l405')), 405.853, 1e-3) && D.tp.prompt > 0, `los modelos: Llama 3.1 70B en BF16 ${f(GB(CM.bytesModelo(D, 'l70')), 1)} GB, 405B en FP8 ${f(GB(CM.bytesModelo(D, 'l405')), 1)} GB; el prompt de la herramienta, ${D.tp.prompt} tokens`);
  // 1. cargar: el tramo más angosto decide; GDS no cambia el tiempo (el disco manda) pero sí lo que hace la RAM
  const u2 = v({ viaje: 'cargar', origen: 'u2' }), u2n = v({ viaje: 'cargar', origen: 'u2', gds: 'no' }), red = v({ viaje: 'cargar', origen: 'red' }), ram = v({ viaje: 'cargar', origen: 'ram' });
  ok(u2.cuello === 'u2' && cerca(u2.cuello_gbs, 8 * 6.9, 1e-9) && cerca(u2.s, CM.bytesModelo(D, 'l70') / 55.2e9, 1e-9) && u2.ram_bytes === 0, `cargar de los U.2: lo más angosto, los 8 U.2 a ${f(u2.cuello_gbs, 1)} GB/s: ${f(u2.s, 2)} s, sin tocar la RAM`);
  ok(u2n.s === u2.s && u2n.ram_bytes === 2 * u2n.bytes && u2n.camino.includes('ram') && !u2.camino.includes('ram'), `sin GDS: el mismo tiempo (el disco sigue siendo lo más angosto), pero la RAM escribe y vuelve a leer ${f(GB(u2n.ram_bytes), 0)} GB`);
  ok(red.cuello === 'almacen' && cerca(red.s, CM.bytesModelo(D, 'l70') / 40e9, 1e-9) && ram.cuello === 'pcie' && cerca(ram.cuello_gbs, 8 * 63.02, 1e-9) && ram.s < u2.s / 5, `por la red ${f(red.s, 2)} s (el almacenamiento, ${red.cuello_gbs} GB/s); desde la RAM ${f(ram.s, 2)} s (el PCIe de las 8 GPUs, ${f(ram.cuello_gbs, 0)} GB/s)`);
  // las fallas: un U.2 muerto tumba el RAID 0; una BlueField-3 deja la mitad del camino, que aún le gana al almacenamiento; una GPU fuera, nada corre
  const muerto = v({ viaje: 'cargar', origen: 'u2', falla: 'u2' }), muertoRed = v({ viaje: 'cargar', origen: 'red', falla: 'u2' }), bf3 = v({ viaje: 'cargar', origen: 'red', falla: 'bf3' });
  ok(!muerto.ok && muerto.porque === 'raid0' && muerto.s === null && muertoRed.ok && muertoRed.s === red.s && muerto.caidos.join() === 'u2_caido', 'un U.2 muerto: el RAID 0 no carga nada; por la red, sí (y la escena pinta el disco caído)');
  ok(bf3.ok && bf3.s === red.s && bf3.tramos.find((t) => t.id === 'bf3').gbs === 50 && red.tramos.find((t) => t.id === 'bf3').gbs === 100, 'una BlueField-3 caída: la mitad del camino (50 contra 100 GB/s), y como el almacenamiento da 40, tarda lo mismo');
  ok(['cargar', 'juntar', 'hablar', 'guardar'].every((x) => !v({ viaje: x, falla: 'gpu' }).ok && v({ viaje: x, falla: 'gpu' }).porque === 'gpu'), 'la GPU 3 fuera del bus (Xid 79): ningún viaje de 8 GPUs corre');
  // 2. juntar: 2 all-reduce por capa, cada GPU manda 2(n−1)/n veces el mensaje; NVLink contra PCIe
  const nv = v({ viaje: 'juntar', enlace: 'nvlink' }), pc = v({ viaje: 'juntar', enlace: 'pcie' });
  const msg = D.tp.prompt * 8192 * 2;
  ok(nv.veces === 160 && nv.msg === msg && cerca(nv.por_gpu, 160 * (7 / 4) * msg, 1e-9) && cerca(nv.s, nv.por_gpu / 900e9, 1e-9) && pc.cuello === 'pcie' && pc.tramos.some((t) => t.id === 'upi' && t.gbs === null) && cerca(pc.s / nv.s, 900 / 63.02, 1e-9),
    `juntar un prompt del 70B: ${nv.veces} all-reduce de ${f(msg / 1e6, 0)} MB; cada GPU mueve ${f(GB(nv.por_gpu), 1)} GB: ${f(nv.s * 1000, 0)} ms por NVLink, ${f(pc.s * 1000, 0)} ms por PCIe (${f(pc.s / nv.s, 1)} veces)`);
  // 3. hablar: cada GPU su ConnectX-7 (PXB) contra solo las 4 tarjetas del CPU 1 (SYS, dos GPUs por tarjeta)
  const pr = v({ viaje: 'hablar', tarjetas: 'propia' }), c1 = v({ viaje: 'hablar', tarjetas: 'cpu1' });
  ok(pr.cuello === 'cx7' && pr.cuello_gbs === 50 && cerca(pr.s, CM.bytesModelo(D, 'l70') / 8 / 50e9, 1e-9) && c1.cuello_gbs === 25 && cerca(c1.s, 2 * pr.s, 1e-9) && pr.gdr === 8 && c1.gdr === 4 && c1.camino.includes('upi') && !pr.camino.includes('upi'),
    `hablar con otro DGX: cada GPU por su tarjeta ${f(pr.s * 1000, 0)} ms; con las del CPU 1, cruzando el UPI y de dos en dos, ${f(c1.s * 1000, 0)} ms`);
  // 4. guardar: los U.2 escriben más lento de lo que leen; con Adam, 16 bytes por parámetro; el 405B con Adam no cabe
  const g = v({ viaje: 'guardar' }), ga = v({ viaje: 'guardar', que: 'adam' }), gr = v({ viaje: 'guardar', destino: 'red', que: 'adam' }), g405 = v({ viaje: 'guardar', modelo: 'l405', que: 'adam' }), gm = v({ viaje: 'guardar', falla: 'u2' });
  ok(g.cuello === 'u2' && cerca(g.cuello_gbs, 8 * 4.2, 1e-9) && ga.bytes === D.modelos.l70.params * 16 && ga.cabe_u2 && gr.cuello === 'almacen' && gr.s < ga.s && !g405.ok && g405.porque === 'no_cabe' && !gm.ok && gm.porque === 'raid0',
    `guardar: los pesos a los U.2 ${f(g.s, 1)} s (${f(g.cuello_gbs, 1)} GB/s al escribir); con Adam ${f(GB(ga.bytes), 0)} GB: ${f(ga.s, 1)} s a los U.2, ${f(gr.s, 1)} s a la red; el 405B con Adam no cabe en un DGX`);
  ok(Object.values(CM.OPCIONES).every((l) => l.length >= 2) && D.metas.length === 8 && sim.caminos.fallas.join() === CM.FALLAS.join(), 'las opciones, las 4 fallas y las 8 metas');
}

console.log('La calculadora «¿Qué servidor necesito?» (motor/dimensionar.mjs)');
{
  // las tablas horneadas, de ida y vuelta por JSON: lo mismo que lee el navegador de dist/calculadora/tablas.json
  const T = JSON.parse(JSON.stringify(datosCalculadora(json('content', 'calculadora', 'calculadora.json'), cargar(), { EL })));
  const src = readFileSync(new URL('../motor/dimensionar.mjs', import.meta.url), 'utf8');
  ok(!/from\s+['"]node:/.test(src) && !/import\(['"]node:/.test(src), 'el motor de la calculadora no usa node: (corre en el navegador)');
  const preguntas = [...T.comunes, ...Object.values(T.tareas).flat()];
  const sinFuente = preguntas.filter((q) => q.tipico !== undefined && q.tipico !== null && !q.fuente && !q.supuesto).map((q) => q.id);
  ok(sinFuente.length === 0, `cada valor típico trae su fuente o dice «supuesto» (${preguntas.length} preguntas${sinFuente.length ? `; sin fuente: ${sinFuente.join(', ')}` : ''})`);
  const en = (x, gpu, copias) => x.banda.some((c) => c.gpu === gpu && (c.copias ?? c.gpus) === copias);
  const cfg = (x, gpu, copias) => x.escalones['4u'].configs.find((c) => c.gpu === gpu && (c.copias ?? c.gpus) === copias);
  const corre = {};
  for (const [id, cs] of Object.entries(T.casos)) {
    const x = (corre[id] = DM.dimensionar(T, cs.respuestas));
    ok(x.elegido === '4u' && x.principal === '4u' && cs.ficha.every((o) => en(x, o.gpu, o.copias)),
      `${id}: sale el 4U y la banda trae lo de la ficha (${cs.ficha.map((o) => `${o.copias}×${o.gpu}`).join(', ')}); banda: ${x.banda.map((c) => c.etiqueta).join(', ')}`);
    ok(x.cuentas.length > 0 && x.cuentas.every((c) => typeof c.sustituida === 'string' && c.formula && Number.isFinite(c.valor)) && x.pasos.some((p) => p.paso === 7),
      `${id}: ${x.cuentas.length} cuentas, cada una con su ecuación y los números puestos; los 7 pasos de la regla`);
    if (cs.chico) {
      const y = DM.dimensionar(T, cs.chico.respuestas);
      ok(y.elegido === '4u' && cs.chico.ficha.every((o) => en(y, o.gpu, o.copias)), `${id} con el modelo chico: la banda trae ${cs.chico.ficha.map((o) => `${o.copias}×${o.gpu}`).join(', ')}`);
    }
  }
  // el TTFT p95 de la ficha del despacho (la lección: sin red ni búsqueda, así que se resta el extra)
  for (const p of T.casos.despacho.p95) {
    const c = cfg(corre.despacho, p.gpu, p.copias), extra = corre.despacho.carga.extra_s;
    ok(cerca(c.ttft_fila, p.fila, 0.05) && cerca(c.ttft_azar - extra, p.azar, 0.2),
      `despacho ${p.copias}×${p.gpu}: TTFT p95 viendo la fila ${f(c.ttft_fila, 2)} s (ficha ${p.fila}); al azar ${f(c.ttft_azar - extra, 2)} s (ficha ≈ ${p.azar})`);
  }
  // la clínica: con la fila del pico y con una caída (la ficha simula tamaños al azar; aquí el p95 del prompt suma aparte)
  for (const p of T.casos.clinica.p95) {
    const c = cfg(corre.clinica, p.gpu, p.copias);
    ok(cerca(c.ttft_p95, p.fila, 0.1) && c.ttft_caida >= p.caida && c.ttft_caida <= p.caida * (1 + T.margen),
      `clínica ${p.copias}×${p.gpu}: TTFT p95 ${f(c.ttft_p95, 2)} s (ficha ${p.fila}); con una caída ${f(c.ttft_caida, 2)} s (ficha ${p.caida}; del lado seguro, a menos del margen)`);
  }
  // la financiera: las horas de la noche contra la ficha
  for (const p of T.casos.financiera.ventana) {
    const c = cfg(corre.financiera, p.gpu, p.copias);
    ok(cerca(c.noche_h, p.normal, 0.06 * p.normal) && cerca(c.noche_pico_h, p.pico, 0.06 * p.pico),
      `financiera ${p.copias}×${p.gpu}: la noche ${f(c.noche_h, 2)} h y ${f(c.noche_pico_h, 2)} h el día pico (ficha ${p.normal} y ${p.pico})`);
  }
  ok(corre.despacho.si_creces && corre.despacho.margen < T.margen && corre.financiera.mejor.etiqueta === '2×rtx-pro-6000-blackwell-server',
    `el despacho queda con margen ${f(corre.despacho.margen * 100, 1)} % (< ${T.margen * 100} %): «si creces» propone ${corre.despacho.si_creces?.config?.etiqueta}; la financiera, lo más barato que pasa: 2 Server Edition`);
  ok(Object.values(corre).every((x) => x.piloto.medir.includes('tumbar_una') && x.piloto.costo > 0) && corre.financiera.caso.id === 'financiera' && corre.clinica.caso.id === 'clinica',
    `piloto primero: qué medir y las ${T.piloto.horas} h rentadas (despacho: US$${f(corre.despacho.piloto.costo, 0)}); el caso parecido de cada uno`);

  // los 7 sintéticos: una salida cada uno
  const sin = (r) => DM.dimensionar(T, { salir: 'no', caida: 'si', lugar: 'cuarto', ...r });
  const j = sin({ tarea: 'chat', lugar: 'borde', personas: 1, modelo: 'llama8', entrada: 500, salida: 200, ttft_meta: 5, vel_meta: 15 });
  ok(j.elegido === 'jetson' && j.mejor.sin_medicion.includes('prefill') && j.piloto.medir.includes('prefill'),
    `en el borde, el 8B en una Jetson (${j.mejor.equipo}, ${f(j.mejor.tok_s, 1)} tokens/s); su prefill sin medición va al piloto`);
  const tc = sin({ tarea: 'chat', lugar: 'oficina', tu_compu: 'rtx-2060', personas: 1, modelo: 'llama8', entrada: 1000, salida: 300, ttft_meta: 2, vel_meta: 20 });
  ok(tc.elegido === 'compu' && tc.mejor.equipo === 'rtx-2060', `con tu compu: el 8B en la RTX 2060, ${f(tc.mejor.tok_s, 1)} tokens/s y ${f(tc.mejor.prefill_s, 2)} s de prefill`);
  ok(sin({ tarea: 'chat', lugar: 'oficina', personas: 1, modelo: 'llama8', entrada: 1000, salida: 300, ttft_meta: 2, vel_meta: 20 }).escalones.compu.descartado === 'no_tienes', 'sin compu propia, ese escalón ni se prueba');
  const mac = sin({ tarea: 'chat', lugar: 'oficina', personas: 2, preguntas_dia: 10, horas: 8, pico: 1, entrada: 6000, salida: 1500, modelo: 'qwen32', ttft_meta: 10, vel_meta: 15 });
  ok(mac.elegido === 'unificada' && mac.mejor.equipo === 'm5ultra' && cerca(mac.mejor.prefill_s, 6, 0.5),
    `memoria unificada: el 32B en la M5 Ultra, ≈ 6 s de prefill (${f(mac.mejor.prefill_s, 2)} s); el empate: ${mac.pasos.find((p) => p.paso === 5).resultado}`);
  const ws = sin({ tarea: 'codigo', lugar: 'oficina', modelo: 'qwen32', ttft_meta: 3, vel_meta: 20 });
  ok(ws.elegido === 'workstation' && ws.mejor.gpus === 2 && ws.escalones.unificada.configs.every((c) => c.estado !== 'pasa'),
    `código para el equipo: la workstation (${ws.mejor.etiqueta}${ws.mejor.requisito ? `, ${ws.mejor.requisito}` : ''}); la Mac no llega`);
  const sEs = simuladores.find((x) => x.id === 'la-escala'), sCu = simuladores.find((x) => x.id === 'el-cuarto');
  const DEsc = datosEscala(sEs, datos, [...hechosDe(sEs, equipos, simuladores, {}), ...sCu.hechos], datosCuarto(sCu, equipos[sCu.equipo], EL));
  const g405 = sin({ tarea: 'chat', personas: 50, preguntas_dia: 10, horas: 8, pico: 2.5, entrada: 4000, salida: 500, modelo: 'llama405', ttft_meta: 3, vel_meta: 20 });
  ok(g405.elegido === 'escala' && g405.mejor.n === ES.minimoTp(DEsc, 'l405b') && g405.mejor.requisito === 'centro_de_datos',
    `el 405B: el servidor de 8 B200, ${g405.mejor.n} por copia (lo mismo que «La escala»), en un centro de datos`);
  const rk = sin({ tarea: 'chat', caida: 'n1', personas: 20000, preguntas_dia: 15, horas: 10, pico: 2.5, entrada: 6000, salida: 500, modelo: 'llama70', ttft_meta: 3, vel_meta: 20 });
  ok(rk.elegido === 'racks' && rk.mejor.nodos >= 2 && rk.mejor.estado === 'pasa', `20,000 personas: varios racks, ${rk.mejor.nodos} servidores HGX en ${rk.mejor.gabinetes} gabinete(s)`);
  const api = DM.dimensionar(T, { tarea: 'chat', salir: 'si', personas: 50 });
  ok(api.principal === 'api' && api.costo.api > 0 && api.pasos[0].resultado === 'api_principal', `si los datos pueden salir: la API primero (US$${f(api.costo.api, 2)} al mes), el propio al lado`);

  // fase 2: la página. Las cuentas del equipo elegido, las fórmulas en símbolos, el aviso del prompt solo, los típicos
  // que cambian con la tarea y la vista (la misma del build y del navegador) en los dos idiomas
  const ids = (x) => x.cuentas.map((c) => c.id);
  ok(['llegadas', 'pesos', 'prefill', 'velocidad', 'lugares', 'cola', 'ttft', 'api_mes', 'propio_mes', 'piloto'].every((id) => ids(corre.despacho).includes(id)) && corre.despacho.cuentas.every((c) => Number.isFinite(c.valor) && c.sustituida.includes('=')),
    `el despacho trae sus ${corre.despacho.cuentas.length} cuentas paso a paso (pesos, prefill, TTFT, costos, piloto), cada una con su número puesto`);
  ok(['velocidad', 'espera'].every((id) => ids(j).includes(id)) && ['velocidad', 'prefill'].every((id) => ids(tc).includes(id)),
    'la Jetson y tu compu traen sus propias cuentas (la velocidad medida, la espera o el prefill)');
  const generales = Object.values(DM.dimensionar(T, { tarea: 'documentos', modo: 'noche' }).cuentas.map((c) => c.id));
  ok(generales.includes('por_hora') && generales.includes('noche'), 'el lote de noche: por hora y la noche, con su cuenta');
  const todas = [...Object.values(corre), j, tc, mac, ws, g405, rk, api].flatMap((x) => x.cuentas);
  const enEs = todas.filter((c) => /[áéíóúñ¿]|\b(de|del|la|el|por|con|máx|mín)\b/i.test(c.formula));
  ok(!enEs.length, `las ${todas.length} fórmulas van en símbolos, sin palabras de un idioma (las lee igual la página en inglés)${enEs.length ? `: ${enEs.map((c) => c.formula).join(' · ')}` : ''}`);
  // fase 3: el tensor parallel dentro del 4U. Código con sus típicos (8,000 tokens, meta 2 s) ya no salta a la escala:
  // una copia partida en 2 tarjetas lee el prompt en la mitad del cálculo más los all-reduce por PCIe, y esos all-reduce
  // son los de la calculadora «Lo que se pasan las GPUs en tensor parallel» (motor/paralelo.mjs, la misma de la torre)
  const cod = DM.dimensionar(T, { tarea: 'codigo' });
  const cm = cod.mejor, uno = cm && cod.escalones['4u'].configs.find((c) => c.gpu === cm.gpu && c.n === 1 && Number.isFinite(c.tpre));
  const cable = cm && cm.com ? tiemposPar({ calc: { com: T.calc.com } }, { com: { h: cm.com.h, L: cm.com.L } }, { bw: 1, F: 1 }, { n: cm.n, b: 1, T: cod.carga.Np, enl: cm.com.enl_gbs }).cable_s : NaN;
  ok(cod.elegido === '4u' && cm.n >= 2 && cm.estado === 'pasa' && !cod.avisos.includes('un_prompt_pasa_la_meta') && cerca(cm.com.prefill_s, cable, 1e-9) && uno && cerca(cm.tpre, uno.tpre / cm.n + cable, 0.01),
    `código con sus típicos: el 4U con tensor parallel (${cm?.etiqueta}, PCIe Gen${cm?.com?.gen} de ${f(cm?.com?.enl_gbs, 1)} GB/s): prefill ${f(cm?.tpre, 2)} s = ${f(uno?.tpre, 2)} ÷ ${cm?.n} + ${f(cable, 3)} s de all-reduce (motor/paralelo.mjs); TTFT p95 ${f(cm?.ttft_p95, 2)} s contra ${cod.carga.ttft} s`);
  ok(['tp_enlace', 'tp_prefill', 'tp_decode', 'tp_blat'].every((id) => cod.cuentas.some((c) => c.id === id)) && cm.tok_s_sola < 1 / (cm.sz.a0 + cm.sz.a1),
    'el tensor parallel trae sus cuentas (el enlace, los all-reduce del prefill y del token, b_lat con el paso más largo) y la velocidad paga los all-reduce');
  const largo = DM.dimensionar(T, { tarea: 'codigo', entrada: 40000 });
  ok(largo.avisos.includes('un_prompt_pasa_la_meta') && largo.prompt_solo.t > largo.prompt_solo.meta,
    `un prompt de 40,000 tokens: ni partido en 4 tarjetas se lee en la meta (${f(largo.prompt_solo?.t, 2)} s contra ${largo.prompt_solo?.meta} s) y la página lo dice`);
  const doc = DM.dimensionar(T, { tarea: 'documentos' });
  ok(doc.respuestas.modelo === T.sobre.documentos.modelo.tipico && doc.respuestas.ttft_meta === T.sobre.documentos.ttft_meta.tipico && doc.elegido && DM.dimensionar(T, { tarea: 'chat' }).respuestas.ttft_meta === T.comunes.find((q) => q.id === 'ttft_meta').tipico,
    `resumir documentos toma el modelo y la meta de la clínica (${doc.respuestas.ttft_meta} s): sale ${doc.elegido}, ${doc.mejor?.etiqueta}; el chat sigue con los del despacho`);
  // fase 3: visión en cámaras. Las capacidades salen de las tablas medidas (vision.json, cada número con su fuente):
  // NVDEC = motores × lo de un motor de su arquitectura; la inferencia, DeepStream (YOLOv8s INT8) donde NVIDIA dice el
  // modelo, escalado con los ms de la T4, o el piso de Ultralytics a batch 1; lo que no tiene medición, «sin medición»
  const VT = T.vision, VM = await import('../motor/vision.mjs');
  const veq = (x, eq, n) => x.escalones['4u'].configs.find((c) => c.vision.eq === eq && c.gpus === n);
  ok(VT.equipos.l4.ds.fps === 1123 && VT.equipos.l4.ds.fps_nvdcf === 984 && VT.equipos.l4.ds.tamano === 's' && VT.t4_ms.s === 2.5 && VT.equipos.t4.nvdec.fps.h264 === 2 * 771 && VT.equipos.l4.nvdec.fps.h264 === 4 * 903 && VT.equipos.nano.piso.ms.s === 7.17,
    'las tablas de visión dicen lo publicado: DeepStream 7.1 en la L4 (YOLOv8s INT8: 1,123 / 984 con NvDCF), YOLO26s 2.5 ms en la T4, NVDEC 771 (Turing) y 903 (Ada) por motor, YOLO26s 7.17 ms en la Orin Nano Super');
  const vb = DM.dimensionar(T, { tarea: 'vision', lugar: 'borde', camaras: 8 });
  const vbj = vb.escalones.jetson.configs, vbm = vb.mejor;
  ok(vb.elegido === 'jetson' && vb.principal === 'jetson' && vbm === vbj.find((c) => c.estado === 'pasa') && vbj.every((c, i) => !i || c.precio >= vbj[i - 1].precio) && cerca(vbm.vision.cap, 1000 / VT.equipos[vbm.vision.eq].piso.ms.s, 1e-9) && cerca(vbm.vision.dec_cap, VT.equipos[vbm.vision.eq].nvdec.fps.h264, 1e-9),
    `8 cámaras en el borde: la Jetson más barata que pasa (${vbm?.etiqueta}, US$${f(vbm?.precio, 0)}): decodifica ${f(vbm?.vision.dec_cap, 0)} cuadros/s contra ${f(vb.carga.decod, 0)}, infiere ${f(vbm?.vision.cap, 0)}/s a batch 1 (1000 ÷ ${VT.equipos[vbm?.vision.eq]?.piso.ms.s} ms) contra ${f(vb.carga.inf, 0)}`);
  ok(vb.margen < T.margen && vb.si_creces && vb.piloto.medir.includes('fps_sin_perder') && vb.avisos.includes('afinar_detector') && vb.cuentas.some((c) => c.id === 'v_piso') && vb.cuentas.every((c) => Number.isFinite(c.valor) && c.sustituida.includes('=')),
    `la Orin Nano decodifica justo los 240 cuadros (margen ${f(vb.margen * 100, 0)} %): «si creces» propone ${vb.si_creces?.config?.etiqueta}; el piloto mide los cuadros sin perder; afinar el detector va aparte`);
  const vs = DM.dimensionar(T, { tarea: 'vision', camaras: 40 }), l4 = veq(vs, 'l4', 1), t4 = veq(vs, 't4', 1);
  const sm = vs.mejor.vision;
  ok(vs.elegido === '4u' && vs.escalones.jetson.descartado === 'solo_borde' && vs.mejor.estado === 'pasa' && cerca(t4.vision.cap, 1000 / 2.5, 1e-9) && cerca(l4.vision.cap, 1123, 1e-9) && cerca(l4.vision.dec_cap, 3612, 1e-9),
    `40 cámaras en un servidor: ${vs.mejor.etiqueta}; la T4 infiere ${f(t4.vision.cap, 0)}/s (piso), la L4 ${f(l4.vision.cap, 0)}/s (DeepStream) contra ${f(vs.carga.inf, 0)}; la L4 decodifica 4 × 903 = ${f(l4.vision.dec_cap, 0)} contra ${f(vs.carga.decod, 0)}`);
  ok(['l40s', 'rtx-pro-6000-blackwell-server'].every((id) => vs.escalones['4u'].configs.some((c) => c.vision.eq === id && c.fallas.some((x) => x.porque === 'sin_inferencia'))) && ['compu', 'unificada', 'workstation'].every((e) => vs.escalones[e].descartado === 'sin_medicion_vision') && vs.escalones.escala.descartado === 'vision_escala',
    'la L40S y la RTX PRO no tienen medición de YOLO publicada: salen «sin medición», no con un número inventado; tu compu, la Mac y la workstation tampoco');
  ok(cerca(sm.lat, sm.t_dec + sm.t_lote + sm.t_inf, 1e-9) && cerca(sm.t_lote, 1000 / 5, 1e-9) && cerca(sm.t_inf, (40 * 1) / (sm.cap / 1) * 1000, 1e-9) && cerca(vs.carga.red, 40 * 4, 1e-9) && cerca(vs.carga.disco_tb, (160 * 86400 * 30) / 8 / 1e6, 1e-9),
    `la latencia = decodificar + esperar el lote + inferir = ${f(sm.t_dec, 2)} + ${f(sm.t_lote, 0)} + ${f(sm.t_inf, 0)} = ${f(sm.lat, 0)} ms; la red 40 × 4 = ${f(vs.carga.red, 0)} Mbps y la grabación ${f(vs.carga.disco_tb, 1)} TB en 30 días`);
  const vm = DM.dimensionar(T, { tarea: 'vision', camaras: 40, modelo_v: 'm', tarea_v: 'seguir' }), l4m = veq(vm, 'l4', 1);
  ok(cerca(l4m.vision.cap, 1123 * (VT.t4_ms.s / VT.t4_ms.m) * (984 / 1123), 1e-9) && veq(vm, 't4', 1).sin_medicion.includes('tracker') && l4m.sin_medicion.includes('tu_modelo'),
    `YOLO26m con tracker en la L4: 1,123 × ${VT.t4_ms.s} ÷ ${VT.t4_ms.m} ms × 984 ÷ 1,123 = ${f(l4m.vision.cap, 0)}/s; en la T4 el tracker no tiene medición y va al piloto`);
  ok(VM.teselas(1920, 1080, 640, 0.2, true).n === 9 && VM.teselas(3840, 2160, 640, 0.2, true).n === 33 && VM.teselas(640, 640, 640, 0.2, true).n === 1 && VT.sahi.traslape === 0.2,
    'las teselas de SAHI (640 con traslape de 0.2, más el cuadro completo): 9 en 1080p y 33 en 4K');
  const v4 = DM.dimensionar(T, { tarea: 'vision', camaras: 40, resolucion: '4k', codec: 'h265', salir: 'si' });
  ok(cerca(v4.carga.decod, 40 * 30 * 4, 1e-9) && cerca(v4.carga.bitrate, 4 * VT.bitrate.k265 * VT.bitrate.k4, 1e-9) && v4.avisos.includes('camara_4k') && v4.avisos.includes('vision_nube') && v4.principal !== 'api' && v4.costo.api === null,
    `40 cámaras 4K en H.265: decodificar pesa 4 cuadros 1080p cada uno (${f(v4.carga.decod, 0)}/s), el bitrate × ${f(VT.bitrate.k265, 2)} (H.265) × ${f(VT.bitrate.k4, 2)} (4K) = ${f(v4.carga.bitrate, 1)} Mbps; aunque los datos puedan salir, no hay precio por token que inventar`);
  const vx = DM.dimensionar(T, { tarea: 'vision', camaras: 40, resolucion: '4k', tiling: true, caida: 'n1' });
  ok(!vx.mejor || vx.mejor.estado !== 'pasa', `40 cámaras 4K con teselas y N+1: ni con 4 GPUs (${vx.carga.inf} inferencias/s); la página lo dice en vez de inventar`);
  // ---------------------------------------------------------------- fase 5: audio por lote, VLM y afinar
  const AUM = await import('../motor/audio.mjs'), VLM = await import('../motor/vlm.mjs'), AF = await import('../motor/afinar.mjs');
  const gpuDe = (id) => T.gpus.gpus.find((g) => g.id === id);
  const bL = AUM.banda(T.audio.rtfx_a100, T.audio.a100, gpuDe('l40s').ancho_banda_gbs, gpuDe('l40s').fp16_tflops_denso);
  const bS = AUM.banda(T.audio.rtfx_a100, T.audio.a100, gpuDe('rtx-pro-6000-blackwell-server').ancho_banda_gbs, gpuDe('rtx-pro-6000-blackwell-server').fp16_tflops_denso);
  ok(Math.round(bL.lo) === 85 && Math.round(bL.hi) === 232 && Math.round(bS.lo) === 157 && Math.round(bS.hi) === 321,
    `el RTFx de Whisper como la ficha de la financiera: L40S ${f(bL.lo, 2)}–${f(bL.hi, 2)}× y RTX PRO 6000 Server ${f(bS.lo, 0)}–${f(bS.hi, 0)}× (200× de la A100 por ancho de banda y por FP16)`);
  const fin = DM.dimensionar(T, { tarea: 'audio', caida: 'n1', lugar: 'cuarto' });
  const cu = (x, id) => (x.cuentas.find((c) => c.id === id) || {}).valor;
  ok(fin.elegido === '4u' && fin.mejor.gpu === 'l40s' && fin.mejor.noche_pico_h <= 6.8 && fin.mejor.noche_caida_h <= 6.8 && cerca(cu(fin, 'a_noche'), (800 * 2) / bL.lo / fin.mejor.gpus, 1e-9) && fin.costo.api === 800 * 60 * 30 * 0.006 && fin.caso && fin.caso.id === 'financiera' && fin.piloto.medir.includes('rtfx'),
    `la noche de la financiera (800 h, pico × 2, ventana 6.8 h, N+1): ${fin.mejor.etiqueta}, ${f(fin.mejor.noche_pico_h, 2)} h el día pico y ${f(fin.mejor.noche_caida_h, 2)} h con una GPU caída; la API serían US$${f(fin.costo.api, 0)} al mes (800 × 60 × 30 × 0.006)`);
  const chico = DM.dimensionar(T, { tarea: 'audio', audio_dia: 20 });
  ok(chico.elegido === 'compu' && chico.mejor.equipo === 'cpu' && chico.avisos.includes('audio_cpu_cabe') && cerca(cu(chico, 'a_rtfx_cpu'), 780 / 102, 1e-9),
    `20 horas al día caben en CPU con faster-whisper small (RTFx ${f(780 / 102, 2)}: 780 s de audio en 102 s): ${f(chico.mejor.noche_pico_h, 1)} h de noche, sin comprar GPU`);
  const dH = (800 * 31) / 3600;
  const diar = DM.dimensionar(T, { tarea: 'audio', diarizar: true });
  ok(Math.abs(dH - 6.9) < 0.05 && diar.avisos.includes('diarizar_pesa') && diar.escalones.compu.configs[0].fallas.some((x) => x.porque === 'sin_diarizacion_cpu') && (!diar.mejor || diar.mejor.gpus >= 2),
    `saber quién habla: 800 h × 31 s ÷ 3600 = ${f(dH, 1)} h de H100 cada noche (la ficha); en CPU no hay medición y con GPU pide ${diar.mejor ? diar.mejor.etiqueta : 'más que un 4U'}`);
  const cl = DM.dimensionar(T, { tarea: 'chat', extra_whisper: true, extra_embed: true });
  ok(cu(cl, 'x_whisper') === T.audio.whisper_gb && cl.carga.residentes_gb >= T.audio.whisper_gb + cu(cl, 'x_embed') && cl.avisos.includes('extras_aparte') && DM.dimensionar(T, { tarea: 'chat', extra_whisper: true, extras_cuando: 'dia' }).avisos.includes('extras_chocan'),
    `varias tareas a la vez: el chat con Whisper (${T.audio.whisper_gb} GB, la ficha de la clínica) y los embeddings (${cu(cl, 'x_embed')} GB) residentes resta ${f(cl.carga.residentes_gb, 1)} GB por GPU: ${cl.mejor ? cl.mejor.etiqueta : '—'}`);
  const Mq = T.vlm.modelos.qwen27, Mg = T.vlm.modelos.gemma4;
  const tq150 = VLM.tokensImagen(Mq, { imagen: 'pagina', dpi: 150 }, T.vlm.hoja), tg150 = VLM.tokensImagen(Mg, { imagen: 'pagina', dpi: 150 }, T.vlm.hoja);
  const tf = VLM.tokensImagen(Mq, { imagen: 'foto', foto_ancho: 1920, foto_alto: 1080 }, T.vlm.hoja);
  ok(tq150.tokens === 2080 && tq150.h === 1664 && tq150.w === 1280 && tg150.tokens === 266 && tf.tokens === 2040 && VLM.tokensQwen(10000, 10000, Mq.pre).tokens <= Mq.pre.max_px / 1024,
    `los tokens de una imagen: una hoja carta a 150 dpi son (1,664 ÷ 32) × (1,280 ÷ 32) = ${tq150.tokens} con Qwen y ${tg150.tokens} con Gemma 4 (tope 280); una foto 1080p, ${tf.tokens}; una enorme se recorta a max_pixels`);
  const pdf = DM.dimensionar(T, { tarea: 'vlm', paginas: 50 }), pdf60 = DM.dimensionar(T, { tarea: 'vlm', paginas: 50, ttft_meta: 60 });
  ok(pdf.carga.Np === 300 + 50 * 2080 && pdf.avisos.includes('vlm_ttft_largo') && pdf.carga.vlm.ttft_chico && pdf60.elegido === 'workstation' && pdf60.mejor.vit && cu(pdf, 'vlm_vit') > 700,
    `un PDF escaneado de 50 hojas: ${f(pdf.carga.Np, 0)} tokens de prompt y ${f(cu(pdf, 'vlm_vit'), 0)} TFLOP del encoder; con 8 s de meta pide ${pdf.mejor ? pdf.mejor.etiqueta : '—'} y lo avisa (un equipo chico tarda ${f(pdf.carga.vlm.ttft_chico.t, 0)} s); con 60 s basta ${pdf60.mejor.etiqueta}`);
  const C8 = T.lora.modelos.llama8;
  const lo8 = DM.dimensionar(T, { tarea: 'lora', modelo: 'llama8' });
  ok(AF.entrenables(C8, 16).n === 41943040 && lo8.elegido === 'workstation' && lo8.mejor.lora.total < 12 && lo8.mejor.horas < 24 && lo8.costo.renta_min && lo8.costo.renta < 5 && lo8.avisos.includes('lora_renta_si_pudieran') && lo8.piloto.corrida,
    `una QLoRA de Llama 3.1 8B (5 M tokens × 3 épocas, r = 16): ${f(AF.entrenables(C8, 16).n / 1e6, 1)} M parámetros entrenables, ${f(lo8.mejor.lora.total, 1)} GB por GPU, ${f(lo8.mejor.horas, 1)} h en ${lo8.mejor.etiqueta}; rentada, una corrida de US$${f(lo8.costo.renta, 2)} (${lo8.costo.renta_min.etiqueta})`);
  const lo70 = DM.dimensionar(T, { tarea: 'lora', modelo: 'llama70', metodo: 'lora', salir: 'si' });
  const lsin = DM.dimensionar(T, { tarea: 'lora', modelo: 'moe' });
  ok(lo70.principal === 'renta' && lo70.escalones.workstation.configs.find((c) => c.etiqueta === '1×maxq').fallas.some((x) => x.porque === 'no_cabe') && lsin.avisos.includes('lora_sin_modelo') && lsin.escalones.racks.descartado === 'lora_sin_modelo',
    `una LoRA de Llama 3.3 70B en 16 bits pide ${f(lo70.costo.renta_min ? lo70.costo.renta_min.gpus : 0, 0)} GPUs rentadas (no cabe en una de 96 GB): lo honesto es «renta unas horas»; el MoE no se calcula para afinar`);
  const { vista } = await import('../site/calculadora-vista.js');
  const escenarios = { ...corre, jetson: j, compu: tc, unificada: mac, workstation: ws, escala: g405, racks: rk, api, codigo: cod, codigo_largo: largo, documentos: doc, vision_borde: vb, vision_servidor: vs, vision_seguir: vm, vision_4k: v4, vision_no_cabe: vx, audio_financiera: fin, audio_cpu: chico, audio_diarizar: diar, extras: cl, vlm_pdf: pdf, vlm_pdf60: pdf60, vlm_gemma: DM.dimensionar(T, { tarea: 'vlm', modelo_vlm: 'gemma4' }), lora_8b: lo8, lora_70b: lo70, lora_moe: lsin };
  for (const lang of ['es', 'en']) {
    const tx = { ...json('content', 'textos', `${lang}.json`).calculadora, sims: {} };
    const malas = [];
    for (const [nom, x] of Object.entries(escenarios)) {
      try {
        const v = vista(x, T, tx, { build: 'x', enlace: 'https://x/', hoy: '2026-12-08' });
        if (/undefined|NaN|\{[a-z_]+\}/.test(v.html.replace(/<[^>]+>/g, ' ')) || !v.titulo) malas.push(`${nom}: ${(v.html.replace(/<[^>]+>/g, ' ').match(/.{0,40}(undefined|NaN|\{[a-z_]+\}).{0,40}/) || [''])[0]}`);
      } catch (e) { malas.push(`${nom}: ${e.message}`); }
    }
    const vhtml = vista(vs, T, tx, { build: 'x', enlace: 'https://x/', hoy: '2026-12-08' }).html;
    const vurl = (vhtml.match(/class="btn[^"]*" href="([^"]*\/simuladores\/vision\/[^"]*)"/) || [])[1] || '';
    const vq = new URLSearchParams(vurl.replace(/&amp;/g, '&').split('?')[1] || '');
    ok(vurl && vq.get('camaras') === '40' && vq.get('fps') === String(vs.carga.fps) && vq.get('equipo') === vs.mejor.vision.eq && vhtml.includes(tx.r.vision_sim) && (vhtml.match(/class="btn[^"]*" href="[^"]*\/simuladores\//g) || []).length === 1 && !vhtml.includes('próximamente'),
      `visión (${lang}): un solo botón, a «Visión en tiempo real» con tus números (${vurl.split('?')[1]}), y la línea que lo explica`);
    ok(!malas.length, `la vista (${lang}) pinta los ${Object.keys(escenarios).length} escenarios sin undefined, NaN ni {marcadores} sueltos${malas.length ? `: ${malas.join(' | ')}` : ''}`);
  }
}

console.log('«Visión en tiempo real», «Hazla trabajar» (motor/camaras.mjs: las cuentas de la calculadora, con el lote y el tracker)');
{
  const sim = simuladores.find((x) => x.id === 'vision');
  const VJ = json('content', 'calculadora', 'vision.json');
  const D = JSON.parse(JSON.stringify(datosVisionSim(sim, VJ, { equipos, gpus: datos.gpus })));
  const CA = await import('../motor/camaras.mjs');
  const T = JSON.parse(JSON.stringify(datosCalculadora(json('content', 'calculadora', 'calculadora.json'), cargar(), { EL })));
  const e = (x) => ({ ...D.inicial, ...x });
  const fl = (x) => CA.flujo(D, e(x));
  // 1. las mismas cuentas que la calculadora: 8 cámaras en la Orin Nano, 40 en una T4
  const vb = DM.dimensionar(T, { tarea: 'vision', lugar: 'borde', camaras: 8 }), nano = vb.escalones.jetson.configs.find((c) => c.vision && c.vision.eq === 'nano');
  const r8 = fl({ equipo: 'nano', camaras: 8 });
  ok(nano && cerca(r8.dec_cap, nano.vision.dec_cap, 1e-9) && cerca(r8.inf_cap, nano.vision.cap, 1e-9) && cerca(r8.dec_dem, vb.carga.decod, 1e-9) && cerca(r8.inf_dem, vb.carga.inf, 1e-9) && r8.ok,
    `8 cámaras en la Orin Nano, como la calculadora: decodifica ${f(r8.dec_dem, 0)} de ${f(r8.dec_cap, 0)} cuadros/s, infiere ${f(r8.inf_dem, 0)} de ${f(r8.inf_cap, 0)}/s; ${f(r8.lat, 0)} ms por cuadro`);
  const vs = DM.dimensionar(T, { tarea: 'vision', camaras: 40 }), t4 = vs.escalones['4u'].configs.find((c) => c.vision.eq === 't4' && c.gpus === 1);
  const r40 = fl({ equipo: 't4', gpus: 1, camaras: 40 });
  ok(cerca(r40.inf_cap, t4.vision.cap, 1e-9) && cerca(r40.dec_cap, t4.vision.dec_cap, 1e-9) && r40.ok && r40.lat < D.inicial.latencia_ms,
    `40 cámaras en una T4: infiere ${f(r40.inf_dem, 0)} de ${f(r40.inf_cap, 0)}/s, ${f(r40.lat, 0)} ms por cuadro (meta ${D.inicial.latencia_ms})`);
  // 2. las fallas: cada escenario falla en lo suyo y el inicial en nada (la fila no es una falla: va aparte)
  const esc = (k) => fl(k === 'inicial' ? {} : D.fallas[k]);
  const espera = { inicial: [], decodificador: ['decodificar'], lote: ['latencia'], cuatro_k: ['decodificar', 'disco'], red: ['red'], disco: ['disco'], fps30: ['inferir'], poe: ['poe'], nvr: ['nvr'], teselas: ['inferir'], fila: [] };
  const mal = Object.entries(espera).filter(([k, fs]) => esc(k).fallas.join() !== fs.join()).map(([k]) => `${k}: ${esc(k).fallas.join()}`);
  ok(!mal.length && Object.keys(D.fallas).length === 10, `cada escenario falla en lo suyo${mal.length ? `: ${mal.join(' | ')}` : ''}`);
  const dec = esc('decodificador'), lote = esc('lote'), k4 = esc('cuatro_k');
  ok(dec.inf_uso < 0.6 && dec.dec_uso > 1.9, `el decodificador se acaba antes que la GPU: decodificar al ${f(100 * dec.dec_uso, 0)} %, la GPU al ${f(100 * dec.inf_uso, 0)} %`);
  ok(cerca(lote.t_espera, 4 * 1000 / D.inicial.fps, 1e-9) && lote.lat > D.inicial.latencia_ms && fl({ ...D.fallas.lote, lote: 1 }).ok, `el lote de 4 vueltas espera ${f(lote.t_espera, 0)} ms: ${f(lote.lat, 0)} ms por cuadro; con 1 vuelta, a tiempo`);
  ok(cerca(k4.inf_dem, fl({ ...D.fallas.cuatro_k, resolucion: '1080p' }).inf_dem, 1e-9) && cerca(k4.dec_dem / fl({ ...D.fallas.cuatro_k, resolucion: '1080p' }).dec_dem, 4, 1e-9), 'la cámara 4K pesa 4 veces en el decodificador y nada en la inferencia');
  // 3. cuántas caben, de chico a grande, y el tope del panel
  const cab = Object.fromEntries(D.orden.map((id) => [id, CA.caben(D, e({ equipo: id, gpus: 1 }))]));
  ok(cab.nano === 8 && cab.nano < cab.nx && cab.nx <= cab.agx && cab.t4 < cab.l4 && cab.l4 <= D.camaras_max, `caben (1080p30 H.264 a ${D.inicial.fps} cuadros/s): ${D.orden.map((id) => `${id} ${cab[id]}`).join(', ')}`);
  // 4. la precarga redondea a las opciones del simulador
  ok(CA.cercano(CA.OPCIONES.fps, 4) === 5 && CA.cercano(CA.OPCIONES.fps, 12) === 10 && CA.cercano(CA.OPCIONES.red, 2500) === 1000 && CA.cercano(CA.OPCIONES.dias, 45) === 30, 'la precarga redondea: 4 → 5 cuadros/s, 12 → 10, 2.5 GbE → 1 GbE, 45 → 30 días');
  ok(D.metas.length === 10 && D.orden.every((id) => D.equipos[id]) && D.orden.length === 6, 'los 6 equipos con medición y las 10 metas');
  // 5. la parte B (fase 7B): el PoE por clase, el NVR, las teselas, el re-ID, la fila M/D/1 y más de un 4U
  const { urlVision } = await import('../site/calculadora-vista.js');
  const uT = new URLSearchParams(urlVision(DM.dimensionar(T, { tarea: 'vision', camaras: 40, tiling: true, reid: true })).split('?')[1]), u0 = new URLSearchParams(urlVision(vs).split('?')[1]);
  ok(uT.get('teselas') === 'si' && uT.get('reid') === 'si' && !u0.has('teselas') && !u0.has('reid'), 'la calculadora manda las teselas y el re-ID al simulador (solo si los pediste)');
  const P = D.poe;
  const poeC = fl({ equipo: 't4', camaras: 16, switch: 'chico' }), poeG = fl({ equipo: 't4', camaras: 16, switch: 'grande' }), poe17 = fl({ equipo: 't4', camaras: 17, switch: 'grande' });
  ok(P.clase_w === 15.4 && P.cam_w === 7 && P.switches.grande.w === 250 && P.switches.chico.w === 150 && poeC.poe.prenden === Math.floor(150 / 15.4) && poeC.fallas[0] === 'poe' && !poeC.sin_perder
    && poeG.poe.prenden === 16 && cerca(poeG.poe.dem, 16 * 15.4, 1e-9) && !poeG.fallas.includes('poe') && poe17.poe.switches === 2 && poe17.poe.prenden === 17 && cerca(poeC.inf_dem, 9 * D.inicial.fps, 1e-9),
    `PoE por clase: 16 cámaras apartan ${f(poeG.poe.dem, 1)} W; el de 250 W alcanza, el de 150 W prende ${poeC.poe.prenden} (y solo esas se analizan); con 17, dos switches`);
  const nv = esc('nvr'), nv1080 = fl({ ...D.fallas.nvr, resolucion: '1080p' }), nvTb = fl({ ...D.fallas.nvr, resolucion: '1080p', disco_tb: 128 });
  ok(nv.graba === 'nvr' && nv.nvr.mbps > D.nvr.mbps && nv.fallas.includes('nvr') && !nv1080.fallas.includes('nvr') && nvTb.disco_cap === D.nvr.bahias * D.nvr.tb_disco && nvTb.nvr.recorta && fl({ camaras: 40, graba: 'nvr', equipo: 't4' }).nvr.nvrs === 3,
    `el NVR: 16 cámaras 4K le mandan ${f(nv.nvr.mbps, 0)} de ${D.nvr.mbps} Mbps; en 1080p, ${f(nv1080.nvr.mbps, 0)}; su disco topa en ${nvTb.disco_cap} TB; 40 cámaras, 3 NVR`);
  const vt = DM.dimensionar(T, { tarea: 'vision', camaras: 40, tiling: true }), te = fl({ equipo: 'l4', gpus: 1, camaras: 40, teselas: 'si' });
  ok(te.teselas === vt.carga.teselas && te.teselas === 9 && cerca(te.inf_dem, vt.carga.inf, 1e-9) && te.fallas.includes('inferir'), `las teselas, como la calculadora: ${te.teselas} por cuadro 1080p, ${f(te.inf_dem, 0)} inferencias/s en 40 cámaras (una L4 da ${f(te.inf_cap, 0)})`);
  const ri = fl({ equipo: 't4', camaras: 40, reid: 'si' });
  ok(ri.sin_medicion.includes('reid') && cerca(ri.inf_dem, r40.inf_dem, 1e-9) && cerca(ri.lat, r40.lat, 1e-9), 'el re-ID se marca sin medición y no inventa un número');
  const fi = esc('fila'), t40 = fl({ equipo: 't4', gpus: 1, camaras: 40 }), mu = 1, lam = 0.5;
  ok(cerca(CA.md1(lam, mu), lam / (2 * mu * (mu - lam)), 1e-12) && cerca(CA.md1(lam, mu), (lam / mu) / (2 * mu * (1 - lam / mu)), 1e-12) && CA.md1(1, 1) === Infinity
    && fi.fila_modelo && fi.t_fila > 50 && t40.t_fila < 5 && cerca(fi.lat_fila, fi.lat_sin_fila + fi.t_fila, 1e-9) && !fi.fallas.includes('latencia') && !r8.fila_modelo && r8.t_fila === 0,
    `la fila M/D/1 (un modelo): al ${f(100 * t40.dec_uso, 0)} % son ${f(t40.t_fila, 1)} ms, al ${f(100 * fi.dec_uso, 0)} % ${f(fi.t_fila, 0)} ms (aparte de la meta); en la Orin Nano (un piso) no se modela`);
  let g = 1; while (g < D.max_gpus && !fl({ equipo: 'l4', gpus: g, camaras: D.camaras_max, teselas: 'si', grabar: false }).sin_perder) g++;
  const dos = fl({ equipo: 'l4', gpus: g, camaras: D.camaras_max, teselas: 'si', grabar: false });
  ok(D.max_gpus === 8 && D.por_4u === 4 && g > 4 && dos.sin_perder && dos.servidores === Math.ceil(g / 4) && fl({ equipo: 'l4', gpus: 4 }).servidores === 1,
    `más de un 4U: ${D.camaras_max} cámaras con teselas piden ${g} L4, ${dos.servidores} servidores`);
  // «Ármala»: el borde de 16 cámaras, con los números que pone el build en la página (corre después del build)
  let pg = null; try { pg = JSON.parse(readFileSync(new URL('../dist/simuladores/vision/index.html', import.meta.url), 'utf8').match(/id="datos-equipo">([\s\S]*?)<\/script>/)[1]); } catch { pg = null; }
  const AV = pg && pg.armado;
  if (!AV) ok(false, '«Ármala» de visión: no está en dist/ (corre npm run build antes)');
  else {
    const arma = (cambios = {}) => { const e = nuevoArmado(); for (let i = pendiente(e, AV.pasos); i !== -1; i = pendiente(e, AV.pasos)) { const p = AV.pasos[i]; hacer(e, AV.pasos, p.id, cambios[p.id]); } return encenderVision(e, AV.pasos, { num: AV.num }); };
    const sano = arma(), chico = arma({ switch: 'chico' }), sinNvr = arma({ nvr: 'sin' }), nadie = arma({ nvr: 'sin', discos: 'sin' }), jet = arma({ servidor: 'sin' }), vacio = arma({ servidor: 'sin', jetson: 'sin' }), medio = arma({ gpus: 'medio' });
    ok(sano.arranca && !sano.alto.length && !sano.avisos.length && sano.fases.join() === 'switch,poe_todas,nvr,smi,analiza' && sano.cifras.prenden === 16,
      `bien armado: las 16 cámaras prenden, el NVR graba y la T4 analiza (${sano.fases.join(' → ')})`);
    ok(chico.avisos.join() === 'poe_presupuesto' && chico.fases[1] === 'poe_corto' && chico.cifras.prenden === 9 && chico.cifras.apagadas === 7 && chico.cifras.presupuesto === '150' && chico.cifras.pide === '246.4',
      'el switch chico: prenden 9 de 16 (246.4 W de 150 W)');
    ok(sinNvr.avisos.join() === 'sin_nvr' && sinNvr.fases.includes('graba_servidor') && nadie.avisos.join() === 'sin_grabar' && jet.avisos.includes('jetson_no_alcanza') && jet.fases.includes('analiza_jetson_corta')
      && vacio.alto.join() === 'sin_equipo' && !vacio.arranca && medio.alto.join() === 'gpu_medio' && medio.fases.includes('smi_vacio') && !medio.cifras.srv_dias.includes('%'),
      'fallas: sin NVR graba el servidor; sin discos nadie graba; la Jetson sola no alcanza; sin equipo nadie analiza; la T4 a medias no se ve');
    ok(AV.pasos.map((p) => p.id).join() === 'camaras,switch,poe,nvr,nvr_red,jetson,jetson_red,servidor,gpus,discos,subida' && Object.keys(AV.fallas).every((k) => [...sano.alto, ...['poe_presupuesto', 'sin_nvr', 'sin_grabar', 'jetson_no_alcanza', 'sin_equipo', 'gpu_medio']].includes(k)),
      'el orden de instalación: las cámaras, el switch, sus cables, el NVR, la Jetson y el servidor; cada falla tiene su paso');
  }
}

console.log('La precarga: de la calculadora a los 4 simuladores con motor continuo (motor/precarga.mjs, fase 6)');
{
  const PR = await import('../motor/precarga.mjs');
  const { urlPrecarga, PRECARGA } = await import('../site/calculadora-vista.js');
  const T = JSON.parse(JSON.stringify(datosCalculadora(json('content', 'calculadora', 'calculadora.json'), cargar(), { EL })));
  const tx = json('content', 'textos', 'es.json').calculadora;
  // los datos de cada simulador, tal como los recibe la página (dist/, del build que corre antes: npm run check)
  const datosDe = (id) => { try { return JSON.parse(readFileSync(new URL(`../dist/simuladores/${id}/index.html`, import.meta.url), 'utf8').match(/id="datos-equipo">([\s\S]*?)<\/script>/)[1]).correr; } catch { return null; } };
  const DS = Object.fromEntries(Object.keys(PRECARGA).map((id) => [id, datosDe(id)]));
  ok(Object.values(DS).every((D) => D && D.precarga && D.precarga.tx && D.precarga.calc === '/calculadora/') && DS['servidor-despacho'].precarga.modelo,
    'los 4 simuladores traen la caja de la precarga y la vuelta a /calculadora/ (corre después del build)');
  const fn = { jetson: PR.precargaJetson, 'tu-compu': PR.precargaCaja, 'memoria-unificada': PR.precargaCaja, workstation: PR.precargaTaller, 'servidor-despacho': PR.precargaServir };
  const q = (o) => new URLSearchParams(o);
  // 1. el redondeo
  ok(PR.cercano([512, 6000], 1000) === 512 && PR.cercano([512, 6000], 3500) === 6000 && PR.cercano([1, 8], 3.8) === 1 && PR.cercano([1, 8], 4.5) === 8 && PR.cercano([1, 3], 2) === 3
    && PR.cabeEn([1024, 4096, 16384], 1000) === 1024 && PR.cabeEn([1024, 4096, 16384], 6500) === 16384 && PR.cabeEn([4096, 8192], 50000) === 8192,
    'redondea a la opción más cercana (en empate, la más grande) y el contexto, al más chico donde cabe la conversación');
  // 2. sin parámetros (o con otros que no son suyos), todo queda igual que hoy
  ok(Object.entries(fn).every(([id, f]) => { const r = f(DS[id], q('')); const r2 = f(DS[id], q({ camaras: '12', fps: '5', otra: 'x' })); return !r.aplica && !Object.keys(r.est).length && !Object.keys(r.dx).length && !r2.aplica; }),
    'sin parámetros de la calculadora no cambia nada: ni el estado, ni los números fijos, ni la caja');
  // 3. el viaje completo: lo que sale de la calculadora llega igual (o redondeado y dicho) al simulador de su escalón
  const viajes = {
    jetson: { lugar: 'borde', modelo: 'llama8', personas: 3, entrada: 800, salida: 200 },
    'tu-compu': { tu_compu: 'rtx-4090', modelo: 'llama8', personas: 2, caida: 'no', entrada: 1000 },
    'memoria-unificada': { modelo: 'qwen32', personas: 2, caida: 'no', entrada: 1000 },
    workstation: { personas: 137 },
    'servidor-despacho': {},
  };
  for (const [id, r] of Object.entries(viajes)) {
    const x = DM.dimensionar(T, r), u = urlPrecarga(id, x, T, tx, 'personas=137'), D = DS[id];
    const p = u ? fn[id](D, new URL(u, 'https://x.invalid').searchParams) : null, m = x.mejor, e = p ? p.est : {};
    const igual = !p ? false : id === 'jetson' ? e.jetson === m.equipo && e.modelo === 'l8b' && e.formato === 'int4' && e.escritorio === false && e.contexto === m.contexto
      : id === 'tu-compu' ? e.equipo === m.equipo && e.modelo === 'l8b' && e.so === 'linux' && e.np === 1 && e.capas === D.modelos.l8b.capas && e.fuente_w === D.equipos[m.equipo].sistema_w && e.contexto === m.contexto && e.prompt === D.prompts.corto && p.items.some((i) => i.k === 'prompt_r' && i.de === 1000)
      : id === 'memoria-unificada' ? e.equipo === m.equipo && e.modelo === 'q32b' && e.contexto === m.contexto && e.so === undefined
      : id === 'workstation' ? e.tarjeta === m.gpu && e.gpus === m.gpus && e.modo === 'replicas' && e.modelo === 'qwen32' && p.dx.prompt === x.carga.Np && D.conversaciones.includes(e.conversaciones)
      : e.opcion === 'D' && p.dx.demanda_h === 750 && cerca(p.dx.lam, m.lam, 1e-3) && p.items[0].k === 'opcion' && !p.items.some((i) => i.k === 'fijo');
    ok(x.elegido === PRECARGA[id] && u && u.includes('calc=personas%3D137') && p.aplica && igual, `${id}: la calculadora saca ${m ? m.etiqueta : '—'} y el simulador abre con eso (${p ? p.items.map((i) => i.k).join(', ') : 'sin URL'})`);
  }
  // 4. lo que se redondea, se dice
  const J = PR.precargaJetson(DS.jetson, q({ jetson: 'agx', contexto: '5000' }));
  const W = PR.precargaTaller(DS.workstation, q({ tarjeta: 'maxq', gpus: '2', modo: 'tp', modelo: 'qwen32', de_modelo: 'Llama 3.1 8B', conversaciones: '3.8', prompt: '1234.4' }));
  ok(J.est.contexto === 16384 && J.items.some((i) => i.k === 'contexto_r' && i.de === 5000 && i.a === 16384)
    && W.est.modo === 'tp' && W.est.gpus === 2 && W.est.conversaciones === 1 && W.dx.prompt === 1234 && W.items.some((i) => i.k === 'modelo_r' && i.de === 'Llama 3.1 8B') && W.items.some((i) => i.k === 'conversaciones_r' && i.de === 3.8 && i.a === 1),
    'la Jetson: 5,000 tokens van en el contexto de 16,384; el taller: 3.8 a la vez → 1, tu Llama 8B → Qwen3 32B (dicho), y el prompt sin botones se toma tal cual');
  const SD = DS['servidor-despacho'];
  const s2 = PR.precargaServir(SD, q({ gpu: 'l40s', gpus: '2' })), s4 = PR.precargaServir(SD, q({ gpu: 'l40s', gpus: '4', n: '2', de: '4 × L40S (2 GPUs por copia)' })), sl4 = PR.precargaServir(SD, q({ gpu: 'l4', gpus: '1' }));
  const sx = PR.precargaServir(SD, q({ gpu: 'rtx-pro-6000-blackwell-server', gpus: '2', demanda: '513.75', personas: '137', entrada: '3000', de_modelo: 'Llama 3.1 8B' }));
  ok(s2.est.opcion === 'A' && s2.items[0].k === 'opcion_r' && s4.est.opcion === 'B' && s4.items[0].tp && sl4.est.opcion === 'P' && SD.opciones[sl4.est.opcion].gpu === 'l40s'
    && sx.est.opcion === 'D' && sx.dx.demanda_h === 514 && cerca(sx.dx.lam, 514 / 3600, 1e-12) && sx.items.some((i) => i.k === 'fijo' && i.entrada === 3000 && i.modelo === 'Llama 3.1 8B'),
    'el despacho: 2 L40S → A (3, en empate la más grande), 4 L40S en TP2 → B en réplicas (dicho), una L4 → la L40S; 513.75 preguntas/h → 514, y tu modelo y tu prompt, que no cambian aquí, se dicen');
  // 5. el p95 con tu llegada es la misma tanda del build: con la llegada del despacho da la tabla de la página, y con la
  // de la calculadora da lo que dice la calculadora (viendo la fila, 2 RTX PRO 6000 Server)
  const mismo = Object.keys(SD.opciones).filter((id) => !SD.opciones[id].descartada).every((id) => Object.keys(SD.repartos).every((r) => { const a = PR.p95Servir(SD, id, r).p95, b = SD.p95[id][r]; return a[0] === b[0] && a[1] === b[1]; }));
  const xd = DM.dimensionar(T, {}), Dl = { ...SD, lam: xd.mejor.lam };
  const fila = PR.p95Servir(Dl, 'D', 'menos-ocupada').p95[0];
  ok(mismo && cerca(fila, xd.mejor.ttft_fila, 0.03), `el p95 recalculado: igual a la tabla del build en las ${Object.keys(SD.opciones).length} opciones; con tu llegada, 2 SE viendo la fila dan ${f(fila, 2)} s (la calculadora: ${f(xd.mejor.ttft_fila, 2)} s)`);
  // 6. sin precarga: otras tareas y otros escalones llevan el enlace de siempre
  const lora = DM.dimensionar(T, { tarea: 'lora', modelo: 'llama8' }), au = DM.dimensionar(T, { tarea: 'audio' });
  ok(urlPrecarga('workstation', lora, T, tx) === null && urlPrecarga('servidor-despacho', au, T, tx) === null && urlPrecarga('la-torre', xd, T, tx) === null && urlPrecarga('workstation', xd, T, tx) === null,
    'LoRA, audio y los simuladores que no son del escalón elegido no reciben precarga (solo el enlace)');
}

function evaluarP95(q, n) { return { m: 1.96 * Math.sqrt((q * (1 - q)) / n), nmin: Math.ceil(Math.log(0.025) / Math.log(q)) }; }
console.log('La guía: las partes, el índice de lo verificado y las pruebas de aceptación (motor/guia.mjs, fase 7)');
{
  const GM = await import('../motor/guia.mjs');
  const { vistaGuia } = await import('../site/guia-vista.js');
  const T = JSON.parse(JSON.stringify(datosCalculadora(json('content', 'calculadora', 'calculadora.json'), cargar(), { EL })));
  const src = readFileSync(new URL('../motor/guia.mjs', import.meta.url), 'utf8');
  ok(!/from\s+['"]node:/.test(src) && !/import\(['"]node:/.test(src), 'el motor de la guía no usa node: (corre en el navegador)');
  const de = (q) => { const c = GM.deConsulta(T, q); const x = DM.dimensionar(T, c.r); return { ...c, x, g: GM.guia(T, x) }; };
  const pr = (g, id) => g.pruebas.find((p) => p.id === id);
  // 1. de la URL a las respuestas: con el tipo de cada pregunta; lo que no es una pregunta (o una opción que no existe) se ignora
  const c1 = GM.deConsulta(T, '?tarea=rag&personas=300&razona=1&modelo=nope&salir=si&inventada=3&entrada=-5');
  ok(c1.r.tarea === 'rag' && c1.r.personas === 300 && c1.r.razona === true && !('modelo' in c1.r) && c1.r.salir === 'si' && !('inventada' in c1.r) && !('entrada' in c1.r)
    && c1.tuyas.includes('personas') && c1.tuyas.includes('salir') && !c1.tuyas.includes('modelo'),
    'la consulta: personas=300 es un número, razona=1 un sí, salir=si una opción; el modelo que no existe, la pregunta inventada y la entrada negativa se ignoran');
  // 2. las tablas de la guía salen de las fichas: el plan de la prueba de carga del despacho y los datos de El cuarto
  const G = T.guia;
  ok(G.prueba.n === 1000 && G.prueba.repeticiones === 3 && G.prueba.calentamiento === 20 && G.prueba.variacion === 30 && G.prueba_fuentes.n.tipo === 'ficha' && G.ab.fuente_w === 1980 && G.ab.breaker === 20 && G.ups.apagar_min === 3 && G.ups.tabla.length > 2 && G.dgx.psus === 6,
    `el plan de la prueba de carga sale de la ficha del despacho (${G.prueba.n} peticiones × ${G.prueba.repeticiones}, ${G.prueba.calentamiento} de calentamiento, ± ${G.prueba.variacion} %), y la fuente de ${G.ab.fuente_w} W, el UPS y las ${G.dgx.psus} fuentes del DGX, de sus simuladores`);
  // 3. las respuestas típicas: 2 RTX PRO 6000 Server en un 4U
  const d = de('');
  const f0 = d.g.partes.filas, alt = f0.find((r) => r.alternativa);
  const sinAlt = f0.filter((r) => !r.alternativa && r.total !== null).reduce((a, r) => a + r.total, 0);
  ok(d.x.elegido === '4u' && f0.some((r) => r.id === 'gpu' && r.n === d.x.mejor.gpus) && f0.some((r) => r.id === 'chasis') && alt && alt.id === 'integrador' && cerca(d.g.partes.total, sinAlt, 1e-9)
    && f0.filter((r) => r.usd !== null).every((r) => r.fuente && /^https:\/\//.test(r.fuente.url) && /^\d{4}-\d{2}-\d{2}$/.test(r.fuente.fecha)),
    `las partes del 4U: ${f0.map((r) => `${r.id}${r.alternativa ? ' (alternativa)' : ''}`).join(', ')}; el total (US$${f(d.g.partes.total, 0)}) no suma la alternativa y cada precio trae su enlace y su fecha`);
  const t0 = pr(d.g, 'ttft_p95'), m0 = evaluarP95(0.95, 1000);
  ok(t0 && t0.vars.n === 1000 && cerca(t0.vars.banda, 100 * m0.m, 1e-9) && cerca(t0.vars.banda, 1.35, 0.01) && t0.vars.nmin === m0.nmin && m0.nmin === 72 && t0.esperado.valor === d.x.mejor.ttft_p95 && t0.pasa === (d.x.mejor.ttft_p95 <= d.x.carga.ttft),
    `el TTFT p95: ${t0.vars.n} peticiones a ${f(t0.vars.lam_h, 0)}/h (≈ ${f(t0.vars.min, 0)} min), el p95 a ± ${f(t0.vars.banda, 2)} puntos (mínimo ${t0.vars.nmin}); la calculadora espera ${f(t0.esperado.valor, 2)} s contra ${d.x.carga.ttft} s`);
  const ca = pr(d.g, 'circuito_a'), up = pr(d.g, 'ups');
  ok(ca && ca.vars.w === d.x.mejor.luz.w && ca.pasa === true && up && cerca(up.vars.min, CU.autonomiaMin({ ups: G.ups }, d.x.mejor.luz.w), 1e-9) && up.pasa === true,
    `el circuito A: ${f(ca.vars.w, 0)} W en una fuente de ${G.ab.fuente_w} W (${f(ca.vars.pct, 0)} %), ${f(ca.vars.amp, 1)} A de ${f(ca.vars.limite, 0)}; el UPS aguanta ${f(up.vars.min, 1)} min y apaga a los ${G.ups.apagar_min}`);
  ok(d.g.indice.armado.some((a) => a.sim === 'servidor-de-rack' && a.ancla === 'ar-t') && d.g.indice.armado.some((a) => a.sim === 'enchufalo') && d.g.indice.dojo.every((z) => /^https:\/\/dojo\.trueml\.app\//.test(z.url))
    && d.g.indice.docs.every((z) => /^https:\/\//.test(z.fuente) && /^\d{4}-\d{2}-\d{2}$/.test(z.consultado)) && d.g.indice.docs.some((z) => z.id === 'vllm_bench') && d.g.indice.docs.some((z) => z.id === 'nut_upsmon'),
    `el índice del 4U: ${d.g.indice.armado.length} páginas de armado, ${d.g.indice.dojo.length} estaciones del Dojo y ${d.g.indice.docs.length} documentos, cada uno «vigente al» su fecha`);
  // 4. 300 personas: 4 L40S; a fondo no caben en una sola fuente, y la guía lo dice
  const p3 = de('personas=300'), c3 = pr(p3.g, 'circuito_a');
  ok(c3 && c3.vars.w > G.ab.fuente_w && c3.pasa === false, `300 personas (${p3.x.mejor.etiqueta}): ${f(c3.vars.w, 0)} W no caben en una fuente de ${G.ab.fuente_w} W: la prueba del circuito A dice que no pasa`);
  // 5. las demás tareas y escalones
  const vi = de('tarea=vision&camaras=40'), vs = pr(vi.g, 'v_sin_perder'), mt = vi.x.mejor.metricas;
  ok(vs && vs.vars.dec === mt.decodificar.valor && vs.vars.dec_cap === mt.decodificar.meta && vs.vars.inf === mt.inferir.valor && vs.pasa === true && vi.g.partes.filas.some((r) => r.id === 'camaras') && vi.g.partes.filas.some((r) => r.id === 'disco') && vi.g.indice.docs.some((z) => z.id === 'deepstream'),
    `visión, 40 cámaras: decodificar ${f(vs.vars.dec, 0)} de ${f(vs.vars.dec_cap, 0)} cuadros/s e inferir ${f(vs.vars.inf, 0)} de ${f(vs.vars.inf_cap, 0)}; las cámaras y el disco en las partes, sin precio`);
  const je = de('lugar=borde&modelo=llama8&personas=3&entrada=800&salida=200');
  ok(je.x.elegido === 'jetson' && pr(je.g, 'prefill_jetson') && pr(je.g, 'ttft_p95_jornada') && je.g.partes.filas[0].id === 'jetson' && je.g.partes.filas[0].usd > 0,
    `la Jetson: ${je.g.partes.filas[0].equipo} a US$${f(je.g.partes.filas[0].usd, 0)}; a 3 personas la prueba de carga cabe en una jornada (${(pr(je.g, 'ttft_p95_jornada') || { vars: {} }).vars.n} peticiones) y se mide el prefill`);
  const un = de('modelo=qwen32&personas=2&entrada=1000&caida=no'), ud = pr(un.g, 'ttft_p95_dias');
  ok(un.x.elegido === 'unificada' && ud && ud.vars.n < ud.vars.nmin && ud.vars.jornadas === Math.ceil(ud.vars.nmin / ud.vars.n),
    `a 2 personas no caben ${ud ? ud.vars.nmin : '—'} peticiones en una jornada (${ud ? ud.vars.n : '—'}): la guía pide juntar ${ud ? ud.vars.jornadas : '—'} jornadas`);
  const ap = de('salir=si');
  ok(ap.x.principal === 'api' && pr(ap.g, 'api_ttft') && pr(ap.g, 'api_costo') && !pr(ap.g, 'circuito_a') && !pr(ap.g, 'ttft_p95') && ap.g.partes.filas.some((r) => r.id === 'gpu'),
    'API: se prueban el TTFT contra el endpoint, el examen y la factura, sin circuitos; las partes son las de tenerlo propio, por si aun así lo quieres');
  const au = de('tarea=audio'), lo = de('tarea=lora'), lr = de('tarea=lora&salir=si'), vl = de('tarea=vlm'), no = de('tarea=documentos&modo=noche');
  ok(pr(au.g, 'a_rtfx') && pr(au.g, 'a_noche') && pr(au.g, 'luz_torre') && pr(lo.g, 'l_memoria') && pr(lo.g, 'l_horas') && pr(lr.g, 'renta_corrida') && pr(vl.g, 'tokens_imagen') && pr(no.g, 'ventana'),
    'audio (RTFx, la noche, la torre en su contacto), LoRA (memoria, horas; rentada, la corrida), VLM (tokens por imagen) y el lote de noche (la ventana) tienen sus pruebas');
  const es4 = de('personas=4000');
  ok(['escala', 'racks'].includes(es4.x.elegido) && pr(es4.g, 'circuito_a_dgx') && es4.g.indice.docs.some((z) => z.id === 'dgx_b200'),
    `${es4.x.elegido}: la prueba del circuito A del DGX (${G.dgx.psus} fuentes, la tabla de NVIDIA) y su documentación`);
  // 6. la vista: en los dos idiomas, todos los escenarios, sin undefined, NaN ni {marcadores}; cada prueba con su texto
  const escenarios = { d, p3, vi, je, un, ap, au, lo, lr, vl, no, es4, vb: de('tarea=vision&lugar=borde&camaras=8'), mx: de('salir=mx'), doc: de('tarea=documentos'), tc: de('tu_compu=rtx-4090&modelo=llama8&personas=2&entrada=1000&caida=no'), aus: de('tarea=audio&salir=si') };
  for (const lang of ['es', 'en']) {
    const J = json('content', 'textos', `${lang}.json`);
    const tx = { ...J.calculadora, sims: Object.fromEntries(Object.entries(J.simuladores).map(([k, v]) => [k, v.titulo])) };
    const malas = [];
    for (const [nom, z] of Object.entries(escenarios)) {
      try {
        const v = vistaGuia(z.x, z.g, T, tx, { build: 'x', enlace: 'https://x/', volver: '/calculadora/', hoy: '2026-12-08', tuyas: z.tuyas });
        const vis = v.html.replace(/<[^>]+>/g, ' ');
        if (/undefined|NaN|\{[a-z_]+\}|\[object/.test(vis) || !v.titulo) malas.push(`${nom}: ${(vis.match(/.{0,40}(undefined|NaN|\{[a-z_]+\}|\[object).{0,40}/) || [''])[0]}`);
        if ((v.html.match(/data-prueba="/g) || []).length !== z.g.pruebas.length) malas.push(`${nom}: faltan pruebas`);
        for (const p of z.g.pruebas) if (!tx.guia.t[p.id] || !tx.guia.t[p.id].u || !tx.guia.t[p.id].c) malas.push(`${nom}: sin texto para ${p.id}`);
      } catch (e) { malas.push(`${nom}: ${e.message}`); }
    }
    ok(!malas.length, `la guía (${lang}) pinta los ${Object.keys(escenarios).length} escenarios sin undefined, NaN ni {marcadores}, con el umbral y el cómo de cada prueba${malas.length ? `: ${malas.join(' | ')}` : ''}`);
  }
}

// Fase 8: la fecha de la impresión es la local, y ningún módulo viejo de un service worker anterior se mezcla con una página nueva
console.log('\nFase 8: la fecha de la impresión y los scripts versionados');
{
  const { hoyLocal } = await import('../site/calculadora-vista.js');
  ok(hoyLocal(new Date(2026, 11, 8, 23, 30)) === '2026-12-08' && hoyLocal(new Date(2026, 0, 2, 0, 5)) === '2026-01-02', 'la fecha de la memoria y de la guía es la del reloj de quien imprime (a las 23:30 del 8 sigue siendo el 8), no la de UTC');
  const fuente = (f) => readFileSync(new URL(`../site/${f}`, import.meta.url), 'utf8');
  ok(['calculadora.js', 'guia.js'].every((f) => !fuente(f).includes('toISOString') && fuente(f).includes('hoyLocal()')), 'la calculadora y la guía ponen la fecha con hoyLocal(), sin toISOString');
  // los módulos piden lo suyo con rutas relativas (import.meta.url), así heredan el /v/<BUILD>/ de la página
  const absolutas = readdirSync(new URL('../site/', import.meta.url)).filter((f) => f.endsWith('.js') && f !== 'sw.js' && f !== 'tema.js')
    .filter((f) => /(?:fetch|Worker|import)\(\s*['"`]\/(?!\/)/.test(fuente(f)) || /from\s+['"]\//.test(fuente(f)));
  ok(!absolutas.length, `ningún script de site/ importa, pide ni arranca un Worker con una ruta absoluta (perdería el /v/<BUILD>/)${absolutas.length ? `: ${absolutas.join(', ')}` : ''}`);
  // el aviso dentro de una cuenta (la diarización) sale con sus marcadores llenos, en los dos idiomas
  {
    const { vista } = await import('../site/calculadora-vista.js');
    const T8 = JSON.parse(JSON.stringify(datosCalculadora(json('content', 'calculadora', 'calculadora.json'), cargar(), { EL })));
    const { deConsulta } = await import('../motor/guia.mjs');
    const xr = DM.dimensionar(T8, deConsulta(T8, '?tarea=audio&diarizar=1&audio_dia=100').r);
    const sueltos = ['es', 'en'].map((lang) => {
      const J = json('content', 'textos', `${lang}.json`);
      const tx = { ...J.calculadora, sims: Object.fromEntries(Object.entries(J.simuladores).map(([k, v]) => [k, v.titulo])) };
      const h = vista(xr, T8, tx, { build: 'x', enlace: 'https://x/', hoy: '2026-12-08' }).html;
      const avisos = (h.match(/<p class="cuenta__aviso">[^]*?<\/p>/g) || []).filter((p) => p.includes('caso-financiera'));
      return [lang, avisos.length, (h.replace(/<[^>]+>/g, ' ').match(/\{[a-z_]+\}/g) || [])];
    });
    ok(xr.respuestas.diarizar === true && sueltos.every(([, n, m]) => n > 0 && !m.length), `audio con diarización: el aviso de la cuenta sale con «la financiera» puesta, sin {marcadores} sueltos (${JSON.stringify(sueltos)})`);
  }
  // la guía del 4U dice que la suma de las partes y el servidor armado son dos cotizaciones (no cuadran exacto)
  {
    const { vistaGuia } = await import('../site/guia-vista.js'), GM = await import('../motor/guia.mjs');
    const T8 = JSON.parse(JSON.stringify(datosCalculadora(json('content', 'calculadora', 'calculadora.json'), cargar(), { EL })));
    const de8 = (q) => { const c = GM.deConsulta(T8, q); const x = DM.dimensionar(T8, c.r); return { x, g: GM.guia(T8, x) }; };
    const u4 = de8('?personas=300'), vi = de8('?tarea=vision&camaras=40');
    const alt = u4.g.partes.filas.find((f) => f.alternativa);
    const linea = ['es', 'en'].map((lang) => {
      const J = json('content', 'textos', `${lang}.json`);
      const tx = { ...J.calculadora, sims: Object.fromEntries(Object.entries(J.simuladores).map(([k, v]) => [k, v.titulo])) };
      const h = vistaGuia(u4.x, u4.g, T8, tx, { hoy: '2026-12-08' }).html, hv = vistaGuia(vi.x, vi.g, T8, tx, { hoy: '2026-12-08' }).html;
      const p = (h.match(/data-dos-cotizaciones>([^]*?)<\/p>/) || [])[1] || '';
      return p.includes(`US$${Math.round(u4.g.partes.total).toLocaleString('en-US')}`) && p.includes(`US$${Math.round(alt.total).toLocaleString('en-US')}`) && !/\{[a-z_]+\}/.test(p) && !hv.includes('data-dos-cotizaciones');
    });
    ok(alt && Math.round(alt.total) !== Math.round(u4.g.partes.total) && linea.every(Boolean), `la guía del 4U (4 L40S) dice que las partes (US$${Math.round(u4.g.partes.total)}) y el servidor armado (US$${alt && Math.round(alt.total)}) son dos cotizaciones, en es y en; la de visión no lo dice`);
    const txp = (lang) => json('content', 'textos', `${lang}.json`).sitio.precarga;
    ok(['es', 'en'].every((l) => txp(l).escenario_taller && /2 × P × T/.test(txp(l).escenario_taller)) && readFileSync(new URL('../site/taller.js', import.meta.url), 'utf8').includes('escenario_taller'), 'el taller de la workstation, cuando vienes de la calculadora, dice por qué su prefill sale más corto (sin el término de la atención)');
  }
  const dist = new URL('../dist/', import.meta.url);
  if (existsSync(new URL('sw.js', dist))) {
    const B = (readFileSync(new URL('sw.js', dist), 'utf8').match(/const BUILD = '([0-9a-f]{12})'/) || [])[1];
    const malas = [];
    for (const p of ['index.html', 'calculadora/index.html', 'calculadora/guia/index.html', 'simuladores/vision/index.html', 'en/calculadora/index.html', 'en/simuladores/servidor-despacho/index.html']) {
      const h = readFileSync(new URL(p, dist), 'utf8');
      const rutas = [...h.matchAll(/<script[^>]* src="([^"]+)"|<link rel="stylesheet" href="([^"]+)"/g)].map((m) => m[1] || m[2]);
      if (!rutas.length || rutas.some((r) => !r.startsWith(`/v/${B}/`)) || h.includes('__BUILD__')) malas.push(`${p}: ${rutas.join(' ')}`);
    }
    ok(B && !malas.length, `cada página carga su CSS y su JS desde /v/${B}/ (el BUILD de sw.js), sin «__BUILD__» sin llenar${malas.length ? `: ${malas.join(' | ')}` : ''}`);
    const sw = readFileSync(new URL('sw.js', dist), 'utf8');
    ok(/v\[1\] !== BUILD/.test(sw) && /fetch\(req\)/.test(sw), 'el service worker manda a la red lo de otro BUILD y sirve de su caché solo lo suyo');
    const vercel = JSON.parse(readFileSync(new URL('../vercel.json', import.meta.url), 'utf8'));
    ok((vercel.rewrites || []).some((r) => r.source === '/v/:build/:path*' && r.destination === '/:path*'), 'vercel.json reescribe /v/<BUILD>/… a la raíz');
  }
}

console.log('«Corre tu modelo», fase 1: el catálogo y el lector de config.json (motor/ficha.mjs)');
{
  const FI2 = await import('../motor/ficha.mjs');
  const leerCfg = (p) => readFileSync(new URL(`../content/calculadora/${p}`, import.meta.url), 'utf8');
  const src = readFileSync(new URL('../motor/ficha.mjs', import.meta.url), 'utf8');
  ok(!/from\s+['"]node:/.test(src) && !/import\(['"]node:/.test(src) && !/\bdocument\b|\bwindow\b/.test(src), 'motor/ficha.mjs no usa node: ni el DOM (corre en el navegador: el config.json pegado no sale de ahí)');
  const M = json('content', 'calculadora', 'modelos.json');
  const T = JSON.parse(JSON.stringify(datosCalculadora(json('content', 'calculadora', 'calculadora.json'), cargar(), { EL })));
  const TM = T.tu_modelo;
  const HM = Object.fromEntries(M.hechos.map((h) => [h.id, h]));
  const pct = (x) => `${(x * 100).toFixed(1)} %`;
  // 1. el catálogo: los 7 de la calculadora de tareas y los 12 nuevos, cada uno con su config.json leído
  const calcIds = json('content', 'calculadora', 'calculadora.json').modelos.map((m) => m.id);
  ok(TM.modelos.length === 19 && calcIds.every((id) => TM.modelos.some((m) => m.id === id && m.en_calculadora)) && TM.modelos.filter((m) => !m.en_calculadora).length === 12,
    `el catálogo tiene 19 modelos: los 7 de la calculadora de tareas (${calcIds.join(', ')}) y 12 nuevos`);
  // 2. la prueba que sostiene al lector (plan, sección 4): el conteo reproduce el total publicado de cada modelo, dentro de
  // la tolerancia. Contra la model card (si la card redondea, «~1T», se dice) y contra el checkpoint (exacto: la suma de sus tensores).
  for (const m of TM.modelos) {
    const raw = JSON.parse(leerCfg(M.modelos.find((x) => x.id === m.id).config.archivo));
    const r = FI2.leerConfig(JSON.stringify(raw));
    const dCard = Math.abs(r.P - m.declarado.P) / m.declarado.P;
    const tolCard = m.declarado.aprox ? 2 * FI2.TOLERANCIA : FI2.TOLERANCIA;
    const dCk = m.checkpoint ? Math.abs(r.P - m.checkpoint.P) / m.checkpoint.P : null;
    ok(r.ok && r.reconocida && dCard <= tolCard && (dCk === null || dCk <= 0.01) && r.P === m.ficha.P,
      `${m.nombre}: contados ${f(r.P / 1e9, 1)} B; la card dice ${m.declarado.aprox ? '≈ ' : ''}${f(m.declarado.P / 1e9, 1)} B (${pct(dCard)}, tolerancia ${pct(tolCard)})${dCk !== null ? `; el checkpoint ${f(m.checkpoint.P / 1e9, 1)} B (${pct(dCk)})` : ''}`);
    // los activos: cada card los cuenta a su manera (con las dos tablas de tokens, sin la de entrada o sin ninguna)
    if (m.declarado.A) {
      const h = r.campos.ancho.valor, V = r.campos.vocab.valor;
      const formas = { 'con las tablas': r.A, 'sin la tabla de entrada': r.A - V * h, 'sin tablas': r.A - r.E };
      const [cual, val] = Object.entries(formas).sort((a, b) => Math.abs(a[1] - m.declarado.A) - Math.abs(b[1] - m.declarado.A))[0];
      const dA = Math.abs(val - m.declarado.A) / m.declarado.A;
      ok(dA <= FI2.TOLERANCIA, `${m.nombre}: activos ${f(val / 1e9, 2)} B ${cual} (la card: ${f(m.declarado.A / 1e9, 1)} B, ${pct(dA)})`);
    }
  }
  // 3. donde la herramienta de sizing de IA Privada ya trae el modelo, la ficha dice lo mismo (la fase 2 amarra el motor a eso)
  const pres = json('content', 'datos', 'calculadoras', 'sizing.json').preajustes[0].opciones;
  for (const [id, label] of [['llama8', 'Llama 3.1 8B Instruct'], ['qwen32', 'Qwen3 32B'], ['moe', 'Qwen3 30B-A3B (MoE)'], ['llama70', 'Llama 3.3 70B Instruct']]) {
    const v = pres.find((o) => o.label === label).valores, x = TM.modelos.find((m) => m.id === id).ficha;
    const igual = x.campos.capas.valor === v.L && x.campos.kv.valor === v.g && x.campos.cabeza.valor === v.d && x.campos.cabezas.valor === v.q && cerca(x.P / 1e9, v.P, 0.005 * v.P) && cerca(x.E / 1e9, v.Et, 0.001);
    ok(igual, `${id}: la ficha cuadra con el preajuste de sizing de IA Privada (L ${v.L}, g ${v.g}, d ${v.d}, q ${v.q}, P ${v.P} B, E ${v.Et} B)`);
  }
  // 4. las capas que guardan KV, por tipo (lo que la fase 2 cuenta): lo del plan, sección 10
  const kv = (id) => Object.fromEntries(TM.modelos.find((m) => m.id === id).ficha.grupos_kv.map((g) => [g.tipo, g.capas]));
  ok(JSON.stringify(kv('ergo')) === JSON.stringify({ ventana: 48, completa: 16 }) && JSON.stringify(kv('kimi_k3')) === JSON.stringify({ kda: 69, mla: 24 }) && JSON.stringify(kv('qwen38_24t')) === JSON.stringify({ gated_deltanet: 69, completa: 23 }) && kv('deepseek_v3').mla === 61 && kv('mistral_large4').dispersa === 63 && kv('llama405').completa === 126,
    `las capas que guardan KV: Ergo 48 con ventana + 16 completas; Kimi K3 69 KDA + 24 MLA; Qwen3.8 2.4T 69 lineales + 23 completas; DeepSeek-V3 61 MLA; Mistral Large 4 63 (9 de sus 72 reusan el KV de otra); el 405B 126 completas`);
  const ergo = TM.modelos.find((m) => m.id === 'ergo').ficha.grupos_kv, kk3 = TM.modelos.find((m) => m.id === 'kimi_k3').ficha.grupos_kv;
  ok(ergo.find((g) => g.tipo === 'ventana').w === 512 && ergo.find((g) => g.tipo === 'completa').g === 8 && kk3.find((g) => g.tipo === 'mla').r === 512 && kk3.find((g) => g.tipo === 'mla').rope === 64 && kk3.find((g) => g.tipo === 'kda').estado === null,
    'Ergo: ventana de 512 y 8 juegos de K y V; Kimi K3: MLA de 512 + 64; el estado de sus capas KDA queda «sin dato» (null), no se inventa');
  // 5. cada formato del catálogo con su peso en disco y su fuente; cada número de los dos archivos es un hecho
  ok(TM.modelos.every((m) => m.formatos.length >= 1 && m.formatos.filter((x) => x.nativo).length === 1 && m.formatos.every((x) => x.gb > 0 && /^https:\/\//.test(x.url) && x.fecha)),
    'cada modelo trae sus formatos publicados (uno nativo), cada uno con lo que pesa en disco, su enlace y su fecha');
  const ergoF = Object.fromEntries(TM.modelos.find((m) => m.id === 'ergo').formatos.map((x) => [x.id, x.gb]));
  ok(ergoF.mxfp4 === 626.1 && ergoF.mxfp8 === 1167.2 && ergoF.bf16 === 2215.7 && TM.modelos.find((m) => m.id === 'kimi_k3').formatos[0].gb === 1560.9,
    `Amazon Ergo pesa ${ergoF.mxfp4} GB en 4 bits, ${ergoF.mxfp8} en 8 y ${ergoF.bf16} en 16; Kimi K3, 1,560.9 GB (solo en 4 bits)`);
  ok(TM.modelos.every((m) => m.licencia.nombre && /^https:\/\//.test(m.licencia.url) && m.contexto && m.contexto.tokens > 0), 'cada modelo trae su licencia (con enlace) y su contexto máximo');
  // 6. el lector, por fuera del catálogo: lo que no entiende no lo adivina
  const base = JSON.parse(leerCfg('configs/qwen32.json'));
  const rr = (o) => FI2.leerConfig(typeof o === 'string' ? o : JSON.stringify(o));
  const desconocida = rr({ ...base, model_type: 'mi_familia_nueva' });
  const sinCapas = rr(Object.fromEntries(Object.entries(base).filter(([k]) => k !== 'num_hidden_layers')));
  ok(rr('').error === 'vacio' && rr('{ no es json').error === 'json' && rr('[1,2]').error === 'no_objeto' && rr('x'.repeat(FI2.TOPE_BYTES + 1)).error === 'grande',
    'un texto vacío, que no es JSON, que es una lista o demasiado grande se rechaza con su razón, sin romperse');
  ok(desconocida.ok && !desconocida.reconocida && desconocida.porque === 'familia_desconocida' && desconocida.P === undefined && desconocida.campos.capas.valor === 64 && desconocida.campos.capas.origen === 'config',
    'una familia que no se conoce sale «no reconocida», sin total, pero con lo que sí leyó (64 capas «de tu config.json») para el camino a mano');
  ok(!sinCapas.reconocida && sinCapas.faltan.includes('capas'), 'sin num_hidden_layers: no reconocida y dice que falta «capas»');
  const sinD = rr(Object.fromEntries(Object.entries(base).filter(([k]) => k !== 'head_dim')));
  ok(sinD.reconocida && sinD.campos.cabeza.origen === 'contado' && sinD.campos.cabeza.valor === 5120 / 64, 'sin head_dim lo cuenta como ancho ÷ cabezas (80) y dice «contado»');
  const crucemal = FI2.fichaDeConfig(base, { declarado: 50e9 });
  ok(crucemal.cruce && !crucemal.cruce.cuadra && crucemal.P === 50e9 && crucemal.origen_P === 'declarado' && crucemal.avisos.includes('no_cuadra_con_la_card'),
    'si lo contado difiere de lo que dice la card más de la tolerancia, lo dice y usa lo declarado para la memoria');
  const k3 = JSON.parse(leerCfg('configs/kimi_k3.json'));
  const sinExpertos = rr({ ...k3, text_config: { ...k3.text_config, num_experts: 'muchos' } });
  ok(rr(k3).avisos.includes('codigo_propio') && !sinExpertos.reconocida && sinExpertos.porque === 'faltan_campos' && sinExpertos.P === undefined,
    'un config con auto_map (código propio del autor) lo avisa; si a una familia conocida le falta un dato de su receta (Kimi K3 sin num_experts), no da un total');
  ok(FI2.familiasReconocidas().length >= 15 && Object.keys(HM).length > 0, `familias reconocidas: ${FI2.familiasReconocidas().length}`);

  // 9. los gigantes: cada campo de un equipo es un número con fuente y fecha, o está en su «sin_dato»
  const G = TM.gigantes, GJ = json('content', 'calculadora', 'gigantes.json');
  const CAMPOS = ['memoria_gpu_gb', 'ancho_banda_gbs', 'tflops_fp8', 'nvlink_gbs', 'red_gbps', 'kw', 'precio_usd'];
  const DE_SENSEI = { ancho_banda_gbs: 1, tflops_fp8: 1, precio_usd: 1 };   // la B200 de hoy: su GPU (gpus.json) y su precio (equipos.json) son de Sensei
  const huecos = [];
  for (const e of G.equipos) for (const c of CAMPOS) {
    const v = e[c];
    if (v) { if (!(v.valor > 0) || !/^https:\/\//.test(v.url) || !/^\d{4}-\d{2}-\d{2}$/.test(v.fecha)) huecos.push(`${e.id}.${c} mal leído`); }
    else if (!e.sin_dato.includes(c) && !(e.gpu_sensei && DE_SENSEI[c])) huecos.push(`${e.id}.${c} sin número y sin «sin dato»`);
  }
  ok(!huecos.length, `cada número de los equipos tiene fuente y fecha, o dice «sin dato» (${huecos.join('; ') || `${G.equipos.length} equipos`})`);
  const E = Object.fromEntries(G.equipos.map((e) => [e.id, e]));
  ok(E.dgx_b300 && E.dgx_b300.memoria_gpu_gb.valor === 288 && E.dgx_b300.kw.valor === 15 && E.dgx_b300.red_gbps.valor === 800 && E.dgx_b300.ancho_banda_gbs.valor === 8000 && E.dgx_b300.tflops_fp8.valor === 4500 && E.gb300_nvl72.tflops_fp8.valor === 5000 && E.gb200_nvl72.tflops_fp8.valor === 5000 && E.dgx_b300.enfriamiento === 'aire' && E.dgx_b300.u === 10,
    'el DGX B300: 8 × 288 GB, 8,000 GB/s, 4,500 TFLOPS FP8 densos (su página; 5,000 es el chip en el GB300), 15 kW de máximo, 800 Gb/s por GPU, 10U, aire; los racks GB200 y GB300, 5,000');
  ok(E.dgx_b300.sin_dato.includes('precio_usd') && E.gb200_nvl72.sin_dato.includes('precio_usd') && E.gb300_nvl72.sin_dato.includes('precio_usd'), 'el DGX B300 y los racks NVL72 dicen «sin precio» (no hay precio de lista con fuente)');
  ok(E.dgx_b200.memoria_gpu_gb.valor === 180 && E.dgx_b200.kw.valor === 14.3 && E.dgx_b200.red_gbps.valor === 400 && E.dgx_b200.gpu_sensei === 'b200', 'el DGX B200: 180 GB por GPU, 14.3 kW, 400 Gb/s, su GPU es la b200 de gpus.json');
  ok(E.gb200_nvl72.gpus === 72 && E.gb200_nvl72.memoria_gpu_gb.valor === 186 && E.gb200_nvl72.kw.valor === 120 && E.gb300_nvl72.memoria_gpu_gb.valor === 288 && E.gb300_nvl72.kw.valor === 142 && E.gb300_nvl72.enfriamiento === 'líquido',
    'los racks NVL72: 72 GPUs, 186 GB y ≈ 120 kW (GB200), 288 GB y hasta 142 kW (GB300), líquido');
  ok(E.varios_b200.servidores === 2 && E.varios_b200.servidores_max === 8 && E.varios_b300.servidores_max === 8, 'varios servidores: una copia en 2 a 8');
  const C = Object.fromEntries(G.cables.map((c) => [c.id, c.gbps.valor]));
  ok(C.nvlink5 === 14400 && C.cx7 === 400 && C.cx8 === 800 && C.nvlink5 / 2 / C.cx7 === 18 && C.nvlink5 / 2 / C.cx8 === 9, 'los cables: NVLink 14,400 Gb/s (los dos sentidos) contra 400 y 800 por sentido: 18 y 9 veces menos');
  const rec = (m, motor, gpu) => G.recetas.find((r) => r.modelo === m && r.motor === motor)?.minimo.find((x) => x.gpu === gpu);
  ok(rec('kimi_k3', 'sglang', 'B300')?.gpus === 8 && rec('kimi_k3', 'sglang', 'B300')?.servidores === 1 && rec('kimi_k3', 'vllm', 'B200')?.gpus === 16 && rec('ergo', 'sglang', 'B200')?.gpus === 8 && !rec('ergo', 'vllm', 'B200'),
    'las recetas: Kimi K3 cabe en 1 × 8 B300 y pide 2 × 8 B200; Ergo, 8 B200 en SGLang (vLLM no lista la B200)');
  ok(G.recetas.every((r) => /^https:\/\//.test(r.url) && TM.modelos.some((m) => m.id === r.modelo)), `cada receta apunta a un modelo del catálogo y tiene su enlace (${G.recetas.length})`);
  ok(Object.values(G.motores).every((m) => Object.values(m).every((x) => /^https:\/\//.test(x.url))) && G.motores.vllm.mla.valores === 576, 'lo que hace cada motor: con su fuente; MLA guarda 576 valores por token y capa');
  ok(G.mediciones.every((x) => x.valor > 0 && /^https:\/\//.test(x.url)) && G.mediciones.find((x) => x.id === 'nvidia_dgx_b200_r1_por_usuario').valor === 250, `las mediciones públicas, cada una con su número y su fuente (${G.mediciones.length})`);
  ok(G.renta.every((r) => r.min > 0 && r.min <= r.max && /^https:\/\//.test(r.url)) && G.renta.find((r) => r.id === 'b200_runpod').min === 5.98, 'la renta: un rango por GPU y hora con su fuente');
  ok(GJ.sin_dato.length >= 10 && GJ.sin_dato.every((s) => s.id && s.dato), `lo que no se encontró queda escrito («sin_dato»: ${GJ.sin_dato.length})`);
}

console.log('«Corre tu modelo», fase 2: el motor (motor/modelo.mjs y el camino «modelo» de motor/dimensionar.mjs)');
{
  const MO = await import('../motor/modelo.mjs');
  const { evaluar } = await import('../vendor/ia-privada/evaluar.mjs');
  const src = readFileSync(new URL('../motor/modelo.mjs', import.meta.url), 'utf8');
  ok(!/from\s+['"]node:/.test(src) && !/import\(['"]node:/.test(src) && !/\bdocument\b|\bwindow\b/.test(src), 'motor/modelo.mjs no usa node: ni el DOM (corre en el worker de la calculadora)');
  const T = JSON.parse(JSON.stringify(datosCalculadora(json('content', 'calculadora', 'calculadora.json'), cargar(), { EL })));
  const TM = T.tu_modelo;
  ok(['kv-capas', 'moe-leido', 'tiempo-fijo', 'pp', 'ep', 'sizing-modelo'].every((id) => TM.calc[id] && TM.calc[id].entradas.length && TM.calc[id].calculos.length), 'las 6 specs nuevas llegan horneadas (T.tu_modelo.calc), en el formato de las calculadoras de IA Privada');
  // 1. la spec extendida, con un servidor, sin costo fijo ni cable y el KV de una capa completa, es la herramienta de
  // sizing de siempre: lo mismo, número por número, en 300 entradas al azar
  const S0 = T.calc.sizing, S1 = TM.calc['sizing-modelo'], rng = azar(20261209), az = () => rng.random();
  const val = (spec, x) => evaluar(spec, { ...Object.fromEntries(spec.entradas.map((e) => [e.id, e.valor])), ...x }).valores;
  let iguales = 0, probadas = 0, peor = 0;
  for (let i = 0; i < 300; i++) {
    const P = 1 + az() * 120, x = { U: 1 + Math.floor(az() * 500), r: 1 + az() * 30, Np: 100 + Math.floor(az() * 12000), No: 50 + Math.floor(az() * 2000), h: 8, pk: 1 + az() * 2, v: 10 + az() * 40,
      P, A: P * (0.05 + az() * 0.95), Et: az() * 2, bits: [4.15625, 8, 16][Math.floor(az() * 3)], L: 16 + Math.floor(az() * 80), g: [1, 2, 4, 8][Math.floor(az() * 4)], d: 128, q: 64, bkv: [1, 2][Math.floor(az() * 2)],
      M: [24, 48, 80, 96, 141, 180][Math.floor(az() * 6)], B: 500 + az() * 7500, F16: 100 + az() * 2000, F8: az() < 0.3 ? 0 : 200 + az() * 4000, n0: [1, 2, 4][Math.floor(az() * 3)] };
    const a = val(S0, x);
    if (a.nmin > 8 || !(a.b >= 1)) continue;
    probadas++;
    const b = val(S1, { ...x, W: a.W / 1e9, Wd: a.Wd / 1e9, kvc: a.mtok * a.Nmax, kvm: a.mtok * a.Nm, kvp: a.mtok * x.Np, Fat: 2 * x.L * x.q * x.d * x.Np * x.Np, Fat1: 4 * x.L * x.q * x.d * a.Nm, nmax: 8, s: 1, tf: 0, tc0: 0, tcb: 0, tcp: 0, pre8: 0 });
    const d = Math.max(...['n', 'bmem', 'b', 'k', 'G', 'tpre', 'a0', 'a1', 'c1'].map((id) => Math.abs(a[id] - b[id]) / Math.max(1e-30, Math.abs(a[id]))));
    peor = Math.max(peor, d);
    if (['n', 'bmem', 'b', 'k', 'G'].every((id) => a[id] === b[id]) && d <= 1e-12) iguales++;
  }
  ok(probadas >= 100 && iguales === probadas, `sizing-modelo con 1 servidor, sin costo fijo ni cable = la herramienta de sizing: ${iguales} de ${probadas} entradas al azar iguales (n, lugares, copias, GPUs; tiempos a ${peor.toExponential(1)})`);
  // 2. el KV por grupos de capas, contra la cuenta a mano a 1 millón de tokens en 16 bits
  const kv = (id, N = 1e6) => MO.kvDe(TM, MO.modeloDe(TM, { modelo: id }), N, 2);
  const k3 = kv('kimi_k3'), er = kv('ergo'), v3 = kv('deepseek_v3'), v4 = kv('deepseek_v4_pro');
  const ESTADO_K3 = TM.gigantes.estados.kimi_k3.kda.bytes;
  ok(v3.bytes === 61 * 576 * 2 * 1e6, `DeepSeek V3 (MLA): 61 capas × 576 valores × 2 bytes × 1 millón = ${f(v3.bytes / 1e9, 2)} GB`);
  ok(er.bytes === 16 * 2 * 8 * 128 * 2 * 1e6 + 48 * 2 * 8 * 128 * 2 * 512, `Ergo: 16 capas completas (${f(65.536, 3)} GB) + 48 de ventana que se quedan en 512 tokens (0.10 GB) = ${f(er.bytes / 1e9, 2)} GB`);
  ok(k3.bytes === 24 * 576 * 2 * 1e6 + ESTADO_K3 && ESTADO_K3 === 449372160, `Kimi K3: 24 capas MLA (27.65 GB) + el estado fijo de sus 69 capas lineales (${f(ESTADO_K3 / 1e9, 2)} GB, no crece) = ${f(k3.bytes / 1e9, 2)} GB`);
  const v32 = v3.bytes + 61 * 128 * 1e6;   // V3.2 = V3 + el índice de la atención dispersa (128 valores de 1 byte)
  ok(v4.bytes / v32 > 0.08 && v4.bytes / v32 < 0.15, `DeepSeek V4 (comprimida): ${f(v4.bytes / 1e9, 2)} GB, ${f((100 * v4.bytes) / v32, 1)} % del de V3.2 (su card dice ≈ 10 %)`);
  ok(kv('qwen38_24t').sin_dato && !k3.sin_dato, 'Qwen3.8: el estado de sus capas Gated DeltaNet es «sin dato», su KV es un piso; el de Kimi K3 viene de un hecho');
  // 3. el costo fijo de las capas MoE, ajustado a una medición, y las mediciones públicas dentro de la banda
  const tau = MO.tauDe(T);
  ok(cerca(tau.tau_ms, 0.07798, 5e-5) && tau.medicion.id === TM.gigantes.ajuste.t_fijo.medicion, `τ = ${f(tau.tau_ms, 5)} ms por capa MoE, ajustado a ${tau.medicion.id} (no medido aquí: se dice)`);
  const cr = MO.cruces(T);
  for (const c of cr) ok(c.dentro && (!c.ajuste || cerca(c.esperado, c.medido, 0.05)),
    `${c.id}: ${c.minimo ? 'más de ' : ''}${f(c.medido, 1)} tokens/s medidos ${c.minimo ? 'caben bajo el techo' : 'quedan en la banda'} [${f(c.piso, 1)}, ${f(c.techo, 1)}], lo esperado ${f(c.esperado, 1)}${c.ajuste ? ' (es el ajuste)' : ''}`);
  ok(cr.length === 3, 'las 3 mediciones con condiciones completas se cruzan');
  // 4. los 7 de la calculadora de tareas: el mismo resultado con el mismo formato
  const calc = (r) => DM.dimensionar(T, { tarea: 'chat', ...r }), mod = (r) => DM.dimensionar(T, { tarea: 'modelo', conocer: 'personas', ...r });
  // (el mismo equipo: la calculadora le dice «8×b200» al DGX B200 y el camino «modelo», por su nombre)
  const igual = (a, b) => a.elegido === b.elegido && a.mejor.gpu === b.mejor.gpu && a.mejor.gpus === b.mejor.gpus && a.mejor.n === b.mejor.n && a.mejor.copias === b.mejor.copias && a.mejor.lugares === b.mejor.lugares && cerca(a.mejor.tok_s_sola, b.mejor.tok_s_sola, 1e-9) && cerca(a.mejor.ttft_p95, b.mejor.ttft_p95, 1e-9);
  const q0 = calc({ modelo: 'qwen32' }), q1 = mod({ modelo: 'qwen32', contexto: 6500, formato: { bits: 4.15625 } });
  ok(igual(q0, q1), `Qwen3 32B: ${q1.mejor.etiqueta}, ${q1.mejor.lugares} lugares, ${f(q1.mejor.tok_s_sola, 2)} tokens/s, TTFT ${f(q1.mejor.ttft_p95, 2)} s: lo mismo que la calculadora de tareas`);
  const l0 = calc({ modelo: 'llama405' }), l1 = mod({ modelo: 'llama405', contexto: 6500, formato: { bits: 8 } });
  ok(igual(l0, l1) && cerca(l0.costo.renta, l1.costo.renta, 1e-6) && cerca(l0.costo.propio, l1.costo.propio, 1e-6), `Llama 3.1 405B: ${l1.mejor.etiqueta}, ${l1.mejor.lugares} lugares, ${f(l1.mejor.tok_s_sola, 2)} tokens/s, la misma renta y el mismo propio que la calculadora`);
  const siete = TM.modelos.filter((m) => m.en_calculadora).map((m) => m.id).filter((m) => !igual(calc({ modelo: m }), mod({ modelo: m, contexto: 6500, formato: { bits: T.modelos[m].sizing.bits } })));
  ok(!siete.length, `los 7 de la calculadora, con su formato y su conversación de siempre: el mismo escalón, equipo, lugares, velocidad y TTFT (${siete.join(', ') || 'todos'})`);
  const q2 = mod({ modelo: 'qwen32', contexto: 6500, formato: 'int4' });
  ok(q2.elegido === q0.elegido && q2.mejor.etiqueta === q0.mejor.etiqueta && q2.modelo.pesos.publicado, `con el int4 publicado (${f(q2.modelo.pesos.gb, 2)} GB en disco) el mismo equipo: ${q2.mejor.etiqueta}`);
  // 5. un caso por escalón
  const casos = {
    jetson: mod({ modelo: 'llama8', lugar: 'borde', personas: 3, entrada: 800, salida: 200, formato: 'int4' }),
    compu: mod({ modelo: 'llama8', tu_compu: 'rtx-4090', personas: 2, caida: 'no', entrada: 1000, formato: 'int4' }),
    unificada: mod({ modelo: 'qwen32', personas: 2, caida: 'no', entrada: 1000, formato: 'int4' }),
    workstation: mod({ modelo: 'gptoss120', personas: 30 }),
    '4u': mod({ modelo: 'qwen32', personas: 300 }),
    escala: mod({ modelo: 'ergo' }),
    racks: mod({ modelo: 'ergo', formato: 'bf16' }),
  };
  for (const [e, r] of Object.entries(casos)) ok(r.elegido === e && r.mejor && r.mejor.estado === 'pasa', `${e}: ${r.mejor?.etiqueta} (${r.avisos.join(', ') || 'sin avisos'})`);
  const jt = mod({ modelo: 'gptoss20', lugar: 'borde', personas: 1, entrada: 500, salida: 200, ttft_meta: 5, vel_meta: 15 });
  ok(jt.elegido === 'jetson' && jt.avisos.includes('sin_medicion_tu_modelo') && jt.avisos.includes('moe_optimista'), 'un modelo fuera de los 7 en la Jetson: con la eficiencia medida de otro modelo, y se dice');
  const rk = casos.racks.escalones.racks.configs;
  ok(rk.some((c) => /NVL72/.test(c.etiqueta) && c.estado === 'pasa') && casos.racks.mejor.servidores === 2 && casos.racks.mejor.cable && casos.racks.mejor.cable.t0 > 0,
    `Ergo en BF16 (${f(casos.racks.modelo.pesos.gb, 0)} GB) no cabe en un servidor: 2 servidores con ${casos.racks.mejor.reparto} (el cable cuenta: ${f(casos.racks.mejor.cable.t0 * 1000, 3)} ms por token) o un rack NVL72`);
  // 6. los gigantes en su equipo, nunca por debajo del mínimo de su receta
  const ergo = casos.escala, kimi = mod({ modelo: 'kimi_k3', conocer: 'a_la_vez', a_la_vez: 1 });
  const rmin = (id, gpu) => MO.recetaMin(TM, MO.modeloDe(TM, { modelo: id }), gpu).gpus;
  ok(ergo.mejor.equipo === 'dgx_b200' && ergo.mejor.n >= rmin('ergo', 'B200') && ergo.mejor.n_memoria < ergo.mejor.n && ergo.avisos.includes('receta_sube'),
    `Ergo sale en un DGX B200 con ${ergo.mejor.n} GPUs por copia (la memoria sola pide ${ergo.mejor.n_memoria}; la receta, ${rmin('ergo', 'B200')})`);
  ok(kimi.mejor.equipo === 'dgx_b300' && kimi.mejor.n >= rmin('kimi_k3', 'B300') && cerca(kimi.mejor.banda.esperado, 1000 / 8.51, 0.2) && kimi.avisos.includes('sin_precio_publico') && kimi.avisos.includes('moe_banda'),
    `Kimi K3 sale en un DGX B300 con ${kimi.mejor.n} GPUs: ${f(kimi.mejor.banda.esperado, 1)} tokens/s esperados para una conversación (banda ${f(kimi.mejor.banda.piso, 1)}–${f(kimi.mejor.banda.techo, 1)}), sin precio público`);
  ok(kimi.escalones.escala.configs.filter((c) => c.equipo === 'dgx_b200' && c.servidores === 1).every((c) => c.fallas.some((x) => x.filtro === 'receta')), 'Kimi K3 en un solo DGX B200: falla por la receta (pide 16 B200)');
  const n1 = mod({ modelo: 'kimi_k3', caida: 'n1' });
  ok(n1.elegido === 'racks' && n1.mejor.nodos === 2 && n1.mejor.equipo === 'varios_b300', `con N+1, Kimi K3 en 2 DGX B300 (${n1.mejor.etiqueta})`);
  const nada = mod({ modelo: 'kimi_k3', conocer: 'a_la_vez', a_la_vez: 5000, contexto: 1000000 });
  ok(nada.elegido === null && nada.avisos.includes('nada_pasa') && nada.contexto_tabla && nada.contexto_equipo === 'dgx_b300', '5,000 conversaciones a 1 millón de tokens: nada pasa, y se dice (con la tabla del contexto en el DGX B300)');
  // 7. el resultado cruza al worker (sin funciones) y no trae NaN ni undefined en sus números
  const malos = [];
  const recorre = (x, ruta) => { if (typeof x === 'number' && Number.isNaN(x)) malos.push(ruta); else if (x === undefined) malos.push(ruta); else if (x && typeof x === 'object') for (const [k, v] of Object.entries(x)) recorre(v, `${ruta}.${k}`); };
  for (const [e, r] of Object.entries({ ...casos, kimi, n1, nada, q1, l1 })) { try { structuredClone(r); } catch { malos.push(`${e}: no se clona`); } recorre({ mejor: r.mejor, modelo: r.modelo, costo: r.costo, piloto: r.piloto, contexto_tabla: r.contexto_tabla }, e); }
  ok(!malos.length, `los resultados se clonan y no traen NaN ni undefined (${malos.slice(0, 4).join('; ') || `${Object.keys(casos).length + 5} casos`})`);
  ok(Object.keys(casos).every((e) => casos[e].pasos.length > 0) && ergo.cuentas?.some((c) => c.id === 'm_banda') && ergo.cuentas?.some((c) => c.id === 'm_tau'), 'cada cuenta del camino «modelo» queda escrita (la banda, τ, el KV por grupos)');
}

console.log('«Corre tu modelo», fase 3: la página (la ficha en el enlace, a mano, la vista y los textos en los dos idiomas)');
{
  const TF = await import('../motor/tu-ficha.mjs');
  const { vistaModelo } = await import('../site/modelo-vista.js');
  const src = readFileSync(new URL('../motor/tu-ficha.mjs', import.meta.url), 'utf8');
  ok(!/from\s+['"]node:/.test(src) && !/\bdocument\b|\bwindow\b/.test(src), 'motor/tu-ficha.mjs no usa node: ni el DOM (corre en la página)');
  const T = JSON.parse(readFileSync(new URL('../dist/calculadora/tablas.json', import.meta.url), 'utf8'));
  const TM = T.tu_modelo;
  // 1. la ficha compacta de ida y vuelta por la URL: los mismos números para los 19 modelos, y el mismo resultado
  const clave = (f) => JSON.stringify([f.P, f.A, f.E, f.partes && f.partes.expertos, f.moe && [f.moe.expertos, f.moe.por_token, f.moe.compartidos || 0, f.moe.capas_densas || 0], f.formato && f.formato.bits,
    (f.grupos_kv || []).map((g) => [g.tipo, g.capas, g.g, g.d, g.w, g.r, g.rope, g.razon, g.ventana, g.indice_d]), ['capas', 'ancho', 'cabezas', 'kv', 'cabeza', 'vocab', 'contexto'].map((k) => f.campos && f.campos[k] ? f.campos[k].valor : null)]);
  const ida = (f, o = 'config') => TF.expandir(TF.deUrl(TF.aUrl(TF.compacta(f, o))));
  const malos = TM.modelos.filter((m) => { try { return clave(ida(m.ficha)) !== clave(m.ficha); } catch { return true; } }).map((m) => m.id);
  ok(!malos.length, `la ficha compacta de los ${TM.modelos.length} modelos vuelve igual de la URL (${malos.join(', ') || `la más larga: ${Math.max(...TM.modelos.map((m) => TF.aUrl(TF.compacta(m.ficha)).length))} caracteres`})`);
  const pick = (r) => (r.mejor ? [r.elegido, r.mejor.etiqueta, r.mejor.n, +(r.mejor.banda ? r.mejor.banda.esperado : r.mejor.tok_s_sola || 0).toFixed(6), r.mejor.lugares, r.margen] : [r.elegido]).join('|');
  const dif = ['gptoss20', 'ergo', 'deepseek_v4_pro', 'kimi_k3'].filter((id) => { const f = TM.modelos.find((m) => m.id === id).ficha; return pick(DM.dimensionar(T, { tarea: 'modelo', ficha: f, nombre: 'x' })) !== pick(DM.dimensionar(T, { tarea: 'modelo', ficha: ida(f), nombre: 'x' })); });
  ok(!dif.length, `con la ficha que viene del enlace, el motor da lo mismo (GPT-OSS 20B, Ergo, DeepSeek V4 Pro, Kimi K3)${dif.length ? `: difieren ${dif.join(', ')}` : ''}`);
  // 2. lo que llega por la URL se revisa campo por campo: cualquier cosa rara da null (la página muestra el típico y lo dice)
  const buena = TF.compacta(TM.modelos[0].ficha, 'config');
  const b64 = (o) => Buffer.from(JSON.stringify(o)).toString('base64url');
  const raros = { basura: 'zzz', script: '<script>alert(1)</script>', vacio: '', otra_version: b64({ ...buena, v: 2 }), llave_extra: b64({ ...buena, x: 1 }), negativo: b64({ ...buena, P: -1 }), texto_en_numero: b64({ ...buena, L: '<b>' }), grupo_inventado: b64({ ...buena, k: [['otro', 1, 1]] }), enorme: 'a'.repeat(TF.TOPE_URL + 10) };
  ok(Object.values(raros).every((u) => TF.deUrl(u) === null) && TF.deUrl(TF.aUrl(buena)) !== null, `la URL rara no pasa: ${Object.keys(raros).join(', ')} dan null; la buena sí pasa`);
  ok(TF.nombreLimpio('a'.repeat(200)).length <= 60 && !/[\u0000-\u001f]/.test(TF.nombreLimpio('x\u0000y\nz')), 'el nombre que escribes se corta a 60 caracteres y sin caracteres de control (y la vista lo escapa: abajo)');
  // 3. a mano: los números de cada modelo del catálogo, pasados a los campos y de vuelta, dan los mismos totales y activos
  const mano = TM.modelos.map((m) => { const r = TF.fichaAMano(TF.aMano(m.ficha)); return { id: m.id, r, dp: r.ficha ? Math.abs(r.ficha.P / m.ficha.P - 1) : 1, da: r.ficha ? Math.abs(r.ficha.A / m.ficha.A - 1) : 1, vent: r.ficha ? r.ficha.grupos_kv.filter((g) => g.tipo === 'ventana').reduce((a, g) => a + g.capas, 0) : -1, v0: m.ficha.grupos_kv.filter((g) => g.tipo === 'ventana').reduce((a, g) => a + g.capas, 0) }; });
  const peor = mano.reduce((a, x) => (Math.max(x.dp, x.da) > Math.max(a.dp, a.da) ? x : a));
  ok(mano.every((x) => x.r.ficha && x.dp < 0.005 && x.da < 0.005), `a mano, los 19 modelos reproducen P y A (el más lejos: ${peor.id}, ${f(Math.max(peor.dp, peor.da) * 100, 2)} %)`);
  ok(mano.every((x) => x.vent === x.v0), 'a mano, las capas con ventana se conservan (Ergo, GPT-OSS…: la ventana no se vuelve atención completa)');
  const vacio = TF.fichaAMano({});
  ok(!vacio.ficha && ['P', 'capas', 'ancho', 'cabezas', 'vocab'].every((k) => vacio.faltan.includes(k)), `a mano sin nada: dice qué falta (${vacio.faltan.join(', ')})`);
  const moeSinA = TF.fichaAMano({ ...TF.aMano(TM.modelos.find((m) => m.id === 'kimi_k3').ficha), A: null });
  ok(!moeSinA.ficha && moeSinA.faltan.includes('A'), 'a mano, un MoE sin activos no da un resultado: los pide');
  // 4. la vista con los textos de cada idioma (los de la página armada): sin marcadores sueltos, sin undefined ni NaN,
  // el nombre escrito siempre escapado; los gigantes con la banda, el reparto, las precisiones y los tres simuladores
  const txDe = (ruta) => JSON.parse(readFileSync(new URL(`../dist${ruta}calculadora/tu-modelo/index.html`, import.meta.url), 'utf8').match(/id="calc-datos">([\s\S]*?)<\/script>/)[1]).tx;
  const TX = { es: txDe('/'), en: txDe('/en/') };
  const corridas = [
    ...TM.modelos.map((m) => ({ modelo: m.id })),
    { modelo: 'ergo', contexto: 131072, a_la_vez: 16 }, { modelo: 'ergo', formato: 'bf16' }, { modelo: 'kimi_k3', caida: 'n1' }, { modelo: 'deepseek_v3', formato: 'int4', salir: 'si' },
    { modelo: 'qwen32', conocer: 'personas', personas: 400, lugar: 'colocation' }, { modelo: 'llama70', prefix_caching: false, contexto: 65536 },
    { ficha: TF.expandir(TF.compacta(TF.fichaAMano(TF.aMano(TM.modelos.find((m) => m.id === 'glm5').ficha)).ficha, 'mano')), nombre: '<img src=x onerror=alert(1)>', api: { entrada: 1, salida: 4 } },
    { ficha: ida(TM.modelos.find((m) => m.id === 'llama405').ficha), nombre: 'Mi "405" & <b>' },
  ];
  const fallos = [], vistos = { banda: 0, reparto: 0, sims: 0, ficha: 0, prec: 0, ctx: 0 };
  for (const r of corridas) {
    const x = DM.dimensionar(T, { tarea: 'modelo', ...r });
    for (const [L, tx] of Object.entries(TX)) {
      const { html } = vistaModelo(x, T, tx, { pre: L === 'en' ? '/en' : '', build: 'b', enlace: 'https://x/', hoy: '2026-12-09', puerta: '/calculadora/' });
      const txt = html.replace(/<code>[^]*?<\/code>/g, '');
      const id = `${r.modelo || r.nombre} ${L}`;
      if (/\{[a-z0-9_]+\}/.test(txt)) fallos.push(`${id}: marcador ${txt.match(/\{[a-z0-9_]+\}/)[0]}`);
      if (/undefined|NaN|\[object/.test(txt)) fallos.push(`${id}: undefined/NaN`);
      if (html.includes('<img src=x') || html.includes('Mi "405" & <b>')) fallos.push(`${id}: el nombre no se escapó`);
      if (x.mejor && x.mejor.grande) {
        if (!/id="tm-reparto"/.test(html)) fallos.push(`${id}: sin reparto`);
        if (!['dgx-por-dentro', 'la-escala', 'fila-de-racks'].every((s) => html.includes(`/simuladores/${s}/`))) fallos.push(`${id}: sin los tres simuladores`);
        if (L === 'es') { vistos.reparto++; vistos.sims++; if (/id="tm-banda"/.test(html)) vistos.banda++; }
      }
      if (L === 'es') { if (/id="tm-ficha"/.test(html)) vistos.ficha++; if (/id="tm-precisiones"/.test(html)) vistos.prec++; if (/id="tm-contexto"/.test(html)) vistos.ctx++; }
    }
  }
  ok(!fallos.length, `la vista de ${corridas.length} resultados en español y en inglés: sin marcadores sueltos ni undefined, los nombres escritos escapados${fallos.length ? `: ${fallos.slice(0, 5).join('; ')}` : ''}`);
  ok(vistos.ficha === corridas.length && vistos.prec === corridas.length && vistos.ctx === corridas.length && vistos.reparto > 5 && vistos.banda > 3,
    `cada resultado trae la ficha, las precisiones y la tabla del contexto; ${vistos.reparto} gigantes con el reparto y los tres simuladores, ${vistos.banda} con la banda`);
  // 5. las precisiones: el formato elegido marcado; lo que tendrías que cuantizar tú ocupa en disco el de partida y el tuyo
  const pr = DM.dimensionar(T, { tarea: 'modelo', modelo: 'llama70', formato: 'int4' });
  const est = pr.precisiones.find((w) => !w.publicado), nat = pr.precisiones.find((w) => w.nativo);
  ok(pr.precisiones.filter((w) => w.elegido).length === 1 && (!est || cerca(est.disco_gb, est.gb + nat.gb, 0.01)) && pr.precisiones.every((w) => w.caben >= 0),
    `las precisiones de Llama 3.3 70B: ${pr.precisiones.map((w) => `${w.bits} bits ${w.publicado ? 'publicado' : 'estimado'} ${f(w.gb, 0)} GB`).join(' · ')}`);
  // 6. la página: los botones del contexto (supuestos; el contrato, con los tokens por página de la tarea RAG), las dos
  // puertas en la calculadora y la de la portada
  const pag = readFileSync(new URL('../dist/calculadora/tu-modelo/index.html', import.meta.url), 'utf8');
  const tp = T.tareas.rag.find((q) => q.id === 'tokens_pagina').tipico;
  const ctx = [...pag.matchAll(/data-ctx="([^"]+)"/g)].map((m) => m[1]);
  ok(ctx.length === 4 && ctx[3] === 'max' && Number(ctx[1]) === 50 * tp, `los botones del contexto: ${ctx.join(', ')} (el contrato: 50 páginas × ${tp} tokens)`);
  const calcPag = readFileSync(new URL('../dist/calculadora/index.html', import.meta.url), 'utf8'), portada = readFileSync(new URL('../dist/index.html', import.meta.url), 'utf8');
  ok(/class="puertas"/.test(calcPag) && (calcPag.match(/data-puerta-modelo/g) || []).length >= 2 && /class="portada__calc2"><a class="btn" href="\/calculadora\/tu-modelo\/"/.test(portada),
    'las puertas: «Tengo una tarea» y «Ya tengo un modelo» en la calculadora (y la línea en la pregunta del modelo), y el segundo botón en la portada');
  ok(/id="tm-ficha"/.test(pag) && /class="res__t"/.test(pag) && /data-camino-panel="config"/.test(pag) && /data-camino-panel="mano"/.test(pag), 'sin JavaScript, la página ya trae el resultado del modelo típico, con su ficha, y los tres caminos');
}

console.log('«Corre tu modelo», fase 4: la guía con tu modelo, la precarga a los simuladores y «El DGX B300: qué cambia»');
{
  const GM = await import('../motor/guia.mjs'), PR = await import('../motor/precarga.mjs'), TF = await import('../motor/tu-ficha.mjs');
  const { urlPrecarga } = await import('../site/calculadora-vista.js');
  const { vistaGuia } = await import('../site/guia-vista.js');
  const { vistaModelo } = await import('../site/modelo-vista.js');
  const { urlVolver } = await import('../site/precarga.js');
  const T = JSON.parse(readFileSync(new URL('../dist/calculadora/tablas.json', import.meta.url), 'utf8'));
  const TM = T.tu_modelo;
  const pagDe = (ruta) => readFileSync(new URL(`../dist${ruta}index.html`, import.meta.url), 'utf8');
  const txDe = (ruta) => JSON.parse(pagDe(ruta).match(/id="calc-datos">([\s\S]*?)<\/script>/)[1]).tx;
  const TXG = { es: txDe('/calculadora/guia/'), en: txDe('/en/calculadora/guia/') };
  const de = (q) => { const c = GM.deConsulta(T, q); const x = DM.dimensionar(T, c.r); return { ...c, x, g: GM.guia(T, x) }; };
  const pr = (g, id) => g.pruebas.find((p) => p.id === id);
  const docs = (g) => g.indice.docs.map((d) => d.id);
  // 1. la consulta del modelo: cada respuesta con su tipo; lo que no existe se ignora; la ficha rota se dice; el nombre se limpia
  const c1 = GM.deConsulta(T, '?tarea=modelo&modelo=ergo&formato=bf16&kv_bits=8&personas=300&prefix_caching=0&inventada=1&lugar=luna&contexto=-3');
  ok(c1.modelo && c1.r.tarea === 'modelo' && c1.r.modelo === 'ergo' && c1.r.formato === 'bf16' && c1.r.kv_bits === 8 && c1.r.personas === 300 && c1.r.prefix_caching === false
    && !('inventada' in c1.r) && !('lugar' in c1.r) && !('contexto' in c1.r) && !c1.ficha_mala,
    'la consulta del modelo: ergo, bf16, el KV en 8 bits (un número), 300 personas y el prefix caching apagado; la pregunta inventada, el lugar que no existe y el contexto negativo se ignoran');
  const buena = TF.aUrl(TF.compacta(TM.modelos.find((m) => m.id === 'llama70').ficha));
  const c2 = GM.deConsulta(T, `?tarea=modelo&ficha=${encodeURIComponent(buena)}&nombre=${encodeURIComponent('<script>x</script>\u0000Mío')}&api_e=1&api_s=4&modelo=ergo`);
  const c3 = GM.deConsulta(T, '?tarea=modelo&ficha=zzz&modelo=qwen32');
  ok(c2.r.ficha && !('modelo' in c2.r) && c2.r.nombre === '<script>x</script> Mío' && c2.r.api.entrada === 1 && c2.tuyas.includes('modelo') && c3.ficha_mala && c3.r.modelo === 'qwen32' && !c3.r.ficha,
    'tu ficha por la URL gana al modelo del catálogo, con tu nombre sin caracteres de control (la vista lo escapa) y el precio de tu API; la ficha rota se ignora y se dice');
  // 2. Ergo en un DGX B200: las partes, el índice y cada prueba con los números de la calculadora
  const e1 = de('?tarea=modelo&modelo=ergo'), m1 = e1.x.mejor, gb1 = e1.x.modelo.pesos.gb, u2 = GM.cargaS(T, gb1, 'u2'), red = GM.cargaS(T, gb1, 'red');
  const f1 = e1.g.partes.filas.find((p) => p.id === 'gpu_implicita');
  ok(e1.x.elegido === 'escala' && f1 && f1.n === m1.gpus && f1.usd > 0 && e1.g.partes.filas.some((p) => p.id === 'integrador'),
    `las partes de Ergo: ${f1 && f1.n} B200 a US$${f1 && f1.usd} implícitos cada una (el techo del servidor armado) y el servidor del integrador como otra cotización`);
  ok(pr(e1.g, 'm_arranque') && cerca(pr(e1.g, 'm_arranque').esperado.valor, gb1 / T.guia.carga.u2_gbs, 1e-9) && cerca(red.s, gb1 / T.guia.carga.red_gbs, 1e-9) && T.guia.carga.u2_gbs > T.guia.carga.red_gbs && u2.s < red.s,
    `arrancar Ergo (${f(gb1, 1)} GB): ${f(u2.s, 1)} s desde los U.2 en RAID 0 (${f(T.guia.carga.u2_gbs, 1)} GB/s, el tramo más angosto de «El DGX por dentro») y ${f(red.s, 1)} s desde el almacenamiento en red (${f(T.guia.carga.red_gbs, 0)} GB/s)`);
  ok(pr(e1.g, 'm_caben').esperado.valor === m1.caben && pr(e1.g, 'm_tok_s_banda').esperado.valor === m1.banda.esperado && pr(e1.g, 'm_tok_s_banda').vars.piso === m1.banda.piso
    && pr(e1.g, 'm_ttft').esperado.valor === m1.ttft_p95 && pr(e1.g, 'm_ttft').vars.pl === e1.x.primera_lectura.s && !pr(e1.g, 'm_cable') && pr(e1.g, 'circuito_a_dgx') && pr(e1.g, 'm_tumbar').esperado.valor === pr(e1.g, 'm_arranque').esperado.valor,
    `las pruebas de Ergo usan los números de la calculadora: caben ${m1.caben} conversaciones, ${f(m1.banda.esperado, 1)} tokens/s (banda ${f(m1.banda.piso, 1)}–${f(m1.banda.techo, 1)}), TTFT p95 ${f(m1.ttft_p95, 3)} s; tumbar una GPU cuesta volver a cargar`);
  ok(['vllm_paralelo', 'dgx_b200', 'vllm_bench'].every((d) => docs(e1.g).includes(d)) && !docs(e1.g).includes('nccl_tests') && e1.g.indice.docs.some((d) => d.receta) && e1.g.indice.armado.some((a) => a.sim === 'la-escala') && !e1.g.indice.armado.some((a) => a.id === 'b300_card'),
    `el índice de Ergo: ${docs(e1.g).join(', ')}`);
  // 3. Ergo en BF16: dos servidores, el cable, la red y la fila de racks
  const e2 = de('?tarea=modelo&modelo=ergo&formato=bf16'), m2 = e2.x.mejor;
  ok(e2.x.elegido === 'racks' && m2.servidores === 2 && pr(e2.g, 'm_arranque').vars.parte === e2.x.modelo.pesos.gb / 2 && cerca(pr(e2.g, 'm_cable').esperado.valor, (m2.cable.t0 + m2.cable.tb) * 1000, 1e-12)
    && e2.g.partes.filas.some((p) => p.id === 'red_ib') && ['nccl_tests', 'sglang_varios'].every((d) => docs(e2.g).includes(d)) && e2.g.indice.armado.some((a) => a.sim === 'fila-de-racks'),
    `Ergo en BF16: cada uno de los 2 servidores carga su mitad (${f(pr(e2.g, 'm_arranque').vars.parte, 0)} GB), el cable cuesta ${f(pr(e2.g, 'm_cable').esperado.valor, 4)} ms por token, la red InfiniBand en las partes y nccl-tests en el índice`);
  // 4. Kimi K3 en un DGX B300: sin precio público, con su ficha; la luz de su guía; la tarjeta del B300 en el índice
  const e3 = de('?tarea=modelo&modelo=kimi_k3'), s3 = e3.g.partes.filas.find((p) => p.id === 'servidor');
  ok(e3.x.mejor.equipo === 'dgx_b300' && s3 && s3.sin_publico && s3.usd === null && s3.hecho && /dgxb300/.test(s3.hecho.url) && pr(e3.g, 'm_arranque_b300') && pr(e3.g, 'm_luz_b300').vars.kw === 15
    && docs(e3.g).includes('dgx_b300') && e3.g.indice.armado.some((a) => a.id === 'b300_card' && a.ancla === 'b300'),
    'Kimi K3: el DGX B300 sin precio público (con el enlace a su ficha), su carga con los caminos del B200 (dicho), 15 kW (el máximo de su guía) y la tarjeta «El DGX B300: qué cambia» en el índice');
  // 5. los escalones chicos: la carga sin cuenta (se mide), las copias, la luz de siempre
  const e4 = de('?tarea=modelo&modelo=qwen32&conocer=personas&personas=300'), e5 = de('?tarea=modelo&modelo=gptoss120&conocer=personas&personas=30');
  ok(e4.x.elegido === '4u' && pr(e4.g, 'm_arranque_sin') && !pr(e4.g, 'm_arranque_sin').esperado && pr(e4.g, 'm_tumbar_copias').vars.quedan === e4.x.mejor.copias - 1 && pr(e4.g, 'circuito_a') && pr(e4.g, 'ups')
    && pr(e4.g, 'm_ttft').vars.pl === null && e5.x.elegido === 'workstation' && pr(e5.g, 'luz_torre') && pr(e5.g, 'm_tok_s').esperado.valor === e5.x.mejor.metricas.velocidad.valor,
    `los chicos: el 4U con ${e4.x.mejor.copias} copias (al tumbar una GPU contestan las demás), su circuito y su UPS; la workstation con la luz de la torre; la carga y la primera lectura, sin cuenta: se miden`);
  // 6. la vista de la guía en los dos idiomas, en cada caso: sin huecos, con «sin precio público» y el nombre escapado
  const fallos = [];
  const consultas = ['?tarea=modelo&modelo=ergo', '?tarea=modelo&modelo=ergo&formato=bf16', '?tarea=modelo&modelo=kimi_k3', '?tarea=modelo&modelo=qwen32&conocer=personas&personas=300', '?tarea=modelo&modelo=gptoss120&conocer=personas&personas=30',
    '?tarea=modelo&modelo=llama8&lugar=borde&personas=3&entrada=800&salida=200&formato=int4', `?tarea=modelo&ficha=${encodeURIComponent(buena)}&nombre=${encodeURIComponent('<img src=x onerror=alert(1)>')}`, '?tarea=modelo&modelo=kimi_k3&prefix_caching=0&salir=si'];
  for (const q of consultas) for (const [L, tx] of Object.entries(TXG)) {
    const z = de(q);
    const { html } = vistaGuia(z.x, z.g, T, tx, { pre: L === 'en' ? '/en' : '', build: 'b', enlace: 'https://x/', volver: '/calculadora/', hoy: '2026-12-09' });
    const txt = html.replace(/<code>[^]*?<\/code>/g, '').replace(/<[^>]+>/g, ' ');
    if (/\{[a-z0-9_]+\}|undefined|NaN|null|\[object/.test(txt)) fallos.push(`${q} ${L}: ${txt.match(/\{[a-z0-9_]+\}|undefined|NaN|null|\[object/)[0]}`);
    if (html.includes('<img src=x')) fallos.push(`${q} ${L}: el nombre no se escapó`);
    if (/kimi_k3/.test(q) && !html.includes(tx.guia.sin_precio_publico)) fallos.push(`${q} ${L}: sin «sin precio público»`);
    for (const p of z.g.pruebas) if (!tx.guia.t[p.id]) fallos.push(`${q} ${L}: sin texto para ${p.id}`);
  }
  ok(!fallos.length, `la guía de ${consultas.length} casos del modelo en español y en inglés: sin marcadores, undefined ni null; el nombre escapado${fallos.length ? `: ${fallos.slice(0, 4).join('; ')}` : ''}`);
  // 7. la precarga desde «Corre tu modelo»: el simulador del escalón recibe tu modelo (o el más cercano, con tu nombre),
  // el formato redondeado se dice, y la vuelta es a /calculadora/tu-modelo/
  const datosDe = (id) => JSON.parse(pagDe(`/simuladores/${id}/`).match(/id="datos-equipo">([\s\S]*?)<\/script>/)[1]).correr;
  const txc = JSON.parse(readFileSync(new URL('../content/textos/es.json', import.meta.url), 'utf8')).calculadora;
  const viaje = (id, r) => { const x = DM.dimensionar(T, { tarea: 'modelo', conocer: 'personas', ...r }); const u = urlPrecarga(id, x, T, txc, 'tarea=modelo&modelo=x'); return { x, u, q: u ? new URL(u, 'https://x.invalid').searchParams : null }; };
  const vj = viaje('jetson', { modelo: 'llama8', lugar: 'borde', personas: 3, entrada: 800, salida: 200 });
  const J = vj.q && PR.precargaJetson(datosDe('jetson'), vj.q);
  ok(vj.x.elegido === 'jetson' && J && J.aplica && J.est.modelo === 'l8b' && J.est.formato === 'int4' && J.items.some((i) => i.k === 'formato_p' && i.de === '16 bits') && !vj.q.has('de_formato') && vj.q.get('desde') === 'tu-modelo',
    `la Jetson: Llama 3.1 8B en BF16 llega como l8b en int4, el formato con el que la calculadora midió ese equipo, y la caja lo dice (${vj.u})`);
  const vc = viaje('tu-compu', { modelo: 'llama8', tu_compu: 'rtx-4090', personas: 2, caida: 'no', entrada: 1000, formato: 'int4' });
  const C = vc.q && PR.precargaCaja(datosDe('tu-compu'), vc.q);
  ok(vc.x.elegido === 'compu' && C && C.aplica && C.est.equipo === 'rtx-4090' && C.est.modelo === 'l8b' && C.items.some((i) => i.k === 'modelo') && !vc.q.has('de_modelo'),
    'tu compu: Llama 3.1 8B en int4 llega tal cual (es de los 7 medidos), sin nada redondeado');
  const vt = viaje('jetson', { modelo: 'gptoss20', lugar: 'borde', personas: 1, entrada: 500, salida: 200, ttft_meta: 5, vel_meta: 15 });
  const Jt = vt.q && PR.precargaJetson(datosDe('jetson'), vt.q), Dj = datosDe('jetson');
  ok(vt.x.elegido === 'jetson' && Jt && Jt.aplica && vt.q.get('de_modelo') === 'gpt-oss-20b' && Jt.items.some((i) => i.k === 'modelo_r' && i.de === 'gpt-oss-20b') && Dj.modelos[Jt.est.modelo] && Dj.modelos[Jt.est.modelo].jetson !== false,
    `un modelo fuera de los 7 (gpt-oss-20b, ${f(vt.x.modelo.P / 1e9, 1)} mil millones de parámetros) abre la Jetson con el más cercano por parámetros (${Jt && Jt.est.modelo}) y lo dice`);
  const vu = viaje('memoria-unificada', { modelo: 'qwen32', personas: 2, caida: 'no', entrada: 1000, formato: 'int4' });
  const U = vu.q && PR.precargaCaja(datosDe('memoria-unificada'), vu.q);
  ok(vu.x.elegido === 'unificada' && U && U.aplica && U.est.modelo === 'q32b', `la memoria unificada: Qwen3 32B en int4 llega como q32b (${vu.u})`);
  const vw = viaje('workstation', { modelo: 'gptoss120', personas: 30 });
  const W = vw.q && PR.precargaTaller(datosDe('workstation'), vw.q);
  ok(vw.x.elegido === 'workstation' && W && W.aplica && W.est.modelo === 'llama70' && W.items.some((i) => i.k === 'modelo_r' && i.de === 'gpt-oss-120b') && W.est.tarjeta === vw.x.mejor.gpu,
    `la workstation: gpt-oss-120b corre como Llama 3.3 70B (el más cercano que sirve el taller), dicho, en la ${vw.x.mejor.gpu}`);
  const vd = viaje('servidor-despacho', { modelo: 'qwen32', conocer: 'personas', personas: 300 });
  const S = vd.q && PR.precargaServir(datosDe('servidor-despacho'), vd.q);
  ok(vd.x.elegido === '4u' && S && S.aplica && !vd.q.has('de_modelo') && vd.q.get('personas') === '300', `el despacho: Qwen3 32B para 300 personas abre con su opción (${S && S.est.opcion}) y la demanda de la calculadora`);
  const ve = DM.dimensionar(T, { tarea: 'modelo', modelo: 'ergo' });
  ok(['jetson', 'tu-compu', 'memoria-unificada', 'workstation', 'servidor-despacho'].every((id) => urlPrecarga(id, ve, T, txc) === null), 'un gigante no precarga ningún simulador de caja (el DGX no tiene motor continuo: solo el enlace)');
  const P0 = { calc: '/calculadora/' };
  ok(urlVolver(P0, vj.q) === '/calculadora/tu-modelo/?tarea=modelo&modelo=x' && urlVolver(P0, new URLSearchParams('calc=tarea%3Drag')) === '/calculadora/?tarea=rag',
    'la vuelta: desde «Corre tu modelo» regresa a /calculadora/tu-modelo/ con tus respuestas; desde la calculadora de tareas, a /calculadora/');
  // 8. «El DGX B300: qué cambia»: en «El DGX por dentro», cada fila con su fuente, en los dos idiomas; y el enlace desde
  // el resultado de un B300 (y el botón de la guía con tarea=modelo)
  const D300 = json('content', 'simuladores', 'dgx-por-dentro.json').b300;
  for (const ruta of ['/simuladores/dgx-por-dentro/', '/en/simuladores/dgx-por-dentro/']) {
    const sec = (pagDe(ruta).match(/<section class="seccion" id="b300"[^]*?<\/section>/) || [''])[0];
    const filas = [...sec.matchAll(/<tr><th scope="row">[^]*?<\/tr>/g)].map((m) => m[0]);
    ok(filas.length === D300.filas.length && filas.every((r) => (r.match(/class="b300__f" href="https:/g) || []).length === 2) && /<td>288 <a/.test(sec) && /<td>2,304 <a/.test(sec) && /<td>8,000 <a/.test(sec),
      `${ruta}#b300: ${filas.length} filas B200 contra B300, cada celda con su fuente (288 contra 180 GB por GPU; el mismo ancho de banda de memoria)`);
  }
  const TXM = JSON.parse(pagDe('/calculadora/tu-modelo/').match(/id="calc-datos">([\s\S]*?)<\/script>/)[1]).tx;
  const hk = vistaModelo(DM.dimensionar(T, { tarea: 'modelo', modelo: 'kimi_k3' }), T, TXM, { pre: '', build: 'b', enlace: 'https://x/?tarea=modelo&modelo=kimi_k3', hoy: '2026-12-09', puerta: '/calculadora/' }).html;
  const he = vistaModelo(ve, T, TXM, { pre: '', build: 'b', enlace: 'https://x/?modelo=ergo', hoy: '2026-12-09', puerta: '/calculadora/' }).html;
  ok(hk.includes('/simuladores/dgx-por-dentro/#b300') && !he.includes('#b300') && /href="[^"]*\/calculadora\/guia\/\?tarea=modelo&amp;modelo=kimi_k3"|href="[^"]*\/calculadora\/guia\/\?tarea=modelo&modelo=kimi_k3"/.test(hk),
    'el resultado de Kimi K3 (un B300) enlaza la tarjeta del B300 y la guía con tu modelo; el de Ergo (un B200), solo la guía');
}

console.log('«Corre tu modelo», fase 5: «El modelo gigante» (motor/gigante.mjs) da los mismos números que la calculadora');
{
  const GI = await import('../motor/gigante.mjs'), GM = await import('../motor/guia.mjs'), TF = await import('../motor/tu-ficha.mjs');
  const T = JSON.parse(readFileSync(new URL('../dist/calculadora/tablas.json', import.meta.url), 'utf8'));
  const TM = T.tu_modelo;
  const cerca = (a, b) => Math.abs(a - b) <= 1e-9 * Math.max(1, Math.abs(b));
  // 1. la caja es la configuración «un servidor» de la calculadora: lo mismo en n, copias, caben, pesos, KV y la banda
  const casos = [
    [{ modelo: 'ergo' }, 'dgx_b200', 1],
    [{ modelo: 'ergo', contexto: 1048576 }, 'dgx_b200', 16],
    [{ modelo: 'kimi_k3', contexto: 131072 }, 'dgx_b300', 12],
    [{ modelo: 'llama405', formato: 'fp8' }, 'dgx_b200', 8],
    [{ modelo: 'deepseek_v3' }, 'dgx_b200', 64],
    [{ modelo: 'glm5', kv_bits: 8 }, 'dgx_b300', 4],
  ];
  for (const [r, eq, b] of casos) {
    const x = DM.dimensionar(T, { tarea: 'modelo', ...r, a_la_vez: b });
    const c = x.escalones.escala.configs.find((k) => k.equipo === eq);
    const s = GI.caja(T, r, { equipo: eq, b });
    const igual = c && s.n === c.n && s.copias === c.copias && s.bmem === c.caben && s.caben === c.caben * c.copias && cerca(s.pesos.gb, c.pesos_gb) && cerca(s.kv_gb, c.kv_gb) && !!s.banda === !!c.banda
      && (!c.banda || (cerca(s.banda.esperado, c.banda.esperado) && cerca(s.banda.piso, c.banda.piso) && cerca(s.banda.techo, c.banda.techo) && s.bop === c.banda.b));
    ok(igual, `${r.modelo}${r.formato ? ` ${r.formato}` : ''}${r.contexto ? ` a ${r.contexto} tokens` : ''}${r.kv_bits ? ` con el KV en ${r.kv_bits} bits` : ''}, ${b} a la vez, en el ${eq}: ${s.n} GPUs × ${s.copias}, caben ${s.bmem} por copia (${s.caben} en la caja), ${s.banda ? s.banda.esperado.toFixed(1) : '—'} tokens/s (la calculadora: ${c && c.n} × ${c && c.copias}, ${c && c.caben} por copia, ${c && c.banda ? c.banda.esperado.toFixed(1) : '—'})`);
  }
  // 2. las fallas, en orden: Kimi K3 en el B200 (la receta pide 16 y no caben los pesos), Ergo en BF16 (los pesos), un
  // contexto más largo que el del modelo, y la fila cuando pides más de las que caben
  const k3 = GI.caja(T, { modelo: 'kimi_k3' }, { equipo: 'dgx_b200' });
  ok(k3.fallas.map((f) => f.id).join() === 'receta,pesos' && k3.fallas[0].minimo === 16 && k3.caben === 0 && !k3.banda, `Kimi K3 en el DGX B200: ${k3.fallas.map((f) => f.id).join(', ')} (la receta pide ${k3.fallas[0].minimo})`);
  const bf = GI.caja(T, { modelo: 'ergo', formato: 'bf16' }, { equipo: 'dgx_b200' });
  ok(bf.fallas[0].id === 'pesos' && bf.pesos_gpu + bf.prog_gpu > bf.util_gpu && bf.gpus.every((g) => g.pesos + g.prog > g.util), `Ergo en BF16: no caben los pesos (${bf.pesos_gpu.toFixed(0)} GB por GPU contra ${bf.util_gpu.toFixed(0)}), y las 8 columnas rebasan`);
  const ergo = TM.modelos.find((m) => m.id === 'ergo');
  const largo = GI.caja(T, { modelo: 'ergo', contexto: 2 * (ergo.contexto_max || 1048576) }, { equipo: 'dgx_b300' });
  ok(largo.fallas[0].id === 'contexto', `un contexto del doble del máximo de Ergo falla primero por el contexto (${largo.fallas.map((f) => f.id).join(', ')})`);
  const fila = GI.caja(T, { modelo: 'ergo', contexto: 1048576 }, { equipo: 'dgx_b200', b: 16 });
  ok(fila.fallas.map((f) => f.id).join() === 'esperan' && fila.esperan === 16 - fila.caben && fila.dentro[0] === fila.caben, `Ergo a un millón de tokens con 16: caben ${fila.caben} y esperan ${fila.esperan}`);
  // 3. el reparto de la memoria: cada GPU de la copia lleva su parte de los pesos, del programa y del KV; sin pasar de su total
  const d = GI.caja(T, { modelo: 'llama405', formato: 'fp8' }, { equipo: 'dgx_b200', b: 9 });
  ok(d.copias === 2 && d.por_copia.join() === '5,4' && d.gpus.filter((g) => g.copia === 0).length === 4 && cerca(d.gpus[0].kv, 5 * d.kv_gpu) && cerca(d.gpus[4].kv, 4 * d.kv_gpu) && cerca(d.gpus[0].pesos * 4, d.pesos.gb),
    'Llama 3.1 405B en FP8: dos copias de 4 GPUs, 9 conversaciones repartidas 5 y 4, y cada GPU con su cuarto de los pesos y del KV de su copia');
  // 4. los expertos: la parte que despiertan b conversaciones es 1 − (1 − k/E)^b (moe-leido), y lo leído crece menos que b
  const ds = GI.caja(T, { modelo: 'deepseek_v3' }, { equipo: 'dgx_b200', b: 64 });
  const E = ds.moe.expertos, kk = ds.moe.por_token;
  ok(cerca(ds.moe.frac, 1 - (1 - kk / E) ** ds.bop) && cerca(ds.moe.frac1, kk / E) && ds.moe.leido_gb > ds.moe.leido1_gb && ds.moe.leido_gb < ds.bop * ds.moe.leido1_gb,
    `DeepSeek-V3 con ${ds.bop} a la vez: despiertan ${(100 * ds.moe.frac).toFixed(1)} % de los ${E} expertos (una sola: ${(100 * ds.moe.frac1).toFixed(1)} %), y el paso lee ${ds.moe.leido_gb.toFixed(0)} GB, menos que ${ds.bop} × ${ds.moe.leido1_gb.toFixed(1)}`);
  ok(GI.caja(T, { modelo: 'llama405', formato: 'fp8' }, { equipo: 'dgx_b200' }).moe === null, 'un modelo denso no tiene expertos');
  const s1 = GI.sorteo(256, 8, 64, 7), s2 = GI.sorteo(256, 8, 64, 7), n1 = s1.reduce((a, x) => a + x, 0);
  ok(s1.every((x, i) => x === s2[i]) && n1 >= 8 && n1 <= 256 && GI.sorteo(256, 8, 1, 3).reduce((a, x) => a + x, 0) === 8, `el sorteo de la rejilla es el mismo con la misma semilla (${n1} de 256 con 64), y una conversación prende exactamente 8`);
  // 5. la precarga: el equipo del resultado como caja de 8; la consulta de «Corre tu modelo», también con tu ficha
  ok(GI.cajaDe('dgx_b300') === 'dgx_b300' && GI.cajaDe('varios_b300') === 'dgx_b300' && GI.cajaDe('gb200_nvl72') === 'dgx_b200' && GI.cajaDe('amd_mi355x') === null && GI.cajaDe('') === null, 'cajaDe: los B300 van al DGX B300, los B200 y GB200 al DGX B200, AMD no tiene caja aquí');
  const glm = TM.modelos.find((m) => m.id === 'glm5');
  const { r: rt } = GM.deConsulta(T, `?tarea=modelo&ficha=${encodeURIComponent(TF.aUrl(TF.compacta(glm.ficha, 'config')))}&nombre=Mi%20GLM&contexto=32768`);
  const st = GI.caja(T, rt, { equipo: 'dgx_b300', b: 4 });
  const xt = DM.dimensionar(T, { ...rt, a_la_vez: 4 }), ct = xt.escalones.escala.configs.find((k) => k.equipo === 'dgx_b300');
  ok(rt.ficha && !rt.modelo && st.modelo.propio && st.caben === ct.caben && cerca(st.banda.esperado, ct.banda.esperado), `tu modelo por su ficha (GLM-5 como «Mi GLM», 32,768 tokens) da lo mismo que la calculadora en el DGX B300: caben ${st.caben}, ${st.banda.esperado.toFixed(1)} tokens/s`);
  // 6. la tabla de la página (sin JavaScript) dice los mismos números que el motor
  const html = readFileSync(new URL('../dist/simuladores/modelo-gigante/index.html', import.meta.url), 'utf8');
  const fila1 = (html.match(/<tbody><tr>[^]*?<\/tr>/) || [''])[0];
  const e0 = GI.caja(T, { modelo: 'ergo' }, { equipo: 'dgx_b200' });
  ok(fila1.includes('Amazon Ergo') && fila1.includes(`>${e0.caben.toLocaleString('en-US')}<`) && fila1.includes(`${e0.banda.esperado.toFixed(0)} tokens/s`), `la primera fila de la tabla: Ergo en el DGX B200, ${e0.caben} conversaciones y ${e0.banda.esperado.toFixed(0)} tokens/s`);
  const sim = json('content', 'simuladores', 'modelo-gigante.json');
  ok(sim.gratis === false && sim.num === 16 && /chip--pago/.test(readFileSync(new URL('../dist/index.html', import.meta.url), 'utf8')) && /chip--pago/.test(readFileSync(new URL('../dist/en/index.html', import.meta.url), 'utf8')), 'el simulador 16 es de pago (gratis: false) y la portada lo dice en los dos idiomas («abierto por ahora»: no hay cobro)');
}

console.log('«Corre tu modelo», fase 6: la revisión final (lo que se arregló)');
{
  const { vistaModelo } = await import('../site/modelo-vista.js');
  const T = JSON.parse(readFileSync(new URL('../dist/calculadora/tablas.json', import.meta.url), 'utf8'));
  const txDe = (ruta) => JSON.parse(readFileSync(new URL(`../dist${ruta}calculadora/tu-modelo/index.html`, import.meta.url), 'utf8').match(/id="calc-datos">([\s\S]*?)<\/script>/)[1]).tx;
  // 1. con uno de los 7 en la Jetson, tu compu o la memoria unificada, la cuenta corre el formato medido de su preajuste:
  //    si elegiste otro (Llama 3.1 8B en BF16), el resultado lo dice con los bits de los dos (antes callaba)
  const j16 = DM.dimensionar(T, { tarea: 'modelo', conocer: 'personas', modelo: 'llama8', formato: 'bf16', lugar: 'borde', personas: 3 });
  const j4 = DM.dimensionar(T, { tarea: 'modelo', conocer: 'personas', modelo: 'llama8', formato: 'int4', lugar: 'borde', personas: 3 });
  ok(j16.elegido === 'jetson' && j16.avisos.includes('formato_del_escalon') && !j4.avisos.includes('formato_del_escalon') && j16.carga.formato_escalon.usado === 4.5 && j16.carga.formato_escalon.tuyo === 16,
    'Llama 3.1 8B en BF16 en el borde: la Jetson corre su INT4 medido (4.5 bits) y el aviso lo dice; en INT4 no hay aviso');
  for (const [L, ruta] of [['es', '/'], ['en', '/en/']]) {
    const { html } = vistaModelo(j16, T, txDe(ruta), { pre: L === 'en' ? '/en' : '', build: 'b', enlace: 'https://x/', hoy: '2026-12-09', puerta: '/calculadora/' });
    ok(html.includes('4.5 bits') && html.includes('16 bits') && !html.includes('16.0 bits') && !/\{(usado|tuyo)\}/.test(html), `el aviso del formato en ${L}: «4.5 bits» y «16 bits» (no «16.0»), sin marcadores sueltos`);
  }
  // 2. un contexto más largo que el que acepta el modelo lo dice de frente (antes solo «nada pasa»)
  const q131 = DM.dimensionar(T, { tarea: 'modelo', modelo: 'qwen32', contexto: 131072 });
  ok(q131.avisos.includes('contexto_pasa_maximo') && !DM.dimensionar(T, { tarea: 'modelo', modelo: 'qwen32', contexto: 32768 }).avisos.includes('contexto_pasa_maximo'),
    'Qwen3 32B a 131,072 tokens (acepta 32,768): el aviso «tu contexto pasa el máximo»; a 32,768, no');
  for (const [L, ruta] of [['es', '/'], ['en', '/en/']]) {
    const tx = txDe(ruta), { html } = vistaModelo(q131, T, tx, { pre: L === 'en' ? '/en' : '', build: 'b', enlace: 'https://x/', hoy: '2026-12-09', puerta: '/calculadora/' });
    const ergo = vistaModelo(DM.dimensionar(T, { tarea: 'modelo', modelo: 'ergo' }), T, tx, { pre: L === 'en' ? '/en' : '', build: 'b', enlace: 'https://x/', hoy: '2026-12-09', puerta: '/calculadora/' }).html;
    // 3. las cuentas propias de esta app no se atribuyen a IA Privada; las eficiencias van en porcentaje; nada de ids crudos
    ok(html.includes('131,072 tokens') && html.includes('32,768 tokens') && !/\{ctx(_max)?\}/.test(html)
      && /70 %/.test(ergo) && !/«kv-capas»|“kv-capas”|«moe-leido»|«tiempo-fijo»/.test(ergo) && ergo.includes(tx.calcs['kv-capas']),
      `en ${L}: el aviso con los dos contextos; las eficiencias al 70 % y 50 %; «${tx.calcs['kv-capas']}» con su nombre y como cuenta de esta app`);
  }
  const pag = readFileSync(new URL('../dist/calculadora/tu-modelo/index.html', import.meta.url), 'utf8');
  ok(!/\b50\.0 páginas|1\.00 conversaciones/.test(pag), 'el formulario dice «50 páginas» y «1 conversaciones», sin decimales de más');
}

console.log('«El modelo gigante», parte B: dos cajas, se cae una y el rack (motor/gigante.mjs) dan lo que la calculadora');
{
  const GI = await import('../motor/gigante.mjs');
  const { vistaModelo } = await import('../site/modelo-vista.js');
  const T = JSON.parse(readFileSync(new URL('../dist/calculadora/tablas.json', import.meta.url), 'utf8'));
  const cerca = (a, b) => Math.abs(a - b) <= 1e-9 * Math.max(1, Math.abs(b));
  const rr = (r) => ({ formato: 'nativo', contexto: 8192, kv_bits: 16, ...r });
  // 1. cada montaje de varios servidores o de rack de la calculadora (escalón «racks») es una parada: mismas conversaciones
  //    por copia (la calculadora dice «caben» por copia), misma velocidad y, entre cajas, el mismo cable
  const consultas = [{ modelo: 'kimi_k3', a_la_vez: 12 }, { modelo: 'kimi_k3', formato: 'bf16', a_la_vez: 12 }, { modelo: 'ergo', formato: 'bf16', a_la_vez: 8 }, { modelo: 'llama405', formato: 'bf16', a_la_vez: 40 }];
  let vistos = 0;
  for (const q of consultas) {
    const x = DM.dimensionar(T, { tarea: 'modelo', ...q });
    for (const c of x.escalones.racks.configs) {
      const caja = c.equipo.replace('varios', 'dgx'), r = rr({ modelo: q.modelo, formato: q.formato || 'nativo' }), b = q.a_la_vez;
      const g = /nvl72/.test(c.equipo) ? GI.rack(T, r, { equipo: c.equipo, b }) : c.servidores > 1 ? GI.dosCajas(T, r, { caja, servidores: c.servidores, reparto: c.reparto, b }) : null;
      if (!g) continue;
      vistos++;
      ok(g.bmem === c.caben && g.n === c.n && g.reparto === c.reparto && cerca(g.banda.esperado, c.banda.esperado) && (!c.cable || (cerca(g.cable.t0, c.cable.t0) && cerca(g.cable.tb, c.cable.tb))),
        `${q.modelo}${q.formato ? ` ${q.formato}` : ''} en ${c.etiqueta}: ${g.n} GPUs por copia, ${g.bmem} por copia, ${g.banda.esperado.toFixed(1)} tokens/s, como la calculadora`);
    }
  }
  ok(vistos >= 12, `se compararon ${vistos} montajes de la calculadora`);
  // 2. «Dos cajas»: Kimi K3 en dos DGX B200 por capas; el cable cruza s − 1 veces, con α supuesto de la calculadora
  const kp = GI.dosCajas(T, rr({ modelo: 'kimi_k3' }), { caja: 'dgx_b200', servidores: 2, reparto: 'tp_pp', b: 1 });
  const alfa = T.calc.com.entradas.find((e) => e.id === 'a').valor;
  ok(kp.n === 16 && kp.caben === 1522 && kp.cable.veces === 1 && cerca(kp.cable.latencia, alfa * 1e-6) && cerca(kp.cable.paso, kp.cable.latencia + kp.cable.ancho) && kp.cable.gbs === GI.equipoDe(T, 'dgx_b200').red_gbs && !kp.una.cabe,
    `Kimi K3 en dos DGX B200 por capas: 16 GPUs, caben ${kp.caben}, la fibra se cruza ${kp.cable.veces} vez por token (α = ${alfa} µs, un supuesto) y en una sola caja no cabe`);
  const k8 = GI.dosCajas(T, rr({ modelo: 'kimi_k3' }), { caja: 'dgx_b200', servidores: 8, reparto: 'tp_pp', b: 1 });
  const ke = GI.dosCajas(T, rr({ modelo: 'ergo' }), { caja: 'dgx_b200', servidores: 2, reparto: 'ep', b: 32 });
  ok(k8.cable.veces === 7 && k8.gpus.length === 64 && ke.cable.veces === 2 * ke.moe.capas && ke.cable.veces > 100, `con 8 cajas por capas la fibra se cruza 7 veces; Ergo por expertos, ${ke.cable.veces} (dos por cada capa de expertos)`);
  const de = GI.dosCajas(T, rr({ modelo: 'llama405', formato: 'fp8' }), { caja: 'dgx_b200', servidores: 2, reparto: 'ep', b: 1 });
  ok(de.fallas.some((f) => f.id === 'reparto' && f.reparto === 'ep' && !f.moe), 'un modelo denso no se reparte por expertos: la falla «reparto»');
  // 3. «Se cae una»: Ergo en una caja con 16 a la vez se corta entera y nadie contesta; con N+1 sigue la otra copia
  const cu = GI.seCae(T, rr({ modelo: 'ergo' }), { montaje: 'una', caja: 'dgx_b200', b: 16 }), cn = GI.seCae(T, rr({ modelo: 'ergo' }), { montaje: 'n1', caja: 'dgx_b200', b: 16 });
  const cd = GI.seCae(T, rr({ modelo: 'ergo' }), { montaje: 'dos', caja: 'dgx_b200', reparto: 'tp_pp', b: 16 });
  const CG = T.guia.carga;
  ok(cu.gpu_caida === 3 && cu.caida.cortadas === 16 && !cu.caida.sigue && cu.gpus.filter((x) => x.caida).length === 8 && cerca(cu.vuelve.u2.s, cu.pesos.gb / CG.u2_gbs) && cn.caida.sigue && cn.caida.quedan === 1 && cn.caida.cortadas === 8 && cn.caida.caben_despues === cn.bmem && cn.n1.cajas === 0 && cu.n1.cajas === 1 && cu.n1.kw === cu.equipo.kw,
    `se cae la GPU 3: con una caja se cortan las ${cu.caida.cortadas} y nadie contesta (volver: ≥ ${cu.vuelve.u2.s.toFixed(1)} s desde los U.2 a ${CG.u2_gbs} GB/s); con N+1 se cortan ${cn.caida.cortadas} y sigue la otra copia; N+1 cuesta una caja más (${cu.n1.kw} kW)`);
  ok(cd.caida.cortadas === 16 && !cd.caida.sigue && cerca(cd.vuelve.parte_gb, cd.pesos.gb / 2) && cd.gpus.filter((x) => x.caida).length === 16 && cd.n1.cajas === 2, 'con una copia en dos cajas, la GPU 3 apaga las 16 GPUs; cada caja recarga su mitad; N+1 son dos cajas más');
  const c3 = GI.seCae(T, rr({ modelo: 'ergo' }), { montaje: 'una', caja: 'dgx_b300', b: 1 });
  ok(c3.vuelve.caminos_b200 && c3.n1.sin_precio && c3.n1.kw === GI.equipoDe(T, 'dgx_b300').kw, 'en el DGX B300 la recarga usa los caminos del B200 (y se dice), y N+1 no tiene precio público');
  // 4. «El rack»: el GB200 pide 120 kW y el GB300 142 kW (NVIDIA); 72 GPUs, 18 bandejas, NVLink por GPU del hecho
  const g2 = GI.rack(T, rr({ modelo: 'kimi_k3' }), { equipo: 'gb200_nvl72', b: 1 }), g3 = GI.rack(T, rr({ modelo: 'llama405' }), { equipo: 'gb300_nvl72', b: 1 });
  ok(g2.kw === 120 && g3.kw === 142 && g2.gpus.length === 72 && g2.bandejas === 18 && g2.reparto === 'ep' && g3.reparto === 'tp' && g2.nvlink_gbs === 1800 && !g2.cable && g2.copias * g2.n + g2.libres === 72,
    `el rack: GB200 ${g2.kw} kW, GB300 ${g3.kw} kW, 72 GPUs en 18 bandejas, NVLink ${g2.nvlink_gbs} GB/s por GPU, sin fibra; Kimi K3 por expertos (${g2.copias} × ${g2.n}), Llama 405B por cada capa`);
  // 5. la precarga: el equipo del resultado abre la parada que le toca
  const pd = (e, o) => JSON.stringify(GI.paradaDe(e, o));
  ok(pd('dgx_b200') === '{"parada":"caja","equipo":"dgx_b200"}' && pd('gb300_nvl72') === '{"parada":"rack","rack":"gb300_nvl72"}'
    && GI.paradaDe('varios_b300', { s: 3, nodos: 6 }).parada === 'dos' && GI.paradaDe('varios_b300', { s: 3, nodos: 6 }).servidores === 3 && GI.paradaDe('varios_b300', { s: 3, nodos: 6 }).copias === 2
    && GI.paradaDe('varios_b200', { s: 1, nodos: 2 }).parada === 'cae' && GI.paradaDe('varios_b200', { s: 1, nodos: 2 }).redondeo === null && GI.paradaDe('varios_b200', { s: 1, nodos: 5 }).redondeo.nodos === 5 && GI.paradaDe('amd_mi355x') === null,
    'paradaDe: un DGX abre «Una caja»; un NVL72, «El rack»; una copia en varios, «Dos cajas»; una copia en cada uno, «Se cae una» con N+1; AMD, nada');
  const TXM = JSON.parse(readFileSync(new URL('../dist/calculadora/tu-modelo/index.html', import.meta.url), 'utf8').match(/id="calc-datos">([\s\S]*?)<\/script>/)[1]).tx;
  const xb = DM.dimensionar(T, { tarea: 'modelo', modelo: 'kimi_k3', formato: 'bf16', a_la_vez: 12 });
  const hb = vistaModelo(xb, T, TXM, { pre: '', build: 'b', enlace: 'https://x/?modelo=kimi_k3&formato=bf16&a_la_vez=12', hoy: '2026-12-09', puerta: '/calculadora/' }).html;
  const enl = (hb.match(/href="([^"]*modelo-gigante[^"]*)"/) || [, ''])[1].replace(/&amp;/g, '&');
  const qe = new URLSearchParams(enl.split('?')[1] || '');
  ok(xb.mejor.equipo === 'varios_b300' && qe.get('equipo') === 'varios_b300' && qe.get('s') === String(xb.mejor.servidores) && qe.get('nodos') === String(xb.mejor.nodos) && qe.get('rep') === xb.mejor.reparto,
    `el resultado de Kimi K3 en BF16 (${xb.mejor.etiqueta}) lleva a «El modelo gigante» con s=${qe.get('s')}, nodos=${qe.get('nodos')} y rep=${qe.get('rep')}`);
  // 6. la página sin JavaScript: la tabla de la parte B y la de los números con su fuente, en los dos idiomas
  for (const ruta of ['/simuladores/modelo-gigante/', '/en/simuladores/modelo-gigante/']) {
    const html = readFileSync(new URL(`../dist${ruta}index.html`, import.meta.url), 'utf8');
    const tb = (html.split('tabla--gigante-b')[1] || '').split('</table>')[0], th = (html.split('tabla--gigante-h')[1] || '').split('</table>')[0];
    const kimi2 = GI.dosCajas(T, rr({ modelo: 'kimi_k3' }), { caja: 'dgx_b200', servidores: 2, reparto: 'tp_pp', b: 1 });
    const filasH = (th.match(/<tr>/g) || []).length - 1, fuentes = (th.match(/href="https:/g) || []).length;
    ok((tb.match(/<tr>/g) || []).length === 17 && tb.includes(`>${kimi2.caben.toLocaleString('en-US')}<`) && tb.includes('120 kW') && tb.includes('142 kW') && filasH >= 17 && fuentes === filasH - 1 && /1,800 GB\/s/.test(th) && /10 µs/.test(th)
      && /id="dos-cajas-y-el-rack"/.test(html) && !/\{[a-z0-9_]+\}/.test(html.replace(/<script[\s\S]*?<\/script>/g, '')),
      `${ruta}: la tabla de la parte B (4 modelos × 4 montajes; Kimi K3 en dos B200: ${kimi2.caben}; 120 y 142 kW) y ${filasH} números con fuente y fecha (α, el supuesto, sin fuente), sin marcadores sueltos`);
  }
  const es = json('content', 'textos', 'es.json').simuladores['modelo-gigante'], en = json('content', 'textos', 'en.json').simuladores['modelo-gigante'];
  ok(!/parte B|part B/i.test(JSON.stringify(es.avisos) + JSON.stringify(en.avisos) + es.resumen + en.resumen) && !('parte_b' in es.correr.vivo.precarga) && !('parte_b' in en.correr.vivo.precarga), 'los textos ya no dicen que las varias cajas y el rack son «la parte B»');
}

console.log('La portada en tres secciones: «Ármalo a mano», «Ponlo a trabajar» y «El centro de datos»');
{
  const enSeccion = (html, id) => [...((html.split(`id="gal-${id}"`)[1] || '').split('</ol>')[0].matchAll(/href="(?:\/en)?\/(?:simuladores\/([^/]+)|(casos))\/"/g))].map((m) => m[1] || m[2]);
  const MANO = ['jetson', 'tu-compu', 'la-torre', 'servidor-de-rack', 'enchufalo', 'vision'];
  const TRABAJAR = ['memoria-unificada', 'hazle-una-pregunta', 'workstation', 'servidor-despacho', 'el-cuarto', 'casos'];
  const CENTRO = ['la-escala', 'dgx-por-dentro', 'fila-de-racks', 'modelo-gigante'];
  for (const ruta of ['/', '/en/']) {
    const html = readFileSync(new URL(`../dist${ruta}index.html`, import.meta.url), 'utf8');
    ok(JSON.stringify(enSeccion(html, 'mano')) === JSON.stringify(MANO) && JSON.stringify(enSeccion(html, 'trabajar')) === JSON.stringify(TRABAJAR) && JSON.stringify(enSeccion(html, 'centro')) === JSON.stringify(CENTRO) && (html.match(/chip--tambien/g) || []).length === 4,
      `${ruta}: 6 en «Ármalo a mano» (Jetson, Tu compu, Enchúfalo y Visión con «+ ponlo a trabajar»), 6 en «Ponlo a trabajar» y 4 en «El centro de datos», cada sección de chico a grande`);
  }
}

console.log('«Ármalo a mano», fase 1: «Antes de empezar» y el aviso de paso (con un equipo de mentira)');
{
  const { manoDe } = await import('./mano.mjs');
  const { avisoPaso, QUIENES } = await import('../site/armado.js');
  const TX = { es: json('content', 'textos', 'es.json'), en: json('content', 'textos', 'en.json') };
  // el equipo de mentira: tres pasos, uno de dos personas y con su manual; una herramienta, un cuidado y un manual
  const mentira = () => ({
    hechos: [{ id: 'm_tiempo', valor: '1 a 2', unidad: 'horas', estimado: true, nota: 'Estimado: de mentira.' }, { id: 'm_llave', valor: 'una llave', fuente: 'https://ejemplo.test/llave' },
      { id: 'm_manual', valor: 'Manual de mentira', fuente: 'https://ejemplo.test/manual.pdf' }, { id: 'm_sin', valor: 'sin fuente' }],
    armado: { pasos: [{ id: 'a' }, { id: 'b', quien: 'dos_personas', manual: { doc: 'man', pagina: '2-4', hecho: 'm_llave' } }, { id: 'c', quien: 'electricista' }] },
    mano: { personas: 2, dificultad: 'media', tiempo: 'm_tiempo', herramientas: [{ id: 'llave', hechos: ['m_llave'], pasos: ['b'] }], cuidados: [{ id: 'quieto', hechos: ['m_llave'] }], manuales: [{ id: 'man', hecho: 'm_manual' }] },
  });
  const textos = () => ({ armado: { pasos: { a: { titulo: 'Paso A' }, b: { titulo: 'Paso B' }, c: { titulo: 'Paso C' } } },
    mano: { intro: 'Intro.', tiempo_nota: 'Así se estimó.', dificultad: 'Por qué.', personas: 'Quiénes.', herramientas: { llave: { nombre: 'La llave', que: 'Qué es.' } }, cuidados: { quieto: { titulo: 'Quieto', que: 'Por qué.' } } } });
  const correr = (eq, t, { enMano = true, L = 'es' } = {}) => {
    const H = Object.fromEntries(eq.hechos.map((h) => [h.id, h]));
    const esc = (x) => String(x).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
    return manoDe({ sim: { id: 'mentira', equipo: 'mentira' }, enMano, eq, A: eq.armado, t, Ts: TX[L].sitio, H, inline: (x) => x, esc, tr: (h, k) => h[k],
      enlaces: (u) => (u.length ? `<p class="ficha__fuentes">${u.join(' ')}</p>` : ''), fuenteDe: (ids) => ids.flatMap((id) => (H[id] && H[id].fuente ? [H[id].fuente] : [])), fail: (m) => { throw new Error(m); } });
  };
  const falla = (cambiar, que) => { const eq = mentira(), t = textos(); cambiar(eq, t); try { correr(eq, t); return false; } catch (e) { return new RegExp(que).test(e.message); } };
  for (const L of ['es', 'en']) {
    const r = correr(mentira(), textos(), { L }), S = TX[L].sitio.mano;
    ok(/id="antes-de-empezar"/.test(r.antes) && r.antes.includes(S.titulo) && r.antes.includes(S.manda_t) && r.antes.includes('chip--estimado') && r.antes.includes(S.personas_n.replace('%n', '2'))
      && r.antes.includes('Paso B') && r.antes.includes('https://ejemplo.test/manual.pdf') && !/\{[a-z0-9_]+\}/.test(r.antes),
      `${L}: «Antes de empezar» trae el título, el tiempo «estimado», 2 personas, la herramienta con su paso, su fuente y «${S.manda_t}» con el manual`);
    const pasos = mentira().armado.pasos, b = avisoPaso(pasos[1], r.aviso), c = avisoPaso(pasos[2], r.aviso), a = avisoPaso(pasos[0], r.aviso);
    ok(a === '' && b.includes('aviso-paso--dos_personas') && b.includes(S.quien.dos_personas.titulo) && b.includes('https://ejemplo.test/manual.pdf') && b.includes(S.pagina.replace('%p', '2-4'))
      && c.includes('aviso-paso--electricista') && c.includes(S.quien.electricista.titulo),
      `${L}: el aviso de paso: nada en un paso tuyo; «${S.quien.dos_personas.titulo}» con su manual y su página; «${S.quien.electricista.titulo}»`);
  }
  ok(QUIENES.every((q) => TX.es.sitio.mano.quien[q] && TX.en.sitio.mano.quien[q]), `los ${QUIENES.length} avisos (${QUIENES.join(', ')}) tienen texto en los dos idiomas`);
  ok(falla((eq) => { eq.mano.herramientas[0].pasos = ['z']; }, 'no existe en armado.pasos'), 'falla: una herramienta en un paso que no existe');
  ok(falla((eq) => { delete eq.hechos[0].estimado; }, 'no tiene fuente'), 'falla: un tiempo sin fuente y sin «estimado»');
  ok(falla((eq) => { eq.mano.cuidados[0].hechos = ['m_sin']; }, 'no tiene fuente ni es estimado'), 'falla: un cuidado con un hecho sin fuente');
  ok(falla((eq) => { eq.mano.cuidados[0].hechos = []; }, 'no tiene hechos'), 'falla: un cuidado sin hechos');
  ok(falla((eq, t) => { delete t.mano.herramientas.llave.que; }, 'mano.herramientas.llave.que no existe'), 'falla: una herramienta sin texto');
  ok(falla((eq) => { eq.armado.pasos[0].quien = 'vecino'; }, 'dice quien'), 'falla: un «quien» que no es electricista ni dos personas');
  ok(falla((eq) => { eq.armado.pasos[1].manual.doc = 'otro'; }, 'no está en mano.manuales'), 'falla: un paso que cita un manual que no está');
  ok(falla((eq) => { eq.mano.dificultad = 'fácil'; }, 'mano.dificultad'), 'falla: una dificultad que no es baja, media o alta');
  ok(falla((eq, t) => { delete t.mano; }, 'simuladores.mentira.mano no existe'), 'falla: un simulador de «Ármalo a mano» con «mano» en su equipo y sin sus textos');
  // los de verdad: la torre y la Jetson, en español y en inglés, sin JavaScript
  for (const [id, n] of [['la-torre', 25], ['jetson', 10]]) for (const L of ['es', 'en']) {
    const html = readFileSync(new URL(`../dist${L === 'en' ? '/en' : ''}/simuladores/${id}/index.html`, import.meta.url), 'utf8'), S = TX[L].sitio.mano;
    const i = html.indexOf('id="antes-de-empezar"'), j = html.indexOf('aria-labelledby="ar-t"'), sec = html.slice(i, html.indexOf('</section>', i));
    const pasos = (html.split('<ol class="pasos-lista">')[1] || '').split('</ol>')[0];
    ok(i > 0 && j > i && sec.includes(S.manda_t) && sec.includes(S.herramientas) && sec.includes(S.cuidados) && (sec.match(/class="ficha__fuentes"/g) || []).length >= 4 && !/\{[a-z0-9_]+\}/.test(sec) && (pasos.match(/<li>/g) || []).length === n && !/aviso-paso/.test(pasos),
      `${L === 'en' ? '/en' : ''}/simuladores/${id}/: «${S.titulo}» arriba de los ${n} pasos, con herramientas, cuidados, fuentes y «${S.manda_t}»; ningún paso con aviso todavía`);
  }
  // los otros simuladores no cambian: ninguno más trae «Antes de empezar» (la fase 2 suma el rack, Enchúfalo y Visión; la 8, Tu compu)
  const otros = simuladores.filter((s) => !['la-torre', 'jetson', 'servidor-de-rack', 'enchufalo', 'vision', 'tu-compu'].includes(s.id) && existsSync(new URL(`../dist/simuladores/${s.id}/index.html`, import.meta.url)));
  ok(otros.every((s) => !readFileSync(new URL(`../dist/simuladores/${s.id}/index.html`, import.meta.url), 'utf8').includes('id="antes-de-empezar"')), `los otros ${otros.length} simuladores no traen «Antes de empezar»`);
}

console.log('«Ármalo a mano», fase 2: el rack, Enchúfalo y Visión; los avisos de electricista, de dos personas y de altura; la portada');
{
  const { manoDe, vetadaEn } = await import('./mano.mjs');
  const TX = { es: json('content', 'textos', 'es.json'), en: json('content', 'textos', 'en.json') };
  const EQ = (id) => json('content', 'equipos', `${id}.json`);
  // todo paso de Enchúfalo que toca el tablero, el cable del circuito o un contacto nuevo lo hace un electricista; los demás, tú
  const ench = EQ('enchufalo').armado.pasos, deElectricista = ench.filter((p) => /^(breaker|circuito|contacto)_/.test(p.id));
  ok(deElectricista.length === 6 && deElectricista.every((p) => p.quien === 'electricista') && ench.filter((p) => !deElectricista.includes(p)).every((p) => !p.quien),
    `Enchúfalo: los ${deElectricista.length} pasos del tablero, el cable y los contactos (${deElectricista.map((p) => p.id).join(', ')}) llevan «electricista»; los otros ${ench.length - deElectricista.length}, ninguno`);
  // y ninguno de esos textos enseña a instalar, en los dos idiomas; cada uno dice qué pedirle
  for (const L of ['es', 'en']) {
    const P = TX[L].simuladores.enchufalo.armado.pasos;
    const malos = deElectricista.filter((p) => vetadaEn(P[p.id]));
    ok(!malos.length && deElectricista.every((p) => /\*\*(Qué pedirle|What to ask for):\*\*/.test(P[p.id].que)), `${L}: los pasos de electricista dicen «${L === 'es' ? 'Qué pedirle' : 'What to ask for'}» y ningún verbo de instalación${malos.length ? ` (${malos.map((p) => `${p.id}: ${vetadaEn(P[p.id])}`).join('; ')})` : ''}`);
  }
  ok(vetadaEn({ que: 'Pela el cable y conéctalo' }) && vetadaEn({ que: 'Strip the wire' }) && vetadaEn({ ojo: 'aprieta el tornillo' }) && !vetadaEn({ que: 'Del breaker al contacto corre el cable, escondido en la pared.' }),
    'la lista de palabras vetadas: atrapa «pela», «strip» y «aprieta», y deja pasar una descripción');
  // un paso de electricista con un verbo de instalación hace fallar el build (con un equipo de mentira)
  {
    const eq = { hechos: [{ id: 't', valor: '1', unidad: 'h', estimado: true }, { id: 'f', valor: 'x', fuente: 'https://ejemplo.test' }], armado: { pasos: [{ id: 'b', quien: 'electricista' }] },
      mano: { personas: 1, dificultad: 'baja', tiempo: 't', herramientas: [{ id: 'h', hechos: ['f'], pasos: ['b'] }], cuidados: [{ id: 'c', hechos: ['f'] }], manuales: [] } };
    const t = { armado: { pasos: { b: { titulo: 'El breaker', que: 'Atornilla el cable al breaker.' } } }, mano: { intro: 'i', tiempo_nota: 'n', dificultad: 'd', personas: 'p', herramientas: { h: { nombre: 'h', que: 'q' } }, cuidados: { c: { titulo: 'c', que: 'q' } } } };
    const H = Object.fromEntries(eq.hechos.map((h) => [h.id, h]));
    let msj = '';
    try { manoDe({ sim: { id: 'mentira', equipo: 'mentira' }, enMano: true, eq, A: eq.armado, t, Ts: TX.es.sitio, H, inline: (x) => x, esc: (x) => x, tr: (h, k) => h[k], enlaces: () => '', fuenteDe: () => [], fail: (m) => { throw new Error(m); } }); } catch (e) { msj = e.message; }
    ok(/no cómo se instala/.test(msj), 'falla: un paso de electricista que dice «Atornilla el cable»');
  }
  // los avisos de los pasos en los otros dos: subir el servidor al rack (dos personas); las cámaras y la subida (altura)
  const pasosDe = (id) => Object.fromEntries(EQ(id).armado.pasos.map((p) => [p.id, p]));
  const R = pasosDe('rack'), V = pasosDe('vision');
  ok(R.al_rack.quien === 'dos_personas' && Object.values(R).filter((p) => p.quien).length === 1, 'el rack: solo «Al rack» lleva aviso (dos personas)');
  ok(V.camaras.quien === 'altura' && V.subida.quien === 'altura' && V.servidor.quien === 'dos_personas' && Object.values(V).filter((p) => p.quien).length === 3, 'Visión: las cámaras y la subida (altura), el servidor (dos personas)');
  // las páginas: «Antes de empezar» arriba de los pasos, y en la lista sin JavaScript, los avisos (español e inglés)
  for (const [id, n, avisos] of [['servidor-de-rack', 32, { dos_personas: 1 }], ['enchufalo', 12, { electricista: 6 }], ['vision', 11, { altura: 2, dos_personas: 1 }]]) for (const L of ['es', 'en']) {
    const html = readFileSync(new URL(`../dist${L === 'en' ? '/en' : ''}/simuladores/${id}/index.html`, import.meta.url), 'utf8'), S = TX[L].sitio.mano;
    const i = html.indexOf('id="antes-de-empezar"'), j = html.indexOf('aria-labelledby="ar-t"'), sec = html.slice(i, html.indexOf('</section>', i));
    const pasos = (html.split('<ol class="pasos-lista">')[1] || '').split('</ol>')[0];
    const cuenta = Object.fromEntries(Object.keys(avisos).map((q) => [q, (pasos.match(new RegExp(`aviso-paso--${q}"`, 'g')) || []).length]));
    ok(i > 0 && j > i && sec.includes(S.manda_t) && sec.includes('chip--estimado') && !/\{[a-z0-9_]+\}/.test(sec) && (pasos.match(/<li>/g) || []).length === n && JSON.stringify(cuenta) === JSON.stringify(avisos)
      && Object.keys(avisos).every((q) => pasos.includes(S.quien[q].titulo.replace(/'/g, '&#39;')) || pasos.includes(S.quien[q].titulo)),
      `${L === 'en' ? '/en' : ''}/simuladores/${id}/: «${S.titulo}» arriba de los ${n} pasos sin JS, con sus avisos ${JSON.stringify(cuenta)}`);
  }
  // nada de «electricista certificado»: la palabra de la NOM es «persona calificada»
  ok(!/electricista certificad/i.test(JSON.stringify(TX.es)) && !/licensed electrician/i.test(JSON.stringify(TX.en)), 'ningún texto dice «electricista certificado» (ni «licensed electrician»): la NOM dice «persona calificada»');
  // la portada: las seis tarjetas de «Ármalo a mano» con tiempo y dificultad (Tu compu desde la fase 8), en los dos idiomas
  for (const L of ['es', 'en']) {
    const html = readFileSync(new URL(`../dist${L === 'en' ? '/en' : ''}/index.html`, import.meta.url), 'utf8');
    const sec = html.slice(html.indexOf('id="gal-mano"'), html.indexOf('id="gal-trabajar"'));
    const lineas = [...sec.matchAll(/<li class="sim-t"><a href="([^"]+)">[\s\S]*?<\/li>/g)].map((m) => [m[1], (m[0].match(/class="sim-t__mano">([^<]+)</) || [])[1]]);
    const S = TX[L].sitio.mano, d = Object.values(S.dificultades).map((x) => x.toLowerCase());
    ok(lineas.length === 6 && lineas.every(([, x]) => x && d.some((k) => x.includes(k))) && (html.match(/class="sim-t__mano"/g) || []).length === 6,
      `${L}: la portada: las 6 tarjetas de «Ármalo a mano» dicen tiempo y dificultad (${lineas.map(([, x]) => x).join(' | ')})`);
  }
}

console.log('«Ármalo a mano», fase 3: la lista de piezas (content/compras/piezas.json) y las reglas de afiliados');
{
  const { comprasDe, PRECIO } = await import('./mano.mjs');
  const TX = { es: json('content', 'textos', 'es.json'), en: json('content', 'textos', 'en.json') };
  const COMPRAS = json('content', 'compras', 'piezas.json').filas;
  const MANO = { jetson: 'jetson', 'tu-compu': 'tu-compu', 'la-torre': 'torre', 'servidor-de-rack': 'rack', enchufalo: 'enchufalo', vision: 'vision' };
  ok(Object.values(MANO).every((e) => COMPRAS.some((r) => r.equipo === e)) && COMPRAS.every((r) => Object.values(MANO).includes(r.equipo)),
    `piezas.json: ${COMPRAS.length} filas, todas de los seis simuladores de «Ármalo a mano», y los seis con su lista`);
  ok(COMPRAS.every((r) => r.link === '' && (r.opciones || []).every((o) => o.link === '')), 'piezas.json: todavía ningún link (los pone el dueño cuando tenga su alta; plan-afiliados §6)');
  // lo que decidió el dueño para el rack: link en lo suelto; el chasis y la Server Edition, con un integrador
  const fila = (e, id) => COMPRAS.find((r) => r.equipo === e && r.id === id);
  ok(fila('rack', 'chasis').regla === 'integrador' && fila('rack', 'gpu').opciones.find((o) => o.id === 'server').regla === 'integrador' && !fila('rack', 'gpu').opciones.find((o) => o.id === 'maxq').regla
    && ['rieles', 'pdu', 'ram', 'disco'].every((id) => !fila('rack', id).regla), 'el rack: el chasis y la Server Edition se cotizan con un integrador; los rieles, las PDU, la RAM, el disco y la Max-Q, no');
  ok(['breaker', 'contacto', 'cable'].every((id) => fila('enchufalo', id).regla === 'electricista'), 'Enchúfalo: los breakers, los contactos y el cable de los circuitos dicen «lo instala una persona calificada»');
  // Tu compu: una máquina concreta que se vende en México (tarjeta madre, gabinete, fuente y CPU con su hecho y su fuente)
  const tc = json('content', 'equipos', 'tu-compu.json'), Htc = Object.fromEntries(tc.hechos.map((h) => [h.id, h]));
  ok(['madre', 'gabinete', 'fuente', 'cpu'].every((id) => { const r = fila('tu-compu', id); return r.tipo === 'modelo' && /^https:/.test(Htc[r.modelo].fuente) && /Se vende en México/.test(Htc[r.modelo].nota); })
    && ['ram', 'nvme', 'disipador'].every((id) => fila('tu-compu', id).tipo === 'especificacion'),
    `Tu compu: ${['madre', 'gabinete', 'fuente', 'cpu'].map((id) => Htc[fila('tu-compu', id).modelo].valor).join(', ')}: modelos con fuente que se venden en México; la RAM, el disco y el disipador, especificación`);
  // con un equipo de mentira: las reglas que hacen fallar el build
  const mentira = () => ({ eq: { hechos: [{ id: 'm_server', valor: 'NVIDIA RTX PRO 6000 Blackwell Server Edition', fuente: 'https://ejemplo.test/se' }, { id: 'm_riel', valor: 'Un riel', fuente: 'https://ejemplo.test/riel' }],
    piezas: [{ id: 'chasis', real: 'Un chasis' }, { id: 'gpu', real: 'Una GPU' }, { id: 'riel', real: 'Un riel' }], cables: [] },
  filas: [{ id: 'chasis', equipo: 'mentira', pieza: 'chasis', tipo: 'modelo', cuantas: 1, regla: 'integrador', link: '', revisado: '2026-12-10' },
    { id: 'gpu', equipo: 'mentira', pieza: 'gpu', tipo: 'modelo', cuantas: 2, modelo: 'm_server', link: '', revisado: '2026-12-10' },
    { id: 'riel', equipo: 'mentira', pieza: 'riel', tipo: 'especificacion', cuantas: 1, hechos: ['m_riel'], link: '', revisado: '2026-12-10' }],
  t: { piezas: { chasis: { nombre: 'El chasis' }, gpu: { nombre: 'La GPU' }, riel: { nombre: 'El riel' } }, cables: {}, compras: { intro: 'Intro.', filas: { chasis: { para: 'Para.' }, gpu: { para: 'Para.' }, riel: { para: 'Para.' } } } } });
  const esc = (x) => String(x).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
  const correr = (m, lang = 'es') => { const H = Object.fromEntries(m.eq.hechos.map((h) => [h.id, h])); return comprasDe({ sim: { id: 'mentira', equipo: 'mentira' }, eq: m.eq, filas: m.filas, t: m.t, Ts: TX[lang].sitio, H, inline: (x) => x, esc, tr: (o, k) => o[k], enlaces: () => '', fuenteDe: () => [], lang, fail: (x) => { throw new Error(x); } }); };
  const falla = (cambiar, que) => { const m = mentira(); cambiar(m); try { correr(m); return false; } catch (e) { return new RegExp(que).test(e.message); } };
  const LINK = 'https://mercadolibre.com/sec/1abcde';
  ok(falla((m) => { m.filas[0].link = LINK; }, 'integrador y trae link'), 'falla: un link en lo que se cotiza con un integrador (el chasis)');
  ok(falla((m) => { m.filas[1].link = LINK; }, 'es de centro de datos'), 'falla: un link en una pieza de centro de datos aunque nadie le haya puesto «integrador» (la Server Edition)');
  ok(falla((m) => { m.filas[2].link = 'https://www.amazon.com.mx/dp/X'; }, 'no es de Mercado Libre'), 'falla: un link que no es de Mercado Libre');
  ok(falla((m) => { m.t.compras.filas.riel.para = 'Cuesta $1,200 en la tienda.'; }, 'trae un precio'), 'falla: un precio en la lista');
  ok(falla((m) => { delete m.t.compras.filas.riel; }, 'falta su texto'), 'falla: una fila sin su texto «para»');
  ok(falla((m) => { m.filas[2].pieza = 'tornillo'; }, 'no es de mentira.json'), 'falla: una fila de una pieza que no existe');
  ok(PRECIO.test('a $ 3,539') && PRECIO.test('3,539 MXN') && PRECIO.test('US$899') && !PRECIO.test('NVIDIA GeForce RTX 5090') && !PRECIO.test('2 × 64 GB'), 'PRECIO atrapa «$ 3,539», «MXN» y «US$» y deja pasar los nombres y las cantidades');
  {
    const m = mentira(); m.filas[2].link = LINK;
    const es = correr(m), en = correr(mentira(), 'en'), m2 = mentira(); m2.filas[2].link = LINK; const en2 = correr(m2, 'en'), sin = correr(mentira());
    ok(es.includes(`href="${LINK}" rel="sponsored noopener"`) && es.includes(TX.es.sitio.compras.boton) && es.includes('compras__comision') && (es.match(/compras__ir/g) || []).length === 1,
      'es: con un link, la fila suelta trae «Búscala en Mercado Libre» (rel="sponsored noopener") y la lista, la línea de la comisión');
    ok(!/sponsored|compras__comision|mercadolibre/.test(en2) && !/compras__ir|compras__comision/.test(sin) && (sin.match(/class="compras__fila"/g) || []).length === 3 && (en.match(/class="compras__fila"/g) || []).length === 3,
      'sin link, las tres filas salen igual, sin botón ni comisión; en inglés, nunca un link de compra aunque la fila lo tenga');
  }
  // las páginas: la lista en los seis, en español y en inglés, después de los pasos, sin botones y sin precios
  for (const [id, e] of Object.entries(MANO)) for (const L of ['es', 'en']) {
    const html = readFileSync(new URL(`../dist${L === 'en' ? '/en' : ''}/simuladores/${id}/index.html`, import.meta.url), 'utf8');
    const i = html.indexOf('id="lo-que-necesitas"'), sec = html.slice(i, html.indexOf('</section>', i));
    const j = html.indexOf('aria-labelledby="ar-t"'), k = html.indexOf('aria-labelledby="cb-t"');
    const n = COMPRAS.filter((r) => r.equipo === e).length;
    ok(i > 0 && (j > 0 ? j < i : k < i) && (sec.match(/class="compras__fila"/g) || []).length === n && /<details/.test(sec) && !/compras__ir|compras__comision|sponsored/.test(sec) && !PRECIO.test(sec.replace(/<[^>]+>/g, ' ')) && !/\{[a-z0-9_]+\}/.test(sec) && !/\]\(|\*\*/.test(sec)
      && (sec.includes(TX[L].sitio.compras.titulo.replace(/'/g, '&#39;')) || sec.includes(TX[L].sitio.compras.titulo)),
      `${L === 'en' ? '/en' : ''}/simuladores/${id}/: «${TX[L].sitio.compras.titulo}» con sus ${n} filas, plegada, ${j > 0 ? 'después de los pasos' : 'después de la tabla de cables'}, sin botones, sin precios, sin markdown suelto`);
  }
  // dist/en entero: ningún link de compra
  const enteros = [];
  const recorrer = (d) => { for (const f of readdirSync(d, { withFileTypes: true })) { const x = `${d}/${f.name}`; if (f.isDirectory()) recorrer(x); else if (f.name.endsWith('.html')) enteros.push(x); } };
  recorrer(new URL('../dist/en', import.meta.url).pathname);
  ok(enteros.length > 10 && enteros.every((f) => !/rel="sponsored|mercadolibre\.com|meli\.la/.test(readFileSync(f, 'utf8'))), `dist/en/: ninguna de sus ${enteros.length} páginas trae un link de compra`);
  // pendientes.md: lo que el dueño buscará, sin lo que se cotiza con un integrador
  const pend = readFileSync(new URL('../content/compras/pendientes.md', import.meta.url), 'utf8');
  const esperadas = COMPRAS.flatMap((r) => (r.opciones ? r.opciones.map((o) => [o.regla || r.regla, o.busca || r.busca]) : [[r.regla, r.busca]])).filter(([g, b]) => g !== 'integrador' && b).length;
  ok((pend.match(/^- \[ \] /gm) || []).length === esperadas && !/SC747BTQ|Server Edition/.test(pend) && !PRECIO.test(pend), `content/compras/pendientes.md: ${esperadas} cosas por buscar, sin el chasis ni la Server Edition, sin precios`);
}

console.log('«Ármalo a mano», fase 4: la hoja para imprimir (/simuladores/<id>/hoja/)');
{
  const { pasosHoja, articuloDe } = await import('./mano.mjs');
  const TX = { es: json('content', 'textos', 'es.json'), en: json('content', 'textos', 'en.json') };
  const leerDist = (r) => { const f = new URL(`../dist${r}index.html`, import.meta.url); return existsSync(f) ? readFileSync(f, 'utf8') : null; };
  // los pasos del camino bueno, contados a mano: Enchúfalo a 220 V hace 12 de sus 16; los demás, todos
  const HOJAS = { 'la-torre': ['torre', 25], 'servidor-de-rack': ['rack', 32], jetson: ['jetson', 10], enchufalo: ['enchufalo', 12], vision: ['vision', 11] };
  const sitemap = readFileSync(new URL('../dist/sitemap.xml', import.meta.url), 'utf8');
  for (const [id, [e, n]] of Object.entries(HOJAS)) {
    const A = json('content', 'equipos', `${e}.json`).armado, bueno = pasosHoja(A).map((p) => p.id);
    ok(bueno.length === n && bueno.every((x, i) => i === 0 || A.pasos.findIndex((p) => p.id === x) > A.pasos.findIndex((p) => p.id === bueno[i - 1])), `${id}: el camino bueno son ${n} de sus ${A.pasos.length} pasos, en el orden de armado.pasos`);
    for (const L of ['es', 'en']) {
      const pre = L === 'en' ? '/en' : '', h = leerDist(`${pre}/simuladores/${id}/hoja/`), sim = leerDist(`${pre}/simuladores/${id}/`);
      const ids = h ? [...h.matchAll(/class="hoja__item hoja__paso" data-paso="([^"]+)"/g)].map((m) => m[1]) : [];
      ok(ids.join() === bueno.join(), `${pre}/simuladores/${id}/hoja/: la hoja tiene los mismos ${bueno.length} pasos que el armado, en el mismo orden`);
      ok(h && h.includes(TX[L].sitio.hoja.boton) && /<meta name="robots" content="noindex, follow">/.test(h) && !sitemap.includes(`${pre}/simuladores/${id}/hoja/`) && sim.includes(`href="${pre}/simuladores/${id}/hoja/"`)
        && (h.match(/<input type="checkbox" class="hoja__caja"/g) || []).length > ids.length && !/\{[a-z0-9_]+\}|\]\(|\*\*|undefined|NaN/.test(h.replace(/<script[^]*?<\/script>/g, '')),
        `${pre}/simuladores/${id}/hoja/: el botón, casillas en los pasos y en la lista, noindex, fuera del sitemap, enlazada desde el simulador, sin marcadores ni markdown sueltos`);
      const i = h.indexOf('aria-labelledby="ha-t"'), j = h.indexOf('aria-labelledby="hc-t"'), k = h.indexOf('aria-labelledby="hp-t"'), l = h.indexOf('aria-labelledby="hf-t"');
      ok(i > 0 && i < j && j < k && k < l && /hoja__fuentes/.test(h) && (L === 'es' ? /diciembre de 20\d\d/ : /December \d+, 20\d\d/).test(h), `${pre}/simuladores/${id}/hoja/: «Antes de empezar», la lista, los pasos y al final las fuentes con la fecha de revisión`);
    }
  }
  // Enchúfalo: «Para tu electricista» (qué pedirle, con su artículo de la NOM) aparte de «Lo que haces tú»
  for (const L of ['es', 'en']) {
    const h = leerDist(`${L === 'en' ? '/en' : ''}/simuladores/enchufalo/hoja/`), S = TX[L].sitio.hoja;
    const a = h.indexOf(S.electricista_t), b = h.indexOf(S.tuyo_t);
    const el = h.slice(a, b), tuyo = h.slice(b);
    const ne = (el.match(/class="hoja__item hoja__paso"/g) || []).length, nt = (tuyo.match(/class="hoja__item hoja__paso"/g) || []).length;
    ok(a > 0 && b > a && ne === 6 && nt === 6 && (el.match(/class="hoja__norma"/g) || []).length === 6 && !/hoja__norma/.test(tuyo) && !/aviso-paso--electricista/.test(h) && /hoja__sec--partida/.test(h),
      `${L}: Enchúfalo: «${S.electricista_t}» con sus 6 pasos, cada uno con su artículo de la NOM-001-SEDE-2012, y «${S.tuyo_t}» con 6, cada parte en su hoja`);
  }
  ok(articuloDe({ dato: 'Conductores chicos (artículo 240-4(d))', fuente: 'https://dof.gob.mx/x' }) === '240-4(d)' && articuloDe({ dato: 'NOM-001-SEDE-2012, 210-21(b)(1)', fuente: 'https://dof.gob.mx/x' }) === '210-21(b)(1)'
    && articuloDe({ dato: 'Circuito derivado individual (artículo 100)', fuente: 'https://dof.gob.mx/x' }) === '100' && articuloDe({ dato: 'NEMA L6-20', fuente: 'https://en.wikipedia.org/x' }) === null,
    'el artículo de la NOM sale del dato de su hecho del DOF (240-4(d), 210-21(b)(1), 100); un hecho que no es del DOF no cita artículo');
  ok(!!leerDist('/simuladores/tu-compu/hoja/') && !!leerDist('/en/simuladores/tu-compu/hoja/') && !leerDist('/simuladores/servidor-despacho/hoja/') && !leerDist('/simuladores/el-cuarto/hoja/'), 'Tu compu ya tiene hoja (fase 8); los simuladores que no son de «Ármalo a mano», no');
}

console.log('«Ármalo a mano», fase 5: fieles al manual (la torre y la Jetson)');
{
  const { manoDe, pasosHoja } = await import('./mano.mjs');
  const { avisoPaso } = await import('../site/armado.js');
  const TX = { es: json('content', 'textos', 'es.json'), en: json('content', 'textos', 'en.json') };
  const leerDist = (r) => { const f = new URL(`../dist${r}index.html`, import.meta.url); return existsSync(f) ? readFileSync(f, 'utf8') : null; };
  const REVISION = '2026-12-10';
  for (const [id, e, n] of [['la-torre', 'torre', 25], ['jetson', 'jetson', 10]]) {
    const eq = json('content', 'equipos', `${e}.json`), H = Object.fromEntries(eq.hechos.map((h) => [h.id, h]));
    const docs = Object.fromEntries(eq.mano.manuales.map((m) => [m.id, H[m.hecho]]));
    const conManual = eq.armado.pasos.filter((p) => p.manual && docs[p.manual.doc] && p.manual.pagina);
    const sinManual = eq.armado.pasos.filter((p) => p.sin_manual === true && !p.manual);
    // la prueba que pide el plan: todo paso trae su manual (documento y página o sección) o la marca explícita de que no hay
    ok(eq.armado.pasos.length === n && conManual.length + sinManual.length === n,
      `${e}.json: los ${n} pasos traen «manual» con documento y página (${conManual.length}) o «sin_manual» (${sinManual.length})`);
    ok(eq.mano.manuales.every((m) => /^https:\/\//.test(H[m.hecho].fuente) && `${H[m.hecho].revisado || ''} ${H[m.hecho].nota || ''}`.includes(REVISION)),
      `${e}.json: sus ${eq.mano.manuales.length} manuales (${eq.mano.manuales.map((m) => m.id).join(', ')}) tienen dirección y se leyeron el ${REVISION}`);
    ok(conManual.every((p) => !p.manual.hecho || (H[p.manual.hecho] && H[p.manual.hecho].fuente)), `${e}.json: el hecho que respalda cada paso existe y tiene fuente`);
    ok(eq.revisado === REVISION && String(eq.armado_revisado || '').startsWith(REVISION), `${e}.json: «revisado» y «armado_revisado» son del ${REVISION}`);
    // en la página (y en su hoja), sin JavaScript: cada paso enlaza su manual, en los dos idiomas
    for (const L of ['es', 'en']) {
      const pre = L === 'en' ? '/en' : '', html = leerDist(`${pre}/simuladores/${id}/`), hoja = leerDist(`${pre}/simuladores/${id}/hoja/`);
      const lis = (html.match(/<ol class="pasos-lista">([^]*?)<\/ol>/) || ['', ''])[1].split('</li>').slice(0, -1);
      const enlaza = (li, p) => p.sin_manual ? li.includes(TX[L].sitio.mano.sin_manual) : li.includes('class="aviso-manual"') && li.includes(`href="${docs[p.manual.doc].fuente.replace(/&/g, '&amp;')}"`);
      ok(lis.length === n && eq.armado.pasos.every((p, i) => enlaza(lis[i], p)), `${pre}/simuladores/${id}/: los ${n} pasos sin JavaScript enlazan su manual`);
      const bueno = pasosHoja(eq.armado);
      ok(hoja && (hoja.match(/class="aviso-manual"/g) || []).length === bueno.filter((p) => p.manual).length, `${pre}/simuladores/${id}/hoja/: la hoja imprime el manual de sus ${bueno.length} pasos`);
    }
  }
  // lo que la revisión corrigió y no debe volver (fuente: los manuales de cada pieza, leídos el 2026-12-10)
  const tt = (L) => TX[L].simuladores['la-torre'].armado.pasos, tj = (L) => TX[L].simuladores.jetson.armado.pasos;
  const torre = json('content', 'equipos', 'torre.json'), HT = Object.fromEntries(torre.hechos.map((h) => [h.id, h]));
  const jet = json('content', 'equipos', 'jetson.json'), HJ = Object.fromEntries(jet.hechos.map((h) => [h.id, h]));
  ok(['es', 'en'].every((L) => tt(L).disipador.ojo.includes('{noctua_orientacion}') && !/frente hacia atrás|front to back/.test(tt(L).disipador.que)) && /horizontal/.test(HT.noctua_orientacion.valor),
    'torre: el disipador sopla hacia arriba de la tarjeta, no del frente hacia atrás (lista de compatibilidad de Noctua)');
  ok(['es', 'en'].every((L) => tt(L).cpu.que.includes('{asus_cpu_marco}') && tt(L).cpu.ojo.includes('{lenovo_torx}')) && /T20/.test(HT.lenovo_torx.valor) && /AMD/.test(HT.lenovo_torx.nota),
    'torre: el CPU entra con su marco y 3 tornillos Torx T20 (ASUS 2-1, Lenovo p. 12–13); la guía de AMD no se encontró y lo dice');
  ok(['es', 'en'].every((L) => tt(L).cha_fan.que.includes('{fractal_nexus}') && tt(L).gpu1_12v.ojo.includes('{nvidia_adaptador}') && tt(L).pcie8a.ojo.includes('{asus_un_riel}') && !/azul|blue/.test(tt(L).usb3.que)),
    'torre: los ventiladores van al Nexus+ 2 (Fractal p. 20), NVIDIA pide su adaptador, un solo riel con los dos PCIE_8P (ASUS 2-14), sin USB «azules»');
  ok(/hardware_layout/.test(HJ.kit_dc.fuente) && !/botón/.test(HJ.kit_auto.valor) && /activo/.test(HJ.kit_dp_adaptador.valor) && ['es', 'en'].every((L) => !/puedes poner las dos|you can put in both/.test(tj(L).microsd.que)),
    'Jetson: el conector DC cita la distribución del hardware, el encendido automático es «de fábrica», el adaptador puede ser activo, y no se promete poner microSD y NVMe a la vez');
  // la marca «sin manual» y una página que es sección, con un paso de mentira
  const eq = { hechos: [{ id: 'm_man', valor: 'Guía de mentira', fuente: 'https://ejemplo.test/guia' }, { id: 't', valor: '1', unidad: 'h', estimado: true }],
    armado: { pasos: [{ id: 'a', manual: { doc: 'g', pagina: 'Quick Start' } }, { id: 'b', sin_manual: true }] },
    mano: { personas: 1, dificultad: 'baja', tiempo: 't', herramientas: [], cuidados: [], manuales: [{ id: 'g', hecho: 'm_man' }] } };
  const correr = (e, L = 'es') => { const H = Object.fromEntries(e.hechos.map((h) => [h.id, h])); const esc = (x) => String(x).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
    return manoDe({ sim: { id: 'mentira', equipo: 'mentira' }, enMano: false, eq: e, A: e.armado, t: { armado: { pasos: {} } }, Ts: TX[L].sitio, H, inline: (x) => x, esc, tr: (h, k) => h[k], enlaces: () => '', fuenteDe: () => [], fail: (m) => { throw new Error(m); } }); };
  for (const L of ['es', 'en']) {
    const r = correr(eq, L), a = avisoPaso(eq.armado.pasos[0], r.aviso), b = avisoPaso(eq.armado.pasos[1], r.aviso);
    ok(a.includes('https://ejemplo.test/guia') && a.includes(', Quick Start') && !a.includes(TX[L].sitio.mano.pagina.replace('%p', 'Quick')) && b.includes(TX[L].sitio.mano.sin_manual) && !b.includes('href'),
      `${L}: una sección («Quick Start») sale sin «p.»; un paso con «sin_manual» dice «${TX[L].sitio.mano.sin_manual}»`);
  }
  const roto = JSON.parse(JSON.stringify(eq)); roto.armado.pasos[0].sin_manual = true;
  let msg = ''; try { correr(roto); } catch (e) { msg = e.message; }
  ok(/sin_manual/.test(msg), 'falla: un paso con «manual» y «sin_manual» a la vez');
}

console.log('«Ármalo a mano», fase 6: fieles al manual (el servidor de rack)');
{
  const { pasosHoja } = await import('./mano.mjs');
  const TX = { es: json('content', 'textos', 'es.json'), en: json('content', 'textos', 'en.json') };
  const leerDist = (r) => { const f = new URL(`../dist${r}index.html`, import.meta.url); return existsSync(f) ? readFileSync(f, 'utf8') : null; };
  const REVISION = '2026-12-10', n = 32;
  const eq = json('content', 'equipos', 'rack.json'), H = Object.fromEntries(eq.hechos.map((h) => [h.id, h])), P = eq.armado.pasos;
  const docs = Object.fromEntries(eq.mano.manuales.map((m) => [m.id, H[m.hecho]]));
  const conManual = P.filter((p) => p.manual && docs[p.manual.doc] && p.manual.pagina);
  const sinManual = P.filter((p) => p.sin_manual === true && !p.manual);
  ok(P.length === n && conManual.length + sinManual.length === n, `rack.json: los ${n} pasos traen «manual» con documento y página (${conManual.length}) o «sin_manual» (${sinManual.length})`);
  // solo los dos del disipador Noctua van sin manual: el suyo existe, pero noctua.at no se dejó abrir el 2026-12-10
  ok(sinManual.map((p) => p.id).join() === 'pasta,disipador' && /Noctua/.test(eq.mano.nota), 'sin manual a la vista: solo la pasta y el disipador (el manual de Noctua no se pudo abrir), y la nota lo dice');
  ok(eq.mano.manuales.length === 8 && eq.mano.manuales.every((m) => /^https:\/\//.test(H[m.hecho].fuente) && `${H[m.hecho].revisado || ''} ${H[m.hecho].nota || ''}`.includes(REVISION)),
    `rack.json: sus ${eq.mano.manuales.length} manuales (${eq.mano.manuales.map((m) => m.id).join(', ')}) tienen dirección y se leyeron el ${REVISION}`);
  ok(conManual.every((p) => !p.manual.hecho || (H[p.manual.hecho] && H[p.manual.hecho].fuente && (p.hechos || []).includes(p.manual.hecho))), 'rack.json: el hecho que respalda cada paso existe, tiene fuente y es de ese paso');
  ok(eq.revisado === REVISION && String(eq.armado_revisado || '').startsWith(REVISION), `rack.json: «revisado» y «armado_revisado» son del ${REVISION}`);
  for (const L of ['es', 'en']) {
    const pre = L === 'en' ? '/en' : '', html = leerDist(`${pre}/simuladores/servidor-de-rack/`), hoja = leerDist(`${pre}/simuladores/servidor-de-rack/hoja/`);
    const lis = (html.match(/<ol class="pasos-lista">([^]*?)<\/ol>/) || ['', ''])[1].split('</li>').slice(0, -1);
    const enlaza = (li, p) => p.sin_manual ? li.includes(TX[L].sitio.mano.sin_manual) : li.includes('class="aviso-manual"') && li.includes(`href="${docs[p.manual.doc].fuente.replace(/&/g, '&amp;')}"`);
    ok(lis.length === n && P.every((p, i) => enlaza(lis[i], p)), `${pre}/simuladores/servidor-de-rack/: los ${n} pasos sin JavaScript enlazan su manual`);
    const bueno = pasosHoja(eq.armado);
    ok(hoja && (hoja.match(/class="aviso-manual"/g) || []).length === bueno.filter((p) => p.manual).length, `${pre}/simuladores/servidor-de-rack/hoja/: la hoja imprime el manual de sus ${bueno.length - sinManual.length} pasos con manual`);
    // el hueco que no se cerró: «Antes de empezar» lo dice primero, antes de la lista de compras
    const iAntes = html.indexOf('id="antes-de-empezar"'), iComp = html.indexOf(TX[L].simuladores['servidor-de-rack'].mano.cuidados.compatible.titulo), iLista = html.indexOf('class="compras');
    ok(iAntes > 0 && iComp > iAntes && (iLista < 0 || iComp < iLista) && html.indexOf(TX[L].simuladores['servidor-de-rack'].mano.cuidados.desconectado.titulo) > iComp,
      `${pre}/: «${TX[L].simuladores['servidor-de-rack'].mano.cuidados.compatible.titulo}» es el primer cuidado y sale antes de la lista de compras`);
  }
  // lo que la revisión corrigió y no debe volver (los manuales de cada pieza, leídos el 2026-12-10)
  const t = (L) => TX[L].simuladores['servidor-de-rack'], ids = P.map((p) => p.id), antes = (a, b) => ids.indexOf(a) < ids.indexOf(b);
  ok(antes('corriente_b', 'entrada_a') && antes('entrada_b', 'red10g') && /mounted to the rack enclosure and all load/.test(H.apc_al_final.nota),
    'el orden: las fuentes a sus PDU y, al final, cada PDU a su circuito (APC, hoja de seguridad 990-3433J, p. 1)');
  ok(eq.mano.cuidados[0].id === 'compatible' && eq.mano.cuidados[0].hechos.includes('chasis_madres') && ['es', 'en'].every((L) => t(L).mano.cuidados.compatible.que.includes('{chasis_madres}') && Object.keys(t(L).mano.cuidados)[0] === 'compatible'),
    'la compatibilidad va primero en los cuidados, con la lista de tarjetas que Supermicro da por buenas');
  ok(['es', 'en'].every((L) => t(L).armado.pasos.cpu.que.includes('{asus_cpu_marco}') && t(L).armado.pasos.cpu.ojo.includes('{lenovo_torx}') && t(L).armado.pasos.gpu1_12v.que.includes('{nvidia_adaptador}')
    && t(L).armado.pasos.disipador.ojo.includes('{noctua_orientacion}') && !/frente hacia atrás\.|flows front to back/.test(t(L).armado.pasos.disipador.que) && !/palanca verde|green lever/.test(t(L).armado.pasos.fuente1.que)
    && t(L).armado.pasos.cha_fan.ojo.includes('{backplane_ventiladores}') && t(L).armado.pasos.red_bmc.ojo.includes('{asmb_clave}')),
    'rack: el CPU con su marco y Torx T20, el adaptador de NVIDIA, el disipador sin prometer «del frente hacia atrás», la fuente sin «palanca verde», los ventiladores del backplane y la contraseña del BMC');
  // el manual del SC747 se volvió a bajar al cerrar la fase: páginas reales y ya no «no se pudo leer»
  const pg = (id) => P.find((p) => p.id === id).manual.pagina;
  ok(pg('riel_dentro') === '20, 21, 23' && pg('riel_fuera') === '24' && pg('al_rack') === '18, 25' && pg('tapa') === '28, 30' && pg('ventiladores') === '52'
    && /p\. 10/.test(H.sc747_ventiladores_corriente.nota) && /CBL-0068L/.test(H.sc747_panel_dividido.valor),
    'SC747: los pasos del chasis citan sus páginas (20–23, 24, 18 y 25, 28 y 30, 52; la fase 9 sumó las patas, la estabilidad y el aire), y salen del manual cómo se alimentan los ventiladores (p. 10) y el cable dividido del panel (p. 80)');
  ok(['es', 'en'].every((L) => !/manual del chasis[^"]*no se pudo leer|couldn't read the chassis manual|chassis manual[^"]*couldn't be read|which we couldn't read/.test(JSON.stringify(t(L))))
    && ['es', 'en'].every((L) => t(L).armado.pasos.cha_fan.ojo.includes('{sc747_ventiladores_corriente}') && t(L).armado.pasos.f_panel.ojo.includes('{sc747_panel_dividido}')),
    'rack: ningún texto dice ya que el manual del chasis no se pudo leer; los ventiladores y el panel citan lo que dice');
}

console.log('«Ármalo a mano», fase 7: fieles al manual (Enchúfalo y Visión)');
{
  const { pasosHoja, vetadaEn } = await import('./mano.mjs');
  const TX = { es: json('content', 'textos', 'es.json'), en: json('content', 'textos', 'en.json') };
  const leerDist = (r) => { const f = new URL(`../dist${r}index.html`, import.meta.url); return existsSync(f) ? readFileSync(f, 'utf8') : null; };
  const REVISION = '2026-12-10';
  // los hechos de todos los equipos: Visión toma el manual del chasis y la guía de la Jetson con hechos_de
  const todos = {};
  for (const id of ['rack', 'jetson', 'enchufalo', 'vision']) for (const h of json('content', 'equipos', `${id}.json`).hechos) todos[h.id] = todos[h.id] || h;
  for (const [sim, eqId, n, nDocs] of [['enchufalo', 'enchufalo', 16, 5], ['vision', 'vision', 11, 5]]) {
    const eq = json('content', 'equipos', `${eqId}.json`), P = eq.armado.pasos, H = { ...todos, ...Object.fromEntries(eq.hechos.map((h) => [h.id, h])) };
    const docs = Object.fromEntries(eq.mano.manuales.map((m) => [m.id, H[m.hecho]]));
    const conManual = P.filter((p) => p.manual && docs[p.manual.doc] && p.manual.pagina);
    ok(P.length === n && conManual.length === n && !P.some((p) => p.sin_manual), `${eqId}.json: los ${n} pasos traen «manual» con documento y página (ninguno «sin manual a la vista»)`);
    ok(eq.mano.manuales.length === nDocs && eq.mano.manuales.every((m) => /^https:\/\//.test(H[m.hecho].fuente) && `${H[m.hecho].revisado || ''} ${H[m.hecho].nota || ''}`.includes(REVISION)),
      `${eqId}.json: sus ${nDocs} manuales (${eq.mano.manuales.map((m) => m.id).join(', ')}) tienen dirección y se leyeron el ${REVISION}`);
    ok(conManual.every((p) => H[p.manual.hecho] && H[p.manual.hecho].fuente && (p.hechos || []).includes(p.manual.hecho)), `${eqId}.json: el hecho que respalda cada paso existe, tiene fuente y es de ese paso`);
    ok(eq.revisado === REVISION && String(eq.armado_revisado || '').startsWith(REVISION), `${eqId}.json: «revisado» y «armado_revisado» son del ${REVISION}`);
    for (const L of ['es', 'en']) {
      const pre = L === 'en' ? '/en' : '', html = leerDist(`${pre}/simuladores/${sim}/`), hoja = leerDist(`${pre}/simuladores/${sim}/hoja/`);
      const lis = (html.match(/<ol class="pasos-lista">([^]*?)<\/ol>/) || ['', ''])[1].split('</li>').slice(0, -1);
      const bueno = pasosHoja(eq.armado);
      const enlaza = (li, p) => li.includes('class="aviso-manual"') && li.includes(`href="${docs[p.manual.doc].fuente.replace(/&/g, '&amp;')}"`) && li.includes(String(p.manual.pagina).replace(/&/g, '&amp;'));
      ok(lis.length === bueno.length && bueno.every((p, i) => enlaza(lis[i], p)), `${pre}/simuladores/${sim}/: los ${bueno.length} pasos sin JavaScript enlazan su manual, con su página o su artículo`);
      ok(hoja && (hoja.match(/class="aviso-manual"/g) || []).length === bueno.length, `${pre}/simuladores/${sim}/hoja/: la hoja imprime el manual de sus ${bueno.length} pasos`);
    }
  }
  // lo eléctrico: cada paso de electricista cita su artículo de la NOM-001-SEDE-2012, y su texto lo dice
  const E = json('content', 'equipos', 'enchufalo.json'), EP = E.armado.pasos, EH = Object.fromEntries(E.hechos.map((h) => [h.id, h]));
  const elec = EP.filter((p) => p.quien === 'electricista');
  ok(elec.length === 6 && elec.every((p) => p.manual.doc === 'nom' && /^Art\. \d{3}/.test(p.manual.pagina) && /dof\.gob\.mx/.test(EH[p.manual.hecho].fuente)),
    `Enchúfalo: los 6 pasos del electricista citan su artículo de la NOM-001-SEDE-2012 (${elec.map((p) => p.manual.pagina).join(' · ')})`);
  ok(['es', 'en'].every((L) => elec.every((p) => TX[L].simuladores.enchufalo.armado.pasos[p.id].que.includes(`{${p.manual.hecho}}`))), 'Enchúfalo: el texto de cada paso del electricista trae el dato del artículo que cita, en los dos idiomas');
  // y otra vez: ningún paso de Enchúfalo enseña a instalar lo eléctrico, tampoco los tuyos (en Visión se atornillan cámaras: eso no es eléctrico)
  const malos = [];
  for (const L of ['es', 'en']) for (const [id, t] of Object.entries(TX[L].simuladores.enchufalo.armado.pasos)) { const m = vetadaEn(JSON.parse(JSON.stringify(t).replace(/power strips?/gi, 'multicontacto'))); if (m) malos.push(`${L}/${id} ${m}`); }   // («power strip» es el multicontacto, no el verbo)
  ok(!malos.length, `ninguno de los 16 pasos de Enchúfalo usa un verbo de instalación eléctrica, en los dos idiomas${malos.length ? ` (${malos.join('; ')})` : ''}`);
  // lo que la revisión corrigió y no debe volver
  const ids = EP.map((p) => p.id), antes = (a, b) => ids.indexOf(a) < ids.indexOf(b);
  ok(antes('corriente_2', 'entrada_a') && antes('entrada_b', 'directo_1') && EP.find((p) => p.id === 'entrada_a').manual.hecho === 'apc_al_final' && /mounted to the rack enclosure and all load/.test(EH.apc_al_final.nota),
    'Enchúfalo: las fuentes a sus PDU y, al final, cada PDU a su contacto (APC, hoja de seguridad 990-3433J, p. 1), como en el rack');
  ok(EH.manual_apc.fuente.includes('990-3433J') && !JSON.stringify(E).includes('990-6391K.pdf') && /20 A 2-pole/.test(EH.apc_breaker.nota),
    'Enchúfalo: el manual de las PDU es su hoja de seguridad (la «guía» 990-6391 eran notas de versión), con la tabla de breakers de APC');
  const V = json('content', 'equipos', 'vision.json'), VH = Object.fromEntries(V.hechos.map((h) => [h.id, h]));
  ok(/^16 canales, 160 Mbps de entrada/.test(VH.nvr_16.valor) && /160 Mbps/.test(VH.nvr_16.valor_en) && VH.nvr_16.fuente.endsWith('_20261008.pdf') && VH.nvr_32.fuente.endsWith('_20261012.pdf'),
    'Visión: el NVR de 16 canales recibe 160 Mbps (la ficha del 2026-10-08; la de febrero decía 192); el de 32, su ficha nueva');
  ok(['es', 'en'].every((L) => { const P = TX[L].simuladores.vision.armado.pasos; return P.jetson.que.includes('{kit_dc}') && P.gpus.que.includes('{sc747_tarjetas}') && P.subida.ojo.includes('{tplink_sfp}') && P.poe.que.includes('{tplink_apagado}'); }),
    'Visión: la Jetson con su fuente, la T4 como dice el manual del chasis, la subida por SFP si es larga y el switch apagado mientras se cablea');
}

console.log('«Ármalo a mano», fase 9: la revisión final (lo que se corrigió y no debe volver)');
{
  const TX = { es: json('content', 'textos', 'es.json'), en: json('content', 'textos', 'en.json') };
  const leerDist = (r) => { const f = new URL(`../dist${r}index.html`, import.meta.url); return existsSync(f) ? readFileSync(f, 'utf8') : null; };
  const SIMS = ['la-torre', 'servidor-de-rack', 'jetson', 'enchufalo', 'vision', 'tu-compu'];
  const EQ = Object.fromEntries(['torre', 'rack', 'jetson', 'enchufalo', 'vision', 'tu-compu'].map((e) => [e, json('content', 'equipos', `${e}.json`)]));
  const H = (e) => Object.fromEntries(EQ[e].hechos.map((h) => [h.id, h]));
  // la hoja es para armar de verdad: ninguna frase del simulador («prueba…, a ver qué pasa», «elige», «la escena»), en los dos idiomas
  const SIMF = /a ver qué pasa|para ver qué pasa|Prueba (meter|dejar|también)|Elige|la escena|see what happens|Try (plugging|leaving)|Also try|Pick (one|which)|Choose which|the scene/;
  const malas = [];
  for (const sim of SIMS) for (const pre of ['', '/en']) { const h = leerDist(`${pre}/simuladores/${sim}/hoja/`) || ''; const m = h.replace(/<[^>]+>/g, ' ').match(SIMF); if (!h || m) malas.push(`${pre}/${sim}${m ? ` («${m[0]}»)` : ' (sin hoja)'}`); }
  ok(!malas.length, `las 12 hojas (6 × es/en) no traen frases del simulador${malas.length ? `: ${malas.join(', ')}` : ''}`);
  const sinSim = [];
  for (const L of ['es', 'en']) for (const sim of SIMS) for (const [id, t] of Object.entries(TX[L].simuladores[sim].armado.pasos)) if (SIMF.test(`${t.que || ''} ${t.ojo || ''}`)) sinSim.push(`${L}/${sim}/${id}`);
  ok(!sinSim.length, `esas frases solo viven en «sim», que la hoja no imprime${sinSim.length ? ` (están en «que» u «ojo»: ${sinSim.join(', ')})` : ''}`);
  ok(['es', 'en'].every((L) => !/«|»/.test(L === 'en' ? JSON.stringify(TX.en.simuladores['servidor-de-rack'].compras) + JSON.stringify(TX.en.simuladores.enchufalo.compras) : '')), 'el inglés de las listas usa comillas “ ”, no « »');
  // la torre: el EPS no se fuerza; el adaptador de las PCIE_CPU_12V; el marco del socket como lo dice Lenovo; las páginas
  const T = (L, s) => TX[L].simuladores[s].armado.pasos;
  ok(['es', 'en'].every((L) => !/sí entra|does fit there/.test(T(L, 'la-torre').eps1.ojo) && /adaptador|adapter/.test(T(L, 'la-torre').eps1.ojo) && /fuerces|force/.test(T(L, 'la-torre').eps1.que)),
    'la torre: las PCIE_CPU_12V llevan el adaptador de la tarjeta (ASUS p. 2-15), y el EPS no se fuerza');
  ok(['es', 'en'].every((L) => ['la-torre', 'servidor-de-rack'].every((s) => !/triángulo dorado|gold triangle/.test(T(L, s).cpu.que))), 'torre y rack: el marco del socket sin «triángulo dorado» (Lenovo: rieles y muescas)');
  const pag = (e, id) => EQ[e].armado.pasos.find((p) => p.id === id).manual.pagina;
  ok(pag('torre', 'ram') === '1-6, 2-3' && pag('torre', 'eps1') === '1-11, 2-15' && pag('torre', 'red_bmc') === '1-15, 1-24' && pag('rack', 'ram') === '1-6, 2-3' && pag('rack', 'eps1') === '1-11, 2-15' && pag('rack', 'tapa') === '28, 30' && pag('rack', 'al_rack') === '18, 25' && pag('vision', 'servidor') === '18, 25',
    'las páginas de manual corregidas en la revisión (RAM 1-6, PCIE_CPU 2-15, DM_IP_FIX 1-15, la tapa 28, la estabilidad 18)');
  ok(!/Cat 6A/.test(JSON.stringify(json('content', 'compras', 'piezas.json').filas.filter((f) => f.id === 'red' && !f.hechos.includes('eth_10g_cat6a')))), 'el cable Cat 6A de las listas tiene su hecho (10GBASE-T)');
  // el rack: el Torx y el plano en «Antes de empezar», el chasis listo para el rack, el peso entre dos según la NOM-036
  const RK = EQ.rack, RH = H('rack');
  ok(['torx', 'plano'].every((id) => RK.mano.herramientas.some((x) => x.id === id)) && RK.mano.herramientas.find((x) => x.id === 'torx').pasos.includes('cpu'), 'el rack lista el Torx T20 (paso del CPU) y el desarmador plano (las patas)');
  ok(RK.armado.pasos.find((p) => p.id === 'riel_dentro').hechos.includes('sc747_a_rack') && ['es', 'en'].every((L) => T(L, 'servidor-de-rack').riel_dentro.ojo.includes('{sc747_a_rack}')), 'el rack: antes de los rieles, las patas, la tapa y el módulo de discos girado (SC747 p. 20, 21, 32 y 33)');
  ok(RH.nom036_equipo && RH.nom036_equipo.valor === '33' && /8\.3, inciso b\), subinciso 3\)/.test(RH.nom036_equipo.nota) && ['es', 'en'].every((L) => TX[L].simuladores['servidor-de-rack'].mano.cuidados.peso.que.includes('{nom036_equipo}') && TX[L].simuladores.vision.mano.cuidados.peso.que.includes('{nom036_equipo}')),
    'el peso: entre dos, dos tercios de la suma de sus límites (NOM-036, 8.3 b) 3) I), en el rack y en Visión');
  ok(RH.chasis_peso.unidad === 'kg' && /20\.9 kg/.test(RH.chasis_peso.nota) && ['es', 'en'].every((L) => !/y las fuentes\.|and the power supplies\./.test(TX[L].simuladores['servidor-de-rack'].mano.cuidados.peso.que)), 'el peso del chasis ya trae las fuentes (no se suman dos veces), y la nota dice que Supermicro se contradice');
  ok(/rack atornillado al piso/.test(RH.sc747_estabilidad.valor) && RH.riel_fondo.fuente.includes('SC747.pdf'), 'el rack: el estabilizador o el rack atornillado al piso (SC747 p. 18); el fondo de los rieles sale del manual');
  // Visión, Jetson, Tu compu, Enchúfalo
  const VH = H('vision');
  ok(/absorbedor de energía/.test(VH.nom009_escalera.valor) && ['nvr_discos', 'charola'].every((id) => json('content', 'compras', 'piezas.json').filas.some((f) => f.equipo === 'vision' && f.id === id)), 'Visión: el arnés con su absorbedor de energía (NOM-009) y, en la lista, los discos del NVR y su charola');
  ok(EQ.jetson.mano.cuidados.some((c) => c.id === 'estatica') && EQ.jetson.mano.herramientas.some((h) => h.id === 'pulsera'), 'Jetson: la estática (especificación de la tarjeta portadora) con su pulsera');
  const CH = H('tu-compu'), antes = (L) => (leerDist(`${L === 'en' ? '/en' : ''}/simuladores/tu-compu/`) || '').match(/id="antes-de-empezar"[^]*?<\/section>/);
  ok(['es', 'en'].every((L) => antes(L) && !/BMC/.test(antes(L)[0])) && !EQ['tu-compu'].armado.pasos.some((p) => (p.hechos || []).includes('atx_5vsb')), 'Tu compu: su tarjeta no tiene BMC, y ni «Antes de empezar» ni sus pasos lo mencionan');
  ok(!CH.compu_desarmador.estimado && /Phillips screwdriver/.test(CH.compu_desarmador.nota) && /vuelve a su lugar/.test(CH.asus_c_m2.valor) && EQ['tu-compu'].armado.pasos.find((p) => p.id === 'gpu').hechos.includes('nvidia_cable_antes'),
    'Tu compu: ASUS sí nombra el desarmador (p. 1-14), el disipador del M.2 vuelve con sus tornillos y la 5090 pide el cable antes de la ranura');
  const EH = H('enchufalo'), fe = (id) => json('content', 'compras', 'piezas.json').filas.find((f) => f.equipo === 'enchufalo' && f.id === id);
  ok(EQ.enchufalo.mano.personas === 2 && EQ.enchufalo.mano.cuidados.some((c) => c.id === 'no_solo') && /Do not work alone/.test(EH.apc_no_solo.nota), 'Enchúfalo: dos personas, porque APC pide no montar las PDU a solas');
  ok(fe('contacto').modelo === 'compra_contacto' && fe('breaker').modelo === 'compra_breaker' && fe('breaker').tipo === 'especificacion' && /AP8858NA3/.test(EH.apc_caja.dato) && /200 a 240 V/.test(EH.pdu_modelo.valor),
    'Enchúfalo: la lista va por dos fases (L6-20R, breaker que acepte el tablero); la caja y la entrada son las de la AP8858NA3');
  // el título que ya termina en «?» no lleva otro punto; «(paso 8)» en singular
  ok(['', '/en'].every((pre) => !/\?\.<\/b>/.test(leerDist(`${pre}/simuladores/servidor-de-rack/`) + leerDist(`${pre}/simuladores/servidor-de-rack/hoja/`))) && /\(paso \d+\)/.test(leerDist('/simuladores/la-torre/hoja/')) && /\(step \d+\)/.test(leerDist('/en/simuladores/la-torre/hoja/')),
    'un título con «?» no lleva «?.», y «(paso 8)» va en singular');
  const lista = (h) => (h.match(/<ol class="pasos-lista">([^]*?)<\/ol>/) || ['', ''])[1];
  ok(/Step 2/.test(leerDist('/en/simuladores/tu-compu/hoja/')) && /Step 2/.test(lista(leerDist('/en/simuladores/tu-compu/'))) && !/Paso 2/.test(lista(leerDist('/en/simuladores/tu-compu/'))), 'Tu compu en inglés: la guía de Corsair dice «Step 2», no «Paso 2»');
}

// ---------------------------------------------------------------- «Proyectos de visión»: las cuentas de cada uno
{
  console.log('\nProyectos de visión');
  const R = new URL('../', import.meta.url), J = (r) => JSON.parse(readFileSync(new URL(r, R), 'utf8'));
  const f = { lang: 'es', num: (x, d = 0) => (Number.isFinite(x) ? x.toLocaleString('en-US', { minimumFractionDigits: d, maximumFractionDigits: d }) : '∞') };
  for (const id of J('content/proyectos/indice.json').orden) {
    const N = Object.fromEntries(J(`content/proyectos/${id}/hechos.json`).filter((h) => h.n !== undefined).map((h) => [h.id, h.n])), { calcular } = await import(new URL(`motor/proyectos/${id}.mjs`, R));
    for (const lang of ['es', 'en']) {
      const j = J(`content/proyectos/${id}/${lang}.json`).juega, base = Object.fromEntries(j.controles.map((c) => [c.id, c.valor]));
      // todas las esquinas: cada control en sus dos extremos (o en cada opción), combinados
      let combos = [{}]; for (const c of j.controles) combos = combos.flatMap((x) => (c.tipo === 'rango' ? [c.min, c.max] : c.opciones.map((o) => o.v)).map((v) => ({ ...x, [c.id]: v })));
      let mal = null; for (const e of [base, ...combos]) { const r = calcular({ ...e }, { N, T: j.textos, f: { ...f, lang } }), txt = [r.frase, ...j.lecturas.flatMap((l) => [r.lecturas[l.id]?.v ?? 'undefined', r.lecturas[l.id]?.nota ?? ''])].join(' | '); if (/NaN|undefined|∞|\{\w+\}/.test(txt) || /NaN|Infinity/.test(JSON.stringify(r.escena, (k, v) => (typeof v === 'number' && !Number.isFinite(v) ? 'NaN' : v)))) { mal = `${JSON.stringify(e)} → ${txt}`; break; } }
      ok(!mal, `${id} (${lang}): ${combos.length} esquinas de los controles sin NaN ni ∞${mal ? `: ${mal}` : ''}`);
      const clases = (e) => Object.values(calcular({ ...base, ...e }, { N, T: j.textos, f: { ...f, lang } }).lecturas).map((l) => l.clase);
      ok(!clases({}).includes('rojo'), `${id} (${lang}): el equipo como viene no da ningún rojo`);
      if (lang === 'es') ok(j.casos.some((c) => clases(c.estado).includes('rojo')), `${id}: al menos un caso falla de verdad`);
    }
  }
}

// el plano eléctrico de cada proyecto: los datos cuadran, la página trae todo en los dos idiomas y la revisión atrapa los errores
{
  console.log('\nEl plano eléctrico');
  const { revisarCableado, variablesST } = await import('./cableado.mjs'), { cargarProyectos } = await import('./proyectos.mjs'), RAIZ = fileURLToPath(new URL('../', import.meta.url));
  const { lista } = await cargarProyectos(RAIZ), copia = (P) => ({ ...P, cableado: structuredClone(P.cableado), cabH: structuredClone(P.cabH) });
  for (const P of lista) {
    const mal = revisarCableado(P), C = P.cableado; ok(!mal.length, `${P.id}: ${C.cables.length} cables, ${C.senales.length} entradas y salidas y ${C.cuentas.length} fuente(s) cuadran${mal.length ? `: ${mal.slice(0, 3).join(' · ')}` : ''}`);
    const faltan = []; for (const l of ['', 'en/']) { const h = readFileSync(new URL(`../dist/${l}proyectos/${P.id}/cableado/index.html`, import.meta.url), 'utf8'), v = readFileSync(new URL(`../dist/${l}proyectos/${P.id}/index.html`, import.meta.url), 'utf8'); for (const c of C.cables) if (!h.includes(`id="c-${c.n.toLowerCase()}"`)) faltan.push(`${l}${c.n}`); for (const s of C.senales) if (s.var && !h.includes(`<code>${s.var.replace(/</g, '&lt;').replace(/>/g, '&gt;')}</code>`)) faltan.push(`${l}${s.var}`); if ((h.match(/class="plano"/g) || []).length < 4) faltan.push(`${l}: pocos diagramas`); if ((v.match(new RegExp(`href="${l ? '/en' : ''}/proyectos/${P.id}/cableado/"`, 'g')) || []).length < 2) faltan.push(`${l}: el armado no lleva al plano`); }
    ok(!faltan.length, `${P.id}: la página trae cada cable y cada señal, en los dos idiomas, y el armado lleva a ella${faltan.length ? `: ${faltan.slice(0, 4).join(' · ')}` : ''}`);
    // sin el hilo del común, el PLC no ve ninguna entrada: ya pasó una vez
    ok(C.cables.some((c) => (c.hilos || []).some((h) => /\b1M\b/.test([h.a].flat().join()) || /1M/.test([c.a.b].flat().join()))), `${P.id}: el común de las entradas del PLC tiene su hilo`);
  }
  // y al revés: con un dato roto, la revisión lo dice
  const romper = (que, f, espera, P = lista[0]) => { const Q = copia(P); f(Q.cableado, Q); const m = revisarCableado(Q); ok(m.some((x) => espera.test(x)), `atrapa: ${que}${m.some((x) => espera.test(x)) ? '' : ` (dijo: ${m.slice(0, 2).join(' · ') || 'nada'})`}`); };
  romper('un cable a un equipo que no existe', (C) => { C.cables[5].a.e = 'fantasma'; }, /el equipo «fantasma» no existe/);
  romper('un cable de la escena que falta en la tabla', (C) => { for (const c of C.cables) if (c.escena === 'c_fotocelda') { delete c.escena; c.sin_escena = 'x'; } }, /«c_fotocelda» de la escena no está en la tabla/);
  romper('una entrada que no está en el programa', (C) => { C.senales[0].var = 'Inventada'; }, /«Inventada» no está en/);
  romper('una variable del programa que nadie cablea', (C) => { C.senales = C.senales.filter((s) => s.var !== 'Avance'); }, /usa «Avance»/);
  romper('una entrada puesta como salida', (C) => { C.senales[0].dir = 'S'; }, /en el otro sentido/);
  romper('una suma que no cuadra', (C, Q) => { Q.cabH[C.cuentas[0].total].n += 0.1; }, /los ramales suman/);
  romper('un consumo que cambió sin rehacer la cuenta', (C, Q) => { Q.cabH.i_ipc.n = 3; }, /los ramales suman/);
  romper('un fusible que no aguanta a su ramal', (C) => { C.ramales.find((r) => r.id === 'F6').prot = 'fus_1'; }, /carga .* y su protección/);
  romper('un fusible que no protege a su cable', (C) => { C.ramales.find((r) => r.id === 'F3').prot = 'fus_10'; }, /no protege a/);
  romper('un cable sin prueba', (C) => { for (const p of C.pruebas) p.cables = p.cables.filter((n) => n !== 'W10'); }, /W10: ninguna prueba/);
  romper('un número escrito a mano', (C) => { C.cables[0].lleva = '127 V para todo'; }, /escrito a mano/);
  const v = variablesST('PROGRAM X\nVAR_INPUT\n A, B AT %IX0.0 : BOOL; (* C : BOOL; *)\nEND_VAR\nVAR_OUTPUT\n D : UINT;\nEND_VAR'); ok(v.E.join() === 'A,B' && v.S.join() === 'D', 'lee las entradas y salidas de un programa, sin contar los comentarios');
}

// cada enlace y cada imagen propios de «Proyectos de visión» y de las dos portadas existen en dist/ (los archivos no llevan /en/)
{
  const D = new URL('../dist/', import.meta.url), rutas = ['', 'en/'].flatMap((l) => ['', 'proyectos/', ...JSON.parse(readFileSync(new URL('../content/proyectos/indice.json', import.meta.url), 'utf8')).orden.flatMap((id) => [`proyectos/${id}/`, `proyectos/${id}/cableado/`])].map((r) => l + r));
  let n = 0; const rotos = []; for (const r of rutas) for (const [, u] of readFileSync(new URL(`${r}index.html`, D), 'utf8').matchAll(/(?:href|src)="\/([^"#?]*)/g)) { const f = u.replace(/^v\/[^/]+\//, ''); n++; if (!existsSync(new URL(f.endsWith('/') || !f ? `${f}index.html` : f, D))) rotos.push(`/${r} → /${u}`); }
  ok(n > 500 && !rotos.length, `los ${n} enlaces e imágenes de los proyectos y las portadas existen${rotos.length ? `: ${rotos.length} rotos, ${rotos.slice(0, 4).join(' · ')}` : ''}`);
}

// «Prográmalo tú»: solo en los proyectos que ya están en /vision/, dos veces por página; en inglés dice que las estaciones están en español
{
  const I = JSON.parse(readFileSync(new URL('../content/proyectos/indice.json', import.meta.url), 'utf8')), mal = [];
  for (const id of I.orden) for (const l of ['', 'en/']) {
    const h = readFileSync(new URL(`../dist/${l}proyectos/${id}/index.html`, import.meta.url), 'utf8'), d = (I.programa || {})[id], n = (h.match(/class="proy-dojo"/g) || []).length;
    if (n !== (d ? 2 : 0)) mal.push(`${l}${id}: ${n} bloques`);
    if (d && (!h.includes(`href="${d.inicio}"`) || !h.includes(`href="${d.proyecto}"`))) mal.push(`${l}${id}: falta un enlace`);
    if (d && l && !/only in Spanish/.test(h)) mal.push(`${l}${id}: no avisa que está en español`);
  }
  ok(!mal.length, `«Prográmalo tú» lleva a la primera estación${mal.length ? `: ${mal.join(' · ')}` : ''}`);
}

// «Visión industrial» (/vision/): cada enlace, archivo y ancla existe, no se pide nada a otro sitio, y el código completo que se lee es el de la solución
{
  const D = new URL('../dist/', import.meta.url), I = JSON.parse(readFileSync(new URL('../content/vision/indice.json', import.meta.url), 'utf8')), est = Object.keys(I.estaciones), mal = []; let n = 0;
  const mapas = Object.keys(JSON.parse(readFileSync(new URL('../content/vision/mapas.json', import.meta.url), 'utf8'))).filter((k) => k !== 'nota');
  for (const r of ['', ...mapas.map((k) => `${k}/`), ...est.map((k) => `${k}/`)]) {
    const h = readFileSync(new URL(`vision/${r}index.html`, D), 'utf8'), ids = [...h.matchAll(/\sid="([^"]+)"/g)].map((m) => m[1]);
    for (const [, u] of h.matchAll(/(?:href|src|poster|data-src|data-marco-src)="\/([^"#?]*)/g)) { const f = u.replace(/^v\/[^/]+\//, ''); n++; if (!existsSync(new URL(f.endsWith('/') || !f ? `${f}index.html` : f, D))) mal.push(`/vision/${r} → /${u}`); }
    for (const [, a] of h.matchAll(/href="#([^"]+)"/g)) if (!ids.includes(a)) mal.push(`/vision/${r} → #${a}`);
    if (new Set(ids).size !== ids.length) mal.push(`/vision/${r}: ids repetidos`);
    if (/__BUILD__|undefined|\[object|NaN/.test(h.replace(/<(pre|script)[\s\S]*?<\/\1>/g, ''))) mal.push(`/vision/${r}: quedó un hueco del generador`);
    for (const [, u] of h.matchAll(/<(?:link rel="(?:stylesheet|preload|icon)"|script|img|video|source|iframe)[^>]*(?:href|src)="(https?:[^"]+)/g)) mal.push(`/vision/${r}: pide ${u}`);
  }
  ok(est.length === 6 && n > 100 && !mal.length, `Visión industrial: los ${n} enlaces y archivos de las ${est.length} estaciones existen${mal.length ? `: ${mal.length} mal, ${mal.slice(0, 4).join(' · ')}` : ''}`);
  // el mapa: los códigos van del 1 en adelante, sin saltos, y cada pestaña de una estación lleva el mismo número que en el mapa
  for (const p of mapas) {
    const h = readFileSync(new URL(`vision/${p}/index.html`, D), 'utf8'), en = [...h.matchAll(/<li class="([^"]*)"><a class="punto"[^>]*aria-label="Código (\d+): ([^"]+)"/g)], nuevos = en.filter((m) => !m[1].includes('vuelve')).map((m) => Number(m[2])), de = new Map(en.map((m) => [m[3], m[2]]));
    const malas = I.programa[p].flatMap((e) => [...readFileSync(new URL(`vision/${p}/${e.id}/index.html`, D), 'utf8').matchAll(/class="tuyo"><b>(\d+)<\/b>([^<]+)</g)].filter((m) => de.get(m[2]) !== m[1]).map((m) => `${e.id}: ${m[2]}`));
    ok(nuevos.length > 8 && nuevos.every((x, i) => x === i + 1) && !malas.length, `El mapa de ${p}: ${nuevos.length} códigos numerados en orden, con el mismo número en cada estación${malas.length ? `: ${malas.join(' · ')}` : ''}`);
  }
  const { cargarEstacion } = await import('./estaciones.mjs'), limpio = (x) => x.replace(/<[^>]+>/g, '').replace(/&lt;/g, '<').replace(/&gt;/g, '>').replace(/&quot;/g, '"').replace(/&#39;/g, "'").replace(/&amp;/g, '&'), pega = [];
  for (const k of est) {
    const [p, s] = k.split('/'), e = cargarEstacion(I.programa[p].find((x) => x.id === s).estacion), h = readFileSync(new URL(`vision/${k}/index.html`, D), 'utf8');
    I.estaciones[k].escribes.forEach((a, i) => { const m = h.match(new RegExp(`id="arch-${i}"[\\s\\S]*?data-version="listo"[^>]*><code>([\\s\\S]*?)</code></pre>`)), q = (x) => x.replace(/\s+/g, ''); if (!m || q(limpio(m[1])) !== q(readFileSync(`${e.solucion}/pipeline/${a}`, 'utf8'))) pega.push(`${k}: ${a}`); });
    const z = readFileSync(new URL(`kits/${e.slug}.zip`, D)); if (z.readUInt32LE(0) !== 0x04034b50 || z.length < 20000) pega.push(`${e.slug}.zip`);
  }
  ok(!pega.length, `Visión industrial: el código que se lee es el de la solución, completo, y los seis kits se bajan${pega.length ? `: ${pega.join(' · ')}` : ''}`);
}

console.log(`\n${fallas ? '✗' : '✓'} ${bien} bien · ${fallas} mal`);
process.exit(fallas ? 1 : 0);
