// «Visión industrial»: /vision/ (los seis proyectos y sus estaciones) y /vision/<proyecto>/<estación>/ (programarlo).
// Es una sección aparte: su propio documento, sus estilos (site/vision/vision.css) y su código (site/vision/estacion.js), sin
// las piezas de TrueML, para poder llevarla a su propio sitio. El diseño es «Línea de luz», del dueño (docs/plan-vision-rediseno.md). La escena 3D es la misma de /proyectos/ (site/proyectos/).
//
// Lo llama build.mjs: construirVision() escribe las páginas, los kits (.zip), los medios y las letras, y regresa lo que entra al BUILD.
import { copyFileSync, existsSync, mkdirSync, readFileSync, readdirSync, writeFileSync } from 'node:fs';
import { dirname, join, relative } from 'node:path';
import { fileURLToPath } from 'node:url';
import { colorear } from './proyectos.mjs';
import { cargarEstacion, zipDe, zipNombres } from './estaciones.mjs';

const ROOT = join(dirname(fileURLToPath(import.meta.url)), '..'), MEDIOS = join(ROOT, 'content', 'vision', 'medios'), SITIO = 'https://armaservidor.trueml.app', V = '/v/__BUILD__';
const leer = (...p) => readFileSync(join(...p), 'utf8'), json = (...p) => JSON.parse(leer(...p));
const I = json(ROOT, 'content', 'vision', 'indice.json'), M = json(ROOT, 'content', 'vision', 'mapas.json'), orden = json(ROOT, 'content', 'proyectos', 'indice.json').orden;
const esc = (s) => String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
const fallar = (m) => { throw new Error(`[vision] ${m}`); };

