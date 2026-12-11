// «Ármala»: el estado del armado de un equipo y lo que pasa al encenderlo. Sin DOM ni three.js: lo usan equipo.js en
// el navegador y tools/prueba.mjs en Node. Los pasos y sus fallas salen de content/equipos/<equipo>.json («armado»);
// los números (watts, GB/s, porcentajes), de sus hechos con fuente, ya convertidos por el build en «num».
// Cada equipo enciende a su manera: la torre con su botón y los códigos Q (encender), el servidor de rack desde su
// BMC, con la prueba de quitarle una corriente (encenderRack). ENCENDER los junta por el nombre de la escena.
//
// Un paso se resuelve con un valor:
//   'ok'      bien hecho;
//   'sin'     se dejó sin conectar (solo los pasos con «saltar»);
//   'medio'   el conector quedó a medio entrar (solo los que tienen «medio»);
//   una opción de «opciones» (la primera es la buena: '8' módulos de RAM, la fuente de '1600' W…).
// Los «intentos» (un EPS donde va un PCIe, o al revés) no cambian el estado: no entran, y el paso sigue pendiente.
// Un paso con «si» ({ paso, valor }) solo hace falta si ese otro paso quedó con ese valor (el cable de los
// ventiladores de atrás, si se pusieron); si no, se brinca solo. «valor» puede ser una lista (en «Conéctalo», los
// pasos del electricista hacen falta a 220 o a 127 V, pero no si el servidor se enchufa al contacto de pared).

export function nuevoArmado() { return { hecho: {} }; }

export const necesario = (est, p) => !p.si || [].concat(p.si.valor).includes(est.hecho[p.si.paso]);
export const pendiente = (est, pasos) => pasos.findIndex((p) => !(p.id in est.hecho) && necesario(est, p));
export const listo = (est, pasos) => pendiente(est, pasos) === -1;

export function valoresDe(p) {
  return [...(p.opciones || ['ok']), ...(p.saltar ? ['sin'] : []), ...(p.medio ? ['medio'] : [])];
}

export function hacer(est, pasos, id, valor) {
  const p = pasos.find((x) => x.id === id);
  if (!p) throw new Error(`no hay paso «${id}»`);
  const i = pasos.indexOf(p);
  if (i !== pendiente(est, pasos)) throw new Error(`el paso «${id}» no es el que sigue`);
  const v = valor ?? (p.opciones ? p.opciones[0] : 'ok');
  if (!valoresDe(p).includes(v)) throw new Error(`el paso «${id}» no acepta «${v}»`);
  est.hecho[id] = v;
  return v;
}

export function deshacer(est, pasos) {
  const hechos = pasos.filter((p) => p.id in est.hecho);
  if (!hechos.length) return null;
  const u = hechos[hechos.length - 1];
  delete est.hecho[u.id];
  return u.id;
}

// arreglar una falla ya hecha: el paso vuelve a su valor bueno sin deshacer los que siguen
export function arreglar(est, pasos, id) {
  const p = pasos.find((x) => x.id === id);
  if (!p || !(id in est.hecho)) return false;
  est.hecho[id] = p.opciones ? p.opciones[0] : 'ok';
  // lo que ahora sí hace falta por este arreglo (el cable de los ventiladores que se acaban de poner) queda hecho
  for (const q of pasos) if (q.si && q.si.paso === id && necesario(est, q) && !(q.id in est.hecho)) est.hecho[q.id] = q.opciones ? q.opciones[0] : 'ok';
  return true;
}

// lo que se ve armado: qué piezas están en su lugar y qué cables conectados (y cómo)
export function vistaDe(est, pasos) {
  const piezas = {}, cables = {};
  for (const p of pasos) {
    // (un paso que ya no hace falta no se ve, aunque se haya hecho antes de cambiar de camino)
    const v = necesario(est, p) ? est.hecho[p.id] : undefined;
    if (p.cable) cables[p.cable] = v === undefined ? 'no' : v === 'sin' ? 'no' : v === 'medio' ? 'medio' : 'si';
    else piezas[p.id] = v === undefined ? 'no' : v;
  }
  const i = pendiente(est, pasos);
  return { piezas, cables, hecho: { ...est.hecho }, actual: i === -1 ? null : pasos[i] };
}

