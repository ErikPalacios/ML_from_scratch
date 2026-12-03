#!/usr/bin/env node
// Las pruebas del motor contra content/banco/esperados.json:
//   - la capa estática (las calculadoras de IA Privada, vía el adaptador) da las cifras de la ficha y la lección;
//   - la capa con tiempo (paso) da el TTFT y la velocidad de la herramienta con el servidor vacío, separa los repartos
//     como dice la meta, es determinista y respeta el reloj;
//   - la tanda reproduce la tabla del p95 de la lección.
// Además revisa que cada simulador y la ficha del despacho digan lo mismo. Sale con 1 si algo falla.
//   node tools/prueba.mjs
import { cargar, numeroDe, datosCorrer, datosEnchufar } from './datos.mjs';
import * as EL from '../motor/electrico.mjs';
import * as JM from '../motor/jetson.mjs';
import { estatico } from '../motor/estatico.mjs';
import { nuevoEstado, paso, calentar, preguntar, lecturaTu, crearMedidor, medir } from '../motor/servidor.mjs';
import { tabla } from '../motor/tanda.mjs';
import { azar } from '../motor/azar.mjs';
import { crearReloj } from '../motor/reloj.mjs';
import { nuevoArmado, pendiente, necesario, hacer, deshacer, arreglar, vistaDe, encender, encenderRack, encenderJetson } from '../site/armado.js';

const { datos, despacho, simuladores, equipos, esperados: E } = cargar();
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
  ok(!fan.arranca && fan.alto.join() === 'fan' && !fan.giran.cpu && fan.codigos[fan.codigos.length - 1] === 'q_97', 'sin CPU_FAN: se detiene con «CPU Fan Error!» y el ventilador del CPU no gira');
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

console.log(`\n${fallas ? '✗' : '✓'} ${bien} bien · ${fallas} mal`);
process.exit(fallas ? 1 : 0);
