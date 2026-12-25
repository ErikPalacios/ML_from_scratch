#!/usr/bin/env node
// Revisa dist/ de «Arma tu servidor» en Chrome headless (con tools/browser-check.mjs de la Ronda, como IA Privada):
//   1. ninguna página se sale de ancho en 375, 768 y 1024 px, en claro y en oscuro, con todo lo plegable abierto;
//   2. el selector de tema funciona y se recuerda;
//   3. un término del glosario abre su globo (popover, sin JavaScript propio);
//   4. el simulador anda en 2D (Chrome sin WebGL: el respaldo): apostar, preguntar con el servidor vacío y ver la
//      primera palabra en el TTFT de la herramienta, la respuesta escribiéndose y la meta «El servidor vacío» cumplida;
//      con 8 conversaciones y ×600 corre la carga;
//   5. la escena 3D (Chrome con WebGL por software): el lienzo se ve, dibuja un cuadro con color, cambia de vista, el
//      globito de un proceso abre, preguntar da el mismo TTFT, el mouse acerca y gira (doble clic vuelve), la cámara
//      lenta pone 1 conversación a ×0.1 con su señal con nombre, y están las tarjetas de las GPUs; sin errores;
//   6. sin JavaScript la página trae el SVG del flujo, las cuentas y la tabla del p95;
//   6b. la torre de dos GPUs: en 3D dibuja sus 16 cables hilo por hilo, cambia de vista, pone las tapas, despieza
//      y elegir una pieza o un cable (desde la lista o tocándolo en la escena) abre su ficha; sin WebGL se queda la
//      ilustración con las listas; sin JavaScript trae las tablas de piezas, cables y energía;
//   6c. «Ármala»: tocar la pieza que brilla la pone, un EPS en el PCIE_8P no entra, sin CPU_FAN se detiene en el aviso,
//      arreglado enciende hasta AA con todos los ventiladores, sin pasar de 250 llamadas de dibujo (375 y 1440 px);
//   6d. el servidor de rack: en 3D dibuja sus 16 cables, cambia de vista, elegir abre la ficha, la tapa, el despiece y
//      sacarlo sobre sus rieles (los cables de afuera se sueltan), sin pasar de 250 llamadas de dibujo; sin WebGL y sin JS;
//   6d2. el DGX por dentro: sus 12 cables y pistas, las vistas (la de la tarjeta madre saca las bandejas por atrás),
//      elegir, las tapas y el despiece; «Ármalo» con 4 fuentes, un DIMM flojo, una GPU sin asentar (Xid 79), un
//      ventilador fuera y sin el BMC, «Arréglalo» hasta nvidia-smi con las 8 y NV18; sin WebGL y sin JS;
//      «Hazlo trabajar» (los caminos de los datos): cada viaje, opción y falla, la escena iluminada y las 8 metas;
//   6e. la Jetson: en 3D dibuja la mesa con sus 4 cables, cambia de vista y elegir abre la ficha; «Córrele un modelo»
//      con el 3B en INT4 cabe y escribe a la velocidad medida por NVIDIA; un modelo que no cabe lo dice; la carga desde
//      la microSD tarda más que desde el NVMe; apilar Jetsons suma memoria sin subir el techo; sin WebGL el panel corre
//      igual; sin JavaScript trae la tabla de lo que corre en cada Jetson;
//   7. el service worker guarda todo (three.js en su propia caché) y el simulador abre, dibuja en 3D y corre sin conexión;
//   7b. la guía de la calculadora (fase 7): con la consulta, las pruebas con tus números, la vuelta y la impresión;
//   8. el inglés (/en/…, fase 8B): cada página a 375 y a 1440 sin salirse de ancho ni restos de español en lo que se ve;
//      sin JS, lang="en", hreflang, el enlace al español (y del español al inglés), enlaces internos con /en/ y sin
//      marcadores sueltos; sin conexión, el service worker trae las dos versiones y «Ask It a Question» corre.
//   9. «Ármalo a mano» (--solo mano): «Antes de empezar» en la torre, la Jetson, el rack, Enchúfalo, Visión y Tu compu, en español y
//      en inglés, a 375 y a 1440:
//      arriba de los pasos, sin salirse de ancho, con sus tres datos, herramientas y cuidados; en «Ármala», el primer paso
//      lleva a esa sección; y sin JavaScript la sección viene en el HTML.
//   10. La lista de piezas (--solo compras, fase 3): «Lo que necesitas para armarla» en los seis de «Ármalo a mano», en
//      español y en inglés, a 375, 1024 oscuro y 1440: se abre, no se sale de ancho, trae sus filas y ningún botón de
//      compra (todavía no hay links; en inglés, nunca); sin JavaScript viene en el HTML, después de los pasos.
//   11. La hoja para imprimir (--solo hoja, fase 4): /simuladores/<id>/hoja/ de los seis con armado, en español y en
//      inglés, a 375, 1024 oscuro y 1440: no se sale de ancho, trae sus pasos con casilla, palomear funciona y el botón
//      imprime; en papel (Chrome --print-to-pdf y tools/pdf-paginas.swift): carta, sin la barra ni el pie ni el botón,
//      y ningún paso partido entre dos páginas; sin JavaScript: el botón escondido, noindex, fuera del sitemap, en el
//      service worker, y la página del simulador la enlaza.
// Con --shot <carpeta> guarda capturas de cada vista. Uso: node tools/build.mjs && node tools/check.mjs [--shot dir]
import { createServer } from 'node:http';
import { readFileSync, existsSync, statSync, mkdirSync } from 'node:fs';
import { join, extname } from 'node:path';
import { spawn } from 'node:child_process';
import { pathToFileURL } from 'node:url';
import { ROOT } from './datos.mjs';

const DIST = join(ROOT, 'dist');
const BC = join(ROOT, '..', 'ml-system-design', 'tools', 'browser-check.mjs');
if (!existsSync(join(DIST, 'index.html'))) { console.error('[check] falta dist/: corre antes node tools/build.mjs'); process.exit(1); }
const SHOT = process.argv.includes('--shot') ? process.argv[process.argv.indexOf('--shot') + 1] : null;
if (SHOT) mkdirSync(SHOT, { recursive: true });
// --solo torre|rack|jetson|compu|enchufalo|despacho|cuarto|casos|workstation|escala|dgx|fila|vision|gigante|calc|modelo|precarga|guia|base|ingles|mano|compras|hoja: corre solo esa parte (para revisar rápido un equipo; sin --solo, todo)
const SOLO = process.argv.includes('--solo') ? process.argv[process.argv.indexOf('--solo') + 1] : null;
const quiero = (k) => !SOLO || SOLO === k;
const RETO = '/simuladores/hazle-una-pregunta/';
const TORRE = '/simuladores/la-torre/';
const RACK = '/simuladores/servidor-de-rack/';
const JETSON = '/simuladores/jetson/';
const ENCHUFALO = '/simuladores/enchufalo/';
const DESPACHO = '/simuladores/servidor-despacho/';
const CUARTO = '/simuladores/el-cuarto/';
const COMPU = '/simuladores/tu-compu/';
const UNIFICADA = '/simuladores/memoria-unificada/';
const WORKSTATION = '/simuladores/workstation/';
const ESCALA = '/simuladores/la-escala/';
const FILA = '/simuladores/fila-de-racks/';
const DGX = '/simuladores/dgx-por-dentro/';
const VISION = '/simuladores/vision/';
const GIGANTE = '/simuladores/modelo-gigante/';   // «El modelo gigante» (fase 5 de «Corre tu modelo»)
const CALC = '/calculadora/';
const MODELO = '/calculadora/tu-modelo/';   // «Corre tu modelo» (fase 3)
// «Proyectos de visión»: aquí, sin WebGL, se revisan los textos y la imagen de respaldo; la escena, con tools/proyectos-captura.mjs --revisar
const PROYECTOS = ['/proyectos/', ...JSON.parse(readFileSync(new URL('../content/proyectos/indice.json', import.meta.url), 'utf8')).orden.flatMap((id) => [`/proyectos/${id}/`, `/proyectos/${id}/cableado/`])];   // y su plano eléctrico; las letras encimadas, con tools/cableado-captura.mjs
const PAGES = ['/', RETO, TORRE, RACK, JETSON, COMPU, UNIFICADA, ENCHUFALO, DESPACHO, CUARTO, WORKSTATION, ESCALA, DGX, FILA, VISION, GIGANTE, CALC, '/calculadora/guia/', MODELO, ...PROYECTOS];
// «Visión industrial»: tiene su propio diseño (sin barra, sin tema claro y sin inglés); aquí solo se revisa que quepa y que no haya errores
const VISION_I = JSON.parse(readFileSync(new URL('../content/vision/indice.json', import.meta.url), 'utf8')), PAGES_VISION = ['/vision/', ...Object.keys(JSON.parse(readFileSync(new URL('../content/vision/mapas.json', import.meta.url), 'utf8'))).filter((k) => k !== 'nota').map((k) => `/vision/${k}/`), ...Object.keys(VISION_I.estaciones).map((k) => `/vision/${k}/`)];
// «Los 6 casos»: el índice y los cinco simuladores nuevos (el despacho es el simulador 8)
const CASOS = ['/casos/', ...['clinica', 'fabrica', 'financiera', 'gobierno', 'saas'].map((c) => `/simuladores/caso-${c}/`)];
const TYPES = { '.json': 'application/json', '.html': 'text/html; charset=utf-8', '.js': 'text/javascript', '.mjs': 'text/javascript', '.css': 'text/css', '.svg': 'image/svg+xml', '.png': 'image/png', '.webp': 'image/webp', '.jpg': 'image/jpeg', '.mp4': 'video/mp4', '.woff2': 'font/woff2', '.webmanifest': 'application/manifest+json' };

let offline = false;
const server = createServer((req, res) => {
  const path = decodeURIComponent(new URL(req.url, 'http://x').pathname).replace(/^\/v\/[^/]+(?=\/)/, ''); // /v/<BUILD>/x.js → /x.js, como el rewrite de vercel.json
  if (path === '/__offline') { offline = true; res.end('ok'); return; }
  if (offline) { req.socket.destroy(); return; }
  if (!path.endsWith('/') && !extname(path)) { res.writeHead(308, { Location: path + '/' }); res.end(); return; }
  let file = join(DIST, path);
  if (path.endsWith('/')) file = join(file, 'index.html');
  if (!file.startsWith(DIST) || !existsSync(file) || !statSync(file).isFile()) { res.writeHead(404); res.end('404'); return; }
  res.writeHead(200, { 'Content-Type': TYPES[extname(file)] || 'application/octet-stream', 'Cache-Control': 'no-cache' });
  res.end(readFileSync(file));
});
await new Promise((r) => server.listen(0, '127.0.0.1', r));
const BASE = `http://localhost:${server.address().port}`;

const OVERFLOW = `(async () => {
  const measure = () => {
    const cw = document.documentElement.clientWidth, out = [];
    const scrollBox = (el) => /(auto|scroll|hidden)/.test(getComputedStyle(el).overflowX);
    document.querySelectorAll('body *').forEach((el) => {
      if (el.closest('.skip') || el.closest('[popover]')) return;
      const r = el.getBoundingClientRect();
      if (!r.width || (r.right <= cw + 0.5 && r.left >= -0.5)) return;
      let p = el.parentElement, inside = false;
      while (p && p !== document.body) { if (scrollBox(p)) { inside = true; break; } p = p.parentElement; }
      if (!inside) out.push(el.tagName.toLowerCase() + (typeof el.className === 'string' && el.className ? '.' + el.className.trim().split(/\\s+/).join('.') : '') + ' [' + Math.round(r.left) + '..' + Math.round(r.right) + ']');
    });
    // el nombre del sitio en la barra: cortado (más ancho que su caja) o encimado con el idioma y el tema (fase 8)
    const n = document.querySelector('.marca__n'), d = document.querySelector('.barra__d');
    const nombre = n && d && (n.scrollWidth > n.clientWidth + 1 || n.getBoundingClientRect().right > d.getBoundingClientRect().left + 0.5) ? 1 : 0;
    if (nombre) out.push('.marca__n cortado');
    return { scrollWidth: document.documentElement.scrollWidth, innerWidth: innerWidth, wide: out.length, sample: out.slice(0, 5) };
  };
  const a = measure();
  document.querySelectorAll('details').forEach((d) => { d.open = true; });
  await new Promise((r) => setTimeout(r, 300));
  const b = measure();
  return JSON.stringify({ a, b });
})()`;

const THEME = `(async () => {
  const wait = (ms) => new Promise((r) => setTimeout(r, ms));
  const bg = () => getComputedStyle(document.body).backgroundColor;
  const lum = (c) => { const m = c.match(/\\d+(\\.\\d+)?/g).map(Number); return 0.2126 * m[0] + 0.7152 * m[1] + 0.0722 * m[2]; };
  const pick = async (t) => { const b = document.querySelector('.tema [data-tema="' + t + '"]'); b.click(); await wait(120); return { bg: bg(), saved: localStorage.getItem('arma-tema'), pressed: b.getAttribute('aria-pressed'), attr: document.documentElement.getAttribute('data-theme') }; };
  const sys = bg();
  const light = await pick('light'), dark = await pick('dark'), auto = await pick('auto');
  const ok = lum(light.bg) > lum(dark.bg) + 100 && dark.bg === sys && auto.bg === sys && light.saved === 'light' && dark.saved === 'dark' && auto.saved === null && auto.attr === null && light.pressed === 'true';
  return JSON.stringify({ ok, sys, light: light.bg, dark: dark.bg });
})()`;

const GLOBO = `(async () => {
  const wait = (ms) => new Promise((r) => setTimeout(r, ms));
  const b = document.querySelector('button.glo');
  if (!b) return JSON.stringify({ ok: true, nota: 'sin términos' });
  b.scrollIntoView({ block: 'center' }); await wait(100); b.click(); await wait(150);
  const pop = document.getElementById(b.getAttribute('popovertarget'));
  const abierto = pop.matches(':popover-open'), r = pop.getBoundingClientRect();
  const dentro = r.left >= -0.5 && r.right <= document.documentElement.clientWidth + 0.5;
  pop.hidePopover(); await wait(50);
  return JSON.stringify({ ok: abierto && dentro && !pop.matches(':popover-open'), termino: pop.querySelector('.glo-pop__t').textContent, dentro });
})()`;

// El reto en vivo: apostar, preguntar con el servidor vacío, esperar la primera palabra y parte de la respuesta.
const RETO_JS = `(async () => {
  const wait = (ms) => new Promise((r) => setTimeout(r, ms));
  const q = (s) => document.querySelector(s);
  const D = JSON.parse(q('#datos-reto').textContent);
  const antesPreguntar = !q('[data-accion="preguntar"]').disabled;   // los retos son opcionales: se puede preguntar sin apostar
  const dosD = !q('[data-lienzo]').classList.contains('con-3d') && !!q('[data-flujo-svg] svg');
  q('[data-apuesta="prefill"]').click(); await wait(250);
  const habilitado = !q('[data-accion="preguntar"]').disabled;
  q('[data-accion="preguntar"]').click();
  await wait(1200);
  const enLectura = q('[data-pantalla-estado]').textContent;
  await wait(3200);
  const ttft = q('[data-lectura="ttft"] [data-valor]').textContent, texto = q('[data-pantalla-resp]').textContent;
  const meta = q('[data-meta="vacio"]').classList.contains('is-hecha'), apuesta = q('[data-apuesta-msg]').textContent;
  const ttftNum = parseFloat(ttft);
  // la carga: 8 conversaciones, a la menos ocupada, ×600 por 2 s reales (≈ 20 min simulados)
  const r = q('[data-control="conversaciones"]'); r.value = '8'; r.dispatchEvent(new Event('input', { bubbles: true }));
  q('[data-reparto="menos-ocupada"]').click(); q('[data-reloj="600"]').click();
  await wait(2200);
  const fila = q('[data-lectura="fila"] [data-valor]').textContent, metaReparto = q('[data-meta="reparto"]').classList.contains('is-hecha');
  const fichas = document.querySelectorAll('.fv-esc').length;
  const malo = /undefined|NaN|\\{[a-z_]+\\}/.test(document.querySelector('.sim').textContent);
  return JSON.stringify({ ok: antesPreguntar && habilitado && dosD && Math.abs(ttftNum - D.ttftVacio) < 0.02 && texto.length > 40 && meta && metaReparto && !malo,
    antesPreguntar, habilitado, dosD, enLectura, ttft, esperado: D.ttftVacio.toFixed(2), texto: texto.slice(0, 60), meta, apuesta: apuesta.slice(0, 80), fila, metaReparto, fichas, malo });
})()`;

// La escena 3D: lienzo visible, un cuadro con color, las vistas, el globito y el mismo TTFT que en 2D.
const ESCENA = `(async () => {
  const wait = (ms) => new Promise((r) => setTimeout(r, ms));
  const q = (s) => document.querySelector(s);
  for (let i = 0; i < 40 && !window.__arma3d; i++) await wait(100);
  const E = window.__arma3d;
  if (!E) return JSON.stringify({ ok: false, error: 'sin escena 3D' });
  const D = JSON.parse(q('#datos-reto').textContent);
  const cv = q('canvas.escena3d'), r = cv.getBoundingClientRect();
  const visible = r.width > 200 && r.height > 200 && getComputedStyle(cv).display !== 'none' && q('[data-lienzo]').classList.contains('con-3d') && getComputedStyle(q('[data-flujo-svg]')).display === 'none';
  const m0 = E.muestra();
  q('[data-accion="preguntar"]').click(); await wait(4200);
  const ttft = parseFloat(q('[data-lectura="ttft"] [data-valor]').textContent);
  const vistas = [];
  for (const v of ['servidor', 'oficina', 'todo']) { q('[data-vista="' + v + '"]').click(); await wait(900); vistas.push(E.vistaActual === v && q('[data-vista="' + v + '"]').getAttribute('aria-pressed') === 'true'); }
  q('[data-info="prefill"]').click(); await wait(900);
  const globo = !q('[data-globito]').hidden && /prefill/i.test(q('[data-globito]').textContent) && E.vistaActual === 'servidor';
  q('[data-globito-cerrar]').click(); await wait(100);
  // con el mouse: la rueda acerca, arrastrar gira, doble clic vuelve a la vista
  const cv2 = q('canvas.escena3d'), b2 = cv2.getBoundingClientRect(), cx = b2.left + b2.width / 2, cy = b2.top + b2.height / 2;
  const p0 = E.camaraPos;
  cv2.dispatchEvent(new WheelEvent('wheel', { deltaY: -300, clientX: cx, clientY: cy, bubbles: true, cancelable: true })); await wait(80);
  const p1 = E.camaraPos;
  const pe = (t, x, y) => cv2.dispatchEvent(new PointerEvent(t, { pointerType: 'mouse', pointerId: 1, button: 0, clientX: x, clientY: y, bubbles: true }));
  pe('pointerdown', cx, cy); for (let i = 1; i <= 8; i++) { pe('pointermove', cx - i * 10, cy); await wait(16); } pe('pointerup', cx - 80, cy); await wait(80);
  const p2 = E.camaraPos;
  // un doble clic justo después de arrastrar no cuenta (dos arrastres seguidos el navegador los toma por doble clic)
  cv2.dispatchEvent(new MouseEvent('dblclick', { bubbles: true })); await wait(100);
  const sigue = E.camaraPos.join() === p2.join();
  await wait(900);
  cv2.dispatchEvent(new MouseEvent('dblclick', { bubbles: true })); await wait(1000);
  const raton = p1.join() !== p0.join() && p2.join() !== p1.join() && sigue && E.camaraPos.join() === p0.join();
  // el caso «una pregunta»: 1 conversación, cámara lenta con su velocidad regulable y su paquete con nombre viajando
  q('[data-caso="una"]').click(); await wait(1200);
  const lenta = q('[data-out="conversaciones"]').textContent === '1' && !q('[data-lenta]').hidden && q('[data-out="lenta"]').textContent === '×0.1'
    && [...document.querySelectorAll('.etq--senal')].some((x) => !x.hidden && x.textContent.length > 3);
  const rl = q('[data-control="lenta"]'); rl.value = '0'; rl.dispatchEvent(new Event('input', { bubbles: true })); await wait(50);
  const regula = q('[data-out="lenta"]').textContent === '×0.02';
  // el caso saturado: más conversaciones que lugares, y la fila crece en alguna GPU
  q('[data-caso="saturado"]').click(); await wait(2500);
  const satura = q('[data-out="conversaciones"]').textContent === String(D.casos.saturado.conversaciones) && [...document.querySelectorAll('[data-gpu] .gpu-t__fichas--fila i')].length > 0;
  // la ventanita de detalle de un parámetro
  q('[data-gpu="0"] [data-detalle="memoria"]').click(); await wait(150);
  const pop = q('[data-detalle-pop]');
  const detalle = pop.matches(':popover-open') && !q('[data-detalle-k="memoria"]').hidden && q('[data-detalle-k="fila"]').hidden;
  pop.hidePopover();
  const tarjetas = document.querySelectorAll('[data-gpu] .gpu-t__mem').length === D.reto.estado.replicas;
  // en pantallas anchas los paneles flotan sobre la escena y se pliegan; la cámara se vuelve a encuadrar
  let plega = true;
  if (getComputedStyle(q('[data-simpant]')).display === 'grid') {
    const c0 = E.camaraPos; q('[data-plegar="izq"]').click(); await wait(1000);
    plega = q('[data-simpant]').classList.contains('sin-izq') && E.camaraPos.join() !== c0.join();
    q('[data-plegar="izq"]').click(); await wait(300);
  }
  const m1 = E.muestra();
  return JSON.stringify({ ok: visible && m0.pintados > 0.02 && m0.colores > 12 && m1.cuadros > 5 && Math.abs(ttft - D.ttftVacio) < 0.02 && vistas.every(Boolean) && globo && q('[data-globito]').hidden && raton && lenta && regula && satura && detalle && tarjetas && plega,
    raton, lenta, regula, satura, detalle, tarjetas, plega, visible, lienzo: Math.round(r.width) + 'x' + Math.round(r.height), pintados: +m0.pintados.toFixed(2), colores: m0.colores, cuadros: m1.cuadros, ttft, vistas, globo });
})()`;

const SINJS = `(() => { const svg = document.querySelector('[data-flujo-svg] svg'); return JSON.stringify({ ok: !!svg && svg.querySelectorAll('.dg-node').length === 5 && !!svg.querySelector('.fv') && document.querySelectorAll('#tanda td').length === 12 && document.querySelectorAll('#cuentas tr').length >= 6, nodos: svg ? svg.querySelectorAll('.dg-node').length : 0, tanda: document.querySelectorAll('#tanda td').length }); })()`;


const TORRE_JS = `(async () => {
  const wait = (ms) => new Promise((r) => setTimeout(r, ms));
  const errs = [];
  for (let i = 0; i < 60 && !window.__torre3d && !window.__torre3dError; i++) await wait(100);
  const T = window.__torre3d;
  if (!T) return JSON.stringify({ ok: false, error: window.__torre3dError || 'sin escena' });
  const m0 = T.muestra();
  if (m0.pintados < 0.03) errs.push('casi no pinta: ' + m0.pintados);
  if (m0.cables.filter((c) => !c.endsWith('_mal')).length !== 16) errs.push('cables: ' + m0.cables.length);
  if (m0.hilos < 100) errs.push('hilos: ' + m0.hilos);
  for (const v of ['frente', 'atras', 'madre', 'gpus', 'bandeja', 'abierta']) { document.querySelector('[data-vista="' + v + '"]').click(); await wait(850); if (T.vistaActual !== v) errs.push('vista ' + v); }
  // elegir desde la lista: la ficha cambia, el botón queda marcado y lo demás se vuelve transparente
  const b = document.querySelector('[data-elegir="cable:gpu1_12v"]'); b.click(); await wait(900);
  const ficha = document.querySelector('[data-ficha]').textContent;
  if (!/12V-2x6/.test(ficha) || b.getAttribute('aria-pressed') !== 'true') errs.push('ficha del cable');
  if (!document.querySelectorAll('[data-ficha] .hilo').length) errs.push('sin hilos en la ficha');
  // la ventanita de la pieza real: su nombre y «Ver fotos» con una búsqueda de imágenes
  const vr = document.querySelector('[data-real]');
  if (!vr || vr.hidden || !/12V-2x6/.test(vr.textContent) || !/google\\.com\\/search\\?tbm=isch&q=12V-2x6/.test(document.querySelector('[data-real-a]').href)) errs.push('la ventanita del cable real');
  // de la ficha del cable a la de su GPU
  const ir = document.querySelector('[data-ficha] [data-ir="pieza:gpu1"]'); if (ir) { ir.click(); await wait(900); } else errs.push('sin botón a la GPU');
  if (!/GPU 1/.test(document.querySelector('[data-ficha]').textContent)) errs.push('ficha de la GPU');
  // tocar la escena: el centro de la tarjeta madre (desde la vista de la tarjeta)
  document.querySelector('[data-ficha] [data-soltar]').click(); await wait(200);
  document.querySelector('[data-vista="madre"]').click(); await wait(900);
  const c = document.querySelector('canvas.escena3d'), r = c.getBoundingClientRect();
  const p = T.enPantallaDe({ tipo: 'pieza', id: 'disipador' });
  if (p && p.dentro) {
    const o = { bubbles: true, clientX: r.left + p.x, clientY: r.top + p.y, pointerType: 'mouse', pointerId: 1, button: 0 };
    c.dispatchEvent(new PointerEvent('pointerdown', o)); c.dispatchEvent(new PointerEvent('pointerup', o)); await wait(300);
    if (!/[Dd]isipador|CPU|Noctua/.test(document.querySelector('[data-ficha]').textContent)) errs.push('tocar la escena: ' + document.querySelector('[data-ficha] .ficha__t')?.textContent);
  } else errs.push('el disipador no se ve en la vista de la tarjeta');
  // tapas puestas y despiece completo: sigue dibujando
  document.querySelector('[data-tapas="puestas"]').click();
  const rg = document.querySelector('[data-control="despiece"]'); rg.value = '1'; rg.dispatchEvent(new Event('input', { bubbles: true }));
  await wait(1200);
  const m1 = T.muestra();
  if (m1.pintados < 0.03) errs.push('despiezada no pinta');
  document.querySelector('[data-tapas="quitadas"]').click(); rg.value = '0'; rg.dispatchEvent(new Event('input', { bubbles: true }));
  return JSON.stringify({ ok: errs.length === 0, errs, pinta: Math.round(m0.pintados * 100) / 100, colores: m0.colores, hilos: m0.hilos });
})()`;
// «Ármala»: con el dedo (toque) o el mouse, la pieza que brilla se pone; un EPS en el PCIE_8P no entra; sin CPU_FAN
// se detiene en el aviso; armada completa enciende hasta AA con todos los ventiladores girando. Sin pasar de 250
// llamadas de dibujo, y sin salirse de ancho.
const ARMAR_JS = `(async () => {
  const wait = (ms) => new Promise((r) => setTimeout(r, ms));
  const errs = [];
  // la escena y «Ármala» llegan por separado (window.__armado se pone al final del módulo, después de cargar el panel
  // del simulador): se esperan las dos, o la escena ganaba la carrera y salía «sin escena» (fase 8 de la calculadora)
  for (let i = 0; i < 200 && !(window.__torre3d && window.__armado) && !window.__torre3dError; i++) await wait(100);
  const T = window.__torre3d, A = window.__armado;
  if (!T || !A) return JSON.stringify({ ok: false, error: window.__torre3dError || 'sin escena' });
  const q = (s) => document.querySelector(s), btn = (a) => q('[data-armar-accion="' + a + '"]');
  q('[data-modo="armar"]').click(); await wait(1200);
  if (q('[data-armar]').hidden || !/1/.test(q('.armar__n').textContent)) errs.push('no entra a Ármala');
  if (T.estadoArmado().visibles.gpu1 || T.estadoArmado().cables.atx24) errs.push('al empezar ya hay piezas puestas');
  // tocar la pieza que brilla (el CPU)
  const c = q('canvas.escena3d'), r = c.getBoundingClientRect(), p = T.enPantallaGolpe();
  if (p && p.dentro) {
    const o = { bubbles: true, clientX: r.left + p.x, clientY: r.top + p.y, pointerType: 'touch', pointerId: 7, isPrimary: true, button: 0 };
    c.dispatchEvent(new PointerEvent('pointerdown', o)); c.dispatchEvent(new PointerEvent('pointerup', o)); await wait(400);
    if (A.est.hecho.cpu !== 'ok') errs.push('tocar la pieza no la pone');
  } else errs.push('la pieza que brilla no se ve');
  // con botones hasta el primer EPS: el intento equivocado no entra y el paso sigue pendiente
  for (let i = 0; i < 12 && !btn('intento:eps_en_pcie'); i++) { const b = btn('hacer') || q('[data-armar-accion^="opcion:"]'); b.click(); await wait(80); }
  btn('intento:eps_en_pcie').click(); await wait(500);
  if (!T.estadoArmado().intento || 'eps1' in A.est.hecho || !/No entra/.test(q('.armar__msg').textContent)) errs.push('el EPS en el PCIE_8P');
  // el ventilador del CPU sin conectar, lo demás bien, y enciende
  for (let i = 0; i < 30 && !/ventilador del CPU/.test(q('.armar__t').textContent); i++) { (btn('hacer') || q('[data-armar-accion^="opcion:"]')).click(); await wait(60); }
  btn('saltar').click(); await wait(100);
  if (A.est.hecho.cpu_fan !== 'sin') errs.push('no quedó sin CPU_FAN: ' + JSON.stringify(A.est.hecho).slice(-80));
  btn('todo').click(); await wait(300);
  btn('encender').click(); await wait(12000);
  let e = T.estadoArmado();
  if (!/CPU Fan Error/i.test(q('[data-armar]').textContent) || e.codigo !== '97' || !e.marcas) errs.push('sin CPU_FAN: ' + JSON.stringify(e));
  // arreglarlo y encender otra vez: llega a AA con todo girando
  q('[data-armar-accion="arreglar:fan"]').click(); await wait(300);
  btn('encender').click(); await wait(12000);
  e = T.estadoArmado();
  const m = T.muestra();
  if (e.codigo !== 'AA' || e.giran < 9 || !q('.armar__bien')) errs.push('encendida: ' + JSON.stringify(e));
  if (m.llamadas > 250) errs.push('llamadas de dibujo: ' + m.llamadas);
  if (document.documentElement.scrollWidth > innerWidth) errs.push('se sale de ancho: ' + document.documentElement.scrollWidth);
  // de vuelta a recorrer: todo en su lugar
  q('[data-modo="recorrer"]').click(); await wait(800);
  if (T.armando || !T.estadoArmado().visibles.gpu2) errs.push('al volver a recorrer');
  return JSON.stringify({ ok: errs.length === 0, errs, llamadas: m.llamadas, triangulos: m.triangulos });
})()`;

// «Ármalo» del rack: empieza sobre la mesa; tocar lo que brilla pone el riel; GPUs pasivas, un ventilador fuera, sin
// los de atrás (su cable se brinca solo) y la fuente 2 a la misma PDU; encender desde el BMC muestra las tres fallas con
// sus marcas; «Arréglalo» hasta que queda bien, sin pasar de 250 llamadas de dibujo ni salirse de ancho.
const ARMAR_RACK_JS = `(async () => {
  const wait = (ms) => new Promise((r) => setTimeout(r, ms));
  const errs = [];
  // la escena y «Ármala» llegan por separado (window.__armado se pone al final del módulo, después de cargar el panel
  // del simulador): se esperan las dos, o la escena ganaba la carrera y salía «sin escena» (fase 8 de la calculadora)
  for (let i = 0; i < 200 && !(window.__torre3d && window.__armado) && !window.__torre3dError; i++) await wait(100);
  const T = window.__torre3d, A = window.__armado;
  if (!T || !A) return JSON.stringify({ ok: false, error: window.__torre3dError || 'sin escena' });
  const q = (s) => document.querySelector(s), btn = (a) => q('[data-armar-accion="' + a + '"]');
  const actual = () => { const li = q('[data-paso].is-actual'); return li && li.dataset.paso; };
  const x0 = T.cajaPieza('chasis').min[0];
  q('[data-modo="armar"]').click(); await wait(1200);
  if (q('[data-armar]').hidden || !/1/.test(q('.armar__n').textContent)) errs.push('no entra a Ármalo');
  let e = T.estadoArmado();
  if (e.visibles.fuente1 || e.cables.atx24 || !e.mesa || !(T.cajaPieza('chasis').min[0] < x0 - 300)) errs.push('al empezar: ' + JSON.stringify({ mesa: e.mesa, x: T.cajaPieza('chasis').min[0] }));
  // tocar lo que brilla (el riel de afuera)
  const c = q('canvas.escena3d'), r = c.getBoundingClientRect(), p = T.enPantallaGolpe();
  if (p && p.dentro) {
    const o = { bubbles: true, clientX: r.left + p.x, clientY: r.top + p.y, pointerType: 'touch', pointerId: 7, isPrimary: true, button: 0 };
    c.dispatchEvent(new PointerEvent('pointerdown', o)); c.dispatchEvent(new PointerEvent('pointerup', o)); await wait(400);
    if (A.est.hecho.riel_fuera !== 'ok') errs.push('tocar el riel no lo pone');
  } else errs.push('el riel que brilla no se ve');
  // con botones, con fallas en el camino
  const elige = { gpu1: 'opcion:pasiva', ventiladores: 'opcion:3', ventiladores_atras: 'opcion:no', corriente_b: 'opcion:a' };
  let vioOmitido = false;
  for (let i = 0; i < 40 && actual(); i++) {
    const id = actual();
    if (id === 'f_panel' && q('[data-paso="cha_fan_atras"].is-omitido')) vioOmitido = true;
    const b = btn(elige[id] || 'hacer') || q('[data-armar-accion^="opcion:"]');
    b.click(); await wait(60);
  }
  if (!vioOmitido || 'cha_fan_atras' in A.est.hecho) errs.push('el cable de los ventiladores de atrás no se brincó');
  window.scrollTo(0, 0); await wait(1500);                     // la escena solo se mueve mientras se ve
  e = T.estadoArmado();
  if (!e.mal || e.cables.corriente_b || e.modulo4 || e.mesa) errs.push('armado con fallas: ' + JSON.stringify({ mal: e.mal, b: e.cables.corriente_b, m4: e.modulo4, mesa: e.mesa }));
  if (Math.abs(T.cajaPieza('chasis').min[0] - x0) > 2) errs.push('no entró al rack');
  btn('encender').click(); await wait(11000);
  const r1 = window.__armadoUltimo;
  e = T.estadoArmado();
  if (r1.avisos.join() !== 'misma_pdu,ventilador,pasiva_sin_aire' || r1.prueba !== 'misma' || !e.marcas || !/redundancia de mentira/.test(q('[data-armar]').textContent) || !/CHA_FAN4/.test(q('.armar__pantalla').textContent)) errs.push('encendido con fallas: ' + JSON.stringify({ avisos: r1.avisos, prueba: r1.prueba, marcas: e.marcas }));
  // «Arréglalo» hasta que queda bien
  let vueltas = 0;
  while (!q('.armar__bien') && vueltas < 5) {
    for (let k = 0; k < 6 && q('[data-armar-accion^="arreglar:"]'); k++) { q('[data-armar-accion^="arreglar:"]').click(); await wait(150); }
    btn('encender').click(); await wait(11000); vueltas++;
  }
  e = T.estadoArmado();
  const m = T.muestra();
  if (!q('.armar__bien') || window.__armadoUltimo.prueba !== 'ok' || e.giran < 10 || e.mal) errs.push('arreglado: ' + JSON.stringify({ vueltas, avisos: window.__armadoUltimo.avisos, giran: e.giran }));
  if (m.llamadas > 250) errs.push('llamadas de dibujo: ' + m.llamadas);
  if (document.documentElement.scrollWidth > innerWidth) errs.push('se sale de ancho: ' + document.documentElement.scrollWidth);
  // de vuelta a recorrer: todo en su lugar, el servidor en el rack y sin la mesa
  q('[data-modo="recorrer"]').click(); window.scrollTo(0, 0); await wait(1800);
  e = T.estadoArmado();
  if (T.armando || !e.visibles.gpu2 || e.mesa || e.mal || !e.modulo4 || Math.abs(T.cajaPieza('chasis').min[0] - x0) > 2) errs.push('al volver a recorrer');
  return JSON.stringify({ ok: errs.length === 0, errs, vueltas, llamadas: m.llamadas, triangulos: m.triangulos });
})()`;