// ---------------------------------------------------------------- encender la torre
// num: { suma_w, fuente_w, fuente_chica_w, ram_bw_modulo, cpu_canales, opp_min, opp_max }
// post: los ids de los códigos Q en orden (de «armado.post»)
export function encender(est, pasos, { num, post }) {
  const v = (id) => est.hecho[id];
  const r = { listo: listo(est, pasos), corriente: v('corriente') === 'ok', boton: v('f_panel') === 'ok', fases: [], codigos: [], alto: [], arranca: false,
    giran: {}, luces: { pcie8: false, eps: false }, avisos: [], ram: null, carga: null, gpus: 0 };
  if (!r.corriente) { r.fases.push('sin_corriente'); return r; }
  // con corriente: 5 V de espera, el BMC y la luz de las 8 pines aunque esté apagada
  r.luces.pcie8 = v('pcie8a') !== 'ok';
  r.luces.eps = v('eps1') !== 'ok' || v('eps2') !== 'ok';
  r.fases.push('espera', r.boton ? 'boton' : 'boton_start', 'pson', 'pwrok');
  // la fuente: si no alcanza, arranca igual (en reposo pide poco), pero a toda carga se pasa
  const da = v('fuente') === '850' ? num.fuente_chica_w : num.fuente_w;
  r.carga = { pide: num.suma_w, da, pct: Math.round((100 * num.suma_w) / da), opp: num.suma_w >= (num.opp_min / 100) * da, chica: v('fuente') === '850' };
  // la RAM: un módulo por canal
  const modulos = v('ram') === '8' ? 8 : 4;
  r.ram = { modulos, canales: Math.min(modulos, num.cpu_canales), bw: Math.round(Math.min(modulos, num.cpu_canales) * num.ram_bw_modulo * 10) / 10, bwMax: Math.round(num.cpu_canales * num.ram_bw_modulo * 10) / 10, fueraDeTabla: v('ram') === '4mal' };
  // las GPUs que reciben energía (un 12V-2x6 a medio entrar = 0 W para esa tarjeta)
  const gpuOk = (k) => v(`gpu${k}`) === 'ok' && v(`gpu${k}_12v`) === 'ok';
  r.gpus = [1, 2].filter(gpuOk).length;
  r.giran = { fuente: true, chipset: true, cpu: v('cpu_fan') === 'ok', cha: v('cha_fan') === 'ok', gpu1: gpuOk(1), gpu2: gpuOk(2) };
  // el POST, código por código; se detiene en el aviso del ventilador o en el de los PCIE_8P_PWR
  const fanFalta = v('cpu_fan') !== 'ok';
  const pcie8Falta = v('pcie8a') !== 'ok' || v('pcie8b') !== 'ok';
  if (fanFalta) r.alto.push('fan');
  if (pcie8Falta) r.alto.push('pcie8');
  const hasta = r.alto.length ? post.indexOf('q_97') + 1 : post.length;
  r.codigos = post.slice(0, hasta);
  r.fases.push('post');
  r.arranca = !r.alto.length;
  if (r.arranca) r.fases.push('sistema');
  for (const k of [1, 2]) if (v(`gpu${k}_12v`) === 'medio') r.avisos.push(`gpu${k}_12v`);
  if (modulos < 8) r.avisos.push(r.ram.fueraDeTabla ? 'ram_4mal' : 'ram_4bien');
  if (r.carga.chica) r.avisos.push('fuente_chica');
  return r;
}

// ---------------------------------------------------------------- encender el servidor de rack
// num: { suma_w, suma_pasiva, gpus_w, fuente_w, fuente_w_baja } (watts, de los hechos de rack.json; gpus_w = las dos Max-Q)
// No hay botón que oprimir: con la corriente, las fuentes dan 5 V de espera y el BMC arranca solo; desde su página (por
// la red del BMC) se enciende a distancia. Al final, la prueba de la redundancia: se quita la corriente A.
export function encenderRack(est, pasos, { num }) {
  const v = (id) => est.hecho[id];
  const r = { listo: listo(est, pasos), corriente: false, fases: [], codigos: [], alto: [], avisos: [], arranca: false, giran: {}, giranFin: null, carga: null, gpus: 0, prueba: null };
  const cA = v('corriente_a') === 'ok', cB = v('corriente_b') === 'b' || v('corriente_b') === 'a';
  r.corriente = cA || cB;
  if (!r.corriente) { r.fases.push('sin_corriente'); return r; }
  const misma = v('corriente_b') === 'a', baja = v('entrada_a') === '127', pasiva = v('gpu1') === 'pasiva';
  const conAire = v('ventiladores_atras') === 'si', redBmc = v('red_bmc') === 'ok';
  // lo que pide el servidor con todo a fondo contra lo que da una fuente (a 220 o a 127 V)
  // (si las pasivas se apagaron por calor, ya no piden nada: queda lo demás)
  const pasivaSinAire = pasiva && !conAire;
  const pide = pasivaSinAire ? num.suma_w - num.gpus_w : pasiva ? num.suma_pasiva : num.suma_w, da = baja ? num.fuente_w_baja : num.fuente_w;
  const fuentes = cA && cB ? 2 : 1;
  r.carga = { pide, da, fuentes, baja, pasiva, una: Math.round((100 * pide) / da), cada: Math.round((100 * pide) / (da * fuentes)) };
  r.fases.push('espera', redBmc ? 'bmc' : 'sin_red_bmc', redBmc ? 'remoto' : 'boton', 'pson', 'sensores');
  // las GPUs pasivas no tienen ventilador: dependen del aire del chasis (sin los de atrás, se frenan y se apagan)
  if (pasivaSinAire) r.fases.push('gpu_frena', 'gpu_apaga');
  r.gpus = pasivaSinAire ? 0 : 2;
  r.giran = { fuente1: cA, fuente2: cB, pared: true, atras: conAire, cpu: v('cpu_fan') === 'ok', gpu1: !pasiva, gpu2: !pasiva, chipset: true };
  r.arranca = true;
  r.fases.push('sistema');
  // los avisos (cada uno con su «Arréglalo»)
  if (!cB) r.avisos.push('una_fuente');
  if (fuentes === 1 && r.carga.una > 100) r.avisos.push('sobrecarga');
  if (misma) r.avisos.push('misma_pdu');
  if (v('ventiladores') === '3') r.avisos.push('ventilador');
  if (pasivaSinAire) r.avisos.push('pasiva_sin_aire');
  else if (pasiva) r.avisos.push('pasiva');
  if (!redBmc) r.avisos.push('sin_red_bmc');
  // la prueba de la redundancia: con las dos conectadas, se quita la corriente A. ¿La otra sola aguanta?
  if (fuentes === 2) {
    r.prueba = misma ? 'misma' : r.carga.una > 100 ? 'baja' : 'ok';
    r.fases.push('prueba', `prueba_${r.prueba}`);
    if (r.prueba === 'baja') r.avisos.push('v127');
    if (r.prueba !== 'ok') r.giranFin = {};         // el servidor se apagó: ya no gira nada
    else r.giranFin = { ...r.giran, fuente1: false };
  }
  return r;
}

