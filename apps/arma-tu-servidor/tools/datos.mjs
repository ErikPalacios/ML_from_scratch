// Lee del disco lo que el motor necesita (las calculadoras de IA Privada, gpus.json, la ficha del despacho, los textos
// y los simuladores). Lo usan el build y las pruebas; el navegador recibe lo mismo ya empaquetado en la página.
import { readFileSync, readdirSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { fichaDeConfig } from '../motor/ficha.mjs';
import * as CM from '../motor/caminos.mjs';

export const ROOT = join(dirname(fileURLToPath(import.meta.url)), '..');
export const leer = (...p) => readFileSync(join(ROOT, ...p), 'utf8');
export const json = (...p) => JSON.parse(leer(...p));

export function cargar() {
  const datos = {
    calculadoras: { sizing: json('content', 'datos', 'calculadoras', 'sizing.json'), velocidad: json('content', 'datos', 'calculadoras', 'velocidad.json'),
      // las dos de la lección «Varias GPUs» («La workstation» y «La escala»: motor/paralelo.mjs)
      'varias-gpus-comunicacion': json('content', 'datos', 'calculadoras', 'varias-gpus-comunicacion.json'), 'varias-gpus-memoria': json('content', 'datos', 'calculadoras', 'varias-gpus-memoria.json') },
    gpus: json('content', 'datos', 'gpus.json'),
  };
  const despacho = Object.fromEntries(json('content', 'datos', 'despacho.json').hechos.map((h) => [h.id, h]));
  // «Los 6 casos»: lo común (orden, hechos compartidos) y la ficha de cada caso, copiada de IA Privada por el sync
  const casos = json('content', 'casos.json');
  const fichas = Object.fromEntries(casos.orden.map((c) => [c.id, Object.fromEntries(json('content', 'datos', `${c.id}.json`).hechos.map((h) => [h.id, h]))]));
  const simuladores = readdirSync(join(ROOT, 'content', 'simuladores')).filter((f) => f.endsWith('.json')).map((f) => json('content', 'simuladores', f)).sort((a, b) => a.num - b.num);
  // los equipos en 3D a detalle (la torre…): piezas, medidas, conexiones y la fuente de cada cifra
  const equipos = Object.fromEntries(readdirSync(join(ROOT, 'content', 'equipos')).filter((f) => f.endsWith('.json')).map((f) => [f.replace(/\.json$/, ''), json('content', 'equipos', f)]));
  return { datos, despacho, casos, fichas, simuladores, equipos, galeria: json('content', 'galeria.json'), textos: { es: json('content', 'textos', 'es.json') }, glosario: json('content', 'datos', 'glosario.json').terminos, esperados: json('content', 'banco', 'esperados.json') };
}

// El primer número de un hecho de la ficha («≈ 6,000» → 6000, «≤ 2» → 2, «3 réplicas…» → 3).
export function numeroDe(hecho) {
  const m = String(hecho.valor).replace(/(\d),(?=\d{3})/g, '$1').match(/-?\d+(?:\.\d+)?/);
  if (!m) throw new Error(`el hecho «${hecho.id}» no tiene número: «${hecho.valor}»`);
  return Number(m[0]);
}

// Un número de un hecho, nombrado de tres formas: «id» (el primero), { hecho, tras: "texto" } (el primero después de
// ese texto: en «2 Server Edition: 3.7 s; …», tras «2 Server Edition:» da 3.7) o { hecho, n } (el n-ésimo, desde 0).
// Falla si el hecho, el texto o el número no existen.
export function numeroRef(H, ref, donde = '') {
  const id = typeof ref === 'string' ? ref : ref.hecho;
  if (!H[id]) throw new Error(`${donde}: el hecho «${id}» no existe`);
  if (typeof ref === 'string') return numeroDe(H[id]);
  const v = String(H[id].valor).replace(/(\d),(?=\d{3})/g, '$1');
  if (ref.tras !== undefined) {
    const i = v.indexOf(ref.tras);
    if (i < 0) throw new Error(`${donde}: «${id}» no dice «${ref.tras}»: «${v}»`);
    const m = v.slice(i + ref.tras.length).match(/-?\d+(?:\.\d+)?/);
    if (!m) throw new Error(`${donde}: «${id}» no trae número después de «${ref.tras}»`);
    return Number(m[0]);
  }
  const todos = v.match(/-?\d+(?:\.\d+)?/g) || [];
  if (todos[ref.n] === undefined) throw new Error(`${donde}: «${id}» no tiene el número ${ref.n}: «${v}»`);
  return Number(todos[ref.n]);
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

// «Enchúfalo» (simulador 7): la sección «enchufar» de content/equipos/enchufalo.json solo nombra hechos; esto la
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

// «El servidor del despacho» (simulador 8) y «Los 6 casos»: la sección «servir» del JSON del simulador solo nombra
// hechos (de la ficha del caso, de los suyos y de los comunes de content/casos.json) y GPUs; esto los vuelve los números
// que usan motor/servidor.mjs y el panel (site/servir.js): por cada opción, los coeficientes del paso y la memoria de cada
// GPU (de la herramienta de sizing de IA Privada, con su margen del 10 % o con la memoria recortada del Dojo), y la tabla
// del p95 (de la tanda de la lección, o de la simulación del propio caso si su ficha la trae, con todas las GPUs y con una
// caída). Una opción de un caso puede traer «sizing»: las entradas de la herramienta tal cual las pone el enlace de la
// lección del caso («U=60&r=20&Np=12000…»). Lo usan el build y las pruebas. Falla si un hecho no existe.
export const idsDe = (q) => Object.fromEntries([...new URLSearchParams(q)].filter(([k]) => k !== 'p1').map(([k, v]) => [k, Number(v)]));
export function datosServir(sim, datos, ficha, { estatico, p95, REPARTOS, motor }, comunes = []) {
  const S = sim.servir;
  const H = Object.fromEntries([...comunes, ...(sim.hechos || [])].map((h) => [h.id, h]));
  const tiene = (k) => S.ficha[k] !== undefined;
  const fnum = (k) => (tiene(k) ? numeroRef(ficha, S.ficha[k], `servir.ficha.${k}`) : null);
  const propio = (k) => numeroRef(H, S.hechos[k], `servir.hechos.${k}`);
  const util = S.hechos.util_recortada ? propio('util_recortada') : null;
  // (una opción con «sizing» puede cambiar entradas con hechos de su ficha: «ids»: { Np: "tokens_entrada" })
  const idsFicha = (o) => Object.fromEntries(Object.entries(o.ids || {}).map(([k, r]) => [k, numeroRef(ficha, r, `servir.opciones.${o.id}.ids.${k}`)]));
  const estadoDe = (o) => (o.sizing ? { gpu: o.gpu, ids: { ...idsDe(o.sizing), ...idsFicha(o) } } : { ...sim.estado, gpu: o.gpu });
  const calor = S.calor ? numeroRef(H, S.calor.factor, 'servir.calor') : null;
  const opciones = {}, tabla = {};
  for (const o of S.opciones) {
    if (o.descartada) { opciones[o.id] = { id: o.id, descartada: true, copias: 0 }; continue; }
    const g = datos.gpus.gpus.find((x) => x.id === o.gpu);
    if (!g) throw new Error(`servir: la GPU «${o.gpu}» no está en gpus.json`);
    const st = (margen) => estatico({ ...estadoDe(o), ...(margen === undefined ? {} : o.sizing ? { ids: { ...estadoDe(o).ids, f: margen } } : { margen }) }, datos);
    const e = st(), v = e.sizing;
    const rec = util === null ? v : st(1 - util).sizing;
    const kv = (x) => Math.max(0, x.util - x.W - x.prog * 1e9);              // la reserva del KV cache, en bytes
    opciones[o.id] = {
      id: o.id, gpu: o.gpu, nombre: g.nombre, copias: o.copias, coef: e.coef, potencia_w: g.potencia_w,
      vram_gb: v.M, util_gb: v.util / 1e9, util_rec_gb: rec.util / 1e9, margen: v.f,
      pesos_gb: v.W / 1e9, prog_gb: v.prog, kv_gb: kv(v) / 1e9, kv_rec_gb: kv(rec) / 1e9,
      kv_tokens: Math.floor(kv(v) / v.mtok), kv_tokens_rec: Math.floor(kv(rec) / v.mtok), kv_token_b: v.mtok,
      caben: v.bmem, rapidas: v.blat, tpre: v.tpre, tok_s_sola: e.cifras.tok_s_sola, prompt: v.Np, respuesta: v.No, v: v.v,
      // lo que dura una respuesta (Little): la de la ficha si la trae (el despacho), si no, el prefill y la respuesta a v
      duracion_s: tiene('duracion') ? fnum('duracion') : v.tpre + v.No / v.v,
      ...(calor ? { coef_calor: { ...e.coef, pico: e.coef.pico / calor }, tpre_calor: v.tpre * calor } : {}),
    };
  }
  const vivas = Object.values(opciones).filter((o) => !o.descartada);
  const primera = S.opciones.find((o) => !o.descartada);
  const lam = estatico(estadoDe(primera), datos).sizing.lam;
  const conP95 = (o, prefill, copias, nombre) => (copias > 0 ? p95({ prefill, copias, reparto: nombre, lam, semilla: S.semilla }) : null);
  for (const o of S.opciones) {
    if (o.descartada) continue;
    const x = opciones[o.id];
    tabla[o.id] = {};
    for (const [r, nombre] of Object.entries(S.repartos)) {
      if (!REPARTOS.includes(nombre)) throw new Error(`servir.repartos: «${nombre}» no es un reparto de la tanda`);
      // la simulación del caso (su ficha) cuando la trae; si no, la tanda de la lección
      // (null: sin servicio, porque era la única GPU; «sin_dato» → -1: la simulación del caso no lo calculó)
      tabla[o.id][r] = o.p95 ? o.p95.map((ref) => (ref === null ? null : ref === 'sin_dato' ? -1 : numeroRef(ficha, ref, `servir.opciones.${o.id}.p95`))) : [o.copias, o.copias - 1].map((c) => conP95(o, x.tpre, c, nombre));
      if (calor) x.p95_calor = x.p95_calor || {}, x.p95_calor[r] = [o.copias, o.copias - 1].map((c) => conP95(o, x.tpre_calor, c, nombre));
    }
  }
  const D = {
    opciones, p95: tabla, repartos: S.repartos, cargas: S.cargas, lam, demanda_h: lam * 3600, controles: S.controles || ['reparto', 'carga', 'caer', 'largo', 'memoria', 'contexto'],
    ttft_meta: fnum('ttft_meta'), vel_meta: fnum('vel_meta'), max_seqs: fnum('max_seqs'),
    contexto: { ficha: fnum('contexto'), largo: S.hechos.contexto_largo ? propio('contexto_largo') : null },
    duracion_s: tiene('duracion') ? fnum('duracion') : null,
    presupuesto: propio('presupuesto'), util_recortada: util, pausa: S.hechos.pausa ? propio('pausa') : 0,
    inicial: S.inicial, ventana_min: S.ventana_min, umbral: S.umbral, semilla: S.semilla,
    respuesta: sim.estado ? sim.estado.respuesta : vivas[0].respuesta, prompt: sim.estado ? sim.estado.prompt : vivas[0].prompt,
    calor,
  };
  // el prompt largo: el expediente del despacho (33,000–40,000) o el p95 de la clínica
  if (tiene('expediente')) { const exp = String(ficha[S.ficha.expediente].valor).replace(/(\d),(?=\d{3})/g, '$1').match(/\d+/g).map(Number); D.expediente = exp[exp.length - 1]; D.expediente_min = exp[0]; }
  else if (S.largo) { D.expediente = numeroRef(ficha, S.largo, 'servir.largo'); D.expediente_min = D.expediente; }
  // el vecino ruidoso (la startup SaaS): un despacho sube miles de documentos de golpe; con o sin tope de cuántos a la vez
  if (S.vecino) {
    const V = S.vecino;
    D.vecino = { prompt: numeroRef(ficha, V.prompt, 'servir.vecino.prompt'), salida: numeroRef(ficha, V.salida, 'servir.vecino.salida'),
      // la espera p95 de los demás con cada tope sale de la simulación del caso, hecha con la opción «V.opcion»
      opcion: V.opcion,
      topes: V.topes.map((t) => ({ id: t.id, n: t.n === null ? 0 : numeroRef(ficha, t.n, `servir.vecino.topes.${t.id}`), espera_p95: numeroRef(ficha, t.p95, `servir.vecino.topes.${t.id}.p95`), espera_p95_caida: t.p95_caida ? numeroRef(ficha, t.p95_caida, `servir.vecino.topes.${t.id}.p95_caida`) : -1 })) };
  }
  // el lote de la noche (la financiera): las GPUs transcriben (la banda de la ficha) y luego el LLM resume y clasifica (el
  // motor: una hora de lote cerrado por GPU, con --max-num-seqs del lote); si cabe en la ventana, un día normal y el pico
  if (S.lote) {
    const L = S.lote, n = numeroRef(ficha, L.a_la_vez, 'servir.lote.a_la_vez');
    const llamadas = numeroRef(ficha, L.llamadas, 'servir.lote.llamadas'), pico = numeroRef(ficha, L.llamadas_pico, 'servir.lote.llamadas_pico');
    D.lote = { a_la_vez: n, llamadas, factor_pico: pico / llamadas, audio_h: numeroRef(ficha, L.audio_h, 'servir.lote.audio_h'), ventana_h: numeroRef(ficha, L.ventana, 'servir.lote.ventana'), inicio_h: numeroRef(ficha, L.inicio, 'servir.lote.inicio'), por_gpu: {} };
    for (const x of vivas) {
      const r = L.rtfx[x.gpu];
      if (!r) throw new Error(`servir.lote.rtfx no dice la banda de «${x.gpu}»`);
      if (!D.lote.por_gpu[x.gpu]) {
        const e = motor.nuevoEstado({ coef: x.coef, replicas: 1, conversaciones: n + 1, maxSeqs: n, presupuesto: D.presupuesto, pausa: [0, 0] });
        motor.paso(e, 3600, motor.azar(S.semilla));
        const hechas = e.eventos.filter((ev) => ev.tipo === 'fin').length;
        D.lote.por_gpu[x.gpu] = { llamadas_h: hechas, rtfx: r.map((ref, i) => numeroRef(ficha, ref, `servir.lote.rtfx.${x.gpu}.${i}`)) };
      }
    }
    // (las horas de la noche las cuenta horasNoche() de motor/servidor.mjs, la misma en el build y en el navegador)
  }
  return D;
}

// «El cuarto» (simulador 9): la sección «cuarto» de content/simuladores/el-cuarto.json solo nombra hechos (suyos y de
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

// «Tu compu» y «La caja de memoria unificada»: la sección «caja» del equipo solo nombra hechos (suyos y, para las
// máquinas que ya están en Sensei, su id de gpus.json); esto la vuelve los números de motor/caja.mjs. «mias» son tus
// propias mediciones (content/banco/mi-compu.json): si las escribiste, mandan sobre las publicadas.
export function datosCaja(eq, gpus, mias = null) {
  const H = Object.fromEntries(eq.hechos.map((h) => [h.id, h]));
  const C = eq.caja;
  const n = (ref, donde) => { const id = typeof ref === 'string' ? ref : ref.hecho; if (!H[id]) throw new Error(`caja.${donde} usa el hecho «${id}», que no existe`); return numeroRef(H, ref, `caja.${donde}`); };
  const gpu = (id) => { const g = gpus.gpus.find((x) => x.id === id); if (!g) throw new Error(`caja: la GPU «${id}» no está en gpus.json`); return g; };
  const equipos = Object.fromEntries(C.equipos.map((e) => {
    const g = e.gpu ? gpu(e.gpu) : null;
    // una máquina sin medición propia se estima con la de su hermana («como»): escribir, por el ancho de banda; leer, por
    // los núcleos por el reloj (la RTX 2060 con la 2060 SUPER)
    const K = e.como;
    const tg = K ? n(K.tg, `equipos.${e.id}.como.tg`) * (n(e.bw, `equipos.${e.id}.bw`) / n(K.bw, `equipos.${e.id}.como.bw`)) : n(e.tg, `equipos.${e.id}.tg`);
    const pp = K ? n(K.pp, `equipos.${e.id}.como.pp`) * ((n(K.nucleos_propios, 'como') * n(K.reloj_propio, 'como')) / (n(K.nucleos, 'como') * n(K.reloj, 'como'))) : n(e.pp, `equipos.${e.id}.pp`);
    const x = { id: e.id, medido: !K && e.medido !== false, tg, pp, ficha: e.ficha || [], gpu: e.gpu || null };
    if (C.unificada) {
      Object.assign(x, { unificada: true, escena: e.escena, mem_gb: g ? g.vram_gb : n(e.mem, `equipos.${e.id}.mem`), mem_bw: g ? g.ancho_banda_gbs : n(e.bw, `equipos.${e.id}.bw`) });
      // lo que la GPU puede usar de la memoria: una fracción publicada (macOS) o toda
      x.limite_gb = e.limite ? x.mem_gb * (n(e.limite, `equipos.${e.id}.limite`) / 100) : x.mem_gb;
    } else {
      const carril = n(e.carril, `equipos.${e.id}.carril`);
      Object.assign(x, { vram_gb: g ? g.vram_gb : n(e.vram, `equipos.${e.id}.vram`), vram_bw: g ? g.ancho_banda_gbs : n(e.bw, `equipos.${e.id}.bw`), sistema_w: n(e.sistema_w, `equipos.${e.id}.sistema_w`),
        tdp_w: g ? g.potencia_w : n(e.tdp, `equipos.${e.id}.tdp`), ram_gb: C.ram_gb, pcie: { x16: 16 * carril, x4: 4 * carril } });
    }
    return [e.id, x];
  }));
  const D = {
    unificada: !!C.unificada,
    ref: { params: n(C.ref.params, 'ref.params') /* miles de millones, como los modelos */, gb: n(C.ref.gb, 'ref.gb') * (C.ref.gib ? 1.073741824 : 1) },
    equipos,
    modelos: Object.fromEntries(C.modelos.map((m) => [m.id, { params: n(m.params, 'modelos') / 1e9, capas: n(m.capas, 'modelos'), kv: n(m.kv, 'modelos'), cabeza: m.cabeza ? n(m.cabeza, 'modelos') : n(m.hidden, 'modelos') / n(m.cabezas, 'modelos') }])),
    // cada formato escribe distinto de lo que dirían sus bytes (desempacar cuesta): su factor sale de la tabla del README
    // de llama-quantize, todos con el mismo modelo en la misma máquina, contra el formato base (Q4_K_M):
    //   k = (tg del formato ÷ tg del base) × (bits del formato ÷ bits del base)
    formatos: (() => { const B = C.formatos.find((f) => f.id === C.formato_base); const tb = n(B.tg, 'formatos'), bb = n(B.bits, 'formatos');
      return Object.fromEntries(C.formatos.map((f) => [f.id, { bits: n(f.bits, 'formatos'), basura: !!f.basura, k: (n(f.tg, 'formatos') / tb) * (n(f.bits, 'formatos') / bb) }])); })(),
    bufer_gb: C.bufer ? n(C.bufer, 'bufer') * (C.bufer_mib ? 1.048576e-3 : 1) : 0,
    disco_gbs: n(C.disco, 'disco') / 1000,
    ubatch: n(C.ubatch, 'ubatch'), lote_min: n(C.lote_min, 'lote_min'),
    contextos: C.contextos, inicial: C.inicial,
    prompts: { corto: n(C.prompts.corto, 'prompts.corto'), largo: n(C.prompts.largo, 'prompts.largo') },
    umbral_tok_s: n(C.umbrales.tok_s, 'umbrales.tok_s'), umbral_ttft: n(C.umbrales.ttft, 'umbrales.ttft'), umbral_carga: C.umbrales.carga,
    metas_de: C.metas_de,
  };
  if (!C.unificada) {
    D.cpu = { tg: n(C.cpu.tg, 'cpu.tg'), bw: n(C.cpu.bw, 'cpu.bw'), gb: n(C.cpu.gb, 'cpu.gb') };
    D.rams = Object.fromEntries(C.rams.map((r) => [r.id, { bw: n(r.bw, 'rams') }]));
    D.fuentes = [...new Set(Object.values(equipos).map((e) => e.sistema_w))].sort((a, b) => a - b);
  } else D.escala_gb = Math.max(...Object.values(equipos).map((e) => e.mem_gb));
  // tus mediciones: solo las que tienen números
  if (mias) D.mias = Object.fromEntries(Object.entries(mias.equipos || {}).filter(([id, m]) => equipos[id] && Number(m.tg) > 0 && Number(m.pp) > 0).map(([id, m]) => [id, { tg: Number(m.tg), pp: Number(m.pp), fecha: m.fecha || null, nota: m.nota || '' }]));
  return D;
}

// Los hechos que un simulador toma de otros (equipos o simuladores) sin copiarlos: «hechos_de»: { rack: ["gpu_server"…] }.
// Busca en content/equipos/<id>.json y en los hechos de content/simuladores/<id>.json. Falla si uno no existe.
export function hechosDe(sim, equipos, simuladores, listas = {}) {
  const fuera = [];
  for (const [de, ids] of Object.entries(sim.hechos_de || {})) {
    const lista = listas[de] || (equipos[de] ? equipos[de].hechos : (simuladores.find((s) => s.id === de) || {}).hechos);
    if (!lista) throw new Error(`${sim.id}: hechos_de nombra «${de}», que no es un equipo ni un simulador con hechos`);
    for (const id of ids) { const h = lista.find((x) => x.id === id); if (!h) throw new Error(`${sim.id}: «${de}» no tiene el hecho «${id}»`); fuera.push(h); }
  }
  return fuera;
}

// «La workstation» (simulador 6): la sección «taller» del simulador solo nombra hechos (de la torre, los suyos y los que
// toma de otros con hechos_de) y GPUs de gpus.json; esto la vuelve los números de motor/workstation.mjs. Las specs de
// las dos calculadoras de «Varias GPUs» van tal cual (motor/paralelo.mjs las evalúa).
export function datosTaller(sim, eq, datos, otros = []) {
  const H = Object.fromEntries([...eq.hechos, ...otros, ...(sim.hechos || [])].map((h) => [h.id, h]));
  const C = sim.taller;
  const n = (ref, donde) => numeroRef(H, ref, `taller.${donde}`);
  const gpu = (id) => { const g = datos.gpus.gpus.find((x) => x.id === id); if (!g) throw new Error(`taller: la GPU «${id}» no está en gpus.json`); return g; };
  // cada tarjeta: de gpus.json (si está) o de sus hechos; su enfriamiento y lo que pide
  const tarjetas = Object.fromEntries(C.tarjetas.map((t) => {
    const g = t.gpu ? gpu(t.gpu) : null;
    return [t.id, {
      vram_gb: t.vram ? n(t.vram, 'vram') : g.vram_gb, bw: t.bw ? n(t.bw, 'bw') : g.ancho_banda_gbs,
      // (la Max-Q: NVIDIA no publica sus TFLOPS densos; se estiman con otra tarjeta por la razón de dos cifras publicadas)
      F: t.F ? n(t.F, 'F') : t.F_de ? gpu(t.F_de.gpu).fp16_tflops_denso * n(t.F_de.por[0], 'F_de') / n(t.F_de.por[1], 'F_de') : g.fp16_tflops_denso,
      F_estimado: !!t.F_de, w: t.w ? n(t.w, 'w') : g.potencia_w, enfriado: t.enfriado, ficha: t.ficha || [], gpu: t.gpu || null,
    }];
  }));
  // el resto de la torre: lo que pide cada pieza que no es GPU, como en su presupuesto de energía
  const resto = eq.energia.filter((e) => e.id !== 'gpus').reduce((a, e) => a + numeroDe(H[e.hecho]) * (e.cuantas || 1), 0);
  const curvas = Object.fromEntries(Object.entries(C.curvas).map(([k, id]) => {
    const h = H[id];
    if (!h || !Array.isArray(h.puntos)) throw new Error(`taller.curvas: «${id}» no es una curva con puntos`);
    return [k, { hecho: id, puntos: h.puntos.map(([veces, min, max]) => ({ veces, min_s: min, max_s: max })).sort((a, b) => a.veces - b.veces), instantaneo: h.instantaneo }];
  }));
  const com = datos.calculadoras['varias-gpus-comunicacion'], mem = datos.calculadoras['varias-gpus-memoria'];
  return {
    calc: { com, mem },
    tarjetas,
    modelos: Object.fromEntries(C.modelos.map((m) => [m.id, { mem: m.mem, com: m.com }])),
    // el enlace entre las GPUs, por sentido: lo que da un carril × los carriles
    enlaces: Object.fromEntries(C.enlaces.map((e) => [e.id, n(e.carril, 'enlaces') * e.x])), x4: C.enlaces.filter((e) => e.x === 4).map((e) => e.id),
    calor: C.calor.tabla, calor_hechos: C.calor.hechos,
    // lo que pierde una tarjeta que frena (Puget midió 30 % menos): el cálculo tarda 1 ÷ (1 − 0.30) veces más
    frena: 1 / (1 - n(C.calor.frena, 'calor') / 100),
    prompt: com.entradas.find((x) => x.id === 'T').valor,
    conversaciones: C.conversaciones,
    resto_w: resto, fuente_w: n(C.fuente_w, 'fuente_w'),
    v: n(C.v, 'v'), fp: n(C.fp, 'fp'), regla: n(C.regla, 'regla') / 100, microondas_w: n(C.microondas, 'microondas'),
    curvas, circuitos: Object.fromEntries(Object.entries(C.circuitos).map(([k, c]) => [k, { breaker: n(c.breaker, 'circuitos'), curva: c.curva, compartido: !!c.compartido }])),
    inicial: C.inicial,
  };
}

// «La escala» (simulador 12): la sección «escala» del simulador solo nombra hechos (suyos y los que toma de otros con
// hechos_de) y GPUs de gpus.json; esto la vuelve los números de motor/escala.mjs. El cuarto es el de «El cuarto»
// (datosCuarto), el mismo de la lección.
export function datosEscala(sim, datos, otros, dCuarto) {
  const H = Object.fromEntries([...otros, ...(sim.hechos || [])].map((h) => [h.id, h]));
  const C = sim.escala;
  const n = (ref, donde) => numeroRef(H, ref, `escala.${donde}`);
  const g = datos.gpus.gpus.find((x) => x.id === C.gpu);
  if (!g) throw new Error(`escala: la GPU «${C.gpu}» no está en gpus.json`);
  const curva = (id) => { const h = H[id]; if (!h || !Array.isArray(h.puntos)) throw new Error(`escala: «${id}» no es una curva con puntos`); return { hecho: id, puntos: h.puntos.map(([veces, min, max]) => ({ veces, min_s: min, max_s: max })).sort((a, b) => a.veces - b.veces), instantaneo: h.instantaneo }; };
  const com = datos.calculadoras['varias-gpus-comunicacion'], mem = datos.calculadoras['varias-gpus-memoria'];
  // un modelo: por la etiqueta de su preajuste en cada calculadora, o (el 405B) con su config.json: lo de la memoria
  // sale de sus hechos; lo de la comunicación, de la misma calculadora de memoria (sus pesos) y del KV por token
  // escalado desde el preajuste de referencia (la misma cuenta de la calculadora: tokens a media respuesta × KV por token)
  const modelos = {};
  for (const m of C.modelos) {
    if (m.mem) { modelos[m.id] = { mem: m.mem, com: m.com }; continue; }
    const c = m.config;
    const hidden = n(c.hidden, 'config'), capas = n(c.capas, 'config'), kv = n(c.kv, 'config'), cabezas = n(c.cabezas, 'config'), vocab = n(c.vocab, 'config');
    const P = n(c.params, 'config') / 1e9, d = hidden / cabezas;
    const Et = ((/^s[ií]/i.test(String(H[c.atada].valor)) ? 1 : 2) * vocab * hidden) / 1e9;
    const memV = { P, Et, L: capas, g: kv, d, q: cabezas, bits: n(m.bits, 'bits') };
    const ref = mem.preajustes.find((p) => p.opciones).opciones.find((o) => o.label === m.ref.mem).valores;
    const refCom = com.preajustes.find((p) => p.opciones).opciones.find((o) => o.label === m.ref.com).valores;
    const kvTok = (v) => 2 * v.L * v.g * v.d * 2;
    const W = (P - Et) * memV.bits / 8 + Et * 2;
    modelos[m.id] = { mem: memV, com: { h: hidden, L: capas, P, W, K: (refCom.K * kvTok(memV)) / kvTok(ref) } };
  }
  return {
    calc: { com, mem },
    b200: { vram_gb: g.vram_gb, bw: g.ancho_banda_gbs, F: g.fp16_tflops_denso, w: g.potencia_w },
    gpus: n(C.gpus, 'gpus'),
    enlaces: { nvlink: n(C.nvlink, 'nvlink') * 1000 / 2, pcie: n(C.pcie.carril, 'pcie') * C.pcie.x },
    modelos, repartos: C.repartos, b: C.conversaciones, prompt: com.entradas.find((x) => x.id === 'T').valor,
    hgx: { w: n(C.hgx_w, 'hgx_w') * (C.hgx_kw ? 1000 : 1) },
    electrico: { v: n(C.v, 'v'), fp: n(C.fp, 'fp'), regla: n(C.regla, 'regla') / 100, breaker: n(C.breaker, 'breaker'), circuitos: C.circuitos, curva: 'c', curvas: { c: curva(C.curva) } },
    cuarto: { ...dCuarto, minisplits: dCuarto.aires[C.aire].minisplits },
    nvl72: Object.fromEntries(C.nvl72.map((r) => [r.id, { kw: n(r.kw, 'nvl72'), oficial: !!r.oficial, hecho: typeof r.kw === 'string' ? r.kw : r.kw.hecho }])),
    circuitos_n: C.circuitos,
    // el aire que pide NVIDIA por kW (en pies cúbicos por minuto y en m³ por minuto)
    aire: { cfm_kw: n(C.aire_kw.cfm, 'aire_kw'), m3min_kw: n(C.aire_kw.m3min, 'aire_kw') },
    inicial: C.inicial,
  };
}

// «La fila de racks» (simulador 13): la sección «pod» del simulador solo nombra hechos (los de content/equipos/fila.json,
// los suyos y los que toma de «La escala» con hechos_de) y la GPU de gpus.json; esto la vuelve los números de
// motor/fila.mjs y del panel (site/pod.js). Servir: los coeficientes del paso de una réplica (una B200 con el modelo de
// la herramienta de sizing, como el despacho) y la hora pico de cada caso (las personas de cada caso, con las demás
// entradas de la herramienta). Un número con unidad kW se pasa a W.
export function datosFila(sim, datos, H, { estatico }) {
  const P = sim.pod;
  const n = (ref, donde) => {
    const id = typeof ref === 'string' ? ref : ref.hecho;
    const x = numeroRef(H, ref, `pod.${donde}`);
    const u = String((H[id] && H[id].unidad) || '');
    return /^kW/.test(u) ? x * 1000 : x;
  };
  const g = datos.gpus.gpus.find((x) => x.id === P.gpu);
  if (!g) throw new Error(`pod: la GPU «${P.gpu}» no está en gpus.json`);
  const base = { gpu: P.gpu, modelo: P.modelo };
  const e = estatico(base, datos), v = e.sizing;
  const nodos = n(P.nodos, 'nodos'), por = n(P.por_rack, 'por_rack'), gpusNodo = n(P.gpus_nodo, 'gpus_nodo');
  const casos = Object.fromEntries(Object.entries(P.casos).map(([k, c]) => {
    if (!c.personas) return [k, { lam: 0, personas: 0 }];
    const personas = n(c.personas, `casos.${k}`);
    return [k, { lam: estatico({ ...base, personas }, datos).sizing.lam, personas }];
  }));
  const rieles = n(P.rieles, 'rieles');
  return {
    nodos, por_rack: por, gpus_nodo: gpusNodo, racks: nodos / por, rieles, enlace_gbs: n(P.enlace_gb, 'enlace_gb') / 8,
    nodo_w: n(P.nodo_w, 'nodo_w'), fuentes: n(P.fuentes, 'fuentes'), fuente_w: n(P.fuente_w, 'fuente_w'),
    psu: { topa: n(P.psu.topa, 'psu.topa'), apaga: n(P.psu.apaga, 'psu.apaga'), tope_w: n(P.psu.tope_w, 'psu.tope_w'), gpu_w: n(P.psu.gpu_w, 'psu.gpu_w') },
    energia: { pdu_w: n(P.energia.pdu, 'energia.pdu'), pdu_chica_w: n(P.energia.pdu_chica_v, 'energia.pdu_chica_v') * n(P.energia.pdu_chica_a, 'energia.pdu_chica_a'), v: n(P.energia.v, 'energia.v'), fp: n(P.energia.fp, 'energia.fp'),
      red_w: n(P.energia.switch, 'energia.switch') * (n(P.hojas, 'hojas') + n(P.spines, 'spines')) },
    por_denso: n(P.por_denso, 'por_denso'), por_liquido: n(P.por_liquido, 'por_liquido'), hojas: n(P.hojas, 'hojas'), spines: n(P.spines, 'spines'),
    aire: { cfm_nodo: n(P.aire.cfm_nodo, 'aire.cfm_nodo'), cfm_kw: n(P.aire.cfm_kw, 'aire.cfm_kw'), tonelada_w: n(P.aire.tonelada, 'aire.tonelada') },
    aire_limite_w: n(P.aire.limite, 'aire.limite'),
    liquido: { cdu_w: n(P.liquido.cdu, 'liquido.cdu'), captura: n(P.liquido.captura, 'liquido.captura') / 100 },
    entrenar: { params: v.P * 1e9, bytes: n(P.entrenar.bytes, 'entrenar.bytes') / 8, tokens_paso: n(P.entrenar.tokens, 'entrenar.tokens') * 1e6,
      mfu: n(P.entrenar.mfu, 'entrenar.mfu') / 100, F: g.fp16_tflops_denso * 1e12 },
    meta: { interrupciones: n(P.meta.interrupciones, 'meta'), dias: n(P.meta.dias, 'meta'), gpus: n(P.meta.gpus, 'meta') },
    // (la velocidad de una conversación sola, con el mismo paso del motor: leer los pesos y su KV a la mitad de la respuesta)
    servir: { coef: e.coef, rapidas: v.blat, caben: v.bmem, tpre: v.tpre, duracion_s: v.tpre + v.No / v.v, tok_s_sola: (e.coef.B * 1e9 * e.coef.em) / (e.coef.Wd + (v.Np + v.No / 2) * e.coef.mtok), prompt: v.Np, respuesta: v.No, v: v.v,
      pesos_gb: v.W / 1e9, max_seqs: v.blat, presupuesto: n(P.presupuesto, 'presupuesto'), calentar_s: P.calentar_s, pausa_s: P.pausa_s },
    casos, fallas: P.fallas, velocidades: P.velocidades, lentas: P.lentas, semilla: P.semilla, inicial: P.inicial,
  };
}

// «El DGX por dentro» (simulador 13), «Hazlo trabajar»: la sección «caminos» solo nombra hechos; esto la convierte en
// los números de motor/caminos.mjs (lo usan el build y las pruebas). Todo en GB/s, GB y bytes. Falla si un hecho no
// existe. El prompt es el de la herramienta de sizing (como en la fila y el despacho).
export function datosCaminos(sim, datos, H, { estatico }) {
  const C = sim.caminos;
  const n = (ref, donde) => numeroRef(H, ref, `caminos.${donde}`);
  const v = estatico({ gpu: C.gpu, modelo: C.sizing }, datos).sizing;
  const cpus = n(C.ram.cpus, 'ram.cpus'), canales = n(C.ram.canales, 'ram.canales');
  const modelos = Object.fromEntries(C.modelos.map((m) => [m.id, { params: n(m.params, 'modelos'), capas: n(m.capas, 'modelos'), hidden: n(m.hidden, 'modelos'), bytes_param: n(m.bits, 'modelos') / 8 }]));
  return {
    gpus: n(C.gpus, 'gpus'), nvlink_gbs: n(C.nvlink, 'nvlink'), pcie_gbs: n(C.pcie, 'pcie'),
    u2: { n: n(C.u2.n, 'u2.n'), tb: n(C.u2.tb, 'u2.tb'), lee_gbs: n(C.u2.lee, 'u2.lee') / 1000, escribe_gbs: n(C.u2.escribe, 'u2.escribe') / 1000 },
    // la RAM: los canales de los dos CPUs, cada uno a lo que da un módulo de DDR5-5600 (MB/s)
    ram: { cpus, canales: cpus * canales, gbs: (cpus * canales * n(C.ram.canal, 'ram.canal')) / 1000, tb: n(C.ram.total, 'ram.total') },
    // la red de almacenamiento: lo que da el almacenamiento a cada DGX y las BlueField-3 (Gb/s ÷ 8 = GB/s)
    red: { almacen_gbs: n(C.red.almacen, 'red.almacen'), bf3: n(C.red.bf3, 'red.bf3'), puerto_gbs: n(C.red.puerto, 'red.puerto') / 8, puertos: n(C.red.puertos, 'red.puertos') },
    cx7_gbs: n(C.cx7, 'cx7'), cx7_n: n(C.cx7_n, 'cx7_n'), hbm_gb: n(C.hbm, 'hbm'),
    tp: { ar_capa: n(C.tp.ar_capa, 'tp.ar_capa'), act_bytes: n(C.tp.bits, 'tp.bits') / 8, prompt: v.Np },
    adam_bytes: n(C.adam, 'adam'), modelos,
    fallas: C.fallas, metas: C.metas, inicial: C.inicial,
  };
}

// «¿Qué servidor necesito?», visión en cámaras (fase 3): content/calculadora/vision.json → los números que usa
// motor/vision.mjs. Cada número sale de un hecho de ese archivo (con su URL y su fecha) o, el precio de una Jetson, de
// los hechos de su equipo. Falla si un hecho no existe o no trae el número pedido.
export function datosVision(V, { equipos, gpus }) {
  const H = Object.fromEntries(V.hechos.map((h) => [h.id, h]));
  const HJ = Object.fromEntries((equipos.jetson.hechos || []).map((h) => [h.id, h]));
  const n = (ref, donde) => numeroRef(H, ref, `vision.${donde}`);
  const tam = V.tamanos.orden;
  const t4 = Object.fromEntries(tam.map((t, i) => [t, n({ hecho: V.tamanos.hecho, n: i }, 'tamanos')]));
  const arq = (a) => ({ h264: n({ hecho: V.nvdec_arq[a], n: 0 }, `nvdec_arq.${a}`), h265: n({ hecho: V.nvdec_arq[a], n: 1 }, `nvdec_arq.${a}`), hecho: V.nvdec_arq[a] });
  const equiposV = Object.fromEntries(Object.entries(V.equipos).map(([id, e]) => {
    const out = { id, tipo: e.tipo, jetson: e.jetson || null, gpu: e.gpu || null };
    if (e.gpu && !gpus.gpus.some((g) => g.id === e.gpu)) throw new Error(`vision.equipos.${id}: la GPU «${e.gpu}» no está en gpus.json`);
    if (e.precio) { if (!HJ[e.precio.hecho]) throw new Error(`vision.equipos.${id}: el equipo jetson no tiene «${e.precio.hecho}»`); out.precio_usd = numeroDe(HJ[e.precio.hecho]); out.precio_hecho = e.precio.hecho; }
    // el decodificador: los cuadros 1080p por segundo de todo el equipo, por códec
    if (e.dec) {
      out.nvdec = { motores: 1, fps: {}, hecho: {}, piso: {} };
      for (const [c, r] of Object.entries(e.dec)) { out.nvdec.fps[c] = n(r, `equipos.${id}.dec.${c}`) * (r.por || 1); out.nvdec.hecho[c] = r.hecho; out.nvdec.piso[c] = !!r.piso; }
    } else if (e.arq) {
      const a = arq(e.arq), m = e.motores ? n(e.motores, `equipos.${id}.motores`) : 1;
      out.nvdec = { motores: m, motores_hecho: e.motores || null, por_motor: { h264: a.h264, h265: a.h265 }, fps: { h264: a.h264 * m, h265: a.h265 * m }, hecho: { h264: a.hecho, h265: a.hecho }, piso: { h264: !e.motores, h265: !e.motores } };
    }
    // el piso: ms por imagen a batch 1 (Jetson: TensorRT en la precisión elegida; la T4: la tabla de Ultralytics)
    if (e.piso) out.piso = { ms: Object.fromEntries(tam.map((t) => [t, n({ hecho: e.piso[t], n: V.precision_jetson.indice }, `equipos.${id}.piso.${t}`)])), hecho: e.piso, precision: V.precision_jetson.nombre };
    else if (e.piso_t4) out.piso = { ms: t4, hecho: Object.fromEntries(tam.map((t) => [t, e.piso_t4.hecho])), precision: null };
    // DeepStream: FPS del pipeline con YOLOv8, sin tracker y con NvDCF
    if (e.ds) out.ds = { fps: n({ hecho: e.ds.hecho, n: 0 }, `equipos.${id}.ds`), fps_nvdcf: n({ hecho: e.ds.hecho, n: 1 }, `equipos.${id}.ds`), hecho: e.ds.hecho, tamano: e.ds.tamano };
    return [id, out];
  }));
  // el bitrate: H.264 1080p de Fortinet por FPS; H.265 con la proporción más alta de las escenas de Axis (lo
  // conservador); 4K con la proporción de Meraki a la misma calidad y FPS
  const B = V.bitrate;
  const h264 = B.h264_1080p.map((r) => ({ fps: r.fps, mbps: n(r.n !== undefined ? { hecho: r.hecho, n: r.n } : r.hecho, 'bitrate'), hecho: r.hecho })).sort((a, b) => a.fps - b.fps);
  const escenas = B.h265_escenas.map((id) => ({ id, k: n({ hecho: id, n: 1 }, 'bitrate.h265') / n({ hecho: id, n: 0 }, 'bitrate.h265') })).sort((a, b) => b.k - a.k);
  const k4 = n(B.k4.a, 'bitrate.k4') / n(B.k4.de, 'bitrate.k4');
  return {
    entrada: V.entrada.valor, entrada_hecho: V.entrada.hecho,
    sahi: { traslape: n(V.sahi.traslape, 'sahi'), completo: /true/i.test(String(H[V.sahi.completo].valor)), hecho: V.sahi.traslape.hecho },
    jetsons: V.jetsons, servidor: V.servidor, equipos: equiposV, tamanos: tam, t4_ms: t4, t4_hecho: V.tamanos.hecho,
    bitrate: { h264, k265: escenas[0].k, k265_hecho: escenas[0].id, k4, k4_hecho: B.k4.a.hecho },
    hechos: V.hechos.map((h) => ({ id: h.id, valor: h.valor, unidad: h.unidad || '', fuente: h.fuente || null, consultado: h.consultado || null })),
    revisado: V.revisado,
  };
}

// «Visión en tiempo real» (simulador 15): los números de visión de la calculadora (datosVision, los mismos hechos con
// su fuente) más lo propio del simulador: qué equipos se eligen, el estado inicial, los escenarios de falla y las metas.
// Solo entran los equipos con medición de inferencia (la L40S y la RTX PRO salen «sin medición» en la calculadora).
export function datosVisionSim(sim, VJ, { equipos, gpus }) {
  const C = sim.vision, V = datosVision(VJ, { equipos, gpus });
  for (const id of C.equipos) {
    const E = V.equipos[id];
    if (!E) throw new Error(`${sim.id}: vision.equipos nombra «${id}», que no está en content/calculadora/vision.json`);
    if (!E.piso && !(E.ds && E.ds.tamano)) throw new Error(`${sim.id}: «${id}» no tiene medición de inferencia`);
  }
  const { hechos, ...resto } = V;
  // la parte B: el PoE (los dos switches, la clase y la cámara) y el NVR, de los hechos de content/equipos/vision.json
  const HE = Object.fromEntries((equipos.vision ? equipos.vision.hechos : []).map((h) => [h.id, h]));
  const ne = (ref, donde) => numeroRef(HE, ref, `${sim.id}.vision.${donde}`);
  const poe = C.poe ? {
    switches: Object.fromEntries(Object.entries(C.poe.switches).map(([k, x]) => [k, { puertos: ne({ hecho: x.hecho, n: 0 }, `poe.${k}`), w: ne({ hecho: x.hecho, n: 1 }, `poe.${k}`), asigna: 'clase', hecho: x.hecho }])),
    clase_w: ne(C.poe.clase, 'poe.clase'), clase_hecho: C.poe.clase, cam_w: ne(C.poe.camara, 'poe.camara'), cam_hecho: C.poe.camara.hecho,
  } : null;
  const nvr = C.nvr ? { canales: ne({ hecho: C.nvr.hecho, n: 0 }, 'nvr'), mbps: ne({ hecho: C.nvr.hecho, n: 1 }, 'nvr'), bahias: ne({ hecho: C.nvr.hecho, n: 2 }, 'nvr'), tb_disco: ne({ hecho: C.nvr.hecho, n: 3 }, 'nvr'), hecho: C.nvr.hecho } : null;
  return {
    ...resto, equipos: Object.fromEntries(C.equipos.map((id) => [id, V.equipos[id]])), orden: C.equipos,
    max_gpus: C.max_gpus, por_4u: C.por_4u || 4, camaras_max: C.camaras_max, poe, nvr,
    inicial: { ...C.inicial, latencia_ms: C.latencia_ms, grabar: true }, fallas: C.fallas, metas: C.metas,
  };
}

// «¿Qué servidor necesito?», fase 5: content/calculadora/vlm-audio-afinar.json → los números de motor/vlm.mjs,
// motor/audio.mjs y motor/afinar.mjs, y los extras residentes (sección 3.2). Cada número sale de un hecho de ese archivo,
// de una ficha de los casos o de gpus.json; falla si alguno no existe o no trae el número.
export function datosTareas5(J, { fichas, gpus, H: HC, resolver }) {
  const H = Object.fromEntries(J.hechos.map((h) => [h.id, h]));
  const nums = (id, donde) => {
    if (!H[id]) throw new Error(`tareas5.${donde}: el hecho «${id}» no existe`);
    const v = String(H[id].valor).replace(/(\d),(?=\d{3})/g, '$1').match(/-?\d+(?:\.\d+)?/g);
    if (!v) throw new Error(`tareas5.${donde}: «${id}» no trae números`);
    return v.map(Number);
  };
  const url = (id) => (H[id] || {}).fuente || null;
  const ficha = (ref, donde) => {
    const F = fichas[ref.ficha];
    if (!F || !F[ref.hecho]) throw new Error(`tareas5.${donde}: la ficha «${ref.ficha}» no tiene «${ref.hecho}»`);
    return numeroRef(F, ref.tras !== undefined ? { hecho: ref.hecho, tras: ref.tras } : ref.hecho, `tareas5.${donde}`);
  };
  const gpu = (id) => { const g = gpus.gpus.find((x) => x.id === id); if (!g) throw new Error(`tareas5: la GPU «${id}» no está en gpus.json`); return { bw: g.ancho_banda_gbs, F: g.fp16_tflops_denso, id }; };
  // VLM: cómo parte una imagen cada familia y el encoder de visión
  const V = J.vlm;
  const vlmModelos = Object.fromEntries(Object.entries(V.modelos).map(([id, m]) => {
    const p = nums(m.pre, `vlm.${id}.pre`), v = nums(m.vit, `vlm.${id}.vit`);
    const pre = m.familia === 'gemma' ? { tokens: p[0], patch: p[1], pool: p[2] } : { patch: p[0], merge: p[1], min_px: p[2], max_px: p[3] };
    return [id, { id, familia: m.familia, pre, vit: { capas: v[0], h: v[1], i: v[2], cabezas: v[3] }, ctx: nums(m.ctx, `vlm.${id}.ctx`)[0], hechos: { pre: m.pre, vit: m.vit, ctx: m.ctx } }];
  }));
  // Gemma 4 31B como modelo de lenguaje: las entradas de la herramienta de sizing de su config.json
  const G = J.gemma4, gp = nums(G.params, 'gemma4.params'), ga = nums(G.atencion, 'gemma4.atencion'), gw = nums(G.ventana, 'gemma4.ventana');
  const gemma4 = {
    id: 'gemma4', solo_vlm: true, moe: false, api: null, jetson: null, caja: null, tp: null,
    sizing: { P: gp[0], A: gp[0], Et: (gp[1] * gp[2]) / 1e9, L: ga[0], g: ga[1], d: ga[2], q: ga[3], bits: resolver(G.bits, 'gemma4.bits').valor },
    ventana: { L: gw[0], w: gw[1], g: gw[2], d: gw[3], hecho: G.ventana },
    fuente: { tipo: 'hecho', hecho: G.params, url: url(G.params) },
  };
  // audio: la banda de Whisper (de la A100) y la de pyannote (de la H100), la CPU y el precio por minuto
  const A = J.audio, cpu = nums(A.cpu, 'audio.cpu');
  const fF = (ref) => ({ tipo: 'ficha', ficha: ref.ficha, hecho: ref.hecho });
  const audio = {
    rtfx_a100: ficha(A.rtfx_a100, 'audio.rtfx_a100'), a100: gpu(A.a100), h100: gpu(A.h100),
    diar_h100_s: ficha(A.diar_h100_s, 'audio.diar'), whisper_gb: ficha(A.whisper_gb, 'audio.whisper'),
    precio_min: ficha(A.precio_min, 'audio.precio'), cpu: { audio_s: cpu[0], s: cpu[1], s_lote: cpu[2] }, dias_mes: ficha(A.dias_mes, 'audio.dias_mes'),
    fuentes: { rtfx_a100: fF(A.rtfx_a100), diar_h100_s: fF(A.diar_h100_s), whisper_gb: fF(A.whisper_gb), precio_min: fF(A.precio_min), cpu: { tipo: 'hecho', hecho: A.cpu, url: url(A.cpu) } },
  };
  // afinar: NF4, Adam, activaciones y las medidas de las capas de cada modelo
  const LJ = J.lora, act = nums(LJ.activaciones, 'lora.act'), nf4 = nums(LJ.nf4, 'lora.nf4');
  const lora = {
    nf4_bits: nf4[0] + nf4[1], adam: nums(LJ.adam, 'lora.adam')[0], act,
    modelos: Object.fromEntries(Object.entries(LJ.modelos).map(([id, h]) => { const c = nums(h, `lora.${id}`); return [id, { h: c[0], i: c[1], L: c[2], q: c[3], kv: c[4], d: c[5], V: c[6], hecho: h }]; })),
    hibridos: LJ.hibridos,
    hechos: { nf4: LJ.nf4, adam: LJ.adam, act: LJ.activaciones, lora: LJ.lora, flops: LJ.flops, sin_lm_head: LJ.sin_lm_head },
    urls: Object.fromEntries(J.hechos.map((h) => [h.id, h.fuente || null])),
  };
  // los extras residentes: embeddings y reranker (el cruce del gobierno), Whisper (la clínica) y un detector (supuesto)
  const X = J.extras;
  if (!HC[X.embed.hecho]) throw new Error(`tareas5.extras: la calculadora no tiene «${X.embed.hecho}»`);
  const extras = {
    embed: { gb: numeroDe(HC[X.embed.hecho]), fuente: { tipo: 'hecho', hecho: X.embed.hecho, url: HC[X.embed.hecho].fuente || null } },
    whisper: { gb: ficha(X.whisper, 'extras.whisper'), fuente: fF(X.whisper) },
    detector: { gb: X.detector.gb, fuente: { tipo: 'supuesto', porque: X.detector.supuesto } },
  };
  return {
    vlm: { modelos: vlmModelos, hoja: nums(V.hoja, 'vlm.hoja'), hoja_hecho: V.hoja, flops_hecho: V.flops, urls: Object.fromEntries(J.hechos.map((h) => [h.id, h.fuente || null])) },
    gemma4, audio, lora, extras,
    hechos: J.hechos.map((h) => ({ id: h.id, valor: h.valor, unidad: h.unidad || '', fuente: h.fuente || null, consultado: h.consultado || null })),
    revisado: J.revisado,
  };
}

// «¿Qué servidor necesito?» (la calculadora, docs/plan-calculadora-servidor.md): hornea en un solo objeto (un JSON que
// el navegador carga) todo lo que necesita motor/dimensionar.mjs, sin node:fs: las preguntas con su valor típico ya
// resuelto y su fuente, el catálogo de modelos con las entradas de la herramienta de sizing, las tablas de cada escalón
// (los mismos datosX() de sus simuladores), las calculadoras de IA Privada que evalúa y los 6 casos como respuestas.
// Un valor con «de» sale de su fuente (falla si no existe); uno con «supuesto» va tal cual y lo dice.
export function datosCalculadora(C, { datos, equipos, simuladores, fichas, casos }, { datosCuarto: _dc, EL } = {}) {
  // los hechos de la calculadora y los de la fase 5 (un típico puede nombrar cualquiera de los dos)
  const H = Object.fromEntries([...C.hechos, ...json('content', 'calculadora', 'vlm-audio-afinar.json').hechos].map((h) => [h.id, h]));
  const calcs = { ...datos.calculadoras };
  const spec = (id) => { if (!calcs[id]) calcs[id] = json('content', 'datos', 'calculadoras', `${id}.json`); return calcs[id]; };
  const simDe = (id) => { const s = simuladores.find((x) => x.id === id); if (!s) throw new Error(`calculadora: el simulador «${id}» no existe`); return s; };
  const sizingDe = (sim, opcion) => { const o = simDe(sim).servir.opciones.find((x) => x.id === opcion); if (!o || !o.sizing) throw new Error(`calculadora: «${sim}» no tiene la opción «${opcion}» con sizing`); return idsDe(o.sizing); };
  // un «de» → { valor, fuente }
  const resolver = (de, donde) => {
    let valor, fuente;
    if (de.ficha) {
      const F = fichas[de.ficha] || (de.ficha === 'despacho' ? Object.fromEntries(json('content', 'datos', 'despacho.json').hechos.map((h) => [h.id, h])) : null);
      if (!F || !F[de.hecho]) throw new Error(`${donde}: la ficha «${de.ficha}» no tiene «${de.hecho}»`);
      const ref = de.tras !== undefined ? { hecho: de.hecho, tras: de.tras } : de.n !== undefined ? { hecho: de.hecho, n: de.n } : de.hecho;
      valor = /\d/.test(String(F[de.hecho].valor)) ? numeroRef(F, ref, donde) : String(F[de.hecho].valor);
      fuente = { tipo: 'ficha', ficha: de.ficha, hecho: de.hecho };
    } else if (de.hecho) {
      if (!H[de.hecho]) throw new Error(`${donde}: la calculadora no tiene el hecho «${de.hecho}»`);
      valor = numeroRef(H, de.tras !== undefined ? { hecho: de.hecho, tras: de.tras } : de.n !== undefined ? { hecho: de.hecho, n: de.n } : de.hecho, donde);
      fuente = { tipo: 'hecho', hecho: de.hecho, url: H[de.hecho].fuente || null };
    } else if (de.calc) {
      const x = spec(de.calc).entradas.find((e) => e.id === de.entrada);
      if (!x) throw new Error(`${donde}: la calculadora «${de.calc}» no tiene la entrada «${de.entrada}»`);
      valor = x.valor; fuente = { tipo: 'calculadora', calc: de.calc, entrada: de.entrada };
    } else if (de.sizing) {
      const v = sizingDe(de.sizing, de.opcion);
      if (v[de.id] === undefined) throw new Error(`${donde}: la opción ${de.opcion} de «${de.sizing}» no trae «${de.id}»`);
      valor = v[de.id]; fuente = { tipo: 'sizing', sim: de.sizing, opcion: de.opcion, id: de.id };
    } else throw new Error(`${donde}: «de» sin fuente`);
    if (de.entre) { const d = resolver(de.entre, donde); valor = valor / d.valor; fuente = { ...fuente, entre: d.fuente }; }
    return { valor, fuente };
  };
  // una pregunta: su valor típico y su fuente (o su supuesto)
  const pregunta = (q, donde) => {
    const x = { ...q };
    delete x.de;
    if (q.de) { const r = resolver(q.de, `${donde}.${q.id}`); x.fuente = r.fuente; if (q.tipo === 'numero') x.tipico = r.valor; }
    else if (q.supuesto) x.fuente = { tipo: 'supuesto', porque: q.supuesto };
    else throw new Error(`${donde}.${q.id}: el valor típico no tiene fuente ni dice «supuesto»`);
    if (q.de && q.tipo !== 'numero' && x.tipico === undefined) throw new Error(`${donde}.${q.id}: una opción con fuente necesita su «tipico»`);
    return x;
  };
  const tareas = Object.fromEntries(Object.entries(C.tareas).map(([t, qs]) => [t, qs.map((q) => pregunta(q, `tareas.${t}`))]));
  const comunes = C.comunes.map((q) => pregunta(q, 'comunes'));
  // el típico de una común que cambia con la tarea (C.sobre): { tarea: { id: pregunta } }
  const sobre = Object.fromEntries(Object.entries(C.sobre || {}).map(([t, qs]) => [t, Object.fromEntries(qs.map((q) => {
    if (!comunes.some((c) => c.id === q.id)) throw new Error(`calculadora.sobre.${t}: «${q.id}» no es una pregunta común`);
    return [q.id, pregunta(q, `sobre.${t}`)];
  }))]));

  // los modelos: las entradas de la herramienta de sizing (P, A, Et, L, g, d, q, bits y programa), de su preajuste, de la
  // opción de un caso o del config.json del 405B de «La escala»; el precio por token de su API (si hay)
  const presets = spec('sizing').preajustes.find((p) => p.opciones).opciones;
  const sc = simDe('el-cuarto'), es = simDe('la-escala');
  const DS = datosEscala(es, datos, hechosDe(es, equipos, simuladores), datosCuarto(sc, equipos[sc.equipo], EL));
  const modelos = Object.fromEntries(C.modelos.map((m) => {
    let s, fuente;
    if (m.sizing) { const o = presets.find((x) => x.label === m.sizing); if (!o) throw new Error(`calculadora: «${m.sizing}» no es un modelo de la herramienta de sizing`); s = { ...o.valores, bits: resolver(m.bits, `modelos.${m.id}.bits`).valor }; fuente = { tipo: 'calculadora', calc: 'sizing', preajuste: m.sizing }; }
    else if (m.sizing_de) { const v = sizingDe(m.sizing_de.sim, m.sizing_de.opcion); s = Object.fromEntries(['P', 'A', 'Et', 'L', 'g', 'd', 'q', 'bits', 'prog'].filter((k) => v[k] !== undefined).map((k) => [k, v[k]])); fuente = { tipo: 'sizing', sim: m.sizing_de.sim, opcion: m.sizing_de.opcion }; }
    else if (m.escala_de) { const e = DS.modelos[m.escala_de].mem; s = { P: e.P, A: e.P, Et: e.Et, L: e.L, g: e.g, d: e.d, q: e.q, bits: e.bits }; fuente = { tipo: 'simulador', sim: 'la-escala', modelo: m.escala_de }; }
    const api = m.api ? (() => { const [pi, po] = String(H[m.api].valor).match(/\d+(?:\.\d+)?/g).map(Number); return { id: m.api, pi, po, url: H[m.api].fuente }; })() : null;
    // el tensor parallel: el ancho y las capas que hacen all-reduce (todas, no solo las que guardan KV)
    const tp = m.tp ? { h: numeroRef(H, { hecho: m.tp, n: 0 }, `modelos.${m.id}.tp`), L: numeroRef(H, { hecho: m.tp, n: 1 }, `modelos.${m.id}.tp`), hecho: m.tp }
      : m.tp_de ? { h: DS.modelos[m.tp_de].com.h, L: DS.modelos[m.tp_de].com.L, sim: 'la-escala' } : null;
    return [m.id, { id: m.id, sizing: s, fuente, jetson: m.jetson || null, caja: m.caja || null, moe: !!m.moe, api, tp }];
  }));
  // fase 5: VLM, audio, afinar y los extras (content/calculadora/vlm-audio-afinar.json); Gemma 4 31B entra como modelo
  // solo para preguntarle a imágenes
  const T5 = datosTareas5(json('content', 'calculadora', 'vlm-audio-afinar.json'), { fichas, gpus: datos.gpus, H, resolver });
  modelos.gemma4 = T5.gemma4;
  for (const id of Object.keys(T5.vlm.modelos)) if (!modelos[id]) throw new Error(`calculadora: el modelo de visión «${id}» no está en los modelos`);

  // las GPUs de los escalones con GPU (lo que la herramienta de sizing y la de costo leen de gpus.json)
  const WS = C.workstation, ws = simDe('workstation');
  const taller = datosTaller(ws, equipos[ws.equipo], datos, hechosDe(ws, equipos, simuladores));
  const VJ = json('content', 'calculadora', 'vision.json');
  const idsGpu = new Set([...Object.values(VJ.equipos).map((e) => e.gpu).filter(Boolean), ...C.cuatro_u.gpus, ...Object.values(datosCaja(equipos['tu-compu'], datos.gpus).equipos).map((e) => e.gpu).filter(Boolean), DS.b200 && simDe('la-escala').escala.gpu, ...Object.values(WS.base_gpu), ...Object.values(taller.tarjetas).map((t) => t.gpu).filter(Boolean)]);
  const gpus = { ...datos.gpus, gpus: datos.gpus.gpus.filter((g) => idsGpu.has(g.id)) };
  // la renta más barata confirmada de cada GPU (content/casos.json); las que no están ahí, la de gpus.json
  const HC = Object.fromEntries(casos.hechos.map((h) => [h.id, h]));
  const renta = Object.fromEntries([...idsGpu].map((id) => {
    if (casos.renta[id]) { const h = HC[casos.renta[id][0]]; return [id, { usd_h: numeroDe(h), hecho: h.id, url: h.fuente }]; }
    const g = gpus.gpus.find((x) => x.id === id), r = (g.nube || []).filter((x) => x.usd_gpu_hora > 0).sort((a, b) => a.usd_gpu_hora - b.usd_gpu_hora)[0];
    return [id, r ? { usd_h: r.usd_gpu_hora, hecho: null, url: (r.fuente && r.fuente.url) || r.fuente || null } : null];
  }));
  // el enlace entre las tarjetas del 4U: la generación de PCIe de su «interconexion» (gpus.json) por lo que da un carril
  // en la torre (sus hechos), por sentido, × 16 carriles
  const enlace4u = Object.fromEntries(C.cuatro_u.gpus.map((id) => {
    const g = gpus.gpus.find((x) => x.id === id), m = String(g.interconexion || '').match(/Gen(\d)\s*x16/);
    const e = m && taller.enlaces[`g${m[1]}x16`];
    if (!e) throw new Error(`calculadora.cuatro_u: «${id}» no dice su PCIe (Gen N x16) en gpus.json`);
    return [id, { gbs: e, gen: Number(m[1]), x: 16 }];
  }));
  const tallerSin = { ...taller }; delete tallerSin.calc;
  const escalaSin = { ...DS }; delete escalaSin.calc;
  const fs = simDe('fila-de-racks');
  const fila = datosFila(fs, datos, Object.fromEntries([...(equipos[fs.equipo]?.hechos || []), ...hechosDe(fs, equipos, simuladores), ...(fs.hechos || [])].map((h) => [h.id, h])), { estatico: null_estatico });
  const DE = datosEnchufar(equipos.enchufalo);
  // el lote de la noche: la banda de RTFx de cada GPU (la ficha de la financiera) y el presupuesto de tokens por paso
  const fin = simDe('caso-financiera'), FF = fichas[fin.ficha];
  const rtfx = Object.fromEntries(Object.entries(fin.servir.lote.rtfx).map(([g, refs]) => [g, refs.map((r) => numeroRef(FF, r, `calculadora.rtfx.${g}`))]));
  const presupuesto = numeroRef(HC, 'presupuesto', 'calculadora.presupuesto');

  // los 6 casos como respuestas: la opción de la herramienta de sizing del caso (sus entradas tal cual) más su ficha
  const casosR = Object.fromEntries(Object.entries(C.casos).map(([id, c]) => {
    const F = fichas[id] || Object.fromEntries(json('content', 'datos', 'despacho.json').hechos.map((h) => [h.id, h]));
    const r = { tarea: c.tarea, modelo: c.modelo, salir: c.salir, caida: c.caida, lugar: c.lugar, tu_compu: 'ninguna' };
    if (c.modo) r.modo = c.modo;
    const conSizing = (op, rr) => {
      const v = sizingDe(c.sim, op);
      Object.assign(rr, { entrada: v.Np, salida: v.No, horas: v.h, pico: v.pk, vel_meta: v.v });
      if (rr.tarea === 'documentos') rr.docs_dia = v.U * v.r; else Object.assign(rr, { personas: v.U, preguntas_dia: v.r });
      rr.programa_gb = v.prog ?? spec('sizing').entradas.find((e) => e.id === 'prog').valor;
      return rr;
    };
    if (c.sizing) conSizing(c.sizing, r);
    for (const [k, ref] of Object.entries(c.de || {})) r[k] = numeroRef(F, ref, `calculadora.casos.${id}.${k}`);
    const fichaOps = (l) => l.map((o) => ({ gpu: o.gpu, copias: o.copias, hecho: o.hecho }));
    const out = { respuestas: r, sim: c.sim, ficha: fichaOps(c.ficha) };
    if (c.chico) out.chico = { respuestas: conSizing(c.chico.sizing, { ...r, modelo: c.chico.modelo }), ficha: fichaOps(c.chico.ficha) };
    if (c.p95) out.p95 = c.p95.map((p) => ({ gpu: p.gpu, copias: p.copias, ...Object.fromEntries(['azar', 'fila', 'caida'].filter((k) => p[k]).map((k) => [k, numeroRef(F, p[k], `calculadora.casos.${id}.p95`)])) }));
    if (c.ventana) out.ventana = c.ventana.map((v) => ({ gpu: v.gpu, copias: v.copias, normal: numeroRef(F, { hecho: 'opciones_ventana', tras: v.tras }, 'ventana'), pico: numeroRef(F, { hecho: 'opciones_ventana', tras: `${v.tras}${numeroRef(F, { hecho: 'opciones_ventana', tras: v.tras }, 'ventana')} / ` }, 'ventana') }));
    return [id, out];
  }));

  const res = (de, d) => resolver(de, d).valor;
  return {
    comunes, sobre, tareas, modelos, escalones: C.escalones,
    calc: { sizing: spec('sizing'), velocidad: spec('velocidad'), tco: spec('tco'), com: spec('varias-gpus-comunicacion'), indice: spec('rag-privado-indice'), ingesta: spec('rag-privado-ingesta'), agentes: spec('agentes-costo'), p95: spec('pruebas-carga-p95') },
    gpus, renta,
    jetson: datosCorrer(equipos.jetson),
    compu: datosCaja(equipos['tu-compu'], datos.gpus),
    unificada: datosCaja(equipos['memoria-unificada'], datos.gpus),
    taller: tallerSin, workstation: { max: WS.max, base_gpu: WS.base_gpu },
    cuatro_u: { gpus: C.cuatro_u.gpus, max: C.cuatro_u.max, tp: C.cuatro_u.tp || [], enlace: enlace4u, chasis_usd: res(C.cuatro_u.chasis, 'cuatro_u.chasis'), resto_w: DE.resto_w, fp: DE.fp, regla: DE.regla, pared: { v: DE.instalaciones.pared.v, breaker: DE.instalaciones.pared.circuitos[0].breaker } },
    escala: escalaSin,
    fila: { nodos: fila.nodos, por_rack: fila.por_rack, gpus_nodo: fila.gpus_nodo, nodo_w: fila.nodo_w, rieles: fila.rieles },
    lote: { rtfx, presupuesto, semilla: fin.servir.semilla ?? 7 },
    margen: res(C.margen, 'margen') / 100,
    piloto: { horas: res(C.piloto.horas, 'piloto.horas'), dias_mes: res(C.piloto.dias_mes, 'piloto.dias_mes'), dojo: C.dojo },
    casos: casosR,
    hechos: [...C.hechos.map((h) => ({ id: h.id, valor: h.valor, unidad: h.unidad || '', fuente: h.fuente || null })), ...T5.hechos],
    // visión en cámaras (fase 3): sus propios hechos, en content/calculadora/vision.json
    vision: datosVision(VJ, { equipos, gpus: datos.gpus }),
    // fase 5: VLM, audio por lote, afinar y los extras residentes
    vlm: T5.vlm, audio: T5.audio, lora: T5.lora, extras: T5.extras,
    // fase 7: la guía (content/calculadora/guia.json): el índice de lo verificado y los números de las pruebas
    guia: datosGuia(json('content', 'calculadora', 'guia.json'), { datos, equipos, simuladores, DE, resolver }),
    // la fecha de los datos (la memoria de cálculo la imprime): la revisión más reciente de la calculadora y de los casos
    revisado: [C.revisado, casos.revisado, T5.revisado].filter(Boolean).map((x) => String(x).slice(0, 10)).sort().pop(),
    // «Corre tu modelo» (docs/plan-corre-tu-modelo.md, fase 1): el catálogo de modelos y los equipos arriba del DGX B200
    tu_modelo: (() => {
      const MJ = json('content', 'calculadora', 'modelos.json');
      const tm = datosTuModelo(MJ, json('content', 'calculadora', 'gigantes.json'), { gpus: datos.gpus });
      // fase 2: las preguntas del camino «modelo» (con su típico y su fuente, como las de las tareas) y las specs nuevas
      tm.preguntas = (MJ.preguntas || []).map((q) => pregunta(q, 'tu_modelo.preguntas'));
      tm.calc = Object.fromEntries(['kv-capas', 'moe-leido', 'tiempo-fijo', 'pp', 'ep', 'sizing-modelo'].map((id) => [id, json('content', 'calculadora', 'calc', `${id}.json`)]));
      return tm;
    })(),
  };
}

// «Corre tu modelo», fase 1: el catálogo (content/calculadora/modelos.json) y los gigantes (gigantes.json), resueltos
// contra sus hechos. La ficha de cada modelo sale de leer su config.json (la copia en content/calculadora/configs/) con
// motor/ficha.mjs: el mismo lector que usa quien pega el suyo. Falla si un hecho nombrado no existe, si un número no se
// lee o si el conteo no reconoce la familia de un modelo del catálogo.
export function datosTuModelo(M, G, { gpus }) {
  const HM = Object.fromEntries(M.hechos.map((h) => [h.id, h]));
  const HG = Object.fromEntries(G.hechos.map((h) => [h.id, h]));
  const de = (H, id, donde) => { if (!H[id]) throw new Error(`${donde}: el hecho «${id}» no existe`); return H[id]; };
  const fuente = (h) => ({ url: h.fuente || null, fecha: String(h.revisado || h.consultado || '').slice(0, 10) || null });
  const num = (H, id, donde) => numeroDe(de(H, id, donde));
  const modelos = M.modelos.map((m) => {
    const d = `modelos.json → ${m.id}`;
    const raw = json('content', 'calculadora', m.config.archivo);
    const P = num(HM, m.total, d) * 1e9, A = m.activos ? num(HM, m.activos, d) * 1e9 : null;
    const hc = de(HM, m.config.hecho, d), ck = m.checkpoint ? de(HM, m.checkpoint, d) : null;
    // el cruce: con el conteo del checkpoint si lo hay (exacto), si no con la model card (a veces redondeada: «~1T»)
    const f = fichaDeConfig(raw, { declarado: ck ? numeroDe(ck) : P });
    if (!f.reconocida) throw new Error(`${d}: el lector no reconoce su config.json (${f.porque})`);
    const formatos = m.formatos.map((x) => {
      const h = de(HM, x.hecho, `${d}.formatos`);
      return { id: x.id, bits: x.bits, gb: numeroDe(h), repo: x.repo, nativo: !!x.nativo, ...fuente(h) };
    });
    const lic = de(HM, m.licencia, d);
    const api = m.api ? (() => { const h = de(HM, m.api, d); const v = String(h.valor).match(/-?\d+(?:\.\d+)?/g).map(Number); return { entrada: v[0], salida: v[1], proveedor: m.api_proveedor, ...fuente(h) }; })() : null;
    const ctx = m.contexto ? de(HM, m.contexto, d) : null;
    return {
      id: m.id, nombre: m.nombre, repo: m.repo, en_calculadora: !!m.en_calculadora,
      ficha: {
        familia: f.familia, nombre_familia: f.nombre_familia, campos: f.campos, formato: f.formato,
        P: f.P, A: f.A, E: f.E, partes: f.partes, moe: f.moe, grupos_kv: f.grupos_kv, cruce: f.cruce, avisos: f.avisos,
        config: fuente(hc),
      },
      declarado: { P, A, aprox: !!m.aprox, ...fuente(de(HM, m.total, d)) },
      checkpoint: ck ? { P: numeroDe(ck), ...fuente(ck) } : null,
      formatos,
      contexto: ctx ? { tokens: numeroDe(ctx), ...fuente(ctx) } : null,
      licencia: { nombre: lic.valor, condiciones: !!m.licencia_condiciones, ...fuente(lic) },
      api,
      publicado: m.publicado ? String(de(HM, m.publicado, d).valor) : null,
    };
  });
  return { revisado: String(M.revisado).slice(0, 10), modelos, gigantes: datosGigantes(G, { HG, de, fuente, num, gpus }) };
}

// los equipos arriba del DGX B200, los cables, lo que soporta cada motor, las recetas, las mediciones y la renta
function datosGigantes(G, { HG, de, fuente, num, gpus }) {
  const gpu = (id) => { const x = (Array.isArray(gpus) ? gpus : gpus.gpus).find((g) => g.id === id); return x || null; };
  const valor = (id, d) => (id === null || id === undefined ? null : { valor: num(HG, id, d), ...fuente(de(HG, id, d)) });
  const equipos = G.equipos.map((e) => {
    const d = `gigantes.json → ${e.id}`;
    const g = e.gpu_sensei ? gpu(e.gpu_sensei) : null;
    if (e.gpu_sensei && !g) throw new Error(`${d}: la GPU «${e.gpu_sensei}» no está en gpus.json`);
    return {
      id: e.id, nombre: e.nombre, gpu: e.gpu, gpus: e.gpus, servidores: e.servidores || 1, servidores_max: e.servidores_max || e.servidores || 1, enfriamiento: e.enfriamiento ?? null, escalon: e.escalon, nota: e.nota || null,
      memoria_gpu_gb: valor(e.memoria_gpu_gb, d), ancho_banda_gbs: valor(e.ancho_banda_gbs, d), tflops_fp8: valor(e.tflops_fp8, d),
      nvlink_gbs: valor(e.nvlink_gbs, d), red_gbps: valor(e.red_gbps, d), kw: valor(e.kw, d), u: e.u ?? null,
      precio_usd: valor(e.precio_usd, d), sin_dato: e.sin_dato || [], gpu_sensei: e.gpu_sensei || null,
    };
  });
  const cables = G.cables.map((c) => ({ id: c.id, nombre: c.nombre, gbps: valor(c.gbps, `cables.${c.id}`), sentido: c.sentido }));
  const motores = Object.fromEntries(Object.entries(G.motores).map(([m, x]) => [m, Object.fromEntries(Object.entries(x).map(([k, v]) => [k, { ...v, ...fuente(de(HG, v.hecho, `motores.${m}.${k}`)) }]))]));
  const recetas = G.recetas.map((r) => ({ ...r, ...fuente(de(HG, r.hecho, `recetas.${r.modelo}`)) }));
  const mediciones = G.mediciones.map((x) => ({ ...x, valor: num(HG, x.hecho, `mediciones.${x.id}`), ...fuente(de(HG, x.hecho, `mediciones.${x.id}`)) }));
  const renta = G.renta.map((x) => { const h = de(HG, x.hecho, `renta.${x.id}`); const v = String(h.valor).replace(/(\d),(?=\d{3})/g, '$1').match(/\d+(?:\.\d+)?/g).map(Number); return { ...x, min: Math.min(...v), max: Math.max(...v), ...fuente(h) }; });
  // fase 2: la medición que ajusta el costo fijo del MoE, y el estado de las capas lineales que sí tiene fuente
  if (G.ajuste && !mediciones.some((m) => m.id === G.ajuste.t_fijo.medicion && m.cruce)) throw new Error(`gigantes.json → ajuste: la medición «${G.ajuste.t_fijo.medicion}» no existe o no tiene «cruce»`);
  const estados = Object.fromEntries(Object.entries(G.estados || {}).filter(([k]) => k !== 'nota').map(([m, tipos]) => [m, Object.fromEntries(Object.entries(tipos).map(([t, x]) => [t, { bytes: num(HG, x.hecho, `estados.${m}.${t}`), hecho: x.hecho, ...fuente(de(HG, x.hecho, `estados.${m}.${t}`)) }]))]));
  return { equipos, cables, motores, recetas, mediciones, renta, sin_dato: G.sin_dato || [], ajuste: G.ajuste || null, estados };
}
// La guía de la calculadora (fase 7): lo que motor/guia.mjs necesita, sin copiar números. Los precios de las Jetson (sus
// hechos), los servidores armados de equipos.json (de Sensei) con su fecha, las dos fuentes del 4U y los circuitos A y B
// de «Enchúfalo», el UPS de «El cuarto» (su tabla de autonomía y cuándo apaga el programa), las fuentes del DGX B200 de
// «La fila de racks» y los parámetros de la prueba de carga de la ficha del despacho.
export function datosGuia(G, { datos, equipos, simuladores, DE, resolver }) {
  const simDe = (id) => simuladores.find((x) => x.id === id);
  for (const lista of Object.values(G.armado)) for (const a of lista) if (!simDe(a.sim)) throw new Error(`guia.armado: el simulador «${a.sim}» no existe`);
  // las Jetson: el precio de su hecho (<id>_precio) y la fecha de revisión del archivo
  const J = equipos.jetson, HJ = Object.fromEntries(J.hechos.map((h) => [h.id, h]));
  const jetson = Object.fromEntries(['nano', 'nx', 'agx', 'thor'].map((id) => {
    const h = HJ[`${id}_precio`];
    if (!h) throw new Error(`guia: la Jetson «${id}» no tiene «${id}_precio»`);
    return [id, { usd: numeroDe(h), hecho: h.id, fuente: { url: h.fuente, fecha: String(h.revisado || J.revisado).slice(0, 10) } }];
  }));
  // los servidores armados (equipos.json): nombre, GPU, tarjetas, precio, enlace y fecha
  const S = Object.fromEntries(json('content', 'datos', 'equipos.json').servidores.map((s) => [s.id, s]));
  const serv = (id) => { const s = S[id]; if (!s) throw new Error(`guia.integradores: «${id}» no está en equipos.json`); return { id, nombre: s.nombre, gpu: s.gpu_id, gpus: s.gpus, usd: s.compra_usd, fuente: { url: s.fuente.url, fecha: s.fuente.consultado } }; };
  const integradores = G.integradores.ids.map(serv);
  const chasis = serv(G.integradores.chasis).fuente;
  // las dos fuentes del 4U (cada una a 220 V) y los circuitos A y B de 220 V de «Enchúfalo»
  const ab = DE.instalaciones.ab220;
  if (!ab || ab.circuitos.length !== 2) throw new Error('guia: «Enchúfalo» no tiene la instalación ab220 con dos circuitos');
  // el UPS de «El cuarto»
  const C = simDe('el-cuarto'), HC = Object.fromEntries(C.hechos.map((h) => [h.id, h]));
  const ups = { tabla: HC[C.cuarto.ups.tabla].puntos.map(([w, m]) => [w, m]).sort((a, b) => a[0] - b[0]), apagar_min: numeroDe(HC[C.cuarto.ups.apagar]), w: numeroDe(HC.ups_w), url: HC[C.cuarto.ups.tabla].fuente };
  // las fuentes del DGX B200 (la fila de racks): cuántas, el tope de cada GPU con la mitad, con cuántos cordones se apaga
  const HF = Object.fromEntries(equipos.fila.hechos.map((h) => [h.id, h]));
  const dgx = { psus: numeroDe(HF.pod_dgx_psu_cantidad), gpu_w_mitad: numeroDe(HF.pod_dgx_psu_pierde_2_3), apaga: numeroDe(HF.pod_psu_apaga), url: HF.pod_dgx_psu_pierde_2_3.fuente };
  // «Corre tu modelo» (fase 4): cargar los pesos, con los caminos de «El DGX por dentro» (motor/caminos.mjs, el mismo
  // de «Mueve los datos»): el tramo más angosto desde los U.2 en RAID 0 con GPUDirect Storage y desde el almacenamiento
  // de red, en GB/s. Son los del DGX B200: el DGX B300 no tiene esos números con fuente (se dice en la prueba)
  const SD = simDe('dgx-por-dentro');
  const HD = Object.fromEntries([...equipos[SD.equipo].hechos, ...hechosDe(SD, equipos, simuladores), ...(SD.hechos || [])].map((h) => [h.id, h]));
  const DC = datosCaminos(SD, datos, HD, { estatico: null_estatico });
  const DC1 = { ...DC, modelos: { uno: { params: 1, bytes_param: 1 } } };
  const via = (origen) => CM.cargar(DC1, { viaje: 'cargar', modelo: 'uno', origen, gds: 'si', falla: 'ninguna' });
  const fuenteH = (id) => ({ hecho: id, url: HD[id].fuente, fecha: String(HD[id].revisado || '').slice(0, 10) || null });
  const carga = { u2_gbs: via('u2').cuello_gbs, red_gbs: via('red').cuello_gbs, u2: fuenteH('dgx_u2_lee'), red: fuenteH('dgx_almacen_bw') };
  // los parámetros de la prueba: de la ficha del despacho, o un supuesto con su porqué
  const prueba = Object.fromEntries(Object.entries(G.prueba).map(([k, v]) => {
    if (v.supuesto) return [k, v.valor];
    return [k, resolver(v, `guia.prueba.${k}`).valor];
  }));
  const fuentes = Object.fromEntries(Object.entries(G.prueba).map(([k, v]) => [k, v.supuesto ? { tipo: 'supuesto', porque: v.supuesto } : { tipo: 'ficha', ficha: v.ficha, hecho: v.hecho }]));
  return {
    revisado: G.revisado, armado: G.armado, dojo: G.dojo, dojo_por: G.dojo_por, docs: G.docs,
    jetson, integradores, chasis, ups, dgx, carga, prueba, prueba_fuentes: fuentes,
    ab: { v: ab.v, breaker: ab.circuitos[0].breaker, fuente_w: DE.fuente_w[ab.v], regla: DE.regla, fp: DE.fp, continua_h: DE.continua_h,
      pared: { v: DE.instalaciones.pared.v, breaker: DE.instalaciones.pared.circuitos[0].breaker }, dedicado: { v: DE.instalaciones.ab127.v, breaker: DE.instalaciones.ab127.circuitos[0].breaker } },
  };
}

// (la fila de racks solo aporta sus números de energía y de red: no hace falta su servir)
const null_estatico = () => ({ sizing: { P: 0, blat: 0, bmem: 0, tpre: 0, Np: 0, No: 0, v: 1, W: 0, lam: 0 }, coef: { B: 0, em: 0, Wd: 0, mtok: 0 } });