// el servidor de rack: sus 16 cables, las vistas, elegir desde la lista y tocando, la tapa, el despiece y los rieles
const RACK_JS = `(async () => {
  const wait = (ms) => new Promise((r) => setTimeout(r, ms));
  const errs = [];
  for (let i = 0; i < 60 && !window.__torre3d && !window.__torre3dError; i++) await wait(100);
  const T = window.__torre3d;
  if (!T) return JSON.stringify({ ok: false, error: window.__torre3dError || 'sin escena' });
  const q = (s) => document.querySelector(s);
  const m0 = T.muestra();
  if (m0.pintados < 0.03) errs.push('casi no pinta: ' + m0.pintados);
  if (m0.cables.filter((c) => !c.endsWith('_mal')).length !== 16) errs.push('cables: ' + m0.cables.length);
  if (m0.hilos < 80) errs.push('hilos: ' + m0.hilos);
  if (m0.llamadas > 250) errs.push('llamadas de dibujo: ' + m0.llamadas);
  for (const v of ['rack', 'frente', 'madre', 'atras', 'pdu', 'adentro']) { q('[data-vista="' + v + '"]').click(); await wait(850); if (T.vistaActual !== v) errs.push('vista ' + v); }
  // elegir desde la lista: la ficha del adaptador de la GPU y, de ahí, su PDB
  const b = q('[data-elegir="cable:gpu1_12v"]'); b.click(); await wait(900);
  if (!/12V-2x6/.test(q('[data-ficha]').textContent) || b.getAttribute('aria-pressed') !== 'true') errs.push('ficha del cable');
  if (!document.querySelectorAll('[data-ficha] .hilo').length) errs.push('sin hilos en la ficha');
  const ir = q('[data-ficha] [data-ir="pieza:pdb"]'); if (ir) { ir.click(); await wait(900); } else errs.push('sin botón a la PDB');
  if (!/PDB/.test(q('[data-ficha]').textContent)) errs.push('ficha de la PDB');
  // tocar la escena: el disipador, desde la vista de la tarjeta
  q('[data-ficha] [data-soltar]').click(); await wait(200);
  q('[data-vista="madre"]').click(); await wait(900);
  const c = q('canvas.escena3d'), r = c.getBoundingClientRect();
  const p = T.enPantallaDe({ tipo: 'pieza', id: 'disipador' });
  if (p && p.dentro) {
    const o = { bubbles: true, clientX: r.left + p.x, clientY: r.top + p.y, pointerType: 'mouse', pointerId: 1, button: 0 };
    c.dispatchEvent(new PointerEvent('pointerdown', o)); c.dispatchEvent(new PointerEvent('pointerup', o)); await wait(300);
    if (!q('[data-ficha] .ficha__t')) errs.push('tocar la escena no abre una ficha');
  } else errs.push('el disipador no se ve en la vista de la tarjeta');
  // sacarlo sobre sus rieles: sale hacia el frente y los cables de afuera se sueltan; luego vuelve
  window.scrollTo(0, 0); await wait(300);                     // la escena solo se mueve mientras se ve
  const x0 = T.cajaPieza('chasis').min[0];
  q('[data-rieles="fuera"]').click(); await wait(1500);
  const x1 = T.cajaPieza('chasis').min[0];
  if (!T.fuera || !(x1 < x0 - 200)) errs.push('los rieles: ' + x0 + ' → ' + x1);
  q('[data-rieles="dentro"]').click(); await wait(1500);
  if (T.fuera || Math.abs(T.cajaPieza('chasis').min[0] - x0) > 2) errs.push('no vuelve a entrar');
  // la tapa puesta y el despiece completo: sigue dibujando
  q('[data-tapas="puestas"]').click();
  const rg = q('[data-control="despiece"]'); rg.value = '1'; rg.dispatchEvent(new Event('input', { bubbles: true }));
  await wait(1200);
  const m1 = T.muestra();
  if (m1.pintados < 0.03) errs.push('despiezado no pinta');
  q('[data-tapas="quitadas"]').click(); rg.value = '0'; rg.dispatchEvent(new Event('input', { bubbles: true }));
  if (document.documentElement.scrollWidth > innerWidth) errs.push('se sale de ancho: ' + document.documentElement.scrollWidth);
  return JSON.stringify({ ok: errs.length === 0, errs, pinta: Math.round(m0.pintados * 100) / 100, colores: m0.colores, hilos: m0.hilos, llamadas: m0.llamadas, triangulos: m0.triangulos });
})()`;
// «El DGX por dentro»: en 3D dibuja sus 12 cables y pistas, cambia de vista (la de la tarjeta madre saca las bandejas por
// atrás), elegir abre la ficha, las tapas y el despiece; sin pasar de 250 llamadas de dibujo
const DGX_JS = `(async () => {
  const wait = (ms) => new Promise((r) => setTimeout(r, ms));
  const errs = [];
  for (let i = 0; i < 200 && !window.__torre3d && !window.__torre3dError; i++) await wait(100);
  const T = window.__torre3d;
  if (!T) return JSON.stringify({ ok: false, error: window.__torre3dError || 'sin escena' });
  const q = (s) => document.querySelector(s);
  // (la página arranca en «Hazlo trabajar»: esto es «Recorrerlo»)
  q('[data-modo="recorrer"]').click(); await wait(300);
  const m0 = T.muestra();
  if (m0.pintados < 0.03) errs.push('casi no pinta: ' + m0.pintados);
  if (m0.cables.length !== 12) errs.push('cables: ' + m0.cables.length);
  if (m0.hilos < 60) errs.push('hilos: ' + m0.hilos);
  if (m0.llamadas > 250) errs.push('llamadas de dibujo: ' + m0.llamadas);
  for (const v of ['frente', 'gpus', 'atras', 'rack', 'adentro']) { q('[data-vista="' + v + '"]').click(); await wait(850); if (T.vistaActual !== v) errs.push('vista ' + v); }
  // la tarjeta madre va debajo de las GPUs: su vista saca las bandejas por atrás (y el control lo dice)
  window.scrollTo(0, 0); await wait(300);
  const x0 = T.cajaPieza('bandeja_mb').min[0];
  q('[data-vista="madre"]').click(); await wait(1800);
  if (!T.fuera || q('[data-rieles="fuera"]').getAttribute('aria-pressed') !== 'true' || !(T.cajaPieza('bandeja_mb').min[0] > x0 + 1000)) errs.push('la vista de la tarjeta madre no sacó las bandejas');
  // elegir desde la lista: las pistas NVLink y, de ahí, los NVSwitch
  const b = q('[data-elegir="cable:nvlink"]'); b.click(); await wait(900);
  if (!/NVSwitch/.test(q('[data-ficha]').textContent) || b.getAttribute('aria-pressed') !== 'true') errs.push('ficha de NVLink');
  const ir = q('[data-ficha] [data-ir="pieza:nvswitch"]'); if (ir) { ir.click(); await wait(900); } else errs.push('sin botón a los NVSwitch');
  if (!/NVLink 5 Switch/.test(q('[data-ficha]').textContent)) errs.push('ficha de los NVSwitch');
  q('[data-ficha] [data-soltar]').click(); await wait(200);
  // tocar la escena: un CPU, con la bandeja afuera
  q('[data-vista="madre"]').click(); await wait(1200);
  const c = q('canvas.escena3d'), r = c.getBoundingClientRect(), p = T.enPantallaDe({ tipo: 'pieza', id: 'modulos_red' });
  if (p && p.dentro) {
    const o = { bubbles: true, clientX: r.left + p.x, clientY: r.top + p.y, pointerType: 'mouse', pointerId: 1, button: 0 };
    c.dispatchEvent(new PointerEvent('pointerdown', o)); c.dispatchEvent(new PointerEvent('pointerup', o)); await wait(300);
    if (!q('[data-ficha] .ficha__t')) errs.push('tocar la escena no abre una ficha');
  } else errs.push('los módulos de red no se ven con la bandeja afuera');
  window.scrollTo(0, 0); await wait(300);
  q('[data-rieles="dentro"]').click(); await wait(1800);
  if (T.fuera || Math.abs(T.cajaPieza('bandeja_mb').min[0] - x0) > 2) errs.push('las bandejas no vuelven a entrar');
  q('[data-tapas="puestas"]').click();
  const rg = q('[data-control="despiece"]'); rg.value = '1'; rg.dispatchEvent(new Event('input', { bubbles: true }));
  await wait(1200);
  if (T.muestra().pintados < 0.03) errs.push('despiezado no pinta');
  q('[data-tapas="quitadas"]').click(); rg.value = '0'; rg.dispatchEvent(new Event('input', { bubbles: true }));
  if (document.documentElement.scrollWidth > innerWidth) errs.push('se sale de ancho: ' + document.documentElement.scrollWidth);
  return JSON.stringify({ ok: errs.length === 0, errs, pinta: Math.round(m0.pintados * 100) / 100, colores: m0.colores, hilos: m0.hilos, llamadas: m0.llamadas, triangulos: m0.triangulos });
})()`;
// «El DGX por dentro», «Hazlo trabajar» (CAMINOS): arranca en ese modo; cada viaje ilumina su camino en la escena con
// su tramo más angosto en ámbar y los puntos corriendo; cada opción cambia lo que debe (la RAM, PCIe, el CPU 1, Adam);
// cada falla (un U.2, una BlueField-3, la GPU 3) se pinta en rojo y para lo que tiene que parar; las 8 metas; sin
// pasar de 250 llamadas de dibujo ni salirse de ancho; al ir a «Recorrerlo» la escena se apaga
const CAMINOS_JS = `(async () => {
  const wait = (ms) => new Promise((r) => setTimeout(r, ms));
  const errs = [];
  for (let i = 0; i < 80 && !(window.__caminos && (window.__torre3d || window.__torre3dError)); i++) await wait(100);
  const C = window.__caminos, T = window.__torre3d;
  if (!C || !T) return JSON.stringify({ ok: false, error: window.__torre3dError || 'sin panel o sin escena' });
  const q = (s) => document.querySelector(s);
  const val = (k) => (q('[data-k-lect="' + k + '"] [data-valor]') || {}).textContent || '';
  const clase = (k) => (q('[data-k-lect="' + k + '"]') || {}).className || '';
  const seg = (t) => (/ ms$/.test(t) ? Number(t.replace(/[^0-9.]/g, '')) / 1000 : Number(t.replace(/[^0-9.]/g, '')));
  const clic = async (s) => { const b = q(s); if (!b) { errs.push('falta ' + s); return; } if (b.disabled) { errs.push('deshabilitado ' + s); return; } b.click(); await wait(120); };
  if (q('[data-modo="correr"]').getAttribute('aria-pressed') !== 'true') errs.push('no arranca en «Hazlo trabajar»');
  await clic('[data-k-falla="ninguna"]'); await clic('[data-k-modelo="l70"]');
  const E = () => T.estadoCaminos();
  // 1. cargar: de los U.2 (con y sin GDS), de la red y de la RAM
  await clic('[data-k-viaje="cargar"]'); await clic('[data-k-gds="si"]'); await clic('[data-k-origen="u2"]');
  let e = E();
  if (!e.visibles.includes('u2') || !e.visibles.includes('u2_bus') || e.cuello.join() !== 'u2' || e.visibles.includes('ram') || !e.pulsos || !/55.2/.test(e.etiqueta || '')) errs.push('cargar de los U.2 en la escena: ' + JSON.stringify(e));
  const tU2 = seg(val('tiempo'));
  if (!(tU2 > 2 && tU2 < 3) || !/U.2/.test(val('cuello')) || val('extra') !== 'nada') errs.push('cargar de los U.2: ' + val('tiempo') + ' · ' + val('cuello') + ' · ' + val('extra'));
  await clic('[data-k-gds="no"]');
  if (seg(val('tiempo')) !== tU2 || !/282 GB/.test(val('extra')) || !E().visibles.includes('ram')) errs.push('sin GDS: ' + val('tiempo') + ' · ' + val('extra'));
  await clic('[data-k-gds="si"]');
  await clic('[data-k-origen="red"]');
  if (!/3.53 s/.test(val('tiempo')) || E().cuello.join() !== 'red_bf3' || !E().visibles.includes('bf3')) errs.push('cargar por la red: ' + val('tiempo') + ' ' + JSON.stringify(E()));
  await clic('[data-k-origen="ram"]');
  if (!/ ms$/.test(val('tiempo')) || !/PCIe/.test(val('cuello')) || E().cuello.join() !== 'pcie_0,pcie_1') errs.push('cargar de la RAM: ' + val('tiempo') + ' · ' + val('cuello'));
  if (q('[data-k-tramos] .is-cuello') === null) errs.push('la lista de tramos no marca el más angosto');
  // 2. juntar: NVLink contra PCIe
  await clic('[data-k-viaje="juntar"]'); await clic('[data-k-enlace="nvlink"]');
  const tNv = seg(val('tiempo'));
  if (E().cuello.join() !== 'nvlink,nvswitch' || !E().visibles.includes('gpus')) errs.push('juntar por NVLink: ' + JSON.stringify(E()));
  await clic('[data-k-enlace="pcie"]');
  const tPc = seg(val('tiempo'));
  if (!(tPc > 10 * tNv) || !E().visibles.includes('upi') || !E().visibles.includes('cpus')) errs.push('juntar por PCIe: ' + tNv + ' contra ' + tPc);
  // 3. hablar: cada GPU su tarjeta contra solo las del CPU 1
  await clic('[data-k-viaje="hablar"]'); await clic('[data-k-tarjetas="propia"]');
  const tPr = seg(val('tiempo'));
  if (!E().visibles.includes('pcie_red_0') || E().visibles.includes('upi') || !/8 de 8/.test(val('extra'))) errs.push('hablar, cada GPU la suya: ' + JSON.stringify(E()) + ' ' + val('extra'));
  await clic('[data-k-tarjetas="cpu1"]');
  if (Math.abs(seg(val('tiempo')) - 2 * tPr) > 0.002 || !E().visibles.includes('upi') || !E().visibles.includes('cx1_bus') || !/4 de 8/.test(val('extra'))) errs.push('hablar, solo el CPU 1: ' + val('tiempo') + ' contra ' + tPr);
  const m = T.muestra();
  if (m.llamadas > 250) errs.push('llamadas de dibujo con un camino largo: ' + m.llamadas);
  // 4. guardar: los pesos y con Adam, a los U.2 y a la red
  await clic('[data-k-viaje="guardar"]'); await clic('[data-k-que="pesos"]'); await clic('[data-k-destino="u2"]');
  if (!/33.6/.test(val('cuello') + q('[data-k-lect="cuello"] [data-nota]').textContent) || !E().visibles.includes('u2')) errs.push('guardar los pesos en los U.2: ' + val('cuello'));
  await clic('[data-k-que="adam"]');
  if (!/1,129 GB/.test(val('mueve'))) errs.push('guardar con Adam: ' + val('mueve'));
  await clic('[data-k-destino="red"]'); await clic('[data-k-destino="u2"]');
  await clic('[data-k-modelo="l405"]');
  if (!/rojo/.test(clase('tiempo')) || !/No cabe/.test(q('[data-k-frase]').textContent)) errs.push('el 405B con Adam no avisa que no cabe');
  await clic('[data-k-modelo="l70"]');
  // 5. las fallas
  await clic('[data-k-viaje="cargar"]'); await clic('[data-k-origen="u2"]'); await clic('[data-k-falla="u2"]');
  if (!/rojo/.test(clase('tiempo')) || !E().caidos.includes('u2_caido') || E().pulsos) errs.push('un U.2 muerto: ' + clase('tiempo') + ' ' + JSON.stringify(E()));
  await clic('[data-k-origen="red"]');
  if (/rojo/.test(clase('tiempo')) || !E().caidos.includes('u2_caido')) errs.push('un U.2 muerto, por la red');
  await clic('[data-k-falla="bf3"]');
  if (!/3.53 s/.test(val('tiempo')) || !E().caidos.includes('bf3_caida')) errs.push('una BlueField-3 caída: ' + val('tiempo'));
  await clic('[data-k-viaje="juntar"]'); await clic('[data-k-falla="gpu"]');
  if (!/rojo/.test(clase('tiempo')) || !E().caidos.includes('gpu_caida') || !/fallen off the bus/.test(q('[data-k-pantalla]').textContent)) errs.push('la GPU 3 fuera del bus: ' + q('[data-k-pantalla]').textContent);
  await clic('[data-k-falla="ninguna"]');
  const metas = C.metas;
  for (const k of ['ram', 'gds', 'u2_muerto', 'bf3', 'pcie', 'xid79', 'cpu1', 'adam']) if (!metas.includes(k)) errs.push('meta ' + k);
  if (!/8 de 8/.test(q('[data-k-metas-n]').textContent)) errs.push('el contador de metas: ' + q('[data-k-metas-n]').textContent);
  // la apuesta
  q('[data-k-apuesta-o="2"]').click(); await wait(50);
  if (q('[data-k-apuesta-r]').hidden) errs.push('la apuesta no se abre');
  if (document.documentElement.scrollWidth > innerWidth) errs.push('se sale de ancho: ' + document.documentElement.scrollWidth);
  window.scrollTo(0, 0); await wait(400);
  const m1 = T.muestra();
  if (m1.pintados < 0.03) errs.push('casi no pinta: ' + m1.pintados);
  // a «Recorrerlo»: la escena se apaga
  await clic('[data-modo="recorrer"]'); await wait(300);
  if (E().visibles.length || E().pulsos) errs.push('al recorrer, sigue iluminado: ' + JSON.stringify(E()));
  await clic('[data-modo="correr"]'); await wait(300);
  if (!E().visibles.length) errs.push('al volver a «Hazlo trabajar», no se ilumina');
  return JSON.stringify({ ok: errs.length === 0, errs, metas: metas.length, llamadas: m.llamadas, triangulos: m.triangulos });
})()`;
// «Visión en tiempo real», «Hazla trabajar»: arranca en ese modo con 8 cámaras en la Orin Nano (decodificar al 100 %,
// 262 ms); cada escenario falla en lo suyo, en las lecturas y en la escena (la subida, la Jetson o las tarjetas, los
// discos, los cuadros rojos); la parte B (el PoE con las luces rojas, el NVR, las teselas, la fila rayada, 128 cámaras
// en dos 4U); las 10 metas; con WebGL, «Ármala» con el switch chico y arreglado; sin pasar de 250 llamadas de dibujo ni
// salirse de ancho
const VISION_JS = `(async () => {
  const wait = (ms) => new Promise((r) => setTimeout(r, ms));
  const errs = [];
  for (let i = 0; i < 60 && !window.__vision; i++) await wait(100);
  const P = window.__vision;
  if (!P) return JSON.stringify({ ok: false, error: 'sin panel' });
  const q = (s) => document.querySelector(s);
  const val = (k) => (q('[data-v-lect="' + k + '"] [data-valor]') || {}).textContent || '';
  const clase = (k) => (q('[data-v-lect="' + k + '"]') || {}).className || '';
  const con3d = __TRES__;
  let T = null, m0 = null;
  if (con3d) {
    for (let i = 0; i < 60 && !window.__torre3d && !window.__torre3dError; i++) await wait(100);
    T = window.__torre3d;
    if (!T) return JSON.stringify({ ok: false, error: window.__torre3dError || 'sin escena' });
    await wait(500);
    m0 = T.muestra();
    if (m0.pintados < 0.03) errs.push('casi no pinta: ' + m0.pintados);
    if (m0.llamadas > 250) errs.push('llamadas de dibujo: ' + m0.llamadas);
  }
  const clic = async (s) => { const b = q(s); if (!b) { errs.push('falta ' + s); return; } if (b.disabled) { errs.push('deshabilitado ' + s); return; } b.click(); await wait(150); };
  if (q('[data-modo="correr"]') && q('[data-modo="correr"]').getAttribute('aria-pressed') !== 'true') errs.push('no arranca en «Hazla trabajar»');
  await clic('[data-v-escenario="inicial"]');
  if (val('decodificar') !== '100 %' || val('latencia') !== '262 ms' || !/is-bien/.test(q('[data-v-frase]').className)) errs.push('el inicial: ' + val('decodificar') + ' · ' + val('latencia') + ' · ' + q('[data-v-frase]').textContent);
  const E = () => (T ? T.estadoVision() : null);
  if (con3d && (E().camaras !== 8 || E().tarjetas !== 0 || !E().jetson || E().rojas)) errs.push('la escena del inicial: ' + JSON.stringify(E()));
  const ROJO = 0xff3b30;
  // las seis fallas
  await clic('[data-v-escenario="decodificador"]');
  if (!/rojo/.test(clase('decodificar')) || /rojo/.test(clase('inferir')) || !/is-mal/.test(q('[data-v-frase]').className)) errs.push('el decodificador: ' + clase('decodificar') + ' · ' + val('inferir'));
  if (con3d) { await wait(300); if (E().camaras !== 16 || !E().rojas) errs.push('la escena del decodificador: ' + JSON.stringify(E())); }
  await clic('[data-v-escenario="lote"]');
  if (!/rojo/.test(clase('latencia')) || !/858 ms/.test(val('latencia')) || /rojo/.test(clase('inferir'))) errs.push('el lote: ' + val('latencia'));
  if (con3d && (E().tarjetas !== 1 || E().jetson !== null || E().subida === null)) errs.push('la escena del lote (L4): ' + JSON.stringify(E()));
  await clic('[data-v-escenario="cuatro_k"]');
  if (!/rojo/.test(clase('decodificar')) || !/rojo/.test(clase('disco')) || /rojo/.test(clase('inferir'))) errs.push('4K: ' + val('decodificar') + ' · ' + val('inferir') + ' · ' + val('disco'));
  await clic('[data-v-escenario="red"]');
  if (!/is-mal/.test(q('[data-v-frase]').className) || !q('[data-v-etapa="red"].is-caido')) errs.push('la red: ' + q('[data-v-frase]').textContent);
  if (con3d && E().subida !== ROJO) errs.push('la escena de la red: ' + JSON.stringify(E()));
  await clic('[data-v-escenario="disco"]');
  if (!/rojo/.test(clase('disco')) || !/^23 /.test(val('disco'))) errs.push('el disco: ' + val('disco'));
  if (con3d && E().discos !== ROJO) errs.push('la escena del disco: ' + JSON.stringify(E()));
  await clic('[data-v-escenario="fps30"]');
  if (!/rojo/.test(clase('inferir')) || /rojo/.test(clase('decodificar'))) errs.push('a 30 cuadros/s: ' + val('inferir'));
  // la parte B
  await clic('[data-v-escenario="poe"]');
  if (!/rojo/.test(clase('poe')) || val('poe') !== '9 / 16' || !/is-mal/.test(q('[data-v-frase]').className) || !q('[data-v-etapa="poe"].is-caido')) errs.push('el PoE: ' + val('poe') + ' · ' + q('[data-v-frase]').textContent);
  if (con3d) { await wait(200); if (E().luces_rojas !== 7 || E().camaras !== 16) errs.push('la escena del PoE: ' + JSON.stringify(E())); }
  await clic('[data-v-switch="grande"]');                                   // el presupuesto: arreglado sin quitar cámaras
  await clic('[data-v-escenario="nvr"]');
  if (!q('[data-v-etapa="nvr"].is-caido') || !/is-mal/.test(q('[data-v-frase]').className)) errs.push('el NVR: ' + q('[data-v-frase]').textContent);
  if (con3d && (!E().nvr || E().discos !== ROJO)) errs.push('la escena del NVR: ' + JSON.stringify(E()));
  await clic('[data-v-resolucion="1080p"]');                                // grabar en el borde
  if (q('[data-v-etapa="nvr"].is-caido')) errs.push('el NVR en 1080p sigue lleno');
  await clic('[data-v-escenario="teselas"]');
  if (!/rojo/.test(clase('inferir')) || /rojo/.test(clase('decodificar')) || !/9/.test(q('[data-v-nota]').textContent)) errs.push('las teselas: ' + val('inferir') + ' · ' + q('[data-v-nota]').textContent);
  await clic('[data-v-escenario="fila"]');
  const fila = q('.vision__lat-s--fila[style]');
  if (!/is-bien/.test(q('[data-v-frase]').className) || !fila || !(parseFloat(fila.style.width) > 5) || !/M\\/D\\/1/.test(q('[data-v-nota]').textContent)) errs.push('la fila: ' + (fila && fila.style.width) + ' · ' + q('[data-v-nota]').textContent);
  await clic('[data-v-reid="si"]');
  if (!/re-ID/.test(q('[data-v-nota]').textContent)) errs.push('el re-ID no dice que no tiene medición');
  await clic('[data-v-reid="no"]');
  // más de un 4U: 128 cámaras con teselas en 6 L4
  await clic('[data-v-escenario="inicial"]'); await clic('[data-v-equipo="l4"]'); await clic('[data-v-teselas="si"]'); await clic('[data-v-gpus="6"]');
  { const r = q('[data-v-camaras]'); r.value = '128'; r.dispatchEvent(new Event('input', { bubbles: true })); await wait(200); }
  if (!/rojo/.test(clase('inferir')) && !/is-bien|is-mal/.test(q('[data-v-frase]').className)) errs.push('128 cámaras: ' + q('[data-v-frase]').textContent);
  if (/rojo/.test(clase('inferir')) || !/4U/.test(q('[data-v-nota]').textContent)) errs.push('128 cámaras en 6 L4: ' + val('inferir') + ' · ' + q('[data-v-nota]').textContent);
  if (con3d) {
    window.scrollTo(0, 0); await wait(500);
    const m128 = T.muestra();
    if (E().camaras !== 128 || E().filas !== 4 || E().switches !== 8 || E().tarjetas !== 6 || !E().segundo) errs.push('la escena de 128 cámaras: ' + JSON.stringify(E()));
    if (m128.llamadas > 250) errs.push('llamadas de dibujo con 128 cámaras: ' + m128.llamadas);
  }
  await clic('[data-v-teselas="no"]'); await clic('[data-v-gpus="1"]');
  // las metas: con los escenarios y unos cambios
  await clic('[data-v-fps="5"]');                                             // bastaban 5
  await clic('[data-v-escenario="lote"]'); await clic('[data-v-lote="1"]');  // el lote
  await clic('[data-v-escenario="disco"]'); await clic('[data-v-codec="h265"]'); await clic('[data-v-fps_cam="15"]');   // un mes de video, sin agregar discos
  await clic('[data-v-escenario="inicial"]'); await clic('[data-v-equipo="t4"]');
  const r = q('[data-v-camaras]'); r.value = '40'; r.dispatchEvent(new Event('input', { bubbles: true })); await wait(150);   // cuarenta
  if (P.est.camaras !== 40 || !/is-bien/.test(q('[data-v-frase]').className)) errs.push('40 en la T4: ' + q('[data-v-frase]').textContent);
  if (q('[data-v-solo-gpus]').hidden) errs.push('la T4 no muestra cuántas tarjetas');
  await clic('[data-v-equipo="nano"]');
  if (!q('[data-v-solo-gpus]').hidden) errs.push('la Jetson muestra cuántas tarjetas');
  r.value = '9'; r.dispatchEvent(new Event('input', { bubbles: true })); await wait(100);
  await clic('[data-v-mas="-1"]');                                           // el borde, al límite: 8 caben, 9 no
  const metas = P.metas;
  for (const k of ['caben_borde', 'decodificador', 'cuarenta', 'lote', 'cuatro_k', 'fps', 'grabar', 'presupuesto', 'nvr_graba', 'dos_servidores']) if (!metas.includes(k)) errs.push('meta ' + k);
  if (!/10 de 10|10 of 10/.test(q('[data-v-metas-n]').textContent)) errs.push('el contador de metas: ' + q('[data-v-metas-n]').textContent);
  q('[data-v-apuesta-o="1"]').click(); await wait(50);
  if (q('[data-v-apuesta-r]').hidden) errs.push('la apuesta no se abre');
  if (document.documentElement.scrollWidth > innerWidth) errs.push('se sale de ancho: ' + document.documentElement.scrollWidth);
  if (con3d) {
    window.scrollTo(0, 0); await wait(400);
    const m1 = T.muestra();
    if (m1.llamadas > 250) errs.push('llamadas de dibujo con los cuadros: ' + m1.llamadas);
    if (q('[data-modo="recorrer"]')) { await clic('[data-modo="recorrer"]'); await wait(300); if (E().placas || E().jetson !== null) errs.push('al recorrer, siguen los cuadros: ' + JSON.stringify(E())); await clic('[data-modo="correr"]'); }
  }
  // «Ármala»: el switch chico deja 7 cámaras apagadas; «Arréglalo» pone el grande y queda todo bien
  let fases = null, mA = null;
  if (con3d) {
    const A = window.__armado;
    if (!A || !q('[data-modo="armar"]')) errs.push('sin «Ármala»');
    else {
      A.ponerModo('armar'); await wait(600); A.accion('reiniciar'); A.accion('hacer'); A.accion('opcion:chico'); A.accion('todo'); A.accion('encender');
      for (let i = 0; i < 200 && !(A.resultado && A.resultado.fin); i++) await wait(100);
      let r = window.__armadoUltimo;
      if (r.avisos.join() !== 'poe_presupuesto' || r.cifras.prenden !== 9 || !/presupuesto|budget/i.test(q('[data-armar]').textContent)) errs.push('Ármala con el switch chico: ' + JSON.stringify({ avisos: r.avisos, alto: r.alto }));
      window.scrollTo(0, 0); await wait(500);
      if (T.estadoVision().luces_rojas !== 7) errs.push('Ármala: las 7 cámaras sin corriente no se ven: ' + JSON.stringify(T.estadoVision()));
      A.accion('arreglar:poe_presupuesto'); await wait(100);                 // «Arréglalo» pone el switch grande
      if (A.est.hecho.switch !== 'grande') errs.push('«Arréglalo» no pone el switch grande: ' + A.est.hecho.switch);
      A.accion('encender');
      for (let i = 0; i < 200 && !(A.resultado && A.resultado.fin); i++) await wait(100);
      r = window.__armadoUltimo; fases = r.fases.join(' ');
      if (r.alto.length || r.avisos.length || !q('.armar__bien') || !/deepstream-app/.test(q('.armar__pantalla').textContent)) errs.push('Ármala arreglada: ' + JSON.stringify({ alto: r.alto, avisos: r.avisos, fases }));
      window.scrollTo(0, 0); await wait(400);
      mA = T.muestra();
      if (mA.llamadas > 250) errs.push('llamadas de dibujo en Ármala: ' + mA.llamadas);
      if (T.estadoVision().luces_rojas !== 0) errs.push('Ármala arreglada: siguen cámaras sin corriente');
      A.accion('reiniciar'); A.ponerModo('correr'); await wait(300);
      if (E().camaras !== P.est.camaras || E().jetson === null) errs.push('al volver de Ármala, la escena no es la del panel: ' + JSON.stringify(E()) + ' · ' + P.est.camaras);
    }
  }
  if (document.documentElement.scrollWidth > innerWidth) errs.push('se sale de ancho (al final): ' + document.documentElement.scrollWidth);
  return JSON.stringify({ ok: errs.length === 0, errs, metas: metas.length, fases, llamadas: m0 && m0.llamadas, armala: mA && mA.llamadas, triangulos: m0 && m0.triangulos });
})()`;
// la precarga desde la calculadora: lo continuo se redondea a las opciones y la página lo dice
const VISION_PRECARGA_JS = `(async () => {
  const wait = (ms) => new Promise((r) => setTimeout(r, ms));
  for (let i = 0; i < 60 && !window.__vision; i++) await wait(100);
  const P = window.__vision;
  if (!P) return JSON.stringify({ ok: false, error: 'sin panel' });
  const p = document.querySelector('[data-precarga]'), e = P.est;
  const ok = !p.hidden && /12.4/.test(p.textContent) && /\\b12\\b/.test(p.textContent) && e.camaras === 12 && e.fps === 5 && e.equipo === 't4' && e.gpus === 2 && e.red === 1000 && e.tracker === 'si' && e.teselas === 'si' && e.reid === 'si' && !document.querySelector('[data-v-solo-gpus]').hidden && document.querySelector('[data-v-gpus="2"]').getAttribute('aria-pressed') === 'true';
  return JSON.stringify({ ok, texto: p.textContent, est: e });
})()`;
// «El modelo gigante» (simulador 16, parte A): el panel con los escenarios (las fallas de la caja y de los expertos), las
// columnas en HTML y, con WebGL, en la escena (sin pasar de 250 llamadas de dibujo), la rejilla de expertos y las metas
const GIGANTE_JS = `(async () => {
  const wait = (ms) => new Promise((r) => setTimeout(r, ms));
  const errs = [];
  for (let i = 0; i < 80 && !window.__gigante; i++) await wait(100);
  const P = window.__gigante;
  if (!P) return JSON.stringify({ ok: false, error: 'sin panel' });
  const q = (s) => document.querySelector(s);
  const val = (k) => (q('[data-g-lect="' + k + '"] [data-valor]') || {}).textContent || '';
  const con3d = __TRES__;
  let T = null, m0 = null;
  if (con3d) {
    for (let i = 0; i < 60 && !window.__torre3d && !window.__torre3dError; i++) await wait(100);
    T = window.__torre3d;
    if (!T) return JSON.stringify({ ok: false, error: window.__torre3dError || 'sin escena' });
    window.scrollTo(0, 0); await wait(600);
    m0 = T.muestra();
    if (m0.pintados < 0.03) errs.push('casi no pinta: ' + m0.pintados);
    if (m0.llamadas > 250) errs.push('llamadas de dibujo: ' + m0.llamadas);
    const e = T.estadoGigante();
    if (!e.visible || e.gpus !== 8 || e.rebasa !== 0) errs.push('las columnas de la escena en el inicial: ' + JSON.stringify(e));
  }
  const clic = async (s) => { const b = q(s); if (!b) { errs.push('falta ' + s); return; } if (b.disabled) { errs.push('deshabilitado ' + s); return; } b.click(); await wait(150); };
  // el inicial: Ergo cabe en el B200, repartido en 8, y la tabla dice lo mismo que el panel
  await clic('[data-g-escenario="inicial"]');
  let r = P.ultimo;
  if (!r.ok || r.n !== 8 || r.caben < 100 || !/GB/.test(val('pesos')) || !q('[data-g-frase]').classList.contains('is-bien')) errs.push('el inicial: ' + JSON.stringify({ ok: r.ok, n: r.n, caben: r.caben }));
  if (document.querySelectorAll('[data-g-cols] .gg-col').length !== 8) errs.push('no hay 8 columnas');
  // un millón de tokens: el KV crece y hay fila
  await clic('[data-g-escenario="millon"]');
  r = P.ultimo;
  if (!r.fallas.some((f) => f.id === 'esperan') || r.esperan < 1 || r.caben >= r.b) errs.push('el millón: ' + JSON.stringify({ caben: r.caben, esperan: r.esperan }));
  // en BF16 no caben los pesos: las ocho columnas rebasan, y en la escena también
  await clic('[data-g-escenario="no_cabe"]');
  r = P.ultimo;
  if (r.fallas[0].id !== 'pesos' || r.caben !== 0 || document.querySelectorAll('.gg-col.is-rebasa').length !== 8 || !q('[data-g-frase]').classList.contains('is-mal')) errs.push('BF16: ' + JSON.stringify(r.fallas));
  if (con3d) { await wait(200); const e = T.estadoGigante(); if (e.rebasa !== 8) errs.push('BF16 en la escena: ' + JSON.stringify(e)); }
  // Kimi K3: la receta pide 16 en el B200; en el B300 cabe
  await clic('[data-g-escenario="receta"]');
  r = P.ultimo;
  if (!r.fallas.some((f) => f.id === 'receta' && f.minimo === 16)) errs.push('la receta de Kimi K3: ' + JSON.stringify(r.fallas));
  await clic('[data-g-escenario="b300"]');
  r = P.ultimo;
  if (!r.ok || r.equipo.id !== 'dgx_b300' || !r.banda) errs.push('Kimi K3 en el B300: ' + JSON.stringify(r.fallas));
  // los expertos: DeepSeek con 64 a la vez despierta casi toda la capa; la rejilla tiene sus 256 y se prenden
  await clic('[data-g-escenario="expertos"]');
  r = P.ultimo;
  const rej = document.querySelectorAll('[data-g-rejilla] i'), on = document.querySelectorAll('[data-g-rejilla] i.is-on');
  if (q('[data-g-exp]').hidden || rej.length !== 256 || on.length < 150 || !(r.moe.frac > 0.8) || !(r.moe.leido_gb > 10 * r.moe.leido1_gb)) errs.push('los expertos: ' + JSON.stringify({ rej: rej.length, on: on.length, frac: r.moe && r.moe.frac }));
  // el denso: dos copias de cuatro GPUs, sin rejilla
  await clic('[data-g-escenario="denso"]');
  r = P.ultimo;
  if (r.moe || r.copias !== 2 || r.n !== 4 || !q('[data-g-rejilla]').hidden) errs.push('el denso: ' + JSON.stringify({ n: r.n, copias: r.copias }));
  if (con3d) { window.scrollTo(0, 0); await wait(400); const m = T.muestra(); if (m.llamadas > 250) errs.push('llamadas de dibujo con las columnas: ' + m.llamadas); }
  // los controles: el contexto y las conversaciones se mueven por pasos
  await clic('[data-g-parada="caja"]');
  const rb = q('[data-g-b]'); rb.value = String(rb.max); rb.dispatchEvent(new Event('input')); await wait(150);
  if (P.est.b !== 1024 || q('[data-g-out="b"]').textContent !== '1,024') errs.push('el control de conversaciones: ' + P.est.b);
  await clic('[data-g-mas="-1"]');
  if (P.est.b !== 512) errs.push('el botón de menos: ' + P.est.b);
  // las metas: los escenarios cumplen la fila, Kimi K3 y los expertos
  const metas = P.metas;
  for (const k of ['espera', 'kimi']) if (!metas.includes(k)) errs.push('meta sin cumplir: ' + k);
  await clic('[data-g-apuesta-o="2"]');
  if (q('[data-g-apuesta-r]').hidden) errs.push('la apuesta no se explica');
  if (document.documentElement.scrollWidth > innerWidth) errs.push('se sale de ancho: ' + document.documentElement.scrollWidth);
  return JSON.stringify({ ok: errs.length === 0, errs, metas: P.metas.length, llamadas: m0 && m0.llamadas, triangulos: m0 && m0.triangulos });
})()`;
// la precarga desde «Corre tu modelo»: Kimi K3 con 131,072 tokens y 12 a la vez en el DGX B300; el panel da lo mismo
// que la calculadora (__CABEN__ conversaciones y __VEL__ tokens/s, de motor/dimensionar.mjs en node) y lleva de vuelta
const GIGANTE_PRECARGA_JS = `(async () => {
  const wait = (ms) => new Promise((r) => setTimeout(r, ms));
  for (let i = 0; i < 80 && !window.__gigante; i++) await wait(100);
  const P = window.__gigante;
  if (!P) return JSON.stringify({ ok: false, error: 'sin panel' });
  const p = document.querySelector('[data-precarga]'), e = P.est, r = P.ultimo, v = document.querySelector('[data-precarga-volver]');
  const ok = !p.hidden && /Kimi K3/.test(p.textContent) && /131,072/.test(p.textContent) && e.modelo === 'kimi_k3' && e.equipo === 'dgx_b300' && e.contexto === 131072 && e.b === 12
    && r.caben === __CABEN__ && Math.abs(r.banda.esperado - __VEL__) < 1e-6 && v && v.getAttribute('href').endsWith('/calculadora/tu-modelo/?modelo=kimi_k3&contexto=131072&a_la_vez=12');
  return JSON.stringify({ ok, texto: p.textContent.slice(0, 160), est: e, caben: r.caben, vel: r.banda && r.banda.esperado });
})()`;
// «El modelo gigante», parte B: «Dos cajas» (16 columnas en dos cajas, la fibra encendida en la escena), «Se cae una» (la
// GPU 3 en rojo, su copia vacía; con N+1 sigue otra), «El rack» (72 columnas en 18 bandejas, la escena con el NVLink sin
// columnas) y la luz del DGX B300 (15 kW, no la del B200); sin pasar de 250 llamadas de dibujo ni salirse de ancho
const GIGANTE_B_JS = `(async () => {
  const wait = (ms) => new Promise((r) => setTimeout(r, ms));
  const errs = [];
  for (let i = 0; i < 80 && !window.__gigante; i++) await wait(100);
  const P = window.__gigante;
  if (!P) return JSON.stringify({ ok: false, error: 'sin panel' });
  const q = (s) => document.querySelector(s), visibles = (s) => [...document.querySelectorAll(s)].filter((e) => e.getClientRects().length > 0);
  const con3d = __TRES__;
  let T = null;
  if (con3d) { for (let i = 0; i < 60 && !window.__torre3d && !window.__torre3dError; i++) await wait(100); T = window.__torre3d; if (!T) return JSON.stringify({ ok: false, error: window.__torre3dError || 'sin escena' }); }
  const clic = async (s) => { const b = q(s); if (!b) { errs.push('falta ' + s); return; } if (b.disabled) { errs.push('deshabilitado ' + s); return; } b.click(); await wait(200); };
  // la luz del B300: la tarjeta y la nota bajo la tabla dicen 15 kW, no los 14,300 W del B200
  await clic('[data-g-escenario="b300"]');
  if (!/15 kW/.test(q('.energia-hud p').textContent) || /14,300/.test(q('.energia-hud p').textContent) || q('[data-g-energia]').hidden) errs.push('la luz del B300: ' + q('.energia-hud p').textContent.slice(0, 80));
  // «Dos cajas»: Kimi K3 en dos DGX B200 por capas
  await clic('[data-g-parada="dos"]'); await clic('[data-g-escenario="dos_kimi"]');
  let r = P.ultimo;
  if (r.n !== 16 || r.caben < 1 || !r.cable || r.cable.veces !== 1 || document.querySelectorAll('[data-g-cols] .gg-col').length !== 16 || document.querySelectorAll('.gg-caja').length !== 2 || !q('.gg-fibra')) errs.push('dos cajas: ' + JSON.stringify({ n: r.n, caben: r.caben }));
  if (!visibles('[data-g-lect="cable"]').length || visibles('[data-g-lect="kv"]').length || !/--pipeline-parallel-size 2/.test(q('[data-g-pantalla]').textContent) || !/28.6 kW/.test(q('.energia-hud p').textContent)) errs.push('dos cajas: lecturas, consola o luz');
  if (visibles('[data-g-escenario]').some((b) => !/^dos_/.test(b.dataset.gEscenario))) errs.push('escenarios de otra parada a la vista');
  if (con3d) { await wait(300); const e = T.estadoGigante(); if (!e.visible || !e.caminos.includes('red_osfp_0') || e.gpus !== 8) errs.push('dos cajas en la escena: ' + JSON.stringify(e)); }
  await clic('[data-g-servidores="8"]');
  if (P.ultimo.cable.veces !== 7 || document.querySelectorAll('[data-g-cols] .gg-col').length !== 64) errs.push('ocho cajas: ' + P.ultimo.cable.veces);
  await clic('[data-g-escenario="dos_ep"]');
  if (P.ultimo.reparto !== 'ep' || !/--enable-expert-parallel/.test(q('[data-g-pantalla]').textContent)) errs.push('por expertos');
  // «Se cae una»: con una caja, nadie contesta; con N+1 sigue otra copia (y la meta)
  await clic('[data-g-parada="cae"]'); await clic('[data-g-escenario="cae_una"]');
  r = P.ultimo;
  if (r.caida.sigue || r.caida.cortadas !== 16 || document.querySelectorAll('.gg-col.is-caida').length !== 8 || document.querySelectorAll('.gg-col.is-cae').length !== 1 || !/Xid 79/.test(q('[data-g-pantalla]').textContent) || !q('[data-g-frase]').classList.contains('is-mal')) errs.push('se cae una: ' + JSON.stringify(r.caida));
  if (con3d) { await wait(300); const c = T.estadoCaminos(); if (!c.caidos.includes('gpu_caida')) errs.push('la GPU caída en la escena: ' + JSON.stringify(c)); }
  await clic('[data-g-escenario="cae_n1"]');
  r = P.ultimo;
  if (!r.caida.sigue || r.caida.quedan !== 1 || document.querySelectorAll('[data-g-cols] .gg-col').length !== 16 || !P.metas.includes('n1')) errs.push('N+1: ' + JSON.stringify(r.caida));
  if (visibles('[data-g-reparto]').length) errs.push('el reparto a la vista con N+1');
  await clic('[data-g-montaje="dos"]');
  if (!visibles('[data-g-reparto]').length || P.ultimo.caida.cortadas !== 16) errs.push('una copia en dos cajas');
  // «El rack»: 72 columnas en 18 bandejas; la escena sin columnas, con el NVLink; 142 kW en el GB300
  await clic('[data-g-parada="rack"]'); await clic('[data-g-escenario="rack_millon"]');
  r = P.ultimo;
  if (r.gpus.length !== 72 || document.querySelectorAll('[data-g-cols] .gg-col').length !== 72 || document.querySelectorAll('.gg-caja--bandeja').length !== 18 || r.kw !== 142 || !/142 kW/.test(q('[data-g-lect="luz"]').textContent) || !/1,800 GB\\/s/.test(q('[data-g-lect="nvlink"]').textContent)) errs.push('el rack: ' + JSON.stringify({ g: r.gpus.length, kw: r.kw }));
  if (con3d) { await wait(300); const e = T.estadoGigante(); if (e.visible || !e.caminos.includes('nvlink')) errs.push('el rack en la escena: ' + JSON.stringify(e)); window.scrollTo(0, 0); await wait(400); const m = T.muestra(); if (m.llamadas > 250) errs.push('llamadas de dibujo: ' + m.llamadas); }
  await clic('[data-g-rack="gb200_nvl72"]');
  if (P.ultimo.kw !== 120) errs.push('el GB200: ' + P.ultimo.kw);
  // de vuelta a «Una caja»: la luz del B200 otra vez
  await clic('[data-g-parada="caja"]'); await clic('[data-g-escenario="inicial"]');
  if (!q('[data-g-energia]').hidden || P.ultimo.gpus.length !== 8) errs.push('de vuelta a una caja');
  if (document.documentElement.scrollWidth > innerWidth) errs.push('se sale de ancho: ' + document.documentElement.scrollWidth);
  return JSON.stringify({ ok: errs.length === 0, errs, metas: P.metas });
})()`;
// la precarga de la parte B: un resultado de varios servidores abre «Dos cajas» (con su reparto) y uno de rack, «El rack»,
// con los números de la calculadora (por copia)
const GIGANTE_PRECARGA_B_JS = `(async () => {
  const wait = (ms) => new Promise((r) => setTimeout(r, ms));
  for (let i = 0; i < 80 && !window.__gigante; i++) await wait(100);
  const P = window.__gigante;
  if (!P) return JSON.stringify({ ok: false, error: 'sin panel' });
  const p = document.querySelector('[data-precarga]'), e = P.est, r = P.ultimo, X = __ESPERA__;
  const ok = !p.hidden && e.parada === X.parada && (X.servidores ? e.servidores === X.servidores && e.reparto === X.reparto : e.rack === X.rack) && r.bmem === X.caben && Math.abs(r.banda.esperado - X.vel) < 1e-6 && !/parte B|part B/i.test(p.textContent);
  return JSON.stringify({ ok, texto: p.textContent.slice(0, 200), parada: e.parada, bmem: r.bmem, vel: r.banda && r.banda.esperado });
})()`;
// «Ármalo» del DGX: empieza con las bandejas en la mesa; tocar lo que brilla pone la repisa; con 4 fuentes, un DIMM flojo,
// una GPU sin asentar, un ventilador fuera y sin el BMC enciende con sus avisos y sus marcas; «Arréglalo» hasta que queda
// bien (nvidia-smi con las 8 y NV18); sin pasar de 250 llamadas de dibujo ni salirse de ancho
const ARMAR_DGX_JS = `(async () => {
  const wait = (ms) => new Promise((r) => setTimeout(r, ms));
  const errs = [];
  for (let i = 0; i < 200 && !(window.__torre3d && window.__armado) && !window.__torre3dError; i++) await wait(100);
  const T = window.__torre3d, A = window.__armado;
  if (!T || !A) return JSON.stringify({ ok: false, error: window.__torre3dError || 'sin escena' });
  const q = (s) => document.querySelector(s), btn = (a) => q('[data-armar-accion="' + a + '"]');
  const actual = () => { const li = q('[data-paso].is-actual'); return li && li.dataset.paso; };
  q('[data-modo="armar"]').click(); await wait(1200);
  if (q('[data-armar]').hidden || !/1/.test(q('.armar__n').textContent)) errs.push('no entra a Ármalo');
  let e = T.estadoArmado();
  if (e.visibles.chasis || e.visibles.fuentes || !e.mesa) errs.push('al empezar: ' + JSON.stringify({ mesa: e.mesa, chasis: e.visibles.chasis }));
  window.scrollTo(0, 0); await wait(800);
  const c = q('canvas.escena3d'), r = c.getBoundingClientRect(), p = T.enPantallaGolpe();
  if (p && p.dentro) {
    const o = { bubbles: true, clientX: r.left + p.x, clientY: r.top + p.y, pointerType: 'touch', pointerId: 7, isPrimary: true, button: 0 };
    c.dispatchEvent(new PointerEvent('pointerdown', o)); c.dispatchEvent(new PointerEvent('pointerup', o)); await wait(400);
    if (A.est.hecho.repisa !== 'ok') errs.push('tocar la repisa no la pone');
  } else errs.push('la repisa que brilla no se ve');
  const elige = { fuentes: 'opcion:4', ventiladores: 'opcion:19', dimms: 'medio', gpus: 'medio', red_bmc: 'saltar' };
  for (let i = 0; i < 50 && actual(); i++) { const id = actual(); const b = btn(elige[id] || 'hacer') || q('[data-armar-accion^="opcion:"]'); b.click(); await wait(60); }
  window.scrollTo(0, 0); await wait(1500);
  e = T.estadoArmado();
  if (e.mesa || e.fuentes !== 4 || e.modulo33 || !(e.gpu3 > 1)) errs.push('armado con fallas: ' + JSON.stringify({ mesa: e.mesa, fuentes: e.fuentes, m33: e.modulo33, gpu3: e.gpu3 }));
  btn('encender').click(); await wait(14000);
  const r1 = window.__armadoUltimo;
  e = T.estadoArmado();
  if (r1.avisos.join() !== 'gpu_medio,psu_cuatro,dimm_flojo,ventilador,sin_bmc,prueba_apaga' || !e.marcas || !/Xid 79/.test(q('[data-armar]').textContent) || !/fallen off the bus/.test(q('.armar__pantalla').textContent)) errs.push('encendido con fallas: ' + JSON.stringify({ avisos: r1.avisos, marcas: e.marcas }));
  let vueltas = 0;
  while (!q('.armar__bien') && vueltas < 7) {
    for (let k = 0; k < 8 && q('[data-armar-accion^="arreglar:"]'); k++) { q('[data-armar-accion^="arreglar:"]').click(); await wait(150); }
    btn('encender').click(); await wait(14000); vueltas++;
  }
  e = T.estadoArmado();
  const m = T.muestra();
  if (!q('.armar__bien') || !/NV18/.test(q('.armar__pantalla').textContent) || (q('.armar__pantalla').textContent.match(/NVIDIA B200/g) || []).length !== 8 || e.giran < 19 || !e.luz || e.psuLuz !== 3) errs.push('arreglado: ' + JSON.stringify({ vueltas, avisos: window.__armadoUltimo.avisos, giran: e.giran, luz: e.luz, psuLuz: e.psuLuz }));
  if (m.llamadas > 250) errs.push('llamadas de dibujo: ' + m.llamadas);
  if (document.documentElement.scrollWidth > innerWidth) errs.push('se sale de ancho: ' + document.documentElement.scrollWidth);
  q('[data-modo="recorrer"]').click(); window.scrollTo(0, 0); await wait(1800);
  e = T.estadoArmado();
  if (T.armando || !e.visibles.gpus || e.mesa || !e.modulo33 || e.fuentes !== 6 || e.luz) errs.push('al volver a recorrer');
  return JSON.stringify({ ok: errs.length === 0, errs, vueltas, llamadas: m.llamadas, triangulos: m.triangulos });
})()`;
const JETSON_JS = `(async () => {
  const wait = (ms) => new Promise((r) => setTimeout(r, ms));
  const errs = [];
  for (let i = 0; i < 60 && !window.__correr; i++) await wait(100);
  const C = window.__correr;
  if (!C) return JSON.stringify({ ok: false, error: 'sin «Córrele un modelo»' });
  const q = (s) => document.querySelector(s);
  const con3d = __TRES__;
  let m0 = null;
  if (con3d) {
    for (let i = 0; i < 60 && !window.__torre3d && !window.__torre3dError; i++) await wait(100);
    const T = window.__torre3d;
    if (!T) return JSON.stringify({ ok: false, error: window.__torre3dError || 'sin escena' });
    m0 = T.muestra();
    if (m0.pintados < 0.03) errs.push('casi no pinta: ' + m0.pintados);
    if (m0.cables.length !== 6) errs.push('cables: ' + m0.cables.length);          // los 5 y el cargador USB-C de la falla
    if (m0.llamadas > 250) errs.push('llamadas de dibujo: ' + m0.llamadas);
    // recorrerla: vistas y la ficha de una pieza
    q('[data-modo="recorrer"]').click(); await wait(300);
    if (q('[data-lista]').offsetParent === null) errs.push('al recorrer no se ve la lista');
    for (const v of ['jetson', 'puertos', 'modulo', 'abajo', 'mesa']) { q('[data-vista="' + v + '"]').click(); await wait(850); if (T.vistaActual !== v) errs.push('vista ' + v); }
    q('[data-elegir="pieza:nvme"]').click(); await wait(900);
    if (!/NVMe/.test(q('[data-ficha]').textContent)) errs.push('ficha del NVMe');
    q('[data-ficha] [data-soltar]').click(); await wait(200);
    const rg = q('[data-control="despiece"]'); rg.value = '1'; rg.dispatchEvent(new Event('input', { bubbles: true })); await wait(1200);
    if (T.muestra().pintados < 0.03) errs.push('despiezada no pinta');
    rg.value = '0'; rg.dispatchEvent(new Event('input', { bubbles: true }));
    q('[data-modo="correr"]').click(); await wait(300);
  }
  if (q('[data-correr]').offsetParent === null) errs.push('no se ve el panel');
  const clic = async (s) => { const b = q(s); if (!b) { errs.push('falta ' + s); return; } b.click(); await wait(120); };
  // el 3B en INT4 en la Orin Nano Super, desde el NVMe: cabe y escribe a la velocidad medida
  await clic('[data-c-jetson="nano"]'); await clic('[data-c-modelo="l3b"]'); await clic('[data-c-formato="int4"]'); await clic('[data-c-almacen="nvme"]'); await clic('[data-c-escritorio="si"]');
  if (!/is-bien/.test(q('[data-c-cabe]').className)) errs.push('el 3B no cabe');
  const tok = q('[data-c-lect="tok_s"] [data-valor]').textContent;
  if (!/medido/i.test(q('[data-c-fuente]').textContent)) errs.push('el 3B no dice medido: ' + q('[data-c-fuente]').textContent);
  q('[data-c-accion="preguntar"]').click();
  for (let i = 0; i < 80 && !(window.__correrUltimo && window.__correrUltimo.fases.includes('escribe')); i++) await wait(100);
  await wait(1500);
  const escrito = q('[data-c-resp]').textContent.length;
  if (escrito < 20) errs.push('no escribe: ' + escrito);
  // la microSD tarda más que el NVMe con el mismo modelo
  const cargaNvme = q('[data-c-lect="carga"] [data-valor]').textContent;
  await clic('[data-c-almacen="microsd"]');
  const cargaSd = q('[data-c-lect="carga"] [data-valor]').textContent;
  const seg = (s) => parseFloat(s) * (/min/.test(s) ? 60 : 1);
  if (!(seg(cargaSd) > 5 * seg(cargaNvme))) errs.push('la microSD no es más lenta: ' + cargaSd + ' contra ' + cargaNvme);
  // un modelo que no cabe en 8 GB lo dice, y la pantalla también
  await clic('[data-c-modelo="g9b"]'); await clic('[data-c-formato="fp16"]');
  if (!/is-mal/.test(q('[data-c-cabe]').className)) errs.push('el 9B en FP16 cabe en 8 GB');
  q('[data-c-accion="preguntar"]').click(); await wait(300);
  if (!window.__correrUltimo || !window.__correrUltimo.fases.includes('no_cabe')) errs.push('no dice que no cabe');
  await clic('[data-c-formato="int4"]'); await clic('[data-c-modelo="l3b"]');
  // apilar: dos Orin Nano suman memoria pero el techo no sube
  document.querySelectorAll('details').forEach((d) => { d.open = true; });
  await clic('[data-c-a-jetson="nano"]'); await clic('[data-c-a-n="1"]'); await clic('[data-c-a-modelo="q32b"]');
  const una = window.__apilarUltimo;
  await clic('[data-c-a-n="4"]');
  const cuatro = window.__apilarUltimo;
  if (!(cuatro.memoriaTotal === 4 * una.memoriaTotal && Math.abs(cuatro.techo - una.techo) < 1e-9)) errs.push('apilar: ' + JSON.stringify([una, cuatro]));
  if (!/ConnectX|Spark/.test(q('[data-c-a-res]').textContent)) errs.push('apilar sin la DGX Spark');
  if (document.documentElement.scrollWidth > innerWidth) errs.push('se sale de ancho: ' + document.documentElement.scrollWidth);
  return JSON.stringify({ ok: errs.length === 0, errs, tok, escrito, cargaNvme, cargaSd, pinta: m0 && Math.round(m0.pintados * 100) / 100, llamadas: m0 && m0.llamadas, triangulos: m0 && m0.triangulos });
})()`;
// «La workstation»: el panel (motor/workstation.mjs) de punta a punta, las siete metas; con WebGL, la escena (las tarjetas
// que se ven, su brillo, los ventiladores, el camino de TP y el microondas) y no más de 250 llamadas de dibujo
const WS_JS = `(async () => {
  const wait = (ms) => new Promise((r) => setTimeout(r, ms));
  const errs = [];
  for (let i = 0; i < 60 && !window.__taller; i++) await wait(100);
  const W = window.__taller;
  if (!W) return JSON.stringify({ ok: false, error: 'sin panel' });
  const q = (s) => document.querySelector(s);
  const con3d = __TRES__;
  let m0 = null, T = null;
  if (con3d) {
    for (let i = 0; i < 60 && !window.__torre3d && !window.__torre3dError; i++) await wait(100);
    T = window.__torre3d;
    if (!T) return JSON.stringify({ ok: false, error: window.__torre3dError || 'sin escena' });
    await wait(400);
    m0 = T.muestra();
    if (m0.pintados < 0.03) errs.push('casi no pinta: ' + m0.pintados);
    if (m0.llamadas > 250) errs.push('llamadas de dibujo: ' + m0.llamadas);
    q('[data-modo="recorrer"]').click(); await wait(300);
    for (const v of ['gpus', 'abierta', 'luz']) { q('[data-vista="' + v + '"]').click(); await wait(850); if (T.vistaActual !== v) errs.push('vista ' + v); }
    q('[data-modo="correr"]').click(); await wait(300);
  }
  if (q('[data-correr]').offsetParent === null) errs.push('no se ve el panel');
  const clic = async (s) => { const b = q(s); if (!b) { errs.push('falta ' + s); return; } if (b.disabled) { errs.push('deshabilitado ' + s); return; } b.click(); await wait(120); };
  const correr = async () => {
    q('[data-w-accion="preguntar"]').click();
    for (let i = 0; i < 200; i++) { const c = window.__tallerCorrida; if (c && (c.fases.includes('fin') || c.fases.includes('no_arranca') || c.fases.includes('apagada'))) break; const b = q('[data-w-adelantar]'); if (b) b.click(); await wait(100); }
    return window.__tallerCorrida;
  };
  const txt = (k) => q('[data-w-lect="' + k + '"] [data-valor]').textContent;
  const num = (s) => parseFloat(String(s).replace(/,/g, ''));
  // 1. réplicas contra TP=2 con las Max-Q de la torre
  await clic('[data-w-tarjeta="maxq"]'); await clic('[data-w-gpus="2"]'); await clic('[data-w-posicion="separadas"]'); await clic('[data-w-modelo="qwen32"]'); await clic('[data-w-enlace="g5x16"]'); await clic('[data-w-circuito="pared"]');
  await clic('[data-w-modo="replicas"]'); const leeRep = num(txt('lee')); let c = await correr();
  if (!c.fases.includes('fin')) errs.push('réplicas no escribe: ' + c.fases);
  await clic('[data-w-modo="tp"]'); const leeTp = num(txt('lee')); c = await correr();
  if (!(leeTp < leeRep)) errs.push('TP no lee más rápido: ' + leeRep + ' / ' + leeTp);
  if (con3d && !T.estadoTaller().camino) errs.push('con TP no se ve el camino');
  // 2. la ranura x4 con TP
  await clic('[data-w-enlace="g3x4"]'); if (!(num(txt('cable')) > 1.5)) errs.push('el cable en Gen3 x4: ' + txt('cable')); c = await correr(); await clic('[data-w-enlace="g5x16"]');
  // 3. TP=3 no arranca
  await clic('[data-w-gpus="3"]'); c = await correr(); if (!c.fases.includes('no_arranca') || !/divisible/.test(q('[data-w-resp]').textContent)) errs.push('TP=3 arranca');
  // 4. de una a dos 5090 en el contacto de la pared: llama al electricista
  await clic('[data-w-tarjeta="rtx5090"]'); await clic('[data-w-gpus="1"]'); await clic('[data-w-gpus="2"]');
  if (!/ambar/.test(q('[data-w-lect="circuito"]').className)) errs.push('dos 5090 no avisan del circuito');
  // 5. pegadas: frena la de arriba
  await clic('[data-w-posicion="pegadas"]');
  if (!/frena/.test(q('[data-w-cadagpu]').textContent)) errs.push('pegadas no frena');
  if (con3d) { const e = T.estadoTaller(); if (!(e.vents.some(Boolean) && e.brillos.filter(Boolean).length === 2 && e.brillos[0] !== e.brillos[1])) errs.push('la escena de las pegadas: ' + JSON.stringify(e)); }
  // 6. la pasiva se apaga
  await clic('[data-w-tarjeta="server"]'); c = await correr(); if (!c.fases.includes('apagada')) errs.push('la pasiva no se apaga');
  // 7. el microondas con dos Max-Q: se bota el breaker
  await clic('[data-w-tarjeta="maxq"]'); await clic('[data-w-posicion="separadas"]'); await clic('[data-w-circuito="pared"]');
  q('[data-w-accion="microondas"]').click();
  for (let i = 0; i < 300 && !W.botado; i++) { const b = q('[data-w-adelantar]'); if (b) b.click(); await wait(100); }
  if (!W.botado) errs.push('el microondas no bota el breaker');
  if (con3d && !T.estadoTaller().micro) errs.push('no se ve el microondas');
  if (q('[data-w-accion="breaker"]').hidden) errs.push('no aparece «Sube el breaker»');
  q('[data-w-accion="breaker"]').click(); await wait(150);
  if (W.botado) errs.push('el breaker no subió');
  const metas = W.metas;
  for (const k of ['replicas_tp', 'x4', 'tp3', 'electricista', 'apiladas', 'pasiva', 'microondas']) if (!metas.includes(k)) errs.push('meta ' + k);
  if (q('[data-w-metas-n]').textContent.indexOf('7 de 7') < 0) errs.push('contador: ' + q('[data-w-metas-n]').textContent);
  if (document.documentElement.scrollWidth > innerWidth) errs.push('se sale de ancho: ' + document.documentElement.scrollWidth);
  return JSON.stringify({ ok: errs.length === 0, errs, leeRep, leeTp, metas: metas.length, pinta: m0 && Math.round(m0.pintados * 100) / 100, llamadas: m0 && m0.llamadas, triangulos: m0 && m0.triangulos });
})()`;
// «La escala»: las tres paradas (motor/escala.mjs) y sus siete metas; con WebGL, el color de cada GPU del HGX
const ESCALA_JS = `(async () => {
  const wait = (ms) => new Promise((r) => setTimeout(r, ms));
  const errs = [];
  for (let i = 0; i < 60 && !window.__visita; i++) await wait(100);
  const V = window.__visita;
  if (!V) return JSON.stringify({ ok: false, error: 'sin panel' });
  const q = (s) => document.querySelector(s);
  const con3d = __TRES__;
  let m0 = null, T = null;
  if (con3d) {
    for (let i = 0; i < 60 && !window.__torre3d && !window.__torre3dError; i++) await wait(100);
    T = window.__torre3d;
    if (!T) return JSON.stringify({ ok: false, error: window.__torre3dError || 'sin escena' });
    await wait(400);
    m0 = T.muestra();
    if (m0.pintados < 0.03) errs.push('casi no pinta: ' + m0.pintados);
    if (m0.llamadas > 250) errs.push('llamadas de dibujo: ' + m0.llamadas);
  }
  const clic = async (s) => { const b = q(s); if (!b) { errs.push('falta ' + s); return; } if (b.disabled) { errs.push('deshabilitado ' + s); return; } b.click(); await wait(150); };
  const vista = async (v) => { if (!con3d) return; await wait(900); if (T.vistaActual !== v) errs.push('vista ' + v + ': ' + T.vistaActual); };
  // 1. el HGX en el cuarto: enchufarlo bota los dos breakers; sin aire
  await clic('[data-e-parada="hgx"]'); await vista('cuarto');
  if (!/68/.test(q('[data-e-lect="hgx-amp"] [data-valor]').textContent)) errs.push('el HGX no pide 68 A: ' + q('[data-e-lect="hgx-amp"]').textContent);
  q('[data-e-accion="enchufar"]').click();
  for (let i = 0; i < 200 && !V.botado; i++) { const b = q('[data-e-adelantar]'); if (b) b.click(); await wait(100); }
  if (!V.botado) errs.push('los breakers no se botan');
  await clic('[data-e-aire="sin"]');
  // 2. el radio de la falla
  await clic('[data-e-parada="falla"]'); await vista('hgx');
  await clic('[data-e-modelo="llama70"]'); await clic('[data-e-tp="8"]'); await clic('[data-e-caida="2"]');
  if (!/100/.test(q('[data-e-lect="falla-pierde"] [data-valor]').textContent)) errs.push('TP=8 no pierde todo');
  if (con3d) { const g = T.estadoEscala().gpus; if (g.filter((x) => x === '#d93a3a').length !== 1 || g.filter((x) => x === '#5a5f69').length !== 7) errs.push('colores con TP=8: ' + g); }
  await clic('[data-e-tp="1"]'); await clic('[data-e-caida="5"]');
  if (!/12.5/.test(q('[data-e-lect="falla-pierde"] [data-valor]').textContent)) errs.push('ocho réplicas no pierden 12.5 %: ' + q('[data-e-lect="falla-pierde"]').textContent);
  if (con3d) { const g = T.estadoEscala().gpus; if (new Set(g).size < 8) errs.push('ocho réplicas sin ocho colores: ' + g); }
  await clic('[data-e-modelo="l405b"]'); await clic('[data-e-caida=""]');
  if (!/no cabe/i.test(q('[data-e-frase]').textContent)) errs.push('el 405B cabe en una');
  await clic('[data-e-tp="4"]'); await clic('[data-e-caida="0"]');
  await clic('[data-e-enlace="pcie"]');
  if (!/ambar/.test(q('[data-e-lect="falla-lee"]').className)) errs.push('por PCIe no avisa');
  await clic('[data-e-enlace="nvlink"]');
  // 3. el rack: las tres generaciones
  await clic('[data-e-parada="rack"]'); await vista('nvl72');
  for (const g of ['gb200', 'gb300', 'rubin']) { await clic('[data-e-gen="' + g + '"]'); if (!/kW/.test(q('[data-e-lect="rack-kw"] [data-valor]').textContent)) errs.push('sin kW: ' + g); }
  const metas = V.metas;
  for (const k of ['hgx', 'aire', 'radio8', 'radio1', 'minimo', 'nvlink', 'generaciones']) if (!metas.includes(k)) errs.push('meta ' + k);
  if (document.documentElement.scrollWidth > innerWidth) errs.push('se sale de ancho: ' + document.documentElement.scrollWidth);
  return JSON.stringify({ ok: errs.length === 0, errs, metas: metas.length, pinta: m0 && Math.round(m0.pintados * 100) / 100, llamadas: m0 && m0.llamadas, triangulos: m0 && m0.triangulos });
})()`;
// «La fila de racks»: las tres paradas del panel (servir con el motor de turnos, entrenar y la luz), sus fallas y metas;
// con WebGL, la luz de cada servidor, no más de 250 llamadas de dibujo y «Ármala» con el encendido y una falla
const FILA_JS = `(async () => {
  const wait = (ms) => new Promise((r) => setTimeout(r, ms));
  const errs = [];
  for (let i = 0; i < 60 && !window.__pod; i++) await wait(100);
  const P = window.__pod;
  if (!P) return JSON.stringify({ ok: false, error: 'sin panel' });
  const q = (s) => document.querySelector(s);
  const val = (k) => (q('[data-f-lect="' + k + '"] [data-valor]') || {}).textContent || '';
  const con3d = __TRES__;
  let m0 = null, T = null;
  if (con3d) {
    for (let i = 0; i < 60 && !window.__torre3d && !window.__torre3dError; i++) await wait(100);
    T = window.__torre3d;
    if (!T) return JSON.stringify({ ok: false, error: window.__torre3dError || 'sin escena' });
    await wait(400);
    m0 = T.muestra();
    if (m0.pintados < 0.03) errs.push('casi no pinta: ' + m0.pintados);
    if (m0.llamadas > 250) errs.push('llamadas de dibujo: ' + m0.llamadas);
  }
  const clic = async (s) => { const b = q(s); if (!b) { errs.push('falta ' + s); return; } if (b.disabled) { errs.push('deshabilitado ' + s); return; } b.click(); await wait(150); };
  // 1. servir: la hora pico normal no hace fila; saturado, sí; una hoja no tumba nada; un gabinete, 16 réplicas
  await clic('[data-f-parada="servir"]'); await clic('[data-f-falla="ninguna"]'); await clic('[data-f-caso="normal"]'); await clic('[data-f-vel="1"]');
  P.correr(20);
  if (Number(val('servir-fila').replace(/,/g, '')) > 3) errs.push('fila en la hora pico normal: ' + val('servir-fila'));          // (llegadas al azar: un instante con 1 o 2 en fila puede pasar)
  await clic('[data-f-caso="saturado"]'); P.correr(40);
  if (!(Number(val('servir-fila').replace(/,/g, '')) > 20)) errs.push('saturado sin fila: ' + val('servir-fila'));
  await clic('[data-f-falla="hoja"]');
  if (!/^64/.test(val('servir-replicas'))) errs.push('una hoja tumba réplicas: ' + val('servir-replicas'));
  await clic('[data-f-falla="gabinete"]');
  if (!/^48/.test(val('servir-replicas'))) errs.push('un gabinete no tumba 16: ' + val('servir-replicas'));
  if (con3d) { const n = T.estadoFila().nodos; if (n.filter((x) => x === '#ff3b30').length !== 2) errs.push('luces de un gabinete caído: ' + n); }
  await clic('[data-f-caso="una"]'); await clic('[data-f-falla="ninguna"]');
  for (let i = 0; i < 40 && !P.metas.includes('una'); i++) { P.correr(2); await wait(20); }
  // 2. entrenar: la hoja detiene todo; un servidor a medias, juntar tarda el doble
  await clic('[data-f-parada="entrenar"]'); await clic('[data-f-rieles="mitad"]'); await clic('[data-f-rieles="bien"]');
  if (!/ s$/.test(val('entrenar-paso'))) errs.push('el paso: ' + val('entrenar-paso'));
  await clic('[data-f-falla="hoja"]');
  if (!/detenido/.test(val('entrenar-paso'))) errs.push('la hoja no detiene el entrenamiento: ' + val('entrenar-paso'));
  if (con3d && T.estadoFila().switches[0] !== '#ff3b30') errs.push('la hoja caída no se ve roja');
  await clic('[data-f-falla="servidor"]'); await clic('[data-f-parada="servir"]'); await clic('[data-f-falla="hoja"]'); await clic('[data-f-falla="ninguna"]');
  // 3. la luz y el calor
  await clic('[data-f-parada="energia"]');
  if (!/28.6 kW/.test(val('energia-rack'))) errs.push('el gabinete no pide 28.6 kW: ' + val('energia-rack'));
  await clic('[data-f-caido="a"]');
  if (!/80 %/.test(val('energia-nodo'))) errs.push('sin el A las GPUs no van al 80 %: ' + val('energia-nodo'));
  await clic('[data-f-ab="misma"]'); await clic('[data-f-ab="bien"]');
  await clic('[data-f-aire="denso"]'); await clic('[data-f-caido="nada"]'); await clic('[data-f-aire="agua"]');
  if (con3d && !T.estadoFila().liquido) errs.push('no se ve el gabinete con agua');
  await clic('[data-f-aire="contencion"]'); await clic('[data-f-pdu="chica"]'); await clic('[data-f-pdu="grande"]');
  const metas = P.metas;
  for (const k of ['una', 'saturado', 'hoja_servir', 'hoja_entrenar', 'mitad', 'pdu_misma', 'denso', 'agua']) if (!metas.includes(k)) errs.push('meta ' + k);
  // «Ármala»: todo bien y encender; luego una fibra en el riel de al lado
  let fases = null;
  if (con3d) {
    const A = window.__armado;
    A.ponerModo('armar'); A.accion('reiniciar'); A.accion('todo'); A.accion('encender');
    for (let i = 0; i < 200 && !(A.resultado && A.resultado.fin); i++) await wait(100);
    const r = window.__armadoUltimo; fases = r.fases.length;
    if (r.alto.length || r.avisos.length || !/Todo en orden/.test(q('[data-armar]').textContent)) errs.push('armada bien no arranca limpia: ' + JSON.stringify({ alto: r.alto, avisos: r.avisos }));
    A.accion('reiniciar');
    for (let i = 0; i < 16; i++) A.accion('hacer');
    A.accion('opcion:cruzado'); A.accion('todo'); A.accion('encender');
    for (let i = 0; i < 200 && !(A.resultado && A.resultado.fin); i++) await wait(100);
    if (window.__armadoUltimo.avisos.join() !== 'riel_cruzado') errs.push('el riel cruzado: ' + window.__armadoUltimo.avisos);
    A.accion('reiniciar'); A.ponerModo('correr');
  }
  if (document.documentElement.scrollWidth > innerWidth) errs.push('se sale de ancho: ' + document.documentElement.scrollWidth);
  return JSON.stringify({ ok: errs.length === 0, errs, metas: metas.length, fases, pinta: m0 && Math.round(m0.pintados * 100) / 100, llamadas: m0 && m0.llamadas, triangulos: m0 && m0.triangulos });
})()`;
// «Tu compu» y «La caja de memoria unificada»: el panel (motor/caja.mjs) de punta a punta, cada falla y cada meta; con
// WebGL, la escena (las capas en la tarjeta y en la RAM, o la columna de memoria) y no más de 250 llamadas de dibujo
const CAJA_JS = `(async () => {
  const wait = (ms) => new Promise((r) => setTimeout(r, ms));
  const errs = [];
  for (let i = 0; i < 60 && !window.__caja; i++) await wait(100);
  const C = window.__caja;
  if (!C) return JSON.stringify({ ok: false, error: 'sin panel' });
  const q = (s) => document.querySelector(s);
  const U = __UNIFICADA__, con3d = __TRES__;
  let m0 = null, T = null;
  if (con3d) {
    for (let i = 0; i < 60 && !window.__torre3d && !window.__torre3dError; i++) await wait(100);
    T = window.__torre3d;
    if (!T) return JSON.stringify({ ok: false, error: window.__torre3dError || 'sin escena' });
    await wait(400);
    m0 = T.muestra();
    if (m0.pintados < 0.03) errs.push('casi no pinta: ' + m0.pintados);
    if (m0.llamadas > 250) errs.push('llamadas de dibujo: ' + m0.llamadas);
    q('[data-modo="recorrer"]').click(); await wait(300);
    if (q('[data-lista]').offsetParent === null) errs.push('al recorrer no se ve la lista');
    for (const v of (U ? ['cajas', 'columna', 'mesa'] : ['dentro', 'capas', 'gpu', 'ranuras', 'mesa'])) { q('[data-vista="' + v + '"]').click(); await wait(850); if (T.vistaActual !== v) errs.push('vista ' + v); }
    q('[data-modo="correr"]').click(); await wait(300);
  }
  if (q('[data-correr]').offsetParent === null) errs.push('no se ve el panel');
  const clic = async (s) => { const b = q(s); if (!b) { errs.push('falta ' + s); return; } b.click(); await wait(120); };
  const correr = async (hasta = 'fin') => {
    q('[data-k-accion="preguntar"]').click();
    for (let i = 0; i < 200; i++) { const c = window.__cajaCorrida; if (c && (c.fases.includes(hasta) || c.fases.includes('400') || c.fases.includes('no_arranca'))) break; const b = q('[data-k-adelantar]'); if (b) b.click(); await wait(100); }
    return window.__cajaCorrida;
  };
  const txt = (k) => q('[data-k-lect="' + k + '"] [data-valor]').textContent;
  const num = (s) => parseFloat(String(s).replace(/,/g, ''));
  if (!U) {
    // 1. el 8B completo en la 2060 con 4,096: cabe y escribe
    await clic('[data-k-equipo="rtx-2060"]'); await clic('[data-k-modelo="l8b"]'); await clic('[data-k-formato="q4km"]'); await clic('[data-k-contexto="4096"]'); await clic('[data-k-prompt="512"]'); await clic('[data-k-so="windows"]');
    if (!/is-bien/.test(q('[data-k-cabe]').className)) errs.push('el 8B no cabe en la 2060 con 4,096');
    const todo = num(txt('tok_s'));
    let c = await correr();
    if (!c.fases.includes('fin')) errs.push('no escribe: ' + c.fases);
    if (con3d && !(T.estadoCaja && T.estadoCaja.placas === 32 && T.estadoCaja.n === 32)) errs.push('la escena no tiene las 32 capas en la tarjeta');
    // 2. capas a la RAM: más lento; la mitad con poquitas
    const r = q('[data-k-capas]'); r.value = '22'; r.dispatchEvent(new Event('input', { bubbles: true })); await wait(150);
    const mitad = num(txt('tok_s'));
    if (!(mitad <= todo / 2)) errs.push('con 10 capas en la RAM no baja a la mitad: ' + todo + ' → ' + mitad);
    if (con3d && T.estadoCaja.n !== 22) errs.push('la escena no movió las capas');
    c = await correr();
    // 3. el derrame de Windows: Q8_0 con todas las capas en la tarjeta
    await clic('[data-k-formato="q8"]'); r.value = r.max; r.dispatchEvent(new Event('input', { bubbles: true })); await wait(150);
    if (!/derrama/i.test(q('[data-k-cabe]').textContent)) errs.push('no dice que derrama');
    c = await correr('escribe');
    if (!c.fases.includes('escribe')) errs.push('con derrame no escribe');
    if (con3d && !(T.estadoCaja.derramadas > 0)) errs.push('la escena no pinta lo derramado');
    await clic('[data-k-so="linux"]'); c = await correr();
    if (!c.fases.includes('no_arranca')) errs.push('en Linux arranca sin memoria');
    // 4. -np 4 con el prompt del despacho: HTTP 400
    await clic('[data-k-formato="q4km"]'); await clic('[data-k-contexto="8192"]'); await clic('[data-k-np="4"]'); await clic('[data-k-prompt="6000"]');
    r.value = '20'; r.dispatchEvent(new Event('input', { bubbles: true })); await wait(150);
    c = await correr();
    if (!c.fases.includes('400') || !/400/.test(q('[data-k-resp]').textContent)) errs.push('-np 4 no da 400');
    await clic('[data-k-np="1"]');
    // 5. la ranura: la 3060 con todo en la tarjeta, arriba y abajo
    await clic('[data-k-equipo="rtx-3060"]'); await clic('[data-k-prompt="512"]'); r.value = r.max; r.dispatchEvent(new Event('input', { bubbles: true })); await wait(150);
    await clic('[data-k-ranura="x16"]'); const t16 = txt('tok_s'); await correr();
    await clic('[data-k-ranura="x4"]'); const t4 = txt('tok_s'); await correr();
    if (t16 !== t4) errs.push('la ranura cambió los tokens/s: ' + t16 + ' / ' + t4);
    // 6. la fuente: la 5090 con la fuente de la 4090
    await clic('[data-k-equipo="rtx-5090"]'); await clic('[data-k-fuente_w="850"]'); await clic('[data-k-ranura="x16"]');
    if (!/ambar/.test(q('[data-k-lect="fuente"]').className)) errs.push('la fuente chica no avisa');
    await correr();
    const metas = C.metas;
    for (const k of ['cabe', 'mitad', 'derrame', 'np', 'x4', 'fuente']) if (!metas.includes(k)) errs.push('meta ' + k);
  } else {
    // el 32B del despacho en la M5 Ultra y en la M4 Max, con el prompt largo
    await clic('[data-k-modelo="q32b"]'); await clic('[data-k-formato="q4km"]'); await clic('[data-k-contexto="8192"]'); await clic('[data-k-prompt="6000"]');
    await clic('[data-k-equipo="m5ultra"]'); const tU = num(txt('ttft'));
    let c = await correr();
    if (!c.fases.includes('lee') || !c.fases.includes('fin')) errs.push('la M5 Ultra no lee y escribe: ' + c.fases);
    if (con3d && !(T.estadoCaja && T.estadoCaja.caja === 'studio')) errs.push('la columna no está sobre la Mac Studio');
    await clic('[data-k-equipo="m4max"]'); const tM = num(txt('ttft'));
    if (!(tM > 4 * tU)) errs.push('la M4 Max no tarda mucho más en leer: ' + tU + ' / ' + tM);
    await correr();
    await clic('[data-k-equipo="spark"]'); await clic('[data-k-formato="q2k"]'); c = await correr();
    if (!q('.caja__basura')) errs.push('Q2_K no avisa');
    await clic('[data-k-equipo="mini"]'); await clic('[data-k-modelo="l70b"]'); await clic('[data-k-formato="q8"]');
    if (!/is-mal/.test(q('[data-k-cabe]').className)) errs.push('el 70B en Q8_0 cabe en la Mac mini');
    c = await correr();
    if (!c.fases.includes('no_arranca')) errs.push('el 70B arranca en la Mac mini');
    if (con3d && !T.estadoCaja.pasa) errs.push('la columna no pinta lo que se pasa');
    for (const k of ['cabe32', 'tarda', 'q2', 'no_cabe']) if (!C.metas.includes(k)) errs.push('meta ' + k);
  }
  if (document.documentElement.scrollWidth > innerWidth) errs.push('se sale de ancho: ' + document.documentElement.scrollWidth);
  return JSON.stringify({ ok: errs.length === 0, errs, metas: C.metas, llamadas: m0 && m0.llamadas, pinta: m0 && Math.round(m0.pintados * 100) / 100 });
})()`;
// «Enchúfalo»: el banco eléctrico. El contacto de pared en el pico se bota y deja al servidor sin luz; dos circuitos de
// 127 V: al tumbar uno, se apaga (la redundancia de mentira); dos de 220 V: aguanta. La escena pinta lo mismo.
const ENCHUFALO_JS = `(async () => {
  const wait = (ms) => new Promise((r) => setTimeout(r, ms));
  const errs = [];
  for (let i = 0; i < 60 && !window.__enchufar; i++) await wait(100);
  const E = window.__enchufar;
  if (!E) return JSON.stringify({ ok: false, error: 'sin el banco' });
  const q = (s) => document.querySelector(s);
  const con3d = __TRES__;
  let T = null, m0 = null;
  if (con3d) {
    for (let i = 0; i < 60 && !window.__torre3d && !window.__torre3dError; i++) await wait(100);
    T = window.__torre3d;
    if (!T) return JSON.stringify({ ok: false, error: window.__torre3dError || 'sin escena' });
    await wait(400);
    m0 = T.muestra();
    if (m0.pintados < 0.03) errs.push('casi no pinta: ' + m0.pintados);
    if (m0.cables.length !== 17) errs.push('cables: ' + m0.cables.length);          // los 12 y los 5 que solo salen al conectarlo mal («Conéctalo»)
    if (m0.llamadas > 250) errs.push('llamadas de dibujo: ' + m0.llamadas);
    q('[data-modo="recorrer"]').click(); await wait(300);
    if (q('[data-lista]').offsetParent === null) errs.push('al recorrer no se ve la lista');
    for (const v of ['tablero', 'contactos', 'rack', 'fuentes', 'cuarto']) { q('[data-vista="' + v + '"]').click(); await wait(850); if (T.vistaActual !== v) errs.push('vista ' + v); }
    q('[data-elegir="pieza:tablero"]').click(); await wait(900);
    if (!/breaker/i.test(q('[data-ficha]').textContent)) errs.push('ficha del tablero');
    q('[data-ficha] [data-soltar]').click(); await wait(200);
    q('[data-modo="correr"]').click(); await wait(300);
  }
  if (q('[data-correr]').offsetParent === null) errs.push('no se ve el panel');
  const clic = async (s) => { const b = q(s); if (!b) { errs.push('falta ' + s); return; } b.click(); await wait(150); };
  // al contacto de pared, en horas de oficina: rompe la regla sin botarse
  await clic('[data-e-instalacion="pared"]'); await clic('[data-e-gpus="server"]'); await clic('[data-e-carga="oficina"]');
  const ofi = window.__enchufarUltimo.r.circuitos[0];
  if (!(ofi.pct > 80 && ofi.pct < 100) || !/regla del 80/.test(q('[data-e-frase]').textContent)) errs.push('oficina en la pared: ' + ofi.pct);
  const amp = q('[data-e-lect="c0"] [data-valor]').textContent;
  // en el pico: se bota en minutos (en la banda de su curva) y el servidor se queda sin luz
  await clic('[data-e-carga="pico"]');
  let u = E.correr(1200);
  const bot = (u.botados || {}).pared, bit = q('[data-e-bitacora]').textContent;
  if (!bot || !u.apagado || !/Se botó/.test(bit)) errs.push('el pico en la pared no se bota: ' + JSON.stringify(u.botados));
  if (T) { const e = T.estadoEscena(); if (!e.palancas.pared.botado || e.colores.circuito_pared !== '#5a5f69' || e.fuentes.some((c) => c === '#2e9e4f')) errs.push('la escena no muestra el breaker botado: ' + JSON.stringify(e.palancas.pared)); }
  // dos circuitos de 127 V: al tumbar el A, la fuente B no alcanza y se apaga
  await clic('[data-e-instalacion="ab127"]'); await clic('[data-e-carga="oficina"]');
  if (!/mentira/.test(q('[data-e-frase]').textContent)) errs.push('127 V sin aviso de redundancia de mentira');
  await clic('[data-e-accion="tumbar"]');
  u = E.correr(5);
  if (!u.apagado || !/fuente que quedó/.test(q('[data-e-bitacora]').textContent)) errs.push('127 V: no se apaga al tumbar A');
  if (T) { const e = T.estadoEscena(); if (!e.visibles.directo_1 || e.visibles.pared_1 || !e.palancas.a1.vis) errs.push('la escena no cambió a dos circuitos de 127 V'); }
  // dos circuitos de 220 V, en el pico: al tumbar el A, sigue
  await clic('[data-e-instalacion="ab220"]'); await clic('[data-e-carga="pico"]');
  await clic('[data-e-accion="tumbar"]');
  u = E.correr(60);
  if (u.apagado || !/una sola fuente/.test(q('[data-e-frase]').textContent)) errs.push('220 V no aguanta sin A');
  if (T) { const e = T.estadoEscena(); if (!e.visibles.entrada_a || !e.palancas.a2.vis || e.palancas.a2.rot !== 0.45) errs.push('la escena a 220 V: ' + JSON.stringify(e.palancas.a2)); }
  await clic('[data-e-accion="prender"]');
  if (window.__enchufarUltimo.apagado || !window.__enchufarUltimo.r.prendido) errs.push('no se vuelve a prender');
  // el reloj corre de verdad
  await clic('[data-e-vel="600"]'); await wait(700); const t1 = window.__enchufarUltimo.t; await clic('[data-e-vel="0"]');
  if (!(t1 > 60)) errs.push('el reloj no corre: ' + t1);
  const metas = E.metas;
  if (!['botar', 'mentira', 'aguanta'].every((k) => metas.includes(k))) errs.push('metas: ' + metas.join());
  document.querySelectorAll('details').forEach((d) => { d.open = true; });
  await clic('[data-e-apuesta="no"]');
  if (q('[data-e-apuesta-res]').hidden) errs.push('la apuesta no responde');
  if (document.documentElement.scrollWidth > innerWidth) errs.push('se sale de ancho: ' + document.documentElement.scrollWidth);
  return JSON.stringify({ ok: errs.length === 0, errs, amp, metas, pinta: m0 && Math.round(m0.pintados * 100) / 100, llamadas: m0 && m0.llamadas, triangulos: m0 && m0.triangulos });
})()`;
// «Ármala» de la Jetson: tocar lo que brilla, armarla con fallas, arrancarla, «Arréglalo» hasta que queda bien y volver
const ARMAR_JETSON_JS = `(async () => {
  const wait = (ms) => new Promise((r) => setTimeout(r, ms));
  const errs = [];
  // la escena y «Ármala» llegan por separado (window.__armado se pone al final del módulo, después de cargar el panel
  // del simulador): se esperan las dos, o la escena ganaba la carrera y salía «sin escena» (fase 8 de la calculadora)
  for (let i = 0; i < 200 && !(window.__torre3d && window.__armado) && !window.__torre3dError; i++) await wait(100);
  const T = window.__torre3d, A = window.__armado;
  if (!T || !A) return JSON.stringify({ ok: false, error: window.__torre3dError || 'sin escena' });
  const q = (s) => document.querySelector(s), btn = (a) => q('[data-armar-accion="' + a + '"]');
  const actual = () => { const li = q('[data-paso].is-actual'); return li && li.dataset.paso; };
  q('[data-modo="armar"]').click(); await wait(1200);
  if (q('[data-armar]').hidden || !/1/.test(q('.armar__n').textContent) || q('[data-correr]').offsetParent !== null) errs.push('no entra a Ármala');
  let e = T.estadoArmado();
  if (e.visibles.disipador || e.visibles.nvme || e.visibles.memoria || e.cables.corriente || !e.visibles.portadora || !e.visibles.monitor) errs.push('al empezar: ' + JSON.stringify(e.visibles));
  // tocar lo que brilla (el módulo)
  const c = q('canvas.escena3d'), r = c.getBoundingClientRect(), p = T.enPantallaGolpe();
  if (p && p.dentro) {
    const o = { bubbles: true, clientX: r.left + p.x, clientY: r.top + p.y, pointerType: 'touch', pointerId: 7, isPrimary: true, button: 0 };
    c.dispatchEvent(new PointerEvent('pointerdown', o)); c.dispatchEvent(new PointerEvent('pointerup', o)); await wait(400);
    if (A.est.hecho.modulo !== 'nuevo') errs.push('tocar el módulo no lo pone');
  } else errs.push('el módulo que brilla no se ve');
  // con botones, con fallas en el camino (el NVMe se mira por abajo, sin la mesa)
  const elige = { ventilador: 'saltar', nvme: 'saltar', microsd: 'medio', memoria: 'opcion:copiada', corriente: 'opcion:usbc' };
  let mesaEnNvme = null;
  for (let i = 0; i < 20 && actual(); i++) {
    const id = actual();
    if (id === 'nvme') { await wait(300); mesaEnNvme = T.estadoArmado().mesa; }
    const b = btn(elige[id] || 'hacer') || q('[data-armar-accion^="opcion:"]');
    b.click(); await wait(60);
  }
  if (mesaEnNvme !== false) errs.push('la mesa no se esconde para el NVMe');
  window.scrollTo(0, 0); await wait(1200);
  e = T.estadoArmado();
  if (!e.usbc || e.cables.corriente || e.cables.ventilador || !e.mesa) errs.push('armada con fallas: ' + JSON.stringify({ usbc: e.usbc, dc: e.cables.corriente, fan: e.cables.ventilador }));
  // arrancarla: el cargador USB-C no la prende
  btn('encender').click(); await wait(2500);
  let r1 = window.__armadoUltimo;
  e = T.estadoArmado();
  if (r1.alto.join() !== 'usbc' || e.luz || !/solo de datos/.test(q('[data-armar]').textContent)) errs.push('el USB-C: ' + JSON.stringify({ alto: r1.alto, luz: e.luz }));
  // «Arréglalo» hasta que arranca: la memoria copiada, la microSD a medias sin NVMe, y los avisos
  let vueltas = 0; const vistos = [];
  while (!q('.armar__bien') && vueltas < 8) {
    for (let k = 0; k < 6 && q('[data-armar-accion^="arreglar:"]'); k++) { q('[data-armar-accion^="arreglar:"]').click(); await wait(150); }
    btn('encender').click(); await wait(9000); vueltas++;
    vistos.push([...window.__armadoUltimo.alto, ...window.__armadoUltimo.avisos].join('+'));
  }
  e = T.estadoArmado();
  const m = T.muestra();
  r1 = window.__armadoUltimo;
  if (!q('.armar__bien') || !r1.arranca || r1.destino !== 'nvme' || !e.luz || !e.pantalla || e.giran < 1 || e.visibles.memoria) errs.push('arreglada: ' + JSON.stringify({ vueltas, vistos, luz: e.luz, pantalla: e.pantalla, giran: e.giran, memoria: e.visibles.memoria }));
  if (!/JetPack/.test(q('.armar__pantalla').textContent)) errs.push('la pantalla no dice JetPack');
  if (m.llamadas > 250) errs.push('llamadas de dibujo: ' + m.llamadas);
  if (document.documentElement.scrollWidth > innerWidth) errs.push('se sale de ancho: ' + document.documentElement.scrollWidth);
  // de vuelta a recorrer: todo en su lugar, sin luz ni cargador USB-C
  q('[data-modo="recorrer"]').click(); window.scrollTo(0, 0); await wait(1500);
  e = T.estadoArmado();
  if (T.armando || !e.visibles.memoria || !e.visibles.nvme || e.usbc || e.luz || e.pantalla || !e.mesa || T.vistaActual !== 'mesa') errs.push('al volver a recorrer: ' + JSON.stringify({ armando: T.armando, e }));
  // y a correr: el panel de «Córrele un modelo» vuelve
  q('[data-modo="correr"]').click(); await wait(400);
  if (q('[data-correr]').offsetParent === null || !q('[data-armar]').hidden) errs.push('al volver a correr');
  return JSON.stringify({ ok: errs.length === 0, errs, vueltas, vistos, llamadas: m.llamadas, triangulos: m.triangulos });
})()`;
// «Ármala» de Tu compu (plan «Ármalo a mano», fase 8): tocar lo que brilla, armarla con fallas (la RAM en un solo
// canal, la tarjeta de video en la x4, sin EPS ni CPU_FAN), encenderla, «Arréglalo» hasta que arranca limpia, volver a
// recorrer y a correr; y con la RTX 4090 elegida, la fuente es la RM850e y se ofrece la chica
const ARMAR_COMPU_JS = `(async () => {
  const wait = (ms) => new Promise((r) => setTimeout(r, ms));
  const errs = [];
  for (let i = 0; i < 200 && !(window.__torre3d && window.__armado && window.__caja) && !window.__torre3dError; i++) await wait(100);
  const T = window.__torre3d, A = window.__armado;
  if (!T || !A) return JSON.stringify({ ok: false, error: window.__torre3dError || 'sin escena' });
  const q = (s) => document.querySelector(s), btn = (a) => q('[data-armar-accion="' + a + '"]');
  const actual = () => { const li = q('[data-paso].is-actual'); return li && li.dataset.paso; };
  q('[data-k-equipo="rtx-2060"]').click(); await wait(200);
  q('[data-modo="armar"]').click(); await wait(1200);
  A.accion('reiniciar'); await wait(300);
  if (q('[data-armar]').hidden || !/1/.test(q('.armar__n').textContent) || q('[data-correr]').offsetParent !== null) errs.push('no entra a Ármala');
  let e = T.estadoArmado();
  if (!e.visibles.cpu || e.visibles.disipador || e.visibles.gpu || e.visibles.fuente || e.cables.atx24 || !e.visibles.tarjeta || e.capas) errs.push('al empezar: ' + JSON.stringify(e));
  // tocar lo que brilla (el CPU)
  const c = q('canvas.escena3d'), r = c.getBoundingClientRect(), p = T.enPantallaGolpe();
  if (p && p.dentro) {
    const o = { bubbles: true, clientX: r.left + p.x, clientY: r.top + p.y, pointerType: 'touch', pointerId: 7, isPrimary: true, button: 0 };
    c.dispatchEvent(new PointerEvent('pointerdown', o)); c.dispatchEvent(new PointerEvent('pointerup', o)); await wait(400);
    if (A.est.hecho.cpu !== 'ok') errs.push('tocar el CPU no lo pone');
  } else errs.push('el CPU que brilla no se ve');
  if (!T.estadoArmado().pasta) errs.push('la pasta no se ve en su paso');
  const elige = { ram: 'opcion:un_canal', gpu: 'opcion:x4', eps: 'saltar', cpu_fan: 'saltar' };
  let opcionesFuente = null;
  for (let i = 0; i < 25 && actual(); i++) {
    const id = actual();
    if (id === 'fuente') opcionesFuente = [...document.querySelectorAll('[data-armar-accion^="opcion:"]')].map((b) => b.dataset.armarAccion);
    const b = btn(elige[id] || 'hacer') || q('[data-armar-accion^="opcion:"]');
    b.click(); await wait(60);
  }
  if (JSON.stringify(opcionesFuente) !== '["opcion:buena"]') errs.push('con la 2060 la fuente chica no se ofrece: ' + JSON.stringify(opcionesFuente));
  window.scrollTo(0, 0); await wait(1200);
  e = T.estadoArmado();
  if (e.modulos.join() !== '0,1' || e.gpu !== 'rtx-2060' || e.ranura !== 'x4' || e.pasta || !e.cables.gpu_corriente || e.cables.eps || e.cables.cpu_fan || !e.visibles.disipador) errs.push('armada con fallas: ' + JSON.stringify(e));
  // encenderla: sin EPS, la luz CPU
  btn('encender').click(); await wait(6000);
  let r1 = window.__armadoUltimo;
  e = T.estadoArmado();
  if (r1.alto.join() !== 'eps' || e.codigo !== 'CPU' || !e.marcas || !/8 pines|8-pin/.test(q('[data-armar]').textContent)) errs.push('sin EPS: ' + JSON.stringify({ alto: r1.alto, codigo: e.codigo, marcas: e.marcas }));
  let vueltas = 0; const vistos = [];
  while (!q('.armar__bien') && vueltas < 6) {
    for (let k = 0; k < 6 && q('[data-armar-accion^="arreglar:"]'); k++) { q('[data-armar-accion^="arreglar:"]').click(); await wait(150); }
    btn('encender').click(); await wait(6000); vueltas++;
    vistos.push([...window.__armadoUltimo.alto, ...window.__armadoUltimo.avisos].join('+'));
  }
  e = T.estadoArmado();
  const m = T.muestra();
  r1 = window.__armadoUltimo;
  if (!q('.armar__bien') || !r1.arranca || e.codigo || e.giran < 5 || e.ranura !== 'x16' || e.modulos.join() !== '1,3') errs.push('arreglada: ' + JSON.stringify({ vueltas, vistos, e }));
  if (m.llamadas > 250) errs.push('llamadas de dibujo: ' + m.llamadas);
  if (document.documentElement.scrollWidth > innerWidth) errs.push('se sale de ancho: ' + document.documentElement.scrollWidth);
  // de vuelta a recorrer: todo en su lugar, con las capas
  q('[data-modo="recorrer"]').click(); window.scrollTo(0, 0); await wait(1500);
  e = T.estadoArmado();
  if (T.armando || !e.visibles.cpu || !e.visibles.gpu || !e.capas || e.pasta || e.modulos.join() !== '1,3' || T.vistaActual !== 'mesa') errs.push('al volver a recorrer: ' + JSON.stringify({ armando: T.armando, e }));
  // a correr con la 4090: «Ármala» pide la RM850e y ofrece la chica
  q('[data-modo="correr"]').click(); await wait(400);
  if (q('[data-correr]').offsetParent === null || !q('[data-armar]').hidden) errs.push('al volver a correr');
  q('[data-k-equipo="rtx-4090"]').click(); await wait(300);
  if (T.estadoArmado().gpu !== 'rtx-4090') errs.push('la escena no cambió a la 4090');
  q('[data-modo="armar"]').click(); await wait(800);
  A.accion('reiniciar'); for (let i = 0; i < 10 && actual() !== 'fuente'; i++) { (btn('hacer') || q('[data-armar-accion^="opcion:"]')).click(); await wait(40); }
  const of = [...document.querySelectorAll('[data-armar-accion^="opcion:"]')].map((b) => b.textContent).join(' | ');
  if (!/RM850e/.test(of) || !/RM650e/.test(of) || !/RTX 4090/.test(q('[data-armar]').textContent)) errs.push('la fuente con la 4090: ' + of);
  A.accion('reiniciar');
  q('[data-modo="correr"]').click(); await wait(300);
  q('[data-k-equipo="rtx-2060"]').click(); await wait(200);
  return JSON.stringify({ ok: errs.length === 0, errs, vueltas, vistos, llamadas: m.llamadas, triangulos: m.triangulos });
})()`;
const TORRE_2D = `(async () => {
  const wait = (ms) => new Promise((r) => setTimeout(r, ms));
  await wait(400);
  const il = document.querySelector('.escenario__svg--il svg');
  const visible = il && il.getBoundingClientRect().height > 50;
  const b = document.querySelector('[data-elegir^="pieza:fuente"]'); b.click(); await wait(100);
  const ficha = /fuente/i.test(document.querySelector('[data-ficha]').textContent);
  return JSON.stringify({ ok: !!visible && ficha && !window.__torre3d && !!window.__torre3dError, visible: !!visible, ficha, error: window.__torre3dError || null });
})()`;
const SW = `(async () => {
  const wait = (ms) => new Promise((r) => setTimeout(r, ms));
  const reg = await Promise.race([navigator.serviceWorker.ready, wait(10000).then(() => null)]);
  if (!reg) return JSON.stringify({ error: 'el service worker no quedó listo' });
  for (let i = 0; i < 50 && !navigator.serviceWorker.controller; i++) await wait(100);
  const name = (await caches.keys()).find((k) => k.startsWith('arma-') && !k.startsWith('arma-three-'));
  const cached = name ? (await (await caches.open(name)).keys()).map((r) => new URL(r.url).pathname) : [];
  await fetch('/__offline');
  const f = document.createElement('iframe');
  const loaded = new Promise((r) => { f.onload = r; });
  f.src = '${RETO}'; document.body.appendChild(f);
  await Promise.race([loaded, wait(8000)]);
  await wait(800);
  let corre = false, titulo = null, tres = null;
  try {
    const d = f.contentDocument; titulo = d.title;
    for (let i = 0; i < 30 && !f.contentWindow.__arma3d; i++) await wait(100);
    tres = f.contentWindow.__arma3d ? f.contentWindow.__arma3d.muestra().pintados > 0.02 : false;
    d.querySelector('[data-apuesta="lento"]').click(); await wait(100);
    d.querySelector('[data-accion="preguntar"]').click(); await wait(3000);
    corre = d.querySelector('[data-pantalla-resp]').textContent.length > 20;
  } catch (e) { titulo = 'error: ' + e.message; }
  const three = (await caches.keys()).find((k) => k.startsWith('arma-three-'));
  const threeOk = three ? (await (await caches.open(three)).keys()).length === 1 : false;
  return JSON.stringify({ controller: !!navigator.serviceWorker.controller, cache: name, cached, three, threeOk, titulo, corre, tres });
})()`;

