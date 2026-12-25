// «Proyectos de visión»: /proyectos/ y /proyectos/<id>/. Cada proyecto vive en content/proyectos/<id>/:
//   es.json, en.json (la misma forma), hechos.json (cada número, con su fuente, su cuenta o «supuesto»), kit/ (el código
//   que se enseña tal cual y se baja, con kit/salida/ = lo que imprimió de verdad) y portada.webp (sale de la escena).
// El motor de números es motor/proyectos/<id>.mjs (calcular) y la escena, site/proyectos/<id>.js (construir). El
// contrato completo, en docs/guia-proyectos-vision.md.
import { existsSync, readFileSync, readdirSync, statSync } from 'node:fs';
import { join } from 'node:path';
import { pathToFileURL } from 'node:url';
import { resumenCableado, revisarCableado } from './cableado.mjs';

const UNIDADES = String.raw`mm|cm|km|µm|um|nm|m\/s|m²|ms|µs|us|ns|s|min|h|fps|kfps|W|kW|V|VDC|VAC|A|mA|GB|MB|TB|Gbps|Mbps|MP|px|píxeles|pixels|Hz|kHz|MHz|kg|g|N|bar|°C|°|lux|lm|%|FPS|cuadros|frames|botellas|bottles|piezas|parts`;
const MANO = new RegExp(String.raw`(?<![\w{.-])\d[\d,.]*\s?(?:${UNIDADES})(?![\w])`, 'u');
const FASES = ['armado', 'software', 'produccion'];
const TIPOS_CTRL = ['rango', 'opciones'];

export async function cargarProyectos(ROOT, solo = null) {
  const dir = join(ROOT, 'content', 'proyectos'), indice = JSON.parse(readFileSync(join(dir, 'indice.json'), 'utf8')), lista = [], comun = JSON.parse(readFileSync(join(dir, 'cableado-comun.json'), 'utf8'));
  const leer = (...p) => readFileSync(join(dir, ...p), 'utf8');
  for (const id of indice.orden) {
    if (solo && id !== solo) continue;
    if (!existsSync(join(dir, id, 'es.json'))) continue;
    const kit = {}, dk = join(dir, id, 'kit');
    const andar = (sub) => { for (const f of readdirSync(join(dk, sub))) { if (/^(\.|__pycache__|node_modules|datos_generados)/.test(f)) continue; const r = sub ? `${sub}/${f}` : f; if (statSync(join(dk, r)).isDirectory()) andar(r); else if (statSync(join(dk, r)).size < 400000) kit[r] = join(dk, r); } };
    if (existsSync(dk)) andar('');
    lista.push({ id, programa: (indice.programa || {})[id] || null, num: lista.length + 1, es: JSON.parse(leer(id, 'es.json')), en: existsSync(join(dir, id, 'en.json')) ? JSON.parse(leer(id, 'en.json')) : null, hechos: JSON.parse(leer(id, 'hechos.json')), kit,
      portada: existsSync(join(dir, id, 'portada.webp')) ? join(dir, id, 'portada.webp') : null, motor: await import(pathToFileURL(join(ROOT, 'motor', 'proyectos', `${id}.mjs`)).href) });
    // el plano eléctrico: sus números son los de hechos.json más los comunes (normas, calibres y equipo que se repite)
    const P = lista.at(-1); P.cableado = existsSync(join(dir, id, 'cableado.json')) ? JSON.parse(leer(id, 'cableado.json')) : null; P.cabColores = comun.colores;
    P.cabRepetidos = P.hechos.filter((h) => comun.hechos.some((x) => x.id === h.id)).map((h) => h.id); P.cabH = Object.fromEntries([...comun.hechos, ...P.hechos].map((h) => [h.id, h]));
  }
  return { indice, lista };
}

const NUM = (lang) => ({ num: (x, d = 0) => (Number.isFinite(x) ? x.toLocaleString('en-US', { minimumFractionDigits: d, maximumFractionDigits: d }) : '∞'), lang });
export const hechosN = (P) => Object.fromEntries(P.hechos.filter((h) => typeof h.n === 'number').map((h) => [h.id, h.n]));
export const inicialDe = (t) => Object.fromEntries(t.juega.controles.map((c) => [c.id, c.valor]));