// ---------------------------------------------------------------- encender la Jetson
// Como lo cuenta la guía de NVIDIA para JetPack 7.2.1: no tiene botón, se prende sola al conectarle la fuente (por su
// conector DC: el USB-C solo es de datos). El firmware muestra el logo y arranca el instalador de la memoria USB
// (Jetson ISO), que primero actualiza el firmware (hay que decirle que sí con «Y» en 30 segundos, con el teclado) y
// luego instala Jetson Linux en el NVMe o en la microSD. Al reiniciar, la primera configuración y el escritorio.
// Lo que no impide arrancar (sin NVMe, sin ventilador, sin cable de red) queda como aviso, cada uno con su «Arréglalo».
// r.destino: dónde quedó instalado el sistema ('nvme' o 'microsd').
export function encenderJetson(est, pasos) {
  const v = (id) => est.hecho[id];
  const r = { listo: listo(est, pasos), corriente: false, fases: [], codigos: [], alto: [], avisos: [], arranca: false, giran: {}, giranFin: null, destino: null };
  if (v('corriente') !== 'ok' && v('corriente') !== 'dc') {
    if (v('corriente') === 'usbc') { r.fases.push('usbc'); r.alto.push('usbc'); } else r.fases.push('sin_corriente');
    return r;
  }
  r.corriente = true;
  const imagen = v('video') === 'ok', teclado = v('teclado_usb') === 'ok', fan = v('ventilador') === 'ok';
  r.giran = { luz: true, ventilador: fan, pantalla: false };
  r.giranFin = { ...r.giran, pantalla: imagen };
  const alto = (k, ...fases) => { r.alto.push(k); r.fases.push(...fases); return r; };
  r.fases.push('luz');
  // sin monitor no se ve nada (sin él, la guía solo da el camino del cable serial, para usuarios avanzados)
  if (!imagen) return alto('sin_monitor', 'sin_monitor');
  r.fases.push('logo');
  // de dónde arranca: sin la memoria USB (o con el ISO copiado como archivo) no hay instalador; el kit llega sin sistema
  if (v('memoria') === 'sin') return alto('sin_instalador', 'sin_instalador');
  if (v('memoria') === 'copiada') return alto('usb_copiada', 'usb_copiada');
  // con el firmware de fábrica viejo, el instalador nuevo no arranca
  if (v('modulo') === 'viejo') { r.giranFin.pantalla = false; return alto('firmware_viejo', 'firmware_viejo'); }   // la pantalla se queda negra
  r.fases.push('instalador');
  // la pregunta del firmware: sin teclado nadie dice que sí, y la instalación falla más adelante
  if (!teclado) return alto('sin_teclado', 'capsula_sin', 'sin_teclado');
  r.fases.push('capsula');
  // dónde instala: en el NVMe si está puesto; si no, en la microSD (si entró hasta el fondo)
  r.destino = v('nvme') === 'ok' ? 'nvme' : v('microsd') === 'ok' ? 'microsd' : null;
  if (!r.destino) return alto('sin_destino', 'sin_destino');
  r.fases.push(`instala_${r.destino}`, 'oem', 'escritorio');
  r.giranFin.usbFuera = true;          // al terminar de instalar se quita la memoria USB
  r.arranca = true;
  if (!fan) r.avisos.push('sin_ventilador');
  if (r.destino === 'microsd') r.avisos.push('sin_nvme');
  if (v('red') === 'sin') r.avisos.push('sin_red');
  return r;
}