// «Conéctalo» («Enchúfalo» armado): tocar lo que brilla pone el breaker; el contacto de pared con un multicontacto y una
// sola fuente; encender (se corta la fuente sola), «Arréglalo» (se bota el contacto de pared, el multicontacto), otra vez
// hasta «Todo bien» a 220 V con la prueba del circuito A; la L6-30P rebota en el contacto A; y al volver al banco, la
// escena del banco como estaba. Sin pasar de 250 llamadas de dibujo ni salirse de ancho.
const CONECTALO_JS = `(async () => {
  const wait = (ms) => new Promise((r) => setTimeout(r, ms));
  const errs = [];
  for (let i = 0; i < 60 && !window.__torre3d && !window.__torre3dError; i++) await wait(100);
  for (let i = 0; i < 60 && !window.__armado; i++) await wait(100);
  const T = window.__torre3d, A = window.__armado;
  if (!T || !A) return JSON.stringify({ ok: false, error: window.__torre3dError || 'sin escena' });
  const q = (s) => document.querySelector(s), btn = (a) => q('[data-armar-accion="' + a + '"]');
  const actual = () => { const li = q('[data-paso].is-actual'); return li && li.dataset.paso; };
  q('[data-modo="armar"]').click(); await wait(1200);
  if (btn('reiniciar')) { btn('reiniciar').click(); await wait(300); }
  if (q('[data-armar]').hidden || !/1 de 12/.test(q('.armar__n').textContent) || q('[data-correr]').offsetParent !== null) errs.push('no entra a Conéctalo: ' + (q('.armar__n') || {}).textContent);
  const visibles = () => [...document.querySelectorAll('[data-paso]')].filter((li) => !li.hidden).length;
  if (visibles() !== 12) errs.push('al empezar se listan ' + visibles() + ' pasos, no los 12 del camino bueno');
  // tocar lo que brilla: el breaker A (de dos polos)
  window.scrollTo(0, 0); await wait(900);
  const c = q('canvas.escena3d'), r = c.getBoundingClientRect(), p = T.enPantallaGolpe();
  if (p && p.dentro) {
    const o = { bubbles: true, clientX: r.left + p.x, clientY: r.top + p.y, pointerType: 'touch', pointerId: 7, isPrimary: true, button: 0 };
    c.dispatchEvent(new PointerEvent('pointerdown', o)); c.dispatchEvent(new PointerEvent('pointerup', o)); await wait(400);
    if (A.est.hecho.breaker_a !== '220') errs.push('tocar el breaker no lo pone');
  } else errs.push('el breaker que brilla no se ve');
  // atrás, y por la pared: con un multicontacto y una sola fuente
  btn('atras').click(); await wait(300);
  btn('opcion:pared').click(); await wait(300);
  if (visibles() !== 3 || !/2 de 3/.test(q('.armar__n').textContent)) errs.push('por la pared: ' + visibles() + ' pasos, ' + q('.armar__n').textContent);
  btn('opcion:multi').click(); await wait(300);
  btn('saltar').click(); await wait(300);
  let e = T.estadoArmado();
  if (!e.multi || e.breakers.a2 || e.visibles.contacto_a || e.visibles.pdu_a) errs.push('la pared con multicontacto: ' + JSON.stringify({ multi: e.multi, br: e.breakers }));
  btn('encender').click(); await wait(8000);
  let u = window.__armadoUltimo;
  if (u.alto.join() !== 'sobrecarga' || !u.avisos.includes('multi') || !u.avisos.includes('una_fuente') || !/protección/.test(q('[data-armar]').textContent)) errs.push('una fuente en la pared: ' + JSON.stringify({ alto: u.alto, avisos: u.avisos }));
  // «Arréglalo» hasta que queda bien; en el camino se bota el contacto de pared (con su banderita)
  let vueltas = 0, vioBotado = false;
  while (!q('.armar__bien') && vueltas < 5) {
    for (let k = 0; k < 6 && q('[data-armar-accion^="arreglar:"]'); k++) { q('[data-armar-accion^="arreglar:"]').click(); await wait(200); }
    btn('encender').click(); await wait(9000); vueltas++;
    u = window.__armadoUltimo;
    if (u.alto.includes('pared')) { e = T.estadoArmado(); if (e.palancas.pared.botado && /Se botó el contacto de pared/.test(q('[data-armar]').textContent)) vioBotado = true; }
  }
  e = T.estadoArmado();
  const m = T.muestra();
  if (!vioBotado) errs.push('no se vio botarse el contacto de pared');
  if (!q('.armar__bien') || u.prueba !== 'ok' || u.camino !== '220' || e.multi || !e.breakers.a2 || !e.breakers.b2 || e.colores.circuito_a !== '#5a5f69' || e.flujo < 2 || /%[a-z]/.test(q('[data-armar]').textContent)) errs.push('arreglado: ' + JSON.stringify({ vueltas, avisos: u.avisos, prueba: u.prueba, br: e.breakers, colA: e.colores.circuito_a, flujo: e.flujo }));
  if (m.llamadas > 250) errs.push('llamadas de dibujo: ' + m.llamadas);
  // la L6-30P de la PDU del simulador 6 no entra en el contacto A
  btn('reiniciar').click(); await wait(300);
  for (let i = 0; i < 12 && actual() !== 'entrada_a'; i++) { (btn('hacer') || q('[data-armar-accion^="opcion:"]')).click(); await wait(80); }
  btn('intento:l630').click(); await wait(500);
  if (!T.estadoArmado().intento || 'entrada_a' in A.est.hecho || !/No entra/.test(q('.armar__msg').textContent)) errs.push('la L6-30P en el L6-20R');
  if (document.documentElement.scrollWidth > innerWidth) errs.push('se sale de ancho: ' + document.documentElement.scrollWidth);
  // de vuelta al banco: su escena como estaba (sin multicontacto ni cables de más) y sus controles
  q('[data-modo="correr"]').click(); window.scrollTo(0, 0); await wait(1500);
  e = T.estadoArmado();
  const b = T.estadoEscena();
  if (T.armando || e.multi || e.mal.corriente_2 || e.mal.circuito_b || q('[data-correr]').offsetParent === null || !q('[data-armar]').hidden || !Object.values(b.visibles).some(Boolean)) errs.push('al volver al banco');
  return JSON.stringify({ ok: errs.length === 0, errs, vueltas, llamadas: m.llamadas, triangulos: m.triangulos });
})()`;