// colores de sintaxis, al construir: comentarios, cadenas, números y palabras clave (Python, YAML, texto estructurado, bash)
const CLAVES = { python: 'def|class|return|if|elif|else|for|while|in|not|and|or|import|from|as|with|try|except|finally|raise|yield|lambda|None|True|False|async|await|global|pass|break|continue|is|assert', st: 'PROGRAM|END_PROGRAM|VAR|VAR_INPUT|VAR_OUTPUT|END_VAR|IF|THEN|ELSIF|ELSE|END_IF|FOR|TO|DO|END_FOR|CASE|OF|END_CASE|FUNCTION_BLOCK|END_FUNCTION_BLOCK|TRUE|FALSE|AND|OR|NOT|AT|ARRAY|MOD', yaml: 'true|false|null', bash: 'sudo|cd|export|if|then|fi|for|do|done', cpp: 'void|int|float|bool|const|constexpr|static|return|if|else|for|while|volatile|unsigned|struct|include|define|auto|true|false', toml: 'true|false', texto: '' };
export function colorear(txt, leng, esc) {
  const com = leng === 'st' ? String.raw`\(\*[\s\S]*?\*\)|\/\/[^\n]*` : leng === 'cpp' ? String.raw`\/\/[^\n]*|\/\*[\s\S]*?\*\/` : leng === 'texto' ? String.raw`(?!)` : String.raw`#[^\n]*`;
  const cad = leng === 'python' ? String.raw`"""[\s\S]*?"""|f?"(?:\\.|[^"\\\n])*"|f?'(?:\\.|[^'\\\n])*'` : leng === 'texto' ? '(?!)' : String.raw`"(?:\\.|[^"\\\n])*"|'(?:\\.|[^'\\\n])*'`;
  const re = new RegExp(`(${cad})|(${com})|\\b(${CLAVES[leng] || '(?!)'})\\b|\\b(\\d[\\d_.]*)\\b`, 'g'); let o = '', i = 0;
  if (leng === 'texto') return esc(txt);
  for (const m of txt.matchAll(re)) { o += esc(txt.slice(i, m.index)); const c = m[1] ? 'cad' : m[2] ? 'com' : m[3] ? 'cla' : 'num'; o += `<span class="k-${c}">${esc(m[0])}</span>`; i = m.index + m[0].length; }
  return o + esc(txt.slice(i));
}
const LENG = { py: 'python', st: 'st', yaml: 'yaml', yml: 'yaml', sh: 'bash', cpp: 'cpp', ino: 'cpp', toml: 'toml', txt: 'texto', md: 'texto', script: 'python', service: 'toml', json: 'yaml' };

function forma(a, b, ruta, mal) {
  if (Array.isArray(a)) { if (!Array.isArray(b) || a.length !== b.length) { mal(`${ruta}: la lista no mide lo mismo`); return; } a.forEach((x, i) => forma(x, b[i], `${ruta}[${i}]`, mal)); return; }
  if (a && typeof a === 'object') { if (!b || typeof b !== 'object') { mal(`${ruta}: falta`); return; } for (const k of new Set([...Object.keys(a), ...Object.keys(b)])) { if (!(k in a) || !(k in b)) mal(`${ruta}.${k}: solo está en un idioma`); else forma(a[k], b[k], `${ruta}.${k}`, mal); } return; }
  if (typeof a !== typeof b) mal(`${ruta}: otro tipo`);
  if (typeof a === 'string') { const ma = [...a.matchAll(/\{[a-z0-9_]+\}/g)].map(String).sort().join(), mb = [...String(b).matchAll(/\{[a-z0-9_]+\}/g)].map(String).sort().join(); if (ma !== mb) mal(`${ruta}: los marcadores no son los mismos (${ma} contra ${mb})`); }
  if (typeof a === 'number' && a !== b) mal(`${ruta}: ${a} contra ${b}`);
}

