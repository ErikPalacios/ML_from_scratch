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
  if ('serviceWorker' in navigator && (location.protocol === 'https:' || location.hostname === 'localhost' || location.hostname === '127.0.0.1')) {
    window.addEventListener('load', function () { navigator.serviceWorker.register('/sw.js').catch(function () {}); });
    // Después de un deploy, la primera visita trae la página nueva (de la red) con los scripts viejos (de la caché del
    // service worker anterior). Cuando el nuevo toma el control, se recarga una sola vez para que todo sea de la misma
    // versión. En la primera visita de todas no había service worker antes: no se recarga.
    var habia = !!navigator.serviceWorker.controller;
    navigator.serviceWorker.addEventListener('controllerchange', function () {
      if (!habia) return;
      try { if (sessionStorage.getItem('arma-recargado') === '1') return; sessionStorage.setItem('arma-recargado', '1'); } catch (e) { return; }
      location.reload();
    });
  }
})();