// ---------------------------------------------------------------- textos
const P = Object.fromEntries(orden.map((id) => {
  const t = json(ROOT, 'content', 'proyectos', id, 'es.json'), H = Object.fromEntries(json(ROOT, 'content', 'proyectos', id, 'hechos.json').map((h) => [h.id, h.valor]));
  const llano = (s) => s.replace(/\{([a-z0-9_]+)\}/g, (_, k) => H[k] ?? fallar(`${id}: falta el hecho ${k}`)).replace(/\[\[([^\]|]+\|)?([^\]]+)\]\]/g, '$2').replace(/[*`]/g, '');
  return [id, { id, acento: t.acento, titulo: llano(t.titulo), linea: llano(t.linea), nombres: Object.fromEntries(t.piezas.lista.map((p) => [p.id, p.corto || p.nombre.replace(/[*`]/g, '')])) }];
}));
// «base»: las dos estaciones que van antes que cualquier proyecto. No tiene escena 3D: es otra cámara
P.base = { id: 'base', acento: I.base.acento, titulo: I.base.titulo, nombres: {}, sinEscena: true };
const cod = (s) => esc(s).replace(/`([^`]+)`/g, '<code>$1</code>');
const irA = (p, e) => `/vision/${p}/${e.id}/`;
// los textos de las estaciones ya traen su HTML
const parr = (s) => s.split(/<br><br>\s*/).map((x) => `<p>${x.trim()}</p>`).join('');

// ---------------------------------------------------------------- código: siempre el archivo entero, con sus renglones numerados
const LENG = { py: 'python', toml: 'toml', st: 'st', service: 'toml' };
function renglones(txt, archivo) {
  let abierto = ''; const pint = colorear(txt.replace(/\n+$/, ''), LENG[archivo.split('.').pop()] || 'texto', esc);
  return pint.split('\n').map((l) => { let s = abierto + l; for (const m of l.matchAll(/<span class="[^"]+">|<\/span>/g)) abierto = m[0] === '</span>' ? '' : m[0]; if (abierto) s += '</span>'; return s; });
}
// --s es la sangría: el renglón que no cabe baja y la conserva. Los huecos por llenar salen enmarcados
const archivo = (txt, n) => { const L = txt.split('\n'); return renglones(txt, n).map((l, i) => { const g = Math.min(16, L[i].match(/^ */)[0].length); return `<span class="r${/^\s*(raise NotImplementedError\(|# HUECO|Falta;)/.test(L[i]) ? ' hueco' : ''}" data-r="${i + 1}"${g ? ` style="--s:${g}"` : ''}>${l || ' '}</span>`; }).join(''); };
// de qué renglón a qué renglón va lo que escribes: una función, un método (Clase.metodo), una región («region x») o todo el archivo
function rango(txt, donde) {
  const L = txt.split('\n'); if (donde === 'archivo') return [1, txt.trimEnd().split('\n').length];
  if (donde.startsWith('region ')) { const a = L.findIndex((l) => new RegExp(`\\b${donde}\\b`).test(l)), b = L.findIndex((l, i) => i > a && l.includes('endregion')); return a < 0 || b < 0 ? null : [a + 2, b]; }
  let desde = 0, hasta = L.length, r = null;
  for (const parte of donde.split('.')) {
    const a = L.findIndex((l, i) => i >= desde && i < hasta && new RegExp(`^\\s*(def|class) ${parte}\\b`).test(l)); if (a < 0) return null;
    const g = L[a].match(/^ */)[0].length; let b = a; for (let i = a + 1; i < hasta; i++) { if (!L[i].trim()) continue; const k = L[i].match(/^ */)[0].length; if (k > g || (k === g && /^\s*[)\]}]/.test(L[i]))) b = i; else break; }
    r = [a + 1, b + 1]; desde = a + 1; hasta = b + 1;
  }
  return r;
}
const consola = (code, salida, lbl) => `<figure class="con"><figcaption><span>${esc(lbl)}</span><button type="button" data-copia="${esc(code)}" hidden>Copiar</button></figcaption><pre tabindex="0"><code>${code.split('\n').map((l) => `<i>$</i> ${esc(l)}`).join('\n')}</code>${salida ? `<samp>${esc(salida)}</samp>` : ''}</pre></figure>`;
const orden_ = (c, lbl = 'Terminal') => `${consola(c.code, c.salida, c.titulo ? c.titulo[0].toUpperCase() + c.titulo.slice(1) : lbl)}${c.nota ? `<p class="nota">${c.nota}</p>` : ''}`;
// lo que se le pega a Claude Code: se lee completo y se copia
const pedir = (que, txt) => pliegue(`<b>${que}</b> <span>Lo que le pegas</span>`, `<figure class="ej"><figcaption><span>Para Claude Code</span><button type="button" data-copia="${esc(txt)}" hidden>Copiar</button></figcaption><pre class="pide" tabindex="0">${esc(txt)}</pre></figure>`);
const lista_ = (xs) => `<ul>${xs.map((x) => `<li>${x}</li>`).join('')}</ul>`;
const pliegue = (t, cuerpo, cl = '') => `<details class="pl ${cl}"><summary>${t}</summary><div>${cuerpo}</div></details>`;

// ---------------------------------------------------------------- el documento, sin nada de TrueML
const LETRAS = '<link rel="stylesheet" href="/vision/letras/letras.css">';
const doc = ({ ruta, titulo, desc, cuerpo, acento, foto, datos = null }) => `<!doctype html>
<html lang="es"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>${esc(titulo)}</title><meta name="description" content="${esc(desc)}"><link rel="canonical" href="${SITIO}${ruta}"><meta property="og:type" content="website"><meta property="og:locale" content="es_MX"><meta property="og:title" content="${esc(titulo)}"><meta property="og:description" content="${esc(desc)}"><meta property="og:url" content="${SITIO}${ruta}"><meta property="og:image" content="${SITIO}/proyectos/${foto}/portada.webp"><meta name="twitter:card" content="summary_large_image"><link rel="icon" href="/vision/icono.svg" type="image/svg+xml"><meta name="color-scheme" content="dark"><meta name="theme-color" content="#06070d">
<link rel="preload" href="/vision/letras/literata.woff2" as="font" type="font/woff2" crossorigin>${LETRAS}<link rel="stylesheet" href="${V}/vision/vision.css"><script>document.documentElement.classList.add('js')</script></head>
<body><div class="vi" style="--c:${acento}"><a class="salta" href="#contenido">Ir al contenido</a>
${cuerpo}
</div>${datos ? `<script type="application/json" id="datos">${JSON.stringify(datos).replace(/</g, '\\u003c')}</script><script type="module" src="${V}/vision/estacion.js"></script>` : ''}
</body></html>
`;
const marca = '<a class="marca" href="/vision/" aria-label="Visión industrial"><svg viewBox="0 0 26 24" aria-hidden="true"><path d="M2 2h22L13 22z" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linejoin="round"/><path d="M4 7h5c2 0 2 3 4 3s2-3 4-3h5" fill="none" stroke="var(--c)" stroke-width="2.2"/></svg><span>Visión industrial</span></a>';
const linea = (d, cl = '') => `<svg viewBox="0 0 100 ${cl ? 40 : 56}" preserveAspectRatio="none" aria-hidden="true"${cl ? ` class="${cl}"` : ''}><path d="${d}"/></svg>`, CRESTA = 'M0 34H24C34 34 40 6 50 6S66 34 76 34H100';

// «Míralo correr»: la animación de content/vision/medios, con la piel de esta sección, los mandos fuera de la columna y el video en el primer paso
function vestir(t, m, acento) {
  const pon = (a, b) => { if (!t.includes(a)) fallar(`${m.medio}: la animación cambió y ya no trae ${a.slice(0, 40)}`); t = t.replace(a, () => b); };
  const mandos = t.match(/<div class="ctrl">.*?<div class="prog" id="prog"><\/div><\/div>/s)?.[0] || fallar(`${m.medio}: no encuentro los mandos`);
  pon('<html lang="es">', '<html lang="es" data-theme="dark">'); pon(mandos, ''); pon('<main ', `${mandos}<main `);
  if (m.mp4) pon('</section>\n</div></main>', `<figure class="r-vid"><video controls preload="none" playsinline poster="/vision/medios/${m.medio}-para-que.jpg" src="/vision/medios/${m.medio}-para-que.mp4"></video><figcaption>${esc(m.titulo)}</figcaption></figure></section>\n</div></main>`);
  const i = t.lastIndexOf('</style>') + 8; return `${t.slice(0, i)}\n${LETRAS}<style>${leer(ROOT, 'site', 'vision', 'correr.css').replace('--c: #FF5B4D', `--c: ${acento}`)}</style>${t.slice(i)}`;
}

// ---------------------------------------------------------------- el orden de los códigos: un número por archivo, en el orden en que se escribe
const cargadas = new Map(), deEst = (id) => { if (!cargadas.has(id)) cargadas.set(id, cargarEstacion(id)); return cargadas.get(id); };
const corto = (n) => n.split('/').pop();
// [{ est, codigos: [{ n: archivo, num, vuelve, pasos: [{ n, id }] }] }]: «vuelve» si ya se había escrito una parte en otra estación
const ORDEN = Object.fromEntries(Object.entries(I.programa).map(([pid, lista]) => {
  const num = new Map(), tramos = lista.map((est) => {
    const E = deEst(est.estacion), donde = `${pid}/${est.id}`, pasos = new Map();
    E.guiado.forEach((g, i) => { for (const f of g.funciones || []) { const a = E.funciones.get(f).archivo, l = pasos.get(a) || pasos.set(a, []).get(a), n = g.n ?? i; if (!l.some((x) => x.n === n)) l.push({ n, id: g.id }); } });
    if ([...pasos.keys()].join() !== I.estaciones[donde].escribes.join()) fallar(`${donde}: «escribes» no va en el orden de los pasos: ${[...pasos.keys()].join(', ')}`);
    return { est, codigos: [...pasos].map(([n, p]) => { const vuelve = num.has(n); if (!vuelve) num.set(n, num.size + 1); return { n, num: num.get(n), vuelve, pasos: p }; }) };
  });
  return [pid, { num, tramos }];
}));
const y_ = (xs) => (xs.length > 1 ? `${xs.slice(0, -1).join(', ')} y ${xs.at(-1)}` : xs[0]);
const aPasos = (ps, base = '') => `${ps.length > 1 ? 'pasos' : 'paso'} ${y_(ps.map((x) => `<a href="${base}#paso-${x.id}">${x.n}</a>`))}`;

// ---------------------------------------------------------------- una estación
const PRIMERO = orden.find((id) => I.programa[id]);
function estacion(pid, sid) {
  const p = P[pid], lista = I.programa[pid], est = lista.find((x) => x.id === sid), C = I.estaciones[`${pid}/${sid}`];
  const E = deEst(est.estacion), { slug, kit } = E, zip = zipDe(E), viva = !p.sinEscena;
  const { num, tramos } = ORDEN[pid], mio = tramos.find((t) => t.est === est).codigos, conMapa = !!M[pid];
  const F = E.funciones, K = new Map(E.conceptos.map((c) => [c.id, c])), Q = new Map(E.precalculos.cuentas.map((c) => [c.id, c]));
  const sol = join(E.solucion, 'pipeline'), esq = join(kit, 'mundo', 'esqueleto', 'pipeline');
  const A = [...C.escribes, ...C.vienen].map((n, i) => { const hueco = leer(esq, n), tuyo = i < C.escribes.length; return { n, tuyo, listo: tuyo ? leer(sol, n) : hueco, hueco }; });
  { const hay = (d) => readdirSync(d, { withFileTypes: true }).flatMap((x) => (x.isDirectory() ? hay(join(d, x.name)) : [relative(esq, join(d, x.name))])).filter((n) => !n.endsWith('.lock')), faltan = hay(esq).filter((n) => !A.some((a) => a.n === n)); if (faltan.length) fallar(`${pid}/${sid}: indice.json no dice nada de ${faltan.join(', ')}`); }
  const donde = (fid) => { const f = F.get(fid), a = A.find((x) => x.n === f.archivo) || fallar(`${sid}: ${f.archivo} no está en «escribes»`); return { a: a.n, listo: rango(a.listo, f.donde) || fallar(`${fid}: no encuentro ${f.donde} en ${a.n}`), hueco: rango(a.hueco, f.donde), f: f.donde }; };

  const concepto = (id) => { const c = K.get(id); return pliegue(`<b>${esc(c.termino)}</b> <span>${c.def}</span>`, `<p><b>Se parece a</b> ${c.analogia}</p><p><b>Por qué importa</b> ${c.importa}</p><p><b>La trampa</b> ${c.trampa}</p>`, 'pl--con'); };
  const cuenta = (id) => { const c = Q.get(id); return pliegue(`<b>Cuenta a mano</b> <span>${esc(c.pregunta)}</span>`, `<p class="mono">${esc(c.formula)}</p><p><b>Otro ejemplo</b> ${c.ref.cuenta}: <b>${c.ref.valor}</b></p><p><b>Tu cuenta</b> ${c.taller.cuenta}: <b>${c.taller.valor}</b></p><p>${c.decide}</p>${c.comprueba ? orden_(c.comprueba, 'Compruébalo') : ''}${c.confirma ? `<p><b>Lo confirmas en</b> ${c.confirma}</p>` : ''}`, 'pl--con'); };
  const PISTA = ['la idea', 'los pasos', 'casi el código'];
  const funcion = (id) => { const f = F.get(id), d = donde(id);
    return `<section class="fun" data-fun="${id}"><header><p>Código ${num.get(f.archivo)} de ${num.size} · escribes en <code>${esc(f.archivo)}</code></p><h3><code>${esc(f.firma)}</code></h3><button type="button" class="btn btn-2" data-ver="${id}" hidden>Ver en ${esc(f.archivo.split('/').pop())}, renglones ${d.listo[0]} a ${d.listo[1]}</button></header>
