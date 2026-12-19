// Genera la hoja «La terminal: find, grep, pipes, jq y xargs» (sheets/terminal/terminal.html), la de la semana 0 de
// Entreno. Hermana de las hojas de Git y Docker (mismos tokens, hero, nav de chips, .pad con la sintaxis, tabla de
// piezas, «Cómo recordarla» / «Trampa» y CSS de impresión), con tres cosas propias:
//   - pestañas por tema (Terminal · jq · Mac y WSL2 · uv y pathlib · Trampas); al imprimir salen todas;
//   - tarjetas numeradas (3.2 = sección 3, tarjeta 2), cada una con ancla estable (#find-tamano);
//   - cada ejemplo trae su salida REAL, de salidas.json (lo escribe capturar.mjs corriendo el comando en la Mac y en un
//     Ubuntu como el de WSL2). Si las dos salidas difieren, el ejemplo trae las dos en pestañas «Mac · WSL2»; la
//     elección vale para toda la hoja y se recuerda. Al imprimir salen las dos.
// No hay fórmulas: el HTML sale directo, sin KaTeX ni Chrome (salvo para el PDF).
//
// Uso:
//   node gen-terminal.mjs build   → ../terminal.html (la página del sitio y la fuente del PDF)
//   node gen-terminal.mjs pdf     → build y además ../terminal.pdf (Chrome headless, A4). Para el PDF con el diseño
//                                   TrueML, imprime desde dist/ servido (README de apps/cheat-sheets).
// El contenido está en content.json (lo escribe autor.py) y las salidas en salidas.json (capturar.mjs). El generador
// falla si un ejemplo no tiene salida o si la salida es de otro comando.
import { readFileSync, writeFileSync, mkdtempSync, existsSync, rmSync } from 'node:fs';
import { spawnSync } from 'node:child_process';
import { tmpdir } from 'node:os';
import { dirname, join } from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';

const HERE = dirname(fileURLToPath(import.meta.url));
const C = JSON.parse(readFileSync(join(HERE, 'content.json'), 'utf8'));
const SAL = JSON.parse(readFileSync(join(HERE, 'salidas.json'), 'utf8'));
const CHROME = process.env.CHROME_PATH || '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome';
const PAGE = join(HERE, '..', 'terminal.html');