// ---------------------------------------------------------------- «Conéctalo»: el banco eléctrico de «Enchúfalo», armado
// Cómo quedó conectado (qué breaker, qué circuitos, a qué PDU y a qué contacto va cada fuente) se vuelve una instalación
// de motor/electrico.mjs, y con ella se cuenta lo que pasa al encenderlo: los amperes de cada circuito en reposo, en
// oficina y en el pico, si se bota un breaker (y cuándo, según su curva), y la prueba de la redundancia (se cae el
// circuito A). Ningún número propio: los de num.D salen de los hechos de enchufalo.json (datosEnchufar); las cuentas,
// de motor/electrico.mjs, que llega como «motor» (en el navegador lo carga equipo.js; en las pruebas, prueba.mjs).
// num: { D, gpus, multi_a, nombres: { a, b, pared }, linea: '%n: %a A (%p %)' }
export function instalacionDe(est, D) {
  const v = (id) => est.hecho[id];
  const camino = v('breaker_a');
  if (camino === 'pared') {
    const I = D.instalaciones.pared;
    return { camino, v: I.v, circuitos: I.circuitos, fuentes: [I.circuitos[0].id, v('pared_2') === 'sin' ? null : I.circuitos[0].id], multi: v('pared_1') === 'multi' };
  }
  const I = D.instalaciones[camino === '127' ? 'ab127' : 'ab220'];
  const [A, B] = I.circuitos;
  // con el contacto B colgado del breaker A hay un solo circuito: todo lo de B pasa por A
  const mismo = v('breaker_b') === 'mismo';
  const circuitos = mismo ? [A] : [A, B];
  const deB = mismo ? A.id : B.id;
  const segunda = camino === '127' ? v('directo_2') : v('corriente_2');
  // a 220 V la fuente 2 va a la PDU B (en el contacto B) o, por error, a la PDU A; y la PDU B, a su contacto
  const f2 = segunda === 'sin' ? null : segunda === 'a' ? A.id : deB;
  return { camino, v: I.v, circuitos, fuentes: [A.id, f2], mismo, awg14: v('circuito_a') === '14' };
}
const fmtN = (x, d = 0) => x.toLocaleString('en-US', { minimumFractionDigits: d, maximumFractionDigits: d });
const tiempoTx = (s) => (s < 1 ? null : s < 90 ? `${fmtN(s)} s` : s < 5400 ? `${fmtN(s / 60, s < 600 ? 1 : 0)} min` : `${fmtN(s / 3600, 1)} h`);
export function encenderEnchufalo(est, pasos, { num, motor }) {
  const { D, gpus, nombres, linea } = num;
  const r = { listo: listo(est, pasos), corriente: false, fases: [], codigos: [], alto: [], avisos: [], arranca: false, giran: {}, giranFin: null, porFase: {}, cifras: {}, prueba: null, botado: null };
  if (!est.hecho.breaker_a) { r.fases.push('sin_corriente'); return r; }
  const I = instalacionDe(est, D);
  const D2 = { ...D, instalaciones: { armado: { v: I.v, circuitos: I.circuitos, fuentes: I.fuentes } } };
  const base = { instalacion: 'armado', gpus };
  r.corriente = true;
  r.camino = I.camino;
  // lo que marca cada circuito en una carga: «A: 4.3 A (21 %) · B: …», y lo que la escena necesita para pintarlo
  const lineaDe = (c) => linea.replace('%n', nombres[c.id]).replace('%a', fmtN(c.amp, 1)).replace('%p', fmtN(c.pct));
  const escena = (x, extra = {}) => ({ luz: true, prendido: x.prendido, camino: I.camino, multi: !!I.multi,
    circuitos: Object.fromEntries(x.circuitos.map((c) => [c.id, { vivo: c.vivo, amp: c.amp, pct: c.pct }])), fuentes: x.fuentes.map((f) => ({ luz: f.luz, w: f.w > 0 })), ...extra });
  r.fases.push(I.camino === 'pared' ? 'pared_ya' : 'breakers', 'luz');
  r.giran = escena(motor.conectar(D2, { ...base, carga: 'reposo', apagado: true }));
  r.porFase.luz = r.giran;
  // el servidor se enciende y trabaja: reposo, oficina y el pico
  let ultimo = null;
  for (const carga of ['reposo', 'oficina', 'pico']) {
    const x = motor.conectar(D2, { ...base, carga });
    r.cifras[`w_${carga}`] = fmtN(x.P);
    r.cifras[`lin_${carga}`] = x.circuitos.map(lineaDe).join(' · ');
    ultimo = x;
    // una fuente sola a 127 V no da lo que pide el pico: su protección la corta y el servidor se apaga
    if (!x.prendido) {
      const sola = x.fuentes.find((f) => f.luz);
      r.cifras.corta_pct = sola ? fmtN(sola.pide) : '';
      r.cifras.cap = fmtN(x.cap);
      r.fases.push('fuente_corta');
      r.porFase.fuente_corta = escena(x);
      r.giranFin = escena(x);
      r.alto.push('sobrecarga');
      break;
    }
    r.fases.push(carga);
    r.porFase[carga] = escena(x);
  }
  r.arranca = true;
  const pico = ultimo;
  // el multicontacto: lo que el servidor le pide en el pico (todo pasa por él) contra lo que aguanta
  if (I.multi) { const a = pico.P / (I.v * D.fp); r.cifras.multi_a = fmtN(a, 1); r.cifras.multi_pct = fmtN((100 * a) / num.multi_a); r.avisos.push('multi'); }
  if (!pico.prendido) {
    if (I.fuentes[1] === null) r.avisos.push('una_fuente');
    return r;
  }
  // ¿se bota algo en el pico? el que tarda menos según su curva (el medio de la banda, como el banco)
  const sobre = pico.circuitos.filter((c) => c.vivo && c.veces > 1).map((c) => ({ c, t: motor.tiempoDisparo(D2, c.veces, c.curva) })).filter((x) => Number.isFinite(x.t.medio)).sort((a, b) => a.t.medio - b.t.medio)[0];
  if (sobre) {
    const { c, t } = sobre;
    r.botado = c.id;
    r.cifras.bota_n = nombres[c.id];
    r.cifras.bota_pct = fmtN(c.pct);
    r.cifras.bota_t = tiempoTx(t.medio) || '';
    r.cifras.bota_min = tiempoTx(t.min) || '';
    r.cifras.bota_max = Number.isFinite(t.max) ? tiempoTx(t.max) || '' : '';
    r.fases.push(t.instantaneo ? 'se_bota_ya' : 'se_bota');
    const despues = motor.conectar(D2, { ...base, carga: 'pico', caidos: { [c.id]: true } });
    r.porFase[r.fases[r.fases.length - 1]] = escena(despues, { botado: c.id });
    r.giranFin = escena(despues, { botado: c.id });
    if (!despues.prendido) r.fases.push('apagado');
    r.alto.push(I.camino === 'pared' ? 'pared' : 'se_bota');
  }
  // los avisos de cómo quedó (cada uno con su «Arréglalo»)
  if (I.awg14) r.avisos.push('awg14');
  if (I.fuentes[1] === null) r.avisos.push('una_fuente');
  if (I.camino !== 'pared' && I.mismo) r.avisos.push('mismo_circuito');
  else if (I.camino === '220' && est.hecho.corriente_2 === 'a') r.avisos.push('misma_pdu');
  // la prueba de la redundancia: con el servidor a fondo y las dos fuentes conectadas, se cae el circuito A
  if (!sobre && I.camino !== 'pared' && I.fuentes[1] !== null) {
    const caido = motor.conectar(D2, { ...base, carga: 'pico', caidos: { [I.circuitos[0].id]: true } });
    const sola = caido.fuentes.find((f) => f.luz);
    r.prueba = caido.prendido ? 'ok' : sola ? 'baja' : 'misma';
    r.cifras.sola_pct = sola ? fmtN(sola.pide) : '';
    r.cifras.sola_w = fmtN(pico.P);
    r.cifras.cap = fmtN(pico.cap);
    r.cifras.cada_pct = fmtN(pico.fuentes[0].pct);
    r.cifras.lin_prueba = caido.circuitos.map((c) => (c.vivo ? lineaDe(c) : `${nombres[c.id]}: —`)).join(' · ');
    r.fases.push('prueba', `prueba_${r.prueba}`);
    r.porFase[`prueba_${r.prueba}`] = escena(caido, { caido: I.circuitos[0].id });
    r.giranFin = escena(caido, { caido: I.circuitos[0].id });
    if (r.prueba === 'baja') r.avisos.push('v127');
  }
  if (!r.giranFin) r.giranFin = r.porFase.pico;
  return r;
}