<p>${cod(f.hace)}</p><dl>${[['Entra', f.entra], ['Sale', f.sale], ['Su prueba', f.prueba], ['Error típico', f.error]].map(([t, x]) => `<div><dt>${t}</dt><dd>${cod(x)}</dd></div>`).join('')}</dl>
${f.pistas.map((x, i) => pliegue(`<b>Pista ${i + 1}</b> <span>${PISTA[i]}</span>`, `<p>${cod(x)}</p>`)).join('')}${consola(`uv run verificar.py ${f.id}`, '', 'Tu prueba')}</section>`; };
  const figura = (f) => `<figure class="fig"><div role="img" aria-label="${esc(f.alt)}">${leer(ROOT, f.svg)}</div><figcaption>${f.pie}</figcaption></figure>`;
  const EJ = join(ROOT, 'content', 'vision', pid, sid, 'ejemplos');
  const ejemplo = (id) => { if (!existsSync(join(EJ, `${id}.py`))) return ''; const t = leer(EJ, `${id}.py`), sal = leer(EJ, `${id}.txt`);
    return `<figure class="ej"><figcaption><span>Un ejemplo chico, completo · ${t.trim().split('\n').length} renglones</span><button type="button" data-copia="${esc(t)}" hidden>Copiar</button></figcaption><pre class="codigo-t" tabindex="0"><code>${archivo(t, 'x.py')}</code></pre><div class="ej__sal"><span>Lo que imprime</span><pre tabindex="0"><samp>${esc(sal.trimEnd())}</samp></pre></div></figure>`; };
  // mientras un paso no tenga su ejemplo completo (content/vision/<proyecto>/<estación>/ejemplos/), van sus ejemplos cortos
  const chico = (c) => { const t = (c.path || 'Un ejemplo').replace(/^ejemplo: /, ''); return `<figure class="ej"><figcaption><span>${esc(t[0].toUpperCase() + t.slice(1))}</span><button type="button" data-copia="${esc(c.code)}" hidden>Copiar</button></figcaption><pre class="codigo-t" tabindex="0"><code>${archivo(c.code, c.lang === 'python' ? 'x.py' : 'x.txt')}</code></pre></figure>${c.nota ? `<p class="nota">${c.nota}</p>` : ''}`; };
  const medios = Object.entries(C.medios || {}).map(([a, m]) => ({ a, ...m, html: existsSync(join(MEDIOS, `${m.medio}-animacion.html`)), mp4: existsSync(join(MEDIOS, `${m.medio}-para-que.mp4`)) })).filter((m) => m.html || m.mp4);
  const video = (m) => (m.mp4 ? `<figure class="vid"><video controls preload="none" playsinline poster="/vision/medios/${m.medio}-para-que.jpg" src="/vision/medios/${m.medio}-para-que.mp4"></video><figcaption>${esc(m.titulo)}</figcaption></figure>` : '');

  const escena = (o) => (viva ? ` data-escena="${esc(JSON.stringify({ modo: 'vivo', ...o }))}"` : '');
  const pasos = E.guiado.map((g, i) => {
    const n = g.n ?? i, ep = g.en_pagina || {}, fs = g.funciones || [];
    return `<article class="hoja" id="paso-${g.id}" data-paso="${g.id}"${escena(viva && (C.pasos[g.id] || fallar(`${pid}/${sid}: falta la escena de ${g.id}`)))}${fs[0] ? ` data-funcion="${fs[0]}"` : ''}>
