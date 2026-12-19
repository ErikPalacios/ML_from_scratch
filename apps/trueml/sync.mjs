#!/usr/bin/env node
// Copia el sistema de diseño TrueML a cada app que lo usa (apps/<app>/vendor/trueml/) y genera los datos que una
// app toma de otra. Cada app se despliega sola desde su carpeta en Vercel, así que lleva su copia; esta es la fuente.
//
//   node apps/trueml/sync.mjs           copia y regenera
//   node apps/trueml/sync.mjs --check   solo revisa que todo esté al día (sale con 1 si algo se desfasó)
//
// Para sumar una app: agrégala a APPS. Para compartir un archivo nuevo: agrégalo a ARCHIVOS.
import { readFileSync, writeFileSync, mkdirSync, existsSync, readdirSync } from 'node:fs';
import { dirname, join, relative } from 'node:path';
import { fileURLToPath } from 'node:url';

const AQUI = dirname(fileURLToPath(import.meta.url));
const APPS_DIR = join(AQUI, '..');
const ARCHIVOS = ['trueml-mark.js', 'lib.mjs', 'etapas.json', 'tokens.css', 'cliente.js', 'codigo.js', 'piezas.js', 'piezas.css', 'mudanza.js', 'mudanza.html'];
// La carpeta de cada app que se despliega (el tablero copia su web/ entera, también al demo).
const APPS = ['taller-ai', 'portada', 'sensei', 'ml-system-design', 'atlas-arquitecturas', 'transformer-lab', 'tablero-ml/web', 'cheat-sheets', 'ia-privada', 'arma-tu-servidor'];
const DOJO = { carpeta: 'taller-ai', url: 'https://dojo.trueml.app' };
const check = process.argv.includes('--check');