const esc = (s) => String(s ?? '').replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
// Texto del contenido: se escapa todo y luego vuelven las etiquetas permitidas (<b>, <code>, <i>) y el markdown mínimo
// (`código` y **negritas**).
function md(s) {
  let h = esc(s).replace(/&lt;(\/?)(b|code|i)&gt;/g, '<$1$2>');
  h = h.replace(/`([^`]+)`/g, (m, c) => `<code>${c}</code>`);
  // **negritas** y *cursivas*, solo fuera del código (ahí un * es un comodín)
  return h.split(/(<code>[\s\S]*?<\/code>)/).map((t, i) => (i % 2 ? t : t.replace(/\*\*([^*]+)\*\*/g, '<b>$1</b>').replace(/(^|[\s(«“])\*([^*\s][^*]*?)\*(?=$|[\s).,;:»”])/g, '$1<i>$2</i>'))).join('');
}
// Sintaxis con variables: {nombre} → <var class="ph">nombre</var>
const ph = (s) => esc(s).replace(/\{([^{}\s][^{}]*)\}/g, '<var class="ph">$1</var>');
const nb = (s) => s.replace(/(^|\s)(-[A-Za-z0-9-]+)/g, '$1<span class="nb">$2</span>');

// ---------------------------------------------------------------- numeración y anclas
const SECC = C.secciones;
const NUM = {}; // id de tarjeta → "3.2"
const TIT = {};
for (const s of SECC) {
  (s.tarjetas || []).forEach((t, i) => { NUM[t.id] = `${s.num}.${i + 1}`; TIT[t.id] = t.titulo; });
  (s.trampas || []).forEach((t, i) => { NUM[t.id] = `${s.num}.${i + 1}`; TIT[t.id] = t.titulo; });
}
const PEST = C.pestanas;
const seccionesDe = (p) => SECC.filter((s) => s.pestana === p);

// ---------------------------------------------------------------- ejemplos con su salida real
const AVISOS = [];
let nEj = 0, nDif = 0;
const salida = (o) => {
  if (!o) return '';
  const vacio = !o.out.trim();
  const code = o.code ? `<span class="out__code" title="código de salida">código de salida ${o.code}</span>` : '';
  return `${vacio ? '<pre class="out__pre out__pre--vacio">(no imprime nada)</pre>' : `<pre class="out__pre">${esc(o.out.replace(/\n$/, ''))}</pre>`}${code}`;
};
function ejemplo(e) {
  const s = SAL.salidas[e.id];
  if (!s || !s.mac) throw new Error(`sin salida: ${e.id} (corre capturar.mjs)`);
  if (s.mac.cmd !== e.cmd) throw new Error(`la salida de ${e.id} es de otro comando: corre capturar.mjs --solo ${e.id}`);
  if (e.solo !== 'mac' && (!s.gnu || s.gnu.cmd !== e.cmd)) throw new Error(`falta la salida de Ubuntu de ${e.id}`);
  nEj++;
  const donde = e.donde === 'kit' ? 'en la carpeta del kit' : 'en mundo/';
  const teclado = e.zsh_interactivo ? ' · tecleado' : '';
  let out;
  if (e.solo === 'mac') {
    out = `<div class="out"><p class="out__k">Salida · en la Mac</p>${salida(s.mac)}</div>`;
  } else if (s.mac.out === s.gnu.out && s.mac.code === s.gnu.code) {
    out = `<div class="out"><p class="out__k">Salida · igual en Mac y WSL2</p>${salida(s.mac)}</div>`;
  } else {
    nDif++;
    out = `<div class="out out--os">
      <div class="os" role="tablist" aria-label="Salida en"><span class="out__k">Salida ·</span><button type="button" role="tab" data-os="mac" aria-selected="true">Mac</button><button type="button" role="tab" data-os="gnu" aria-selected="false">WSL2 (Ubuntu)</button></div>
      <div class="os__p" data-os="mac" role="tabpanel"><p class="os__print">Mac</p>${salida(s.mac)}</div>
      <div class="os__p" data-os="gnu" role="tabpanel" hidden><p class="os__print">WSL2 (Ubuntu)</p>${salida(s.gnu)}</div>
    </div>`;
  }
  return `<div class="ej" id="ej-${esc(e.id)}"><div class="code" data-lang="bash"><div class="code__bar"><span class="code__lang">terminal</span><span class="code__src">${donde}${teclado}</span><button class="cp" type="button" data-copy="${esc(e.cmd)}">Copiar</button></div><pre><code><span class="tk-p">$ </span>${esc(e.cmd)}</code></pre>${out}</div>${e.nota ? `<p class="ej__nota">${md(e.nota)}</p>` : ''}</div>`;
}

// ---------------------------------------------------------------- tarjetas, secciones, trampas
function tarjeta(t) {
  const sint = (t.sintaxis || []).length ? `<div class="pad"><p class="tag">Sintaxis con variables</p><div class="tpls">${t.sintaxis.map((x) => `<div class="tpl"><pre class="tpl__code">${nb(ph(x.code))}</pre>${x.note ? `<p class="tpl__note">${md(x.note)}</p>` : ''}</div>`).join('')}</div></div>` : '';
  const piezas = (t.piezas || []).length ? `<table class="vars pz"><colgroup><col style="width:36%"><col></colgroup><thead><tr><th scope="col">Pieza</th><th scope="col">Qué hace</th></tr></thead><tbody>${t.piezas.map(([p, q]) => `<tr><th scope="row" class="rh p">${ph(p)}</th><td data-k="Qué hace">${md(q)}</td></tr>`).join('')}</tbody></table>` : '';
  const ejs = (t.ejemplos || []).map(ejemplo).join('');
  const notas = t.memo || t.ojo ? `<div class="notes${t.memo && t.ojo ? '' : ' notes--1'}">${t.memo ? `<div class="memo"><p class="tag">Cómo recordarla</p><p>${md(t.memo)}</p></div>` : ''}${t.ojo ? `<div class="trap"><p class="tag">Trampa</p><p>${md(t.ojo)}</p></div>` : ''}</div>` : '';
  return `<article class="card tarjeta" id="${esc(t.id)}">
    <header class="tarjeta__h"><a class="tarjeta__n" href="#${esc(t.id)}" aria-label="Tarjeta ${NUM[t.id]}">${NUM[t.id]}</a><h3>${md(t.titulo)}</h3></header>
    <p class="que">${md(t.que)}</p>
    ${sint}${piezas}${ejs ? `<div class="ejs">${ejs}</div>` : ''}${notas}
  </article>`;
}
function trampa(t) {
  return `<article class="card trampa" id="${esc(t.id)}">
    <header class="tarjeta__h"><a class="tarjeta__n" href="#${esc(t.id)}" aria-label="Trampa ${NUM[t.id]}">${NUM[t.id]}</a><h3>${md(t.titulo)}</h3></header>
    <div class="par"><div class="par__mal"><p class="par__k">✖ así</p>${ejemplo(t.mal)}</div><div class="par__bien"><p class="par__k">✔ así sí</p>${ejemplo(t.bien)}</div></div>
    <p class="par__porque"><b>Por qué:</b> ${md(t.porque)}</p>
  </article>`;
}
function bolsillo(s) {
  return `<div class="card tbl"><table class="dt bols"><colgroup><col style="width:30%"><col></colgroup><tbody>${s.bolsillo.map(([k, v]) => `<tr><th scope="row" class="rh mono">${esc(k)}</th><td>${md(v)}</td></tr>`).join('')}</tbody></table></div>`;
}
function tablaMW(t) {
  return `<div class="card tbl mw"><h3>De un vistazo</h3><table class="dt mwt"><thead><tr>${t.head.map((h) => `<th scope="col">${esc(h)}</th>`).join('')}</tr></thead><tbody>${t.rows.map((r) => `<tr><th scope="row" class="rh">${md(r[0])}</th><td data-k="${esc(t.head[1])}">${md(r[1])}</td><td data-k="${esc(t.head[2])}">${md(r[2])}</td></tr>`).join('')}</tbody></table>${t.note ? `<p class="fig__note">${md(t.note)}</p>` : ''}</div>`;
}
function seccion(s) {
  const num = String(s.num);
  return `<section class="sec" id="${esc(s.id)}">
  <header class="sec__head"><span class="sec__n">${num}</span><div><h2>${md(s.titulo)}</h2><p class="sec__q">${md(s.pregunta)}</p></div></header>
  ${s.intro ? `<p class="intro">${md(s.intro)}</p>` : ''}
  ${s.bolsillo ? bolsillo(s) : ''}${s.tabla ? tablaMW(s.tabla) : ''}
  ${(s.tarjetas || []).length ? `<div class="tarjetas">${s.tarjetas.map(tarjeta).join('')}</div>` : ''}
  ${(s.trampas || []).length ? `<div class="tarjetas">${s.trampas.map(trampa).join('')}</div>` : ''}