<header class="titular"><h2 tabindex="-1">${esc(g.titulo)}</h2><p>${g.objetivo}</p></header>
<div class="prosa">${parr(g.explica)}</div>${(g.figuras || []).map(figura).join('')}${medios.filter((m) => m.de[0] === g.id).map(video).join('')}
${[...(ep.conceptos || (n ? [] : g.conceptos) || []).map(concepto), ...(ep.precalculos || []).map(cuenta)].join('')}
${ejemplo(g.id) || g.codigo.map(chico).join('')}${fs.map(funcion).join('')}
${g.comandos.map((c) => orden_(c)).join('')}
<p class="listo"><b>Listo cuando</b> ${g.verifica}</p>${g.ojo ? `<p class="ojo"><b>Ojo</b> ${g.ojo}</p>` : ''}
<label class="hecho-si"><input type="checkbox" data-hecho="${g.id}" disabled> Ya lo hice</label></article>`; }).join('\n');

  const i = lista.indexOf(est), sig = lista[i + 1], funs = E.guiado.flatMap((g) => g.funciones || []), nchecks = E.solo.objetivos.length;
  const riel = lista.map((x, k) => `<li><a href="${irA(pid, x)}"${x === est ? ' aria-current="page"' : ''} aria-label="${k + 1} ${esc(x.titulo)}"><b>${k + 1}</b><span>${esc(x.corto || x.titulo)}</span></a></li>`).join('');
  const seg = (id, txt, rot, otro) => `<li${otro ? ' class="otro"' : ''} data-ir="${id}"><a href="#${id}" aria-label="${esc(rot)}">${linea('M0 34H100', 'plana')}${linea(CRESTA, 'cresta')}<span>${txt}</span></a></li>`;
  const tira = `<ol class="pasos">${E.guiado.map((g, k) => seg(`paso-${g.id}`, g.n ?? k, `Paso ${g.n ?? k}: ${g.titulo}`)).join('')}${seg('solo', 'Solo', 'Ahora solo', 1)}${seg('fallas', 'Fallas', 'Algo se descompuso', 1)}${seg('repaso', 'Repaso', 'Lo que te llevas', 1)}</ol>`;
  const vista = viva ? '<div class="vista" role="group" aria-label="Qué ver"><button type="button" data-v="escena" aria-pressed="false">Escena</button><button type="button" data-v="dos" aria-pressed="true">Las dos</button><button type="button" data-v="codigo" aria-pressed="false">Código</button></div>'
    : '<div class="vista" role="group" aria-label="Qué ver"><button type="button" data-v="escena" aria-pressed="false">Lectura</button><button type="button" data-v="codigo" aria-pressed="false">Código</button></div>';
  const mapa = `<div class="dosl"><div><h3>Lo que entra</h3>${lista_(E.mapa.entra)}</div><div><h3>Lo que sale</h3>${lista_(E.mapa.sale)}</div></div>`;
  const elKit = pliegue('<b>Qué trae el kit</b> <span>Lo que ya viene, lo que escribes y qué es simulado</span>', `<p>${E.mundo.resumen}</p>${lista_(E.mundo.trae.map((x) => `<b>${x.que}</b> ${x.detalle}`))}<p><b>Lo tuyo</b></p>${lista_(E.mundo.tu_pipeline.map((x) => `<code>${esc(x.archivo)}</code> ${x.hace}`))}<p><b>Contra una planta de verdad</b></p>${lista_(E.mundo.sustituciones.map((x) => `<b>${x.nube}</b> Aquí: ${x.local}. ${x.diferencia}`))}`);
  const tamano = pliegue('<b>Aquí y en una línea de verdad</b> <span>Los mismos números, lado a lado</span>', `<dl class="lados">${E.mapa.escala.map((x) => `<div><dt>${x.que}</dt><dd><b>En la línea</b> ${x.ref}</dd><dd><b>En tu compu</b> ${x.taller}</dd></div>`).join('')}</dl>`);
  const nh = C.vienen.length, vienenTab = nh > 6;
  const cuerpo = `<div class="pag est${viva ? '' : ' sin3d'}" data-vista="dos"><header class="cab">${marca}<nav class="estaciones" aria-label="Estaciones${viva ? ' de este proyecto' : ' para empezar'}"><ol>${riel}</ol></nav><p class="avance" data-avance hidden></p></header>
