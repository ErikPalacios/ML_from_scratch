// La escena 3D de «La caja de memoria unificada»: sobre la mesa, las cajas chicas que traen mucha memoria compartida
// entre el procesador y la GPU (Mac mini, Mac Studio con M5 Max o M5 Ultra, DGX Spark), con su monitor y su teclado.
// El motor (luz, materiales, despiece, elegir, vistas, mouse) vive en motor3d.js; aquí solo se construyen las piezas.
// No inventa medidas: el tamaño de cada caja sale de content/equipos/memoria-unificada.json (de las fichas de Apple y de
// NVIDIA); dónde va cada una sobre la mesa, la mesa, el monitor y el teclado son de utilería.
// Coordenadas: x a lo ancho de la mesa, y hacia arriba (la mesa en 0) y z hacia ti.
// Lo que se mueve (lo pinta site/caja.js con lo que dice motor/caja.mjs, sin hacer cuentas): encima de la caja elegida,
// una columna de vidrio del tamaño de su memoria, llena de abajo hacia arriba con lo que la GPU no puede usar, los pesos
// y el KV cache (si se pasa, la parte de más sale roja); y en su frente, la barra de lo que lleva leído del prompt.
import { crearEquipo3D } from './motor3d.js';

export function crear(contenedor, D, opciones) { return crearEquipo3D(contenedor, D, opciones, construir); }

