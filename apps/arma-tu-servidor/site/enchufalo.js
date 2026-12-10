// La escena 3D de «Enchúfalo» (simulador 7): el servidor de rack del simulador 6, cerrado y en su rack de 19 pulgadas con
// sus dos fuentes 1+1 y sus dos PDU, enchufado en el cuarto de TI del despacho: la pared con el tablero (los breakers),
// los circuitos que salen de él, los contactos (el de pared de 127 V y los de los circuitos A y B) y lo que ya estaba
// enchufado en el cuarto. El motor (luz, materiales, cordones, elegir, vistas, mouse) vive en motor3d.js; las cuentas,
// en motor/electrico.mjs, y site/enchufar.js le pasa a la escena lo que pasa: qué cables llevan corriente y cuánta,
// qué breaker se botó, qué fuente tiene luz. No inventa medidas: salen de content/equipos/enchufalo.json (en mm); el
// lugar de cada cosa en el cuarto es aproximado y lo dice su nota.
// Coordenadas: x a lo largo de la pared, y hacia arriba (el piso en 0), z hacia afuera de la pared.
import { crearEquipo3D } from './motor3d.js';

export function crear(contenedor, D, opciones) { return crearEquipo3D(contenedor, D, opciones, construir); }

export function construir(K) {
  const { THREE, V3, MT, std, raiz, M, caja, cil, copias, pieza, sub, piezas, cordon, cables, curva, CONN } = K;
  const S = M.sala, R = M.rack, C = M.chasis, F = M.fuente, T = M.tablero, CT = M.contacto, U = R.u;
  const ZW = S.pared_z;                                       // la cara de la pared

  // ================================================================= el cuarto: el piso y la pared
  const pared = pieza('pared', { dist: 0 });
  caja(S.ancho, 20, S.fondo, std(0xc9ccd3, 0.9, 0), S.x0 + S.ancho / 2, -10, ZW + S.fondo / 2, pared);
  caja(S.ancho, S.alto, 80, std(0xe3e5ea, 0.95, 0), S.x0 + S.ancho / 2, S.alto / 2, ZW - 40, pared);
  caja(S.ancho, 90, 14, std(0xb8bcc6, 0.8, 0), S.x0 + S.ancho / 2, 45, ZW + 7, pared);                       // el zoclo

  // ================================================================= el tablero: la caja de breakers
  const tab = pieza('tablero', { sale: [0, 0, 1], dist: 0 });
  const xT = T.x, yT = T.y, zT = ZW + T.fondo / 2;
  caja(T.ancho, T.alto, T.fondo, MT.zincOsc, xT, yT, zT, tab);
  caja(T.ancho - 30, T.alto - 30, 4, std(0xd5d8de, 0.7, 0.1), xT, yT, ZW + T.fondo + 1, tab);                    // la tapa interior (el frente muerto)
  // el principal (dos polos) arriba, y las barras de cobre
  caja(T.polo * 2, T.breaker_alto, 26, MT.negro, xT, yT + T.alto / 2 - 70, ZW + T.fondo + 10, tab);
  caja(T.polo * 2 - 8, 12, 10, MT.plasticoGris, xT, yT + T.alto / 2 - 70, ZW + T.fondo + 28, tab);
  // cada breaker: su cuerpo, su palanca (que se mueve) y la banderita roja de «se botó»
  const yB0 = yT + T.alto / 2 - 170;
  // (A y B tienen dos cuerpos en la misma pieza: el de un polo para 127 V y el de dos polos para 220 V; se ve uno u otro)
  const gBr = { pared: pieza('breaker_pared', { sale: [0, 0, 1], dist: 40, padre: tab }), a: pieza('breaker_a', { sale: [0, 0, 1], dist: 40, padre: tab }), b: pieza('breaker_b', { sale: [0, 0, 1], dist: 40, padre: tab }) };
  function breaker(k, polos, fila, lado, color) {
    const g = sub(gBr[k], [0, 0, 0], 0);
    const w = T.polo * polos, x = xT + lado * (T.polo + 6), y = yB0 - fila * (T.breaker_alto + 12), z = ZW + T.fondo + 10;
    caja(w - 2, T.breaker_alto, 26, MT.negro, x, y, z, g);
    caja(w - 6, 14, 2, color, x, y - T.breaker_alto / 2 + 10, z + 14, g);                                    // la etiqueta de color
    const palanca = sub(g, [0, 0, 0], 0); palanca.position.set(x, y + 8, z + 13);
    caja(w - 10, 26, 10, MT.plasticoGris, 0, 13, 5, palanca);
    const bandera = new THREE.Mesh(new THREE.BoxGeometry(8, 8, 1), new THREE.MeshBasicMaterial({ color: 0xff3b30 }));
    bandera.position.set(x + w / 2 - 8, y + T.breaker_alto / 2 - 10, z + 14); bandera.visible = false; g.add(bandera);
    return { g, palanca, bandera, p: V3(x, y, z + 20) };
  }
  const BR = {
    pared: breaker('pared', 1, 0, -1, MT.blanco),
    a1: breaker('a', 1, 1, -1, MT.rojo), b1: breaker('b', 1, 2, -1, MT.azul),
  };
  // a 220 V, los breakers A y B son de dos polos: otros cuerpos en el lado derecho del tablero (se ve uno u otro)
  BR.a2 = breaker('a', 2, 1, 1, MT.rojo); BR.b2 = breaker('b', 2, 2, 1, MT.azul);
  // los demás circuitos del piso (luces, contactos de las oficinas): breakers sin etiqueta, todos en una llamada de dibujo
  {
    const otrosB = [], palancas = [];
    for (const [fila, lado] of [[0, 1], [3, -1], [3, 1]]) {
      const x = xT + lado * (T.polo + 6), y = yB0 - fila * (T.breaker_alto + 12), z = ZW + T.fondo + 10;
      otrosB.push([x, y, z]); palancas.push([x, y + 14, z + 16]);
    }
    copias(T.polo - 2, T.breaker_alto, 26, MT.negro, otrosB, tab);
    copias(T.polo - 10, 26, 10, MT.plasticoGris, palancas, tab);
    // las dos barras de cobre por donde llegan las fases, detrás de los breakers
    for (const s of [-1, 1]) caja(8, T.alto - 200, 6, MT.cobre, xT + s * 6, yB0 - 120, ZW + T.fondo - 4, tab);
  }

  // ================================================================= los contactos en la pared
  const yC = CT.y, zC = ZW + 4;
  function contacto(id, x, placa) {
    const g = pieza(id, { sale: [0, 0, 1], dist: 60 });
    caja(CT.ancho, CT.alto, 8, placa, x, yC, zC, g);
    return { g, x, y: yC, z: zC + 4 };
  }
  const CP = contacto('contacto_pared', CT.x_pared, MT.blanco);
  // el doble de 127 V (NEMA 5-15R): dos caras con sus dos ranuras y la tierra
  for (const dy of [-26, 26]) {
    cil(18, 3, MT.blanco, CP.x, yC + dy, zC + 5, CP.g, { eje: 'z', seg: 20 });
    copias(2, 9, 2, MT.hueco, [[CP.x - 6, yC + dy + 2, zC + 7], [CP.x + 6, yC + dy + 2, zC + 7]], CP.g);
    cil(2.4, 2, MT.hueco, CP.x, yC + dy - 8, zC + 7, CP.g, { eje: 'z', seg: 10 });
  }
  const CA = contacto('contacto_a', CT.x_a, MT.rojo), CB = contacto('contacto_b', CT.x_b, MT.azul);
  // dos caras por contacto: la de 220 V (NEMA L6-20R, redonda, de seguro) y la de 127 V (NEMA 5-20R, con la ranura en T)
  const caras = { c220: [], c127: [] };
  for (const c of [CA, CB]) {
    const g220 = sub(c.g, [0, 0, 0], 0), g127 = sub(c.g, [0, 0, 0], 0);
    cil(24, 4, MT.negro, c.x, yC, zC + 6, g220, { eje: 'z', seg: 24 });
    copias(9, 2, 2, MT.hueco, [[c.x - 10, yC + 6, zC + 8.5], [c.x + 10, yC + 6, zC + 8.5], [c.x, yC - 12, zC + 8.5]], g220);
    caja(36, 50, 3, MT.negro, c.x, yC, zC + 5.5, g127);
    copias(2, 9, 2, MT.hueco, [[c.x - 6, yC + 4, zC + 7.5], [c.x + 6, yC + 4, zC + 7.5]], g127);
    caja(6, 2, 2, MT.hueco, c.x - 8, yC + 4, zC + 7.5, g127);
    caras.c220.push(g220); caras.c127.push(g127);
  }

  // ================================================================= los circuitos: del tablero a cada contacto, por la pared
  const cobre = (hex) => std(hex, 0.6, 0.05);
  const matCable = {};
  const yAlto = yT + T.alto / 2 + 60;
  function circuito(id, xSale, c, col) {
    const m = (matCable[id] = cobre(col));
    const z = ZW + 14;
    cordon(id, [V3(xSale, yT + T.alto / 2, z), V3(xSale, yAlto, z), V3((xSale + c.x) / 2, yAlto + 6, z), V3(c.x, yAlto, z), V3(c.x, (yAlto + c.y) / 2, z), V3(c.x, c.y + CT.alto / 2, z)], 9, m, { clavija: [26, 26, 30] });
  }
  circuito('circuito_pared', xT - 60, CP, 0xd9dbe0);
  circuito('circuito_a', xT, CA, 0xd9dbe0);
  circuito('circuito_b', xT + 60, CB, 0xd9dbe0);

  // ================================================================= lo que ya estaba en el cuarto (switch, firewall, NAS)
  const OT = M.otros;
  const otros = pieza('otros', { sale: [0, 0, 1], dist: 120 });
  caja(OT.ancho + 40, 20, OT.fondo + 20, MT.chapa, OT.x, OT.alto_mesa, ZW + OT.fondo / 2 + 30, otros);
  for (const yy of [0, 1]) for (const s of [-1, 1]) caja(20, OT.alto_mesa, 20, MT.chapa, OT.x + s * (OT.ancho / 2), OT.alto_mesa / 2 - 10 + yy * 0, ZW + 40 + yy * (OT.fondo - 20), otros);
  OT.cajas.forEach((h, k) => {
    const y0 = OT.alto_mesa + 10 + OT.cajas.slice(0, k).reduce((a, b) => a + b + 4, 0);
    caja(OT.ancho, h, OT.fondo, k === 2 ? MT.plasticoGris : MT.negro, OT.x, y0 + h / 2, ZW + OT.fondo / 2 + 30, otros);
    copias(1, 3, 3, MT.led, [0, 1, 2, 3].map((j) => [OT.x - OT.ancho / 2 + 30 + j * 14, y0 + h / 2, ZW + OT.fondo + 31]), otros);
  });

  // ================================================================= el rack (de costado: el frente mira a +x y la trasera hacia los contactos)
  const rack = pieza('rack', { dist: 0 });
  const xc = R.x, zc = R.z, alto = R.unidades * U;
  const XF = xc + R.fondo / 2, XB = xc - R.fondo / 2;
  const yU = (k) => 10 + (k - 1) * U;
  for (const x of [XF, XB]) for (const s of [-1, 1]) {
    caja(R.poste_fondo, alto + 20, 2, MT.zincOsc, x - Math.sign(x - xc) * R.poste_fondo / 2, alto / 2 + 10, zc + s * (R.panel / 2 - 1), rack);
    caja(2, alto + 20, (R.panel - R.hueco) / 2, MT.zincOsc, x, alto / 2 + 10, zc + s * (R.hueco + R.panel) / 4, rack);
  }
  for (const y of [5, alto + 15]) { for (const s of [-1, 1]) caja(R.fondo, 10, 40, MT.chapa, xc, y, zc + s * (R.panel / 2 - 20), rack); for (const x of [XF, XB]) caja(40, 10, R.panel, MT.chapa, x - Math.sign(x - xc) * 20, y, zc, rack); }
  // el switch de 1U
  caja(R.switch.fondo, U - 1, R.hueco - 10, MT.chapa, XF - R.switch.fondo / 2, yU(R.switch_u) + U / 2, zc, rack);
  copias(1, 12, 14, MT.hueco, Array.from({ length: 24 }, (_, k) => [XF + 0.6, yU(R.switch_u) + (k % 2 ? 11 : 27), zc - 170 + Math.floor(k / 2) * 18]), rack);

  // ---------------------------------------------------------------- el servidor: el chasis de 4U cerrado (por dentro es el del simulador 6)
  const servidor = pieza('servidor', { dist: 0 });
  const Y0 = yU(R.servidor_u) + 0.5, X1 = XF, X0 = XF - C.fondo, Z0 = zc - C.ancho / 2, Z1 = zc + C.ancho / 2;
  caja(C.fondo, C.alto, C.ancho, MT.zinc, (X0 + X1) / 2, Y0 + C.alto / 2, zc, servidor);
  for (const s of [-1, 1]) caja(3, C.alto - 2, (R.panel - C.ancho) / 2, MT.chapa, X1 + 1.5, Y0 + C.alto / 2, zc + s * (C.ancho / 2 + (R.panel - C.ancho) / 4), servidor);
  caja(3, C.alto - 20, C.ancho - 20, MT.negro, X1 + 1, Y0 + C.alto / 2, zc, servidor);                          // el frente con sus bahías
  copias(1, C.alto - 30, 28, MT.malla, Array.from({ length: 8 }, (_, k) => [X1 + 3, Y0 + C.alto / 2, Z0 + 90 + k * 34]), servidor);   // las charolas, perforadas
  const luzServidor = new THREE.Mesh(new THREE.BoxGeometry(1, 5, 5), new THREE.MeshBasicMaterial({ color: 0x5ce08a }));
  luzServidor.position.set(X1 + 3.2, Y0 + C.alto - 30, Z1 - 30); servidor.add(luzServidor);
  caja(1, 60, 60, MT.hueco, X0 - 0.4, Y0 + C.alto - 45, Z0 + 60, servidor);                                     // los dos ventiladores de atrás
  caja(1, 60, 60, MT.hueco, X0 - 0.4, Y0 + C.alto - 45, Z0 + 130, servidor);

  // ---------------------------------------------------------------- las dos fuentes hot-swap, atrás, una encima de la otra
  const fuentes = [0, 1].map((i) => {
    const g = pieza(`fuente${i + 1}`, { sale: [-1, 0, 0], dist: 200 });
    const y = Y0 + 4 + F.alto / 2 + i * (F.alto + 2), zF = Z1 - F.ancho / 2 - 6;
    caja(F.largo, F.alto, F.ancho, MT.chapa, X0 + F.largo / 2 - 8, y, zF, g);
    caja(3, F.alto - 6, F.ancho - 6, MT.malla, X0 - 9, y, zF, g);
    caja(4, F.alto * 0.55, 30, MT.negro, X0 - 11, y, zF - F.ancho / 2 + 22, g);                                 // la entrada C14
    caja(10, 6, 12, MT.rojo, X0 - 14, y + F.alto / 2 - 6, zF + F.ancho / 2 - 14, g);                            // la lengüeta
    const luz = new THREE.Mesh(new THREE.BoxGeometry(1, 4, 4), new THREE.MeshBasicMaterial({ color: 0x5ce08a }));
    luz.position.set(X0 - 11.2, y, zF + 6); g.add(luz);
    return { g, luz, inlet: V3(X0 - 13, y, zF - F.ancho / 2 + 22) };
  });

  // ---------------------------------------------------------------- las dos PDU (atrás del rack, una de cada lado): A roja, B azul
  const PD = R.pdu;
  const pdus = ['a', 'b'].map((l, i) => {
    const g = pieza(`pdu_${l}`, { sale: [0, 0, i ? 1 : -1], dist: 120 });
    const z = zc + (i ? 1 : -1) * (R.panel / 2 + PD.ancho / 2 + 4), x = XB - 30, y0 = 30;
    caja(PD.fondo, PD.alto, PD.ancho, i ? MT.azul : MT.rojo, x, y0 + PD.alto / 2, z, g);
    caja(PD.fondo + 2, PD.alto - 40, PD.ancho - 8, MT.negro, x, y0 + PD.alto / 2, z, g);
    const c13 = Array.from({ length: PD.c13 }, (_, k) => [x - PD.fondo / 2 - 1.5, y0 + 60 + k * 32, z]);
    copias(3, 18, 24, MT.negro, c13, g); copias(0.6, 9, 14, MT.hueco, c13.map((p) => [p[0] - 1.6, p[1], p[2]]), g);
    const pantalla = new THREE.Mesh(new THREE.BoxGeometry(1, 14, 24), new THREE.MeshBasicMaterial({ color: 0x4aa3ff }));
    pantalla.position.set(x - PD.fondo / 2 - 1, y0 + PD.alto - 30, z); g.add(pantalla);
    return { g, x, z, y0, c13, pantalla };
  });

  // ================================================================= los cordones: cada forma de enchufarlo tiene los suyos
  // (todos se construyen; la escena solo deja ver los de la instalación elegida)
  const yPiso = 12;
  const alPiso = (p, z) => V3(p.x, yPiso, z ?? p.z);
  const enchufe = (c, dy = 0) => V3(c.x, c.y + dy, c.z + 2);
  const fromPdu = (p, k) => { const o = p.c13[k]; return V3(o[0] - 3, o[1], o[2]); };
  function cordonDe(id, puntos, r = 3.4) { matCable[id] = cobre(0x1b1b1f); cordon(id, puntos, r, matCable[id], { clavija: [16, 12, 26] }); }
  // 220 V: cada fuente a su PDU, y cada PDU a su contacto (A o B)
  fuentes.forEach((f, i) => { const p = pdus[i], e = fromPdu(p, 4 + i); cordonDe(`corriente_${i + 1}`, [f.inlet.clone(), f.inlet.clone().add(V3(-40, 0, 0)), V3(p.x - 60, (f.inlet.y + e.y) / 2, (f.inlet.z + p.z) / 2), V3(e.x - 40, e.y, e.z), e]); });
  pdus.forEach((p, i) => { const c = i ? CB : CA; cordonDe(`entrada_${'ab'[i]}`, [V3(p.x, p.y0 - 2, p.z), V3(p.x, yPiso + 6, p.z), alPiso(V3(p.x - 200, 0, p.z)), alPiso(V3(c.x, 0, ZW + 120)), V3(c.x, yPiso + 30, ZW + 40), enchufe(c, -40), enchufe(c)], 5); });
  // 127 V con dos circuitos: cada fuente directo a su contacto (A o B), por el piso
  fuentes.forEach((f, i) => { const c = i ? CB : CA; cordonDe(`directo_${i + 1}`, [f.inlet.clone(), f.inlet.clone().add(V3(-50, 0, 0)), V3(f.inlet.x - 90, yPiso + 6, f.inlet.z), alPiso(V3(XB - 120, 0, zc + (i ? 60 : -60))), alPiso(V3(c.x + 30 * (i ? 1 : -1), 0, ZW + 160)), V3(c.x, yPiso + 30, ZW + 50), enchufe(c, -40), enchufe(c)], 3.6); });
  // el contacto de pared: las dos fuentes al mismo contacto doble, y lo que ya estaba en el cuarto
  fuentes.forEach((f, i) => cordonDe(`pared_${i + 1}`, [f.inlet.clone(), f.inlet.clone().add(V3(-50, 0, 0)), V3(f.inlet.x - 90, yPiso + 6, f.inlet.z), alPiso(V3(XB - 160, 0, zc - 80 + i * 40)), alPiso(V3(CP.x + 40 - i * 20, 0, ZW + 200 + i * 30)), V3(CP.x + (i ? -12 : 12), yPiso + 30, ZW + 60), enchufe(CP, i ? 26 : -26).add(V3(0, -30, 0)), enchufe(CP, i ? 26 : -26)], 3.6));
  cordonDe('otros_cable', [V3(OT.x + OT.ancho / 2 - 20, OT.alto_mesa + 20, ZW + 40), V3(OT.x + OT.ancho / 2 + 10, OT.alto_mesa - 40, ZW + 40), alPiso(V3((OT.x + CP.x) / 2, 0, ZW + 60)), V3(CP.x - 30, yPiso + 30, ZW + 30), enchufe(CP, 26).add(V3(-18, -24, 4))], 3);

  // ---------------------------------------------------------------- lo que solo sale en «Conéctalo» (cuando se arma mal)
  // el contacto B colgado del circuito A: un cable por la pared de un contacto al otro, en vez de su propio breaker
  {
    const z = ZW + 14, y = yC + CT.alto / 2, m = (matCable.circuito_b_mal = cobre(0xd9dbe0));
    cordon('circuito_b_mal', [V3(CA.x, y, z), V3(CA.x, y + 70, z), V3((CA.x + CB.x) / 2, y + 76, z), V3(CB.x, y + 70, z), V3(CB.x, y, z)], 9, m, { clavija: [26, 26, 30] });
  }
  // la fuente 2 a la PDU A (la misma que la fuente 1)
  { const f = fuentes[1], p = pdus[0], e = fromPdu(p, 6); cordonDe('corriente_2_mal', [f.inlet.clone(), f.inlet.clone().add(V3(-40, 0, 0)), V3(p.x - 70, (f.inlet.y + e.y) / 2, (f.inlet.z + p.z) / 2), V3(e.x - 40, e.y, e.z), e]); }
  // un multicontacto doméstico en el piso, enchufado al contacto de pared, con las dos fuentes en él
  const MC = M.multicontacto;
  const multi = pieza('multicontacto', { sale: [0, 1, 0], dist: 80 });
  const xMc = CP.x + MC.dx, zMc = ZW + MC.dz, yMc = MC.alto / 2;
  caja(MC.largo, MC.alto, MC.ancho, MT.blanco, xMc, yMc, zMc, multi);
  const salidasMc = Array.from({ length: MC.salidas }, (_, k) => V3(xMc - MC.largo / 2 + 40 + k * ((MC.largo - 60) / MC.salidas), MC.alto, zMc));
  copias(14, 1, 18, MT.hueco, salidasMc.map((q) => [q.x, q.y + 0.5, q.z]), multi);
  caja(16, 8, 10, MT.rojo, xMc + MC.largo / 2 - 14, MC.alto + 4, zMc, multi);                                 // su apagador
  cordonDe('multi_cordon', [V3(xMc - MC.largo / 2, yMc, zMc), V3(xMc - MC.largo / 2 - 60, yPiso + 4, zMc), V3(CP.x + 10, yPiso + 20, ZW + 60), enchufe(CP, -26).add(V3(0, -30, 0)), enchufe(CP, -26)], 3.4);
  fuentes.forEach((f, i) => { const q = salidasMc[1 + i * 2]; cordonDe(`multi_${i + 1}`, [f.inlet.clone(), f.inlet.clone().add(V3(-50, 0, 0)), V3(f.inlet.x - 90, yPiso + 6, f.inlet.z), alPiso(V3(XB - 160, 0, zc - 80 + i * 40)), alPiso(V3(q.x + 60, 0, q.z + 120 + i * 30)), q.clone().add(V3(0, 40, 0)), q.clone().add(V3(0, 6, 0))], 3.6); });
  for (const id of ['circuito_b_mal', 'corriente_2_mal', 'multi_cordon', 'multi_1', 'multi_2']) cables[id].grupo.visible = false;
  multi.visible = false;
  // los nombres de lo que solo sale al armar mal (para las etiquetas): los de su cable bueno
  Object.assign(K.TX.cables, { circuito_b_mal: K.TX.cables.circuito_b, corriente_2_mal: K.TX.cables.corriente_2, multi_cordon: K.TX.cables.pared_1, multi_1: K.TX.cables.pared_1, multi_2: K.TX.cables.pared_2 });
  K.TX.piezas.multicontacto = K.TX.cables.pared_1;
  // el contacto A como «conector»: ahí rebotan las clavijas que no entran (una 5-15P o la L6-30P de la otra PDU)
  CONN.contacto_a = { p: V3(CA.x, yC, zC + 8), n: V3(0, 0, 1), ca: V3(1, 0, 0), fa: V3(0, 1, 0), cols: 3, filas: 2, paso: 13 };

  const GRUPOS = {
    pared: ['pared_1', 'pared_2', 'circuito_pared'],
    ab127: ['directo_1', 'directo_2', 'circuito_a', 'circuito_b', 'circuito_pared'],
    ab220: ['corriente_1', 'corriente_2', 'entrada_a', 'entrada_b', 'circuito_a', 'circuito_b', 'circuito_pared'],
  };
  const TODOS = [...new Set(Object.values(GRUPOS).flat())];
  // qué cable lleva la corriente de qué circuito (para su color y sus chispitas)
  const DE = { pared_1: 'pared', pared_2: 'pared', circuito_pared: 'pared', otros_cable: 'pared', directo_1: 'a', directo_2: 'b', corriente_1: 'a', corriente_2: 'b', entrada_a: 'a', entrada_b: 'b', circuito_a: 'a', circuito_b: 'b' };
  const FUENTE_DE = { pared_1: 0, pared_2: 1, directo_1: 0, directo_2: 1, corriente_1: 0, corriente_2: 1 };

  // ---------------------------------------------------------------- las chispitas: la corriente viajando por los cables
  // (una sola llamada de dibujo para todas; corren más rápido con más amperes; con movimiento reducido no se ven)
  const MAXB = 220;
  const bolitas = new THREE.InstancedMesh(new THREE.SphereGeometry(4.5, 6, 4), new THREE.MeshBasicMaterial({ color: 0xffd34d }), MAXB);
  bolitas.count = 0; bolitas.raycast = () => {}; bolitas.frustumCulled = false; raiz.add(bolitas);
  const curvas = {};
  for (const id of [...TODOS, 'otros_cable', 'circuito_b_mal', 'corriente_2_mal', 'multi_cordon', 'multi_1', 'multi_2']) { const g = cables[id].grupo; const tubo = g.children.find((m) => m.geometry && m.geometry.parameters && m.geometry.parameters.path); if (tubo) curvas[id] = { c: tubo.geometry.parameters.path, largo: tubo.geometry.parameters.path.getLength() }; }

  // ================================================================= lo que pasa: el estado eléctrico que manda enchufar.js
  let estado = null, instalacion = 'pared', armando = false, encArmado = null, pasoAct = null;
  let flujo = [];                    // los cables que llevan corriente ahora: [{ id, amp }] (para las chispitas)
  const verde = 0x2e9e4f, ambar = 0xe0a020, rojo = 0xd8342c, apagado = 0x5a5f69;
  const colorPct = (pct) => (pct > 100 ? rojo : pct > 80 ? ambar : verde);
  const BASE = Object.fromEntries(Object.entries(matCable).map(([id, m]) => [id, m.color.getHex()]));
  const m4 = new THREE.Matrix4();
  // los breakers: arriba = encendido, al centro = se botó (con su banderita), abajo = apagado a mano
  const palanca = (b, st) => { b.palanca.rotation.x = st === 'on' ? -0.45 : st === 'botado' ? 0 : 0.45; b.bandera.visible = st === 'botado'; };
  const lugar = { pared: enchufe(CP, 70), a: enchufe(CA, 70), b: enchufe(CB, 150) };
  const claseDe = (c) => (c.vivo ? (c.pct > 100 ? 'is-rojo' : c.pct > 80 ? 'is-ambar' : 'is-verde') : 'is-gris');
  function aplicarElectrico(e) {
    estado = e; instalacion = e.instalacion;
    if (armando) return;          // al armar manda «Conéctalo»; el banco se vuelve a pintar al salir
    const vis = new Set([...GRUPOS[instalacion], 'otros_cable']);
    for (const id of TODOS) cables[id].grupo.visible = vis.has(id);
    const ab = instalacion !== 'pared', v220 = instalacion === 'ab220';
    for (const id of ['contacto_a', 'contacto_b']) piezas[id].visible = ab;
    for (const g of caras.c220) g.visible = v220;
    for (const g of caras.c127) g.visible = !v220;
    for (const id of ['pdu_a', 'pdu_b']) piezas[id].visible = v220;
    BR.a1.g.visible = ab && !v220; BR.b1.g.visible = ab && !v220; BR.a2.g.visible = v220; BR.b2.g.visible = v220;
    // los colores: cada circuito según su carga contra su breaker; sin corriente, gris
    const circ = Object.fromEntries(e.r.circuitos.map((c) => [c.id, c]));
    flujo = [];
    for (const id of [...TODOS, 'otros_cable']) {
      const c = circ[DE[id]], m = matCable[id];
      // con A y B, el contacto de pared sigue con lo que ya estaba (poca carga)
      if (instalacion !== 'pared' && (id === 'circuito_pared' || id === 'otros_cable')) { m.color.setHex(verde); continue; }
      if (!c || !c.vivo) { m.color.setHex(apagado); continue; }
      const fi = FUENTE_DE[id];
      if (fi !== undefined && !e.r.fuentes[fi].w) { m.color.setHex(apagado); continue; }
      m.color.setHex(colorPct(c.pct));
      if (vis.has(id) && c.amp) flujo.push({ id, amp: c.amp });
    }
    // (con un apagón de la red, «sinRed», los breakers siguen arriba aunque no haya luz: lo usa «El cuarto»)
    const st = (id) => (e.sinRed || (circ[id] && circ[id].vivo) ? 'on' : e.botados[id] ? 'botado' : 'off');
    palanca(BR.pared, instalacion === 'pared' ? st('pared') : 'on');
    for (const [k, id] of [['a1', 'a'], ['b1', 'b'], ['a2', 'a'], ['b2', 'b']]) palanca(BR[k], st(id));
    // las luces: cada fuente verde si da corriente, ámbar si tiene luz pero el servidor se apagó, apagada sin luz
    e.r.fuentes.forEach((f, i) => fuentes[i].luz.material.color.setHex(f.w ? verde : f.luz ? ambar : 0x222428));
    luzServidor.material.color.setHex(e.r.prendido ? 0x5ce08a : 0x222428);
    pdus.forEach((p, i) => p.pantalla.material.color.setHex(circ['ab'[i]] && circ['ab'[i]].vivo ? 0x4aa3ff : 0x222428));
    // las etiquetas vivas: los amperes de cada circuito, en su contacto
    vivasDe && vivasDe(e.r.circuitos.map((c) => ({ p: lugar[c.id], texto: e.etiquetas[c.id], clase: claseDe(c) })));
    marcar && marcar();
  }

  // ---------------------------------------------------------------- «Conéctalo»: lo mismo, con lo que armaste
  // enc = lo que manda armado.js en cada fase del encendido ({ circuitos, fuentes, prendido, botado, caido }), o null
  // (sin luz todavía: los cables de su color de siempre, los breakers abajo y sin etiquetas)
  const DE_ARM = { ...DE, circuito_b_mal: 'b', corriente_2_mal: 'a', multi_cordon: 'pared', multi_1: 'pared', multi_2: 'pared' };
  const FUENTE_ARM = { ...FUENTE_DE, corriente_2_mal: 1, multi_1: 0, multi_2: 1 };
  const VARIOS = [...TODOS, 'otros_cable', 'circuito_b_mal', 'corriente_2_mal', 'multi_cordon', 'multi_1', 'multi_2'];
  function pintarArmado() {
    const e = encArmado;
    flujo = [];
    const fmt1 = (x) => x.toLocaleString('en-US', { minimumFractionDigits: 1, maximumFractionDigits: 1 });
    if (!e) {
      for (const id of VARIOS) matCable[id].color.setHex(BASE[id]);
      palanca(BR.pared, 'on');
      for (const k of ['a1', 'b1', 'a2', 'b2']) palanca(BR[k], 'off');
      fuentes.forEach((f) => f.luz.material.color.setHex(0x222428));
      luzServidor.material.color.setHex(0x222428);
      pdus.forEach((p) => p.pantalla.material.color.setHex(0x222428));
      vivasDe && vivasDe([]);
      marcar && marcar();
      return;
    }
    const C = e.circuitos;
    // con el contacto B colgado del circuito A no hay circuito B: lo de B va por A
    const de = (id) => { const k = DE_ARM[id]; return C[k] ? k : k === 'b' && C.a ? 'a' : k; };
    for (const id of VARIOS) {
      const k = de(id), c = C[k], m = matCable[id];
      if (k === 'pared' && e.camino !== 'pared') { m.color.setHex(verde); continue; }   // lo que ya estaba, en su contacto
      if (!c || !c.vivo) { m.color.setHex(apagado); continue; }
      const fi = FUENTE_ARM[id];
      if (fi !== undefined && !e.fuentes[fi].w) { m.color.setHex(apagado); continue; }
      m.color.setHex(colorPct(c.pct));
      if (cables[id].grupo.visible && c.amp && e.prendido) flujo.push({ id, amp: c.amp });
    }
    palanca(BR.pared, e.camino === 'pared' ? (C.pared && C.pared.vivo ? 'on' : e.botado === 'pared' ? 'botado' : 'off') : 'on');
    const st = (id) => (C[id] && C[id].vivo ? 'on' : e.botado === id ? 'botado' : 'off');
    for (const [k, id] of [['a1', 'a'], ['b1', 'b'], ['a2', 'a'], ['b2', 'b']]) palanca(BR[k], st(id));
    e.fuentes.forEach((f, i) => fuentes[i].luz.material.color.setHex(f.w ? verde : f.luz ? ambar : 0x222428));
    luzServidor.material.color.setHex(e.prendido ? 0x5ce08a : 0x222428);
    pdus.forEach((p, i) => { const k = de(i ? 'entrada_b' : 'entrada_a'); p.pantalla.material.color.setHex(C[k] && C[k].vivo ? 0x4aa3ff : 0x222428); });
    vivasDe && vivasDe(Object.entries(C).map(([id, c]) => ({ p: lugar[id], texto: c.vivo ? `${fmt1(c.amp)} A · ${Math.round(c.pct)} %` : '0 A', clase: claseDe(c) })));
    marcar && marcar();
  }

  let fase = 0, antes = 0, vivasDe = null, marcar = null;
  function moverBolitas(ahora) {
    const dt = antes ? Math.min(0.1, (ahora - antes) / 1000) : 0; antes = ahora;
    fase += dt;
    let n = 0;
    for (const { id, amp } of flujo) {
      const cu = curvas[id];
      if (!cu) continue;
      const paso = 160, vel = 60 + amp * 22;          // mm entre chispitas y mm por segundo (dibujo, no física)
      const k = Math.floor(cu.largo / paso);
      for (let j = 0; j < k && n < MAXB; j++) {
        const u = (((j * paso + fase * vel) % cu.largo) + cu.largo) % cu.largo / cu.largo;
        const p = cu.c.getPointAt(1 - u);
        m4.makeTranslation(p.x, p.y, p.z); bolitas.setMatrixAt(n++, m4);
      }
    }
    bolitas.count = n; bolitas.instanceMatrix.needsUpdate = true;
  }

  // ---------------------------------------------------------------- «Conéctalo»: lo propio de esta escena para armar
  // Lo que se pone son los breakers, los contactos y las PDU; los cables (circuitos y cordones) se conectan. El tablero,
  // la pared, el rack con el servidor y lo que ya estaba en el cuarto se ven siempre. Los pasos: enchufalo.json («armado»).
  const OBJ = { breaker_a: gBr.a, contacto_a: CA.g, breaker_b: gBr.b, contacto_b: CB.g, pdu_a: pdus[0].g, pdu_b: pdus[1].g };
  const armado = {
    obj: OBJ,
    siempre: [],
    gira: {},
    // cada cable se marca en la punta a la que llega (el contacto, la PDU)
    puntaFinal: [...VARIOS],
    dirFrente: V3(0.3, 0.35, 1),
    // lo de atrás del rack se mira de lado; los cables que van del rack a la pared, desde el cuarto
    dirDe: (id) => ({ pdu_a: V3(-1, 0.45, 0.25), pdu_b: V3(-1, 0.45, 0.6), corriente_1: V3(-0.7, 0.5, 1), corriente_2: V3(-1, 0.4, 0.6), entrada_a: V3(-0.4, 0.6, 1), entrada_b: V3(-0.4, 0.6, 1), directo_1: V3(-0.4, 0.6, 1), directo_2: V3(-0.4, 0.6, 1), pared_1: V3(-0.2, 0.6, 1), pared_2: V3(-0.2, 0.6, 1) })[id] || null,
    visibles: (v, P) => {
      armando = true; pasoAct = v.actual && v.actual.id;
      const h = v.hecho, c127 = h.breaker_a === '127';
      BR.a1.g.visible = c127; BR.a2.g.visible = !c127; BR.b1.g.visible = c127; BR.b2.g.visible = !c127;
      if (h.breaker_a === 'pared') gBr.a.visible = false;
      if (P.breaker_b === 'mismo') gBr.b.visible = false;
      for (const g of caras.c220) g.visible = !c127;
      for (const g of caras.c127) g.visible = c127;
      // lo que ya estaba en el cuarto: su circuito y su cable
      cables.circuito_pared.grupo.visible = true; cables.otros_cable.grupo.visible = true;
      // los cables de lo que se armó mal se ven en lugar de los buenos
      const cambia = (bueno, malo, si) => { const ve = cables[bueno].grupo.visible; cables[malo].grupo.visible = ve && si; if (ve && si) cables[bueno].grupo.visible = false; };
      cambia('circuito_b', 'circuito_b_mal', h.breaker_b === 'mismo');
      cambia('corriente_2', 'corriente_2_mal', h.corriente_2 === 'a');
      const conMulti = cables.pared_1.grupo.visible && h.pared_1 === 'multi';
      multi.visible = conMulti; cables.multi_cordon.grupo.visible = conMulti;
      cambia('pared_1', 'multi_1', conMulti); cambia('pared_2', 'multi_2', conMulti);
      // con el multicontacto, la fuente 2 también va a él (ahí se marca)
      if (conMulti) { const q = salidasMc[3]; CONN.pared_2 = { p: q.clone().add(V3(0, 4, 0)), n: V3(0, 1, 0), ca: V3(1, 0, 0), fa: V3(0, 0, 1), cols: 2, filas: 1, paso: 10 }; } else delete CONN.pared_2;
      pintarArmado();
    },
    // la fuente 1: también se mira el contacto A (ahí rebota la clavija 5-15P que no entra)
    // (y lo de alrededor, para no perder de vista dónde está: el tablero entero, los tres contactos, el rack)
    verTambien: () => {
      const b = new THREE.Box3(), con = (...os) => { for (const o of os) b.expandByObject(o); return b; };
      if (pasoAct === 'breaker_a' || pasoAct === 'breaker_b') return con(tab);
      if (pasoAct === 'contacto_a' || pasoAct === 'contacto_b') return con(CP.g, CA.g, CB.g);
      if (pasoAct === 'pdu_a' || pasoAct === 'pdu_b') return con(piezas.rack);
      if (pasoAct === 'corriente_1' || pasoAct === 'entrada_a') return con(CA.g);
      return null;
    },
    alEncender: (enc) => { encArmado = enc && enc.giran && enc.giran.luz ? enc.giran : null; if (armando) pintarArmado(); },
    soltar: () => {
      armando = false; encArmado = null; pasoAct = null; delete CONN.pared_2;
      multi.visible = false;
      for (const id of ['circuito_b_mal', 'corriente_2_mal', 'multi_cordon', 'multi_1', 'multi_2']) cables[id].grupo.visible = false;
      for (const id of VARIOS) matCable[id].color.setHex(BASE[id]);
      if (estado) aplicarElectrico(estado); else { flujo = []; vivasDe && vivasDe([]); }
    },
    estado: () => ({
      multi: multi.visible, mal: { circuito_b: cables.circuito_b_mal.grupo.visible, corriente_2: cables.corriente_2_mal.grupo.visible },
      breakers: { a1: BR.a1.g.visible && gBr.a.visible, a2: BR.a2.g.visible && gBr.a.visible, b1: BR.b1.g.visible && gBr.b.visible, b2: BR.b2.g.visible && gBr.b.visible },
      palancas: Object.fromEntries(Object.entries(BR).map(([k, b]) => [k, { rot: +b.palanca.rotation.x.toFixed(2), botado: b.bandera.visible }])),
      colores: Object.fromEntries(VARIOS.map((id) => [id, '#' + matCable[id].color.getHexString()])),
      fuentes: fuentes.map((f) => '#' + f.luz.material.color.getHexString()), bolitas: bolitas.count, flujo: flujo.length,
    }),
  };

  // ---------------------------------------------------------------- las vistas (en mm)
  const top = alto + 40;
  return {
    vistas: {
      cuarto: { caja: [V3(S.x0 + 200, 0, ZW), V3(XF + 40, yT + T.alto / 2 + 80, zc + R.panel / 2 + 80)], dir: V3(0.15, 0.32, 1) },
      tablero: { caja: [V3(xT - T.ancho / 2 - 20, yT - T.alto / 2, ZW), V3(xT + T.ancho / 2 + 20, yT + T.alto / 2 + 90, ZW + T.fondo + 40)], dir: V3(0.25, 0.1, 1) },
      contactos: { caja: [V3(CP.x - 160, 0, ZW), V3(CB.x + 120, yC + 160, ZW + 300)], dir: V3(0.1, 0.35, 1) },
      rack: { caja: [V3(XB - 60, 0, zc - R.panel / 2 - 90), V3(XF + 10, top, zc + R.panel / 2 + 90)], dir: V3(-1, 0.45, 0.7) },
      fuentes: { caja: [V3(X0 - 60, Y0 - 20, Z1 - F.ancho - 40), V3(X0 + 60, Y0 + 2 * F.alto + 40, Z1 + 20)], dir: V3(-1, 0.35, 0.6) },
    },
    vistaInicial: 'cuarto',
    vistaEncender: 'cuarto',
    armado,
    // lo que necesita una escena que se monta sobre ésta («El cuarto», site/cuarto.js): dónde quedó cada cosa (en mm)
    interno: { ZW, XF, XB, xc, zc, Y0, X0, X1, Z0, Z1, alto, yU, CA, CB, CP, pdus, fuentes, luzServidor, matCable, xT, yT },
    caja: ['pared'],
    encuadre: ['tablero', 'contacto_pared', 'rack', 'servidor', 'fuente1', 'fuente2', 'otros'],
    dirDespiece: V3(0.2, 0.4, 1),
    alGirar: moverBolitas,
    api: ({ marcarSucio, vivas }) => {
      marcar = marcarSucio; vivasDe = vivas;
      return {
        electrico: (e) => aplicarElectrico(e),
        get instalacion() { return instalacion; },
        estadoEscena: () => ({
          visibles: Object.fromEntries([...TODOS, 'otros_cable'].map((id) => [id, cables[id].grupo.visible])),
          colores: Object.fromEntries([...TODOS, 'otros_cable'].map((id) => [id, '#' + matCable[id].color.getHexString()])),
          palancas: Object.fromEntries(Object.entries(BR).map(([k, b]) => [k, { vis: b.g.visible, rot: +b.palanca.rotation.x.toFixed(2), botado: b.bandera.visible }])),
          fuentes: fuentes.map((f) => '#' + f.luz.material.color.getHexString()), bolitas: bolitas.count,
        }),
      };
    },
  };
}
