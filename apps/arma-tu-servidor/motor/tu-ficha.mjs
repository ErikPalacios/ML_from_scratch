// «Corre tu modelo», fase 3 (docs/plan-corre-tu-modelo.md, secciones 4 y 8): la ficha de un modelo que no está en el
// catálogo, para la página y para el enlace permanente. Sin DOM y sin node:: lo usan site/modelo.js y tools/prueba.mjs.
//
//   compacta(ficha, origen)  la ficha que da motor/ficha.mjs (camino 2, «pega su config.json») o fichaAMano() (camino 3)
//                            → un objeto chico, solo números y unos nombres de una lista fija: es lo que viaja en la URL
//                            (el config.json pegado no se guarda ni viaja: se guarda la ficha que salió de él)
//   aUrl(c) / deUrl(texto)   ese objeto ↔ el parámetro «ficha» de la URL (JSON en base64url); deUrl revisa cada campo y
//                            devuelve null con cualquier cosa rara: lo que llega en una URL no es de fiar
//   expandir(c)              → la ficha que entiende motor/modelo.mjs (la misma forma que la de ficha.mjs)
//   fichaAMano(v)            el camino 3: los campos que escribiste → una ficha (P y A los pones tú; la tabla de tokens
//                            y lo que pesan los expertos se cuentan desde la forma)
//
// La prueba que lo amarra (tools/prueba.mjs): la ficha de cada modelo del catálogo, compactada, pasada por la URL y
// expandida, da en el motor el mismo resultado que el catálogo.

// los tipos de capa que guardan KV, con los números de cada uno (en este orden en la URL)
const GRUPOS = {
  completa: ['g', 'd'],
  ventana: ['g', 'd', 'w'],
  mla: ['r', 'rope'],
  dispersa: ['r', 'rope', 'indice_d', 'elige'],
  comprimida: ['d', 'rope', 'razon', 'ventana', 'indice_d'],
  gated_deltanet: ['cabezas', 'dk', 'dv'],
  kda: ['cabezas', 'dk', 'dv'],
  lineal: [],
};
const tipoBase = (t) => (/^comprimida_\d+$/.test(t) ? 'comprimida' : t);
export const TIPOS = Object.keys(GRUPOS);
const CAMPOS = ['capas', 'ancho', 'cabezas', 'kv', 'cabeza', 'vocab', 'contexto'];
const ORIGENES = ['config', 'contado', 'supuesto', 'mano', 'declarado'];
export const TOPE_URL = 4000;          // el parámetro «ficha» más largo que se acepta (una ficha real pesa ≈ 300 caracteres)
const NOMBRE_MAX = 60;

const finito = (x) => typeof x === 'number' && Number.isFinite(x);
const positivo = (x) => finito(x) && x > 0;
const entero = (x) => finito(x) && Number.isInteger(x) && x >= 0;

// ---------------------------------------------------------------- ficha → objeto compacto
export function compacta(f, origen = 'config') {
  const C = f.campos || {};
  const o = {
    v: 1, o: origen === 'mano' ? 'm' : 'c',
    P: f.P, A: f.A, E: f.E, X: (f.partes && f.partes.expertos) || 0,
    L: C.capas.valor, h: C.ancho.valor, q: C.cabezas.valor, g: C.kv ? C.kv.valor : C.cabezas.valor, d: C.cabeza ? C.cabeza.valor : C.ancho.valor / C.cabezas.valor,
    V: C.vocab ? C.vocab.valor : 0, t: C.atada && C.atada.valor ? 1 : 0,
    b: (f.formato && f.formato.bits) || 16,
    k: f.grupos_kv.map((g) => [g.tipo, g.capas, ...GRUPOS[tipoBase(g.tipo)].map((n) => (g[n] === undefined || g[n] === null ? 0 : g[n]))]),
  };
  if (C.contexto) o.c = C.contexto.valor;
  if (f.moe) o.m = [f.moe.expertos, f.moe.por_token, f.moe.compartidos || 0, f.moe.capas_densas || 0];
  // el origen de cada campo que no salió tal cual de su fuente (contado, supuesto) y el de P
  const oc = {};
  for (const id of [...CAMPOS, 'atada']) if (C[id] && C[id].origen && C[id].origen !== (origen === 'mano' ? 'mano' : 'config')) oc[id] = C[id].origen;
  if (Object.keys(oc).length) o.oc = oc;
  if (f.origen_P && f.origen_P !== (origen === 'mano' ? 'mano' : 'contado')) o.op = f.origen_P;
  if (f.familia) o.f = String(f.familia).slice(0, 40);
  return o;
}

