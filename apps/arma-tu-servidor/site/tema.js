/* El tema (Sistema, Claro, Oscuro), guardado solo en este navegador, y el service worker para abrir sin conexión. */
(function () {
  'use strict';
  var K = 'arma-tema', raiz = document.documentElement;
  function leer() { try { return localStorage.getItem(K) || 'auto'; } catch (e) { return 'auto'; } }
  function poner(t) {
    if (t === 'light' || t === 'dark') raiz.setAttribute('data-theme', t); else raiz.removeAttribute('data-theme');
    try { if (t === 'auto') localStorage.removeItem(K); else localStorage.setItem(K, t); } catch (e) { /* sin almacenamiento */ }
    var bs = document.querySelectorAll('[data-tema]');
    for (var i = 0; i < bs.length; i++) bs[i].setAttribute('aria-pressed', String(bs[i].getAttribute('data-tema') === t));
  }
  poner(leer());
  document.addEventListener('click', function (ev) { var b = ev.target.closest && ev.target.closest('[data-tema]'); if (b) poner(b.getAttribute('data-tema')); });
  // la hoja para imprimir (/simuladores/<id>/hoja/): el botón «Imprimir la hoja» abre la impresión del navegador; sin
  // JavaScript se queda escondido y la página dice Ctrl + P
  var imp = document.querySelectorAll('[data-imprimir]');
  for (var j = 0; j < imp.length; j++) imp[j].hidden = false;
  document.addEventListener('click', function (ev) { var b = ev.target.closest && ev.target.closest('[data-imprimir]'); if (b) window.print(); });
  if ('serviceWorker' in navigator && (location.protocol === 'https:' || location.hostname === 'localhost' || location.hostname === '127.0.0.1')) {
    window.addEventListener('load', function () { navigator.serviceWorker.register('/sw.js').catch(function () {}); });
    // Los scripts de cada página van en /v/<BUILD>/, así que una página nueva nunca recibe scripts viejos. Una pestaña que
    // ya estaba abierta cuando llega un deploy sí queda con lo anterior: cuando el service worker nuevo toma el control, se
    // recarga. A lo más una vez por minuto (para no entrar en un ciclo), y no en la primera visita de todas (no había
    // service worker antes).
    var habia = !!navigator.serviceWorker.controller;
    navigator.serviceWorker.addEventListener('controllerchange', function () {
      if (!habia) return;
      try { var antes = Number(sessionStorage.getItem('arma-recargado')) || 0; if (Date.now() - antes < 60000) return; sessionStorage.setItem('arma-recargado', String(Date.now())); } catch (e) { return; }
      location.reload();
    });
  }
})();