// ---------------------------------------------------------------- encender la fila de racks
// De afuera hacia adentro, como en un centro de datos: los breakers de los busways, las PDU (los BMC despiertan con la
// corriente de espera), el encendido remoto desde el BMC, el arranque de los 16 servidores, el administrador de la
// subred de InfiniBand que descubre la red, la validación del cableado, la prueba de NCCL (all_reduce_perf) y la carga
// completa; al final, la prueba de quitar el busway A. num (del build, motor/fila.mjs): { rack_kw, pdu_kw, pdu_chica_kw,
// pct_chica, pct_misma, misma_sobre, da_kw, nodo_kw, frac, bw, bw_mitad, puertos, fuentes, fuentes_b }.
export function encenderFila(est, pasos, { num }) {
  const v = (id) => est.hecho[id];
  const r = { listo: listo(est, pasos), corriente: false, fases: [], codigos: [], alto: [], avisos: [], arranca: false, giran: {}, giranFin: null, cifras: {} };
  r.corriente = v('corriente_a') === 'ok' || v('corriente_b') === 'ok';
  if (!r.corriente) { r.fases.push('sin_corriente'); return r; }
  const chica = v('pdus_a') === 'chica', misma = v('fuentes_b') === 'a', sinB = v('busway_b') === 'sin';
  const conBmc = v('bmc') === 'ok', red = v('hojas') === 'ok' && v('spines') === 'ok';
  r.cifras = { rack: num.rack_kw, pdu: chica ? num.pdu_chica_kw : num.pdu_kw, pct: chica ? num.pct_chica : misma ? num.pct_misma : num.pct_bien, da: num.da_kw, nodo: num.nodo_kw, frac: num.frac,
    bw: v('rieles') === 'mitad' ? num.bw_mitad : num.bw, bw_bien: num.bw, puertos: v('rieles') === 'mitad' ? num.puertos_mitad : num.puertos };
  const pdu = { pdu_a: 'ok', pdu_b: sinB ? false : 'ok' };
  r.fases.push('breakers', 'pdus', conBmc ? 'bmc' : 'sin_bmc', 'arranque');
  r.giran = { ...pdu, nodos: true, red };
  r.porFase = { arranque: { ...pdu, nodos: true, red: false }, pdus: { ...pdu, nodos: false, red: false }, breakers: { ...pdu, nodos: false, red: false } };
  r.arranca = true;
  r.fases.push('subred', 'validacion', 'nccl');
  if (v('rieles') === 'cruzado') { r.avisos.push('riel_cruzado'); r.giran.riel_mal = 4; }
  if (v('rieles') === 'mitad') r.avisos.push('media_banda');
  // la carga completa: lo que jala cada gabinete contra sus PDU
  r.fases.push('carga');
  if (chica || (misma && num.misma_sobre)) {
    r.alto.push(chica ? 'pdu_chica' : 'misma_pdu');
    r.giran = { ...r.giran, pdu_a: 'caido', pdu_b: chica ? 'caido' : r.giran.pdu_b, nodos: false };
    r.giranFin = r.giran;
    r.fases.push('se_bota');
    if (!conBmc) r.avisos.push('sin_bmc');
    return r;
  }
  if (misma) r.giran.pdu_a = 'alto';
  r.fases.push(v('contencion') === 'no' ? 'calor_mal' : 'calor');
  if (v('contencion') === 'no') { r.avisos.push('sin_contencion'); r.giran.calor = true; }
  if (!conBmc) r.avisos.push('sin_bmc');
  // la prueba: se apaga el busway A. Sin el B, o con todas las fuentes en la A, se apaga todo; con A y B, cada servidor
  // se queda con la mitad de sus fuentes
  r.fases.push('prueba');
  const prueba = sinB ? 'una_barra' : misma ? 'misma' : num.frac < 100 ? 'frena' : 'ok';
  r.fases.push(`prueba_${prueba}`);
  if (prueba === 'una_barra') r.avisos.push('una_barra');
  if (prueba === 'misma') r.avisos.push('misma_pdu');
  r.giranFin = prueba === 'ok' ? { ...r.giran, pdu_a: 'caido' } : prueba === 'frena' ? { ...r.giran, pdu_a: 'caido', calor: true } : { pdu_a: 'caido', pdu_b: sinB ? false : 'ok', nodos: false, red: false };
  return r;
}