// El enlace de donación vive en lib.mjs (builds) y en piezas.js (apps sin build): tienen que ser el mismo.
const urlDe = (f, re) => (readFileSync(join(AQUI, f), 'utf8').match(re) || [])[1];
const donarLib = urlDe('lib.mjs', /DONAR_URL = '([^']+)'/), donarPiezas = urlDe('piezas.js', /DONAR_URL = '([^']+)'/);
if (!donarLib || donarLib !== donarPiezas) { console.error(`✗ DONAR_URL distinta: lib.mjs ${donarLib} · piezas.js ${donarPiezas}`); process.exit(1); }

const salidas = [];   // [ruta, contenido]
for (const app of APPS) for (const f of ARCHIVOS) salidas.push([join(APPS_DIR, app, 'vendor', 'trueml', f), readFileSync(join(AQUI, f), 'utf8')]);

// El avance del Dojo para la portada: qué estaciones del tronco C01 y de cada rama ya tienen su página.
// Una estación es de una línea por su `caso` (el tronco) o su `rama` (content/ramas.json); su página es /<línea>/<id>/.
// En el tronco la etapa de la T sale del número; en una rama, cada estación la trae escrita.
const contenido = join(APPS_DIR, DOJO.carpeta, 'content');
const tronco = JSON.parse(readFileSync(join(contenido, 'tronco.json'), 'utf8'));
const ramas = JSON.parse(readFileSync(join(contenido, 'ramas.json'), 'utf8')).ramas;
const conPagina = readdirSync(join(contenido, 'estaciones')).filter((f) => f.endsWith('.json'))
  .map((f) => JSON.parse(readFileSync(join(contenido, 'estaciones', f), 'utf8')));
const listasDe = (linea) => new Set(conPagina.filter((e) => (e.rama || e.caso) === linea).map((e) => e.id));
const listas = listasDe(tronco.caso);
const { etapaDeEstacion } = await import('./lib.mjs');
const estacionesDe = (linea, ests, etapa) => {
  const ls = listasDe(linea);
  // «misma»: la estación es la de otra línea (la 7 del RAG es la 1 de IA Privada) y abre su página
  const otra = (s) => s.misma && listasDe(s.misma.split('/')[0]).has(s.misma.split('/')[1]);
  return ests.map((s) => ({ num: s.num, id: s.id, titulo: s.titulo, etapa: etapa(s), lista: ls.has(s.id) || otra(s),
    url: ls.has(s.id) ? `${DOJO.url}/${linea}/${s.id}/` : otra(s) ? `${DOJO.url}/${s.misma}/` : null }));
};
// La lección principal de Sensei de cada estación de rama (taller-ai/content/teoria-ramas.json, «sensei:<id>»): Sensei la usa
// para ofrecer, al cierre de esa lección, las estaciones de rama que la practican.
const teoriaDeRama = JSON.parse(readFileSync(join(contenido, 'teoria-ramas.json'), 'utf8')).ramas;
const conTeoria = (rid) => (s) => {
  const t = teoriaDeRama[rid]?.[s.id]?.leccion;
  return t?.startsWith('sensei:') ? { ...s, sensei: t.slice('sensei:'.length) } : s;
};
const dojo = {
  nota: `Generado por apps/trueml/sync.mjs desde apps/${DOJO.carpeta}/content. No se edita a mano.`,
  url: DOJO.url, caso: tronco.caso, nombre: tronco.entrenamiento, total: tronco.estaciones.length,
  estaciones: estacionesDe(tronco.caso, tronco.estaciones, (s) => etapaDeEstacion(s.num)),
  ramas: ramas.map((r) => ({ id: r.id, nombre: r.nombre, patron: r.patron_txt, url: `${DOJO.url}/${r.id}/`, total: r.estaciones.length,
    estaciones: estacionesDe(r.id, r.estaciones, (s) => s.etapa).map(conTeoria(r.id)) })),
};
salidas.push([join(APPS_DIR, 'portada', 'data', 'dojo.json'), JSON.stringify(dojo, null, 2) + '\n']);
// La Ronda enlaza un caso con la rama del Dojo que lo practica: caso de la Ronda → id de la rama (ramas.json).
// La rama «agentes» no lleva el código del caso en el Dojo (ahí se llama «el agente de soporte del marketplace»);
// el vínculo con el caso C12 vive solo aquí.
const RONDA_DOJO = { c11: 'rag', c12: 'agentes' };
const dojoRonda = Object.fromEntries(Object.entries(RONDA_DOJO).map(([caso, rid]) => {
  const r = dojo.ramas.find((x) => x.id === rid);
  if (!r) throw new Error(`sync.mjs RONDA_DOJO: la rama «${rid}» no está en taller-ai/content/ramas.json`);
  return [caso, { id: r.id, nombre: r.nombre, url: r.url, total: r.total, listas: r.estaciones.filter((s) => s.lista).length }];
}));
// El avance de Sensei para la portada: qué lecciones del temario ya tienen su archivo (la portada lo pinta como el del Dojo).
const SENSEI = { carpeta: 'sensei', url: 'https://sensei.trueml.app' };
{
  const c = join(APPS_DIR, SENSEI.carpeta, 'content');
  const temario = JSON.parse(readFileSync(join(c, 'temario.json'), 'utf8'));
  const hechas = new Set(readdirSync(join(c, 'lecciones')).filter((f) => f.endsWith('.md')).map((f) => f.slice(0, -3)));
  const ls = temario.modulos.flatMap((m, k) => m.lecciones.map((l) => ({ id: l.id, titulo: l.titulo, modulo: `${k} · ${m.titulo}`, fase: m.fase,
    etapa: l.etapas === 'todas' ? 'todas' : l.etapas[0], lista: hechas.has(l.id), url: hechas.has(l.id) ? `${SENSEI.url}/${l.id}/` : null })));
  salidas.push([join(APPS_DIR, 'portada', 'data', 'sensei.json'), JSON.stringify({ nota: `Generado por apps/trueml/sync.mjs desde apps/${SENSEI.carpeta}/content. No se edita a mano.`, url: SENSEI.url, total: ls.length, lecciones: ls }, null, 2) + '\n']);
}

// IA Privada como teoría de otras apps: sus lecciones (encabezado dojo: de cada .md) para las estaciones de su rama del
// Dojo, y sus páginas por módulo o caso de la Ronda (content/enlaces.json, campo ronda).
const IA_TEORIA = (() => {
  const IAP = { carpeta: 'ia-privada', url: 'https://ia.trueml.app' };
  const c = join(APPS_DIR, IAP.carpeta, 'content');
  const temario = JSON.parse(readFileSync(join(c, 'temario.json'), 'utf8'));
  const casos = JSON.parse(readFileSync(join(c, 'casos.json'), 'utf8')).casos;
  const enlaces = JSON.parse(readFileSync(join(c, 'enlaces.json'), 'utf8'));
  const frente = (rel) => {
    const p = join(c, `${rel}.md`);
    if (!existsSync(p)) return null;
    const fm = /^---\n([\s\S]*?)\n---/.exec(readFileSync(p, 'utf8'));
    const campo = (k) => { const m = fm && new RegExp(`^${k}:\\s*(.*)$`, 'm').exec(fm[1]); return m ? m[1].split(',').map((x) => x.trim()).filter(Boolean) : []; };
    return { dojo: campo('dojo'), sensei: campo('sensei') };
  };
  const lecciones = temario.modulos.flatMap((m) => m.lecciones).map((l) => ({ id: l.id, titulo: l.titulo, url: `${IAP.url}/${l.id}/`, ...frente(`lecciones/${l.id}`) })).filter((l) => l.dojo);
  const pagina = (ref) => {
    const caso = /^casos\/(.+)$/.exec(ref);
    if (caso) { const k = casos.find((x) => x.id === caso[1]); if (!k) throw new Error(`ia-privada/content/enlaces.json: no existe el caso «${caso[1]}»`); return { id: ref, titulo: `Caso: ${k.titulo}`, url: `${IAP.url}/casos/${k.id}/` }; }
    const l = lecciones.find((x) => x.id === ref);
    if (!l) throw new Error(`ia-privada/content/enlaces.json: la lección «${ref}» no existe`);
    return { id: l.id, titulo: l.titulo, url: l.url };
  };
  const ronda = Object.fromEntries(Object.entries(enlaces.ronda.paginas).map(([id, refs]) => [id, refs.map(pagina)]));
  return { url: IAP.url, lecciones, ronda };
})();

// La Ronda y el Dojo enlazan a su teoría en Sensei: solo lecciones que ya tienen su archivo.
//   Ronda: por módulo m01…m15, las lecciones que conviene repasar antes (sensei/content/ronda.json, campo lecciones),
//          como js/content/sensei.js (un script más, para que abra también con doble clic, file://).
//   Dojo:  por estación 1–12 del tronco, la lección de la estación (temario.json, campo estacion) y sus requisitos
//          (encabezado requisitos: de su .md), como taller-ai/content/sensei.json. Cada una lleva su línea (el caso
//          del tronco): el Dojo las busca por línea y número, así una rama no choca con la estación 1 del C01.
{
  const c = join(APPS_DIR, SENSEI.carpeta, 'content');
  const temario = JSON.parse(readFileSync(join(c, 'temario.json'), 'utf8'));
  const existe = (id) => existsSync(join(c, 'lecciones', `${id}.md`));
  const titulos = new Map(temario.modulos.flatMap((m) => m.lecciones.map((l) => [l.id, l.titulo])));
  const leccion = (id) => ({ id, titulo: titulos.get(id), url: `${SENSEI.url}/${id}/` });
  const valida = (id, donde) => {
    if (!titulos.has(id)) throw new Error(`${donde}: la lección «${id}» no está en sensei/content/temario.json`);
    return existe(id);
  };
  const ronda = JSON.parse(readFileSync(join(c, 'ronda.json'), 'utf8'));
  const modulos = Object.fromEntries(ronda.modulos.map((m) => [m.id, m.lecciones.filter((id) => valida(id, `ronda.json ${m.id}`)).map(leccion)]));
  const datosRonda = { nota: `Generado por apps/trueml/sync.mjs desde apps/${SENSEI.carpeta}/content. No se edita a mano.`, url: SENSEI.url, modulos };
  salidas.push([join(APPS_DIR, 'ml-system-design', 'js', 'content', 'sensei.js'), `/* =============================================================================
   Ronda de Diseño ML — js/content/sensei.js
   ${datosRonda.nota}
   Por módulo, las lecciones de Sensei (el curso de teoría desde cero) que conviene repasar antes.
   ========================================================================== */
(function (root) {
  'use strict';
  const MSD = (root.MSD = root.MSD || {});
  MSD.sensei = ${JSON.stringify(datosRonda, null, 2).replace(/\n/g, '\n  ')};
  // Por módulo o caso, las páginas de IA Privada que lo llevan al hardware propio de una empresa.
  MSD.iaPrivada = ${JSON.stringify({ url: IA_TEORIA.url, paginas: IA_TEORIA.ronda }, null, 2).replace(/\n/g, '\n  ')};
  // Por caso, la rama del Dojo que lo practica en miniatura (apps/trueml/sync.mjs, RONDA_DOJO).
  MSD.dojo = ${JSON.stringify({ url: DOJO.url, paginas: dojoRonda }, null, 2).replace(/\n/g, '\n  ')};
})(typeof window !== 'undefined' ? window : globalThis);
`]);
  const requisitos = (id) => {
    const md = readFileSync(join(c, 'lecciones', `${id}.md`), 'utf8');
    const fm = /^---\n([\s\S]*?)\n---/.exec(md);
    const linea = fm && /^requisitos:\s*(.*)$/m.exec(fm[1]);
    return linea ? linea[1].split(',').map((x) => x.trim()).filter(Boolean) : [];
  };
  const estaciones = temario.modulos.flatMap((m) => m.lecciones).filter((l) => l.estacion).sort((a, b) => a.estacion - b.estacion)
    .map((l) => existe(l.id) ? { linea: tronco.caso, num: l.estacion, leccion: leccion(l.id), requisitos: requisitos(l.id).filter((id) => valida(id, `${l.id}.md requisitos`)).map(leccion) } : null)
    .filter(Boolean);
  // La rama IA Privada toma su teoría de IA Privada: las lecciones cuyo encabezado dojo: nombra la estación (en el orden del
  // temario) y, como base, las lecciones de Sensei que esas lecciones dan por leídas.
  const iaRama = ramas.find((r) => r.id === 'ia-privada');
  const iaEst = iaRama ? iaRama.estaciones.map((s) => {
    const ls = IA_TEORIA.lecciones.filter((l) => l.dojo.includes(s.id));
    if (!ls.length) return null;
    const base = [...new Set(ls.flatMap((l) => l.sensei))].filter((id) => titulos.has(id) && existe(id)).slice(0, 5).map(leccion);
    return { linea: 'ia-privada', num: s.num, app: 'IA Privada', leccion: { id: ls[0].id, titulo: ls[0].titulo, url: ls[0].url },
      mas: ls.slice(1).map((l) => ({ id: l.id, titulo: l.titulo, url: l.url })), requisitos: base };
  }).filter(Boolean) : [];
  for (const l of IA_TEORIA.lecciones) for (const d of l.dojo) if (!iaRama || !iaRama.estaciones.some((s) => s.id === d)) throw new Error(`ia-privada/content/lecciones/${l.id}.md: dojo: «${d}» no es una estación de la rama ia-privada`);
  // Las ramas con hardware propio (gpu-casa, y borde cuando llegue) toman su teoría de una lista escrita a mano,
  // taller-ai/content/teoria-ramas.json: por estación, la lección principal (ia:<id> o sensei:<id>), otras de la misma
  // app y las de Sensei que dan la base. Aquí solo se revisa que cada una exista y se le pone título y URL.
  const teoriaRamas = JSON.parse(readFileSync(join(contenido, 'teoria-ramas.json'), 'utf8')).ramas;
  const propiasEst = Object.entries(teoriaRamas).flatMap(([rid, mapa]) => {
    const rama = ramas.find((r) => r.id === rid);
    if (!rama) throw new Error(`taller-ai/content/teoria-ramas.json: la rama «${rid}» no está en ramas.json`);
    return Object.entries(mapa).map(([eid, t]) => {
      const s = rama.estaciones.find((x) => x.id === eid);
      if (!s) throw new Error(`taller-ai/content/teoria-ramas.json: «${eid}» no es una estación de la rama ${rid}`);
      const [app, id] = t.leccion.split(':');
      const deIa = (lid) => {
        const l = IA_TEORIA.lecciones.find((x) => x.id === lid);
        if (!l) throw new Error(`taller-ai/content/teoria-ramas.json (${rid}/${eid}): la lección «${lid}» no existe en IA Privada`);
        return { id: l.id, titulo: l.titulo, url: l.url };
      };
      const deSensei = (lid) => {
        if (!valida(lid, `taller-ai/content/teoria-ramas.json (${rid}/${eid})`)) throw new Error(`taller-ai/content/teoria-ramas.json (${rid}/${eid}): la lección de Sensei «${lid}» no tiene .md`);
        return leccion(lid);
      };
      if (app !== 'ia' && app !== 'sensei') throw new Error(`taller-ai/content/teoria-ramas.json (${rid}/${eid}): «${t.leccion}» debe empezar con ia: o sensei:`);
      const una = app === 'ia' ? deIa : deSensei;
      return { linea: rid, num: s.num, ...(app === 'ia' ? { app: 'IA Privada' } : {}), leccion: una(id), mas: (t.mas || []).map(una), requisitos: (t.requisitos || []).map(deSensei) };
    });
  });
  salidas.push([join(APPS_DIR, DOJO.carpeta, 'content', 'sensei.json'), JSON.stringify({ nota: datosRonda.nota, url: SENSEI.url, estaciones: [...estaciones, ...iaEst, ...propiasEst] }, null, 2) + '\n']);
}

// Sensei dibuja sus diagramas con el mismo motor de la Ronda (carriles, recorridos, «por qué está aquí»):
// copia el motor y sus estilos tal cual, para que los dos se vean y se comporten igual.
for (const [de, a] of [['ml-system-design/js/ui/diagram.js', 'diagram.js'], ['ml-system-design/css/components.css', 'components.css']]) {
  salidas.push([join(APPS_DIR, 'sensei', 'vendor', 'ronda', a), readFileSync(join(APPS_DIR, de), 'utf8')]);
}
// Sensei enlaza cada lección de estación con su estación del Dojo, si ya está lista.
// El avance de IA Privada para la portada: igual que el de Sensei, desde su temario y sus archivos de lección.
{
  const IAP = { carpeta: 'ia-privada', url: 'https://ia.trueml.app' };
  const c = join(APPS_DIR, IAP.carpeta, 'content');
  const temario = JSON.parse(readFileSync(join(c, 'temario.json'), 'utf8'));
  const hechas = new Set(readdirSync(join(c, 'lecciones')).filter((f) => f.endsWith('.md')).map((f) => f.slice(0, -3)));
  const ls = temario.modulos.flatMap((m, k) => m.lecciones.map((l) => ({ id: l.id, titulo: l.titulo, modulo: `${k} · ${m.titulo}`, fase: m.fase,
    etapa: l.etapas === 'todas' ? 'todas' : l.etapas[0], lista: hechas.has(l.id), url: hechas.has(l.id) ? `${IAP.url}/${l.id}/` : null })));
  salidas.push([join(APPS_DIR, 'portada', 'data', 'ia-privada.json'), JSON.stringify({ nota: `Generado por apps/trueml/sync.mjs desde apps/${IAP.carpeta}/content. No se edita a mano.`, url: IAP.url, total: ls.length, lecciones: ls }, null, 2) + '\n']);
}
salidas.push([join(APPS_DIR, 'sensei', 'content', 'dojo.json'), JSON.stringify(dojo, null, 2) + '\n']);

// IA Privada: usa el mismo motor de diagramas, lee las especificaciones de GPUs de Sensei y sus servidores con precio (la única
// fuente: gpus.json y equipos.json se copian tal cual, nunca a mano), enlaza las lecciones de Sensei que da por leídas y pinta su rama del Dojo.
{
  const IAP = 'ia-privada', gen = `Generado por apps/trueml/sync.mjs. No se edita a mano.`;
  for (const a of ['diagram.js', 'components.css']) salidas.push([join(APPS_DIR, IAP, 'vendor', 'ronda', a), readFileSync(join(APPS_DIR, 'sensei', 'vendor', 'ronda', a), 'utf8')]);
  for (const a of ['gpus.json', 'equipos.json']) salidas.push([join(APPS_DIR, IAP, 'content', 'datos', a), readFileSync(join(APPS_DIR, SENSEI.carpeta, 'content', 'datos', a), 'utf8')]);
  const c = join(APPS_DIR, SENSEI.carpeta, 'content');
  const temario = JSON.parse(readFileSync(join(c, 'temario.json'), 'utf8'));
  const lecciones = Object.fromEntries(temario.modulos.flatMap((m) => m.lecciones).map((l) => [l.id, { titulo: l.titulo,
    url: existsSync(join(c, 'lecciones', `${l.id}.md`)) ? `${SENSEI.url}/${l.id}/` : null }]));
  salidas.push([join(APPS_DIR, IAP, 'content', 'datos', 'sensei.json'), JSON.stringify({ nota: `${gen} Fuente: apps/${SENSEI.carpeta}/content/temario.json.`, url: SENSEI.url, lecciones }, null, 2) + '\n']);
  // El glosario compartido: una palabra que existe en los dos glosarios se define una sola vez, en Sensei. Un término de
  // IA Privada con «de_sensei» toma de aquí su nombre y su definición (y conserva su propio ejemplo); el build de IA Privada
  // rechaza un término que repita uno de Sensei sin «de_sensei» ni «distinto_de_sensei».
  const glos = Object.fromEntries(readdirSync(join(c, 'glosario')).filter((f) => f.endsWith('.json')).sort()
    .flatMap((f) => JSON.parse(readFileSync(join(c, 'glosario', f), 'utf8')).terminos)
    .map((g) => [g.id, Object.fromEntries(['termino', 'en', 'corto', 'largo', 'analogia', 'leccion'].filter((k) => g[k]).map((k) => [k, g[k]]))]));
  salidas.push([join(APPS_DIR, IAP, 'content', 'datos', 'glosario-sensei.json'), JSON.stringify({ nota: `${gen} Fuente: apps/${SENSEI.carpeta}/content/glosario/.`, terminos: glos }, null, 1) + '\n']);
  const rama = ramas.find((r) => r.id === IAP);
  if (!rama) throw new Error(`taller-ai/content/ramas.json no tiene la rama «${IAP}»`);
  const ls = listasDe(IAP);
  salidas.push([join(APPS_DIR, IAP, 'content', 'dojo.json'), JSON.stringify({ nota: `${gen} Fuente: apps/${DOJO.carpeta}/content/ramas.json.`, url: `${DOJO.url}/${IAP}/`,
    nombre: rama.nombre, resumen: rama.resumen, caso: rama.caso, sin_gpu: rama.sin_gpu,
    estaciones: rama.estaciones.map((s) => ({ ...s, lista: ls.has(s.id), url: ls.has(s.id) ? `${DOJO.url}/${IAP}/${s.id}/` : null })) }, null, 2) + '\n']);
}

// «Arma tu servidor» (apps/arma-tu-servidor): el simulador no copia fórmulas a mano. Recibe las specs de las
// calculadoras de IA Privada y la parte pura que las evalúa (tools/evaluar.mjs), los datos de GPUs y servidores de
// Sensei, la ficha del despacho, el motor de diagramas de la Ronda y un glosario ya resuelto (los términos de IA Privada
// con su definición, la de Sensei cuando la toman de ahí) que enlaza cada término a su página de IA Privada.
{
  const ARMA = 'arma-tu-servidor', IAP = 'ia-privada', IAP_URL = 'https://ia.trueml.app', gen = `Generado por apps/trueml/sync.mjs. No se edita a mano.`;
  const dIap = join(APPS_DIR, IAP, 'content'), dArma = join(APPS_DIR, ARMA, 'content', 'datos');
  for (const f of readdirSync(join(dIap, 'calculadoras')).filter((f) => f.endsWith('.json')).sort()) salidas.push([join(dArma, 'calculadoras', f), readFileSync(join(dIap, 'calculadoras', f), 'utf8')]);
  for (const a of ['gpus.json', 'equipos.json']) salidas.push([join(dArma, a), readFileSync(join(APPS_DIR, SENSEI.carpeta, 'content', 'datos', a), 'utf8')]);
  // las fichas de los 6 casos (el despacho y los cinco simuladores de «Los 6 casos»)
  for (const c of ['despacho', 'clinica', 'fabrica', 'financiera', 'gobierno', 'saas']) salidas.push([join(dArma, `${c}.json`), readFileSync(join(dIap, `${c}.json`), 'utf8')]);
  salidas.push([join(APPS_DIR, ARMA, 'vendor', 'ia-privada', 'evaluar.mjs'), readFileSync(join(APPS_DIR, IAP, 'tools', 'evaluar.mjs'), 'utf8')]);
  for (const a of ['diagram.js', 'components.css']) salidas.push([join(APPS_DIR, ARMA, 'vendor', 'ronda', a), readFileSync(join(APPS_DIR, 'sensei', 'vendor', 'ronda', a), 'utf8')]);
  const sen = Object.fromEntries(readdirSync(join(APPS_DIR, SENSEI.carpeta, 'content', 'glosario')).filter((f) => f.endsWith('.json'))
    .flatMap((f) => JSON.parse(readFileSync(join(APPS_DIR, SENSEI.carpeta, 'content', 'glosario', f), 'utf8')).terminos).map((g) => [g.id, g]));
  const terminos = {};
  for (const f of readdirSync(join(dIap, 'glosario')).filter((f) => f.endsWith('.json')).sort()) {
    for (const g of JSON.parse(readFileSync(join(dIap, 'glosario', f), 'utf8')).terminos) {
      const s = g.de_sensei ? sen[g.de_sensei] : null;
      if (g.de_sensei && !s) throw new Error(`ia-privada/content/glosario/${f}: «${g.id}» toma de Sensei «${g.de_sensei}», que no existe`);
      const t = { termino: g.termino || s?.termino, en: g.en || s?.en || '', corto: g.corto || s?.corto, url: `${IAP_URL}/glosario/#g-${g.id}` };
      if (!t.termino || !t.corto) throw new Error(`ia-privada/content/glosario/${f}: «${g.id}» sin término o sin definición`);
      terminos[g.id] = t;
    }
  }
  salidas.push([join(dArma, 'glosario.json'), JSON.stringify({ nota: `${gen} Fuente: apps/${IAP}/content/glosario/ (y apps/${SENSEI.carpeta}/content/glosario/ para los que toman su definición de Sensei).`, terminos }, null, 1) + '\n']);
}

let malos = 0;
for (const [ruta, texto] of salidas) {
  const igual = existsSync(ruta) && readFileSync(ruta, 'utf8') === texto;
  if (igual) continue;
  if (check) { console.error(`✗ desfasado: ${relative(APPS_DIR, ruta)}`); malos++; continue; }
  mkdirSync(dirname(ruta), { recursive: true });
  writeFileSync(ruta, texto);
  console.log(`  escrito ${relative(APPS_DIR, ruta)}`);
}
if (check && malos) { console.error(`\n${malos} archivo(s) desfasados: corre node apps/trueml/sync.mjs`); process.exit(1); }
console.log(check ? '✓ TrueML al día en todas las apps' : `✓ sync listo · ${APPS.length} apps · Dojo: ${[...listas].length} de ${dojo.total} estaciones del tronco · ${dojo.ramas.map((r) => `${r.nombre} ${r.estaciones.filter((s) => s.lista).length}/${r.total}`).join(' · ')}`);