// ---------------------------------------------------------------- la URL
const b64 = (s) => {
  const bytes = new TextEncoder().encode(s);
  let bin = '';
  for (const x of bytes) bin += String.fromCharCode(x);
  return btoa(bin).replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, '');
};
const deB64 = (s) => {
  const bin = atob(s.replace(/-/g, '+').replace(/_/g, '/'));
  return new TextDecoder().decode(Uint8Array.from(bin, (ch) => ch.charCodeAt(0)));
};
export const aUrl = (c) => b64(JSON.stringify(c));

// revisa cada campo: números finitos y razonables, tipos de una lista fija, nada más
export function revisar(c) {
  if (!c || typeof c !== 'object' || Array.isArray(c) || c.v !== 1) return null;
  if (!['c', 'm'].includes(c.o)) return null;
  for (const k of ['P', 'A', 'E', 'L', 'h', 'q', 'g', 'd']) if (!positivo(c[k])) return null;
  if (!(c.P < 1e15 && c.A <= c.P * 1.0001 && c.E < c.P)) return null;
  for (const k of ['L', 'h', 'q', 'g']) if (!entero(c[k]) || c[k] > 1e6) return null;
  if (!(finito(c.X) && c.X >= 0 && c.X < c.P)) return null;
  if (!(entero(c.V) && c.V < 1e8) || ![0, 1].includes(c.t) || ![4, 8, 16].includes(c.b)) return null;
  if (c.c !== undefined && !(entero(c.c) && c.c > 0 && c.c <= 1e8)) return null;
  if (c.m !== undefined && !(Array.isArray(c.m) && c.m.length === 4 && c.m.every(entero) && c.m[0] > 0 && c.m[1] > 0 && c.m[1] <= c.m[0] && c.m[3] <= c.L)) return null;
  if (!Array.isArray(c.k) || !c.k.length || c.k.length > 8) return null;
  let capas = 0;
  for (const g of c.k) {
    if (!Array.isArray(g) || typeof g[0] !== 'string') return null;
    const n = GRUPOS[tipoBase(g[0])];
    if (!n || g.length !== n.length + 2 || !entero(g[1]) || g[1] < 1) return null;
    if (tipoBase(g[0]) === 'comprimida' && !/^comprimida_\d{1,5}$/.test(g[0])) return null;
    if (!g.slice(2).every((x) => finito(x) && x >= 0 && x < 1e9)) return null;
    capas += g[1];
  }
  if (capas > c.L) return null;
  if (c.oc !== undefined) {
    if (!c.oc || typeof c.oc !== 'object' || Array.isArray(c.oc)) return null;
    for (const [k, v] of Object.entries(c.oc)) if (![...CAMPOS, 'atada'].includes(k) || !ORIGENES.includes(v)) return null;
  }
  if (c.op !== undefined && !ORIGENES.includes(c.op)) return null;
  if (c.f !== undefined && !(typeof c.f === 'string' && /^[\w.\- ]{1,40}$/.test(c.f))) return null;
  const ok = ['v', 'o', 'P', 'A', 'E', 'X', 'L', 'h', 'q', 'g', 'd', 'V', 't', 'b', 'c', 'm', 'k', 'oc', 'op', 'f'];
  if (Object.keys(c).some((k) => !ok.includes(k))) return null;
  return c;
}
export function deUrl(texto) {
  if (typeof texto !== 'string' || !texto || texto.length > TOPE_URL || !/^[A-Za-z0-9_-]+$/.test(texto)) return null;
  try { return revisar(JSON.parse(deB64(texto))); } catch { return null; }
}
// el nombre que escribiste: texto corto, sin saltos (la página lo escapa siempre al pintarlo)
export const nombreLimpio = (s) => (typeof s === 'string' ? s.replace(/[\u0000-\u001f\u007f]/g, ' ').replace(/\s+/g, ' ').trim().slice(0, NOMBRE_MAX) : '');