// ---------------------------------------------------------------- encender el DGX B200
// Como lo cuenta la guía de NVIDIA: con los cordones puestos, las fuentes dan energía de espera y el BMC arranca solo
// (la luz del botón parpadea una vez por segundo). Desde la página del BMC (o Redfish) se prende; sin su cable, alguien
// va al frente y oprime el botón. El POST (la luz parpadea cuatro veces por segundo), DGX OS, la revisión de salud
// (nvsm show health), nvidia-smi y su topología NVLink, la carga completa y, al final, la prueba de quitar la PDU A.
// Las fuentes siguen la tabla de NVIDIA de cordones perdidos: con 5 o 6, cada GPU puede llegar a su tope; con 3 o 4,
// el BMC avisa y cada GPU queda en un tope menor; con menos de 3 solo prende el BMC. PSU0–2 van a la PDU A y PSU3–5 a
// la B. num (del build, de los hechos): { gpus, gpu_w, gpu_w_baja, psus, psu_min, apaga, dimms, dimm_gb, ventiladores, enlaces }.
export function encenderDgx(est, pasos, { num }) {
  const v = (id) => est.hecho[id];
  const r = { listo: listo(est, pasos), corriente: false, fases: [], codigos: [], alto: [], avisos: [], arranca: false, giran: {}, giranFin: null, cifras: {}, porFase: {} };
  const puestas = Number(v('fuentes') || num.psus);
  const enA = v('corriente_a') === 'ok' ? Math.min(3, puestas) : 0, enB = v('corriente_b') === 'ok' ? Math.max(0, puestas - 3) : 0;
  const vivas = enA + enB;
  // qué fuentes tienen luz (PSU0–2 en la A, PSU3–5 en la B), para pintar sus LEDs
  const luzPsu = (sinA) => Array.from({ length: num.psus }, (_, k) => k < puestas && (k < 3 ? !sinA && enA > 0 : enB > 0));
  r.corriente = vivas > 0;
  if (!r.corriente) { r.fases.push('sin_corriente'); return r; }
  const bmc = v('red_bmc') === 'ok', gpuMal = v('gpus') === 'medio', fans = v('ventiladores') === '19' ? num.ventiladores - 1 : num.ventiladores;
  const estado = (luz, extra = {}) => ({ luz, psus: luzPsu(false), fans: luz !== 'espera' && luz !== 'bmc', fans_n: fans, falla: false, gpu_caida: null, ...extra });
  const tope = (n) => (n >= num.psus - 1 ? num.gpu_w : num.gpu_w_baja);
  r.cifras = { psus: vivas, puestas, gpus: num.gpus, gpu_w: tope(vivas), ram_gb: num.dimms * num.dimm_gb, fans, enlaces: num.enlaces };
  r.fases.push('espera');
  r.porFase.espera = estado('espera');
  // con menos de las mínimas, solo el BMC
  if (vivas < num.psu_min) {
    r.fases.push('pocas'); r.alto.push('psu_pocas');
    r.porFase.pocas = estado('bmc', { falla: true });
    r.giran = r.porFase.pocas; r.giranFin = r.giran;
    return r;
  }
  r.fases.push(bmc ? 'bmc' : 'sin_bmc', 'post');
  r.porFase.post = estado('post');
  // la memoria que cuenta el POST: un DIMM sin asentar no se ve
  if (v('dimms') === 'medio') r.cifras.ram_gb = (num.dimms - 1) * num.dimm_gb;
  r.fases.push('sistema', 'health');
  r.porFase.sistema = estado('on');
  r.arranca = true;
  // lo que nombra la revisión de salud (y la luz de falla)
  const falla = vivas < num.psus - 1 || v('dimms') === 'medio' || fans < num.ventiladores;
  r.porFase.health = estado('on', { falla });
  // nvidia-smi y su topología: las GPUs que ve (al arrancar las ve todas; la mal asentada se cae ya trabajando)
  const lista = (n) => Array.from({ length: n }, (_, k) => `GPU ${k}: NVIDIA B200`).join('\n');
  const topo = (n) => {
    const cab = `      ${Array.from({ length: n }, (_, k) => `GPU${k}`.padEnd(6)).join('')}NUMA`;
    return [cab, ...Array.from({ length: n }, (_, i) => `GPU${i}  ${Array.from({ length: n }, (_, j) => (i === j ? 'X' : `NV${num.enlaces}`).padEnd(6)).join('')}${i < n / 2 ? 0 : 1}`)].join('\n');
  };
  r.cifras.smi = lista(num.gpus);
  r.cifras.topo = topo(num.gpus);
  r.fases.push('smi', 'topo', 'carga');
  r.porFase.carga = estado('on', { falla, carga: true });
  if (gpuMal) {
    r.fases.push('xid79');
    r.porFase.xid79 = estado('on', { falla: true, carga: true, gpu_caida: 3 });
    r.avisos.push('gpu_medio');
  }
  // los avisos (cada uno con su «Arréglalo»)
  if (vivas < num.psus - 1) r.avisos.push('psu_cuatro');
  if (v('dimms') === 'medio') r.avisos.push('dimm_flojo');
  if (v('dimms') === 'mezcla') r.avisos.push('dimm_mezcla');
  if (fans < num.ventiladores) r.avisos.push('ventilador');
  if (!bmc) r.avisos.push('sin_bmc');
  // la prueba: con todo a fondo se cae la PDU A. Se quedan las de la B: con 3, cada GPU baja a su tope menor; con menos, se apaga
  const quedan = enB;
  const finBase = r.porFase[gpuMal ? 'xid79' : 'carga'];
  if (enA > 0 && enB > 0) {
    r.fases.push('prueba');
    const p = quedan >= num.psu_min ? 'frena' : 'apaga';
    r.fases.push(`prueba_${p}`);
    r.cifras.quedan = quedan;
    r.cifras.gpu_w_prueba = tope(quedan);
    r.porFase[`prueba_${p}`] = p === 'frena' ? { ...finBase, psus: luzPsu(true), falla: true } : { luz: 'off', psus: luzPsu(true), fans: false, falla: true, gpu_caida: null };
    if (p === 'apaga') r.avisos.push('prueba_apaga');
    r.giranFin = r.porFase[`prueba_${p}`];
  } else r.giranFin = finBase;
  r.giran = r.porFase.sistema;
  return r;
}

