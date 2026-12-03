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