// «Los 6 casos»: cada caso con su falla propia y sus metas (el mismo panel de «Sírvelo»); con WebGL, la escena muestra
// las tarjetas de cada opción y no pasa de 250 llamadas de dibujo
const CASO_JS = `(async () => {
  const wait = (ms) => new Promise((r) => setTimeout(r, ms));
  const errs = [];
  for (let i = 0; i < 60 && !window.__servir; i++) await wait(100);
  const S = window.__servir;
  if (!S) return JSON.stringify({ ok: false, error: 'sin el panel' });
  const q = (s) => document.querySelector(s);
  const caso = '__CASO__', con3d = __TRES__;
  let T = null;
  if (con3d) {
    for (let i = 0; i < 60 && !window.__torre3d && !window.__torre3dError; i++) await wait(100);
    T = window.__torre3d;
    if (!T) return JSON.stringify({ ok: false, error: window.__torre3dError || 'sin escena' });
    await wait(400);
    const m = T.muestra();
    if (m.pintados < 0.03) errs.push('casi no pinta: ' + m.pintados);
    if (m.llamadas > 250) errs.push('llamadas de dibujo: ' + m.llamadas);
  }
  if (q('[data-correr]').offsetParent === null) errs.push('no se ve el panel');
  const clic = async (s) => { const b = q(s); if (!b) { errs.push('falta ' + s); return; } b.click(); await wait(120); };
  const frase = () => q('[data-s-frase]').textContent, bit = () => q('[data-s-bitacora]').textContent;
  const visibles = () => (T ? T.estadoServir().visibles.filter(Boolean).length : null);
  await clic('[data-s-vel="0"]');
  let metas = [];
  if (caso === 'clinica') {
    await clic('[data-s-opcion="A"]'); if (!/no cumple/.test(frase())) errs.push('A cumple: ' + frase());
    await clic('[data-s-opcion="D"]'); S.correr(60); if (!S.metas.includes('promesa')) errs.push('D no cumple la promesa');
    if (T && visibles() !== 2) errs.push('D no muestra 2 tarjetas');
    await clic('[data-s-accion="expediente"]'); S.correr(60); if (!S.metas.includes('expediente')) errs.push('el expediente no se lee: ' + bit().slice(0, 120));
    await clic('[data-s-accion="caer"]'); S.correr(30); if (!S.metas.includes('caida')) errs.push('la caída');
    metas = ['promesa', 'expediente', 'caida'];
  } else if (caso === 'fabrica') {
    await clic('[data-s-opcion="T"]'); if (!/Descartada/.test(frase()) || !S.metas.includes('descartada')) errs.push('la Thor: ' + frase());
    if (T && visibles() !== 0) errs.push('la Thor muestra tarjetas');
    await clic('[data-s-opcion="B"]'); S.correr(120); if (!S.metas.includes('promesa')) errs.push('B no cumple');
    await clic('[data-s-accion="calor"]'); S.correr(600); if (!S.metas.includes('calor') || !/el doble/.test(frase())) errs.push('el calor: ' + frase());
    await clic('[data-s-accion="calor"]');
    metas = ['descartada', 'promesa', 'calor'];
  } else if (caso === 'financiera') {
    if (!/Cabe en la noche/.test(frase())) errs.push('B un día normal: ' + frase());
    await clic('[data-s-dia="pico"]'); S.correr(30); if (!S.metas.includes('noche')) errs.push('el día pico con B');
    await clic('[data-s-opcion="A"]'); if (!/No cabe/.test(frase())) errs.push('A en el día pico: ' + frase());
    if (T && visibles() !== 2) errs.push('A no muestra 2 tarjetas');
    await clic('[data-s-opcion="B"]'); await clic('[data-s-dia="normal"]'); await clic('[data-s-accion="caer"]'); S.correr(30); if (!S.metas.includes('noche_caida')) errs.push('una de menos');
    metas = ['noche', 'noche_caida'];
  } else if (caso === 'gobierno') {
    await clic('[data-s-opcion="A"]'); await clic('[data-s-carga="ocho"]'); S.correr(330); if (!S.metas.includes('lenta')) errs.push('la L40S no se ve lenta');
    await clic('[data-s-opcion="B"]'); S.correr(330); if (!S.metas.includes('veinte')) errs.push('B no llega a 20');
    metas = ['lenta', 'veinte'];
  } else if (caso === 'saas') {
    await clic('[data-s-opcion="D"]'); S.correr(60); if (!S.metas.includes('promesa')) errs.push('D sin vecino');
    await clic('[data-s-vecino="golpe"]'); S.correr(60); if (!S.metas.includes('golpe') || !/vecino/.test(frase())) errs.push('de golpe: ' + frase());
    await clic('[data-s-vecino="t4"]'); S.correr(60); if (!S.metas.includes('vecino')) errs.push('con tope');
    await clic('[data-s-vecino="sin"]');
    metas = ['promesa', 'golpe', 'vecino'];
  }
  // las tres preguntas: la fila de la opción elegida se marca
  const fila = q('[data-cuentas-op].is-elegida');
  if (!fila || fila.dataset.cuentasOp !== S.est.opcion) errs.push('las cuentas no marcan la opción elegida');
  q('#retos').open = true;
  const n = q('[data-s-metas-n]').textContent;
  const m = T ? T.muestra() : null;
  if (m && m.llamadas > 250) errs.push('llamadas de dibujo al final: ' + m.llamadas);
  return JSON.stringify({ ok: errs.length === 0, errs, metas: S.metas, contador: n, llamadas: m ? m.llamadas : null });
})()`;