</section>`;
}
// chips del nav de cada pestaña: en Terminal, una por sección; en las demás, una por tarjeta
function navDe(p) {
  const ss = seccionesDe(p);
  const items = ss.length > 1 ? ss.map((s) => [s.id, `${s.num} · ${NAVL[s.id] || s.titulo}`]) : ss.flatMap((s) => [...(s.tarjetas || []), ...(s.trampas || [])].map((t) => [t.id, `${NUM[t.id]} · ${CORTO(t.titulo)}`]));
  return `<nav class="toc" aria-label="Secciones de ${esc(PEST.find((x) => x[0] === p)[1])}"><ul>${items.map(([id, l]) => `<li><a href="#${esc(id)}">${esc(l)}</a></li>`).join('')}</ul></nav>`;
}
const NAVL = { bolsillo: 'Bolsillo', shell: 'La shell', mirar: 'Mirar un archivo', find: 'find', grep: 'grep', tuberias: 'Tuberías', salida: 'Códigos de salida', xargs: 'xargs' };
const CORTO = (t) => String(t).replace(/<[^>]+>/g, '').replace(/`/g, '').replace(/:.*$/, '').replace(/^Trampas$/, 'Trampas');

// mapa de la semana 0: qué tarjetas leer para cada ejercicio (sin respuestas)
function semana0() {
  const fila = ([n, t, ids]) => `<tr><th scope="row" class="rh"><span class="s0__n">${esc(n)}</span> ${esc(t)}</th><td>${ids.map((id) => { if (!NUM[id]) throw new Error('semana0: no existe la tarjeta ' + id); return `<a class="chip" href="#${id}">${NUM[id]} ${esc(CORTO(TIT[id]))}</a>`; }).join(' ')}</td></tr>`;
  return `<details class="card s0" open><summary><span class="s0__t">¿Estás en la semana 0 de Entreno?</span><span class="s0__s">Qué tarjetas leer en cada ejercicio</span></summary>
    <p class="small">La hoja no trae las respuestas: enseña cada herramienta con otros ejemplos de Alba. Párate en <code>mundo/</code> de tu kit (<code>cd ~/entreno/mundo</code>) y los ejemplos te dan lo mismo que aquí (los tamaños de los videos pueden variar un poco: los hace ffmpeg en tu máquina).</p>
    <table class="dt s0t"><colgroup><col style="width:34%"><col></colgroup><tbody>${C.semana0.map(fila).join('')}</tbody></table>
  </details>`;
}

// ---------------------------------------------------------------- página
const V = SAL.versiones;
const vm = V.mac, vg = V.gnu;
const corta = (s, re) => ((String(s).match(re) || [])[1] || s);
const PIE = `Todas las salidas son reales: cada comando corrió el ${SAL.fecha} en una copia del <code>mundo/</code> de Entreno (el que genera <code>uv run entreno mundo</code>, siempre con la misma semilla), en una Mac con macOS ${esc(vm.macos)}, zsh ${esc(corta(vm.zsh, /zsh (\S+)/))}, las herramientas de macOS y ${esc(vm.jq)}, y en un Ubuntu como el de WSL2 (${esc(vg.ubuntu)}, bash ${esc(corta(vg.bash, /version (\S+?)\(/))}, ${esc(vg.findutils)}, ${esc(vg.grep)}, ${esc(corta(vg.coreutils, /(GNU coreutils\) \S+)/)).replace(/^GNU coreutils\) /, 'GNU coreutils ')} y ${esc(vg.jq)}). Python: ${esc(vm.python)} con <code>uv</code>. Flags y comportamientos revisados contra los manuales de cada herramienta (<code>man</code> de macOS, <code>--help</code> y los manuales de GNU, el manual de jq y la documentación de Python y de uv). Con jq 1.8 (Homebrew) algún mensaje de error cambia de forma. Si tu terminal dice otra cosa, créele a tu terminal.`;

const TITLE = C.titulo;
const WRAP = `<div class="wrap">
  <header class="hero">
    <p class="kicker">Entreno · semana 0 · datos de Alba</p>
    <h1>${esc(TITLE)}</h1>
    <p class="lead">Para mirar datos desde la terminal sin abrirlos: encontrar archivos, contar, filtrar un log y leer JSON, con comandos chicos que se encadenan. Cada tarjeta explica una herramienta desde cero, trae la sintaxis con variables, sus piezas y ejemplos con la <b>salida real</b>, corridos en el <code>mundo/</code> de Entreno en una Mac y en un Ubuntu como el de WSL2. Donde las dos cambian, verás las dos.</p>
    <p class="legendrow"><span><i class="dot" style="background:var(--hi-soft);outline:1px solid var(--hi)"></i>Cómo recordarla</span><span><i class="dot" style="background:var(--warn-soft);outline:1px solid var(--warn)"></i>Trampa típica</span><span><var class="ph">variable</var>la cambias tú</span><span><span class="nb">$</span>&nbsp;lo que tecleas, y debajo lo que sale</span></p>
    <div class="ospick" role="group" aria-label="Tus salidas"><span class="ospick__k">Ver las salidas de:</span><button type="button" data-os="mac" aria-pressed="true">Mac</button><button type="button" data-os="gnu" aria-pressed="false">WSL2 (Ubuntu)</button></div>
  </header>
  ${semana0()}
  <div class="pestanas" role="tablist" aria-label="Temas">${PEST.map(([id, l], i) => `<button type="button" role="tab" id="tab-${id}" aria-controls="panel-${id}" aria-selected="${i === 0}" data-p="${id}">${esc(l)}</button>`).join('')}</div>
  ${PEST.map(([id], i) => `<div class="panel" role="tabpanel" id="panel-${id}" aria-labelledby="tab-${id}" data-p="${id}"${i === 0 ? '' : ' hidden'}>
  ${navDe(id)}
  ${seccionesDe(id).map(seccion).join('\n')}
  </div>`).join('\n')}
  <footer>${PIE}</footer>
</div>`;

