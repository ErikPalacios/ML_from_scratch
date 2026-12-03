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

// «El servidor del despacho» (simulador 6): la sección «servir» de content/simuladores/servidor-despacho.json solo
// nombra hechos (de la ficha del despacho y los suyos) y GPUs; esto los vuelve los números que usan motor/servidor.mjs
// y el panel (site/servir.js): por cada opción, los coeficientes del paso y la memoria de cada GPU (de la herramienta de
// sizing de IA Privada, con su margen del 10 % o con la memoria recortada del Dojo), y la tabla del p95 de la tanda (con
// todas las GPUs y con una caída). Lo usan el build y las pruebas. Falla si un hecho no existe.
export function datosServir(sim, datos, despacho, { estatico, p95, REPARTOS }) {
  const S = sim.servir;
  const H = Object.fromEntries((sim.hechos || []).map((h) => [h.id, h]));
  const ficha = (k) => { const id = S.ficha[k]; if (!despacho[id]) throw new Error(`servir.ficha.${k}: la ficha del despacho no tiene «${id}»`); return despacho[id]; };
  const propio = (k) => { const id = S.hechos[k]; if (!H[id]) throw new Error(`servir.hechos.${k}: no existe el hecho «${id}»`); return numeroDe(H[id]); };
  const exp = String(ficha('expediente').valor).replace(/(\d),(?=\d{3})/g, '$1').match(/\d+/g).map(Number);
  const util = propio('util_recortada');
  const opciones = {}, tabla = {};
  for (const o of S.opciones) {
    const g = datos.gpus.gpus.find((x) => x.id === o.gpu);
    if (!g) throw new Error(`servir: la GPU «${o.gpu}» no está en gpus.json`);
    const st = (margen) => estatico({ ...sim.estado, gpu: o.gpu, ...(margen === undefined ? {} : { margen }) }, datos);
    const e = st(), v = e.sizing;
    const rec = st(1 - util).sizing;
    const kv = (x) => Math.max(0, x.util - x.W - x.prog * 1e9);              // la reserva del KV cache, en bytes
    opciones[o.id] = {
      id: o.id, gpu: o.gpu, nombre: g.nombre, copias: o.copias, coef: e.coef,
      vram_gb: v.M, util_gb: v.util / 1e9, util_rec_gb: rec.util / 1e9, margen: v.f,
      pesos_gb: v.W / 1e9, prog_gb: v.prog, kv_gb: kv(v) / 1e9, kv_rec_gb: kv(rec) / 1e9,
      kv_tokens: Math.floor(kv(v) / v.mtok), kv_tokens_rec: Math.floor(kv(rec) / v.mtok), kv_token_b: v.mtok,
      caben: v.bmem, rapidas: v.blat, tpre: v.tpre, tok_s_sola: e.cifras.tok_s_sola,
    };
  }
  const lam = estatico({ ...sim.estado, gpu: S.opciones[0].gpu }, datos).sizing.lam;
  for (const o of S.opciones) {
    tabla[o.id] = {};
    for (const [r, nombre] of Object.entries(S.repartos)) {
      if (!REPARTOS.includes(nombre)) throw new Error(`servir.repartos: «${nombre}» no es un reparto de la tanda`);
      tabla[o.id][r] = [o.copias, o.copias - 1].map((c) => (c > 0 ? p95({ prefill: opciones[o.id].tpre, copias: c, reparto: nombre, lam, semilla: S.semilla }) : null));
    }
  }
  return {
    opciones, p95: tabla, repartos: S.repartos, cargas: S.cargas, lam, demanda_h: lam * 3600,
    ttft_meta: numeroDe(ficha('ttft_meta')), vel_meta: numeroDe(ficha('vel_meta')), max_seqs: numeroDe(ficha('max_seqs')),
    contexto: { ficha: numeroDe(ficha('contexto')), largo: propio('contexto_largo') }, duracion_s: numeroDe(ficha('duracion')),
    expediente: exp[exp.length - 1], expediente_min: exp[0], presupuesto: propio('presupuesto'), util_recortada: util, pausa: propio('pausa'),
    inicial: S.inicial, ventana_min: S.ventana_min, umbral: S.umbral, semilla: S.semilla, respuesta: sim.estado.respuesta, prompt: sim.estado.prompt,
  };
}

// «El cuarto» (simulador 7): la sección «cuarto» de content/simuladores/el-cuarto.json solo nombra hechos (suyos y de
// enchufalo.json); esto los vuelve los números de motor/cuarto.mjs. Los watts del servidor del simulador salen del banco
// eléctrico de «Enchúfalo» (las mismas fracciones de la lección); los del servidor de la lección, de sus hechos.
export function datosCuarto(sim, eq, EL) {
  const H = Object.fromEntries([...eq.hechos, ...(sim.hechos || [])].map((h) => [h.id, h]));
  const C = sim.cuarto;
  const hecho = (id, donde) => { if (!H[id]) throw new Error(`cuarto.${donde} usa el hecho «${id}», que no existe`); return H[id]; };
  const n = (id, donde) => numeroDe(hecho(id, donde));
  const DE = datosEnchufar(eq);
  const servidores = Object.fromEntries(Object.entries(C.servidores).map(([k, s]) => [k, Object.fromEntries(C.cargas.map((c) => [c, s.gpus ? EL.cargaServidor(DE, { gpus: s.gpus, carga: c }).total : n(s[c], 'servidores')]))]));
  const tabla = hecho(C.ups.tabla, 'ups').puntos;
  if (!Array.isArray(tabla) || tabla.length < 2) throw new Error('cuarto.ups.tabla: el hecho no trae puntos');
  const R = C.reto;
  const inicioH = R.inicio_dia * 24 + R.inicio_hora, finH = R.fin_dia * 24 + R.fin_hora;
  return {
    servidores, cargas: C.cargas, otros_w: n(C.otros, 'otros'), tonelada_w: n(C.tonelada, 'tonelada'), k_confort: n(C.k, 'k'),
    aires: Object.fromEntries(Object.entries(C.aires).map(([k, l]) => [k, { minisplits: l.map((id) => n(id, 'aires')) }])),
    sala: { largo: n(C.sala.largo, 'sala'), ancho: n(C.sala.ancho, 'sala'), alto: n(C.sala.alto, 'sala'), rho: n(C.sala.rho, 'sala'), cp: n(C.sala.cp, 'sala'), rsi: Object.fromEntries(Object.entries(C.sala.rsi).map(([k, id]) => [k, n(id, 'sala')])) },
    temp: { inicio: n(C.temp.inicio, 'temp'), reco_min: n(C.temp.reco_min, 'temp'), reco_max: n(C.temp.reco_max, 'temp'), a1_max: n(C.temp.a1_max, 'temp'), chasis_max: n(C.temp.chasis_max, 'temp'), tarjeta_max: Object.fromEntries(Object.entries(C.temp.tarjeta_max).map(([k, id]) => [k, n(id, 'temp')])) },
    horario: { abre: n(C.horario.abre, 'horario'), cierra: n(C.horario.cierra, 'horario') },
    ups: { tabla: tabla.map(([w, m]) => [w, m]).sort((a, b) => a[0] - b[0]), apagar_min: n(C.ups.apagar, 'ups') },
    inicio: { dia: R.inicio_dia, hora: R.inicio_hora },
    // de viernes a lunes: los días de en medio dan la vuelta a la semana
    fin_s: ((finH - inicioH + 7 * 24) % (7 * 24)) * 3600,
    inicial: C.inicial,
  };
}
