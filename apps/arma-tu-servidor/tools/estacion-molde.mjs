// El molde de una estación de «Visión industrial» (content/vision/estaciones/<id>.json): qué piezas tiene y de qué forma.
// Cada forma es una función que regresa la lista de errores con su ruta. Lo usa tools/estaciones.mjs.
//
// Una estación = mapa + cuentas a mano + conceptos + mundo (el kit) + pasos + Solo + fallas + listo + repaso + prompts.
// Las salidas de los comandos son las que salieron al correr el kit, nunca las que «deberían» salir.

const isObj = (v) => v !== null && typeof v === 'object' && !Array.isArray(v);

export const str = (opts = {}) => (v, p) => {
  if (typeof v !== 'string') return [`${p}: se esperaba texto`];
  if (!opts.empty && !v.trim()) return [`${p}: está vacío`];
  if (opts.max && v.length > opts.max) return [`${p}: ${v.length} caracteres (máximo ${opts.max})`];
  if (opts.re && !opts.re.test(v)) return [`${p}: «${v}» no cumple ${opts.re}`];
  return [];
};
export const int = (min = -Infinity, max = Infinity) => (v, p) =>
  Number.isInteger(v) && v >= min && v <= max ? [] : [`${p}: se esperaba un entero entre ${min} y ${max}`];
export const oneOf = (...vals) => (v, p) => (vals.includes(v) ? [] : [`${p}: «${v}» no es uno de ${vals.join(', ')}`]);
export const nullable = (shape) => (v, p) => (v === null ? [] : shape(v, p));
export const arr = (item, { min = 0, max = Infinity } = {}) => (v, p) => {
  if (!Array.isArray(v)) return [`${p}: se esperaba una lista`];
  const errs = v.length < min || v.length > max ? [`${p}: ${v.length} elementos (se esperan ${min}–${max})`] : [];
  return errs.concat(v.flatMap((x, i) => item(x, `${p}[${i}]`)));
};
// Las llaves que terminan en «?» son opcionales; cualquier llave que no esté en el molde es un error (atrapa typos).
export const obj = (fields) => (v, p) => {
  if (!isObj(v)) return [`${p}: se esperaba un objeto`];
  const errs = [];
  for (const [k, shape] of Object.entries(fields)) {
    const opt = k.endsWith('?');
    const key = opt ? k.slice(0, -1) : k;
    if (!(key in v)) { if (!opt) errs.push(`${p}.${key}: falta`); continue; }
    errs.push(...shape(v[key], `${p}.${key}`));
  }
  const known = new Set(Object.keys(fields).map((k) => k.replace(/\?$/, '')));
  for (const k of Object.keys(v)) if (!known.has(k)) errs.push(`${p}.${k}: llave desconocida`);
  return errs;
};

const ID = /^[a-z0-9]+(-[a-z0-9]+)*$/;
const id = str({ re: ID });
// el nombre de un check de verificar.py: un id, o el nombre de la función que escribe la persona (leer_pgm)
const check = str({ re: /^[a-z0-9]+([-_][a-z0-9]+)*$/ });
const txt = str();
const corto = str({ max: 220 });

const nota = str({ empty: true });
const comando = obj({
  code: txt,
  'titulo?': txt,   // cuando se usan dos terminales a la vez: «terminal 1 · el PLC»
  nota,
  'salida?': nullable(str({ empty: true })),   // null = todavía no se corre; texto = salida real recortada
  'donde?': oneOf('mac', 'contenedor', 'navegador'),
});
const codigo = obj({ lang: oneOf('python', 'sql', 'bash', 'yaml', 'json', 'markdown', 'text'), 'path?': txt, code: txt, nota });