// ---------------------------------------------------------------- «Ármala» de «Visión en tiempo real»: el borde de 16 cámaras
// Al prender el switch, reparte su presupuesto PoE por la clase de cada cámara: las que alcanzan prenden y mandan video.
// El NVR (si se puso, con su cable) graba junto al switch. Analiza el servidor (si se puso, con su T4 bien asentada y la
// subida) o, si no, la Jetson del borde; con 16 cámaras, la Orin Nano se queda corta en el decodificador. Ningún número
// propio: num sale de motor/camaras.mjs con los hechos (el build: visionDe → D.armado).
// num: { camaras, clase_w, sw: { grande|chico: { w, prenden } }, t4|nano: { grande|chico: { dec, inf, lat, analiza, dec_uso, inf_uso, red_uso, mbps } },
//        nvr: { canales, mbps, tb }, tb_dia: { grande|chico }, srv_tb }
export function encenderVision(est, pasos, { num }) {
  const v = (id) => est.hecho[id];
  const r = { listo: listo(est, pasos), corriente: true, fases: [], codigos: [], alto: [], avisos: [], arranca: false, giran: {}, giranFin: null, cifras: {}, porFase: {} };
  const sw = v('switch') === 'chico' ? 'chico' : 'grande', S = num.sw[sw];
  const prenden = S.prenden, nvr = v('nvr') === 'ok' && v('nvr_red') === 'ok';
  const srv = v('servidor') === 'ok' && v('subida') === 'ok', jet = v('jetson') === 'ok' && v('jetson_red') === 'ok';
  const destino = srv ? 'servidor' : jet ? 'jetson' : null, F = destino ? num[destino === 'servidor' ? 't4' : 'nano'][sw] : null;
  const graba = nvr ? 'nvr' : 'servidor', tb = num.tb_dia[sw];
  const flujo = (extra) => ({ camaras: num.camaras, prenden, destino: null, gpus: 1, graba, red: 0, dec: 0, inf: 0, disco: 0, ...extra });
  r.cifras = { camaras: num.camaras, prenden, apagadas: num.camaras - prenden, reserva: fmtN(num.clase_w, 1), pide: fmtN(num.camaras * num.clase_w, 1), presupuesto: fmtN(S.w),
    cabe_w: fmtN(prenden * num.clase_w, 1), canales: num.nvr.canales, nvr_mbps: fmtN(num.nvr.mbps), tbdia: fmtN(tb, 2), srv_dias: fmtN(num.srv_tb / tb) };
  r.fases.push('switch', prenden < num.camaras ? 'poe_corto' : 'poe_todas');
  r.porFase[r.fases[1]] = flujo();
  if (prenden < num.camaras) r.avisos.push('poe_presupuesto');
  if (nvr) { r.fases.push('nvr'); r.cifras.nvr_dias = fmtN(num.nvr.tb / tb); r.cifras.mbps = fmtN(F ? F.mbps : prenden * num.mbps_cam, 0); }
  if (!destino) { r.fases.push('sin_equipo'); r.alto.push('sin_equipo'); r.giranFin = r.porFase[r.fases[1]]; r.giran = r.giranFin; if (!nvr) r.avisos.push('sin_grabar'); return r; }
  Object.assign(r.cifras, { dec: fmtN(100 * F.dec_uso), inf: fmtN(100 * F.inf_uso), lat: Number.isFinite(F.lat) ? fmtN(F.lat) : '∞', analiza: fmtN(F.analiza), mbps: fmtN(F.mbps, 0), dec_dem: fmtN(F.dec), dec_cap: fmtN(F.dec_cap) });
  if (destino === 'servidor') {
    if (v('gpus') === 'medio') {
      r.fases.push('smi_vacio'); r.alto.push('gpu_medio');
      if (!nvr) r.avisos.push(v('discos') === 'ok' ? 'sin_nvr' : 'sin_grabar');
      r.giranFin = r.porFase[r.fases[1]]; r.giran = r.giranFin;
      return r;
    }
    r.fases.push('smi', 'analiza');
  } else r.fases.push('jetson', F.dec_uso > 1 ? 'analiza_jetson_corta' : 'analiza_jetson');
  r.arranca = true;
  const fin = flujo({ destino, red: F.red_uso, dec: F.dec_uso, inf: F.inf_uso, disco: 0 });
  r.porFase[r.fases[r.fases.length - 1]] = fin;
  if (destino === 'jetson' && F.dec_uso > 1) r.avisos.push('jetson_no_alcanza');
  // la grabación: en el NVR; si no, en los discos del servidor (si los tiene); si no, nada
  if (!nvr) {
    if (destino === 'servidor' && v('discos') === 'ok') { r.fases.push('graba_servidor'); r.avisos.push('sin_nvr'); }
    else { r.fases.push('sin_grabar'); r.avisos.push('sin_grabar'); }
  }
  r.giranFin = fin; r.giran = r.porFase[r.fases[1]];
  return r;
}

