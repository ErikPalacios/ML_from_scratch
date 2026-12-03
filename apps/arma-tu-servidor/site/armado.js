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
// ventiladores de atrás, si se pusieron); si no, se brinca solo.

export function nuevoArmado() { return { hecho: {} }; }

export const necesario = (est, p) => !p.si || est.hecho[p.si.paso] === p.si.valor;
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
    const v = est.hecho[p.id];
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

export const ENCENDER = { torre: encender, rack: encenderRack, jetson: encenderJetson };