// ---------------------------------------------------------------- estilos
const CSS = `
:root {
  --bg: #f4f6f9; --paper: #ffffff; --ink: #18212d; --muted: #5a6575; --rule: #d6dde6; --grid: rgba(31, 95, 174, 0.075);
  --accent: #1f5fae; --accent-soft: rgba(31, 95, 174, 0.14); --accent2: #0f7a6e; --accent2-soft: rgba(15, 122, 110, 0.32);
  --hi: #d99a12; --hi-soft: #fff1cc; --warn: #b5482c; --warn-soft: #fbe8e2; --free: #e7ecf2; --onbar: #ffffff;
  --code-bg: #f6f8fb; --syn-com: #5a6575; --ok-soft: rgba(15, 122, 110, 0.13); --hi-ink: #8a5a00; --var-bg: rgba(31, 95, 174, 0.09);
  --f-display: "Archivo", "Helvetica Neue", Arial, sans-serif; --f-body: "Source Serif 4", Georgia, "Times New Roman", serif;
  --f-mono: "JetBrains Mono", ui-monospace, Menlo, monospace;
}
@media (prefers-color-scheme: dark) { :root:not([data-theme="light"]) {
  --bg: #0e131a; --paper: #151c26; --ink: #e5ecf4; --muted: #9aa7b7; --rule: #2a3544; --grid: rgba(125, 175, 240, 0.085);
  --accent: #7db1ff; --accent-soft: rgba(125, 177, 255, 0.18); --accent2: #4fcfbf; --accent2-soft: rgba(79, 207, 191, 0.32);
  --hi: #f2c14e; --hi-soft: #3a2e10; --warn: #ff8b6e; --warn-soft: #3b1f18; --free: #1d2632; --onbar: #0e131a;
  --code-bg: #10161f; --syn-com: #9aa7b7; --ok-soft: rgba(79, 207, 191, 0.14); --hi-ink: #f2c14e; --var-bg: rgba(125, 177, 255, 0.13); color-scheme: dark; } }
:root[data-theme="dark"] {
  --bg: #0e131a; --paper: #151c26; --ink: #e5ecf4; --muted: #9aa7b7; --rule: #2a3544; --grid: rgba(125, 175, 240, 0.085);
  --accent: #7db1ff; --accent-soft: rgba(125, 177, 255, 0.18); --accent2: #4fcfbf; --accent2-soft: rgba(79, 207, 191, 0.32);
  --hi: #f2c14e; --hi-soft: #3a2e10; --warn: #ff8b6e; --warn-soft: #3b1f18; --free: #1d2632; --onbar: #0e131a;
  --code-bg: #10161f; --syn-com: #9aa7b7; --ok-soft: rgba(79, 207, 191, 0.14); --hi-ink: #f2c14e; --var-bg: rgba(125, 177, 255, 0.13); color-scheme: dark; }
* { box-sizing: border-box; }
[hidden] { display: none !important; }
body { margin: 0; overflow-wrap: break-word; background: var(--bg); color: var(--ink); font: 17px/1.6 var(--f-body); padding-left: max(16px, env(safe-area-inset-left, 0px)); padding-right: max(16px, env(safe-area-inset-right, 0px)); padding-block: 0 48px; }
.wrap { max-width: 1120px; margin: 0 auto; }
h1, h2, h3, .tag { font-family: var(--f-display); text-wrap: balance; }
a { color: var(--accent); }
.hero { padding-block: 40px 18px; display: grid; gap: 10px; }
.hero .kicker { font: 600 12.5px/1.3 var(--f-display); letter-spacing: .14em; text-transform: uppercase; color: var(--accent); margin: 0; }
.hero h1 { font-size: clamp(30px, 6vw, 52px); line-height: 1.05; margin: 0; font-weight: 800; letter-spacing: -0.01em; }
.hero p.lead { max-width: 72ch; margin: 0; color: var(--muted); font-size: 18px; }
.legendrow { display: flex; flex-wrap: wrap; gap: 8px 18px; font: 500 13px/1.4 var(--f-display); color: var(--muted); margin: 6px 0 0; }
.legendrow span { display: inline-flex; align-items: center; gap: 6px; }
.dot { width: 12px; height: 12px; border-radius: 3px; display: inline-block; flex: none; }
.nb { white-space: nowrap; }
code { font: 13.5px var(--f-mono); background: var(--free); padding: 1px 5px; border-radius: 4px; overflow-wrap: anywhere; }
code, pre, var.ph { font-variant-ligatures: none; font-feature-settings: "liga" 0, "calt" 0; }
var.ph { font-family: var(--f-body); font-style: italic; font-weight: 600; font-size: 1.04em; color: var(--accent); background: var(--var-bg); border-radius: 4px; padding: 0 3px; }
.small { font-size: 15px; color: var(--muted); }

/* elegir Mac o WSL2 (vale para toda la hoja) */
.ospick { display: flex; flex-wrap: wrap; align-items: center; gap: 6px; margin-top: 6px; font: 600 13.5px/1 var(--f-display); }
.ospick__k { color: var(--muted); margin-right: 4px; }
.ospick button, .pestanas button { font: 700 14px/1 var(--f-display); color: var(--ink); background: var(--paper); border: 1px solid var(--rule); border-radius: 999px; padding: 9px 14px; min-height: 40px; cursor: pointer; }
.ospick button[aria-pressed="true"] { background: var(--ink); border-color: var(--ink); color: var(--paper); }
.ospick button:focus-visible, .pestanas button:focus-visible, .os button:focus-visible { outline: 2px solid var(--accent); outline-offset: 2px; }

/* semana 0 */
details.s0 { margin: 6px 0 18px; }
details.s0 > summary { cursor: pointer; list-style: none; display: flex; flex-wrap: wrap; align-items: baseline; gap: 4px 12px; }
details.s0 > summary::-webkit-details-marker { display: none; }
details.s0 > summary::before { content: "▸"; color: var(--accent); transition: transform .15s; }
details.s0[open] > summary::before { transform: rotate(90deg); }
.s0__t { font: 800 17px/1.3 var(--f-display); }
.s0__s { font: 500 14px/1.3 var(--f-display); color: var(--muted); }
.s0__n { display: inline-block; min-width: 34px; font: 700 12.5px/1.6 var(--f-mono); color: var(--accent); }
.chip { display: inline-block; margin: 2px 2px 2px 0; border: 1px solid var(--rule); background: var(--paper); border-radius: 999px; padding: 3px 9px; color: var(--ink); text-decoration: none; font: 600 12.5px/1.35 var(--f-display); }
.chip:hover, .chip:focus-visible { border-color: var(--accent); color: var(--accent); }

/* pestañas de tema */
.pestanas { display: flex; flex-wrap: wrap; gap: 6px; margin: 8px 0 6px; }
.pestanas button[aria-selected="true"] { background: var(--accent); border-color: var(--accent); color: var(--paper); }

nav.toc { position: sticky; top: env(safe-area-inset-top, 0px); z-index: 5; background: var(--bg); border-bottom: 1px solid var(--rule); margin-bottom: 8px; }
nav.toc ul { list-style: none; display: flex; gap: 6px; overflow-x: auto; margin: 0; padding: 10px 0; scrollbar-width: thin; }
nav.toc a { display: inline-block; white-space: nowrap; padding: 6px 11px; border-radius: 999px; border: 1px solid var(--rule); background: var(--paper); color: var(--ink); text-decoration: none; font: 600 13px/1 var(--f-display); }
nav.toc a:hover, nav.toc a:focus-visible { border-color: var(--accent); color: var(--accent); outline: none; }
nav.toc a[aria-current="true"] { background: var(--accent); border-color: var(--accent); color: var(--paper); }

.sec { padding-block: 30px 10px; border-top: 1px solid var(--rule); scroll-margin-top: 70px; }
.panel > nav.toc + .sec { border-top: 0; padding-top: 14px; }
.sec__head { display: flex; gap: 16px; align-items: flex-start; margin-bottom: 14px; }
.sec__n { flex: none; min-width: 46px; height: 46px; padding: 0 6px; border-radius: 10px; display: grid; place-items: center; background: var(--accent); color: var(--paper); font: 800 22px/1 var(--f-display); }
.sec h2 { margin: 0; font-size: clamp(24px, 3.4vw, 32px); line-height: 1.1; font-weight: 800; }
.sec__q { margin: 4px 0 0; color: var(--muted); }
.intro { max-width: 76ch; margin: 0 0 16px; }

.card { background: var(--paper); border: 1px solid var(--rule); border-radius: 12px; padding: 14px 16px; min-width: 0; }
.card > h3 { margin: 0 0 6px; font-size: 15px; letter-spacing: .1em; text-transform: uppercase; color: var(--accent); }
.tarjetas { display: grid; grid-template-columns: minmax(0, 1fr); gap: 16px; }
.tarjeta, .trampa { scroll-margin-top: 76px; }
.tarjeta__h { display: flex; align-items: center; gap: 12px; margin-bottom: 6px; }
.tarjeta__n { flex: none; min-width: 44px; padding: 5px 8px; border-radius: 8px; background: var(--accent-soft); color: var(--accent); text-align: center; text-decoration: none; font: 800 15px/1.2 var(--f-mono); }
.tarjeta__h h3 { margin: 0; font-size: clamp(19px, 2.6vw, 23px); line-height: 1.2; font-weight: 800; }
.que { margin: 4px 0 12px; max-width: 80ch; }

.pad { min-width: 0; background-color: var(--paper); background-image: linear-gradient(var(--grid) 1px, transparent 1px), linear-gradient(90deg, var(--grid) 1px, transparent 1px); background-size: 18px 18px; border: 1px solid var(--rule); border-radius: 12px; padding: 14px 16px; margin: 10px 0; }
.tpls { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 300px), 1fr)); gap: 12px 24px; }
.tpl__code { margin: 0; font: 600 14px/1.6 var(--f-mono); color: var(--ink); white-space: pre-wrap; overflow-wrap: anywhere; }
.tpl__note { margin: 2px 0 0; font-size: 14.5px; line-height: 1.5; color: var(--muted); }
.tag { font-size: 11.5px !important; font-weight: 800; letter-spacing: .12em; text-transform: uppercase; margin: 0 0 6px !important; color: var(--muted); }

.vars, .dt { width: 100%; border-collapse: collapse; font-size: 15px; table-layout: fixed; margin: 10px 0 0; }
.vars th, .dt thead th { text-align: left; font: 700 11.5px/1.3 var(--f-display); letter-spacing: .08em; text-transform: uppercase; color: var(--muted); border-bottom: 1px solid var(--rule); padding: 6px; }
.vars td, .vars th.rh, .dt td, .dt th.rh { border-bottom: 1px solid var(--rule); padding: 7px 6px; vertical-align: top; overflow-wrap: anywhere; text-align: left; }
.vars th.rh, .dt th.rh { font: 400 15px/1.5 var(--f-body); letter-spacing: 0; text-transform: none; color: var(--ink); }
.vars th.rh.p, .dt th.rh.mono { font: 600 13.5px/1.5 var(--f-mono); }
.dt th.rh { font-family: var(--f-display); font-weight: 600; }
@media (max-width: 560px) {
  .vars.pz colgroup, .vars.pz thead { display: none; }
  .vars.pz tr { display: block; border-bottom: 1px solid var(--rule); padding: 6px 0; }
  .vars.pz th.rh, .vars.pz td { display: block; border: 0; padding: 2px 0; }
  .mwt thead { display: none; } .mwt tr { display: block; border-bottom: 1px solid var(--rule); padding: 8px 0; } .mwt th.rh, .mwt td { display: block; border: 0; padding: 2px 0; }
  .mwt td::before { content: attr(data-k) ": "; font: 700 12px var(--f-display); color: var(--muted); }
  .s0t, .s0t tbody, .s0t tr, .s0t th.rh, .s0t td { display: block; } .s0t colgroup { display: none; } .s0t tr { border-bottom: 1px solid var(--rule); padding: 6px 0; } .s0t th.rh, .s0t td { border: 0; padding: 2px 0; }
}

/* un ejemplo: lo que tecleas y lo que sale */
.ejs { display: grid; grid-template-columns: minmax(0, 1fr); gap: 14px; margin-top: 12px; }
.ej { min-width: 0; }
.code { background: var(--code-bg); border: 1px solid var(--rule); border-radius: 10px; min-width: 0; }
.code__bar { display: flex; align-items: center; gap: 10px; padding: 6px 8px 6px 12px; border-bottom: 1px solid var(--rule); font: 600 12px/1.3 var(--f-display); color: var(--muted); }
.code__lang { text-transform: uppercase; letter-spacing: .08em; flex: none; }
.code__src { flex: 1; min-width: 0; font-weight: 500; }
.code pre { margin: 0; padding: 12px 14px; overflow-x: auto; font: 600 13.5px/1.55 var(--f-mono); white-space: pre-wrap; overflow-wrap: anywhere; }
.code pre code { font: inherit; background: none; padding: 0; overflow-wrap: anywhere; }
.tk-p { color: var(--muted); user-select: none; }
button.cp { flex: none; margin-left: auto; font: 600 11.5px/1 var(--f-display); color: var(--accent); background: var(--paper); border: 1px solid var(--rule); border-radius: 6px; padding: 6px 9px; cursor: pointer; }
.out { border-top: 1px dashed var(--rule); padding: 8px 14px 12px; }
.out__k { margin: 0 0 4px; font: 700 11px/1.3 var(--f-mono); letter-spacing: .06em; text-transform: uppercase; color: var(--muted); }
.out .os { display: flex; flex-wrap: wrap; align-items: center; gap: 6px; margin-bottom: 6px; }
.out .os .out__k { margin: 0 2px 0 0; }
.os button { font: 700 12px/1 var(--f-display); color: var(--muted); background: transparent; border: 1px solid var(--rule); border-radius: 999px; padding: 6px 10px; min-height: 30px; cursor: pointer; }
.os button[aria-selected="true"] { color: var(--ink); border-color: var(--ink); }
.os__print { display: none; }
.code .out__pre { padding: 0; }
.out__pre { margin: 0; font: 400 13px/1.55 var(--f-mono); white-space: pre-wrap; overflow-wrap: anywhere; color: var(--muted); max-height: 26em; overflow-y: auto; }
.out__pre--vacio { font-style: italic; }
.out__code { display: inline-block; margin-top: 6px; font: 700 11px/1.3 var(--f-mono); color: var(--warn); border: 1px solid currentColor; border-radius: 999px; padding: 2px 8px; }
.ej__nota { margin: 6px 2px 0; font-size: 15px; line-height: 1.5; color: var(--muted); }

.notes { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 12px; margin-top: 14px; }
.notes--1 { grid-template-columns: minmax(0, 1fr); }
@media (max-width: 720px) { .notes { grid-template-columns: minmax(0, 1fr); } }
.memo, .trap { border-radius: 10px; padding: 12px 16px; min-width: 0; }
.memo { background: var(--hi-soft); } .trap { background: var(--warn-soft); }
.memo p, .trap p { margin: 0; }
.memo .tag { color: var(--hi-ink); } .trap .tag { color: var(--warn); }

/* trampas: ✖ así / ✔ así sí */
.par { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 14px; margin-top: 8px; }
@media (max-width: 820px) { .par { grid-template-columns: minmax(0, 1fr); } }
.par > div { min-width: 0; }
.par__k { margin: 0 0 6px; font: 800 14px/1.2 var(--f-display); }
.par__mal .par__k { color: var(--warn); } .par__bien .par__k { color: var(--accent2); }
.par__mal .code { box-shadow: inset 4px 0 0 var(--warn); } .par__bien .code { box-shadow: inset 4px 0 0 var(--accent2); }
.par__porque { margin: 12px 0 0; }

.tbl { margin-top: 4px; }
.mw { margin-bottom: 16px; }
.fig__note { color: var(--muted); font-size: 14.5px; margin: 10px 0 0; }
footer { margin-top: 36px; padding-top: 16px; border-top: 1px solid var(--rule); color: var(--muted); font-size: 14px; }

@media print {
  @page { size: A4; margin: 12mm; }
  :root, :root:not([data-theme="light"]), :root[data-theme="dark"] {
    --bg: #ffffff; --paper: #ffffff; --ink: #18212d; --muted: #5a6575; --rule: #d6dde6; --accent: #1f5fae; --accent-soft: rgba(31, 95, 174, 0.14); --accent2: #0f7a6e;
    --hi: #d99a12; --hi-soft: #fff1cc; --warn: #b5482c; --warn-soft: #fbe8e2; --free: #e7ecf2; --code-bg: #f6f8fb; --hi-ink: #8a5a00; --var-bg: rgba(31, 95, 174, 0.09); color-scheme: light;
  }
  body { font-size: 11px; line-height: 1.45; padding: 0; -webkit-print-color-adjust: exact; print-color-adjust: exact; }
  .panel[hidden], .os__p[hidden] { display: block !important; }
  nav.toc, .pestanas, .ospick, button.cp, .os, details.s0 > summary::before { display: none !important; }
  .os__print { display: block; margin: 4px 0 2px; font: 700 9px/1.2 var(--f-mono); text-transform: uppercase; letter-spacing: .06em; color: var(--muted); }
  .panel { break-before: page; } .panel:first-of-type { break-before: auto; }
  .hero { padding-top: 0; padding-bottom: 10px; gap: 6px; } .hero h1 { font-size: 30px; } .hero p.lead { font-size: 12px; } .legendrow { font-size: 10px; }
  .sec { padding-top: 14px; } .sec__head { margin-bottom: 8px; gap: 10px; } .sec__n { min-width: 32px; height: 32px; font-size: 16px; } .sec h2 { font-size: 20px; } .sec__q, .intro { font-size: 11px; }
  .tarjetas { gap: 10px; } .card { padding: 8px 10px; } .tarjeta__h h3 { font-size: 14px; } .tarjeta__n { font-size: 11px; min-width: 34px; padding: 3px 6px; }
  .que, .ej__nota, .par__porque, .memo p, .trap p, .vars, .dt, .vars th.rh, .dt th.rh { font-size: 10.5px; }
  .tpl__code { font-size: 10.5px; } .tpl__note { font-size: 10px; } .pad { padding: 8px 10px; margin: 6px 0; } .tag { font-size: 8.5px !important; }
  .vars td, .vars th.rh, .dt td, .dt th.rh { padding: 3px 4px; } .vars th.rh.p, .dt th.rh.mono { font-size: 9.5px; }
  .code pre { font-size: 9.5px; padding: 6px 9px; } .code__bar { font-size: 8.5px; padding: 3px 8px; } .out { padding: 4px 9px 7px; } .out__pre { font-size: 9px; max-height: none; overflow: visible; } .out__k { font-size: 8.5px; } .out__code { font-size: 8.5px; }
  .ejs { gap: 8px; margin-top: 8px; } .notes { gap: 8px; margin-top: 8px; } .memo, .trap { padding: 6px 9px; } .par { gap: 8px; } .par__k { font-size: 11px; }
  code { font-size: 9.5px; } .chip { font-size: 9.5px; padding: 1px 6px; }
  .code .code__lang { color: #5A6385; }
  .trampa, .ej, .memo, .trap, tr, .tpl, .pad, .vars { break-inside: avoid; }
  .tarjeta__h, .tag, .sec__head { break-after: avoid; }
  footer { font-size: 9.5px; }
}
`;