<main id="contenido" class="taller"><section class="lectura" aria-label="La estación">${tira}
<div class="hojas" tabindex="0">
<section class="hoja" id="inicio"${escena(C.portada)}><header class="titular"><p class="miga"><a href="/vision/">${esc(I.nombre)}</a> · ${conMapa ? `<a href="/vision/${pid}/">${esc(M[pid].titulo)}</a> · ` : ''}estación ${i + 1} de ${lista.length}${viva ? '' : ' para empezar desde cero'}</p><h1 tabindex="-1">${esc(est.titulo)}</h1><p>${E.pregunta}</p></header>
<ul class="cifras"><li><b>${funs.length}</b>funciones</li><li><b>${C.escribes.length}</b>${C.escribes.length === 1 ? 'archivo' : 'archivos'}</li><li><b>${E.fallas.length}</b>fallas para encontrar</li></ul>
<div class="prosa">${parr(E.mapa.resumen)}</div>${mapa}
<h2>${mio.length > 1 ? 'Los códigos, en orden' : 'El código de esta estación'}</h2><ol class="orden">${mio.map((c) => `<li><b>${c.num}</b><div><code>${esc(c.n)}</code><span>${aPasos(c.pasos)}${c.vuelve ? ' · ya lo empezaste antes' : ''}</span></div></li>`).join('')}</ol>${conMapa ? `<p class="al-mapa"><a href="/vision/${pid}/">Ver los ${num.size} en el mapa</a></p>` : ''}
<h2>Arranca</h2><div class="prosa"><p>Necesitas:</p>${lista_(E.mundo.requisitos)}<p>Si quieres la teoría antes, está en Sensei: <a href="https://sensei.trueml.app/${est.lee.id}/">${esc(est.lee.titulo)}</a>.</p></div><p class="btns"><a class="btn btn-1" href="/kits/${slug}.zip" download>Bajar el kit<small>${(zip.length / 1048576).toFixed(1)} MB</small></a><a class="btn btn-2" href="#paso-${E.guiado[0].id}">Ir al paso 0</a></p>${consola(E.mundo.arranque, '', 'Terminal')}
<div>${elKit}${tamano}${pedir('Hazlo acompañado', E.prompts.guiado)}</div></section>
${pasos}
<section class="hoja" id="solo"${escena({ vista: 'celda' })} data-version="hueco"><header class="titular"><h2 tabindex="-1">Ahora solo</h2><p>El mismo kit, desde los archivos con huecos.</p></header><div class="prosa"><ol>${E.solo.reglas.map((x) => `<li>${x}</li>`).join('')}</ol></div>${consola('uv run mundo/reiniciar.py', '', 'Empieza de cero')}
<h2>Los ${nchecks} objetivos</h2><ol class="metas">${E.solo.objetivos.map((o) => `<li><p>${o.objetivo}</p><code>uv run verificar.py ${esc(o.check)}</code></li>`).join('')}</ol>${pedir('Que Claude Code solo mire', E.prompts.solo)}</section>
<section class="hoja" id="fallas"${escena(C.fallas)}><header class="titular"><h2 tabindex="-1">Algo se descompuso</h2><p>El kit descompone una de ${E.fallas.length} cosas y te cuenta la historia. Tú encuentras la causa.</p></header>
${consola('uv run romper.py', '', 'Descompón algo')}<div class="prosa"><p>${I.arreglar}</p></div>${consola('uv run romper.py --verificar', '', '¿Ya quedó?')}
<div class="prosa"><p>Si es tu primera vez, usa <code>uv run romper.py --mostrar</code>: Claude Code ve cuál es y te guía con preguntas. Si te rindes, <code>uv run romper.py --revelar</code> te la dice.</p></div>
<div>${pedir('Con ayuda', E.prompts.romper_ayuda)}${pedir('Sin ayuda', E.prompts.romper_solo)}${pliegue(`<b>Las ${E.fallas.length} fallas, con sus respuestas</b> <span>Ábrelo después de intentarlo</span>`, E.fallas.map((f) => pliegue(`<b>${esc(f.titulo)}</b> <span>${f.historia}</span>`, `<p><b>Lo que ves</b> ${f.sintoma}</p><p><b>Qué podría ser</b></p>${lista_(f.hipotesis)}${pliegue('<b>Cómo confirmarlo y el arreglo</b>', `${orden_(f.confirma)}<p><b>El arreglo</b> ${f.arreglo}</p>`)}`, 'pl--falla')).join(''))}</div></section>
<section class="hoja" id="repaso"${escena({ vista: 'celda' })}><header class="titular"><h2 tabindex="-1">Lo que te llevas</h2></header><div class="prosa"><p>${E.repaso.memo}</p><p>${E.repaso.trampa}</p></div>
<h2>Terminaste si</h2><div class="prosa">${lista_(E.listo)}</div><h2>Te lo podrían preguntar</h2><div>${E.repaso.entrevista.map((x) => pliegue(`<b>${esc(x.q)}</b>`, `<p>${x.a}</p>`)).join('')}</div>${sig ? `<a class="sigue" href="${irA(pid, sig)}"><span>Sigue la estación ${i + 2}</span><b>${esc(sig.titulo)}</b><span>${esc(sig.texto)}</span></a>` : `<a class="sigue" href="/vision/${viva ? '' : `${PRIMERO}/${I.programa[PRIMERO][0].id}/`}"><span>${viva ? 'Terminaste este proyecto' : 'Ya puedes empezar un proyecto'}</span><b>${esc(viva ? I.nombre : P[PRIMERO].titulo)}</b><span>${esc(viva ? 'Los otros cinco ya se pueden ver en 3D.' : P[PRIMERO].linea)}</span></a>`}</section>
</div>
<nav class="pie" aria-label="Cambiar de paso"><button type="button" class="btn btn-2" data-mueve="-1">Anterior</button>${vista}<button type="button" class="btn btn-2" data-mueve="1">Siguiente</button></nav></section>
<section class="maquina" aria-label="${viva ? 'La escena y el código' : 'El código'}">${viva ? `<div class="escena"><div class="lienzo" id="escena" data-proyecto="${pid}"><img src="/proyectos/${pid}/portada.webp" alt=""></div>${vista}</div>` : ''}
<div class="codigo"><div class="archivos-c"><div class="archivos" role="tablist" aria-label="Archivos">${A.map((a, k) => `<button type="button" role="tab" id="tab-${k}" aria-controls="arch-${k}" aria-selected="${k === 0}" tabindex="${k ? -1 : 0}" data-arch="${k}"${a.tuyo ? ' class="tuyo"' : vienenTab ? ' class="viene"' : ''}>${a.tuyo ? `<b>${num.get(a.n)}</b>` : ''}${esc(corto(a.n))}</button>`).join('')}</div>${vienenTab ? `<button type="button" class="mas" data-mas aria-expanded="false" data-cuantos="${nh}">Ver los ${nh} que ya vienen</button>` : ''}</div>
<div class="barra"><div class="modo" role="group" aria-label="Versión del archivo"><button type="button" data-modo="listo" aria-pressed="true">Completo</button><button type="button" data-modo="hueco" aria-pressed="false">Con huecos</button></div><span class="cuantos" data-n></span><button type="button" class="btn btn-1" data-correr hidden><svg viewBox="0 0 12 14" width="12" height="14" aria-hidden="true"><path d="M1 1l10 6-10 6z" fill="currentColor"/></svg>Míralo correr</button><button type="button" class="btn btn-2" data-copiar-archivo>Copiar</button></div>
${A.map((a, k) => `<div role="tabpanel" id="arch-${k}" aria-labelledby="tab-${k}" class="arch"${k ? ' hidden' : ''}><pre class="codigo-t" data-version="listo" tabindex="0"><code>${archivo(a.listo, a.n)}</code></pre>${a.tuyo ? `<pre class="codigo-t" data-version="hueco" tabindex="0" hidden><code>${archivo(a.hueco, a.n)}</code></pre>` : ''}</div>`).join('')}
<div class="vista-cel">${vista}</div></div></section></main></div>
<dialog class="corre" aria-label="Cómo corre el código"><header><p data-corre-t></p><button type="button" class="btn btn-2" data-cerrar>Cerrar</button></header><iframe title="Cómo corre el código, paso por paso" data-marco></iframe></dialog>`;
  const datos = { clave: `vision:${pid}/${sid}`, proyecto: viva ? pid : null, nombres: p.nombres, archivos: A.map((a) => ({ n: a.n, tuyo: a.tuyo, renglones: a.listo.trimEnd().split('\n').length, renglonesHueco: a.hueco.trimEnd().split('\n').length })), funciones: Object.fromEntries(funs.map((f) => [f, donde(f)])), medios: Object.fromEntries(medios.filter((m) => m.html).map((m) => [m.a, `/vision/medios/${m.medio}-animacion.html`])), pasos: E.guiado.length };
  return { slug, zip, medios, acento: p.acento, html: doc({ ruta: `/vision/${pid}/${sid}/`, titulo: `${viva ? `${p.titulo}: ${est.titulo.toLowerCase()}` : est.titulo} · ${I.nombre}`, desc: E.pregunta.replace(/<[^>]+>/g, ''), cuerpo, acento: p.acento, foto: viva ? pid : PRIMERO, datos }) };
}

// ---------------------------------------------------------------- el mapa de un proyecto: los códigos en orden, las carpetas y los equipos
function mapaDe(pid) {
  const p = P[pid], m = M[pid], { num, tramos } = ORDEN[pid], ult = tramos.at(-1).est, U = I.estaciones[`${pid}/${ult.id}`], base = I.programa.base;
  const primera = new Map(tramos.flatMap((t) => t.codigos.filter((c) => !c.vuelve).map((c) => [c.n, { ...c, est: t.est }])));
  const faltan = [...num.keys()].filter((n) => !m.codigos[n]), sobran = Object.keys(m.codigos).filter((n) => !num.has(n)); if (faltan.length || sobran.length) fallar(`mapas.json, ${pid}: falta ${faltan.join(', ') || 'nada'}; sobra ${sobran.join(', ') || 'nada'}`);
  const kit = [...U.escribes, ...U.vienen], raros = kit.filter((n) => !num.has(n) && !m.vienen[n]); if (raros.length) fallar(`mapas.json, ${pid}: «vienen» no dice nada de ${raros.join(', ')}`);
  // el árbol dice lo que de verdad trae el .zip
  { const z = zipNombres(deEst(ult.estacion)), hay = new Set(z.map((n) => n.split('/').slice(1).join('/')).map((n) => (n.includes('/') ? `${n.split('/')[0]}/` : n))), dice = new Set(['pipeline/', ...m.carpetas.otras.map((x) => x[0])]), d = [...hay].filter((x) => !dice.has(x)).concat([...dice].filter((x) => !hay.has(x))); if (d.length) fallar(`mapas.json, ${pid}: las carpetas no son las del kit: ${d.join(', ')}`); }
  const ruta = (n) => { const c = primera.get(n); return `${irA(pid, c.est)}#paso-${c.pasos[0].id}`; };
  const cita = (n) => { if (!num.has(n)) return `<span class="cita"><code>${esc(m.vienen[n] ? n : fallar(`mapas.json: no existe ${n}`))}</code></span>`; return `<a class="cita" href="${ruta(n)}"><b>${num.get(n)}</b><code>${esc(corto(n))}</code></a>`; };
  const parada = (t) => (c) => { const x = m.codigos[c.n], u = irA(pid, t.est);
    return `<li class="${[c.vuelve && 'vuelve', x.ensayo && 'ensayo'].filter(Boolean).join(' ')}"><a class="punto" href="${u}#paso-${c.pasos[0].id}" aria-label="Código ${c.num}: ${esc(corto(c.n))}">${c.num}</a><div><h3><code>${esc(corto(c.n)).replace(/([_-])/g, '$1<wbr>')}</code></h3><p>${esc(c.vuelve ? x.otra || fallar(`mapas.json: ${c.n} se repite y no dice «otra»`) : x.hace)}</p><p class="en">${aPasos(c.pasos, u)}</p></div></li>`; };
  const mapa = tramos.map((t, k) => `<section class="tramo${k % 2 ? ' al-reves' : ''}" style="--n:${t.codigos.length}"><header><h2><a href="${irA(pid, t.est)}">${k + 1}. ${esc(t.est.titulo)}</a></h2><p>${esc(m.entrega[t.est.id] || fallar(`mapas.json: falta lo que entrega ${t.est.id}`))}</p></header><ol>${t.codigos.map(parada(t)).join('')}</ol></section>`).join('');
  const rama = (nivel, nombre, texto, extra = '', cl = '') => `<li class="n${nivel}${cl}"><code>${extra}${esc(nombre)}</code><span>${cod(texto)}</span></li>`;
  const mios = [...num.keys()].map((n) => rama(1, n, m.codigos[n].hace, `<b>${num.get(n)}</b>`, m.codigos[n].ensayo ? ' ensayo' : '')).join('');
  const arbol = `<ul class="arbol">${rama(0, 'pipeline/', 'Tu código.')}${mios}${Object.entries(m.vienen).map(([n, t]) => rama(1, n, `Ya viene. ${t}`, '<b></b>')).join('')}${m.carpetas.otras.map(([n, t]) => rama(0, n, t)).join('')}</ul>`;
  const L = m.carpetas.linea, q = m.equipos, v = m.vuelta, carr = Object.keys(v.carriles), x = (c) => (carr.indexOf(c) * 100) / carr.length;
  const hilo = v.pasos.map(([c], i) => (i ? `V${100 * i}H${x(c).toFixed(2)}` : `M${x(c)} 0`)).join('');
  return doc({ ruta: `/vision/${pid}/`, foto: pid, titulo: `${m.titulo}: ${num.size} códigos, en orden · ${I.nombre}`, desc: m.bajada, acento: p.acento, cuerpo: `<div class="pag mapa"><header class="cab">${marca}<nav aria-label="En esta página"><a href="#carpetas">Carpetas</a><a href="#equipos">Equipos</a><a href="#pieza">Cada pieza</a></nav></header>
<main id="contenido"><section class="cabeza"><h1>${esc(m.titulo)}</h1><p class="intro">${esc(m.bajada)}</p><p class="btns"><a class="btn btn-1" href="${irA(pid, tramos[0].est)}">Empezar</a><a class="btn btn-2" href="/proyectos/${pid}/">Míralo en 3D</a></p></section>
<div class="linea-m">${mapa}</div>
<div class="clave"><p><i></i>Lo usa la celda de verdad</p><p><i class="h"></i>Solo sirve para simular o ensayar</p><p>${cod(m.antes)} ${base.map((b) => `<a href="${irA('base', b)}">${esc(b.titulo)}</a>`).join(' · ')}</p></div>
<section class="parte" id="carpetas"><header><h2>Las carpetas del proyecto</h2><p>${cod(m.carpetas.intro)}</p></header><div class="dos-a"><div><h3>El kit, en tu computadora</h3>${arbol}</div><div><h3>${esc(L.titulo)}</h3><p>${cod(L.intro)}</p><ul class="arbol">${L.arbol.map((r) => rama(...r)).join('')}</ul><h3>Baja el kit de tu estación</h3><p class="bajar">${tramos.map((t, k) => `<a class="btn btn-2" href="/kits/${deEst(t.est.estacion).slug}.zip" download aria-label="Bajar el kit de ${esc(t.est.titulo)}">${k + 1}. ${esc(t.est.titulo)}</a>`).join('')}</p></div></div></section>
<section class="parte" id="equipos"><header><h2>${esc(q.titulo)}</h2><p>${esc(q.intro)}</p></header><dl class="equipos">${q.lista.map((e) => `<div><dt>${esc(e.que)}</dt><dd><b>${esc(e.como)}</b></dd><dd>${esc(e.detalle)}${e.archivo ? ` ${cita(e.archivo)}` : ''}</dd></div>`).join('')}</dl><p class="otros">${esc(q.otros)}</p></section>
<section class="parte" id="pieza"><header><h2>${esc(v.titulo)}</h2><p>${esc(v.intro)}</p></header><div class="vuelta" style="--k:${carr.length}"><ul class="carriles" aria-hidden="true">${carr.map((c) => `<li>${esc(v.carriles[c])}</li>`).join('')}</ul><div class="hilo"><svg viewBox="0 0 100 ${100 * v.pasos.length}" preserveAspectRatio="none" aria-hidden="true"><path d="${hilo}"/></svg><ol>${v.pasos.map(([c, t, d, a], i) => `<li style="--col:${carr.indexOf(c) + 1};--fila:${i + 1}"><p class="en">${esc(v.carriles[c])}</p><h3>${esc(t)}</h3><p>${esc(d)}</p><p class="citas">${a.map(cita).join('')}</p></li>`).join('')}</ol></div></div></section></main>
<footer><p class="aviso">Todo es simulado: la cámara, las piezas y la banda. Nada se probó con el equipo de una planta, y estos programas nunca protegen a una persona.</p></footer></div>` });
}

