// La escena 3D de «El servidor del despacho» (simulador 6): el mismo servidor de rack del simulador 4 (rack.js, sobre
// motor3d.js), con las GPUs de cada opción de la ficha del despacho. Lo único propio:
//   - las tarjetas: las dos del rack (ranuras 1 y 5) y dos copias en las ranuras 3 y 7, para tener de 1 a 4; las L40S y
//     las Server Edition son pasivas y miden lo mismo que las del rack (dos ranuras, 4.4 × 10.5 pulgadas), así que se les
//     quita la turbina; con 2 van en las ranuras 1 y 5 (con aire entre ellas), con 3 en la 1, 3 y 5, con 4 en todas;
//   - un brillo por GPU según lo que hace (verde escribe, naranja lee un prompt, rojo caída, gris no arranca) y una
//     etiqueta viva encima (cuántas escriben, la fila y el KV cache en uso), que pone el panel (site/servir.js);
//   - la vista «Las GPUs», desde arriba.
// No calcula nada: solo pinta lo que le pasa el panel con escena.servir().
import { crearEquipo3D } from './motor3d.js';
import { construir as construirRack } from './rack.js';

export function crear(contenedor, D, opciones) { return crearEquipo3D(contenedor, D, opciones, construir); }

const COLOR = { escribe: 0x2fb36d, lee: 0xec6a3f, caida: 0xd93a3a, no: 0x8a8f98 };

function construir(K) {
  const { THREE, V3, piezas, M, raiz } = K;
  const cfg = construirRack(K);
  const PASO = M.madre.pcie.paso;
  // las copias: la de la ranura 1 baja a la 3 y la de la 5 a la 7 (dos ranuras: cada tarjeta ocupa dos)
  const g1 = piezas.gpu1, g2 = piezas.gpu2;
  const copia = (o) => {
    const c = o.clone(true);
    c.userData = { pieza: o.userData.pieza, sale: o.userData.sale.clone() };
    c.position.y -= 2 * PASO;
    o.parent.add(c);
    return c;
  };
  const g3 = copia(g1), g4 = copia(g2);
  const todas = [g1, g2, g3, g4];
  // pasivas: sin turbina (el aire lo mueven los ventiladores del chasis)
  for (const g of todas) {
    const turbinas = [];
    g.traverse((o) => { if (o.userData.rotor && o.parent && o.parent !== g) turbinas.push(o.parent); });
    for (const t of turbinas) t.parent.remove(t);
  }
  // el brillo de cada tarjeta: una caja transparente sobre su carcasa (la caja más grande de la tarjeta)
  const brillos = todas.map((g) => {
    let mayor = null, vol = 0;
    for (const o of g.children) {
      if (!o.isMesh || !o.geometry.parameters) continue;
      const { width = 0, height = 0, depth = 0 } = o.geometry.parameters, v = width * height * depth;
      if (v > vol) { vol = v; mayor = o; }
    }
    const mat = new THREE.MeshBasicMaterial({ color: COLOR.escribe, transparent: true, opacity: 0.38, depthWrite: false });
    const b = new THREE.Mesh(mayor.geometry.clone(), mat);
    b.position.copy(mayor.position); b.scale.set(1.03, 1.1, 1.06); b.userData.solo = true; b.visible = false;
    g.add(b);
    return b;
  });
  // en qué ranuras van según cuántas son
  const ORDEN = { 0: [], 1: [g1], 2: [g1, g2], 3: [g1, g3, g2], 4: [g1, g3, g2, g4] };
  // la vista desde arriba: la caja de las cuatro tarjetas (en mm)
  raiz.updateMatrixWorld(true);
  const caja = new THREE.Box3();
  for (const g of todas) caja.expandByObject(g);
  caja.min.divideScalar(raiz.scale.x); caja.max.divideScalar(raiz.scale.x);
  const centroDe = (g) => { const b = new THREE.Box3().setFromObject(g); return V3((b.min.x + b.max.x) / 2, b.max.y, (b.min.z + b.max.z) / 2).divideScalar(raiz.scale.x); };
  const vistas = { gpus: { caja: [caja.min.clone().add(V3(-40, -10, -40)), caja.max.clone().add(V3(40, 30, 40))], dir: V3(-0.35, 1.25, 0.45) }, ...cfg.vistas };
  const apiRack = cfg.api;
  return {
    ...cfg,
    vistas,
    vistaInicial: 'gpus',
    // (lo del rack, con sus getters, más servir)
    api: (ctx) => Object.defineProperties(apiRack(ctx), {
      servir: { enumerable: true, value: servirCon(ctx) },
      // para las pruebas: qué tarjetas se ven y de qué color brilla cada una
      estadoServir: { enumerable: true, value: () => ({ visibles: todas.map((g) => g.visible), brillos: brillos.map((b) => (b.visible ? '#' + b.material.color.getHexString() : null)) }) },
    }),
  };
  function servirCon(ctx) {
    // el estado de cada GPU: [{ estado: escribe | lee | quieta | caida | no, etiqueta }]
    return ({ copias, gpus }) => {
        const usadas = ORDEN[copias] ?? ORDEN[4];
        for (const g of todas) g.visible = usadas.includes(g);
        todas.forEach((g, i) => { brillos[i].visible = false; });
        raiz.updateMatrixWorld(true);
        const lista = usadas.map((g, i) => {
          const s = gpus[i] || { estado: 'quieta', etiqueta: '' }, b = brillos[todas.indexOf(g)];
          if (COLOR[s.estado]) { b.material.color.setHex(COLOR[s.estado]); b.visible = true; }
          return { p: centroDe(g).add(V3(0, 18, 0)), texto: `GPU ${i + 1} · ${s.etiqueta}`, clase: { caida: 'is-rojo', no: 'is-gris', lee: 'is-ambar', quieta: 'is-gris' }[s.estado] || '' };
        });
        ctx.vivas(lista);
        ctx.marcarSucio();
    };
  }
}