// c: lo que da build.mjs → { LANG, T, esc, crearTexto, globos, pie, pagina, PRE, errores }
export function paginaProyecto(P, todos, c) {
  const { LANG, T, esc, crearTexto, globos, pie, pagina, errores, VER } = c, t = P[LANG], S = T.proyectos, donde = `proyectos/${P.id} (${LANG})`;
  const mal = (m) => errores.push(`${donde}: ${m}`);
  if (!t) { mal('falta el archivo de este idioma'); return ''; }
  if (LANG === 'en') forma(P.es, P.en, '', mal);
  const val = (h) => (LANG === 'en' && h.valor_en !== undefined ? h.valor_en : h.valor);
  const V = {}; for (const h of P.hechos) {
    if (V[h.id] !== undefined) mal(`hecho repetido: ${h.id}`); V[h.id] = val(h);
    if (!h.que || !h.que_en) mal(`hecho ${h.id}: falta «que» o «que_en»`);
    if (!(h.supuesto || h.calculo || (h.fuente && /^https:\/\//.test(h.url || '') && /^\d{4}-\d\d-\d\d$/.test(h.fecha || '')))) mal(`hecho ${h.id}: necesita fuente + url + fecha, o «calculo», o «supuesto»`);
  }
  if (LANG === 'es') { for (const m of revisarCableado(P)) mal(`cableado: ${m}`); for (const x of P.cabRepetidos) mal(`el hecho «${x}» ya está en cableado-comun.json`); }
  const usados = new Set(); const { inline } = crearTexto(V, usados, donde);
  (function revisar(o, r) { if (typeof o === 'string') { const m = o.replace(/`[^`]*`/g, '').replace(/\[\[[^\]]*\]\]/g, '').match(MANO); if (m) mal(`${r}: «${m[0]}» escrito a mano; ponlo en hechos.json y usa {marcador}`); } else if (o && typeof o === 'object') for (const k in o) if (!['escena', 'archivo', 'comando', 'codigo', 'textos', 'unidad'].includes(k)) revisar(o[k], `${r}.${k}`); })(t, '');
  const escena = (e) => `data-escena="${esc(JSON.stringify(e))}"`;
  const parrafos = (l) => (l || []).map((p) => `<p>${inline(p)}</p>`).join('');
  const lista = (l, cl = '') => (l && l.length ? `<ul class="proy-lista ${cl}">${l.map((x) => `<li>${inline(x)}</li>`).join('')}</ul>` : '');
  const codigo = (k) => {
    if (!P.kit[k.archivo]) { mal(`kit/${k.archivo} no existe`); return ''; }
    if (!/\.[a-z0-9]+$/i.test(k.archivo)) mal(`kit/${k.archivo}: ponle una extensión; en vivo, una ruta sin punto recibe una diagonal y no baja`);
    let txt = readFileSync(P.kit[k.archivo], 'utf8');
    if (k.region) { const m = txt.match(new RegExp(String.raw`^[^\n]*region ${k.region}\b[^\n]*\n([\s\S]*?)^[^\n]*endregion`, 'm')); if (!m) { mal(`kit/${k.archivo}: no tiene la región «${k.region}»`); return ''; } txt = m[1]; const s = Math.min(...txt.split('\n').filter((l) => l.trim()).map((l) => l.match(/^ */)[0].length)); txt = txt.split('\n').map((l) => l.slice(s)).join('\n'); }
    txt = txt.split('\n').filter((l) => !/^\s*(#|\/\/|\(\*) ?(end)?region\b/.test(l)).join('\n').trim(); const ext = k.archivo.split('.').pop(), n = txt.split('\n').length;
    const url = `/proyectos/${P.id}/kit/${k.archivo}`;
    const cuerpo = `<pre class="proy-cod" tabindex="0" lang="es"><code>${colorear(txt, LENG[ext] || 'texto', esc)}</code></pre>`;
    let sal = ''; if (k.salida) { if (!P.kit[k.salida]) mal(`kit/${k.salida} no existe`); else sal = `<figure class="proy-sal"><figcaption>${esc(S.salida)}</figcaption><pre class="proy-cod proy-cod--sal" tabindex="0" lang="es"><code>${esc(readFileSync(P.kit[k.salida], 'utf8').trim())}</code></pre></figure>`; }
    return `<figure class="proy-fig"><figcaption><code>${esc(k.archivo)}</code><span><button type="button" class="proy-copia" data-copiar hidden>${esc(S.copiar)}</button><a href="${url}" download>${esc(S.bajar)}</a></span></figcaption>${n > 26 ? `<details><summary>${esc(S.ver_codigo.replace('{n}', n))}</summary>${cuerpo}</details>` : cuerpo}</figure>${sal}`;
  };
  // las tarjetas de la columna: cada una le dice a la escena qué enseñar
  const vistas = []; const puestas = [];
  const tarjeta = (id, cl, e, html, titulo) => { vistas.push([id, titulo]); return `<section class="proy-t ${cl}" id="${id}" ${escena(e)} aria-labelledby="${id}-t">${html}</section>`; };
  const h = (id, x, n = '', nivel = 3) => `<h${nivel} id="${id}-t">${n ? `<span class="proy-n">${n}</span>` : ''}${inline(x)}</h${nivel}>`;
  const cab = (id, k) => `<header class="proy-cab" id="${id}"><p class="eyebrow">${esc(S.partes[k].n)}</p><h2>${esc(S.partes[k].t)}</h2><p>${esc(S.partes[k].l)}</p></header>`;
  // el proyecto que ya se programa en /vision/ lo dice dos veces: al abrir y al terminar. Esas estaciones están solo en español
  const es = LANG === 'es' ? '' : ' hreflang="es"';
  const dojo = P.programa ? `<div class="proy-dojo"><p>${inline(S.dojo.que)}</p><p><a class="btn btn--primario" href="${esc(P.programa.inicio)}"${es}>${esc(S.dojo.boton)} →</a></p><p class="proy-dojo__s">${inline(S.dojo.saltar.replace('{url}', P.programa.proyecto))}</p></div>` : '';
  const out = [];
  out.push(tarjeta('inicio', 'proy-t--inicio', { modo: 'vivo', ...t.intro.escena }, `<p class="eyebrow"><a href="/proyectos/">← ${esc(S.titulo)}</a></p><h1 id="inicio-t">${inline(t.titulo)}</h1><p class="bajada">${inline(t.linea)}</p>${parrafos(t.intro.parrafos)}<dl class="proy-datos">${t.intro.datos.map((d) => `<div><dt>${inline(d.que)}</dt><dd>${inline(d.valor)}</dd></div>`).join('')}</dl>${dojo}<p class="proy-baja">${esc(S.baja)}</p>`, t.titulo));
  out.push(cab('p-idea', 'idea'));
  t.idea.forEach((x, i) => out.push(tarjeta(`idea-${i + 1}`, '', { modo: 'vivo', ...x.escena }, `${h(`idea-${i + 1}`, x.titulo)}${parrafos(x.parrafos)}${x.regla ? `<p class="proy-regla">${inline(x.regla)}</p>` : ''}`, x.titulo)));
  out.push(cab('p-piezas', 'piezas'));
  out.push(tarjeta('piezas', '', { modo: 'despiece', ...t.piezas.escena }, `${h('piezas', t.piezas.titulo)}${parrafos(t.piezas.parrafos)}<ul class="proy-piezas">${t.piezas.lista.map((p) => `<li><button type="button" data-pieza="${esc(p.id)}" disabled><b>${inline(p.nombre)}</b></button><p>${inline(p.para)}</p>${p.ficha ? `<p class="proy-ficha">${inline(p.ficha)}</p>` : ''}</li>`).join('')}</ul>`, t.piezas.titulo));
  let n = 0;
  for (const f of FASES) {
    const ps = t.pasos.filter((p) => p.fase === f); if (!ps.length) { mal(`no hay pasos de la fase ${f}`); continue; }
    out.push(cab(`p-${f}`, f));
    for (const p of ps) {
      n++; const id = `paso-${p.id}`, pon = (p.escena && p.escena.pon) || []; if (f === 'armado') { if (!pon.length && !p.sin_piezas) mal(`paso ${p.id}: en el armado cada paso pone algo (escena.pon) o dice «sin_piezas»`); puestas.push(...pon); }
      const e = { ...(p.escena || {}), modo: f === 'armado' ? 'armar' : 'vivo', ...(f === 'armado' ? { puestas: [...puestas], nuevas: pon } : {}) }; delete e.pon;
      out.push(tarjeta(id, `proy-t--${f}`, e, `${h(id, p.titulo, n)}${parrafos(p.que)}${p.como ? `<ol class="proy-como">${p.como.map((x) => `<li>${inline(x)}</li>`).join('')}</ol>` : ''}${(p.codigo || []).map(codigo).join('')}${p.comando ? `<pre class="proy-cod proy-cod--cmd" tabindex="0"><code>${esc(p.comando)}</code></pre>` : ''}${p.seguridad ? `<p class="proy-ojo"><b>${esc(S.seguridad)}</b> ${inline(p.seguridad)}</p>` : ''}<p class="proy-ok"><b>${esc(S.comprueba)}</b> ${inline(p.comprueba)}</p>`, p.titulo));
    }
  }
  // «Cabléalo»: va entre el armado y el software, con la escena ya armada
  if (P.cableado) { const c0 = out.findIndex((x) => x.includes('id="p-software"')); const v0 = vistas.length; const card = tarjeta('plano', '', { modo: 'vivo', ...P.cableado.escena }, `${h('plano', S.cableado.titulo)}${resumenCableado(P, { LANG, T, esc, inline })}`, S.cableado.titulo); vistas.length = v0; out.splice(c0, 0, cab('p-cableado', 'cableado'), card); }
  // «Juega con los números»: los controles, las lecturas y los casos; todo sale de motor/proyectos/<id>.mjs
  const J = t.juega, ini = inicialDe(t), N = hechosN(P), fm = NUM(LANG);
  for (const k of J.controles) if (!TIPOS_CTRL.includes(k.tipo)) mal(`control ${k.id}: tipo ${k.tipo}`);
  const corre = (e) => { try { return P.motor.calcular(e, { N, T: J.textos, f: fm }); } catch (x) { mal(`calcular: ${x.message}`); return { lecturas: {}, frase: '' }; } };
  const r0 = corre(ini); for (const l of J.lecturas) if (!r0.lecturas[l.id]) mal(`calcular() no da la lectura ${l.id}`);
  const ctrl = (k) => (k.tipo === 'rango'
    ? `<div class="proy-ctrl"><label for="c-${k.id}">${inline(k.etiqueta)}</label><output for="c-${k.id}" data-o="${k.id}">${fm.num(k.valor, k.dec || 0)} ${esc(k.unidad || '')}</output><input type="range" id="c-${k.id}" data-c="${k.id}" min="${k.min}" max="${k.max}" step="${k.paso}" value="${k.valor}" disabled></div>`
    : `<div class="proy-ctrl" role="group" aria-label="${esc(k.etiqueta)}"><span class="proy-ctrl__l">${inline(k.etiqueta)}</span><div class="proy-ops">${k.opciones.map((o) => `<button type="button" data-c="${k.id}" data-v="${esc(String(o.v))}" aria-pressed="${o.v === k.valor}" disabled>${inline(o.t)}</button>`).join('')}</div></div>`);
  const lect = (l, r) => { const x = r.lecturas[l.id] || { v: '—', clase: '' }; return `<div class="lectura lectura--${x.clase || 'neutra'}" data-l="${l.id}"><span class="lectura__l">${inline(l.etiqueta)}</span><span class="lectura__v" data-valor>${esc(x.v)}</span><span class="lectura__m" data-nota>${esc(x.nota || l.ayuda || '')}</span></div>`; };
  out.push(cab('p-juega', 'juega'));
  out.push(tarjeta('juega', 'proy-t--juega', { modo: 'vivo', ...J.escena }, `${h('juega', J.titulo)}${parrafos(J.parrafos)}<div class="proy-esc" role="group" aria-label="${esc(S.casos)}">${J.casos.map((x, i) => `<button type="button" data-caso="${i}" disabled>${inline(x.nombre)}</button>`).join('')}</div><p class="proy-frase" data-frase aria-live="polite">${esc(r0.frase || '')}</p><div class="lecturas__grid">${J.lecturas.map((l) => lect(l, r0)).join('')}</div>${J.controles.map(ctrl).join('')}`, J.titulo));
  out.push(`<details class="proy-t proy-t--mas"><summary>${esc(S.casos_tabla)}</summary><div class="proy-tabla"><table><thead><tr><th>${esc(S.caso)}</th>${J.lecturas.map((l) => `<th>${inline(l.etiqueta)}</th>`).join('')}<th>${esc(S.que_pasa)}</th></tr></thead><tbody>${J.casos.map((x) => { const r = corre({ ...ini, ...x.estado }); return `<tr><th>${inline(x.nombre)}</th>${J.lecturas.map((l) => `<td>${esc((r.lecturas[l.id] || {}).v ?? '—')}</td>`).join('')}<td>${inline(x.que_pasa)}</td></tr>`; }).join('')}</tbody></table></div></details>`);
  out.push(cab('p-fallas', 'fallas'));
  t.fallas.forEach((x, i) => out.push(tarjeta(`falla-${i + 1}`, 'proy-t--falla', { modo: 'vivo', ...x.escena }, `${h(`falla-${i + 1}`, x.sintoma)}<p><b>${esc(S.causa)}</b> ${inline(x.causa)}</p><p><b>${esc(S.arreglo)}</b> ${inline(x.arreglo)}</p>`, x.sintoma)));
  const archivos = Object.keys(P.kit).sort();
  const fuentes = P.hechos.filter((x) => x.url), cuentas = P.hechos.filter((x) => x.calculo), sup = P.hechos.filter((x) => x.supuesto), que = (x) => esc(LANG === 'en' ? x.que_en : x.que);
  const sig = todos[(todos.indexOf(P) + 1) % todos.length];
  // va en la columna: así la escena sigue fija mientras se lee la última falla
  out.push(`<section class="seccion"><h2>${esc(S.honesto)}</h2>${lista(t.honesto)}</section>`);
  const pieP = `<div class="proy-pie">${dojo ? `<section class="seccion"><h2>${esc(S.dojo.titulo)}</h2>${dojo}</section>` : ''}<section class="seccion"><h2>${esc(S.kit)}</h2><p>${esc(S.kit_l)}</p><ul class="proy-kit">${archivos.map((f) => `<li><a href="/proyectos/${P.id}/kit/${f}" download><code>${esc(f)}</code></a></li>`).join('')}</ul></section>
<details class="seccion"><summary>${esc(S.fuentes.replace('{n}', fuentes.length))}</summary><ul class="proy-fuentes">${fuentes.map((x) => `<li>${que(x)}: <b>${esc(val(x))}</b>. <a href="${esc(x.url)}" rel="noopener">${esc(x.fuente)}</a> <small>${esc(x.fecha)}</small></li>`).join('')}</ul>${cuentas.length ? `<h3>${esc(S.cuentas)}</h3><ul class="proy-fuentes">${cuentas.map((x) => `<li>${que(x)}: <b>${esc(val(x))}</b>. ${esc(LANG === 'en' ? x.calculo_en || x.calculo : x.calculo)}</li>`).join('')}</ul>` : ''}${sup.length ? `<h3>${esc(S.supuestos)}</h3><ul class="proy-fuentes">${sup.map((x) => `<li>${que(x)}: <b>${esc(val(x))}</b></li>`).join('')}</ul>` : ''}</details>
${sig !== P ? `<a class="proy-sig" href="/proyectos/${sig.id}/"><span>${esc(S.siguiente)}</span><b>${inline(sig[LANG] ? sig[LANG].titulo : sig.es.titulo)} →</b></a>` : ''}</div>`;
  const nav = ['idea', 'piezas', 'armado', ...(P.cableado ? ['cableado'] : []), 'software', 'produccion', 'juega', 'fallas'].map((k) => `<a href="#p-${k}">${esc(S.partes[k].t)}</a>`).join('');
  const contenido = `<div class="proy" style="--proy:${esc(P.es.acento)}">
<div class="proy__esc" id="escena" data-proyecto="${P.id}">${P.portada ? `<img class="proy__img" src="/proyectos/${P.id}/portada.webp" alt="" width="1280" height="800">` : ''}<nav class="proy__nav" aria-label="${esc(S.partes_aria)}">${nav}</nav><div class="proy__barra"><span class="proy__paso" data-paso></span><span class="proy__bts"><button type="button" data-anterior aria-label="${esc(S.anterior)}" disabled>↑</button><button type="button" data-siguiente aria-label="${esc(S.sigue)}" disabled>↓</button><button type="button" data-despiece aria-pressed="false" disabled>${esc(S.despiece)}</button><button type="button" data-centrar disabled>${esc(S.centrar)}</button></span></div></div>
<div class="proy__col">${out.join('\n')}</div></div>
${pieP}${pie(inline)}${globos(usados)}`;
  const datos = { id: P.id, lang: LANG, nombres: Object.fromEntries(t.piezas.lista.map((p) => [p.id, p.corto || p.nombre.replace(/[*`]/g, '')])), juega: { controles: J.controles.map((k) => ({ id: k.id, tipo: k.tipo, valor: k.valor, dec: k.dec || 0, unidad: k.unidad || '' })), lecturas: J.lecturas.map((l) => ({ id: l.id, ayuda: l.ayuda || '' })), casos: J.casos.map((x) => ({ estado: x.estado, que_pasa: inline(x.que_pasa) })), textos: J.textos }, N, textos: { copiado: S.copiado, de: S.de } };
  return pagina({ path: `/proyectos/${P.id}/`, title: `${t.titulo} · ${T.sitio.nombre}`, desc: t.desc, contenido, app: 'proyecto', datosPagina: `<script type="application/json" id="proyecto-datos">${JSON.stringify(datos).replace(/</g, '\\u003c')}</script>` });
}