// ---------------------------------------------------------------- comportamiento
const JS = String.raw`
(function () {
  'use strict';
  var doc = document, KEY = 'hojas-terminal-os';
  // copiar: el comando sin el "$ "
  doc.addEventListener('click', function (ev) {
    var b = ev.target.closest && ev.target.closest('button.cp');
    if (!b) return;
    var t = b.getAttribute('data-copy') || '';
    function ok(m) { var o = b.textContent; b.textContent = m; setTimeout(function () { b.textContent = o === m ? 'Copiar' : o; }, 1600); }
    try { navigator.clipboard.writeText(t).then(function () { ok('Copiado'); }, function () { ok('Selecciona y copia'); }); } catch (e) { ok('Selecciona y copia'); }
  });
  // Mac o WSL2, para toda la hoja
  function setOS(os, guardar) {
    doc.querySelectorAll('.os button').forEach(function (b) { b.setAttribute('aria-selected', String(b.getAttribute('data-os') === os)); });
    doc.querySelectorAll('.os__p').forEach(function (p) { p.hidden = p.getAttribute('data-os') !== os; });
    doc.querySelectorAll('.ospick button').forEach(function (b) { b.setAttribute('aria-pressed', String(b.getAttribute('data-os') === os)); });
    if (guardar) try { localStorage.setItem(KEY, os); } catch (e) {}
  }
  var os0 = null;
  try { os0 = localStorage.getItem(KEY); } catch (e) {}
  if (os0 !== 'mac' && os0 !== 'gnu') os0 = /Win/i.test(navigator.platform || navigator.userAgent) ? 'gnu' : 'mac';
  setOS(os0, false);
  doc.addEventListener('click', function (ev) {
    var b = ev.target.closest && ev.target.closest('.os button, .ospick button');
    if (b) setOS(b.getAttribute('data-os'), true);
  });
  // pestañas de tema; un enlace a algo de otra pestaña la abre
  var tabs = [].slice.call(doc.querySelectorAll('.pestanas [role="tab"]'));
  function abrir(p, foco) {
    tabs.forEach(function (t) { var si = t.getAttribute('data-p') === p; t.setAttribute('aria-selected', String(si)); t.tabIndex = si ? 0 : -1; if (si && foco) t.focus(); });
    doc.querySelectorAll('.panel').forEach(function (x) { x.hidden = x.getAttribute('data-p') !== p; });
  }
  function irA(hash, suave) {
    var id = decodeURIComponent((hash || '').replace(/^#/, ''));
    if (!id) return false;
    var el = doc.getElementById(id);
    if (!el) return false;
    var panel = el.closest('.panel');
    if (panel && panel.hidden) abrir(panel.getAttribute('data-p'));
    if (el.matches && el.matches('details') && !el.open) el.open = true;
    el.scrollIntoView({ behavior: suave ? 'smooth' : 'auto', block: 'start' });
    return true;
  }
  tabs.forEach(function (t, i) {
    t.addEventListener('click', function () { abrir(t.getAttribute('data-p')); history.replaceState(null, '', '#panel-' + t.getAttribute('data-p')); });
    t.addEventListener('keydown', function (ev) {
      var j = ev.key === 'ArrowRight' ? i + 1 : ev.key === 'ArrowLeft' ? i - 1 : -1;
      if (j < 0 && ev.key !== 'ArrowLeft') return;
      j = (j + tabs.length) % tabs.length; ev.preventDefault(); abrir(tabs[j].getAttribute('data-p'), true);
    });
  });
  doc.addEventListener('click', function (ev) {
    var a = ev.target.closest && ev.target.closest('a[href^="#"]');
    if (!a) return;
    if (irA(a.getAttribute('href'), true)) { ev.preventDefault(); history.pushState(null, '', a.getAttribute('href')); }
  });
  window.addEventListener('hashchange', function () { irA(location.hash, false); });
  if (location.hash) {
    var m = location.hash.match(/^#panel-(\w+)$/);
    if (m) abrir(m[1]); else irA(location.hash, false);
  }
  // nav: marca dónde vas
  if ('IntersectionObserver' in window) {
    doc.querySelectorAll('nav.toc').forEach(function (nav) {
      var ul = nav.querySelector('ul'), links = {}, cur = null;
      nav.querySelectorAll('a').forEach(function (a) { links[a.getAttribute('href').slice(1)] = a; });
      var io = new IntersectionObserver(function (ents) {
        ents.forEach(function (en) {
          if (!en.isIntersecting) return;
          var a = links[en.target.id];
          if (!a || a === cur) return;
          if (cur) cur.removeAttribute('aria-current');
          a.setAttribute('aria-current', 'true'); cur = a;
          if (ul.scrollTo) ul.scrollTo({ left: Math.max(0, a.offsetLeft - (ul.clientWidth - a.offsetWidth) / 2), behavior: 'smooth' });
        });
      }, { rootMargin: '-30% 0px -65% 0px' });
      Object.keys(links).forEach(function (id) { var el = doc.getElementById(id); if (el) io.observe(el); });
    });
  }
})();
`;

