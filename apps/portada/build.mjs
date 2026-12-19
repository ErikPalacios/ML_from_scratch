#!/usr/bin/env node
// Arma dist/ (lo que sube a Vercel) a partir de site.json, data/dojo.json, src/ y el sistema de diseño TrueML
// (vendor/trueml, copiado con node apps/trueml/sync.mjs). Sin dependencias.
//   index.html, privacidad/index.html, style.css (tokens + portada), trueml.js, icon.svg, og.png, robots.txt, sitemap.xml
// Todo lo que se ve sale de los datos: agregar una herramienta es agregar una entrada en site.json.
import { readFileSync, writeFileSync, mkdirSync, copyFileSync, existsSync, rmSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { etapas, franja, marca, miniT, resumen, selectorTema, donar, DONAR_URL } from './vendor/trueml/lib.mjs';

const ROOT = dirname(fileURLToPath(import.meta.url));
const SRC = join(ROOT, 'src');
const OUT = join(ROOT, 'dist');
const fail = (m) => { console.error('[build] ERROR: ' + m); process.exit(1); };
const site = JSON.parse(readFileSync(join(ROOT, 'site.json'), 'utf8'));
// data/dojo.json lo escribe apps/trueml/sync.mjs; tras publicar una estación del Dojo hay que correr ese sync y dejar el commit que toca esta app al final del push: Vercel decide si construye mirando solo el último commit
const dojo = JSON.parse(readFileSync(join(ROOT, 'data', 'dojo.json'), 'utf8'));
const sensei = JSON.parse(readFileSync(join(ROOT, 'data', 'sensei.json'), 'utf8'));
const iaPrivada = JSON.parse(readFileSync(join(ROOT, 'data', 'ia-privada.json'), 'utf8'));
// Las apps principales: Sensei (entender) y el Dojo (practicar), cada una con su avance. site.destacada sigue sirviendo.
const DEST = site.destacadas || [site.destacada];
// La estrella: el boleto grande del bloque de arriba (hoy «Arma tu servidor»), junto a las destacadas con «portal».
const EST = site.estrella;
const TODAS = [...DEST, ...(EST ? [EST] : []), ...site.apps];
const esc = (s) => String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
const today = new Date().toISOString().slice(0, 10);

// {{id}} en los textos de los datos: la URL de esa herramienta (o repo, issues)
const URLS = { repo: site.repo, issues: site.issues, ...Object.fromEntries(TODAS.map((a) => [a.id, a.url])) };
const enlaces = (t) => t.replace(/\{\{(\w+)\}\}/g, (_, k) => { if (!(k in URLS)) fail(`no hay URL para {{${k}}}`); return URLS[k]; });
try { [...TODAS, ...site.rutas].forEach((x) => etapas(x.etapas)); } catch (e) { fail(e.message); }

// ---------------------------------------------------------------- piezas
const herramienta = (a) => `<article class="p-tool" data-etapas="${etapas(a.etapas).join(' ')}" data-nombre="${esc(a.title)}" data-resumen="${esc(resumen(a.etapas))}">
        <div class="p-tool-h"><span class="p-num">${esc(a.num)} · ${esc(a.tag)}</span>${miniT(a.etapas)}</div>
        <h3>${esc(a.title)}</h3>
        <p>${esc(a.text)}</p>
        <a class="p-btn-dark" href="${esc(a.url)}">${esc(a.cta)} →</a>
      </article>`;

const listas = dojo.estaciones.filter((s) => s.lista);
// el avance de cada app principal: una celda por estación del Dojo o por lección de Sensei, del color de su etapa
const AVANCE = {
  dojo: () => ({ n: dojo.total, pips: dojo.estaciones.map((s) => `<i class="tm-c-${s.etapa}${s.lista ? '' : ' p-off'}" title="${esc(`${s.num} · ${s.titulo}${s.lista ? '' : ' (próximamente)'}`)}"></i>`).join(''),
    texto: listas.length === 1 ? `Estación ${listas[0].num} de ${dojo.total} lista · ${listas[0].titulo}`
      : `${listas.length} de ${dojo.total} estaciones listas · ${listas.map((s) => `${s.num} ${s.titulo}`).join(' · ')}` }),
  sensei: () => lecciones(sensei),
  ia: () => lecciones(iaPrivada),
};
// El Dojo por líneas: el tronco (clasificación de imágenes) y cada rama (data/dojo.json → ramas), cada una con sus celdas
// por estación, cuántas están listas y el enlace a su página. Va en la tarjeta del Dojo, chica o grande.
const pipsDe = (ests) => ests.map((s) => `<i class="tm-c-${s.etapa}${s.lista ? '' : ' p-off'}" title="${esc(`${s.num} · ${s.titulo}${s.lista ? '' : ' (próximamente)'}`)}"></i>`).join('');
const LINEAS = [{ nombre: dojo.nombre || 'Tronco', patron: 'el tronco', url: dojo.url, total: dojo.total, estaciones: dojo.estaciones },
  ...(dojo.ramas || []).map((r) => ({ ...r, patron: `rama · ${r.patron}` }))];
const lineasDojo = () => `<div class="p-lineas">
              <span class="p-lineas-t">El tronco y ${LINEAS.length - 1} ramas · cada celda es una estación</span>
              <ul>${LINEAS.map((r) => {
    const n = r.estaciones.filter((s) => s.lista).length;
    return `
                <li><a class="p-linea" href="${esc(r.url)}"><span class="p-linea-n">${esc(r.nombre)}<small>${esc(r.patron)}</small></span><span class="p-linea-c">${n === r.total ? `${n} listas` : `${n} de ${r.total}`} →</span></a>
                  <div class="p-pips" style="--cols:${r.total}">${pipsDe(r.estaciones)}</div></li>`;
  }).join('')}
              </ul>
            </div>`;
// Sensei e IA Privada: una celda por lección de su temario
function lecciones(app) {
  const hechas = app.lecciones.filter((l) => l.lista);
  const modulos = [...new Set(hechas.map((l) => l.modulo.replace(/^\d+ · /, '')))];
  return { n: app.total, pips: app.lecciones.map((l) => `<i class="${l.etapa === 'todas' ? 'p-pip-todas' : `tm-c-${l.etapa}`}${l.lista ? '' : ' p-off'}" title="${esc(`${l.titulo}${l.lista ? '' : ` (fase ${l.fase})`}`)}"></i>`).join(''),
    texto: `${hechas.length} de ${app.total} lecciones listas · ${modulos.join(' · ')}` };
}
const destacada = DEST.map((d, k) => {
  if (d.portal && EST) return '';
  const av = AVANCE[d.avance || 'dojo']();
  return `<article class="p-dojo" id="${esc(d.id === 'taller' ? 'dojo' : d.id)}" data-etapas="${etapas(d.etapas).join(' ')}" data-nombre="${esc(d.title)}" data-resumen="${esc(resumen(d.etapas))}">
      ${franja('tm-stripe p-dojo-stripe')}
      <div class="p-dojo-body">
        <div class="p-tool-h"><span class="p-num p-num-y">${String(k).padStart(2, '0')} · ${esc(d.tag)}</span>${miniT(d.etapas)}</div>
        <h2>${esc(d.title)}</h2>
        <p>${esc(d.text)}</p>
        ${(d.avance || 'dojo') === 'dojo' ? lineasDojo() : `<div class="p-avance"><div class="p-pips${av.n > 24 ? ' p-pips--densa' : ''}" style="--cols:${av.n}">${av.pips}</div><span>${esc(av.texto)}</span></div>`}
        <a class="p-btn p-btn-y" href="${esc(d.url)}">${esc(d.cta)} →</a>
      </div>
    </article>`;
}).filter(Boolean).join('\n    ');

// ---------------------------------------------------------------- el bloque de arriba (Claude Design: «E · Combinada»)
// Las destacadas con «portal», cortas y en columna, y la estrella como boleto amarillo con su ilustración de blueprint.
const ILU = `<svg viewBox="0 0 374 170" aria-hidden="true">
            <g class="p-flota">
              <polygon points="187,44 237,63 187,82 137,63" fill="rgba(14,21,48,.12)"/><polygon points="137,63 187,82 187,90 137,71" fill="rgba(14,21,48,.22)"/>
              <polygon points="187,82 237,63 237,71 187,90" fill="rgba(14,21,48,.32)"/><path d="M162 59l25 9M168 55l25 9M174 51l25 9" stroke-width="1" opacity=".6"/>
            </g>
            <g class="p-flota p-flota2"><polygon points="262,40 304,56 304,61 262,45" fill="rgba(14,21,48,.18)"/><polygon points="270,30 312,46 312,51 270,35" fill="rgba(14,21,48,.18)"/></g>
            <path d="M187 94v16M283 66v44" stroke-width="1" stroke-dasharray="3 4"/>
            <polygon points="187,98 257,124 187,150 117,124" fill="rgba(14,21,48,.1)"/><polygon points="117,124 187,150 187,166 117,140" fill="rgba(14,21,48,.22)"/>
            <polygon points="187,150 257,124 257,140 187,166" fill="#0E1530"/><path d="M127 134v6M133 136v6M139 138v6M145 140v6" stroke-width="1.4"/>
            <circle class="p-led" cx="204" cy="152" r="2.6" fill="#3DDBA8"/><circle class="p-led p-led2" cx="214" cy="148.3" r="2.6" fill="#3DDBA8"/>
            <circle class="p-led p-led3" cx="224" cy="144.6" r="2.6" fill="#3DDBA8"/><circle cx="234" cy="140.9" r="2.6" fill="#EC6A3F"/>
            <circle class="p-led p-led2" cx="244" cy="137.2" r="2.6" fill="#3DDBA8"/>
            <path d="M36 52h70l31 11M318 30h40M18 150h80l19 -10" fill="none" stroke-width="1"/>
            <text x="36" y="46">GPU · VRAM</text><text x="322" y="24">RAM</text><text x="18" y="164">ENERGÍA · CALOR</text>
          </svg>`;
const mini = (d, k) => `<article class="p-mini" id="${esc(d.id === 'taller' ? 'dojo' : d.id)}">
          ${franja('tm-stripe p-mini-stripe')}
          <div class="p-mini-body">
            <span class="p-num p-num-y">${String(k).padStart(2, '0')} · ${esc(d.tag)}</span>
            <h2>${esc(d.title)}</h2>
            <p>${esc(d.corto || d.text)}</p>
            ${d.avance === 'dojo' ? lineasDojo() : ''}
            <a class="p-btn p-btn-y p-mini-btn" href="${esc(d.url)}">${esc(d.cta)} →</a>
          </div>
        </article>`;
const PORTAL = EST ? `<section class="p-portal" aria-label="Para empezar">
      <div class="p-portal-par">
        ${DEST.map((d, k) => (d.portal ? mini(d, k) : '')).filter(Boolean).join('\n        ')}
      </div>
      <article class="p-boleto" id="${esc(EST.id)}">
        <div class="p-boleto-ilu">
          ${ILU}
          ${EST.sello ? `<span class="p-sello">${esc(EST.sello)}</span>` : ''}
        </div>
        <div class="p-boleto-body">
          <span class="p-num p-boleto-num">${String(DEST.length).padStart(2, '0')} · ${esc(EST.tag)}</span>
          <h2>${esc(EST.title)}</h2>
          <p>${esc(EST.text)}</p>
        </div>
        <div class="p-boleto-pie">
          ${EST.cifra ? `<div class="p-cifra"><b>${esc(EST.cifra)}</b><span>${esc(EST.cifraTexto)}</span></div>` : ''}
          <a class="p-btn p-boleto-btn" href="${esc(EST.url)}">${esc(EST.cta)} →</a>
        </div>
      </article>
    </section>` : '';

const ruta = (r, i) => `<div class="p-card p-ruta" data-etapas="${etapas(r.etapas).join(' ')}" data-nombre="${esc(r.titulo)}" data-resumen="${esc(resumen(r.etapas))}">
      <div class="p-tool-h"><span class="p-num">${String(i + 1).padStart(2, '0')}</span>${miniT(r.etapas, { etiqueta: false })}</div>
      <h3>${esc(r.titulo)}</h3>
      <p>${enlaces(r.texto)}</p>
    </div>`;

const boton = (b) => `<a class="p-btn ${b.estilo === 'primario' ? 'p-btn-b' : 'p-btn-w'}" href="${esc(enlaces(b.href))}">${esc(b.texto)}${b.estilo === 'primario' ? ' →' : ''}</a>`;

// La T: con etiquetas si hay espacio, sin ellas en pantallas angostas (lo decide el CSS con un container query)
const T = `<div class="p-t-con">${marca({ etiquetas: true, maxAltura: 'min(calc(100vh - 150px), 860px)' })}</div><div class="p-t-sin">${marca({ maxAltura: '520px' })}</div>`;

// El video de la portada (apps/video-portada): chico en bucle en el hero; en grande, con controles, en un diálogo.
const V = site.video;
const VIDEO = V ? `    <figure class="p-video" data-p-video>
      <div class="p-video-marco">
        <video muted playsinline loop preload="none" poster="${esc(V.poster)}" aria-label="${esc(V.alt)}">
          <source src="${esc(V.chico)}.webm" type="video/webm"><source src="${esc(V.chico)}.mp4" type="video/mp4">
        </video>
        <button class="p-video-pausa" type="button" data-p-video-pausa aria-pressed="true"><i aria-hidden="true"></i><span>Reproducir</span></button>
        <button class="p-video-abrir" type="button" data-p-video-abrir>Ver en grande ↗</button>
      </div>
      <figcaption>${esc(V.texto)}</figcaption>
    </figure>
` : '';
const VIDEO_DLG = V ? `<dialog class="p-video-dlg" data-p-video-dlg aria-label="${esc(V.alt)}">
  <video controls playsinline preload="none" poster="${esc(V.poster)}"><source src="${esc(V.grande)}.mp4" type="video/mp4"></video>
  <button class="p-video-cerrar" type="button" data-p-video-cerrar aria-label="Cerrar el video">×</button>
</dialog>` : '';

const vars = {
  VIDEO, VIDEO_DLG,
  NAME: esc(site.name), URL: site.url, TAGLINE: esc(site.tagline), DESC: esc(site.description), AUTHOR: esc(site.author),
  REPO: site.repo, ISSUES: site.issues, YEAR: new Date().getFullYear(), DATE: today,
  JSONLD: JSON.stringify({ '@context': 'https://schema.org', '@type': 'WebSite', name: site.name, url: site.url + '/', inLanguage: 'es',
    description: site.description, author: { '@type': 'Person', name: site.author }, license: 'https://creativecommons.org/licenses/by-nc-nd/4.0/' }).replace(/</g, '\\u003c'),
  NAVMARK: marca(), TEMA: selectorTema(), KICKER: esc(site.kicker), BOTONES: site.botones?.length ? `    <div class="p-btns">${site.botones.map(boton).join('')}</div>\n` : '',
  T, CAPTION: esc(site.caption), PORTAL, DESTACADA: destacada, HERRAMIENTAS: site.apps.map(herramienta).join('\n      '),
  RUTAS: site.rutas.map(ruta).join('\n    '),
  GARANTIAS: site.garantias.map((g, i) => `<li><span class="p-check p-check-${i % 4}">✓</span>${esc(g)}</li>`).join(''),
  FEEDBACK_T: esc(site.feedback.titulo), FEEDBACK: enlaces(site.feedback.texto),
  DONAR_T: esc(site.donar.titulo), DONAR: esc(site.donar.texto), DONAR_BTN: donar({ texto: site.donar.boton, clase: 'p-donar-btn' }), DONAR_URL,
};
const fill = (t) => t.replace(/\{\{(\w+)\}\}/g, (_, k) => { if (!(k in vars)) fail('falta la variable {{' + k + '}}'); return vars[k]; });

// ---------------------------------------------------------------- escribir
for (const f of ['tokens.css', 'cliente.js', 'lib.mjs']) if (!existsSync(join(ROOT, 'vendor', 'trueml', f))) fail(`falta vendor/trueml/${f}: corre node apps/trueml/sync.mjs`);
rmSync(OUT, { recursive: true, force: true });
mkdirSync(join(OUT, 'privacidad'), { recursive: true });
writeFileSync(join(OUT, 'index.html'), fill(readFileSync(join(SRC, 'index.html'), 'utf8')));
writeFileSync(join(OUT, 'privacidad', 'index.html'), fill(readFileSync(join(SRC, 'privacidad.html'), 'utf8')));
writeFileSync(join(OUT, 'style.css'), readFileSync(join(ROOT, 'vendor', 'trueml', 'tokens.css'), 'utf8') + '\n' + readFileSync(join(SRC, 'style.css'), 'utf8'));
copyFileSync(join(ROOT, 'vendor', 'trueml', 'cliente.js'), join(OUT, 'trueml.js'));
// La mudanza a trueml.app: la página que lleva el avance de la dirección *.vercel.app vieja a la nueva (ver vendor/trueml/mudanza.js).
for (const f of ['mudanza.html', 'mudanza.js']) copyFileSync(join(ROOT, 'vendor', 'trueml', f), join(OUT, f));
copyFileSync(join(SRC, 'video.js'), join(OUT, 'video.js'));
if (V) {
  mkdirSync(join(OUT, 'video'), { recursive: true });
  for (const f of [V.chico + '.webm', V.chico + '.mp4', V.grande + '.mp4', V.poster]) {
    const src = join(SRC, f.replace(/^\//, ''));
    if (!existsSync(src)) fail(`falta src${f} (corre npm run portada en apps/video-portada)`);
    copyFileSync(src, join(OUT, f.replace(/^\//, '')));
  }
}
for (const f of ['icon.svg', 'og.png']) {
  if (!existsSync(join(SRC, f))) fail('falta src/' + f + (f === 'og.png' ? ' (corre npm run og)' : ''));
  copyFileSync(join(SRC, f), join(OUT, f));
}
// robots.txt también lista el sitemap de cada herramienta (sus subdominios de trueml.app): Google los acepta aquí
// aunque sean de otro host, y así encuentra todas las páginas desde la portada.
const sitemaps = [site.url, ...new Set(TODAS.map((a) => a.url.replace(/\/$/, '')))].map((u) => `Sitemap: ${u}/sitemap.xml`);
writeFileSync(join(OUT, 'robots.txt'), `User-agent: *\nAllow: /\n\n${sitemaps.join('\n')}\n`);
const urls = [site.url + '/', site.url + '/privacidad/', ...TODAS.filter((a) => a.url).map((a) => a.url + '/')];
writeFileSync(join(OUT, 'sitemap.xml'), `<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n${urls.map((u) => `  <url><loc>${u}</loc><lastmod>${today}</lastmod></url>`).join('\n')}\n</urlset>\n`);
console.log(`[build] dist/ listo · ${DEST.map((d) => d.title).join(' + ')}${EST ? ` + ${EST.title} (estrella)` : ''} + ${site.apps.length} herramientas · ${site.rutas.length} rutas · Dojo ${LINEAS.map((r) => `${r.nombre} ${r.estaciones.filter((s) => s.lista).length}/${r.total}`).join(', ')} · ${urls.length} URLs en el sitemap`);