export const estacion = obj({
  id,
  titulo: txt,
  nav: str({ max: 30 }),
  pregunta: txt,
  version: str({ re: /^\d{4}-\d{2}-\d{2}$/ }),
  mapa: obj({
    resumen: txt,
    entra: arr(txt, { min: 1 }),
    sale: arr(txt, { min: 1 }),
    escala: arr(obj({ que: txt, ref: txt, taller: txt }), { min: 3 }),   // ref: en la línea de verdad; taller: en tu compu
  }),
  // Las cuentas de servilleta de la estación, antes de escribir código.
  // Cada una se comprueba con un comando sobre el mundo recién creado (salida real) o apunta al paso que la confirma.
  precalculos: obj({
    intro: txt,
    cuentas: arr(obj({
      id,
      pregunta: txt,
      formula: txt,                                 // la fórmula con palabras, sin números
      ref: obj({ cuenta: txt, valor: txt }),        // la misma cuenta con otro ejemplo
      taller: obj({ cuenta: txt, valor: txt }),
      decide: txt,                                  // qué decides con el número
      conceptos: arr(id, { min: 1 }),
      'comprueba?': comando,
      'confirma?': txt,
    }), { min: 3, max: 10 }),
  }),
  conceptos: arr(obj({
    id,
    termino: txt,
    en: txt,
    def: corto,
    analogia: txt,
    importa: txt,
    trampa: txt,
  }), { min: 8, max: 18 }),
  mundo: obj({
    arranque: txt,                                 // los comandos para levantar el kit recién descomprimido
    resumen: txt,
    trae: arr(obj({ que: txt, detalle: txt }), { min: 3 }),
    tu_pipeline: arr(obj({ archivo: txt, hace: txt }), { min: 3 }),
    requisitos: arr(txt, { min: 1 }),
    sustituciones: arr(obj({ nube: txt, local: txt, diferencia: txt }), { min: 1 }),
  }),
  guiado: arr(obj({
    n: int(0, 30),
    id,
    titulo: txt,
    objetivo: txt,
    conceptos: arr(id, { min: 1 }),
    explica: txt,                                   // la explicación rápida del paso, en el momento en que se usa
    codigo: arr(codigo),
    'figuras?': arr(obj({ svg: txt, alt: txt, pie: txt }), { min: 1, max: 3 }),   // dibujos del paso, debajo de la explicación: la ruta del .svg (se mete en la página y usa sus colores), qué se ve (para quien no lo ve, y para GUION.md) y su pie
    'funciones?': arr(check, { min: 1 }),              // las que escribe la persona en este paso: su contrato, sus pistas y su referencia salen del kit (tools/funciones.mjs)
    comandos: arr(comando),
    verifica: txt,                                  // cómo sabes que el paso quedó (lo mismo que revisa verificar.py)
    'ojo?': txt,                                    // la trampa típica de este paso
    // En la página, qué tarjetas van dentro de este paso (cerradas): cada concepto y cada precálculo en un solo
    // paso, y los comandos del paso 0 que no son de arranque (por su índice). Sin este campo, repartir() decide.
    'en_pagina?': obj({ 'conceptos?': arr(id), 'precalculos?': arr(id), 'del_paso0?': arr(int(0, 30)) }),
  }), { min: 4 }),
  solo: obj({
    reglas: arr(txt, { min: 1 }),
    objetivos: arr(obj({ n: int(1, 30), objetivo: txt, check, 'pista?': txt }), { min: 4 }),
  }),
  fallas: arr(obj({
    id,
    titulo: txt,
    tipo: oneOf('mundo', 'config', 'infra', 'entorno', 'código'),   // dónde la mete romper.py; «código» solo donde la estación es diseñar ese código (un bloque de un compañero al final de tu archivo, con respaldo)
    historia: txt,                                         // qué «pasó» en la empresa ficticia
    sintoma: txt,
    hipotesis: arr(txt, { min: 2 }),
    confirma: comando,
    arreglo: txt,
    concepto: id,
    check: id,                                             // el check de verificar.py que la detecta
  }), { min: 6 }),
  listo: arr(txt, { min: 3 }),
  repaso: obj({
    memo: txt,
    trampa: txt,
    entrevista: arr(obj({ q: txt, a: txt }), { min: 3 }),
  }),
  prompts: obj({ claude_md: txt, guiado: txt, solo: txt, romper_ayuda: txt, romper_solo: txt }),
});