// ---------------------------------------------------------------- la entrada: seis proyectos, cada uno con lo suyo
function entrada() {
  const listas = [PRIMERO], otros = orden.filter((id) => !I.programa[id]), id = listas[0], p = P[id], l = I.programa[id];
  const foto = (x, cl, extra = '') => `<img${cl ? ` class="${cl}"` : ''} src="/proyectos/${x}/portada.webp" alt="" width="1280" height="800"${extra}>`;
  const FLECHA = '<svg viewBox="0 0 28 28" aria-hidden="true"><path d="M4 14h20M16 6l8 8-8 8"/></svg>';
  return doc({ ruta: '/vision/', foto: id, titulo: `${I.nombre}: prográmala desde cero`, desc: I.bajada, acento: p.acento, cuerpo: `<div class="pag"><header class="cab">${marca}<nav aria-label="Secciones"><a href="#proyectos">Proyectos</a><a href="#desde-cero">Desde cero</a><a href="/">Servidores</a></nav></header>
<main id="contenido"><section class="portada" id="${id}">${foto(id, 'foto')}<div><h1>${esc(I.nombre)}</h1><p class="intro">${esc(I.bajada)}</p></div>${foto(id, 'foto-cel')}
<div class="destacado"><h2>${esc(p.titulo)}</h2><p>${esc(p.linea)}</p><div class="btns"><a class="btn btn-1" href="/vision/${id}/${l[0].id}/">Prográmalo</a><a class="btn btn-2" href="/vision/${id}/">Ver el mapa</a><a class="btn btn-2" href="/proyectos/${id}/">Míralo en 3D</a></div></div>
<ol class="perfil">${l.map((e, k) => `<li style="--i:${k}"><a href="${irA(id, e)}">${linea('M0 46H24C34 46 32 8 42 8S50 46 60 46H100')}<h3><b>${k + 1}</b>${esc(e.titulo)}</h3><p>${esc(e.texto)}</p></a></li>`).join('')}</ol></section>
<section class="antes" id="desde-cero"><div><h2>¿Nunca has programado visión?</h2><p>Estas dos estaciones van antes que cualquier proyecto.</p></div><ul>${I.programa.base.map((b) => `<li><a class="leccion" href="${irA('base', b)}"><h3>${esc(b.titulo)}</h3><p>${esc(b.texto)}</p>${FLECHA}</a></li>`).join('')}</ul></section>
<section class="escenas" id="proyectos" aria-label="Proyectos para ver en 3D">${otros.map((x, k) => `<article id="${x}" class="${['g7', 'g5'][k] || ''}" style="--c:${P[x].acento}"><figure>${foto(x, '', ' loading="lazy"')}</figure><h2>${esc(P[x].titulo)}</h2><p>${esc(P[x].linea)}</p><a class="btn btn-2" href="/proyectos/${x}/">Míralo en 3D</a><p class="falta">Sus estaciones para programarlo todavía no existen.</p></article>`).join('')}</section></main>
<footer><p class="aviso">Todo es simulado: las cámaras, las piezas y las máquinas. Nada se probó con el equipo de una planta, y estos programas nunca protegen a una persona.</p></footer></div>` });
}