// ---------------------------------------------------------------- objeto compacto → la ficha del motor
export function expandir(c) {
  const de = c.o === 'm' ? 'mano' : 'config';
  const campo = (id, valor) => ({ valor, origen: (c.oc && c.oc[id]) || de });
  const campos = { capas: campo('capas', c.L), ancho: campo('ancho', c.h), cabezas: campo('cabezas', c.q), kv: campo('kv', c.g), cabeza: campo('cabeza', c.d), vocab: campo('vocab', c.V), atada: campo('atada', !!c.t) };
  if (c.c) campos.contexto = campo('contexto', c.c);
  const grupos_kv = c.k.map(([tipo, capas, ...nums]) => {
    const g = { tipo, capas };
    GRUPOS[tipoBase(tipo)].forEach((n, i) => { g[n] = nums[i]; });
    if (g.indice_d === 0) delete g.indice_d;   // (sin índice: el grupo comprimido sin selección se guarda con 0)
    if (tipo === 'gated_deltanet' || tipo === 'kda') g.estado = null;
    return g;
  });
  const moe = c.m ? { expertos: c.m[0], por_token: c.m[1], compartidos: c.m[2], capas_densas: c.m[3] } : null;
  return {
    ok: true, reconocida: true, familia: c.f || null, nombre_familia: null, campos, formato: { bits: c.b },
    P: c.P, A: c.A, E: c.E, partes: { expertos: c.X }, moe, grupos_kv, avisos: [],
    origen_P: c.op || (c.o === 'm' ? 'mano' : 'contado'), origen_A: c.o === 'm' ? 'mano' : 'contado', de,
  };
}

