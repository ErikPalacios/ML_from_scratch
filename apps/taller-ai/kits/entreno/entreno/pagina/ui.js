/* Entreno · la página local. Habla con `uv run entreno ui` (entreno/ui.py) y nada más: sin internet, sin librerías. */
(function () {
  'use strict';
  const TOKEN = document.querySelector('meta[name="entreno-token"]').content;
  const vista = document.getElementById('vista');
  const nav = document.getElementById('nav');
  const ruta = document.getElementById('ruta');
  let semana = null;

  // ------------------------------------------------------------ utilidades
  const esc = (t) => String(t == null ? '' : t).replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c]);
  const $ = (sel, raiz) => (raiz || document).querySelector(sel);
  const $$ = (sel, raiz) => Array.from((raiz || document).querySelectorAll(sel));

  async function api(camino, cuerpo) {
    const r = await fetch(camino, {
      method: cuerpo === undefined ? 'GET' : 'POST',
      headers: { 'X-Entreno-Token': TOKEN, 'Content-Type': 'application/json' },
      body: cuerpo === undefined ? undefined : JSON.stringify(cuerpo),
    });
    let datos;
    try { datos = await r.json(); } catch (e) { throw new Error('La respuesta no se entendió (' + r.status + ').'); }
    if (!r.ok) throw new Error(datos.error || ('Error ' + r.status));
    return datos;
  }

  let reloj;
  function aviso(texto) {
    const el = document.getElementById('aviso');
    el.textContent = texto;
    el.classList.add('on');
    clearTimeout(reloj);
    reloj = setTimeout(() => el.classList.remove('on'), 2600);
  }

  async function copiar(texto) {
    try { await navigator.clipboard.writeText(texto); aviso('Copiado'); }
    catch (e) { aviso('No pude copiar: selecciónalo a mano'); }
  }

  function fallo(el, error) {
    el.innerHTML = '<div class="e-mal">' + esc(error.message || error) + '</div>';
  }

  // ------------------------------------------------------------ markdown chiquito (lo que usan los ENUNCIADO.md)
  function enLinea(texto) {
    const guardados = [];
    const guarda = (html) => '\u0000' + (guardados.push(html) - 1) + '\u0000';
    let t = esc(texto);
    t = t.replace(/`([^`]+)`/g, (_, c) => guarda('<code>' + c + '</code>'));
    t = t.replace(/\[([^\]]+)\]\((https?:\/\/[^)\s]+)\)/g, (_, txt, url) => guarda('<a href="' + url + '" target="_blank" rel="noopener noreferrer">' + txt + '</a>'));
    t = t.replace(/https?:\/\/[^\s<)]+[^\s<).,;:·]/g, (url) => guarda('<a href="' + url + '" target="_blank" rel="noopener noreferrer">' + url + '</a>'));
    t = t.replace(/\*\*([^*]+)\*\*/g, '<strong>$1</strong>');
    t = t.replace(/(^|[^*\w])\*([^*\s][^*]*)\*(?!\w)/g, '$1<em>$2</em>');
    return t.replace(/\u0000(\d+)\u0000/g, (_, i) => guardados[+i]);
  }

  function markdown(texto) {
    const lineas = texto.replace(/\r\n/g, '\n').split('\n');
    const html = [];
    let parrafo = [];
    let lista = null; // {tipo: 'ul'|'ol', items: [[líneas]]}
    const cierraParrafo = () => { if (parrafo.length) { html.push('<p>' + enLinea(parrafo.join(' ')) + '</p>'); parrafo = []; } };
    const cierraLista = () => {
      if (!lista) return;
      html.push('<' + lista.tipo + '>' + lista.items.map((it) => '<li>' + bloqueDeItem(it) + '</li>').join('') + '</' + lista.tipo + '>');
      lista = null;
    };
    for (let i = 0; i < lineas.length; i++) {
      const linea = lineas[i];
      const limpia = linea.trim();
      const cerca = limpia.match(/^(```|~~~)/);
      if (cerca && !(lista && /^\s{2,}/.test(linea))) {
        cierraParrafo(); cierraLista();
        const codigo = [];
        for (i++; i < lineas.length && !lineas[i].trim().startsWith(cerca[1]); i++) codigo.push(lineas[i]);
        html.push('<pre><code>' + esc(codigo.join('\n')) + '</code></pre>');
        continue;
      }
      if (!limpia) { cierraParrafo(); if (lista && !(lineas[i + 1] || '').match(/^\s{2,}\S|^\s*([-*]|\d+\.)\s/)) cierraLista(); continue; }
      const titulo = linea.match(/^(#{1,4})\s+(.*)$/);
      if (titulo) { cierraParrafo(); cierraLista(); const n = Math.min(titulo[1].length, 3); html.push('<h' + n + '>' + enLinea(titulo[2]) + '</h' + n + '>'); continue; }
      const item = linea.match(/^\s{0,1}([-*]|\d+\.)\s+(.*)$/);
      if (item) {
        cierraParrafo();
        const tipo = /\d/.test(item[1]) ? 'ol' : 'ul';
        if (lista && lista.tipo !== tipo) cierraLista();
        if (!lista) lista = { tipo, items: [] };
        lista.items.push([item[2]]);
        continue;
      }
      if (lista && /^\s{2,}/.test(linea)) { lista.items[lista.items.length - 1].push(linea.replace(/^\s{2,4}/, '')); continue; }
      cierraLista();
      parrafo.push(limpia);
    }
    cierraParrafo(); cierraLista();
    return html.join('\n');
  }

  function bloqueDeItem(lineasItem) {
    // un item puede traer un bloque de código o párrafos sangrados adentro
    if (lineasItem.some((l) => /^\s*(```|~~~)/.test(l))) {
      const interior = markdown(lineasItem.join('\n'));
      return interior.replace(/^<p>([\s\S]*?)<\/p>/, '$1');
    }
    return enLinea(lineasItem.map((l) => l.trim()).filter(Boolean).join(' '));
  }

  // ------------------------------------------------------------ tema y marca
  function ponTema(t) {
    if (t === 'light' || t === 'dark') document.documentElement.setAttribute('data-theme', t);
    else document.documentElement.removeAttribute('data-theme');
    try { if (t === 'auto') localStorage.removeItem('entreno-tema'); else localStorage.setItem('entreno-tema', t); } catch (e) { /* sin almacenamiento: solo esta vez */ }
    $$('.d-tema button').forEach((b) => b.setAttribute('aria-pressed', String(b.dataset.tema === t)));
  }
  $$('.d-tema button').forEach((b) => b.addEventListener('click', () => ponTema(b.dataset.tema)));
  let temaGuardado = 'auto';
  try { temaGuardado = localStorage.getItem('entreno-tema') || 'auto'; } catch (e) { /* nada */ }
  ponTema(temaGuardado);
  if (window.TrueMLMark) document.getElementById('marca').innerHTML = window.TrueMLMark.mark(true, null);

  // ------------------------------------------------------------ piezas
  const ESTADOS = { paso: 'pasó', fallo: 'falló', pendiente: 'pendiente' };
  const estadoHTML = (e) => '<span class="e-estado ' + e + '">' + ESTADOS[e] + '</span>';

  // De qué tema es: «Terminal · Buscar archivos por tamaño (find, du)».
  const areaHTML = (a) => a ? '<span class="e-area ' + esc(a.toLowerCase()) + '">' + esc(a) + '</span>' : '';
  const temaHTML = (ej) => ej.tema ? '<p class="e-tema">' + areaHTML(ej.area) + '<span>' + esc(ej.tema) + '</span></p>' : '';

  function tarjetaEj(ej) {
    return '<a class="e-ej ' + ej.estado + (ej.para_hoy ? ' hoy' : '') + '" href="#/ej/' + encodeURIComponent(ej.corto) + '">' +
      '<div class="e-ej-top"><span class="e-num">' + esc(ej.numero === 'sab' ? 'sábado' : ej.numero) + '</span>' +
      '<span class="e-fila">' + (ej.para_hoy ? '<span class="e-hoy-tag">para hoy</span>' : '') + estadoHTML(ej.estado) + '</span></div>' +
      '<h3>' + esc(ej.titulo) + '</h3>' + temaHTML(ej) +
      '<div class="e-meta"><span class="e-chip">' + esc(ej.tipo_nombre) + '</span><span>≈ ' + esc(ej.minutos) + ' min</span></div></a>';
  }

  function avisosMaquina(s) {
    let html = '';
    if (s.faltan && s.faltan.length) {
      html += '<div class="e-aviso"><b>Faltan programas en esta máquina.</b> Sin ellos algunos ejercicios no corren:<ul>' +
        s.faltan.map((f) => '<li><code>' + esc(f.programa) + '</code>: ' + esc(f.como) + '</li>').join('') + '</ul></div>';
    }
    if (s.disco_windows) {
      html += '<div class="e-aviso"><b>El kit está en el disco de Windows</b> (<code>/mnt/…</code>): ahí todo corre lento y con permisos raros. Cópialo a tu carpeta de Linux (<code>cp -r … ~/entreno</code>) y arráncalo desde ahí.</div>';
    }
    return html;
  }

  const DIA = [
    ['1 · Hoy', '1 min', 'Abre esta página (o <code>uv run entreno hoy</code>). Te marca en amarillo qué toca: uno o dos ejercicios cortos.'],
    ['2 · Inspecciona', '3 min', 'Mira los datos antes de escribir nada: <code>ls</code>, <code>head</code>, <code>wc</code>. Contestas 2–3 preguntas con número exacto; cambian con cada semilla.'],
    ['3 · Escribe', '15 min', 'Lee el enunciado, escribe tu función o comando en su carpeta <code>solucion/</code> (en VS Code) y dale <b>Revisar</b>: corre las pruebas con 3 semillas, o sea con 3 juegos de datos que no has visto.'],
    ['4 · Predice', '2 min', 'Te enseña un comando; escribes qué crees que imprime y luego lo ves. Acertar no es requisito: pensarlo antes es el ejercicio.'],
    ['5 · Bitácora', '3 min', 'Una línea de qué te costó. Lo que cuesta es lo que vas a repasar.'],
  ];

  // la hoja de las semanas de terminal, en hojas.trueml.app
  const HOJA_TERMINAL = '<a href="https://hojas.trueml.app/terminal/" target="_blank" rel="noopener noreferrer">Hoja de terminal ↗</a>';

  // ------------------------------------------------------------ inicio
  async function inicio() {
    ruta.textContent = 'esta semana';
    nav.innerHTML = '<a href="#hoy">Para hoy</a><a href="#semana">La semana</a><a href="#dia">Cómo funciona un día</a><a href="#bitacora">Bitácora</a>' + HOJA_TERMINAL;
    document.title = 'Entreno';
    let s;
    try { s = semana = await api('/api/semana'); } catch (e) { return fallo(vista, e); }
    ruta.textContent = 'semana ' + s.semana;
    document.title = 'Entreno · semana ' + s.semana;
    const hoy = s.ejercicios.filter((e) => e.para_hoy);
    const p = s.predicciones;
    vista.innerHTML =
      '<section class="e-hero"><span class="d-pill">Semana ' + esc(s.semana) + ' · ' + s.ejercicios.length + ' ejercicios</span>' +
      '<h1>' + esc(s.titulo) + '</h1>' +
      '<p class="d-lead">25–30 minutos al día. Lo tecleas tú; la página corre las pruebas y lleva la cuenta. Para los comandos, ten a la mano la <a href="https://hojas.trueml.app/terminal/" target="_blank" rel="noopener noreferrer">Hoja de terminal</a>.</p>' +
      '<div class="d-stats e-stats"><div><b>' + s.pasados + '/' + s.ejercicios.length + '</b><span>ejercicios pasados</span></div>' +
      '<div><b>' + p.aciertos + '/' + p.total + '</b><span>predicciones acertadas</span></div>' +
      '<div><b>' + p.racha + '</b><span>racha (mejor: ' + p.mejor_racha + ')</span></div></div></section>' +
      '<div class="e-main">' + avisosMaquina(s) +
      '<section class="d-sec" id="hoy"><div class="d-card e-hoy"><h3>Para hoy</h3>' +
      (hoy.length ? '<div class="e-hoy-lista">' + hoy.map((e) => '<a href="#/ej/' + encodeURIComponent(e.corto) + '">' + '<span class="e-hoy-nom">' + esc(e.numero) + ' · ' + esc(e.titulo) + temaHTML(e) + '</span><span>' + esc(e.tipo_nombre) + ' · ≈ ' + esc(e.minutos) + ' min</span></a>').join('') + '</div>'
        : '<p class="d-txt">Pasaste toda la semana ' + esc(s.semana) + '. La semana ' + esc(s.semana + 1) + ' (' + esc(s.siguiente_titulo) + ') y los repasos llegan en la próxima actualización del kit.</p>') +
      '</div></section>' +
      '<section class="d-sec" id="semana"><div class="d-h2"><span class="d-tag">Semana ' + esc(s.semana) + '</span><h2>Los ejercicios</h2></div>' +
      '<div class="e-tablero">' + s.ejercicios.map(tarjetaEj).join('') + '</div></section>' +
      '<section class="d-sec" id="dia"><div class="d-h2"><span class="d-tag">Rutina</span><h2>Cómo funciona un día</h2></div>' +
      '<p class="d-p">Entreno no es un curso: es práctica corta todos los días, como el gimnasio. Cada ejercicio tiene datos de <b>Alba</b>, el marketplace ficticio de Sensei, y una <b>semilla</b> (un número que decide qué datos salen). Las pruebas usan 3 semillas para que tu código sirva con datos que no has visto, no solo con los de tu prueba.</p>' +
      '<ol class="e-pasos">' + DIA.map((d) => '<li><i>' + d[1] + '</i><b>' + d[0] + '</b><span>' + d[2] + '</span></li>').join('') + '</ol>' +
      '<p class="d-nota">Todo lo que haces aquí queda en <code>progreso.sqlite</code>, <code>taller/progreso.json</code> y <code>BITACORA.md</code>, igual que desde la terminal. El kit está en <code>' + esc(s.kit) + '</code>.</p></section>' +
      '<section class="d-sec" id="bitacora">' + panelBitacora(null) + '</section>' +
      '</div>';
    montarBitacora(null);
  }

  // ------------------------------------------------------------ ejercicio
  async function ejercicio(corto) {
    let d;
    try { d = await api('/api/ejercicio?id=' + encodeURIComponent(corto)); } catch (e) { return fallo(vista, e); }
    if (!semana) { try { semana = await api('/api/semana'); } catch (e) { /* el estado es opcional aquí */ } }
    const info = semana && semana.ejercicios.find((e) => e.id === d.id);
    const estado = info ? info.estado : 'pendiente';
    document.title = (d.numero === 'sab' ? 'Sábado' : d.numero) + ' · ' + d.titulo + ' · Entreno';
    ruta.textContent = 'semana ' + d.semana + ' · ' + (d.numero === 'sab' ? 'sábado' : d.numero);
    const enlaces = [['#enunciado', 'Enunciado'], ['#tu-solucion', 'Tu solución']];
    if (d.preguntas) enlaces.push(['#inspeccionar', 'Inspeccionar']);
    if (d.predicciones) enlaces.push(['#predecir', 'Predecir']);
    enlaces.push(['#revisar', 'Revisar'], ['#bitacora', 'Bitácora']);
    nav.innerHTML = '<a href="#/">← Semana</a>' + enlaces.map((e) => '<a href="' + e[0] + '">' + e[1] + '</a>').join('') + HOJA_TERMINAL;

    const archivos = d.archivos.length
      ? '<p class="d-nota">Escribes: ' + d.archivos.map((a) => '<code>' + esc(a) + '</code>' + (d.existen.includes(a) ? ' ✓' : ' (todavía no existe)')).join(', ') + '</p>'
      : '';
    const conBug = d.con_bug.length ? '<p class="d-nota">El archivo de partida está junto al enunciado: ' + d.con_bug.map((a) => '<code>' + esc(d.carpeta + '/' + a) + '</code>').join(', ') + '. Cópialo a tu carpeta y arréglalo ahí.</p>' : '';
    const deTerminal = d.interactivo ? '' : '<p class="d-nota">Para probar a mano con datos: <code>uv run entreno datos ' + esc(d.numero) + '</code> te dice dónde quedaron.</p>';

    vista.innerHTML =
      '<section class="e-cab"><a class="d-back" href="#/">← La semana</a>' +
      '<div class="e-fila"><span class="d-pill">' + esc(d.tipo_nombre) + ' · ≈ ' + esc(d.minutos) + ' min</span>' + estadoHTML(estado) + (info && info.para_hoy ? '<span class="e-hoy-tag">para hoy</span>' : '') + '</div>' +
      '<h1>' + esc(d.numero === 'sab' ? 'Sábado' : d.numero) + ' · ' + esc(d.titulo) + '</h1>' + temaHTML(d) +
      (d.conceptos.length ? '<div class="e-meta">' + d.conceptos.map((c) => '<span class="e-chip">' + esc(c) + '</span>').join('') + '</div>' : '') +
      '</section>' +
      '<div class="e-dos">' +
      '<article class="d-card e-md" id="enunciado">' + markdown(d.enunciado) + '</article>' +
      '<aside class="e-lado">' +
      '<div class="d-card" id="tu-solucion"><h3>Tu solución</h3>' +
      (d.interactivo ? '<p class="d-txt">Este ejercicio no lleva archivo: se contesta aquí abajo (o en la terminal).</p>'
        : '<div class="e-ruta"><code>' + esc(d.solucion) + '/</code><button class="e-mini" type="button" data-copiar="' + esc(d.solucion_absoluta) + '">Copiar ruta</button></div>' + archivos + conBug) +
      '<div class="e-fila"><button class="d-btn d-btn2 e-chica" type="button" id="abrir">Abrir en VS Code</button></div>' + deTerminal + '</div>' +
      (d.preguntas ? panelInspeccion(d) : '') +
      (d.predicciones ? panelPrediccion(d) : '') +
      panelRevisar(d) +
      '<div class="d-card" id="bitacora">' + panelBitacora(d) + '</div>' +
      '</aside></div>';

    $$('[data-copiar]').forEach((b) => b.addEventListener('click', () => copiar(b.dataset.copiar)));
    $('#abrir').addEventListener('click', async () => {
      try { const r = await api('/api/abrir', { id: d.corto }); aviso(r.ok ? 'Abriendo VS Code…' : 'No encontré VS Code'); if (!r.ok) alert(r.mensaje); }
      catch (e) { aviso(e.message); }
    });
    if (d.preguntas) montarInspeccion(d);
    if (d.predicciones) montarPrediccion(d);
    montarRevisar(d);
    montarBitacora(d);
    const ancla = location.hash.split('#')[2];
    if (ancla) { const el = document.getElementById(ancla); if (el) el.scrollIntoView(); } else window.scrollTo(0, 0);
  }

  // ------------------------------------------------------------ revisar
  function panelRevisar(d) {
    const que = d.interactivo
      ? (d.tipo === 'predice' ? 'Revisa que ya predijiste todos los comandos.' : 'Revisa que contestaste todas las preguntas bien en una misma vuelta.')
      : 'Corre las pruebas de tu solución con 3 semillas nuevas (3 juegos de datos distintos). Primero revisa los nombres: <code>t</code>, <code>d</code>, <code>df2</code> o <code>tmp</code> no pasan.';
    return '<div class="d-card e-panel" id="revisar"><h3>Revisar</h3><p class="d-txt">' + que + '</p>' +
      '<div class="e-fila"><button class="d-btn e-chica" type="button" id="btn-revisar">Revisar</button></div>' +
      '<div class="e-res" id="res-revisar" aria-live="polite"></div></div>';
  }

  function montarRevisar(d) {
    const boton = $('#btn-revisar');
    const res = $('#res-revisar');
    boton.addEventListener('click', async () => {
      boton.disabled = true;
      boton.textContent = d.interactivo ? 'Revisando…' : 'Corriendo con 3 semillas…';
      res.innerHTML = '';
      try {
        const r = await api('/api/revisar', { id: d.corto });
        res.innerHTML = pintarRevision(r);
        semana = null;
      } catch (e) { fallo(res, e); }
      boton.disabled = false;
      boton.textContent = 'Revisar otra vez';
    });
  }

  function pintarRevision(r) {
    let html = '';
    if (r.nombres && r.nombres.length) {
      html += '<div class="e-mal">' + esc(r.mensaje) + '<ul class="e-checks">' + r.nombres.map((n) => '<li><span class="no">✖</span><span>' + esc(n) + '</span></li>').join('') + '</ul></div>';
      return html;
    }
    r.semillas.forEach((s) => {
      html += '<div class="e-semilla"><b>Semilla ' + esc(s.semilla) + ' ' + (s.ok ? '✓' : '✖') + '</b>';
      if (s.pruebas.length) {
        html += '<ul class="e-checks">' + s.pruebas.map((p) => '<li><span class="' + (p.ok ? 'si">✓' : 'no">✖') + '</span><span>' + esc(p.que) + '</span>' +
          (p.ok ? '' : '<pre class="e-pre">' + esc(p.mensaje) + '</pre>') + '</li>').join('') + '</ul>';
      }
      if (s.error) html += '<pre class="e-pre">' + esc(s.error) + '</pre>';
      if (!s.ok && !s.error) html += '<span class="d-nota">Los datos de esta semilla quedaron en <code>' + esc(s.datos) + '</code>: ábrelos y mira qué tienen de distinto.</span>';
      html += '</div>';
    });
    if (r.ok) html += '<div class="e-bien">✓ ' + esc(r.mensaje || 'Pasó.') + '</div>';
    else if (r.mensaje) html = '<div class="e-mal">' + esc(r.mensaje) + '</div>' + html;
    return html;
  }

  // ------------------------------------------------------------ inspeccionar
  function panelInspeccion(d) {
    return '<div class="d-card e-panel" id="inspeccionar"><h3>Inspeccionar' + (d.inspeccion_completa ? ' <span class="e-estado paso">ya pasó</span>' : '') + '</h3>' +
      '<p class="d-txt">' + d.preguntas + ' preguntas con respuesta exacta sobre datos nuevos. Abre una terminal, párate en la carpeta que te da y mira antes de contestar. 2 intentos por pregunta.</p>' +
      '<div class="e-fila"><button class="d-btn e-chica" type="button" id="btn-inspeccionar">Empezar con datos nuevos</button></div>' +
      '<div id="res-inspeccion"></div></div>';
  }

  function montarInspeccion(d) {
    const boton = $('#btn-inspeccionar');
    const caja = $('#res-inspeccion');
    boton.addEventListener('click', async () => {
      boton.disabled = true;
      boton.textContent = 'Preparando los datos…';
      try {
        const v = await api('/api/inspeccionar/empezar', { id: d.corto });
        caja.innerHTML =
          '<p class="d-nota">Semilla ' + esc(v.semilla) + '. En otra terminal:</p>' +
          '<div class="e-ruta"><code>cd ' + esc(v.carpeta) + '</code><button class="e-mini" type="button" data-copiar="cd ' + esc(v.carpeta) + '">Copiar</button></div>' +
          v.preguntas.map((p, i) =>
            '<div class="e-preg" data-pregunta="' + esc(p.id) + '"><p>' + (i + 1) + '. ' + esc(p.texto) + '</p>' +
            (p.con ? '<small>con: ' + esc(p.con) + '</small>' : '') +
            '<form><input class="e-entrada" name="respuesta" autocomplete="off" aria-label="Tu respuesta a la pregunta ' + (i + 1) + '"><button class="e-mini" type="submit">Comprobar</button></form>' +
            '<div class="e-veredicto" aria-live="polite"></div></div>').join('') +
          '<div id="fin-inspeccion"></div>';
        $$('[data-copiar]', caja).forEach((b) => b.addEventListener('click', () => copiar(b.dataset.copiar)));
        $$('.e-preg', caja).forEach((bloque) => {
          const form = $('form', bloque);
          const veredicto = $('.e-veredicto', bloque);
          form.addEventListener('submit', async (ev) => {
            ev.preventDefault();
            const entrada = form.respuesta;
            if (!entrada.value.trim()) return;
            try {
              const r = await api('/api/inspeccionar/responder', { clave: v.clave, pregunta: bloque.dataset.pregunta, respuesta: entrada.value });
              if (r.acierto) veredicto.innerHTML = '<span class="si">✓ exacto</span>';
              else if (!r.cerrada) veredicto.innerHTML = '<span class="no">✖ no. Vuelve a mirar los datos (te queda 1 intento). ¿Estás en la carpeta de arriba? Revísalo con <code>pwd</code>.</span>';
              else veredicto.innerHTML = '<span class="no">✖ era: <b>' + esc(r.correcta) + '</b></span>' + (r.por_que ? '<small>' + esc(r.por_que) + '</small>' : '');
              veredicto.className = 'e-veredicto ' + (r.acierto ? 'si' : 'no');
              if (r.cerrada) { entrada.disabled = true; $('button', form).disabled = true; }
              else { entrada.select(); }
              if (r.terminada) {
                $('#fin-inspeccion').innerHTML = r.todas_bien
                  ? '<div class="e-bien">✓ Todas bien. Quedó anotado.</div>'
                  : '<div class="e-nada">Quedó anotado. Vuelve otro día con otra semilla: las preguntas son las mismas, los números no.</div>';
                semana = null;
              }
            } catch (e) { veredicto.textContent = e.message; }
          });
        });
        const primera = $('.e-entrada', caja);
        if (primera) primera.focus();
      } catch (e) { fallo(caja, e); }
      boton.disabled = false;
      boton.textContent = 'Otra vuelta con datos nuevos';
    });
  }

  // ------------------------------------------------------------ predecir
  function panelPrediccion(d) {
    let botones = '';
    for (let n = 1; n <= d.predicciones; n++) botones += '<button type="button" data-item="' + n + '" class="' + (d.predichos.includes(n) ? 'hecho' : '') + '" aria-label="Comando ' + n + '">' + n + '</button>';
    return '<div class="d-card e-panel" id="predecir"><h3>Predecir</h3>' +
      '<p class="d-txt">Te enseño un comando. Escribe lo que crees que imprime, tal cual, y luego lo ves. En verde los que ya predijiste.</p>' +
      '<div class="e-items">' + botones + '</div><div id="res-prediccion"></div></div>';
  }

  function montarPrediccion(d) {
    const caja = $('#res-prediccion');
    const primeroPendiente = () => { for (let n = 1; n <= d.predicciones; n++) if (!d.predichos.includes(n)) return n; return 1; };
    async function mostrar(numero) {
      $$('.e-items button').forEach((b) => b.setAttribute('aria-current', String(+b.dataset.item === numero)));
      caja.innerHTML = '<p class="d-nota">Corriendo el comando por detrás…</p>';
      let item;
      try { item = await api('/api/predecir/item', { id: d.corto, numero }); } catch (e) { return fallo(caja, e); }
      caja.innerHTML =
        '<p class="d-lbl">Comando ' + item.numero + ' de ' + item.total + '</p>' +
        (item.contexto ? '<p class="d-nota">' + enLinea(item.contexto) + '</p>' : '') +
        '<pre class="e-pre"><code>' + esc(item.codigo) + '</code></pre>' +
        (item.lineas ? '<p class="d-nota">La salida tiene ' + item.lineas + ' líneas.</p>' : '') +
        '<form id="form-prediccion"><textarea class="e-entrada" name="prediccion" aria-label="Tu predicción" placeholder="Lo que crees que imprime"></textarea>' +
        '<div class="e-fila" style="margin-top:8px"><button class="d-btn e-chica" type="submit">Revelar la salida</button></div></form>' +
        '<div id="revelado" aria-live="polite"></div>';
      const form = $('#form-prediccion');
      form.prediccion.focus();
      form.addEventListener('submit', async (ev) => {
        ev.preventDefault();
        const boton = $('button', form);
        boton.disabled = true;
        try {
          const r = await api('/api/predecir/responder', { id: d.corto, numero, prediccion: form.prediccion.value });
          if (!d.predichos.includes(numero)) d.predichos.push(numero);
          const b = $('.e-items button[data-item="' + numero + '"]');
          if (b) b.classList.add('hecho');
          form.prediccion.readOnly = true;
          boton.hidden = true;
          const siguiente = numero < d.predicciones ? numero + 1 : null;
          $('#revelado').innerHTML =
            '<p class="d-lbl" style="margin-top:12px">Salida real</p><pre class="e-pre"><code>' + esc(r.salida) + '</code></pre>' +
            '<div class="' + (r.acierto ? 'e-bien">✓ Exacto.' : 'e-nada">✖ No era eso.') + ' Racha: <b>' + r.racha + '</b> (mejor: ' + r.mejor_racha + ') · ' + r.aciertos + '/' + r.total + ' en total.</div>' +
            (r.por_que ? '<p class="d-txt" style="margin-top:10px"><b>Por qué:</b> ' + enLinea(r.por_que) + '</p>' : '') +
            (siguiente ? '<div class="e-fila" style="margin-top:10px"><button class="d-btn d-btn2 e-chica" type="button" id="siguiente">Siguiente comando</button></div>' : '<p class="d-nota" style="margin-top:10px">Era el último. Dale Revisar para que cuente.</p>');
          if (siguiente) $('#siguiente').addEventListener('click', () => mostrar(siguiente));
          semana = null;
        } catch (e) { boton.disabled = false; aviso(e.message); }
      });
    }
    $$('.e-items button').forEach((b) => b.addEventListener('click', () => mostrar(+b.dataset.item)));
    caja.innerHTML = '<div class="e-fila"><button class="d-btn e-chica" type="button" id="btn-predecir">Empezar por el ' + primeroPendiente() + '</button></div>';
    $('#btn-predecir').addEventListener('click', () => mostrar(primeroPendiente()));
  }

  // ------------------------------------------------------------ bitácora
  function panelBitacora(d) {
    return '<div class="' + (d ? '' : 'd-card ') + 'e-panel"><h3>Bitácora</h3>' +
      '<p class="d-txt">Una línea de qué te costó' + (d ? ' en este ejercicio' : ' hoy') + '. Va a <code>BITACORA.md</code>.</p>' +
      '<form id="form-bitacora"><textarea class="e-entrada" name="texto" aria-label="Qué te costó" placeholder="Ej.: no sabía que uniq -c solo cuenta líneas seguidas"></textarea>' +
      '<div class="e-fila" style="margin-top:8px"><button class="d-btn d-btn2 e-chica" type="submit">Anotar</button></div></form>' +
      '<ul class="e-bit" id="lista-bitacora" style="margin-top:12px"></ul></div>';
  }

  async function montarBitacora(d) {
    const lista = $('#lista-bitacora');
    const pinta = async () => {
      try {
        const r = await api('/api/bitacora');
        lista.innerHTML = r.entradas.map((e) => '<li><small>' + esc(e.fecha.slice(0, 16).replace('T', ' ')) + (e.ejercicio ? ' · ' + esc(e.ejercicio.split('/').pop()) : '') + '</small>' + esc(e.texto) + '</li>').join('');
      } catch (e) { lista.innerHTML = ''; }
    };
    $('#form-bitacora').addEventListener('submit', async (ev) => {
      ev.preventDefault();
      const campo = ev.target.texto;
      if (!campo.value.trim()) return;
      try {
        await api('/api/bitacora', d ? { texto: campo.value, id: d.corto } : { texto: campo.value });
        campo.value = '';
        aviso('Anotado en BITACORA.md');
        pinta();
      } catch (e) { aviso(e.message); }
    });
    pinta();
  }

  // ------------------------------------------------------------ rutas: #/ y #/ej/<nombre>
  function ir() {
    const partes = location.hash.split('#');
    const camino = partes[1] || '/';
    if (!camino.startsWith('/')) return; // un ancla dentro de la vista actual (#revisar): solo desplaza
    const m = camino.match(/^\/ej\/([^/]+)/);
    vista.innerHTML = '<p class="d-nota e-cargando">Cargando…</p>';
    if (m) ejercicio(decodeURIComponent(m[1]));
    else inicio().then(() => { if (partes[2]) { const el = document.getElementById(partes[2]); if (el) el.scrollIntoView(); } else window.scrollTo(0, 0); });
  }
  // los enlaces de la barra (#revisar, #dia…) solo desplazan: la dirección se queda en la ruta (#/ej/…)
  document.addEventListener('click', (ev) => {
    const a = ev.target.closest('a[href^="#"]');
    if (!a || a.getAttribute('href').startsWith('#/')) return;
    const el = document.getElementById(a.getAttribute('href').slice(1));
    if (el) { ev.preventDefault(); el.scrollIntoView({ behavior: 'smooth', block: 'start' }); }
  });
  window.addEventListener('hashchange', ir);
  if (!location.hash.startsWith('#/')) history.replaceState(null, '', '#/');
  ir();
})();