// ---------------------------------------------------------------- encender «Tu compu» («Ármalo a mano», fase 8)
// Una computadora de casa con la ASUS TUF GAMING B650-PLUS WIFI: no tiene botón propio ni pantalla de códigos, sino cuatro
// luces (Q-LED: CPU, DRAM, VGA y BOOT) que se prenden una tras otra en el POST y se quedan prendidas en la que falla.
// Sin el ATX de 24 pines no llega ni el 5 V de espera; sin el cable del panel, el botón del gabinete no hace nada.
// La tarjeta de video es la que elegiste en «Córrele un modelo» (num.gpu): de ella salen la fuente que pide NVIDIA y lo
// que da su ranura. num: { gpu, sistema_w, fuente_chica_w, opp_min, ram_bw, pcie_x16, pcie_x4 } (de los hechos, en el build).
// post: los ids de las cuatro luces en orden (de «armado.post»).
export function encenderCompu(est, pasos, { num, post }) {
  const v = (id) => est.hecho[id];
  const r = { listo: listo(est, pasos), corriente: v('corriente') === 'ok', boton: v('f_panel') === 'ok', fases: [], codigos: [], alto: [], avisos: [], arranca: false,
    giran: {}, giranFin: null, cifras: {}, carga: null, gpus: 0 };
  if (!r.corriente) { r.fases.push('sin_corriente'); return r; }
  const alto = (k, ...fases) => { r.alto.push(k); r.fases.push(...fases); return r; };
  // el 5 V de espera llega a la tarjeta por el ATX de 24 pines: sin él, oprimir el botón no hace nada
  if (v('atx24') !== 'ok') return alto('atx24', 'sin_atx');
  r.fases.push('espera');
  if (!r.boton) return alto('boton', 'sin_boton');
  r.fases.push('boton', 'pson', 'pwrok');
  // lo que gira con la fuente prendida (la tarjeta de video, solo con su cable de corriente)
  const gpuOk = v('gpu_corriente') === 'ok';
  r.gpus = gpuOk ? 1 : 0;
  r.giran = { cpu: v('cpu_fan') === 'ok', cha: v('cha_fan') === 'ok', gpu: gpuOk };
  // la fuente: lo que pide NVIDIA para la tarjeta contra lo que da la que se puso
  const chica = v('fuente') === 'chica';
  const da = chica ? num.fuente_chica_w : num.sistema_w;
  r.carga = { pide: num.sistema_w, da, chica, falta: chica && num.sistema_w > num.fuente_chica_w };
  r.cifras = { pide: fmtN(num.sistema_w), da: fmtN(da), x16: fmtN(num.pcie_x16, 1), x4: fmtN(num.pcie_x4, 1), ram_bw: fmtN(num.ram_bw, 1), ram_mitad: fmtN(num.ram_bw / 2, 1) };
  // el POST, luz por luz: se queda en la primera que falla
  r.fases.push('post');
  const hasta = (q) => { r.codigos = post.slice(0, post.indexOf(q) + 1); };
  if (v('eps') !== 'ok') { hasta('qled_cpu'); return alto('eps', 'qled_cpu'); }
  if (!gpuOk) { hasta('qled_vga'); return alto('gpu_corriente', 'qled_vga'); }
  r.codigos = post.slice();
  // las luces pasaron: se apagan (ASUS: solo se queda prendida la de la pieza que falla)
  r.codigoFin = null;
  // sin el ventilador del CPU, el BIOS se detiene antes de arrancar (lo dice en la pantalla)
  if (v('cpu_fan') !== 'ok') return alto('fan', 'fan_error');
  r.arranca = true;
  r.fases.push('sistema');
  // lo que no impide arrancar (cada uno con su «Arréglalo»)
  if (v('ram') === 'un_canal') r.avisos.push('ram_un_canal');
  if (v('gpu') === 'x4') r.avisos.push('ranura_x4');
  if (v('cha_fan') !== 'ok') r.avisos.push('cha_fan');
  if (r.carga.falta) r.avisos.push('fuente_chica');
  return r;
}

export const ENCENDER = { torre: encender, rack: encenderRack, jetson: encenderJetson, enchufalo: encenderEnchufalo, fila: encenderFila, dgx: encenderDgx, vision: encenderVision, 'tu-compu': encenderCompu };

// ---------------------------------------------------------------- el aviso de un paso («Ármalo a mano», fase 1)
// Dos campos opcionales de cada paso de «armado.pasos»: «quien», si el paso no lo hace el dueño del equipo
// (QUIENES: un electricista, dos personas, o un trabajo en altura), y «manual» ({ doc, pagina, hecho }: el documento del fabricante que lo
// respalda, de «mano.manuales»; una «pagina» que empieza con número sale como «p. 2-13», otra como la sección: «Quick Start»).
// Un paso sin manual del fabricante a la vista lo dice con «sin_manual: true» (fase 5). avisoPaso los vuelve HTML con los textos que ya trae el build (tools/mano.mjs →
// tx.aviso: rótulos ya traducidos, el nombre y la URL de cada manual ya escapados). Sin DOM: lo pinta equipo.js en
// «Ármala» y el build en la lista sin JavaScript, así los dos dicen lo mismo.
export const QUIENES = ['electricista', 'dos_personas', 'altura'];
export function avisoPaso(p, tx) {
  if (!tx) return '';
  let h = '';
  const q = p.quien && tx.quien[p.quien];
  if (q) h += `<p class="aviso-paso aviso-paso--${p.quien}"><b>${q.titulo}</b> ${q.texto}</p>`;
  const m = p.manual && tx.manuales[p.manual.doc];
  const pag = m && p.manual.pagina ? String(p.manual.pagina).replace(/[<>&"]/g, '') : '';
  if (m) h += `<p class="aviso-manual">${tx.manual} <a href="${m.url}" rel="noopener" target="_blank">${m.nombre}</a>${pag ? `, ${/^\d/.test(pag) ? tx.pagina.replace('%p', pag) : (tx.secciones?.[pag] || pag)}` : ''}</p>`;
  else if (p.sin_manual && tx.sin_manual) h += `<p class="aviso-manual aviso-manual--sin">${tx.sin_manual}</p>`;
  return h;
}