// ---------------------------------------------------------------- el camino 3: a mano
// v: { P, A (en miles de millones), capas, ancho, cabezas, kv, cabeza, vocab, contexto, atada, bits,
//      expertos, por_token, compartidos, densas (un MoE: expertos > 0),
//      completas, ventana, w, mla, r, rope, lineales (cuántas capas de cada tipo) }
// Devuelve { ficha } o { faltan: [campos] }.
export function fichaAMano(v) {
  const n = (k) => (finito(v[k]) ? v[k] : null);
  const faltan = ['P', 'capas', 'ancho', 'cabezas', 'vocab'].filter((k) => !positivo(n(k)));
  const L = n('capas'), q = n('cabezas');
  const g = positivo(n('kv')) ? n('kv') : q, d = positivo(n('cabeza')) ? n('cabeza') : n('ancho') && q ? n('ancho') / q : null;
  const grupos = [];
  const cuenta = (k) => (entero(n(k)) ? n(k) : 0);
  if (cuenta('ventana')) { if (!positivo(n('w'))) faltan.push('w'); grupos.push({ tipo: 'ventana', capas: cuenta('ventana'), g, d, w: n('w') }); }
  if (cuenta('mla')) { if (!positivo(n('r'))) faltan.push('r'); grupos.push({ tipo: 'mla', capas: cuenta('mla'), r: n('r'), rope: n('rope') || 0 }); }
  if (cuenta('lineales')) grupos.push({ tipo: 'lineal', capas: cuenta('lineales') });
  // las completas: las que digas, o todas las que no son de otro tipo
  const otras = grupos.reduce((a, x) => a + x.capas, 0);
  const completas = v.completas === undefined || v.completas === null || !finito(v.completas) ? Math.max(0, (L || 0) - otras) : cuenta('completas');
  if (completas) grupos.unshift({ tipo: 'completa', capas: completas, g, d });
  if (L && otras + completas > L) faltan.push('suma_capas');
  if (!grupos.length) faltan.push('suma_capas');
  const moe = positivo(n('expertos')) ? { expertos: n('expertos'), por_token: n('por_token'), compartidos: cuenta('compartidos'), capas_densas: cuenta('densas') } : null;
  if (moe && !(positivo(moe.por_token) && moe.por_token <= moe.expertos)) faltan.push('por_token');
  const P = positivo(n('P')) ? n('P') * 1e9 : null;
  const A = moe ? (positivo(n('A')) ? n('A') * 1e9 : null) : P;
  if (moe && !A) faltan.push('A');
  if (P && A && A > P) faltan.push('A');
  if (faltan.length) return { faltan: [...new Set(faltan)] };
  const atada = !!v.atada;
  const E = n('vocab') * n('ancho') * (atada ? 1 : 2);
  if (E >= P) return { faltan: ['P'] };
  // lo que pesan los expertos: P − A = X × (1 − k ÷ E_n), de ahí X (un MoE sin compartir nada fuera de sus expertos)
  const X = moe ? Math.min(P - E, (P - A) / (1 - moe.por_token / moe.expertos)) : 0;
  const bits = [4, 8, 16].includes(v.bits) ? v.bits : 16;
  const campo = (valor) => ({ valor, origen: 'mano' });
  const campos = { capas: campo(L), ancho: campo(n('ancho')), cabezas: campo(q), kv: campo(g), cabeza: { valor: d, origen: positivo(n('cabeza')) ? 'mano' : 'contado' }, vocab: campo(n('vocab')), atada: campo(atada) };
  if (positivo(n('contexto'))) campos.contexto = campo(n('contexto'));
  return { ficha: { ok: true, reconocida: true, familia: null, campos, formato: { bits }, P, A, E, partes: { expertos: X }, moe, grupos_kv: grupos, avisos: [], origen_P: 'mano', origen_A: moe ? 'mano' : 'mano' } };
}

// los campos de la mano a partir de una ficha (para «empieza con los números de…» y para pasar del camino 2 al 3)
export function aMano(f) {
  const C = f.campos || {}, v = (k) => (C[k] ? C[k].valor : null);
  const grupo = (t) => (f.grupos_kv || []).filter((g) => g.tipo === t || (t === 'lineal' && ['gated_deltanet', 'kda', 'lineal'].includes(g.tipo)));
  const suma = (gs) => gs.reduce((a, g) => a + g.capas, 0);
  const w = grupo('ventana')[0], mla = grupo('mla')[0] || grupo('dispersa')[0];
  return {
    P: f.P ? +(f.P / 1e9).toFixed(2) : null, A: f.A ? +(f.A / 1e9).toFixed(2) : null,
    capas: v('capas'), ancho: v('ancho'), cabezas: v('cabezas'), kv: v('kv'), cabeza: v('cabeza'), vocab: v('vocab'), contexto: v('contexto'), atada: !!v('atada'),
    bits: (f.formato && f.formato.bits) || 16,
    expertos: f.moe ? f.moe.expertos : 0, por_token: f.moe ? f.moe.por_token : 0, compartidos: f.moe ? f.moe.compartidos || 0 : 0, densas: f.moe ? f.moe.capas_densas || 0 : 0,
    // (las comprimidas cuentan como completas: el lado seguro, más KV)
    completas: f.grupos_kv ? suma(grupo('completa')) + suma((f.grupos_kv || []).filter((g) => /^comprimida_/.test(g.tipo))) : null,
    ventana: suma(grupo('ventana')), w: w ? w.w : null,
    mla: suma(grupo('mla')) + suma(grupo('dispersa')), r: mla ? mla.r : null, rope: mla ? mla.rope : null, lineales: suma(grupo('lineal')),
  };
}
