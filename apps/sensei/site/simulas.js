// Simulaciones para las calculadoras que necesitan más que una fórmula: generan datos con una semilla fija, los procesan
// y devuelven { valores, svg }. «valores» se suma a las variables de la calculadora (sus salidas las usan) y «svg» es la
// gráfica que va debajo de los controles. Una calculadora la pide con "simula": "<id>" en su JSON.
// Este archivo lo corren el build (tools/calculadora.mjs, en Node con vm, para dibujar los valores iniciales) y el
// navegador (antes de app.js, que la vuelve a correr cada vez que mueves un control). Por eso es ES5 y no toca el DOM.
(function (raiz) {
  // números al azar repetibles (mulberry32): la misma semilla da siempre los mismos datos
  function azar(semilla) {
    var s = semilla | 0;
    return function () {
      s = (s + 0x6D2B79F5) | 0;
      var t = Math.imul(s ^ (s >>> 15), 1 | s);
      t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
      return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
    };
  }
  function normal(u) { var a = Math.max(u(), 1e-12), b = u(); return Math.sqrt(-2 * Math.log(a)) * Math.cos(2 * Math.PI * b); }
  // primer índice de la lista ordenada con valor ≥ x (izquierda) o > x (derecha): la búsqueda binaria de bisect
  function izq(l, x) { var a = 0, b = l.length; while (a < b) { var m = (a + b) >> 1; if (l[m] < x) a = m + 1; else b = m; } return a; }
  function der(l, x) { var a = 0, b = l.length; while (a < b) { var m = (a + b) >> 1; if (l[m] <= x) a = m + 1; else b = m; } return a; }
  function mediana(l) { if (!l.length) return 0; var s = l.slice().sort(function (a, b) { return a - b; }), m = s.length >> 1; return s.length % 2 ? s[m] : (s[m - 1] + s[m]) / 2; }
  function recta(xs, ys) {   // mínimos cuadrados: [pendiente, ordenada]
    var n = xs.length, mx = 0, my = 0, sxy = 0, sxx = 0, i;
    for (i = 0; i < n; i++) { mx += xs[i] / n; my += ys[i] / n; }
    for (i = 0; i < n; i++) { sxy += (xs[i] - mx) * (ys[i] - my); sxx += (xs[i] - mx) * (xs[i] - mx); }
    return sxx > 0 ? [sxy / sxx, my - (sxy / sxx) * mx] : [0, my];
  }
  function f1(x) { return (Math.round(x * 10) / 10).toFixed(1); }
  function miles(x) { return String(Math.round(x)).replace(/\B(?=(\d{3})+(?!\d))/g, ','); }
  function esc(s) { return String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;'); }

  // ------------------------------------------------------------ votación del desfase y recta de la deriva
  // Entradas: d0 (desfase inicial, s), r (deriva, s/día), sigma (ruido, s), pf (fracción de videos sin paro),
  // dias (días de datos), tol (tolerancia de la votación, s). Un paro cada 10 minutos en promedio; ventana de ±300 s.
  function votacion(v) {
    var DIA = 86400, VENT = 300, D = Math.max(v.dias, 0.01), fin = D * DIA;
    var tol = Math.max(v.tol, 0.01), pf = Math.min(Math.max(v.pf, 0), 0.95);
    var uP = azar(11), uR = azar(23), uF = azar(37);
    var paros = [], t = 0;
    for (;;) { t += -600 * Math.log(Math.max(uP(), 1e-12)); if (t > fin) break; paros.push(t); }
    var n = paros.length;
    var vids = [];   // [hora del video, paro al que pertenece o -1]
    for (var i = 0; i < n; i++) vids.push([paros[i] + v.d0 + v.r * paros[i] / DIA + v.sigma * normal(uR), i]);
    var nf = Math.round(n * pf / (1 - pf));
    for (i = 0; i < nf; i++) vids.push([uF() * fin, -1]);
    vids.sort(function (a, b) { return a[0] - b[0]; });
    var hv = vids.map(function (x) { return x[0]; });

    // 1) todas las restas dentro de la ventana, y la votación con una ventana que se desliza sobre ellas
    var restas = [], falsas = [];   // falsas: las restas de un paro con un video que no es suyo
    for (i = 0; i < n; i++) for (var j = izq(hv, paros[i] - VENT), k = der(hv, paros[i] + VENT); j < k; j++) {
      restas.push(hv[j] - paros[i]);
      if (vids[j][1] !== i) falsas.push(hv[j] - paros[i]);
    }
    restas.sort(function (a, b) { return a - b; });
    falsas.sort(function (a, b) { return a - b; });
    var pico = 0, votos = 0;
    for (i = 0; i < restas.length; i++) { var c = restas[i], cnt = der(restas, c + tol) - izq(restas, c - tol); if (cnt > votos) { votos = cnt; pico = c; } }
    var fondo = 0;   // lo más que juntan las parejas falsas en un solo valor
    for (i = 0; i < falsas.length; i++) { c = falsas[i]; cnt = der(falsas, c + tol) - izq(falsas, c - tol); if (cnt > fondo) fondo = cnt; }

    // 2) emparejar: a cada paro, el video más cercano a lo que predice el modelo del reloj, dentro de ±ancho
    function emparejar(pred, ancho) {
      var out = [];
      for (var q = 0; q < n; q++) {
        var p = paros[q], e = p + pred(p / DIA), a = izq(hv, e - ancho), b = der(hv, e + ancho), mejor = -1;
        for (var w = a; w < b; w++) if (mejor < 0 || Math.abs(hv[w] - e) < Math.abs(hv[mejor] - e)) mejor = w;
        if (mejor >= 0) out.push({ x: p / DIA, y: hv[mejor] - p, ok: vids[mejor][1] === q });
      }
      return out;
    }
    var corta = D < 0.5;   // con menos de medio día, la pendiente sería puro ruido: deriva 0 y la mediana
    function ajustar(ps) {
      if (corta || ps.length < 3) return [0, ps.length ? mediana(ps.map(function (z) { return z.y; })) : pico];
      return recta(ps.map(function (z) { return z.x; }), ps.map(function (z) { return z.y; }));
    }
    var ps = emparejar(function () { return pico; }, Math.max(15, tol));
    var ab = ajustar(ps);
    for (var vuelta = 0; vuelta < 2; vuelta++) {
      ps = emparejar(function (x) { return ab[1] + ab[0] * x; }, tol);
      ab = ajustar(ps);
    }
    var buenas = ps.filter(function (z) { return z.ok; }).length;
    var verdad = v.d0 + v.r * D;
    var valores = {
      n_paros: n, n_videos: n + nf, mancha: Math.abs(v.r) * D, n_restas: restas.length, pico: pico, votos: votos, fondo: fondo,
      d0_est: ab[1], r_est: ab[0], parejas: ps.length, correctas: n ? buenas / n : 0,
      err_fijo: Math.abs(verdad - pico), err_recta: Math.abs(verdad - (ab[1] + ab[0] * D)),
    };

    // ------------------------------------------------ la gráfica: histograma arriba, puntos y recta abajo
    var W = 360, X0 = 44, X1 = 344, svg = [];
    var ancho = X1 - X0;
    // histograma de las restas, cubetas de 5 s de -300 a 300
    var NB = 120, cub = [], mx = 1;
    for (i = 0; i < NB; i++) cub.push(0);
    for (i = 0; i < restas.length; i++) { var b2 = Math.floor((restas[i] + VENT) / 5); if (b2 >= 0 && b2 < NB) cub[b2]++; }
    for (i = 0; i < NB; i++) mx = Math.max(mx, cub[i]);
    var H0 = 44, H1 = 150, hh = H1 - H0;
    svg.push('<text class="f-l" x="16" y="24">VOTACIÓN · RESTAS A ±5 MIN, EN CUBETAS DE 5 S</text>');
    svg.push('<line class="f-linea" x1="' + X0 + '" y1="' + H1 + '" x2="' + X1 + '" y2="' + H1 + '"/>');
    var bw = ancho / NB, pb = Math.floor((pico + VENT) / 5);
    for (i = 0; i < NB; i++) {
      if (!cub[i]) continue;
      var h = Math.max(1, cub[i] / mx * hh);
      svg.push('<rect class="' + (i === pb ? 'f-o' : 'f-b2') + '" x="' + (X0 + i * bw).toFixed(1) + '" y="' + (H1 - h).toFixed(1) + '" width="' + Math.max(bw - 0.4, 0.8).toFixed(1) + '" height="' + h.toFixed(1) + '"/>');
    }
    [-300, -150, 0, 150, 300].forEach(function (x) {
      var px = X0 + (x + VENT) / (2 * VENT) * ancho;
      svg.push('<text class="f-s" x="' + px.toFixed(1) + '" y="' + (H1 + 16) + '" text-anchor="middle" style="font:12px var(--mono)">' + (x > 0 ? '+' : '') + x + '</text>');
    });
    svg.push('<text class="f-s" x="' + X0 + '" y="' + (H1 + 32) + '" style="font-size:12px">resta = hora del video − hora del paro (s)</text>');
    var ppx = X0 + (pico + VENT) / (2 * VENT) * ancho, izqT = ppx > 200, tx = (izqT ? ppx - 8 : ppx + 8).toFixed(1), ta = izqT ? 'end' : 'start';
    svg.push('<text class="f-t" x="' + tx + '" y="' + (H0 + 10) + '" text-anchor="' + ta + '" style="font-size:13px">pico: ' + f1(pico) + ' s</text>');
    svg.push('<text class="f-s" x="' + tx + '" y="' + (H0 + 26) + '" text-anchor="' + ta + '" style="font-size:12px">' + miles(votos) + ' votos</text>');
    svg.push('<text class="f-s" x="' + tx + '" y="' + (H0 + 42) + '" text-anchor="' + ta + '" style="font-size:12px">falsas: ' + miles(fondo) + ' a lo más</text>');

    // puntos (día, desfase) de las parejas y la recta ajustada; la línea punteada es el desfase fijo del pico
    var P0 = 236, P1 = 372, ph = P1 - P0;
    svg.push('<text class="f-l" x="16" y="' + (P0 - 24) + '">LAS PAREJAS EN EL TIEMPO Y SU RECTA</text>');
    var ysP = ps.map(function (z) { return z.y; }).concat([pico, ab[1], ab[1] + ab[0] * D]);
    var ymin = Math.min.apply(null, ysP), ymax = Math.max.apply(null, ysP);
    if (ymax - ymin < 4) { var mid = (ymax + ymin) / 2; ymin = mid - 2; ymax = mid + 2; }
    var pad = (ymax - ymin) * 0.08; ymin -= pad; ymax += pad;
    function py(y) { return P1 - (y - ymin) / (ymax - ymin) * ph; }
    function pxd(x) { return X0 + x / D * ancho; }
    svg.push('<line class="f-linea" x1="' + X0 + '" y1="' + P1 + '" x2="' + X1 + '" y2="' + P1 + '"/>');
    svg.push('<line class="f-linea" x1="' + X0 + '" y1="' + P0 + '" x2="' + X0 + '" y2="' + P1 + '"/>');
    var paso = Math.max(1, Math.ceil(ps.length / 260));
    for (i = 0; i < ps.length; i += paso) svg.push('<circle class="' + (ps[i].ok ? 'f-b' : 'f-o') + '" cx="' + pxd(ps[i].x).toFixed(1) + '" cy="' + py(ps[i].y).toFixed(1) + '" r="2.2"/>');
    svg.push('<line x1="' + X0 + '" y1="' + py(pico).toFixed(1) + '" x2="' + X1 + '" y2="' + py(pico).toFixed(1) + '" style="stroke:var(--o);stroke-width:2;stroke-dasharray:5 4"/>');
    svg.push('<line x1="' + X0 + '" y1="' + py(ab[1]).toFixed(1) + '" x2="' + X1 + '" y2="' + py(ab[1] + ab[0] * D).toFixed(1) + '" style="stroke:var(--g);stroke-width:2.5"/>');
    svg.push('<text class="f-s" x="' + (X0 - 6) + '" y="' + (py(ymax - pad) + 4).toFixed(1) + '" text-anchor="end" style="font:12px var(--mono)">' + f1(ymax - pad) + '</text>');
    svg.push('<text class="f-s" x="' + (X0 - 6) + '" y="' + (py(ymin + pad) + 4).toFixed(1) + '" text-anchor="end" style="font:12px var(--mono)">' + f1(ymin + pad) + '</text>');
    svg.push('<text class="f-s" x="' + X0 + '" y="' + (P1 + 16) + '" style="font:12px var(--mono)">0</text>');
    svg.push('<text class="f-s" x="' + X1 + '" y="' + (P1 + 16) + '" text-anchor="end" style="font:12px var(--mono)">' + (D < 1 ? f1(D) : Math.round(D * 10) / 10) + ' días</text>');
    svg.push('<text class="f-s" x="' + X0 + '" y="' + (P1 + 34) + '" style="font-size:12px">desfase de cada pareja (s) contra el día</text>');
    var LY = P1 + 56;
    svg.push('<line x1="' + X0 + '" y1="' + (LY - 4) + '" x2="' + (X0 + 22) + '" y2="' + (LY - 4) + '" style="stroke:var(--g);stroke-width:2.5"/>');
    svg.push('<text class="f-s" x="' + (X0 + 28) + '" y="' + LY + '" style="font-size:12px">' + esc(corta ? 'mediana (sin deriva: menos de medio día)' : 'recta: ' + f1(ab[1]) + ' s + ' + ab[0].toFixed(2) + ' s/día × t') + '</text>');
    svg.push('<line x1="' + X0 + '" y1="' + (LY + 14) + '" x2="' + (X0 + 22) + '" y2="' + (LY + 14) + '" style="stroke:var(--o);stroke-width:2;stroke-dasharray:5 4"/>');
    svg.push('<text class="f-s" x="' + (X0 + 28) + '" y="' + (LY + 18) + '" style="font-size:12px">el pico, como desfase fijo</text>');
    svg.push('<circle class="f-o" cx="' + (X0 + 11) + '" cy="' + (LY + 32) + '" r="3"/>');
    svg.push('<text class="f-s" x="' + (X0 + 28) + '" y="' + (LY + 36) + '" style="font-size:12px">parejas falsas (azul: verdaderas)</text>');
    var H = LY + 50;
    var titulo = 'Arriba, el histograma de las restas entre cada paro y cada video a menos de 5 minutos: el pico, en ' + f1(pico) + ' segundos, junta ' + miles(votos) + ' votos y lo más que juntan las parejas falsas en un valor es ' + miles(fondo) + '. Abajo, las ' + miles(ps.length) + ' parejas como puntos (día, desfase), con la recta ajustada y el desfase fijo del pico como línea punteada.';
    return { valores: valores, svg: '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ' + W + ' ' + H + '" role="img" class="f-svg cx-graf__svg"><title>' + esc(titulo) + '</title>' + svg.join('') + '</svg>' };
  }

  raiz.SenseiSimulas = { 'tiempo-hash-votacion': votacion };
})(typeof window !== 'undefined' ? window : this);