export function tarjetasProyectos(lista, c) {
  const { LANG, esc, crearTexto, T } = c, { inline } = crearTexto({}, new Set(), 'proyectos', false);
  return lista.map((P) => { const t = P[LANG] || P.es, V = Object.fromEntries(P.hechos.map((h) => [h.id, LANG === 'en' && h.valor_en !== undefined ? h.valor_en : h.valor])), { inline: il } = crearTexto(V, new Set(), `proyectos/${P.id}`);
    return `<li class="proy-c" style="--proy:${esc(P.es.acento)}"><a href="/proyectos/${P.id}/">${P.portada ? `<img src="/proyectos/${P.id}/portada.webp" alt="" width="1280" height="800" loading="lazy">` : '<span class="proy-c__sin"></span>'}<span class="proy-c__txt"><b>${inline(t.titulo)}</b><span>${il(t.linea)}</span></span></a></li>`; }).join('');
}
export function indiceProyectos(lista, c) {
  const { T, esc, crearTexto, pie, globos, pagina } = c, S = T.proyectos, usados = new Set(), { inline } = crearTexto({}, usados, 'proyectos');
  return pagina({ path: '/proyectos/', title: `${S.titulo} · ${T.sitio.nombre}`, desc: S.desc, contenido: `<section class="portada__cab"><div><p class="eyebrow"><a href="/">← ${esc(T.sitio.volver)}</a></p><h1>${esc(S.titulo)}</h1><p class="bajada">${inline(S.bajada)}</p></div></section><ol class="proy-gal proy-gal--grande">${tarjetasProyectos(lista, c)}</ol><section class="seccion"><h2>${esc(S.como_t)}</h2>${S.como.map((p) => `<p>${inline(p)}</p>`).join('')}</section>${pie(inline)}${globos(usados)}` });
}