// Reglas entre piezas que el molde solo no puede ver.
export function cruzadas(e) {
  const errs = [];
  const conceptos = new Set(e.conceptos.map((c) => c.id));
  const checks = new Set(e.solo.objetivos.map((o) => o.check));
  const dup = (xs, what) => xs.filter((x, i) => xs.indexOf(x) !== i).forEach((x) => errs.push(`${what} repetido: ${x}`));
  dup(e.conceptos.map((c) => c.id), 'concepto');
  dup(e.guiado.map((g) => g.id), 'paso');
  dup(e.fallas.map((f) => f.id), 'falla');
  e.guiado.forEach((g, i) => {
    if (g.n !== i) errs.push(`guiado[${i}].n = ${g.n}; los pasos van numerados 0, 1, 2…`);
    g.conceptos.forEach((c) => conceptos.has(c) || errs.push(`guiado.${g.id}: concepto desconocido «${c}»`));
  });
  e.fallas.forEach((f) => {
    if (!conceptos.has(f.concepto)) errs.push(`fallas.${f.id}: concepto desconocido «${f.concepto}»`);
    if (!checks.has(f.check)) errs.push(`fallas.${f.id}: el check «${f.check}» no está en solo.objetivos`);
  });
  e.precalculos.cuentas.forEach((x) => {
    x.conceptos.forEach((c) => conceptos.has(c) || errs.push(`precalculos.${x.id}: concepto desconocido «${c}»`));
    if (!x.comprueba && !x.confirma) errs.push(`precalculos.${x.id}: necesita «comprueba» (un comando) o «confirma» (el paso que la confirma)`);
    if (x.comprueba && typeof x.comprueba.salida !== 'string') errs.push(`precalculos.${x.id}: la salida de «comprueba» tiene que ser la real`);
  });
  dup(e.precalculos.cuentas.map((x) => x.id), 'precálculo');
  const usados = new Set([...e.guiado.flatMap((g) => g.conceptos), ...e.fallas.map((f) => f.concepto)]);
  conceptos.forEach((c) => usados.has(c) || errs.push(`concepto «${c}» no lo usa ningún paso ni falla`));
  // en_pagina: si un paso lo trae, todos los conceptos y precálculos quedan repartidos, cada uno en un solo paso.
  if (e.guiado.some((g) => g.en_pagina)) {
    const pcs = new Set(e.precalculos.cuentas.map((x) => x.id));
    const k = e.guiado.flatMap((g) => g.en_pagina?.conceptos || []), q = e.guiado.flatMap((g) => g.en_pagina?.precalculos || []);
    if (e.guiado[0]?.en_pagina) errs.push('guiado[0]: el paso 0 no lleva «en_pagina» (en la página es el arranque)');
    dup(k, 'en_pagina: concepto');
    dup(q, 'en_pagina: precálculo');
    k.forEach((c) => conceptos.has(c) || errs.push(`en_pagina: concepto desconocido «${c}»`));
    q.forEach((c) => pcs.has(c) || errs.push(`en_pagina: precálculo desconocido «${c}»`));
    conceptos.forEach((c) => k.includes(c) || errs.push(`en_pagina: el concepto «${c}» no está en ningún paso`));
    pcs.forEach((c) => q.includes(c) || errs.push(`en_pagina: el precálculo «${c}» no está en ningún paso`));
    const p0 = e.guiado.flatMap((g) => g.en_pagina?.del_paso0 || []);
    dup(p0, 'en_pagina: comando del paso 0');
    p0.forEach((i) => (i < (e.guiado[0]?.comandos.length ?? 0)) || errs.push(`en_pagina: el paso 0 no tiene el comando ${i}`));
  }
  return errs;
}