// ---------------------------------------------------------------- escribir
const HEAD = `<title>${esc(TITLE)}</title>
<meta name="description" content="La terminal para mirar datos: find, grep, tuberías, jq y xargs, con salidas reales en Mac y en WSL2, trampas típicas y lo poquito de uv y pathlib. La hoja de la semana 0 de Entreno.">
<style>${CSS}</style>`;
const html = `<!doctype html>\n<html lang="es"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">${HEAD}</head><body>${WRAP}\n<script>${JS}</script></body></html>\n`;
writeFileSync(PAGE, html);
const nT = SECC.reduce((a, s) => a + (s.tarjetas || []).length + (s.trampas || []).length, 0);
console.log(`terminal.html listo · ${html.length} bytes · ${SECC.length} secciones · ${nT} tarjetas · ${nEj} ejemplos (${nDif} con salida distinta en Mac y WSL2) · salidas del ${SAL.fecha}`);
const sobran = Object.keys(SAL.salidas).filter((id) => !html.includes(`id="ej-${id}"`));
if (sobran.length) AVISOS.push('salidas sin ejemplo: ' + sobran.join(', '));
if (AVISOS.length) AVISOS.forEach((a) => console.log('AVISO ' + a));

if (process.argv[2] === 'pdf') {
  const out = join(HERE, '..', 'terminal.pdf');
  const prof = mkdtempSync(join(tmpdir(), 'terminal-pdf-'));
  const r = spawnSync(CHROME, ['--headless=new', '--no-pdf-header-footer', '--virtual-time-budget=10000', `--print-to-pdf=${out}`, `--user-data-dir=${prof}`, pathToFileURL(PAGE).href], { encoding: 'utf8', timeout: 180000 });
  try { rmSync(prof, { recursive: true, force: true }); } catch (e) { /* no importa */ }
  if (r.status !== 0 || !existsSync(out)) { console.error(r.stdout, r.stderr); throw new Error('Chrome no pudo imprimir el PDF'); }
  console.log('terminal.pdf listo');
}
