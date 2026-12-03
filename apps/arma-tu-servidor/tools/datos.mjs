// Lee del disco lo que el motor necesita (las calculadoras de IA Privada, gpus.json, la ficha del despacho, los textos
// y los simuladores). Lo usan el build y las pruebas; el navegador recibe lo mismo ya empaquetado en la página.
import { readFileSync, readdirSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

export const ROOT = join(dirname(fileURLToPath(import.meta.url)), '..');
export const leer = (...p) => readFileSync(join(ROOT, ...p), 'utf8');
export const json = (...p) => JSON.parse(leer(...p));

export function cargar() {
  const datos = {
    calculadoras: { sizing: json('content', 'datos', 'calculadoras', 'sizing.json'), velocidad: json('content', 'datos', 'calculadoras', 'velocidad.json') },
    gpus: json('content', 'datos', 'gpus.json'),
  };
  const despacho = Object.fromEntries(json('content', 'datos', 'despacho.json').hechos.map((h) => [h.id, h]));
  const simuladores = readdirSync(join(ROOT, 'content', 'simuladores')).filter((f) => f.endsWith('.json')).map((f) => json('content', 'simuladores', f)).sort((a, b) => a.num - b.num);
  // los equipos en 3D a detalle (la torre…): piezas, medidas, conexiones y la fuente de cada cifra
  const equipos = Object.fromEntries(readdirSync(join(ROOT, 'content', 'equipos')).filter((f) => f.endsWith('.json')).map((f) => [f.replace(/\.json$/, ''), json('content', 'equipos', f)]));
  return { datos, despacho, simuladores, equipos, galeria: json('content', 'galeria.json'), textos: { es: json('content', 'textos', 'es.json') }, glosario: json('content', 'datos', 'glosario.json').terminos, esperados: json('content', 'banco', 'esperados.json') };
}

// El primer número de un hecho de la ficha («≈ 6,000» → 6000, «≤ 2» → 2, «3 réplicas…» → 3).
export function numeroDe(hecho) {
  const m = String(hecho.valor).replace(/(\d),(?=\d{3})/g, '$1').match(/-?\d+(?:\.\d+)?/);
  if (!m) throw new Error(`el hecho «${hecho.id}» no tiene número: «${hecho.valor}»`);
  return Number(m[0]);
}

// «Córrele un modelo» (la Jetson): la sección «correr» de content/equipos/jetson.json solo nombra hechos; esto la
// convierte en los números que usa motor/jetson.mjs (lo usan el build y las pruebas). Falla si un hecho no existe.
export function datosCorrer(eq) {
  const H = Object.fromEntries(eq.hechos.map((h) => [h.id, h]));
  const C = eq.correr;
  const n = (id, donde) => { if (!H[id]) throw new Error(`correr.${donde} usa el hecho «${id}», que no existe`); return numeroDe(H[id]); };
  // lo que usa el sistema (y el firmware) sin escritorio: la memoria de la Orin Nano menos la que Linux dice disponible
  // (KiB) en una medición de JetPack 7.2; se supone igual en las demás (el mismo JetPack)
  const sistema = n(C.sistema.memoria, 'sistema') - (n(C.sistema.disponible_kib, 'sistema') * 1024) / 1e9;
  return {
    jetsons: Object.fromEntries(C.jetsons.map((j) => [j.id, { memoria_gb: n(j.memoria, 'jetsons'), bw_gbs: n(j.bw, 'jetsons'), red_gbs: n(j.red, 'jetsons') / 8, sistema_gb: sistema, escritorio_gb: n(C.escritorio, 'escritorio') / 1000, hechos: j.ficha }])),
    // parámetros en miles de millones; «tabla» = la tabla de entrada (vocabulario × números por token), que no se lee
    // completa en cada paso si el modelo no la comparte con la de salida («atada»); la cabeza: su head_dim o
    // hidden_size ÷ num_attention_heads cuando el config.json no lo trae
    modelos: Object.fromEntries(C.modelos.map((m) => [m.id, { params: n(m.params, 'modelos') / 1e9, capas: n(m.capas, 'modelos'), kv: n(m.kv, 'modelos'), cabeza: m.cabeza ? n(m.cabeza, 'modelos') : n(m.hidden, 'modelos') / n(m.cabezas, 'modelos'),
      tabla: /^s[ií]/i.test(String(H[m.atada]?.valor ?? 'sí')) ? 0 : (n(m.vocab, 'modelos') * n(m.hidden, 'modelos')) / 1e9, apilar: !!m.apilar, jetson: m.jetson !== false }])),
    formatos: Object.fromEntries(C.formatos.map((f) => [f.id, { bits: n(f.bits, 'formatos') }])),
    almacenes: Object.fromEntries(C.almacenes.map((a) => [a.id, { mbs: n(a.mbs, 'almacenes') }])),
    medidas: C.medidas.map((x) => ({ jetson: x.jetson, modelo: x.modelo, formato: x.formato, tok_s: n(x.hecho, 'medidas'), hecho: x.hecho })),
    inicial: C.inicial, contextos: C.contextos,
    apilar: { inicial: C.apilar.inicial, n_max: C.apilar.n_max, spark: { memoria_gb: n(C.apilar.spark.memoria, 'apilar'), bw_gbs: n(C.apilar.spark.bw, 'apilar'), red_gbs: n(C.apilar.spark.red, 'apilar') / 8, n: n(C.apilar.spark.n, 'apilar') } },
  };
}

// «Enchúfalo» (simulador 5): la sección «enchufar» de content/equipos/enchufalo.json solo nombra hechos; esto la
// convierte en los números que usa motor/electrico.mjs (lo usan el build y las pruebas). Falla si un hecho no existe.
export function datosEnchufar(eq) {
  const H = Object.fromEntries(eq.hechos.map((h) => [h.id, h]));
  const C = eq.enchufar;
  const hecho = (id, donde) => { if (!H[id]) throw new Error(`enchufar.${donde} usa el hecho «${id}», que no existe`); return H[id]; };
  const n = (id, donde) => numeroDe(hecho(id, donde));
  const pct = (id, donde) => n(id, donde) / 100;
  // el resto del servidor: lo que pide cada pieza que no es GPU, como en el presupuesto de energía del rack
  const resto = eq.energia.filter((e) => e.id !== 'gpus').reduce((a, e) => a + n(e.hecho, 'energia') * (e.cuantas || 1), 0);
  const gpus = Object.fromEntries(C.gpus.map((g) => [g.id, { w: n(g.w, 'gpus'), n: n(g.n, 'gpus') }]));
  // las fracciones de la lección «El cuarto»: las GPUs a una parte de su TDP y el resto a una parte de su pico
  const cargas = Object.fromEntries(Object.entries(C.cargas).map(([k, c]) => [k, { gpu: c.gpu ? pct(c.gpu, 'cargas') : 1, resto: c.resto ? n(c.resto[0], 'cargas') / n(c.resto[1], 'cargas') : 1 }]));
  // cada curva es un hecho con sus puntos [veces, mínimo, máximo] (máximo null = «puede no botarse») y su banda magnética
  const curvas = Object.fromEntries(Object.entries(C.curvas).map(([k, id]) => {
    const h = hecho(id, 'curvas');
    if (!Array.isArray(h.puntos) || !Array.isArray(h.instantaneo)) throw new Error(`la curva «${id}» no trae puntos o instantaneo`);
    return [k, { hecho: id, puntos: h.puntos.map(([veces, min, max]) => ({ veces, min_s: min, max_s: max })).sort((a, b) => a.veces - b.veces), instantaneo: h.instantaneo }];
  }));
  const instalaciones = Object.fromEntries(Object.entries(C.instalaciones).map(([k, I]) => [k, { v: n(I.v, 'instalaciones'), circuitos: I.circuitos.map((c) => { if (!curvas[c.curva]) throw new Error(`enchufar: el circuito ${c.id} usa la curva «${c.curva}», que no existe`); return { id: c.id, breaker: n(c.breaker, 'instalaciones'), curva: c.curva, otros: !!c.otros }; }), fuentes: I.fuentes }]));
  const fuente_w = Object.fromEntries(Object.entries(C.fuente_w).map(([v, id]) => [Number(v), n(id, 'fuente_w')]));
  for (const I of Object.values(instalaciones)) if (!fuente_w[I.v]) throw new Error(`enchufar.fuente_w no dice cuánto da la fuente a ${I.v} V`);
  const L = C.leccion;
  return {
    gpus, resto_w: resto, cargas, fp: n(C.fp, 'fp'), otros_w: n(C.otros, 'otros'), regla: pct(C.regla, 'regla'), fuente_w, curvas,
    continua_h: n(C.continua, 'continua'), instalaciones, inicial: C.inicial,
    leccion: { pico: n(L.pico, 'leccion'), uso: n(L.uso, 'leccion'), reposo: n(L.reposo, 'leccion'), fuente_baja: n(L.fuente_baja, 'leccion'), fuente_alta: n(L.fuente_alta, 'leccion'), activas: n(L.activas, 'leccion'), breaker: n(L.breaker, 'leccion'), v: n(L.v, 'leccion') },
  };
}