function construir(K) {
  const { THREE, V3, MT, std, M, caja, cil, copias, pieza } = K;
  const ME = M.mesa, MN = M.monitor, CO = M.columna;
  const madera = std(0xb08a62, 0.8, 0.0), maderaOsc = std(0x8a6a4a, 0.85, 0.0);
  const aluMac = std(0xc9ccd1, 0.35, 0.6), dorado = std(0xb59a6a, 0.4, 0.6);

  const mesa = pieza('mesa', { dist: 0 });
  caja(ME.ancho, ME.grosor, ME.fondo, madera, 0, -ME.grosor / 2, 0, mesa);
  caja(ME.ancho, 4, 3, maderaOsc, 0, -ME.grosor / 2, ME.fondo / 2 + 1.5, mesa);

  // ================================================================= las cajas
  const cajas = {};
  for (const [id, c] of Object.entries(M.cajas)) {
    const p = pieza(id, { sale: [0, 1, 0], dist: 60 });
    const esMac = id !== 'spark';
    if (esMac) {
      // aluminio con las esquinas redondeadas (aquí, un canto), la manzana sin logo y una luz al frente
      caja(c.ancho, c.alto - 4, c.fondo, aluMac, c.x, (c.alto - 4) / 2 + 4, c.z, p);
      caja(c.ancho - 20, 4, c.fondo - 20, MT.plastico, c.x, 2, c.z, p);
      copias(3, 3, 1, MT.led, [[c.x + c.ancho / 2 - 18, c.alto * 0.3, c.z + c.fondo / 2 + 0.6]], p);
      // la Mac Studio saca el aire por una rejilla atrás, abajo de los puertos
      if (id === 'studio') caja(c.ancho - 36, c.alto * 0.3, 1, MT.rejillaPlata, c.x, c.alto * 0.3, c.z - c.fondo / 2 - 0.4, p);
    } else {
      // la DGX Spark: dorada, con su frente de espuma metálica
      caja(c.ancho, c.alto, c.fondo, dorado, c.x, c.alto / 2, c.z, p);
      for (const s of [1, -1]) caja(c.ancho - 6, c.alto - 6, 2, MT.espumaOro, c.x, c.alto / 2, c.z + s * (c.fondo / 2 + 0.4), p);
    }
    cajas[id] = { p, c };
  }

  // el monitor y el teclado (de utilería), conectados a la caja que eliges
  const monitor = pieza('monitor', { sale: [0, 0, -1], dist: 120 });
  const pM = V3(MN.x, MN.pie_alto + MN.alto / 2, MN.z);
  caja(MN.ancho, MN.alto, MN.grosor, MT.negro, pM.x, pM.y, pM.z, monitor);
  const pantalla = caja(MN.ancho - 16, MN.alto - 20, 1, std(0x1b2a44, 0.3, 0.05), pM.x, pM.y + 4, pM.z + MN.grosor / 2 + 0.2, monitor);
  pantalla.userData.solo = true;
  caja(40, MN.pie_alto, 24, MT.plastico, pM.x, MN.pie_alto / 2, pM.z - 10, monitor);
  caja(MN.base_ancho, 6, MN.base_fondo, MT.plastico, pM.x, 3, pM.z - 10, monitor);
  const teclado = pieza('teclado', { sale: [0, 0, 1], dist: 80 });
  {
    const TC = M.teclado;
    caja(TC.ancho, TC.alto, TC.fondo, MT.blanco, TC.x, TC.alto / 2, TC.z, teclado);
    const teclas = [];
    for (let f = 0; f < 5; f++) for (let c = 0; c < 14; c++) teclas.push([TC.x - TC.ancho / 2 + 12 + c * ((TC.ancho - 24) / 13), TC.alto + 1, TC.z - TC.fondo / 2 + 14 + f * ((TC.fondo - 24) / 4)]);
    copias(15, 3, 15, MT.plasticoGris, teclas, teclado);
  }

  // ================================================================= la columna de memoria y la barra de lectura
  // (no se juntan con el resto: cambian de tamaño y de lugar)
  const capa = new THREE.Group(); capa.userData.solo = true; K.raiz.add(capa);
  const basic = (color, op = 1) => new THREE.MeshBasicMaterial({ color, transparent: op < 1, opacity: op, depthWrite: op >= 1 });
  const caja1 = (mat) => { const m = new THREE.Mesh(new THREE.BoxGeometry(1, 1, 1), mat); m.userData.solo = true; capa.add(m); return m; };
  const vidrio = caja1(basic(0x9fb4c8, 0.18));
  const partes = { reservado: caja1(basic(0x8a8f98)), pesos: caja1(basic(0x4a6cf0)), kv: caja1(basic(0xe8743b)), pasa: caja1(basic(0xd8342c)) };
  const barraFondo = caja1(basic(0x2a2d33)), barra = caja1(basic(0xf0a020));
  let estado = null, vivasDe = null, marcar = null;
  const poner = (m, w, h, d, x, y, z) => { m.visible = h > 0.05; m.scale.set(w, Math.max(h, 0.01), d); m.position.set(x, y + h / 2, z); };

  function pintar() {
    for (const { p } of Object.values(cajas)) p.visible = true;
    if (!estado) { capa.visible = false; return; }
    capa.visible = true;
    const { c } = cajas[estado.caja];
    const y0 = c.alto + CO.separa, mmPorGb = CO.alto_max / estado.escala_gb;
    const H = (gb) => gb * mmPorGb, w = CO.ancho, d = CO.fondo, x = c.x, z = c.z;
    poner(vidrio, w + 6, H(estado.total), d + 6, x, y0 - 3, z);
    let y = y0;
    for (const k of ['reservado', 'pesos', 'kv']) {
      const gb = Math.min(estado[k], Math.max(0, estado.total - (y - y0) / mmPorGb));
      poner(partes[k], w, H(gb), d, x, y, z); y += H(gb);
    }
    const sobra = Math.max(0, estado.reservado + estado.pesos + estado.kv - estado.total);
    poner(partes.pasa, w + 2, H(sobra), d + 2, x, y0 + H(estado.total), z);
    // la barra de lectura, al frente de la caja
    const bw = c.ancho - 20, yb = c.alto * 0.62, zb = c.z + c.fondo / 2 + 2;
    poner(barraFondo, bw, 6, 1, x, yb, zb);
    const k = Math.max(0, Math.min(1, estado.leido || 0));
    barra.visible = k > 0; barra.scale.set(Math.max(0.01, bw * k), 6, 1.4); barra.position.set(x - bw / 2 + (bw * k) / 2, yb + 3, zb + 0.4);
    if (vivasDe) vivasDe([
      { p: V3(x, y0 + H(Math.max(estado.total, estado.reservado + estado.pesos + estado.kv)) + 16, z), texto: estado.textos.columna, clase: sobra > 0 ? 'is-rojo' : 'is-verde' },
      ...(estado.textos.leer ? [{ p: V3(x, yb - 16, zb), texto: estado.textos.leer, clase: estado.leido < 1 ? 'is-ambar' : 'is-verde' }] : []),
    ]);
  }

  const xs = Object.values(M.cajas).map((c) => c.x), ancho = Math.max(...Object.values(M.cajas).map((c) => c.ancho));
  return {
    vistas: {
      mesa: { caja: [V3(Math.min(...xs) - ancho, 0, MN.z - 30), V3(Math.max(...xs) + ancho, CO.alto_max + 140, M.teclado.z + M.teclado.fondo / 2)], dir: V3(0.15, 0.45, 1) },
      cajas: { caja: [V3(Math.min(...xs) - ancho / 2 - 20, 0, -120), V3(Math.max(...xs) + ancho / 2 + 20, 120, 140)], dir: V3(0.2, 0.55, 1) },
      columna: { caja: [V3(Math.min(...xs) - ancho, 0, -120), V3(Math.max(...xs) + ancho, CO.alto_max + 160, 140)], dir: V3(0.05, 0.25, 1) },
    },
    vistaInicial: 'mesa',
    caja: ['mesa'],
    encuadre: Object.keys(M.cajas),
    dirDespiece: V3(0.3, 0.6, 1),
    api: ({ marcarSucio, vivas }) => {
      marcar = marcarSucio; vivasDe = vivas;
      return {
        // lo que pinta site/caja.js: { caja, total, reservado, pesos, kv, escala_gb, leido, textos }
        caja: (e) => { estado = e; pintar(); if (!e && vivasDe) vivasDe([]); marcar(); },
        get estadoCaja() { return estado ? { ...estado, columna: partes.pesos.scale.y, pasa: partes.pasa.visible } : null; },
      };
    },
  };
}