// «El servidor del despacho» (simulador 8): «Sírvelo» de punta a punta (cada falla y cada meta) y, con WebGL, la escena
const DESPACHO_JS = `(async () => {
  const wait = (ms) => new Promise((r) => setTimeout(r, ms));
  const errs = [];
  for (let i = 0; i < 60 && !window.__servir; i++) await wait(100);
  const S = window.__servir;
  if (!S) return JSON.stringify({ ok: false, error: 'sin el panel' });
  const q = (s) => document.querySelector(s);
  const con3d = __TRES__;
  let T = null, m0 = null;
  if (con3d) {
    for (let i = 0; i < 60 && !window.__torre3d && !window.__torre3dError; i++) await wait(100);
    T = window.__torre3d;
    if (!T) return JSON.stringify({ ok: false, error: window.__torre3dError || 'sin escena' });
    await wait(400);
    m0 = T.muestra();
    if (m0.pintados < 0.03) errs.push('casi no pinta: ' + m0.pintados);
    if (m0.llamadas > 250) errs.push('llamadas de dibujo: ' + m0.llamadas);
    if (T.vistaActual !== 'gpus') errs.push('no abre en la vista de las GPUs: ' + T.vistaActual);
    const e0 = T.estadoServir();
    if (e0.visibles.filter(Boolean).length !== 3) errs.push('la opción A no muestra 3 tarjetas: ' + JSON.stringify(e0.visibles));
    q('[data-modo="recorrer"]').click(); await wait(300);
    if (q('[data-lista]').offsetParent === null) errs.push('al recorrer no se ve la lista');
    for (const v of ['adentro', 'gpus']) { q('[data-vista="' + v + '"]').click(); await wait(850); if (T.vistaActual !== v) errs.push('vista ' + v); }
    q('[data-modo="correr"]').click(); await wait(300);
  }
  if (q('[data-correr]').offsetParent === null) errs.push('no se ve el panel');
  const clic = async (s) => { const b = q(s); if (!b) { errs.push('falta ' + s); return; } b.click(); await wait(120); };
  const lect = (k) => q('[data-s-lect="' + k + '"] [data-valor]').textContent;
  const bit = () => q('[data-s-bitacora]').textContent;
  await clic('[data-s-vel="0"]');
  // A al azar en la hora pico: el p95 de la tabla y su piso
  await clic('[data-s-opcion="A"]'); await clic('[data-s-reparto="azar"]'); await clic('[data-s-carga="pico"]');
  if (!/4\\.24/.test(lect('p95')) || !/no cumple/.test(q('[data-s-frase]').textContent)) errs.push('A al azar: ' + lect('p95'));
  if (q('[data-s-gpus]').querySelectorAll('.sgpu').length !== 3) errs.push('A no pinta 3 GPUs');
  // D por turno: cumple la promesa
  await clic('[data-s-opcion="D"]'); await clic('[data-s-reparto="turno"]');
  if (!/1\\.77/.test(lect('p95')) || !S.metas.includes('promesa')) errs.push('D por turno: ' + lect('p95'));
  if (T) { const e = T.estadoServir(); if (e.visibles.filter(Boolean).length !== 2) errs.push('D no muestra 2 tarjetas'); }
  // se cae la GPU 1: aguanta por Little, el p95 sube
  await clic('[data-s-accion="caer"]');
  if (!/4\\.06/.test(lect('p95')) || !S.metas.includes('caida')) errs.push('la caída en D: ' + lect('p95') + ' ' + lect('cap'));
  if (!/Se cae la GPU 1/.test(bit())) errs.push('la bitácora no anota la caída');
  if (T) { const e = T.estadoServir(); if (!e.brillos.includes('#d93a3a')) errs.push('la escena no marca la GPU caída: ' + JSON.stringify(e.brillos)); }
  await clic('[data-s-accion="caer"]');
  // la novena: 9 a la vez en una sola L40S
  await clic('[data-s-opcion="P"]'); await clic('[data-s-carga="nueve"]');
  S.correr(300);
  if (!S.metas.includes('novena') || !/espera en la fila/.test(bit())) errs.push('la novena no espera');
  // la memoria recortada: preemption
  await clic('[data-s-carga="ocho"]'); await clic('[data-s-memoria="recortada"]');
  const u = S.correr(300);
  if (!S.metas.includes('preempt') || !u.preempts || !/Preemption/.test(q('[data-s-frase]').textContent)) errs.push('sin preemption con la memoria recortada: ' + JSON.stringify(u));
  // el contexto largo con la memoria recortada: vLLM no arranca
  await clic('[data-s-contexto="largo"]');
  if (!window.__servirUltimo.noArranca || !/no arranca/.test(q('[data-s-frase]').textContent)) errs.push('no avisa que vLLM no arranca');
  // el expediente: rechazado con el contexto de la ficha, y leído con el largo
  await clic('[data-s-memoria="ficha"]'); await clic('[data-s-contexto="ficha"]'); await clic('[data-s-opcion="A"]'); await clic('[data-s-carga="pico"]');
  await clic('[data-s-accion="expediente"]');
  if (!/Error 400/.test(bit())) errs.push('el expediente no se rechaza');
  await clic('[data-s-vel="0"]'); await clic('[data-s-contexto="largo"]'); await clic('[data-s-accion="expediente"]'); await clic('[data-s-vel="0"]');
  S.correr(60);
  if (!S.metas.includes('expediente') || !/terminó de leerse/.test(bit())) errs.push('el expediente no se lee');
  // 20 tokens/s para cada quien: D por turno, 8 a la vez, la ventana completa
  await clic('[data-s-contexto="ficha"]'); await clic('[data-s-opcion="D"]'); await clic('[data-s-reparto="turno"]'); await clic('[data-s-carga="ocho"]');
  const w = S.correr(320);
  if (!S.metas.includes('veinte')) errs.push('la meta de velocidad: ' + JSON.stringify(w));
  // la apuesta
  q('#retos').open = true;
  await clic('[data-s-apuesta="no"]');
  if (q('[data-s-apuesta-res]').hidden || !/Bien/.test(q('[data-s-apuesta-v]').textContent)) errs.push('apuesta');
  if (!/6 de 6/.test(q('[data-s-metas-n]').textContent)) errs.push('metas: ' + q('[data-s-metas-n]').textContent);
  const m = T ? T.muestra() : null;
  if (m && m.llamadas > 250) errs.push('llamadas de dibujo al final: ' + m.llamadas);
  return JSON.stringify({ ok: errs.length === 0, errs, metas: S.metas, llamadas: m ? m.llamadas : null, triangulos: m ? m.triangulos : null });
})()`;

// «El cuarto» (simulador 9): «Pásale el fin de semana» de punta a punta (cada falla y cada meta) y, con WebGL, la escena
const CUARTO_JS = `(async () => {
  const wait = (ms) => new Promise((r) => setTimeout(r, ms));
  const errs = [];
  for (let i = 0; i < 60 && !window.__cuarto; i++) await wait(100);
  const S = window.__cuarto;
  if (!S) return JSON.stringify({ ok: false, error: 'sin el panel' });
  const q = (s) => document.querySelector(s);
  const con3d = __TRES__;
  let T = null, m0 = null;
  if (con3d) {
    for (let i = 0; i < 60 && !window.__torre3d && !window.__torre3dError; i++) await wait(100);
    T = window.__torre3d;
    if (!T) return JSON.stringify({ ok: false, error: window.__torre3dError || 'sin escena' });
    await wait(400);
    m0 = T.muestra();
    if (m0.pintados < 0.03) errs.push('casi no pinta: ' + m0.pintados);
    if (m0.llamadas > 250) errs.push('llamadas de dibujo: ' + m0.llamadas);
    if (T.vistaActual !== 'cuarto') errs.push('no abre en la vista del cuarto: ' + T.vistaActual);
    q('[data-modo="recorrer"]').click(); await wait(300);
    if (q('[data-lista]').offsetParent === null) errs.push('al recorrer no se ve la lista');
    for (const v of ['aire', 'ups', 'cuarto']) { q('[data-vista="' + v + '"]').click(); await wait(850); if (T.vistaActual !== v) errs.push('vista ' + v); }
    q('[data-modo="correr"]').click(); await wait(300);
  }
  if (q('[data-correr]').offsetParent === null) errs.push('no se ve el panel');
  const clic = async (s) => { const b = q(s); if (!b) { errs.push('falta ' + s); return; } b.click(); await wait(120); };
  const lect = (k) => q('[data-c-lect="' + k + '"] [data-valor]').textContent;
  const bit = () => q('[data-c-bitacora]').textContent;
  const casilla = async (k, v) => { const c = q('[data-c-' + k + ']'); if (c.checked !== v) { c.click(); await wait(80); } };
  await clic('[data-c-vel="0"]');
  // el aire del edificio, sin sensor: a las 19:00 se apaga, sube y puede haber throttling sin que nadie se entere
  await casilla('sensor', false); await clic('[data-c-servidor="leccion"]'); await clic('[data-c-carga="pico"]'); await clic('[data-c-aire="edificio"]');
  let u = S.correr(3600 + 600);
  if (u.throttling !== 'posible' || !/nadie se entera/.test(bit()) || !S.metas.includes('silencio')) errs.push('el throttling silencioso: ' + JSON.stringify({ th: u.throttling, temp: u.temp }));
  if (!/Se apaga el aire del edificio/.test(bit())) errs.push('la bitácora no anota el aire del edificio');
  if (T) { const e = T.estadoCuarto(); if (e.minis.some(Boolean) || e.sensor !== '#ff3b30') errs.push('la escena con el aire del edificio: ' + JSON.stringify(e)); }
  // dos minisplits, uno descompuesto: llega al lunes (el fin de semana y N+1)
  await casilla('sensor', true); await clic('[data-c-aire="dos"]'); await clic('[data-c-accion="roto"]');
  u = S.correr(70 * 3600);
  if (!u.fin || !S.metas.includes('finde') || !S.metas.includes('n1') || !/Lunes/.test(q('[data-c-frase]').textContent)) errs.push('el fin de semana con N+1: ' + JSON.stringify({ fin: u.fin, max: u.max, metas: S.metas }));
  if (T) { const e = T.estadoCuarto(); if (!e.minis.every(Boolean)) errs.push('la escena no muestra los dos minisplits'); }
  // el apagón con el UPS y su cable de señal: se apaga bien
  await clic('[data-c-ups="senal"]'); await clic('[data-c-accion="luz"]'); await clic('[data-c-vel="0"]');
  if (!/en batería/.test(q('[data-c-lect="ups"] [data-meta]').textContent)) errs.push('el UPS no dice que está en batería');
  if (T) { const e = T.estadoCuarto(); if (!e.ups || !e.senal) errs.push('la escena no muestra el UPS con su señal: ' + JSON.stringify(e)); }
  u = S.correr(2 * 3600);
  if (u.servidor !== 'apagado_bien' || !S.metas.includes('bien') || !/en orden/.test(bit())) errs.push('el apagado bien: ' + u.servidor);
  // sin cable de señal: de golpe
  await clic('[data-c-ups="sin_senal"]'); await clic('[data-c-accion="luz"]'); await clic('[data-c-vel="0"]');
  u = S.correr(2 * 3600);
  if (u.servidor !== 'golpe' || !S.metas.includes('golpe') || !/de golpe/.test(bit())) errs.push('de golpe: ' + u.servidor);
  // la BMC: con IP pública la encuentran; en su VLAN, no
  await clic('[data-c-bmc="internet"]'); await clic('[data-c-accion="escanear"]');
  if (!/encuentra (el|la) de este servidor/.test(bit()) || S.metas.includes('vlan')) errs.push('la BMC expuesta');
  if (T) { const e = T.estadoCuarto(); if (e.bmc !== '#d8342c') errs.push('la escena no pinta la BMC expuesta: ' + e.bmc); }
  await clic('[data-c-bmc="vlan"]'); await clic('[data-c-accion="escanear"]');
  if (!/no encuentra/.test(bit()) || !S.metas.includes('vlan')) errs.push('la BMC en su VLAN');
  // la apuesta
  q('#retos').open = true;
  await clic('[data-c-apuesta="minutos"]');
  if (q('[data-c-apuesta-res]').hidden || !/Bien/.test(q('[data-c-apuesta-v]').textContent)) errs.push('apuesta');
  if (!/6 de 6/.test(q('[data-c-metas-n]').textContent)) errs.push('metas: ' + q('[data-c-metas-n]').textContent);
  // el reloj corre de verdad
  await clic('[data-c-accion="otra"]'); await clic('[data-c-vel="3600"]'); await wait(1200); await clic('[data-c-vel="0"]');
  if (!(window.__cuartoUltimo.t > 600)) errs.push('el reloj no avanza: ' + window.__cuartoUltimo.t);
  const m = T ? T.muestra() : null;
  if (m && m.llamadas > 250) errs.push('llamadas de dibujo al final: ' + m.llamadas);
  return JSON.stringify({ ok: errs.length === 0, errs, metas: S.metas, llamadas: m ? m.llamadas : null, triangulos: m ? m.triangulos : null });
})()`;

// «¿Qué servidor necesito?» (fase 2 de la calculadora): ya cargada, el resultado de los típicos está; cambiar una respuesta
// recalcula (en el Worker) y la escribe en la URL; un enlace con respuestas las restaura; la tarea cambia los típicos
// de las comunes (documentos: los de la clínica); «Imprimir» pone la memoria de cálculo como título del documento.
const CALC_JS = `(async () => {
  const wait = (ms) => new Promise((r) => setTimeout(r, ms));
  const q = (s) => document.querySelector(s);
  const errs = [];
  const listo = async () => { await wait(450); for (let i = 0; i < 120 && q('#calc-res').getAttribute('aria-busy'); i++) await wait(100); return !q('#calc-res').getAttribute('aria-busy'); };
  const tit = () => (q('.res__t') || {}).textContent || '';
  const en = location.pathname.startsWith('/en/');
  const desdeUrl = new URLSearchParams(location.search).get('personas');
  if (!(await listo())) errs.push('no terminó de calcular');
  // solo se ve el bloque de la tarea elegida (el display: flex de .cq-tarea le ganaba a [hidden] y salían las 9)
  const vistos = [...document.querySelectorAll('.cq-tarea')].filter((b) => b.getBoundingClientRect().height > 0).map((b) => b.dataset.tarea);
  if (vistos.length !== 1) errs.push('se ven las preguntas de varias tareas: ' + vistos.join(' '));
  if (desdeUrl) {
    const el = q('.cq-tarea[data-tarea="rag"] [name="personas"]');
    if (!q('input[name="tarea"][value="rag"]').checked || !el || el.value !== desdeUrl || q('.cq-tarea[data-tarea="rag"]').hidden) errs.push('el enlace no restauró la tarea o las personas');
    if (!q('[data-cuenta="rag_indice"]')) errs.push('el resultado no es el de RAG (sin la cuenta del índice)');
    return JSON.stringify({ ok: errs.length === 0, errs, titulo: tit() });
  }
  const antes = tit();
  if (!/\\S/.test(antes) || !q('[data-cuenta="ttft"]') || !q('.memoria__pie, .tabla--resp')) errs.push('falta el resultado, la cuenta del TTFT o la memoria');
  // más personas: recalcula y va a la URL
  const p = q('.cq-tarea[data-tarea="chat"] [name="personas"]');
  p.value = '4000'; p.dispatchEvent(new Event('input', { bubbles: true }));
  if (!(await listo())) errs.push('no recalculó');
  if (!/personas=4000/.test(location.search)) errs.push('la URL no lleva la respuesta: ' + location.search);
  const grande = tit();
  if (grande === antes) errs.push('el escalón no cambió con 4000 personas: ' + grande);
  // documentos: el modelo y la meta de la clínica
  q('input[name="tarea"][value="documentos"]').click();
  if (!(await listo())) errs.push('documentos no terminó');
  const tt = q('[name="ttft_meta"]'), md = q('[name="modelo"]');
  if (tt.value !== tt.dataset.tipico || md.value !== 'qwen27' || tt.closest('.cq').querySelector('.cq__t[data-tip="documentos"]').hidden) errs.push('los típicos de documentos no son los de la clínica: ' + tt.value + ' ' + md.value);
  if (!/tarea=documentos/.test(location.search) || /ttft_meta|modelo/.test(location.search)) errs.push('la URL de documentos: ' + location.search);
  // visión (fase 3): ya no es «próximamente»; esconde las preguntas del LLM, trae sus cuentas y no tiene botón de simulador
  q('input[name="tarea"][value="vision"]').click();
  if (!(await listo())) errs.push('visión no terminó');
  const vis = { titulo: tit(), dec: !!q('[data-cuenta="v_decod"]'), lat: !!q('[data-cuenta="v_latencia"]'), ttftOculta: q('[name="ttft_meta"]').closest('.cq').hidden, camaras: !!q('.cq-tarea[data-tarea="vision"] [name="camaras"]'), botones: document.querySelectorAll('#calc-res a.btn[href*="/simuladores/"]').length, aVision: !!q('#calc-res a.btn[href*="/simuladores/vision/?camaras="]') };
  if (!vis.dec || !vis.lat || !vis.ttftOculta || !vis.camaras || vis.botones !== 1 || !vis.aVision || !/tarea=vision/.test(location.search) || !/\\S/.test(vis.titulo)) errs.push('visión: ' + JSON.stringify(vis) + ' ' + location.search);
  // restaurar vuelve al chat del despacho
  q('[data-calc="restaurar"]').click();
  if (!(await listo())) errs.push('restaurar no terminó');
  if (location.search || tit() !== antes || md.value !== 'qwen32') errs.push('restaurar no volvió a los típicos: ' + location.search + ' ' + tit());
  // imprimir: el título del documento es la memoria de cálculo (el nombre del PDF), y vuelve
  let titDoc = '';
  window.print = () => { titDoc = document.title; };
  const antesT = document.title;
  q('[data-calc="imprimir"]').click();
  if (!new RegExp(en ? '^Calculation report' : '^Memoria de cálculo').test(titDoc) || document.title !== antesT) errs.push('el título al imprimir: ' + titDoc);
  return JSON.stringify({ ok: errs.length === 0, errs, antes, grande, titDoc, vis });
})()`;