/** Escribe todo lo de /vision/ en OUT, menos las páginas: regresa { paginas: { ruta: html }, propio: [lo que cambia el BUILD] }. */
export function construirVision(OUT) {
  const D = join(OUT, 'vision'); for (const d of ['medios', 'letras']) mkdirSync(join(D, d), { recursive: true }); mkdirSync(join(OUT, 'kits'), { recursive: true });
  const paginas = { '/vision/': entrada(), ...Object.fromEntries(Object.keys(M).filter((k) => P[k]).map((k) => [`/vision/${k}/`, mapaDe(k)])) };
  for (const k of Object.keys(I.estaciones)) {
    const x = estacion(...k.split('/')); paginas[`/vision/${k}/`] = x.html; writeFileSync(join(OUT, 'kits', `${x.slug}.zip`), x.zip);
    for (const m of x.medios) { for (const s of ['para-que.mp4', 'para-que.jpg']) if (existsSync(join(MEDIOS, `${m.medio}-${s}`))) copyFileSync(join(MEDIOS, `${m.medio}-${s}`), join(D, 'medios', `${m.medio}-${s}`));
      if (m.html) writeFileSync(join(D, 'medios', `${m.medio}-animacion.html`), vestir(leer(MEDIOS, `${m.medio}-animacion.html`), m, x.acento)); }
  }
  for (const f of ['vision.css', 'estacion.js', 'icono.svg']) copyFileSync(join(ROOT, 'site', 'vision', f), join(D, f));
  for (const f of readdirSync(join(ROOT, 'site', 'vision', 'letras'))) if (!f.endsWith('.md')) copyFileSync(join(ROOT, 'site', 'vision', 'letras', f), join(D, 'letras', f));
  return { paginas, propio: ['vision.css', 'estacion.js'].map((f) => leer(ROOT, 'site', 'vision', f)) };
}