function run(args, js) {
  return new Promise((resolve) => {
    const ch = spawn('node', [BC, ...args, ...(js ? ['--eval', js] : [])]);
    let out = '', err = '';
    ch.stdout.on('data', (d) => { out += d; });
    ch.stderr.on('data', (d) => { err += d; });
    const timer = setTimeout(() => ch.kill('SIGKILL'), 180000);
    ch.on('close', (code) => {
      clearTimeout(timer);
      const errores = out.split('\n').filter((l) => /^\[(exception|console\.error)\]/i.test(l));
      if (!js) { resolve({ code, errores }); return; }
      const line = out.split('\n').find((l) => l.startsWith('[eval] '));
      if (!line) { console.error(out.slice(-600), err.slice(-400)); resolve(null); return; }
      const v = JSON.parse(JSON.parse(line.slice(7)));
      if (errores.length) v.erroresConsola = errores;
      resolve(v);
    });
  });
}

// «Ármalo a mano»: «Antes de empezar» se ve, cabe y va arriba de los pasos; «Ármala» lleva a ella desde el primer paso
const MANO_JS = `(async () => {
  const wait = (ms) => new Promise((r) => setTimeout(r, ms));
  const errs = [];
  const s = document.getElementById('antes-de-empezar');
  if (!s) return JSON.stringify({ ok: false, errs: ['no está la sección'] });
  s.scrollIntoView({ block: 'start' }); await wait(400);
  const cw = document.documentElement.clientWidth, r = s.getBoundingClientRect();
  if (r.height < 200 || r.left < -0.5 || r.right > cw + 0.5) errs.push('la sección: ' + JSON.stringify({ l: r.left, r: r.right, h: r.height, cw }));
  const anchos = [...s.querySelectorAll('*')].filter((el) => { const q = el.getBoundingClientRect(); return q.width && (q.right > cw + 0.5 || q.left < -0.5); }).length;
  if (anchos) errs.push(anchos + ' cosas se salen de ancho');
  const barra = document.querySelector('.barra'), tapa = barra ? barra.getBoundingClientRect().bottom : 0, h2 = s.querySelector('h2').getBoundingClientRect();
  if (h2.top < tapa - 0.5) errs.push('la barra tapa el título: ' + h2.top + ' < ' + tapa);
  const datos = s.querySelectorAll('.antes__datos > div').length, lis = s.querySelectorAll('.antes__lista li').length, manuales = s.querySelectorAll('.antes__manda a[href^="https:"]').length;
  if (datos !== 3 || lis < 4 || !manuales) errs.push('datos ' + datos + ', herramientas y cuidados ' + lis + ', manuales ' + manuales);
  const pasos = document.querySelector('ol.pasos-lista');   // (la lista de los pasos; Visión trae antes otra .pasos-lista, la de sus fallas)
  if (!pasos || !(s.compareDocumentPosition(pasos) & Node.DOCUMENT_POSITION_FOLLOWING)) errs.push('no va arriba de los pasos');
  // «Ármala» (si hay 3D): el primer paso lleva a «Antes de empezar»
  window.scrollTo(0, 0); await wait(1200);
  const b = document.querySelector('[data-modo="armar"]');
  let ir = null;
  if (b && !b.closest('[hidden]')) { b.click(); await wait(600); const a = document.querySelector('[data-armar] a[href="#antes-de-empezar"]'); ir = !!a; if (!a) errs.push('«Ármala» no lleva a «Antes de empezar»'); }
  return JSON.stringify({ ok: errs.length === 0, errs, datos, lis, manuales, ir });
})()`;

let bad = 0;
const marca = (ok) => { if (!ok) bad++; return ok ? 'ok ' : 'MAL'; };
const VIEWS = [['375', ['--width', '375', '--height', '812', '--mobile', '--light']], ['768', ['--width', '768', '--height', '1024', '--light']], ['1024', ['--width', '1024', '--height', '1366', '--light']],
  ['375 oscuro', ['--width', '375', '--height', '812', '--mobile', '--dark']], ['768 oscuro', ['--width', '768', '--height', '1024', '--dark']], ['1024 oscuro', ['--width', '1024', '--height', '1366', '--dark']]].map(([l, a]) => [l, ['--webgl', ...a]]);
for (const p of CASOS) for (const [label, args] of [['375', ['--webgl', '--width', '375', '--height', '812', '--mobile', '--light']], ['1440 oscuro', ['--webgl', '--width', '1440', '--height', '900', '--dark']]]) {
  if (!quiero('casos')) continue;
  const v = await run(['--url', BASE + p, '--wait', '1500', ...args], OVERFLOW);
  const ok = v && v.a.wide === 0 && v.b.wide === 0 && v.a.scrollWidth <= v.a.innerWidth && v.b.scrollWidth <= v.b.innerWidth && !v.erroresConsola;
  console.log(`${marca(ok)} ${p.padEnd(28)} ${label.padEnd(11)} ${v ? `ancho ${v.a.scrollWidth}/${v.a.innerWidth}, abierto ${v.b.scrollWidth}/${v.b.innerWidth}${v.b.wide ? ' · ' + v.b.sample.join(' ') : ''}${v.erroresConsola ? ' · ' + v.erroresConsola.join(' ') : ''}` : 'sin resultado'}`);
  if (SHOT) await run(['--url', BASE + p, '--wait', '1500', ...args, '--shot', join(SHOT, `${p.split('/').filter(Boolean).pop()}-${label.replace(' ', '-')}.png`), '--full']);
}
for (const c of ['clinica', 'fabrica', 'financiera', 'gobierno', 'saas']) for (const [label, args, tres] of [['375', ['--width', '375', '--height', '812', '--mobile', '--light', '--webgl'], true], ['1440 oscuro', ['--width', '1440', '--height', '900', '--dark', '--webgl'], true], ['sin WebGL', ['--width', '1024', '--height', '900', '--light'], false]]) {
  if (!quiero('casos')) continue;
  const p = `/simuladores/caso-${c}/`;
  const v = await run(['--url', BASE + p, '--wait', '1500', ...args, ...(SHOT ? ['--shot', join(SHOT, `caso-${c}-${label.replace(' ', '-')}.png`)] : [])], CASO_JS.replace('__CASO__', c).replace('__TRES__', String(tres)));
  console.log(`${marca(v && v.ok && !v.erroresConsola)} ${p.padEnd(28)} ${label.padEnd(11)} ${JSON.stringify(v)}`);
}
if (quiero('casos')) {
  // sin JavaScript: el índice enlaza los seis, y cada caso trae sus tres preguntas, sus tablas y lo explicado desde cero
  const ind = readFileSync(join(DIST, 'casos', 'index.html'), 'utf8');
  const okI = (ind.match(/<li class="caso-t">/g) || []).length === 6 && /href="\/simuladores\/servidor-despacho\/"/.test(ind) && readFileSync(join(DIST, 'index.html'), 'utf8').includes('href="/casos/"');
  console.log(`${marca(okI)} /casos/                      sin JS      el índice con los 6 casos (el despacho va al simulador 8) y la portada lo enlaza`);
  for (const c of ['clinica', 'fabrica', 'financiera', 'gobierno', 'saas']) {
    const html = readFileSync(join(DIST, 'simuladores', `caso-${c}`, 'index.html'), 'utf8');
    const cuentas = (html.split('tabla--cuentas')[1] || '').split('</table>')[0];
    const ok = (cuentas.match(/<tr data-cuentas-op=/g) || []).length >= 2 && (html.match(/<h3>¿/g) || []).length === 3 && /id="desde-cero"/.test(html) && /avisos-lista/.test(html) && /class="il"/.test(html) && (html.match(/data-elegir="pieza:/g) || []).length === 24 && !/data-armar/.test(html) && (c === 'financiera' ? /id="la-noche"/.test(html) && !/id="el-p95"/.test(html) : /id="el-p95"/.test(html)) && !/\{[a-z0-9_]+\}/.test(html.replace(/<script[\s\S]*?<\/script>/g, ''));
    console.log(`${marca(ok)} ${`/simuladores/caso-${c}/`.padEnd(28)} sin JS      las tres preguntas con su tabla, ${c === 'financiera' ? 'las horas de la noche' : 'la tabla del p95'}, lo explicado desde cero, «Lo que es aproximado» y las 24 piezas del rack, sin marcadores sueltos`);
  }
}
for (const p of PAGES) for (const [label, args] of VIEWS) {
  if (!quiero(p === TORRE ? 'torre' : p === RACK ? 'rack' : p === JETSON ? 'jetson' : p === COMPU || p === UNIFICADA ? 'compu' : p === ENCHUFALO ? 'enchufalo' : p === DESPACHO ? 'despacho' : p === CUARTO ? 'cuarto' : p === WORKSTATION ? 'workstation' : p === ESCALA ? 'escala' : p === FILA ? 'fila' : p === DGX ? 'dgx' : p === GIGANTE ? 'gigante' : p === CALC ? 'calc' : p === MODELO ? 'modelo' : 'base')) continue;
  const v = await run(['--url', BASE + p, '--wait', '1500', ...args], OVERFLOW);
  const ok = v && v.a.wide === 0 && v.b.wide === 0 && v.a.scrollWidth <= v.a.innerWidth && v.b.scrollWidth <= v.b.innerWidth && !v.erroresConsola;
  console.log(`${marca(ok)} ${p.padEnd(28)} ${label.padEnd(11)} ${v ? `ancho ${v.a.scrollWidth}/${v.a.innerWidth}, abierto ${v.b.scrollWidth}/${v.b.innerWidth}${v.b.wide ? ' · ' + v.b.sample.join(' ') : ''}${v.erroresConsola ? ' · ' + v.erroresConsola.join(' ') : ''}` : 'sin resultado'}`);
  if (SHOT) await run(['--url', BASE + p, '--wait', '1500', ...args, '--shot', join(SHOT, `${p === '/' ? 'portada' : 'simulador'}-${label.replace(' ', '-')}.png`), '--full']);
}
for (const p of PAGES_VISION) for (const [label, args] of [['1440', ['--webgl', '--width', '1440', '--height', '900']], ['1024', ['--webgl', '--width', '1024', '--height', '768']], ['375', ['--webgl', '--width', '375', '--height', '812', '--mobile']]]) {
  if (!quiero('industrial')) continue;
  const v = await run(['--url', BASE + p, '--wait', '1200', ...args], OVERFLOW), ok = v && v.a.scrollWidth <= v.a.innerWidth && v.b.scrollWidth <= v.b.innerWidth && !v.erroresConsola;
  console.log(`${marca(ok)} ${p.padEnd(36)} ${label.padEnd(5)} ${v ? `ancho ${v.b.scrollWidth}/${v.b.innerWidth}${v.erroresConsola ? ' · ' + v.erroresConsola.join(' ') : ''}` : 'sin resultado'}`);
}
for (const p of PAGES) {
  if (!quiero('base')) continue;
  const v = await run(['--url', BASE + p, '--wait', '1200', '--width', '375', '--height', '812', '--mobile', '--dark'], THEME);
  console.log(`${marca(v && v.ok)} ${p.padEnd(28)} tema        ${JSON.stringify(v)}`);
  const g = await run(['--url', BASE + p, '--wait', '1200', '--width', '375', '--height', '812', '--mobile', '--light'], GLOBO);
  console.log(`${marca(g && g.ok)} ${p.padEnd(28)} globo       ${JSON.stringify(g)}`);
}
for (const [label, args] of [['375', ['--width', '375', '--height', '812', '--mobile', '--light']], ['1024 oscuro', ['--width', '1024', '--height', '900', '--dark']]]) {
  if (!quiero('base')) continue;
  const v = await run(['--url', BASE + RETO, '--wait', '1500', ...args, ...(SHOT ? ['--shot', join(SHOT, `simulador-2d-${label.replace(' ', '-')}.png`)] : [])], RETO_JS);
  console.log(`${marca(v && v.ok)} ${RETO.padEnd(28)} en vivo 2D ${label.padEnd(11)} ${JSON.stringify(v)}`);
}
for (const [label, args] of [['375', ['--width', '375', '--height', '812', '--mobile', '--light']], ['768 oscuro', ['--width', '768', '--height', '1024', '--dark']], ['1024', ['--width', '1024', '--height', '900', '--light']]]) {
  if (!quiero('base')) continue;
  const v = await run(['--url', BASE + RETO, '--wait', '1500', '--webgl', ...args, ...(SHOT ? ['--shot', join(SHOT, `simulador-3d-${label.replace(' ', '-')}.png`)] : [])], ESCENA);
  console.log(`${marca(v && v.ok && !v.erroresConsola)} ${RETO.padEnd(28)} escena 3D ${label.padEnd(11)} ${JSON.stringify(v)}`);
}
for (const [label, args] of [['375', ['--width', '375', '--height', '812', '--mobile', '--light']], ['1024 oscuro', ['--width', '1024', '--height', '900', '--dark']], ['1440', ['--width', '1440', '--height', '900', '--light']]]) {
  if (!quiero('torre')) continue;
  const v = await run(['--url', BASE + TORRE, '--wait', '1500', '--webgl', ...args, ...(SHOT ? ['--shot', join(SHOT, `torre-3d-${label.replace(' ', '-')}.png`)] : [])], TORRE_JS);
  console.log(`${marca(v && v.ok && !v.erroresConsola)} ${TORRE.padEnd(28)} escena 3D ${label.padEnd(11)} ${JSON.stringify(v)}`);
}
for (const [label, args] of [['375', ['--width', '375', '--height', '812', '--mobile', '--light']], ['1440 oscuro', ['--width', '1440', '--height', '900', '--dark']]]) {
  if (!quiero('torre')) continue;
  const v = await run(['--url', BASE + TORRE, '--wait', '1500', '--webgl', ...args, ...(SHOT ? ['--shot', join(SHOT, `torre-armar-${label.replace(' ', '-')}.png`)] : [])], ARMAR_JS);
  console.log(`${marca(v && v.ok && !v.erroresConsola)} ${TORRE.padEnd(28)} Ármala ${label.padEnd(11)} ${JSON.stringify(v)}`);
}
const COMPRAS_JS = `(async () => {
  const wait = (ms) => new Promise((r) => setTimeout(r, ms));
  const errs = [];
  const s = document.getElementById('lo-que-necesitas');
  if (!s) return JSON.stringify({ ok: false, errs: ['no está la sección'] });
  const d = s.querySelector('details');
  if (!d || d.open) errs.push('no viene plegada');
  if (d) d.open = true;
  s.scrollIntoView({ block: 'start' }); await wait(400);
  const cw = document.documentElement.clientWidth, r = s.getBoundingClientRect();
  if (r.left < -0.5 || r.right > cw + 0.5) errs.push('la sección: ' + JSON.stringify({ l: r.left, r: r.right, cw }));
  const anchos = [...s.querySelectorAll('*')].filter((el) => { const q = el.getBoundingClientRect(); return q.width && (q.right > cw + 0.5 || q.left < -0.5); }).length;
  if (anchos) errs.push(anchos + ' cosas se salen de ancho');
  const barra = document.querySelector('.barra'), tapa = barra ? barra.getBoundingClientRect().bottom : 0, h2 = s.querySelector('h2').getBoundingClientRect();
  if (h2.top < tapa - 0.5) errs.push('la barra tapa el título: ' + h2.top + ' < ' + tapa);
  const filas = s.querySelectorAll('.compras__fila').length, vistas = [...s.querySelectorAll('.compras__fila')].filter((li) => li.getBoundingClientRect().height > 20).length;
  if (!filas || vistas !== filas) errs.push('filas ' + filas + ', se ven ' + vistas);
  const botones = s.querySelectorAll('a[rel~="sponsored"], .compras__ir, .compras__comision').length;
  if (botones) errs.push(botones + ' botones o comisiones sin links');
  const pasos = document.querySelector('ol.pasos-lista');
  if (pasos && !(pasos.compareDocumentPosition(s) & Node.DOCUMENT_POSITION_FOLLOWING)) errs.push('no va después de los pasos');
  return JSON.stringify({ ok: errs.length === 0, errs, filas });
})()`;
const COMPRAS_P = [JETSON, COMPU, TORRE, RACK, ENCHUFALO, VISION];   // (fase 3: la lista de piezas)
for (const p of [...COMPRAS_P, ...COMPRAS_P.map((x) => `/en${x}`)]) for (const [label, args] of [['375', ['--width', '375', '--height', '812', '--mobile', '--light']], ['1024 oscuro', ['--width', '1024', '--height', '900', '--dark']], ['1440', ['--width', '1440', '--height', '900', '--light']]]) {
  if (!quiero('compras')) continue;
  const v = await run(['--url', BASE + p, '--wait', '1500', '--webgl', ...args, ...(SHOT ? ['--shot', join(SHOT, `compras-${p.split('/').filter(Boolean).join('-')}-${label.replace(' ', '-')}.png`)] : [])], COMPRAS_JS);
  console.log(`${marca(v && v.ok && !v.erroresConsola)} ${p.padEnd(28)} compras ${label.padEnd(11)} ${JSON.stringify(v)}`);
}
if (quiero('compras')) for (const p of [...COMPRAS_P, ...COMPRAS_P.map((x) => `/en${x}`)]) {
  // sin JavaScript: la lista en el HTML, plegada, después de los pasos (o de la tabla de cables), sin links de compra
  const html = readFileSync(join(DIST, p.slice(1), 'index.html'), 'utf8');
  const i = html.indexOf('id="lo-que-necesitas"'), j = html.indexOf('<ol class="pasos-lista">'), k = html.indexOf('aria-labelledby="cb-t"');
  const ok = i > 0 && (j > 0 ? j < i : k < i) && /<details class="tarjeta plegable compras__plegable">/.test(html) && !/rel="sponsored/.test(html) && (html.slice(i).match(/class="compras__fila"/g) || []).length > 3;
  console.log(`${marca(ok)} ${p.padEnd(28)} sin JS      la lista de piezas en el HTML, plegada, después de los pasos, sin links de compra`);
}
// «Ármalo a mano», fase 4: la hoja para imprimir
const HOJA_JS = `(async () => {
  const wait = (ms) => new Promise((r) => setTimeout(r, ms));
  const errs = [];
  const h = document.querySelector('.hoja');
  if (!h) return JSON.stringify({ ok: false, errs: ['no está la hoja'] });
  const cw = document.documentElement.clientWidth;
  if (document.documentElement.scrollWidth > innerWidth) errs.push('la página se sale de ancho: ' + document.documentElement.scrollWidth);
  const anchos = [...h.querySelectorAll('*')].filter((el) => { const q = el.getBoundingClientRect(); return q.width && (q.right > cw + 0.5 || q.left < -0.5); }).map((el) => el.className).slice(0, 3);
  if (anchos.length) errs.push('se salen de ancho: ' + anchos.join(' '));
  const pasos = h.querySelectorAll('.hoja__paso').length, cajas = h.querySelectorAll('.hoja__paso input.hoja__caja[type=checkbox]').length;
  if (!pasos || cajas !== pasos) errs.push('pasos ' + pasos + ', casillas ' + cajas);
  if (h.querySelectorAll('.hoja__item[data-fila] input.hoja__caja').length < 3) errs.push('la lista de piezas sin casillas');
  const c = h.querySelector('.hoja__paso input'); c.scrollIntoView({ block: 'center' }); await wait(100); c.click();
  if (!c.checked) errs.push('palomear no funciona');
  const b = h.querySelector('[data-imprimir]');
  let imprimio = false; window.print = () => { imprimio = true; };
  if (!b || b.hidden || !b.getBoundingClientRect().width) errs.push('el botón «Imprimir la hoja» no se ve con JavaScript'); else { b.click(); if (!imprimio) errs.push('el botón no imprime'); }
  return JSON.stringify({ ok: errs.length === 0, errs, pasos });
})()`;
const HOJAS = [TORRE, RACK, JETSON, ENCHUFALO, VISION, COMPU];
const PASOS_HOJA = { [TORRE]: 25, [RACK]: 32, [JETSON]: 10, [ENCHUFALO]: 12, [VISION]: 11, [COMPU]: 17 };   // (los pasos del camino bueno; Enchúfalo, a 220 V)
for (const p of [...HOJAS, ...HOJAS.map((x) => `/en${x}`)]) for (const [label, args] of [['375', ['--width', '375', '--height', '812', '--mobile', '--light']], ['1024 oscuro', ['--width', '1024', '--height', '900', '--dark']], ['1440', ['--width', '1440', '--height', '900', '--light']]]) {
  if (!quiero('hoja')) continue;
  const v = await run(['--url', `${BASE}${p}hoja/`, '--wait', '800', ...args, ...(SHOT ? ['--shot', join(SHOT, `hoja-${p.split('/').filter(Boolean).join('-')}-${label.replace(' ', '-')}.png`), '--full'] : [])], HOJA_JS);
  const ok = v && v.ok && !v.erroresConsola && v.pasos === PASOS_HOJA[p.replace(/^\/en/, '')];
  console.log(`${marca(ok)} ${(p + 'hoja/').padEnd(33)} ${label.padEnd(11)} ${JSON.stringify(v)}`);
}
if (quiero('hoja')) {
  // en papel: Chrome imprime cada hoja a PDF y PDFKit (macOS) da el texto de cada página
  const { mkdtempSync, rmSync } = await import('node:fs');
  const { tmpdir } = await import('node:os');
  const CHROME = process.env.CHROME_PATH || '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome';
  const swift = await new Promise((r) => { const ch = spawn('swift', ['--version']); ch.on('error', () => r(false)); ch.on('close', (c) => r(c === 0)); });
  const sale = (cmd, args) => new Promise((r) => { const ch = spawn(cmd, args); let out = ''; ch.stdout.on('data', (d) => { out += d; }); ch.on('error', () => r(null)); const t = setTimeout(() => ch.kill('SIGKILL'), 120000); ch.on('close', (c) => { clearTimeout(t); r(c === 0 ? out : null); }); });
  const norm = (s) => s.replace(/&quot;/g, '"').replace(/&amp;/g, '&').replace(/&lt;/g, '<').replace(/&gt;/g, '>').replace(/&#39;/g, "'").replace(/[^\p{L}\p{N}]/gu, '').toLowerCase();
  const T = { es: JSON.parse(readFileSync(join(ROOT, 'content', 'textos', 'es.json'), 'utf8')), en: JSON.parse(readFileSync(join(ROOT, 'content', 'textos', 'en.json'), 'utf8')) };
  if (!swift) console.log('ok  (la hoja en papel: sin swift en esta máquina, no se revisa el PDF)');
  else for (const p of [...HOJAS, ...HOJAS.map((x) => `/en${x}`)]) {
    const L = p.startsWith('/en') ? 'en' : 'es', dir = mkdtempSync(join(tmpdir(), 'hoja-')), pdf = join(dir, 'hoja.pdf');
    await sale(CHROME, ['--headless=new', '--disable-gpu', '--no-first-run', `--user-data-dir=${join(dir, 'chrome')}`, '--no-pdf-header-footer', `--print-to-pdf=${pdf}`, `${BASE}${p}hoja/`]);
    const out = existsSync(pdf) ? await sale('swift', [join(ROOT, 'tools', 'pdf-paginas.swift'), pdf]) : null;
    rmSync(dir, { recursive: true, force: true });
    if (!out) { console.log(`${marca(false)} ${(p + 'hoja/').padEnd(33)} papel       no salió el PDF`); continue; }
    const pags = JSON.parse(out).paginas, textos = pags.map((x) => norm(x.texto)), todo = textos.join('');
    const html = readFileSync(join(DIST, p.slice(1), 'hoja', 'index.html'), 'utf8');
    // cada paso: su principio y su final en la misma página. Con pedazos de 10 letras, el primero que se encuentre:
    // PDFKit a veces reordena letras o junta dos renglones al sacar el texto
    const trozos = (t, fin) => [0, 1, 2, 3].map((k) => (fin ? t.slice(t.length - 10 * (k + 1), t.length - 10 * k) : t.slice(10 * k, 10 * (k + 1))));
    // (la página donde más pedazos aparecen, desde «desde»; NaN si ninguno)
    const pagina = (fs, desde = 0) => { let mejor = NaN, n = 0; textos.forEach((y, i) => { const k = i < desde ? 0 : fs.filter((f) => f.length === 10 && y.includes(f)).length; if (k > n) { n = k; mejor = i; } }); return mejor; };
    const cortados = [...html.matchAll(/<li class="hoja__item hoja__paso" data-paso="([^"]+)">([^]*?)<\/li>/g)].filter(([, , x]) => {
      const t = norm(x.replace(/<[^>]+>/g, ' ')), a = pagina(trozos(t, false));
      return !Number.isFinite(a) || pagina(trozos(t, true), a) !== a;
    }).map(([, id]) => id);
    const S = T[L].sitio;
    const fuera = [[S.pie_sinconexion, 'el pie'], [S.hoja.boton, 'el botón'], [S.nombre, 'la barra'], [S.hoja.volver, 'la vuelta']].filter(([x]) => todo.includes(norm(x))).map(([, n]) => n);
    const carta = pags.every((x) => Math.round(x.w) === 612 && Math.round(x.h) === 792);
    const ok = carta && !cortados.length && !fuera.length && pags.length >= 2;
    console.log(`${marca(ok)} ${(p + 'hoja/').padEnd(33)} papel       ${pags.length} páginas carta${carta ? '' : ' ✗ no es carta'}; pasos partidos: ${cortados.length ? cortados.join(', ') : 'ninguno'}${fuera.length ? '; se imprime ' + fuera.join(', ') : ''}`);
  }
  // sin JavaScript: el botón escondido (Ctrl + P), noindex, fuera del sitemap, en el service worker; la página del simulador la enlaza
  const sitemap = readFileSync(join(DIST, 'sitemap.xml'), 'utf8'), sw = readFileSync(join(DIST, 'sw.js'), 'utf8');
  for (const p of [...HOJAS, ...HOJAS.map((x) => `/en${x}`)]) {
    const html = readFileSync(join(DIST, p.slice(1), 'hoja', 'index.html'), 'utf8'), sim = readFileSync(join(DIST, p.slice(1), 'index.html'), 'utf8');
    const ok = /<meta name="robots" content="noindex, follow">/.test(html) && /<button type="button" class="btn btn--primario" data-imprimir hidden>/.test(html) && !sitemap.includes(`${p}hoja/`) && sw.includes(`"${p}hoja/"`)
      && sim.includes(`href="${p}hoja/"`) && (html.match(/class="hoja__item hoja__paso"/g) || []).length === PASOS_HOJA[p.replace(/^\/en/, '')] && !/\{[a-z0-9_]+\}|__BUILD__/.test(html);
    console.log(`${marca(ok)} ${(p + 'hoja/').padEnd(33)} sin JS      sus ${PASOS_HOJA[p.replace(/^\/en/, '')]} pasos, noindex, fuera del sitemap, en el service worker, enlazada desde el simulador`);
  }
}
const MANO = [TORRE, JETSON, RACK, ENCHUFALO, VISION, COMPU];   // (fase 2: el rack, Enchúfalo y Visión; fase 8: Tu compu)
for (const p of [...MANO, ...MANO.map((x) => `/en${x}`)]) for (const [label, args] of [['375', ['--width', '375', '--height', '812', '--mobile', '--light']], ['1440 oscuro', ['--width', '1440', '--height', '900', '--dark']]]) {
  if (!quiero('mano')) continue;
  const v = await run(['--url', BASE + p, '--wait', '1500', '--webgl', ...args, ...(SHOT ? ['--shot', join(SHOT, `mano-${p.split('/').filter(Boolean).join('-')}-${label.replace(' ', '-')}.png`)] : [])], MANO_JS);
  console.log(`${marca(v && v.ok && !v.erroresConsola)} ${p.padEnd(28)} antes ${label.padEnd(11)} ${JSON.stringify(v)}`);
}
if (quiero('mano')) for (const p of [...MANO, ...MANO.map((x) => `/en${x}`)]) {
  // sin JavaScript: la sección viene en el HTML, arriba de los pasos, con la frase de que el manual manda
  const html = readFileSync(join(DIST, p.slice(1), 'index.html'), 'utf8');
  const i = html.indexOf('id="antes-de-empezar"'), j = html.indexOf('<ol class="pasos-lista">');
  const ok = i > 0 && j > i && /antes__manda/.test(html) && (p.startsWith('/en') ? /Each part's manual wins|Each part&#39;s manual wins/.test(html) : /El manual de cada pieza manda/.test(html));
  console.log(`${marca(ok)} ${p.padEnd(28)} sin JS      «Antes de empezar» en el HTML, arriba de los pasos, con «el manual de cada pieza manda»`);
}
if (quiero('torre')) {
  const v = await run(['--url', BASE + TORRE, '--wait', '800', '--width', '1024', '--height', '900', '--light'], TORRE_2D);
  console.log(`${marca(v && v.ok)} ${TORRE.padEnd(28)} sin WebGL   ${JSON.stringify(v)}`);
  const html = readFileSync(join(DIST, TORRE.slice(1), 'index.html'), 'utf8');
  const ok = (html.match(/data-elegir="pieza:/g) || []).length >= 14 && (html.match(/data-elegir="cable:/g) || []).length === 16 && /tabla--piezas/.test(html) && /tabla--cables/.test(html) && /tabla--energia/.test(html) && /class="il"/.test(html) && (html.match(/<ol class="pasos-lista">/g) || []).length === 1 && (html.split('<ol class="pasos-lista">')[1].split('</ol>')[0].match(/<li>/g) || []).length === 25;
  console.log(`${marca(ok)} ${TORRE.padEnd(28)} sin JS      la ilustración, 14 piezas y 16 cables en las listas y las tablas de piezas, cables y energía en el HTML`);
}
for (const [label, args] of [['375', ['--width', '375', '--height', '812', '--mobile', '--light']], ['1024 oscuro', ['--width', '1024', '--height', '900', '--dark']], ['1440', ['--width', '1440', '--height', '900', '--light']]]) {
  if (!quiero('rack')) continue;
  const v = await run(['--url', BASE + RACK, '--wait', '1500', '--webgl', ...args, ...(SHOT ? ['--shot', join(SHOT, `rack-3d-${label.replace(' ', '-')}.png`)] : [])], RACK_JS);
  console.log(`${marca(v && v.ok && !v.erroresConsola)} ${RACK.padEnd(28)} escena 3D ${label.padEnd(11)} ${JSON.stringify(v)}`);
}
for (const [label, args] of [['375', ['--width', '375', '--height', '812', '--mobile', '--light']], ['1440 oscuro', ['--width', '1440', '--height', '900', '--dark']]]) {
  if (!quiero('rack')) continue;
  const v = await run(['--url', BASE + RACK, '--wait', '1500', '--webgl', ...args, ...(SHOT ? ['--shot', join(SHOT, `rack-armar-${label.replace(' ', '-')}.png`)] : [])], ARMAR_RACK_JS);
  console.log(`${marca(v && v.ok && !v.erroresConsola)} ${RACK.padEnd(28)} Ármalo ${label.padEnd(11)} ${JSON.stringify(v)}`);
}
if (quiero('rack')) {
  const v = await run(['--url', BASE + RACK, '--wait', '800', '--width', '1024', '--height', '900', '--light'], TORRE_2D);
  console.log(`${marca(v && v.ok)} ${RACK.padEnd(28)} sin WebGL   ${JSON.stringify(v)}`);
  const html = readFileSync(join(DIST, RACK.slice(1), 'index.html'), 'utf8');
  const ok = (html.match(/data-elegir="pieza:/g) || []).length === 24 && (html.match(/data-elegir="cable:/g) || []).length === 16 && /tabla--piezas/.test(html) && /tabla--cables/.test(html) && /tabla--energia/.test(html) && /class="il"/.test(html) && /avisos-lista/.test(html) && /data-rieles="fuera"/.test(html) && (html.split('<ol class="pasos-lista">')[1] || '').split('</ol>')[0].split('<li>').length - 1 === 32;
  console.log(`${marca(ok)} ${RACK.padEnd(28)} sin JS      la ilustración, 24 piezas y 16 cables en las listas, las tablas de piezas, cables y energía, «Lo que no cuadra» y los 32 pasos en el HTML`);
}
for (const [label, args] of [['375', ['--width', '375', '--height', '812', '--mobile', '--light']], ['1024 oscuro', ['--width', '1024', '--height', '900', '--dark']], ['1440', ['--width', '1440', '--height', '900', '--light']]]) {
  if (!quiero('dgx')) continue;
  const v = await run(['--url', BASE + DGX, '--wait', '1500', '--webgl', ...args, ...(SHOT ? ['--shot', join(SHOT, `dgx-3d-${label.replace(' ', '-')}.png`)] : [])], DGX_JS);
  console.log(`${marca(v && v.ok && !v.erroresConsola)} ${DGX.padEnd(28)} escena 3D ${label.padEnd(11)} ${JSON.stringify(v)}`);
}
for (const [label, args] of [['375', ['--width', '375', '--height', '812', '--mobile', '--light']], ['1440 oscuro', ['--width', '1440', '--height', '900', '--dark']]]) {
  if (!quiero('dgx')) continue;
  const v = await run(['--url', BASE + DGX, '--wait', '1500', '--webgl', ...args, ...(SHOT ? ['--shot', join(SHOT, `dgx-armar-${label.replace(' ', '-')}.png`)] : [])], ARMAR_DGX_JS);
  console.log(`${marca(v && v.ok && !v.erroresConsola)} ${DGX.padEnd(28)} Ármalo ${label.padEnd(11)} ${JSON.stringify(v)}`);
}
for (const [label, args] of [['375', ['--width', '375', '--height', '812', '--mobile', '--light']], ['1440 oscuro', ['--width', '1440', '--height', '900', '--dark']]]) {
  if (!quiero('dgx')) continue;
  const v = await run(['--url', BASE + DGX, '--wait', '1500', '--webgl', ...args, ...(SHOT ? ['--shot', join(SHOT, `dgx-caminos-${label.replace(' ', '-')}.png`)] : [])], CAMINOS_JS);
  console.log(`${marca(v && v.ok && !v.erroresConsola)} ${DGX.padEnd(28)} Hazlo trabajar ${label.padEnd(11)} ${JSON.stringify(v)}`);
}
if (quiero('dgx')) {
  const v = await run(['--url', BASE + DGX, '--wait', '800', '--width', '1024', '--height', '900', '--light'], TORRE_2D);
  console.log(`${marca(v && v.ok)} ${DGX.padEnd(28)} sin WebGL   ${JSON.stringify(v)}`);
  const html = readFileSync(join(DIST, DGX.slice(1), 'index.html'), 'utf8');
  const ok = (html.match(/data-elegir="pieza:/g) || []).length === 34 && (html.match(/data-elegir="cable:/g) || []).length === 12 && /tabla--piezas/.test(html) && /tabla--cables/.test(html) && /tabla--energia/.test(html) && /class="il"/.test(html) && /avisos-lista/.test(html) && /data-rieles="fuera"/.test(html) && (html.split('<ol class="pasos-lista">')[1] || '').split('</ol>')[0].split('<li>').length - 1 === 33 && !/\{[a-z0-9_]+\}/.test(html.replace(/<script[\s\S]*?<\/script>/g, ''));
  console.log(`${marca(ok)} ${DGX.padEnd(28)} sin JS      la ilustración, 34 piezas y 12 cables en las listas, las tablas, «Lo que es aproximado», el control de las bandejas y los 33 pasos, sin marcadores sueltos`);
}
for (const [label, args, tres] of [['375', ['--width', '375', '--height', '812', '--mobile', '--light', '--webgl'], true], ['1024 oscuro', ['--width', '1024', '--height', '900', '--dark', '--webgl'], true], ['1440', ['--width', '1440', '--height', '900', '--light', '--webgl'], true], ['sin WebGL', ['--width', '1024', '--height', '900', '--light'], false]]) {
  if (!quiero('jetson')) continue;
  const v = await run(['--url', BASE + JETSON, '--wait', '1500', ...args, ...(SHOT ? ['--shot', join(SHOT, `jetson-${label.replace(' ', '-')}.png`)] : [])], JETSON_JS.replace('__TRES__', String(tres)));
  console.log(`${marca(v && v.ok && !v.erroresConsola)} ${JETSON.padEnd(28)} ${label.padEnd(11)} ${JSON.stringify(v)}`);
}
for (const [label, args] of [['375', ['--width', '375', '--height', '812', '--mobile', '--light']], ['1440 oscuro', ['--width', '1440', '--height', '900', '--dark']]]) {
  if (!quiero('jetson')) continue;
  const v = await run(['--url', BASE + JETSON, '--wait', '1500', '--webgl', ...args, ...(SHOT ? ['--shot', join(SHOT, `jetson-armar-${label.replace(' ', '-')}.png`)] : [])], ARMAR_JETSON_JS);
  console.log(`${marca(v && v.ok && !v.erroresConsola)} ${JETSON.padEnd(28)} Ármala ${label.padEnd(11)} ${JSON.stringify(v)}`);
}
if (quiero('jetson')) {
  const html = readFileSync(join(DIST, JETSON.slice(1), 'index.html'), 'utf8');
  const ok = /tabla--correr/.test(html) && (html.match(/<td class="(no-)?cumple">/g) || []).length >= 20 && /class="il"/.test(html) && /data-c-apilar/.test(html) && /id="desde-cero"/.test(html) && (html.match(/data-elegir="cable:/g) || []).length === 5 && (html.split('<ol class="pasos-lista">')[1] || '').split('</ol>')[0].split('<li>').length - 1 === 10;
  console.log(`${marca(ok)} ${JETSON.padEnd(28)} sin JS      la ilustración, la tabla de lo que corre en cada Jetson, lo explicado desde cero, apilar, los 5 cables y los 10 pasos de armado en el HTML`);
}
for (const [pagina, unif] of [[COMPU, false], [UNIFICADA, true]]) for (const [label, args, tres] of [['375', ['--width', '375', '--height', '812', '--mobile', '--light', '--webgl'], true], ['1024 oscuro', ['--width', '1024', '--height', '900', '--dark', '--webgl'], true], ['1440', ['--width', '1440', '--height', '900', '--light', '--webgl'], true], ['sin WebGL', ['--width', '1024', '--height', '900', '--light'], false]]) {
  if (!quiero('compu')) continue;
  const v = await run(['--url', BASE + pagina, '--wait', '1500', ...args, ...(SHOT ? ['--shot', join(SHOT, `${unif ? 'unificada' : 'compu'}-${label.replace(' ', '-')}.png`)] : [])], CAJA_JS.replace('__TRES__', String(tres)).replace('__UNIFICADA__', String(unif)));
  console.log(`${marca(v && v.ok && !v.erroresConsola)} ${pagina.padEnd(28)} ${label.padEnd(11)} ${JSON.stringify(v)}`);
}
for (const [label, args] of [['375', ['--width', '375', '--height', '812', '--mobile', '--light']], ['1024 oscuro', ['--width', '1024', '--height', '900', '--dark']]]) {
  if (!quiero('compu')) continue;
  const v = await run(['--url', BASE + COMPU, '--wait', '1500', '--webgl', ...args, ...(SHOT ? ['--shot', join(SHOT, `compu-armar-${label.replace(' ', '-')}.png`)] : [])], ARMAR_COMPU_JS);
  console.log(`${marca(v && v.ok && !v.erroresConsola)} ${COMPU.padEnd(28)} Ármala ${label.padEnd(11)} ${JSON.stringify(v)}`);
}
if (quiero('compu')) {
  for (const [pagina, celdas] of [[COMPU, 12], [UNIFICADA, 15]]) {
    const html = readFileSync(join(DIST, pagina.slice(1), 'index.html'), 'utf8');
    const t = (html.split('tabla--correr')[1] || '').split('</table>')[0];
    const ok = (t.match(/<td class="(no-)?cumple">/g) || []).length === celdas && /id="desde-cero"/.test(html) && /class="il"/.test(html) && /avisos-lista/.test(html) && /data-armar/.test(html) === (pagina === COMPU) && !/\{[a-z0-9_]+\}/.test(html.replace(/<script[\s\S]*?<\/script>/g, '')) && (pagina !== COMPU || (/id="tu-maquina"/.test(html) && /llama-bench -m llama-2-7b.Q4_0.gguf/.test(html) && (html.split('<ol class="pasos-lista">')[1] || '').split('</ol>')[0].split('<li>').length - 1 === 17));
    console.log(`${marca(ok)} ${pagina.padEnd(28)} sin JS      la ilustración, la tabla de lo que corre (${celdas} celdas), lo explicado desde cero, «Lo que es aproximado»${pagina === COMPU ? ', «Tu máquina» con los comandos, «Ármala» y sus 17 pasos' : ''} y ningún marcador suelto`);
  }
}
for (const [pagina, guion, clave] of [[WORKSTATION, WS_JS, 'workstation'], [ESCALA, ESCALA_JS, 'escala'], [FILA, FILA_JS, 'fila']]) for (const [label, args, tres] of [['375', ['--width', '375', '--height', '812', '--mobile', '--light', '--webgl'], true], ['1024 oscuro', ['--width', '1024', '--height', '900', '--dark', '--webgl'], true], ['1440', ['--width', '1440', '--height', '900', '--light', '--webgl'], true], ['sin WebGL', ['--width', '1024', '--height', '900', '--light'], false]]) {
  if (!quiero(clave)) continue;
  const v = await run(['--url', BASE + pagina, '--wait', '1500', ...args, ...(SHOT ? ['--shot', join(SHOT, `${clave}-${label.replace(' ', '-')}.png`)] : [])], guion.replace('__TRES__', String(tres)));
  console.log(`${marca(v && v.ok && !v.erroresConsola)} ${pagina.padEnd(28)} ${label.padEnd(11)} ${JSON.stringify(v)}`);
}
for (const [pagina, clave, marcas] of [[WORKSTATION, 'workstation', ['id="que-corre"', 'tabla--correr']], [ESCALA, 'escala', ['id="la-escala"', 'NVL72']], [FILA, 'fila', ['id="la-fila"', 'data-armar']]]) {
  if (!quiero(clave)) continue;
  const html = readFileSync(join(DIST, pagina.slice(1), 'index.html'), 'utf8');
  const ok = marcas.every((m) => html.includes(m)) && /id="desde-cero"/.test(html) && /class="il"/.test(html) && /avisos-lista/.test(html) && /id="retos"/.test(html) && (clave === 'fila' || !/data-armar/.test(html)) && !/\{[a-z0-9_]+\}/.test(html.replace(/<script[\s\S]*?<\/script>/g, ''));
  console.log(`${marca(ok)} ${pagina.padEnd(28)} sin JS      la ilustración, las tablas, lo explicado desde cero, «Lo que es aproximado» y los retos, sin marcadores sueltos`);
}
for (const [label, args, tres] of [['375', ['--width', '375', '--height', '812', '--mobile', '--light', '--webgl'], true], ['1440 oscuro', ['--width', '1440', '--height', '900', '--dark', '--webgl'], true], ['sin WebGL', ['--width', '1024', '--height', '900', '--light'], false]]) {
  if (!quiero('vision')) continue;
  const v = await run(['--url', BASE + VISION, '--wait', '1500', ...args, ...(SHOT ? ['--shot', join(SHOT, `vision-${label.replace(' ', '-')}.png`)] : [])], VISION_JS.replace('__TRES__', String(tres)));
  console.log(`${marca(v && v.ok && !v.erroresConsola)} ${VISION.padEnd(28)} ${label.padEnd(11)} ${JSON.stringify(v)}`);
}
if (quiero('vision')) {
  const v = await run(['--url', BASE + VISION + '?camaras=12.4&fps=4&equipo=t4&gpus=2&red=2500&tracker=si&teselas=si&reid=si', '--wait', '1200', '--width', '375', '--height', '812', '--mobile', '--light', ...(SHOT ? ['--shot', join(SHOT, 'vision-precarga.png')] : [])], VISION_PRECARGA_JS);
  console.log(`${marca(v && v.ok && !v.erroresConsola)} ${VISION.padEnd(28)} precarga    ${JSON.stringify(v)}`);
  const html = readFileSync(join(DIST, VISION.slice(1), 'index.html'), 'utf8');
  const t = (html.split('tabla--vision')[1] || '').split('</table>')[0];
  const ok = (t.match(/<tr>/g) || []).length === 12 && /id="desde-cero"/.test(html) && /class="il"/.test(html) && /avisos-lista/.test(html) && /id="retos"/.test(html) && /data-v-etapas/.test(html) && /data-armar/.test(html) && /id="ar-t"/.test(html) && (html.match(/data-paso="/g) || []).length >= 11 && !/\{[a-z0-9_]+\}/.test(html.replace(/<script[\s\S]*?<\/script>/g, ''));
  console.log(`${marca(ok)} ${VISION.padEnd(28)} sin JS      la ilustración, la tabla de los 11 escenarios, las etapas, los pasos de «Ármala», lo explicado desde cero, «Lo que es aproximado» y los retos, sin marcadores sueltos`);
  console.log(`${marca(/simuladores\/vision/.test(readFileSync(join(DIST, 'calculadora-vista.js'), 'utf8')))} ${CALC.padEnd(28)} visión      la vista de la calculadora lleva el botón a «Visión en tiempo real»`);
}
for (const [label, args, tres] of [['375', ['--width', '375', '--height', '812', '--mobile', '--light', '--webgl'], true], ['1440 oscuro', ['--width', '1440', '--height', '900', '--dark', '--webgl'], true], ['sin WebGL', ['--width', '1024', '--height', '900', '--light'], false]]) {
  if (!quiero('gigante')) continue;
  const v = await run(['--url', BASE + GIGANTE, '--wait', '1500', ...args, ...(SHOT ? ['--shot', join(SHOT, `gigante-${label.replace(' ', '-')}.png`)] : [])], GIGANTE_JS.replace('__TRES__', String(tres)));
  console.log(`${marca(v && v.ok && !v.erroresConsola)} ${GIGANTE.padEnd(28)} ${label.padEnd(11)} ${JSON.stringify(v)}`);
}
for (const [label, args, tres] of [['375 B', ['--width', '375', '--height', '812', '--mobile', '--light', '--webgl'], true], ['1440 B', ['--width', '1440', '--height', '900', '--dark', '--webgl'], true]]) {
  if (!quiero('gigante')) continue;
  const v = await run(['--url', BASE + GIGANTE, '--wait', '1500', ...args, ...(SHOT ? ['--shot', join(SHOT, `gigante-${label.replace(' ', '-')}.png`)] : [])], GIGANTE_B_JS.replace('__TRES__', String(tres)));
  console.log(`${marca(v && v.ok && !v.erroresConsola)} ${GIGANTE.padEnd(28)} ${label.padEnd(11)} ${JSON.stringify(v)}`);
}
if (quiero('gigante')) {
  // la precarga de la parte B: Kimi K3 en BF16 (la calculadora elige varios DGX B300) y Kimi K3 en el GB200 NVL72
  const T = JSON.parse(readFileSync(join(DIST, 'calculadora', 'tablas.json'), 'utf8'));
  const DM = await import(pathToFileURL(join(DIST, 'motor', 'dimensionar.mjs')).href);
  for (const [nombre, consulta, elige] of [['varios', 'modelo=kimi_k3&formato=bf16&a_la_vez=12', (x) => x.mejor], ['rack', 'modelo=kimi_k3&a_la_vez=12', (x) => x.escalones.racks.configs.find((k) => k.equipo === 'gb200_nvl72')]]) {
    const x = DM.dimensionar(T, { tarea: 'modelo', ...Object.fromEntries([...new URLSearchParams(consulta)].map(([k, v]) => [k, /^\d+$/.test(v) ? Number(v) : v])) }), c = elige(x);
    const url = GIGANTE + '?' + new URLSearchParams({ desde: 'tu-modelo', calc: consulta, equipo: c.equipo, b: '12', ...(c.servidores > 1 || c.nodos > 1 ? { s: String(c.servidores), nodos: String(c.nodos), rep: c.reparto } : {}) });
    const X = /nvl72/.test(c.equipo) ? { parada: 'rack', rack: c.equipo, caben: c.caben, vel: c.banda.esperado } : { parada: 'dos', servidores: c.servidores, reparto: c.reparto, caben: c.caben, vel: c.banda.esperado };
    const v = await run(['--url', BASE + url, '--wait', '1500', '--width', '375', '--height', '812', '--mobile', '--light'], GIGANTE_PRECARGA_B_JS.replace('__ESPERA__', JSON.stringify(X)));
    console.log(marca(v && v.ok && !v.erroresConsola) + ' ' + GIGANTE.padEnd(28) + ' precarga ' + nombre.padEnd(6) + 'la calculadora da ' + c.etiqueta + ': ' + c.caben + ' por copia y ' + c.banda.esperado.toFixed(1) + ' tokens/s · ' + JSON.stringify(v));
  }
}
if (quiero('gigante')) {
  // lo que dice la calculadora para la misma consulta (en node, con las tablas de dist/): la caja del B300
  const T = JSON.parse(readFileSync(join(DIST, 'calculadora', 'tablas.json'), 'utf8'));
  const DM = await import(pathToFileURL(join(DIST, 'motor', 'dimensionar.mjs')).href);
  const x = DM.dimensionar(T, { tarea: 'modelo', modelo: 'kimi_k3', contexto: 131072, a_la_vez: 12 });
  const c = x.escalones.escala.configs.find((k) => k.equipo === 'dgx_b300');
  const calc = 'modelo=kimi_k3&contexto=131072&a_la_vez=12';
  const url = GIGANTE + '?' + new URLSearchParams({ desde: 'tu-modelo', calc, equipo: x.mejor.equipo, b: '12' });
  const v = await run(['--url', BASE + url, '--wait', '1500', '--width', '375', '--height', '812', '--mobile', '--light', ...(SHOT ? ['--shot', join(SHOT, 'gigante-precarga.png')] : [])], GIGANTE_PRECARGA_JS.replace('__CABEN__', String(c.caben)).replace('__VEL__', String(c.banda.esperado)));
  console.log(marca(v && v.ok && !v.erroresConsola && x.mejor.equipo === 'dgx_b300') + ' ' + GIGANTE.padEnd(28) + ' precarga    la calculadora da ' + c.caben + ' y ' + c.banda.esperado.toFixed(1) + ' tokens/s · ' + JSON.stringify(v));
  const html = readFileSync(join(DIST, GIGANTE.slice(1), 'index.html'), 'utf8');
  const t = (html.split('tabla--gigante')[1] || '').split('</table>')[0];
  const ok = (t.match(/<tr>/g) || []).length === 17 && /id="los-gigantes"/.test(html) && /id="desde-cero"/.test(html) && /class="il"/.test(html) && /avisos-lista/.test(html) && /id="retos"/.test(html) && (html.match(/data-g-col="/g) || []).length === 8 && !/data-armar/.test(html) && /chip--pago/.test(readFileSync(join(DIST, 'index.html'), 'utf8')) && !/\{[a-z0-9_]+\}/.test(html.replace(/<script[\s\S]*?<\/script>/g, ''));
  console.log(marca(ok) + ' ' + GIGANTE.padEnd(28) + ' sin JS      la ilustración, la tabla de los gigantes (8 modelos × 2 cajas), las 8 columnas, lo explicado desde cero, «Lo que es aproximado», los retos y el chip «De pago» en la portada, sin marcadores sueltos');
  const vista = readFileSync(join(DIST, 'modelo-vista.js'), 'utf8'), guia = T.guia.armado.gigante;
  console.log(marca(/'modelo-gigante', 'dgx-por-dentro'/.test(vista) && /desde: 'tu-modelo'/.test(vista) && guia && guia[0].sim === 'modelo-gigante') + ' ' + MODELO.padEnd(28) + ' gigante     el resultado lleva primero a «El modelo gigante» con tu consulta, y la guía lo pone en su índice');
}
for (const [label, args, tres] of [['375', ['--width', '375', '--height', '812', '--mobile', '--light', '--webgl'], true], ['1024 oscuro', ['--width', '1024', '--height', '900', '--dark', '--webgl'], true], ['1440', ['--width', '1440', '--height', '900', '--light', '--webgl'], true], ['sin WebGL', ['--width', '1024', '--height', '900', '--light'], false]]) {
  if (!quiero('enchufalo')) continue;
  const v = await run(['--url', BASE + ENCHUFALO, '--wait', '1500', ...args, ...(SHOT ? ['--shot', join(SHOT, `enchufalo-${label.replace(' ', '-')}.png`)] : [])], ENCHUFALO_JS.replace('__TRES__', String(tres)));
  console.log(`${marca(v && v.ok && !v.erroresConsola)} ${ENCHUFALO.padEnd(28)} ${label.padEnd(11)} ${JSON.stringify(v)}`);
}
if (quiero('enchufalo')) {
  const html = readFileSync(join(DIST, ENCHUFALO.slice(1), 'index.html'), 'utf8');
  const ok = /tabla--enchufar/.test(html) && (html.split('tabla--enchufar')[1].split('</table>')[0].match(/<td class="(no-)?cumple">/g) || []).length === 9 && /tabla--curva/.test(html) && /id="desde-cero"/.test(html) && /class="il"/.test(html) && (html.match(/data-elegir="cable:/g) || []).length === 12 && (html.match(/data-elegir="pieza:/g) || []).length === 15 && /avisos-lista/.test(html);
  console.log(`${marca(ok)} ${ENCHUFALO.padEnd(28)} sin JS      la ilustración, la tabla de cada caso (9 celdas), la curva, lo explicado desde cero, «Lo que no es exacto», 15 piezas y 12 cables en el HTML`);
}
for (const [label, args] of [['375', ['--width', '375', '--height', '812', '--mobile', '--light']], ['1440', ['--width', '1440', '--height', '900', '--light']]]) {
  if (!quiero('enchufalo')) continue;
  const v = await run(['--url', BASE + ENCHUFALO, '--wait', '1500', '--webgl', ...args, ...(SHOT ? ['--shot', join(SHOT, `conectalo-${label}.png`)] : [])], CONECTALO_JS);
  console.log(`${marca(v && v.ok && !v.erroresConsola)} ${ENCHUFALO.padEnd(28)} Conéctalo ${label.padEnd(8)} ${JSON.stringify(v)}`);
}
for (const [label, args, tres] of [['375', ['--width', '375', '--height', '812', '--mobile', '--light', '--webgl'], true], ['1024 oscuro', ['--width', '1024', '--height', '900', '--dark', '--webgl'], true], ['1440', ['--width', '1440', '--height', '900', '--light', '--webgl'], true], ['sin WebGL', ['--width', '1024', '--height', '900', '--light'], false]]) {
  if (!quiero('despacho')) continue;
  const v = await run(['--url', BASE + DESPACHO, '--wait', '1500', ...args, ...(SHOT ? ['--shot', join(SHOT, `despacho-${label.replace(' ', '-')}.png`)] : [])], DESPACHO_JS.replace('__TRES__', String(tres)));
  console.log(`${marca(v && v.ok && !v.erroresConsola)} ${DESPACHO.padEnd(28)} ${label.padEnd(11)} ${JSON.stringify(v)}`);
}
if (quiero('despacho')) {
  const html = readFileSync(join(DIST, DESPACHO.slice(1), 'index.html'), 'utf8');
  const p95 = (html.split('tabla--servir')[1] || '').split('</table>')[0];
  const ok = (p95.match(/<td class="(no-)?cumple"( data-p95="[^"]+")?>/g) || []).length === 15 && (p95.match(/data-p95="/g) || []).length === 15 && (html.match(/tabla--servir/g) || []).length === 2 && /id="desde-cero"/.test(html) && /class="il"/.test(html) && /avisos-lista/.test(html) && (html.match(/data-elegir="pieza:/g) || []).length === 24 && !/data-armar/.test(html) && /data-s-opcion="D"/.test(html);
  console.log(`${marca(ok)} ${DESPACHO.padEnd(28)} sin JS      la ilustración, la tabla del p95 (15 celdas), la de memoria y lugares, lo explicado desde cero, «Lo que es aproximado» y las 24 piezas del rack, sin «Ármalo»`);
}
for (const [label, args, tres] of [['375', ['--width', '375', '--height', '812', '--mobile', '--light', '--webgl'], true], ['1024 oscuro', ['--width', '1024', '--height', '900', '--dark', '--webgl'], true], ['1440', ['--width', '1440', '--height', '900', '--light', '--webgl'], true], ['sin WebGL', ['--width', '1024', '--height', '900', '--light'], false]]) {
  if (!quiero('cuarto')) continue;
  const v = await run(['--url', BASE + CUARTO, '--wait', '1500', ...args, ...(SHOT ? ['--shot', join(SHOT, `cuarto-${label.replace(' ', '-')}.png`)] : [])], CUARTO_JS.replace('__TRES__', String(tres)));
  console.log(`${marca(v && v.ok && !v.erroresConsola)} ${CUARTO.padEnd(28)} ${label.padEnd(11)} ${JSON.stringify(v)}`);
}
if (quiero('cuarto')) {
  const html = readFileSync(join(DIST, CUARTO.slice(1), 'index.html'), 'utf8');
  const tablas = html.split('tabla--cuarto');
  const ok = tablas.length === 3 && (tablas[1].split('</table>')[0].match(/<tr><th scope="row">/g) || []).length === 6 && (tablas[2].split('</table>')[0].match(/<td class="(no-)?cumple|<td class="ambar/g) || []).length === 18 && /id="desde-cero"/.test(html) && /class="il"/.test(html) && /avisos-lista/.test(html) && (html.match(/data-elegir="pieza:/g) || []).length === 20 && (html.match(/data-elegir="cable:/g) || []).length === 16 && !/data-armar/.test(html) && /data-c-aire="dos"/.test(html) && /data-c-termo/.test(html);
  console.log(`${marca(ok)} ${CUARTO.padEnd(28)} sin JS      la ilustración, la tabla del UPS (6 filas), la del calor (18 celdas), lo explicado desde cero, «Lo que es aproximado», 20 piezas y 16 cables, sin «Ármalo»`);
}
for (const [url, label, args] of [[CALC, '375', ['--width', '375', '--height', '812', '--mobile', '--light']], [CALC, '1440 oscuro', ['--width', '1440', '--height', '900', '--dark']], [`${CALC}?tarea=rag&personas=150`, 'enlace', ['--width', '1024', '--height', '900', '--light']], [`/en${CALC}`, 'en 375', ['--width', '375', '--height', '812', '--mobile', '--light']]]) {
  if (!quiero('calc')) continue;
  const v = await run(['--url', BASE + url, '--wait', '1500', ...args, ...(SHOT ? ['--shot', join(SHOT, `calculadora-${label.replace(' ', '-')}.png`), '--full'] : [])], CALC_JS);
  console.log(`${marca(v && v.ok && !v.erroresConsola)} ${url.padEnd(28)} ${label.padEnd(11)} ${JSON.stringify(v)}`);
}
if (quiero('calc')) {
  // sin JavaScript: el resultado de los típicos (el chat del despacho) ya viene en el HTML, con sus cuentas y la memoria
  for (const pre of ['', '/en']) {
    const html = readFileSync(join(DIST, pre.slice(1), 'calculadora', 'index.html'), 'utf8');
    const sinDatos = html.replace(/<script[\s\S]*?<\/script>/g, '');
    const ok = /class="res__t"/.test(sinDatos) && (sinDatos.match(/<article class="cuenta"/g) || []).length >= 15 && /tabla--resp/.test(sinDatos) && /class="memoria__pie"/.test(sinDatos) && /data-calc="imprimir"/.test(sinDatos) && !/is-pronto/.test(sinDatos) && ['vlm', 'audio', 'lora'].every((t) => new RegExp(`name="tarea" value="${t}"`).test(sinDatos)) && !/__BUILD__/.test(html) && !/\{[a-z0-9_]+\}/.test(sinDatos) && /<noscript>/.test(html);
    console.log(`${marca(ok)} ${`${pre}${CALC}`.padEnd(28)} sin JS      el resultado de los típicos, sus cuentas y la memoria en el HTML, las ocho tareas calculan (VLM, audio y LoRA desde la fase 5, ninguna «próximamente»), sin marcadores ni __BUILD__`);
  }
  const portada = readFileSync(join(DIST, 'index.html'), 'utf8');
  console.log(`${marca(/class="portada__calc" href="\/calculadora\/"/.test(portada))} /                            sin JS      la portada enlaza la calculadora`);
}
// ================================================================ «Corre tu modelo», fase 1: el lector en el navegador
// Sin página todavía (es de la fase 3). En la página de la calculadora, el navegador importa motor/ficha.mjs y
// tablas.json desde /v/<BUILD>/, lee el config.json de cada modelo del catálogo (el texto que pegaría alguien) y saca
// el mismo total que hornea el build; un texto roto da su razón sin romper nada. Fase 2: el mismo navegador corre el
// camino «modelo» de motor/dimensionar.mjs con los gigantes. En español y en inglés.
const CFGS = Object.fromEntries(JSON.parse(readFileSync(join(ROOT, 'content', 'calculadora', 'modelos.json'), 'utf8')).modelos.map((m) => [m.id, readFileSync(join(ROOT, 'content', 'calculadora', m.config.archivo), 'utf8')]));
const MODELO_JS = `(async () => {
  const errs = [];
  const v = (document.querySelector('script[src*="/v/"]') || {}).src || '';
  const pre = (v.match(/\\/v\\/[0-9a-f]{12}\\//) || [''])[0];
  if (!pre) errs.push('sin /v/<BUILD>/ en la página');
  const FI = await import(pre + 'motor/ficha.mjs');
  const T = await (await fetch(pre + 'calculadora/tablas.json')).json();
  const CFG = __CFGS__;
  const M = (T.tu_modelo && T.tu_modelo.modelos) || [];
  if (M.length !== 19) errs.push('el catálogo trae ' + M.length + ' modelos');
  for (const m of M) {
    const r = FI.leerConfig(CFG[m.id]);
    if (!r.reconocida || r.P !== m.ficha.P || r.A !== m.ficha.A) errs.push(m.id + ': ' + (r.porque || r.P + ' ≠ ' + m.ficha.P));
  }
  const malo = FI.leerConfig('{ "model_type": "otra", "num_hidden_layers": 4 ');
  if (malo.ok || malo.error !== 'json') errs.push('un JSON roto: ' + JSON.stringify(malo));
  const otra = FI.leerConfig(JSON.stringify({ model_type: 'otra', num_hidden_layers: 4, hidden_size: 64, num_attention_heads: 4, vocab_size: 100 }));
  if (!otra.ok || otra.reconocida || otra.P !== undefined) errs.push('una familia desconocida dio un total');
  const g = T.tu_modelo && T.tu_modelo.gigantes;
  if (!g || !g.equipos.some((e) => e.id === 'dgx_b300')) errs.push('gigantes sin el DGX B300');
  // fase 2: el motor en el navegador (lo que correrá el worker de la página): Ergo en un DGX B200 con las 8 GPUs de su
  // receta, Kimi K3 en un DGX B300 con lo esperado igual a la medición que ajusta τ; el resultado se clona sin NaN
  const DM = await import(pre + 'motor/dimensionar.mjs');
  const t0 = performance.now();
  const ergo = DM.dimensionar(T, { tarea: 'modelo', modelo: 'ergo' });
  const kimi = DM.dimensionar(T, { tarea: 'modelo', modelo: 'kimi_k3', conocer: 'a_la_vez', a_la_vez: 1 });
  const ms = Math.round(performance.now() - t0);
  if (ergo.elegido !== 'escala' || !ergo.mejor || ergo.mejor.equipo !== 'dgx_b200' || ergo.mejor.n !== 8 || !ergo.avisos.includes('receta_sube')) errs.push('Ergo: ' + JSON.stringify(ergo.mejor && { e: ergo.elegido, eq: ergo.mejor.equipo, n: ergo.mejor.n }));
  if (!kimi.mejor || kimi.mejor.equipo !== 'dgx_b300' || kimi.mejor.n < 8 || Math.abs(kimi.mejor.banda.esperado - 1000 / 8.51) > 0.2) errs.push('Kimi K3: ' + JSON.stringify(kimi.mejor && { eq: kimi.mejor.equipo, n: kimi.mejor.n, banda: kimi.mejor.banda }));
  for (const r of [ergo, kimi]) { try { const c = structuredClone(r); if (/NaN|undefined/.test(JSON.stringify([c.mejor, c.modelo, c.costo]))) errs.push('NaN o undefined en el resultado'); } catch (e) { errs.push('no se clona: ' + e.message); } }
  return JSON.stringify({ ok: errs.length === 0, errs, modelos: M.length, pre, ergo: ergo.mejor && ergo.mejor.etiqueta, kimi: kimi.mejor && +kimi.mejor.banda.esperado.toFixed(1), ms });
})()`.replace('__CFGS__', JSON.stringify(CFGS));
for (const [url, label] of [[CALC, '1024'], [`/en${CALC}`, 'en 1024']]) {
  if (!quiero('modelo')) continue;
  const v = await run(['--url', BASE + url, '--wait', '1200', '--width', '1024', '--height', '900', '--light'], MODELO_JS);
  console.log(`${marca(v && v.ok && !v.erroresConsola)} ${url.padEnd(28)} ${label.padEnd(11)} el lector de config.json y el motor en el navegador: los 19 modelos dan el total horneado; Ergo en un DGX B200, Kimi K3 en un DGX B300 ${JSON.stringify(v)}`);
}
// ================================================================ «Corre tu modelo», fase 3: la página
// /calculadora/tu-modelo/ en el navegador: el típico calcula; otro modelo del catálogo recalcula y va a la URL; pegar
// un config.json (el de Qwen3 32B, como lo pegaría alguien) lo lee y calcula con su ficha en el enlace; «a mano» con los
// números de otro modelo; el botón «todo lo que acepta»; la otra puerta lleva el modelo; imprimir cambia el título.
// Luego el enlace permanente con un nombre malicioso y una ficha rota: se escapa y se dice. A 375 y en inglés.
const MODELO_PAGE_JS = `(async () => {
  const wait = (ms) => new Promise((r) => setTimeout(r, ms));
  const q = (s) => document.querySelector(s);
  const errs = [];
  const listo = async () => { await wait(500); for (let i = 0; i < 150 && q('#calc-res').getAttribute('aria-busy'); i++) await wait(100); await wait(100); return !q('#calc-res').getAttribute('aria-busy'); };
  const tit = () => (q('.res__t') || {}).textContent || '';
  const en = location.pathname.startsWith('/en/');
  // (lo que pidió el enlace: la página limpia su URL al leerla, así que se lee de la navegación)
  const p0 = new URL(performance.getEntriesByType('navigation')[0].name).searchParams;
  if (p0.has('nombre')) {
    // el enlace permanente: la ficha válida se restaura en su camino; el nombre se escapa; la rota se dice
    if (!(await listo())) errs.push('no calculó desde el enlace');
    if (p0.get('ficha') === 'rota' && !q('[data-calc-estado]').textContent.includes(__MALA__)) errs.push('la ficha rota no se dijo: ' + q('[data-calc-estado]').textContent);
    if (document.querySelector('#calc-res img, [data-tm-leido] img, #calc-res script')) errs.push('el nombre de la URL se volvió HTML');
    const m = (q('.res__modelo') || {}).textContent || '';
    if (p0.get('ficha') !== 'rota' && !m.includes(p0.get('nombre').slice(0, 20))) errs.push('el nombre no salió escrito: ' + m);
    if (p0.get('ficha') !== 'rota' && !q('input[name="camino"][value="config"]').checked) errs.push('no volvió al camino del config.json');
    if (p0.get('ficha') === 'rota' && (!q('input[name="camino"][value="catalogo"]').checked)) errs.push('una ficha rota no volvió al catálogo');
    return JSON.stringify({ ok: errs.length === 0, errs, modelo: m.slice(0, 80), estado: q('[data-calc-estado]').textContent });
  }
  if (!(await listo())) errs.push('no terminó de calcular');
  const antes = tit();
  if (!/\\S/.test(antes) || !q('#tm-ficha') || !q('#tm-contexto') || !q('#tm-reparto') || !q('.tm-sims')) errs.push('al típico le falta la ficha, el contexto, el reparto o los simuladores');
  // otro modelo del catálogo
  const sel = q('select[name="modelo"]');
  sel.value = 'llama8'; sel.dispatchEvent(new Event('change', { bubbles: true }));
  if (!(await listo())) errs.push('no recalculó con otro modelo');
  if (!/modelo=llama8/.test(location.search) || tit() === antes) errs.push('otro modelo: ' + location.search + ' ' + tit());
  const pts = [...document.querySelectorAll('a[data-puerta-tarea]')];
  const pt = pts.find((a) => !/\\/calculadora\\/\\?.*modelo=llama8/.test(a.getAttribute('href'))) || pts[0];
  if (pts.length < 2 || !pt || !/\\/calculadora\\/\\?.*modelo=llama8/.test(pt.getAttribute('href'))) errs.push('la otra puerta no lleva el modelo: ' + (pt && pt.getAttribute('href')));
  const chico = tit();
  // pegar un config.json
  q('input[name="camino"][value="config"]').click();
  await wait(200);
  if (q('[data-camino-panel="config"]').hidden || !q('[data-camino-panel="catalogo"]').hidden || q('[data-tm-api]').hidden) errs.push('los paneles no cambiaron');
  q('textarea[name="config"]').value = __CFG__;
  q('input[name="nombre_config"]').value = 'Mi Qwen';
  q('[data-tm="leer"]').click();
  if (!(await listo())) errs.push('no calculó el config.json');
  if (!q('.tm-leido__si') || !/ficha=/.test(location.search) || !/nombre=Mi/.test(location.search) || !((q('.res__modelo') || {}).textContent || '').includes('Mi Qwen')) errs.push('el config.json: ' + ((q('[data-tm-leido]') || {}).textContent || '').slice(0, 120) + ' ' + location.search.slice(0, 60));
  // a mano, con los números de otro modelo, y el botón «todo lo que acepta»
  q('input[name="camino"][value="mano"]').click();
  q('select[name="empieza"]').value = 'glm5';
  q('[data-tm="empieza"]').click();
  if (!(await listo())) errs.push('a mano no calculó');
  if (!/ficha=/.test(location.search) || !q('[data-tm-faltan]').hidden || !((q('.res__modelo') || {}).textContent || '').includes('GLM')) errs.push('a mano: ' + location.search.slice(0, 60));
  [...document.querySelectorAll('[data-ctx]')].find((b) => b.dataset.ctx === 'max').click();
  if (!(await listo())) errs.push('el contexto máximo no calculó');
  if (!/contexto=\\d{5,}/.test(location.search)) errs.push('el botón del contexto no fue a la URL: ' + location.search.slice(0, 80));
  if (document.documentElement.scrollWidth > innerWidth + 1) errs.push('se sale de ancho: ' + document.documentElement.scrollWidth);
  // imprimir: el título es la memoria de cálculo
  let titDoc = '';
  window.print = () => { titDoc = document.title; };
  const antesT = document.title;
  q('[data-calc="imprimir"]').click();
  if (!new RegExp(en ? '^Calculation report' : '^Memoria de cálculo').test(titDoc) || document.title !== antesT) errs.push('el título al imprimir: ' + titDoc);
  // restaurar vuelve al catálogo y a los típicos
  q('[data-calc="restaurar"]').click();
  if (!(await listo())) errs.push('restaurar no terminó');
  if (location.search || tit() !== antes || !q('input[name="camino"][value="catalogo"]').checked) errs.push('restaurar: ' + location.search + ' ' + tit());
  return JSON.stringify({ ok: errs.length === 0, errs, antes, chico, titDoc });
})()`.replace('__CFG__', JSON.stringify(CFGS.qwen32));
const MALA = { es: JSON.parse(readFileSync(join(ROOT, 'content', 'textos', 'es.json'), 'utf8')).calculadora.tu_modelo.ficha_mala.slice(0, 30) };
const ROTA = encodeURIComponent('<img src=x onerror=alert(1)> Mi modelo');
const buenaFicha = (() => { const TFn = JSON.parse(readFileSync(join(DIST, 'calculadora', 'tablas.json'), 'utf8')).tu_modelo.modelos.find((m) => m.id === 'qwen32').ficha; return TFn; })();
const { compacta: compactaTF, aUrl: aUrlTF } = await import(pathToFileURL(join(ROOT, 'motor', 'tu-ficha.mjs')).href);
const FICHA_URL = aUrlTF(compactaTF(buenaFicha, 'config'));
for (const [url, label, args] of [[MODELO, '375', ['--width', '375', '--height', '812', '--mobile', '--light']], [`/en${MODELO}`, 'en 375', ['--width', '375', '--height', '812', '--mobile', '--light']], [`${MODELO}?ficha=${FICHA_URL}&nombre=${ROTA}&contexto=32768`, 'enlace', ['--width', '1024', '--height', '900', '--light']], [`${MODELO}?ficha=rota&nombre=${ROTA}`, 'enlace roto', ['--width', '1024', '--height', '900', '--light']]]) {
  if (!quiero('modelo')) continue;
  const v = await run(['--url', BASE + url, '--wait', '1500', ...args, ...(SHOT ? ['--shot', join(SHOT, `tu-modelo-${label.replace(' ', '-')}.png`), '--full'] : [])], MODELO_PAGE_JS.replace('__MALA__', JSON.stringify(MALA.es)));
  console.log(`${marca(v && v.ok && !v.erroresConsola)} ${url.slice(0, 28).padEnd(28)} ${label.padEnd(11)} el catálogo, el config.json, a mano, el contexto, la otra puerta, imprimir y el enlace (con un nombre malicioso) ${JSON.stringify(v)}`);
}
if (quiero('modelo')) {
  // sin JavaScript: el resultado del modelo típico ya viene en el HTML, con la ficha, la banda, el reparto y la memoria
  for (const pre of ['', '/en']) {
    const html = readFileSync(join(DIST, pre.slice(1), 'calculadora', 'tu-modelo', 'index.html'), 'utf8');
    const sinDatos = html.replace(/<script[\s\S]*?<\/script>/g, '');
    const ok = /class="res__t"/.test(sinDatos) && ['tm-ficha', 'tm-contexto', 'tm-precisiones', 'tm-reparto', 'tm-supuestos'].every((id) => sinDatos.includes(`id="${id}"`)) && /class="memoria__pie"/.test(sinDatos) && /data-calc="imprimir"/.test(sinDatos) && (sinDatos.match(/data-camino-panel=/g) || []).length === 3 && !/__BUILD__/.test(html) && !/\{[a-z0-9_]+\}/.test(sinDatos) && /<noscript>/.test(html) && /\/v\/[0-9a-f]{12}\/modelo\.js/.test(html);
    console.log(`${marca(ok)} ${`${pre}${MODELO}`.padEnd(28)} sin JS      el resultado del típico con su ficha, el contexto, las precisiones, el reparto, los supuestos y la memoria; los tres caminos; modelo.js desde /v/<BUILD>/`);
  }
  const calcHtml = readFileSync(join(DIST, 'calculadora', 'index.html'), 'utf8'), portada = readFileSync(join(DIST, 'index.html'), 'utf8');
  console.log(`${marca(/class="puertas"/.test(calcHtml) && /href="\/calculadora\/tu-modelo\/"[^>]*data-puerta-modelo/.test(calcHtml) && /class="portada__calc2"><a class="btn" href="\/calculadora\/tu-modelo\/"/.test(portada))} ${CALC.padEnd(28)} puertas     «Tengo una tarea» / «Ya tengo un modelo» en la calculadora, la línea en la pregunta del modelo y el botón de la portada`);
}
// ================================================================ la precarga (fase 6 de la calculadora)
// De la calculadora a cada simulador con motor continuo: el botón lleva tus números; el simulador abre con ellos (o con
// la opción más cercana, y lo dice), la caja trae la vuelta con tus respuestas y nada escrito en la URL se vuelve HTML.
// Sin parámetros, la caja no sale. A 375 y a 1440, en español y en inglés.
const PRECARGA_JS = `(async () => {
  const wait = (ms) => new Promise((r) => setTimeout(r, ms));
  const errs = [];
  const SIM = __SIM__;
  const api = { jetson: '__correr', 'tu-compu': '__caja', 'memoria-unificada': '__caja', workstation: '__taller', 'servidor-despacho': '__servir' }[SIM.id];
  for (let i = 0; i < 80 && !window[api]; i++) await wait(100);
  const P = window[api];
  if (!P) return JSON.stringify({ ok: false, error: 'sin panel' });
  const caja = document.querySelector('[data-precarga]');
  if (!SIM.espera) { if (!caja.hidden || (P.precarga && P.precarga.aplica)) errs.push('sin parámetros salió la caja'); return JSON.stringify({ ok: errs.length === 0, errs }); }
  if (caja.hidden) errs.push('la caja no salió');
  const t = caja.textContent, e = P.est;
  for (const [k, v] of Object.entries(SIM.espera)) if (e[k] !== v) errs.push(k + ': ' + e[k] + ' ≠ ' + v);
  for (const x of SIM.dice) if (!t.includes(x)) errs.push('no dice «' + x + '»');
  if (caja.querySelector('img, script, i[data-x]')) errs.push('la URL se volvió HTML');
  const a = caja.querySelector('[data-precarga-volver]');
  if (!a || a.getAttribute('href') !== SIM.volver) errs.push('la vuelta: ' + (a && a.getAttribute('href')));
  if (document.documentElement.scrollWidth > innerWidth + 1) errs.push('se sale de ancho: ' + document.documentElement.scrollWidth);
  if (SIM.id === 'servidor-despacho') { for (let i = 0; i < 100 && !window.__servirTabla; i++) await wait(100); if (!window.__servirTabla) errs.push('la tabla del p95 no se llenó'); if (P.demanda !== SIM.demanda) errs.push('la hora pico: ' + P.demanda); }
  return JSON.stringify({ ok: errs.length === 0, errs, texto: t.slice(0, 160) });
})()`;
const VIAJES = [
  { id: 'jetson', q: 'jetson=nx&modelo=l8b&formato=int4&escritorio=no&contexto=1000&calc=lugar%3Dborde%26personas%3D3', espera: { jetson: 'nx', modelo: 'l8b', contexto: 1024, escritorio: false }, dice: ['1,000', '1,024'], volver: '/calculadora/?lugar=borde&personas=3' },
  { id: 'tu-compu', q: 'equipo=rtx-4090&modelo=l8b&formato=q4km&contexto=1500&prompt=1000&so=linux&ttft=2&calc=tu_compu%3Drtx-4090', espera: { equipo: 'rtx-4090', contexto: 4096, prompt: 512, so: 'linux' }, dice: ['1,000', '512'], volver: '/calculadora/?tu_compu=rtx-4090' },
  { id: 'memoria-unificada', q: 'equipo=m5ultra&modelo=q32b&formato=q4km&contexto=1500&prompt=6000&calc=modelo%3Dqwen32', espera: { equipo: 'm5ultra', modelo: 'q32b', contexto: 8192, prompt: 6000 }, dice: ['8,192'], volver: '/calculadora/?modelo=qwen32' },
  { id: 'workstation', q: 'tarjeta=maxq&gpus=2&modo=replicas&modelo=qwen32&de_modelo=%3Ci%20data-x%3ELlama%3C%2Fi%3E&conversaciones=3.8&prompt=4000&calc=personas%3D137', espera: { tarjeta: 'maxq', gpus: 2, modo: 'replicas', modelo: 'qwen32', conversaciones: 1 }, dice: ['3.8', '4,000', 'Llama'], volver: '/calculadora/?personas=137' },
  { id: 'servidor-despacho', q: 'gpu=l40s&gpus=4&n=2&de=4%20%C3%97%20L40S&demanda=1125&personas=300&ttft=2&vel=20&entrada=6000&salida=500&calc=personas%3D300', espera: { opcion: 'B', carga: 'pico' }, dice: ['1,125', '300'], volver: '/calculadora/?personas=300', demanda: 1125 },
  // desde «Corre tu modelo» (fase 4): el formato de la calculadora y el modelo más cercano se dicen; la vuelta, a tu-modelo
  { id: 'jetson', q: 'jetson=agx&modelo=l8b&formato=int4&escritorio=no&contexto=8192&de_formato_p=16%20bits&desde=tu-modelo&calc=modelo%3Dllama8%26lugar%3Dborde', espera: { jetson: 'agx', modelo: 'l8b', formato: 'int4', contexto: 16384 }, dice: ['16 bits', '8,192', '16,384'], volver: '/calculadora/tu-modelo/?modelo=llama8&lugar=borde' },
  { id: 'workstation', q: 'tarjeta=maxq&gpus=1&modo=replicas&modelo=llama70&de_modelo=gpt-oss-120b&conversaciones=1&prompt=6000&desde=tu-modelo&calc=modelo%3Dgptoss120%26personas%3D30', espera: { tarjeta: 'maxq', gpus: 1, modelo: 'llama70' }, dice: ['gpt-oss-120b'], volver: '/calculadora/tu-modelo/?modelo=gptoss120&personas=30' },
];
for (const V of VIAJES) for (const [pre, label, args] of [['', '375', ['--width', '375', '--height', '812', '--mobile', '--light']], ['/en', 'en 1440', ['--width', '1440', '--height', '900', '--dark']]]) {
  if (!quiero('precarga')) continue;
  const url = `${pre}/simuladores/${V.id}/`;
  const sim = { ...V, volver: pre + V.volver };
  const v = await run(['--url', `${BASE}${url}?${V.q}`, '--wait', '1500', ...args, ...(SHOT ? ['--shot', join(SHOT, `precarga-${V.id}-${label.replace(' ', '-')}.png`)] : [])], PRECARGA_JS.replace('__SIM__', JSON.stringify(sim)));
  console.log(`${marca(v && v.ok && !v.erroresConsola)} ${url.padEnd(28)} precarga ${label.padEnd(7)} ${JSON.stringify(v)}`);
}
for (const V of VIAJES.filter((v, i, a) => a.findIndex((w) => w.id === v.id) === i)) {
  if (!quiero('precarga')) continue;
  const v = await run(['--url', `${BASE}/simuladores/${V.id}/`, '--wait', '1200', '--width', '1024', '--height', '900', '--light'], PRECARGA_JS.replace('__SIM__', JSON.stringify({ id: V.id, espera: null })));
  console.log(`${marca(v && v.ok && !v.erroresConsola)} ${`/simuladores/${V.id}/`.padEnd(28)} sin params  ${JSON.stringify(v)}`);
}
if (quiero('precarga')) {
  // la calculadora: el botón de cada escalón lleva los números (la vista que usa el navegador, sin JS en el HTML)
  const vista = readFileSync(join(DIST, 'calculadora-vista.js'), 'utf8');
  console.log(`${marca(/export function urlPrecarga/.test(vista) && /simuladores\/\$\{id\}\/\?/.test(vista))} ${CALC.padEnd(28)} precarga    la vista de la calculadora lleva tus números a los 4 simuladores`);
}
// ================================================================ la guía (fase 7 de la calculadora)
// /calculadora/guia/ con la consulta del enlace permanente: la guía se recalcula con tus números (300 personas: el
// circuito A no pasa), cada prueba con su renglón para anotar, la vuelta a la calculadora con tus respuestas, el título
// de la impresión, sin salirse de ancho ni marcadores sueltos. Sin JS trae la de los típicos; cada enlace interno existe.
const GUIA_JS = `(async () => {
  const wait = (ms) => new Promise((r) => setTimeout(r, ms));
  const q = (s) => document.querySelector(s);
  const errs = [];
  const P = __P__;
  await wait(400);
  for (let i = 0; i < 150 && (q('#calc-res').getAttribute('aria-busy') || !document.title); i++) await wait(100);
  if (q('#calc-res').getAttribute('aria-busy')) errs.push('no terminó de calcular');
  const pruebas = [...document.querySelectorAll('[data-prueba]')].map((x) => x.dataset.prueba);
  for (const id of P.hay) if (!pruebas.includes(id)) errs.push('falta la prueba ' + id);
  for (const id of P.no_pasa || []) if (!q('[data-prueba="' + id + '"] .chip--no')) errs.push(id + ' debía decir que no pasa');
  if (!document.querySelectorAll('.guia-pr__anota').length) errs.push('sin renglón para anotar');
  const volver = q('.guia-volver a');
  if (!volver || volver.getAttribute('href') !== P.volver) errs.push('la vuelta: ' + (volver && volver.getAttribute('href')));
  const vis = q('#calc-res').innerText;
  if (/undefined|NaN|\\{[a-z_]+\\}/.test(vis)) errs.push('marcadores: ' + (vis.match(/.{0,30}(undefined|NaN|\\{[a-z_]+\\}).{0,30}/) || [''])[0]);
  if (!q('.memoria__pie') || /__BUILD__/.test(q('.memoria__pie').textContent)) errs.push('el pie sin BUILD');
  if (q('.memoria__enlace a') && q('.memoria__enlace a').getAttribute('href') !== location.href) errs.push('el enlace del pie no es esta página');
  if (document.documentElement.scrollWidth > innerWidth + 1) errs.push('se sale de ancho: ' + document.documentElement.scrollWidth);
  const antes = document.title;
  dispatchEvent(new Event('beforeprint'));
  const imp = document.title;
  dispatchEvent(new Event('afterprint'));
  if (imp === antes || document.title !== antes) errs.push('el título de la impresión: ' + imp);
  return JSON.stringify({ ok: errs.length === 0, errs, titulo: (q('.guia-res .res__t') || {}).textContent, pruebas: pruebas.length, imprime: imp });
})()`;
const GUIA = '/calculadora/guia/';
const VIAJES_GUIA = [
  { pre: '', q: 'personas=300', hay: ['ttft_p95', 'tok_s_n', 'circuito_a', 'ups'], no_pasa: ['circuito_a'], label: '375', args: ['--width', '375', '--height', '812', '--mobile', '--light'] },
  { pre: '', q: 'tarea=vision&camaras=40', hay: ['v_sin_perder', 'v_latencia', 'v_red', 'v_disco'], label: '1440 oscuro', args: ['--width', '1440', '--height', '900', '--dark'] },
  { pre: '/en', q: 'tarea=audio', hay: ['a_rtfx', 'a_noche', 'luz_torre'], label: 'en 375', args: ['--width', '375', '--height', '812', '--mobile', '--light'] },
  { pre: '/en', q: 'salir=si', hay: ['api_ttft', 'api_costo'], label: 'en 1440', args: ['--width', '1440', '--height', '900', '--dark'] },
  // «Corre tu modelo» (fase 4): el camino del modelo, con la vuelta a /calculadora/tu-modelo/ (sin «tarea»)
  { pre: '', q: 'tarea=modelo&modelo=ergo&formato=bf16', hay: ['m_arranque', 'm_caben', 'm_tok_s_banda', 'm_ttft', 'm_cable', 'm_tumbar', 'm_examen', 'circuito_a_dgx'], volver: '/calculadora/tu-modelo/?modelo=ergo&formato=bf16', label: 'modelo 375', args: ['--width', '375', '--height', '812', '--mobile', '--light'] },
  { pre: '/en', q: 'tarea=modelo&modelo=kimi_k3', hay: ['m_arranque_b300', 'm_caben', 'm_tok_s_banda', 'm_luz_b300'], volver: '/calculadora/tu-modelo/?modelo=kimi_k3', label: 'en modelo', args: ['--width', '1440', '--height', '900', '--dark'] },
];
for (const V of VIAJES_GUIA) {
  if (!quiero('guia')) continue;
  const url = `${V.pre}${GUIA}?${V.q}`;
  const P = { ...V, volver: V.volver ? `${V.pre}${V.volver}` : `${V.pre}/calculadora/?${V.q}` };
  const v = await run(['--url', BASE + url, '--wait', '1500', ...V.args, ...(SHOT ? ['--shot', join(SHOT, `guia-${V.label.replace(' ', '-')}.png`), '--full'] : [])], GUIA_JS.replace('__P__', JSON.stringify(P)));
  console.log(`${marca(v && v.ok && !v.erroresConsola)} ${url.padEnd(28)} ${V.label.padEnd(11)} ${JSON.stringify(v)}`);
}
if (quiero('guia')) {
  for (const pre of ['', '/en']) {
    // sin JavaScript: la guía de los típicos ya viene en el HTML; cada enlace interno lleva a un archivo de dist/ (y a su ancla)
    const html = readFileSync(join(DIST, pre.slice(1), 'calculadora', 'guia', 'index.html'), 'utf8');
    const sinDatos = html.replace(/<script[\s\S]*?<\/script>/g, '');
    const faltan = [];
    if ((sinDatos.match(/data-prueba="/g) || []).length < 4) faltan.push('las pruebas');
    if (!/tabla--partes/.test(sinDatos) || !/class="guia-lista"/.test(sinDatos) || !/class="memoria__pie"/.test(sinDatos) || !/data-calc="imprimir"/.test(sinDatos)) faltan.push('partes, índice, pie o imprimir');
    if (/__BUILD__|\{[a-z0-9_]+\}|undefined|NaN/.test(sinDatos)) faltan.push('marcadores o __BUILD__');
    for (const [, href] of sinDatos.matchAll(/href="(\/[^"]*)"/g)) {
      const [ruta, ancla] = href.split('#');
      const limpio = ruta.split('?')[0].replace(/^\/v\/[^/]+(?=\/)/, '');   // el CSS versionado: /v/<BUILD>/arma.css → /arma.css (el rewrite)
      const f = join(DIST, limpio.slice(1), limpio.endsWith('/') ? 'index.html' : '');
      if (!existsSync(f)) { faltan.push('no existe ' + href); continue; }
      if (ancla && !readFileSync(f, 'utf8').includes(`id="${ancla}"`)) faltan.push('sin ancla ' + href);
    }
    const calc = readFileSync(join(DIST, pre.slice(1), 'calculadora', 'index.html'), 'utf8');
    if (!calc.includes(`data-guia href="${pre}/calculadora/guia/"`)) faltan.push('la calculadora no enlaza la guía');
    console.log(`${marca(!faltan.length)} ${`${pre}${GUIA}`.padEnd(28)} sin JS      la guía de los típicos (partes, índice, pruebas, pie), cada enlace interno con su ancla, y la calculadora la enlaza${faltan.length ? ' · falta: ' + [...new Set(faltan)].slice(0, 6).join(', ') : ''}`);
  }
}
if (quiero('base')) {
  // sin JavaScript: el HTML del build ya trae el flujo, las cuentas y la tabla (lo revisa el DOM antes de que corra app.js)
  const html = readFileSync(join(DIST, RETO.slice(1), 'index.html'), 'utf8');
  const sinScripts = html.replace(/<script\b[^>]*src=[^>]*><\/script>/g, '');
  const ok = /<svg[^>]*class="dg__svg"/.test(sinScripts) && (sinScripts.match(/class="dg-node /g) || []).length === 5 && /class="fv"/.test(sinScripts) && (sinScripts.match(/<td class="(no-)?cumple"/g) || []).length === 12;
  console.log(`${marca(ok)} ${RETO.padEnd(28)} sin JS      SVG del flujo con 5 piezas, la capa de réplicas y la tabla del p95 (12 celdas) en el HTML`);
}
if (quiero('base')) {
const s = await run(['--url', BASE + '/', '--wait', '2500', '--webgl', '--width', '1024', '--height', '800', '--light'], SW);
const swOk = s && s.controller && PAGES.every((p) => s.cached.includes(p)) && ['/modelo.js', '/modelo-vista.js', '/motor/tu-ficha.mjs', '/motor/ficha.mjs'].every((f) => s.cached.includes(f)) && s.cached.includes('/motor/servidor.mjs') && s.cached.includes('/torre.js') && s.cached.includes('/rack.js') && s.cached.includes('/motor3d.js') && s.cached.includes('/wrx90.js') && s.cached.includes('/armado.js') && s.cached.includes('/correr.js') && s.cached.includes('/jetson.js') && s.cached.includes('/motor/jetson.mjs') && s.cached.includes('/enchufar.js') && s.cached.includes('/enchufalo.js') && s.cached.includes('/motor/electrico.mjs') && s.cached.includes('/servir.js') && s.cached.includes('/despacho.js') && s.cached.includes('/finde.js') && s.cached.includes('/cuarto.js') && s.cached.includes('/motor/cuarto.mjs') && s.cached.includes('/caja.js') && s.cached.includes('/tu-compu.js') && s.cached.includes('/memoria-unificada.js') && s.cached.includes('/motor/caja.mjs') && ['/taller.js', '/workstation.js', '/visita.js', '/escala.js', '/motor/workstation.mjs', '/motor/escala.mjs', '/motor/paralelo.mjs', '/pod.js', '/fila.js', '/motor/fila.mjs', '/dgx.js', '/caminos.js', '/motor/caminos.mjs', '/calculadora.js', '/calculadora-vista.js', '/calculadora-worker.js', '/calculadora/tablas.json', '/motor/dimensionar.mjs', '/motor/vision.mjs', '/motor/tanda.mjs', '/motor/ficha.mjs'].every((f) => s.cached.includes(f)) && CASOS.every((p) => s.cached.includes(p)) && s.titulo && s.titulo.includes('Hazle una pregunta') && s.corre && s.threeOk && s.tres;
console.log(`${marca(swOk)} sin conexión: ${JSON.stringify(s)}`);
}
// ================================================================ el inglés (fase 8B): /en/…
// Cada página en inglés: no se sale de ancho a 375 y a 1440, sin errores; ya cargada, el texto que se ve no tiene
// restos de español; sin JavaScript trae lang="en", sus hreflang, el enlace a la misma página en español, ningún
// enlace interno sin /en/ y ningún marcador suelto; y el service worker guarda las dos versiones.
const EN_PAGES = ['/', '/casos/', ...PAGES.filter((p) => p !== '/'), ...CASOS.filter((p) => p !== '/casos/'), DESPACHO].filter((p, i, a) => a.indexOf(p) === i).map((p) => `/en${p}`);
const RESTOS = `(() => {
  const ok = /\\b(Querétaro|México|Español|español|IA Privada|NOM-001-SEDE-2012|tinaco|licitación pública|Unidad de Transparencia)\\b/g;
  const pal = /(?<![\\p{L}\\d_-])(de|del|la|las|el|los|con|por|para|una|que|cada|más|sin|desde|hasta|según|pero|también|y|o)(?![\\p{L}\\d_-])/giu;
  const malos = [];
  document.querySelectorAll('pre.proy-cod').forEach((x) => x.remove());   // el código de los kits va en español (lang="es") y la página lo avisa
  for (const t of document.body.innerText.split(/\\n|(?<=[.!?:;])\\s+/)) { const x = t.replace(ok, ''); if (/[áéíóúñ¿¡]/i.test(x) || (x.match(pal) || []).length >= 2) malos.push(t.trim().slice(0, 100)); }
  return JSON.stringify({ ok: malos.length === 0 && document.documentElement.lang === 'en', lang: document.documentElement.lang, malos: malos.slice(0, 6) });
})()`;
if (quiero('ingles')) {
  offline = false;   // (la prueba de «sin conexión» de arriba apagó el servidor)
  if (!existsSync(join(DIST, 'en', 'index.html'))) { console.log(`${marca(false)} /en/ no existe en dist/`); }
  else {
    for (const p of EN_PAGES) for (const [label, args] of [['375', ['--webgl', '--width', '375', '--height', '812', '--mobile', '--light']], ['1440 oscuro', ['--webgl', '--width', '1440', '--height', '900', '--dark']]]) {
      const v = await run(['--url', BASE + p, '--wait', '1500', ...args], OVERFLOW);
      const ok = v && v.a.wide === 0 && v.b.wide === 0 && v.a.scrollWidth <= v.a.innerWidth && v.b.scrollWidth <= v.b.innerWidth && !v.erroresConsola;
      console.log(`${marca(ok)} ${p.padEnd(31)} ${label.padEnd(11)} ${v ? `ancho ${v.a.scrollWidth}/${v.a.innerWidth}, abierto ${v.b.scrollWidth}/${v.b.innerWidth}${v.b.wide ? ' · ' + v.b.sample.join(' ') : ''}${v.erroresConsola ? ' · ' + v.erroresConsola.join(' ') : ''}` : 'sin resultado'}`);
      if (label === '375') {
        const r = await run(['--url', BASE + p, '--wait', '1500', ...args], RESTOS);
        console.log(`${marca(r && r.ok)} ${p.padEnd(31)} restos     ${JSON.stringify(r)}`);
      }
    }
    for (const p of EN_PAGES) {
      const html = readFileSync(join(DIST, p.slice(1), 'index.html'), 'utf8');
      const base = p.replace(/^\/en/, '');
      const sinScripts = html.replace(/<script[\s\S]*?<\/script>/g, '');
      const faltan = [];
      if (!/<html lang="en"/.test(html)) faltan.push('lang');
      if (!html.includes(`hreflang="es" href="https://armaservidor.trueml.app${base}"`) || !html.includes(`hreflang="en" href="https://armaservidor.trueml.app${p}"`)) faltan.push('hreflang');
      if (!html.includes(`<a class="idioma" href="${base}" hreflang="es"`)) faltan.push('el enlace al español');
      const sinIdioma = html.replace(/<a class="idioma"[^>]*>/g, '');   // (el selector va al español a propósito)
      if (/href="\/(simuladores|casos)\//.test(sinIdioma) || /href="\/"/.test(sinIdioma)) faltan.push('un enlace interno sin /en/');
      const sinCodigo = sinScripts.replace(/<pre class="proy-cod[^]*?<\/pre>/g, '');   // las llaves de Python no son marcadores
      if (/\{[a-z0-9_]+\}/.test(sinCodigo)) faltan.push('marcadores sueltos: ' + sinCodigo.match(/\{[a-z0-9_]+\}/g).slice(0, 3).join(' '));
      if (!/piezas-en\.js/.test(html)) faltan.push('piezas-en.js');
      console.log(`${marca(!faltan.length)} ${p.padEnd(31)} sin JS      lang="en", hreflang, enlace al español, enlaces con /en/, sin marcadores sueltos${faltan.length ? ' · falta: ' + faltan.join(', ') : ''}`);
      // y la página en español enlaza a esta
      const es = readFileSync(join(DIST, base.slice(1), 'index.html'), 'utf8');
      const okEs = es.includes(`<a class="idioma" href="${p}" hreflang="en"`) && /<html lang="es"/.test(es);
      console.log(`${marca(okEs)} ${base.padEnd(31)} sin JS      la página en español enlaza a ${p}`);
    }
    const s = await run(['--url', BASE + '/en/', '--wait', '2500', '--webgl', '--width', '1024', '--height', '800', '--light'], SW.replace(`f.src = '${RETO}'`, `f.src = '/en${RETO}'`));
    const okSw = s && s.controller && EN_PAGES.every((p) => s.cached.includes(p)) && PAGES.every((p) => s.cached.includes(p)) && s.cached.includes('/piezas-en.js') && s.titulo && s.titulo.includes('Ask It a Question') && s.corre;
    console.log(`${marca(okSw)} sin conexión (inglés): ${JSON.stringify({ ...s, cached: s ? s.cached.filter((x) => x.startsWith('/en/')).length + ' páginas /en/' : null })}`);
  }
}

server.close();
console.log(bad ? `\n✗ ${bad} problema(s)` : '\n✓ todo bien');
process.exit(bad ? 1 : 0);
