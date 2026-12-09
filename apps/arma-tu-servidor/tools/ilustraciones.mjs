#!/usr/bin/env node
// Las ilustraciones de la portada (content/ilustraciones/<id>.svg), dibujadas en isométrico con cajas.
//   node tools/ilustraciones.mjs
// Cada cara lleva una clase de color (il-a, il-g, il-y, il-o, il-n…) que arma.css pinta con los tokens del tema, así
// que se ven bien en claro y en oscuro. Son decoración: el build las pone en línea con aria-hidden.
import { writeFileSync, mkdirSync } from 'node:fs';
import { join } from 'node:path';
import { ROOT } from './datos.mjs';

const OUT = join(ROOT, 'content', 'ilustraciones');
mkdirSync(OUT, { recursive: true });
const S = 9;                      // pixeles por unidad
const r1 = (v) => Math.round(v * 10) / 10;

function lienzo(ox, oy) {
  const partes = [];
  const caja0 = [Infinity, Infinity, -Infinity, -Infinity];
  const crecer = ([a, b], r = 0) => { caja0[0] = Math.min(caja0[0], a - r); caja0[1] = Math.min(caja0[1], b - r); caja0[2] = Math.max(caja0[2], a + r); caja0[3] = Math.max(caja0[3], b + r); };
  const P = (x, y, z) => { const q = [r1(ox + (x - z) * 0.866 * S), r1(oy + (x + z) * 0.5 * S - y * S)]; crecer(q); return q; };
  const pts = (a) => a.map((p) => p.join(',')).join(' ');
  const poly = (a, cls, extra = '') => partes.push(`<polygon class="${cls}" points="${pts(a)}"${extra}/>`);
  const api = {
    P,
    // una caja de (x, y, z) a (x+w, y+h, z+d): tapa, cara izquierda (z+d) y cara derecha (x+w), con sombra en las caras
    caja(x, y, z, w, h, d, cls, { tapa = cls } = {}) {
      poly([P(x, y + h, z), P(x + w, y + h, z), P(x + w, y + h, z + d), P(x, y + h, z + d)], `${tapa} f-t`);
      poly([P(x, y, z + d), P(x + w, y, z + d), P(x + w, y + h, z + d), P(x, y + h, z + d)], `${cls} f-l`);
      poly([P(x + w, y, z), P(x + w, y + h, z), P(x + w, y + h, z + d), P(x + w, y, z + d)], `${cls} f-r`);
    },
    // un rectángulo sobre la cara izquierda (plano z = cte), por ejemplo una pantalla
    caraZ(x, y, z, w, h, cls) { poly([P(x, y, z), P(x + w, y, z), P(x + w, y + h, z), P(x, y + h, z)], cls); },
    caraX(x, y, z, d, h, cls) { poly([P(x, y, z), P(x, y + h, z), P(x, y + h, z + d), P(x, y, z + d)], cls); },
    tapa(x, y, z, w, d, cls) { poly([P(x, y, z), P(x + w, y, z), P(x + w, y, z + d), P(x, y, z + d)], cls); },
    linea(a, cls) { partes.push(`<polyline class="${cls}" points="${pts(a.map((p) => P(...p)))}"/>`); },
    punto(x, y, z, r, cls) { const [a, b] = P(x, y, z); crecer([a, b], r); partes.push(`<circle class="${cls}" cx="${a}" cy="${b}" r="${r}"/>`); },
    elipse(x, y, z, rx, cls) { const [a, b] = P(x, y, z); crecer([a, b], rx * S * 1.22); partes.push(`<ellipse class="${cls}" cx="${a}" cy="${b}" rx="${r1(rx * S * 1.22)}" ry="${r1(rx * S * 0.7)}"/>`); },
    raw(s) { partes.push(s); },
    // el viewBox sale del dibujo: la caja de todo lo dibujado con un margen, abierta a 16:9 para centrarla en la tarjeta
    svg(titulo) {
      let [x0, y0, x1, y1] = caja0; const m = 14; x0 -= m; y0 -= m; x1 += m; y1 += m;
      let w = x1 - x0, h = y1 - y0;
      if (w / h < 16 / 9) { const w2 = (h * 16) / 9; x0 -= (w2 - w) / 2; w = w2; } else { const h2 = (w * 9) / 16; y0 -= (h2 - h) / 2; h = h2; }
      return `<svg viewBox="${r1(x0)} ${r1(y0)} ${r1(w)} ${r1(h)}" xmlns="http://www.w3.org/2000/svg" role="img" class="il"><title>${titulo}</title>${partes.join('')}</svg>\n`;
    },
  };
  return api;
}

// una persona sentada vista de espaldas: silla, cuerpo y cabeza
function persona(c, x, z, cls) {
  c.caja(x - 0.4, 0, z - 0.4, 0.8, 1.6, 0.8, 'il-s2');
  c.caja(x - 0.45, 1.6, z + 0.25, 0.9, 1.6, 0.15, 'il-s2');
  c.caja(x - 0.35, 1.6, z - 0.3, 0.7, 1.7, 0.55, cls);
  c.punto(x, 4.0, z, 6.5, 'il-piel');
}

// un escritorio con su monitor encendido
function escritorio(c, x, z, pantalla = 'il-pant') {
  c.caja(x, 0, z, 3.2, 2.6, 1.6, 'il-s1');
  c.caja(x + 1.3, 2.6, z + 0.3, 0.6, 0.6, 0.4, 'il-n');
  c.caja(x + 0.4, 3.2, z + 0.4, 2.4, 1.6, 0.2, 'il-n');
  c.caraZ(x + 0.55, 3.35, z + 0.61, 2.1, 1.3, pantalla);
  c.caja(x + 0.8, 2.6, z + 1.0, 1.4, 0.1, 0.4, 'il-s2');
}

// un rack con un servidor 4U abierto y sus tarjetas
function rack(c, x, z, { tarjetas = 3, alto = 11, color = 'il-g' } = {}) {
  c.caja(x, 0, z, 4.2, alto, 3.6, 'il-n', { tapa: 'il-n2' });
  c.caraZ(x + 0.3, 0.4, z + 3.61, 3.6, alto - 0.8, 'il-hueco');
  for (let k = 0; k < 5; k++) c.caraZ(x + 0.5, 1 + k * 0.9, z + 3.62, 3.2, 0.5, 'il-n2');
  c.caraZ(x + 0.5, alto - 3.4, z + 3.62, 3.2, 2.2, 'il-s2');
  for (let k = 0; k < tarjetas; k++) c.caraZ(x + 0.8 + k * 0.95, alto - 3.1, z + 3.63, 0.6, 1.6, color);
  for (let k = 0; k < 4; k++) c.punto(x + 0.7 + k * 0.4, alto - 0.8, z + 3.62, 1.4, k % 2 ? 'il-led2' : 'il-led');
}

function cable(c, a, cls = 'il-cable') { c.linea(a, cls); }

// ---------------------------------------------------------------- 1. la Jetson
{
  const c = lienzo(150, 46);
  c.caja(-6, -0.4, -4, 16, 0.4, 12, 'il-mesa');
  // la tarjeta portadora y el módulo con su disipador y ventilador
  c.caja(-2, 0, -1, 9, 0.5, 7, 'il-n2');
  for (let k = 0; k < 4; k++) c.caja(-1.6 + k * 2.1, 0.5, 5.3, 1.3, 0.8, 0.6, 'il-s2');
  c.caja(0, 0.5, 0, 5.5, 2.4, 5, 'il-n');
  for (let k = 0; k < 6; k++) c.caraZ(0.4 + k * 0.85, 0.9, 5.01, 0.35, 1.6, 'il-n2');
  c.elipse(2.75, 2.92, 2.5, 1.9, 'il-ventila');
  c.elipse(2.75, 2.93, 2.5, 0.6, 'il-n');
  c.punto(6.6, 0.8, 6.2, 2.4, 'il-led');
  // el cable y la pantallita con el modelo escribiendo
  cable(c, [[7, 0.3, 3], [9.5, 0.1, 3], [9.5, 0.1, -2.5], [10.5, 0.1, -2.5]], 'il-cable');
  c.caja(10.5, 0, -4, 1.2, 0.4, 3, 'il-n');
  c.caja(11, 0.4, -3.7, 0.4, 5.2, 2.4, 'il-n');
  c.caraX(11.41, 1.0, -3.5, 2, 4.1, 'il-pant');
  for (let k = 0; k < 4; k++) c.caraX(11.42, 4.3 - k * 0.8, -3.2, 1.4 - (k === 3 ? 0.7 : 0), 0.3, 'il-texto');
  // tokens que salen
  [[8, 4.5, 1], [9, 6, 0.4], [7.2, 6.8, 1.6]].forEach(([x, y, z], i) => c.punto(x, y, z, 2.6 - i * 0.5, 'il-token'));
  writeFileSync(join(OUT, 'jetson.svg'), c.svg('Una Jetson sobre la mesa, con una pantallita donde el modelo escribe'));
}

// ---------------------------------------------------------------- 2. Hazle una pregunta
{
  const c = lienzo(118, 44);
  c.tapa(-9, 0, -6, 26, 14, 'il-piso');
  cable(c, [[-5, 0.05, 2.6], [-5, 0.05, 6.2], [7, 0.05, 6.2], [9.5, 0.05, 6.2], [9.5, 0.05, 3.6]], 'il-cable il-cable--a');
  cable(c, [[-5, 0.05, -1.4], [-6.2, 0.05, -1.4], [-6.2, 0.05, 6.2]], 'il-cable il-cable--a');
  escritorio(c, -8, -3.4, 'il-pant');
  persona(c, -6.4, -0.6, 'il-ropa2');
  escritorio(c, -8, 0.6, 'il-pant il-pant--tu');
  persona(c, -6.4, 3.4, 'il-ropa-tu');
  rack(c, 9, -1, { tarjetas: 3 });
  // las preguntas que viajan y la respuesta que regresa
  [[-1, 0.4, 6.2, 'il-token-a'], [3, 0.4, 6.2, 'il-token-a'], [6.5, 0.4, 6.2, 'il-token-o']].forEach(([x, y, z, k]) => c.punto(x, y, z, 3, k));
  writeFileSync(join(OUT, 'hazle-una-pregunta.svg'), c.svg('Dos escritorios con sus monitores y un cable que lleva las preguntas a un rack con tres GPUs'));
}

// ---------------------------------------------------------------- 3. La torre de dos GPUs
{
  const c = lienzo(150, 30);
  c.tapa(-6, 0, -4, 20, 12, 'il-piso');
  // el gabinete sin la tapa de vidrio: se ve por dentro
  const zf = 4.6;
  c.caja(0, 0, 0, 10, 12, zf, 'il-n', { tapa: 'il-n2' });
  c.caraZ(0.5, 0.5, zf + 0.01, 9, 11, 'il-hueco');
  // la tarjeta madre, el disipador del CPU con su ventilador y la RAM a los lados
  c.caraZ(3.2, 4.6, zf + 0.02, 6.2, 6.8, 'il-n2');
  c.caja(4.6, 8.0, zf - 0.6, 2.2, 2.6, 0.6, 'il-s2');
  c.elipse(5.7, 9.3, zf + 0.01, 1.0, 'il-ventila');
  for (let k = 0; k < 4; k++) { c.caraZ(3.6 + k * 0.22, 7.7, zf + 0.03, 0.12, 2.9, 'il-a'); c.caraZ(7.3 + k * 0.22, 7.7, zf + 0.03, 0.12, 2.9, 'il-a'); }
  // las dos GPUs, una arriba de otra, con su cable de 12V-2x6
  for (const y of [5.9, 4.2]) { c.caja(3.4, y, zf - 1.4, 6.0, 0.9, 1.4, 'il-g'); c.caraZ(3.5, y + 0.15, zf + 0.01, 0.6, 0.6, 'il-n'); }
  cable(c, [[3.3, 6.3, zf - 0.6], [2.4, 6.3, zf - 0.6], [2.4, 2.2, zf - 0.6]], 'il-cable il-cable--y');
  cable(c, [[3.3, 4.6, zf - 0.6], [2.8, 4.6, zf - 0.6], [2.8, 2.2, zf - 0.6]], 'il-cable il-cable--y');
  // la cubierta de la fuente y los ventiladores del frente
  c.caraZ(0.5, 0.5, zf + 0.04, 9, 1.8, 'il-n2');
  for (let k = 0; k < 3; k++) c.elipse(0.9, 3.8 + k * 2.6, zf - 0.6, 0.9, 'il-ventila');
  c.punto(0.4, 11.4, zf - 0.4, 2, 'il-led');
  writeFileSync(join(OUT, 'la-torre.svg'), c.svg('Una torre abierta con la tarjeta madre, el disipador del CPU, la RAM y dos GPUs con sus cables'));
}

// ---------------------------------------------------------------- 4. El servidor de rack
{
  const c = lienzo(150, 30);
  c.tapa(-7, 0, -6, 22, 14, 'il-piso');
  // el rack: dos postes de adelante con sus agujeros y las dos PDU de atrás (A y B)
  for (const z of [-0.6, 7.4]) { c.caja(0, 0, z, 0.5, 13, 0.4, 'il-n2'); for (let k = 0; k < 12; k++) c.caraZ(0.1, 0.6 + k * 1.05, z + 0.41, 0.3, 0.3, 'il-hueco'); }
  c.caja(9.5, 0, -0.9, 0.6, 12, 0.6, 'il-g'); c.caja(9.5, 0, 7.6, 0.6, 12, 0.6, 'il-a');
  c.caja(0, 9.8, -0.4, 9.6, 1, 7.8, 'il-n', { tapa: 'il-n2' });
  for (let k = 0; k < 6; k++) c.punto(0.05, 10.3, 0.6 + k * 1.1, 1.4, k % 2 ? 'il-led2' : 'il-led');
  // el servidor 4U sacado sobre sus rieles, sin tapa: la pared de ventiladores, las dos GPUs y las dos fuentes
  c.caja(-6, 2.6, 0, 0.2, 0.4, 7.4, 'il-s2');
  c.caja(-5.6, 2.2, 0, 11, 0.5, 7, 'il-n', { tapa: 'il-n2' });
  c.caraX(-5.6, 2.7, 0, 7, 3.2, 'il-hueco');
  for (let k = 0; k < 4; k++) c.elipse(-3.6, 2.75, 0.9 + k * 1.75, 0.75, 'il-ventila');
  for (const z of [1.4, 4.2]) c.caja(0.2, 2.7, z, 4.6, 2.6, 0.7, 'il-g');
  c.caja(-1.6, 2.7, 2.6, 1.2, 1.3, 1.2, 'il-s2');
  for (const z of [5.4, 6.3]) c.caja(4.2, 2.7, z, 1.2, 0.8, 0.8, 'il-s2');
  // un cable a cada PDU: si una se apaga, la otra sostiene el servidor
  cable(c, [[5.4, 3.1, 5.8], [8.4, 3.1, 5.8], [8.4, 3.1, -0.6], [9.5, 3.1, -0.6]], 'il-cable il-cable--y');
  cable(c, [[5.4, 3.4, 6.7], [8.9, 3.4, 6.7], [8.9, 3.4, 7.9], [9.5, 3.4, 7.9]], 'il-cable il-cable--a');
  for (let k = 0; k < 3; k++) cable(c, [[-6.6, 3.4, 1.4 + k * 2.2], [-5, 3.4, 1.4 + k * 2.2]], 'il-aire');
  writeFileSync(join(OUT, 'servidor-de-rack.svg'), c.svg('Un servidor 4U sacado del rack sobre sus rieles, sin tapa, con dos GPUs, la pared de ventiladores y dos fuentes conectadas a dos PDU'));
}

// ---------------------------------------------------------------- 3. Enchúfalo
{
  const c = lienzo(170, 30);
  c.caja(-9, 0, -9, 1, 14, 16, 'il-s1');
  c.caraX(-7.99, 5, -2, 3, 4.5, 'il-s2');
  c.punto(-8, 7.6, -0.6, 2.2, 'il-n');
  c.punto(-8, 6.4, -0.6, 2.2, 'il-n');
  // la clavija y el cable hasta el servidor
  c.caja(-7.8, 6, -1.6, 1.6, 1.6, 2, 'il-n');
  cable(c, [[-6.2, 6.8, -0.6], [-3, 4, -0.6], [-2, 0.1, 2], [4, 0.1, 2]], 'il-cable il-cable--grueso');
  c.caja(3, 0, -1, 8, 4.2, 6, 'il-n', { tapa: 'il-n2' });
  for (let k = 0; k < 4; k++) c.elipse(4.5 + k * 1.7, 4.21, 2, 0.6, 'il-ventila');
  // el interruptor (breaker) con su chispa
  c.caja(-8, 10, 3, 0.8, 3.4, 2.4, 'il-s2');
  c.caraX(-7.19, 10.6, 3.6, 1.1, 2.1, 'il-o');
  c.raw(`<path class="il-rayo" d="M${c.P(-4, 14, 4).join(',')} l-9,14 h8 l-6,13 l16,-18 h-8 l6,-9 z"/>`);
  writeFileSync(join(OUT, 'enchufalo.svg'), c.svg('Una clavija en la pared que alimenta un servidor, con un interruptor a punto de saltar'));
}

// ---------------------------------------------------------------- 4. El servidor del despacho
{
  const c = lienzo(160, 22);
  c.tapa(-7, 0, -6, 16, 14, 'il-piso');
  rack(c, -2, -2, { tarjetas: 3, alto: 13 });
  // la memoria de cada GPU: pesos y KV cache
  for (let k = 0; k < 3; k++) {
    const x = 5.5 + k * 1.6;
    c.caja(x, 0, 5, 1, 4.2, 1, 'il-s2');
    c.caja(x, 0, 5, 1, 1.7, 1, 'il-a');
    c.caja(x, 1.7, 5, 1, 0.6 + k * 0.7, 1, 'il-g');
  }
  writeFileSync(join(OUT, 'servidor-despacho.svg'), c.svg('Un rack con un servidor de tres GPUs y la memoria de cada una'));
}

// ---------------------------------------------------------------- 5. El cuarto
{
  const c = lienzo(150, 40);
  c.tapa(-9, 0, -7, 20, 14, 'il-piso');
  c.caja(-9, 0, -8, 20, 12, 1, 'il-s1');
  c.caja(-10, 0, -8, 1, 12, 15, 'il-s1');
  // el aire acondicionado con su aire frío
  c.caja(-4, 8.6, -7, 7, 2.2, 1.6, 'il-s2');
  for (let k = 0; k < 3; k++) cable(c, [[-3 + k * 2, 8.2, -5.2], [-2.5 + k * 2, 6.8, -3.8], [-3 + k * 2, 5.4, -2.4]], 'il-aire');
  rack(c, 2, -5, { tarjetas: 3, alto: 11 });
  // el UPS con su batería
  c.caja(-7.5, 0, 1, 3.4, 4.6, 4, 'il-n', { tapa: 'il-n2' });
  c.caraZ(-7, 1.2, 5.01, 2.4, 2.4, 'il-s2');
  for (let k = 0; k < 3; k++) c.caraZ(-6.7 + k * 0.7, 1.6, 5.02, 0.5, 1.6, 'il-g');
  cable(c, [[-4.1, 1, 3], [2, 0.1, 3], [2, 0.1, -1.4]], 'il-cable il-cable--grueso');
  writeFileSync(join(OUT, 'el-cuarto.svg'), c.svg('El cuarto del servidor: el aire acondicionado, el UPS y el rack'));
}
// ---------------------------------------------------------------- Tu compu: una torre con UNA tarjeta y las capas del modelo
{
  const c = lienzo(150, 40);
  c.caja(-6, -0.4, -4, 22, 0.4, 12, 'il-mesa');
  const zf = 4.6;
  c.caja(0, 0, 0, 8, 10, zf, 'il-n', { tapa: 'il-n2' });
  c.caraZ(0.5, 0.5, zf + 0.01, 7, 9, 'il-hueco');
  c.caraZ(2.6, 3.8, zf + 0.02, 5, 5.7, 'il-n2');
  c.caja(3.6, 6.6, zf - 0.6, 1.8, 2.2, 0.6, 'il-s2');
  c.elipse(4.5, 7.7, zf + 0.01, 0.8, 'il-ventila');
  for (let k = 0; k < 2; k++) c.caraZ(6.2 + k * 0.3, 6.3, zf + 0.03, 0.15, 2.6, 'il-a');
  // una sola tarjeta de video
  c.caja(2.8, 4.6, zf - 1.4, 4.8, 0.9, 1.4, 'il-g');
  c.caraZ(0.5, 0.5, zf + 0.04, 7, 1.6, 'il-n2');
  // las capas del modelo: unas en la VRAM (verde) y otras en la RAM (azul), con un token que pasa por ellas
  for (let k = 0; k < 6; k++) c.caja(10, 0.2 + k * 0.7, 1, 2.6, 0.4, 2.6, 'il-y');
  for (let k = 0; k < 3; k++) c.caja(13.4, 0.2 + k * 0.7, 1, 2.6, 0.4, 2.6, 'il-a');
  c.punto(11.3, 4.6, 2.3, 2.6, 'il-token');
  // el monitor con la respuesta
  c.caja(-5, 0, -3.6, 1.2, 0.4, 3, 'il-n');
  c.caja(-4.5, 0.4, -3.3, 0.4, 5, 2.4, 'il-n');
  c.caraX(-4.09, 1.0, -3.1, 2, 3.9, 'il-pant');
  for (let k = 0; k < 3; k++) c.caraX(-4.08, 4.1 - k * 0.8, -2.8, 1.4, 0.3, 'il-texto');
  writeFileSync(join(OUT, 'tu-compu.svg'), c.svg('Una computadora de escritorio abierta con una tarjeta de video, y las capas del modelo repartidas entre la tarjeta y la RAM'));
}

// ---------------------------------------------------------------- La caja de memoria unificada: cajas chicas con una columna de memoria
{
  const c = lienzo(150, 40);
  c.caja(-6, -0.4, -4, 22, 0.4, 12, 'il-mesa');
  // una Mac mini, una Mac Studio y una DGX Spark
  c.caja(-4, 0, 1, 3.2, 1.0, 3.2, 'il-s1');
  c.caja(1, 0, 0.5, 4.6, 2.2, 4.6, 'il-s1');
  c.caraZ(1.6, 1.4, 5.11, 0.3, 0.3, 'il-n');
  c.caja(8, 0, 1, 3.8, 1.3, 3.8, 'il-y');
  c.caraZ(8.2, 0.2, 4.81, 3.4, 0.9, 'il-n');
  // la columna de memoria sobre la Mac Studio: mucha memoria, casi llena con los pesos
  c.caja(2.2, 2.6, 1.7, 2.2, 7.2, 2.2, 'il-hueco');
  c.caja(2.2, 2.6, 1.7, 2.2, 1.2, 2.2, 'il-s2');
  c.caja(2.2, 3.8, 1.7, 2.2, 3.4, 2.2, 'il-g');
  c.caja(2.2, 7.2, 1.7, 2.2, 0.8, 2.2, 'il-a');
  // la barra de lo que lleva leído del prompt: lenta
  c.caraZ(1.3, 0.7, 5.12, 4.0, 0.3, 'il-n');
  c.caraZ(1.3, 0.7, 5.13, 1.4, 0.3, 'il-o');
  writeFileSync(join(OUT, 'memoria-unificada.svg'), c.svg('Una Mac mini, una Mac Studio y una DGX Spark, con la columna de memoria de la Mac llena de pesos y la barra de lectura a medias'));
}

// ---------------------------------------------------------------- Los 6 casos: seis racks iguales, cada uno con sus GPUs
{
  const c = lienzo(150, 30);
  c.tapa(-4, 0, -4, 27, 16, 'il-piso');
  const tarjetas = [3, 2, 2, 4, 2, 3], colores = ['il-g', 'il-a', 'il-y', 'il-g', 'il-o', 'il-a'];
  for (let k = 0; k < 6; k++) rack(c, (k % 3) * 7.5, Math.floor(k / 3) * 7, { tarjetas: tarjetas[k], alto: 8, color: colores[k] });
  writeFileSync(join(OUT, 'casos.svg'), c.svg('Seis racks iguales, cada uno con sus GPUs: los seis casos sobre el mismo servidor'));
}
// ---------------------------------------------------------------- La calculadora: la escalera de equipos y la memoria de cálculo
{
  const c = lienzo(150, 40);
  c.tapa(-6, 0, -4, 30, 13, 'il-piso');
  // la escalera, de chico a grande: una Jetson, una caja, una torre y un rack; el escalón elegido, con sus GPUs encendidas
  c.caja(-4, 0, 3, 2.2, 0.8, 2.2, 'il-s1');
  c.caja(0, 0, 2.5, 3.2, 1.8, 3.2, 'il-s1');
  c.caja(5, 0, 2, 2.6, 6, 4.4, 'il-n', { tapa: 'il-n2' });
  c.caraZ(5.4, 3.2, 6.41, 1.8, 0.5, 'il-a');
  c.caraZ(5.4, 2.3, 6.41, 1.8, 0.5, 'il-a');
  rack(c, 10, 1, { tarjetas: 3, alto: 11, color: 'il-g' });
  // la hoja de la memoria de cálculo, en el piso al frente: renglones y el resultado resaltado
  c.tapa(16.5, 0.05, 7, 6, 4.6, 'il-s1');
  for (let k = 0; k < 4; k++) c.tapa(17.2, 0.1, 7.6 + k * 0.9, k === 3 ? 2.6 : 4.4, 0.35, k === 3 ? 'il-y' : 'il-n2');
  writeFileSync(join(OUT, 'calculadora.svg'), c.svg('Una escalera de equipos, de una Jetson a un rack con sus GPUs encendidas, y la hoja de la memoria de cálculo al frente'));
}
console.log('[ilustraciones] listas en content/ilustraciones/');

// ---------------------------------------------------------------- La workstation: la torre con dos GPUs pegadas, el aire caliente y el microondas
{
  const c = lienzo(150, 30);
  c.tapa(-6, 0, -4, 24, 12, 'il-piso');
  const zf = 4.6;
  c.caja(0, 0, 0, 10, 12, zf, 'il-n', { tapa: 'il-n2' });
  c.caraZ(0.5, 0.5, zf + 0.01, 9, 11, 'il-hueco');
  c.caraZ(3.2, 4.6, zf + 0.02, 6.2, 6.8, 'il-n2');
  c.caja(4.6, 8.0, zf - 0.6, 2.2, 2.6, 0.6, 'il-s2');
  c.elipse(5.7, 9.3, zf + 0.01, 1.0, 'il-ventila');
  // dos GPUs pegadas: la de abajo le sopla aire caliente a la de arriba
  c.caja(3.4, 6.0, zf - 1.4, 6.0, 0.9, 1.4, 'il-o'); c.caja(3.4, 4.9, zf - 1.4, 6.0, 0.9, 1.4, 'il-g');
  for (let k = 0; k < 3; k++) cable(c, [[4.6 + k * 1.6, 4.7, zf - 0.2], [4.9 + k * 1.6, 5.4, zf + 0.2], [4.6 + k * 1.6, 6.2, zf + 0.4]], 'il-cable il-cable--y');
  // el camino entre las dos, por la tarjeta madre (PCIe)
  cable(c, [[9.6, 6.4, zf - 0.6], [9.9, 6.4, zf - 0.6], [9.9, 5.3, zf - 0.6], [9.6, 5.3, zf - 0.6]], 'il-cable il-cable--a');
  c.caraZ(0.5, 0.5, zf + 0.04, 9, 1.8, 'il-n2');
  // la pared con su contacto y el microondas en la mesita
  c.caja(12, 0, -3, 0.4, 9, 9, 'il-s1');
  c.caraX(11.99, 3.4, 1.2, 0.9, 1.4, 'il-s2');
  c.caja(12.6, 0, 2.6, 4.2, 3.6, 3.2, 'il-mesa');
  c.caja(13, 3.6, 3.0, 3.4, 2.2, 2.4, 'il-s2', { tapa: 'il-s1' });
  c.caraZ(13.2, 3.9, 5.41, 2.2, 1.6, 'il-pant');
  cable(c, [[10, 0.6, 2], [11.8, 0.6, 2], [11.8, 3.8, 1.6]], 'il-cable il-cable--grueso');
  cable(c, [[14.6, 3.8, 3.0], [12.2, 3.6, 1.6]], 'il-cable il-cable--grueso');
  c.punto(12.1, 6.2, 1.6, 3, 'il-led2');
  writeFileSync(join(OUT, 'workstation.svg'), c.svg('La torre con dos GPUs pegadas, el aire caliente de la de abajo hacia la de arriba y un microondas en el mismo contacto'));
}

// ---------------------------------------------------------------- La escala: el cuarto chico junto a un rack enorme
{
  const c = lienzo(150, 30);
  c.tapa(-12, 0, -8, 30, 16, 'il-piso');
  // el cuarto del despacho: su rack chico y el servidor de 8 GPUs en el piso, abierto
  rack(c, 6, -5, { tarjetas: 3, alto: 7 });
  c.caja(1, 0, 1, 4, 3, 6, 'il-n', { tapa: 'il-n2' });
  for (let k = 0; k < 8; k++) c.caja(1.5 + (k % 2) * 1.6, 3, 1.6 + Math.floor(k / 2) * 1.3, 1.2, 0.5, 0.9, k === 2 ? 'il-o' : 'il-g');
  // el rack NVL72, mucho más alto, con sus bandejas y las tuberías del líquido
  c.caja(-9, 0, -6, 4, 20, 5, 'il-n', { tapa: 'il-n2' });
  for (let k = 0; k < 18; k++) c.caraZ(-8.6, 1 + k * 1.02, -0.99, 3.2, 0.7, k > 7 && k < 11 ? 'il-a' : 'il-s2');
  cable(c, [[-4.8, 0.5, -5], [-4.8, 19, -5]], 'il-cable il-cable--a');
  cable(c, [[-4.8, 0.5, -3.6], [-4.8, 19, -3.6]], 'il-cable il-cable--y');
  for (let k = 0; k < 4; k++) cable(c, [[-4.6, 4 + k * 4, -2], [-2.4, 4.4 + k * 4, -1.2], [-0.6, 4 + k * 4, -0.4]], 'il-aire');
  writeFileSync(join(OUT, 'la-escala.svg'), c.svg('El cuarto del despacho con un servidor de ocho GPUs en el piso, junto a un rack NVL72 mucho más alto con sus tuberías de líquido'));
}

// ---------------------------------------------------------------- La fila de racks: cinco gabinetes unidos, la fibra de colores por arriba
{
  const c = lienzo(150, 30);
  c.tapa(-14, 0, -6, 34, 16, 'il-piso');
  // las losetas perforadas del pasillo frío
  for (let k = 0; k < 5; k++) c.tapa(-12 + k * 4.4, 0.02, 6.4, 3.6, 2.4, 'il-s1');
  // los cinco gabinetes: cuatro de cómputo (dos servidores grandes cada uno) y el de red al centro
  for (let k = 0; k < 5; k++) {
    const x = -12 + k * 4.4;
    c.caja(x, 0, 0, 4.2, 15, 6, 'il-n', { tapa: 'il-n2' });
    if (k === 2) for (let s = 0; s < 8; s++) c.caraZ(x + 0.4, 6 + s * 0.55, 6.01, 3.4, 0.35, ['il-a', 'il-g', 'il-y', 'il-o'][s % 4]);
    else for (const y of [3.2, 8]) { c.caraZ(x + 0.3, y, 6.01, 3.6, 3.6, 'il-s2'); c.caraZ(x + 0.5, y + 3.0, 6.02, 3.2, 0.3, 'il-led2'); }
  }
  // la charola de la fibra y los rieles de colores que bajan al gabinete de red
  c.caja(-12, 15.6, 1, 22, 0.5, 1.4, 'il-y');
  ['il-cable--a', 'il-cable--y', 'il-cable--grueso'].forEach((cl, i) => cable(c, [[-10 + i * 0.4, 15, 1.6], [-10 + i * 0.4, 16.1, 1.6], [-2.6 + i * 0.3, 16.1, 1.6], [-2.6 + i * 0.3, 15, 1.6]], `il-cable ${cl}`));
  // los dos busways de arriba
  c.caja(-13, 18, -3, 24, 0.6, 0.8, 'il-o');
  c.caja(-13, 18, -5, 24, 0.6, 0.8, 'il-a');
  writeFileSync(join(OUT, 'fila-de-racks.svg'), c.svg('Cinco gabinetes unidos en fila sobre un piso falso, con la fibra de colores por arriba hacia el gabinete de red del centro y dos busways'));
}

// ---------------------------------------------------------------- El DGX B200 por dentro: el chasis de 10U abierto, la bandeja de GPUs afuera
{
  const c = lienzo(150, 30);
  c.tapa(-10, 0, -6, 28, 16, 'il-piso');
  // el chasis abierto, con la bandeja de la tarjeta madre abajo y las fuentes atrás
  c.caja(-4, 0, -2, 10, 7, 8, 'il-n', { tapa: 'il-n2' });
  c.caraZ(-3.6, 0.4, 6.01, 9.2, 2.2, 'il-s2');
  for (let k = 0; k < 8; k++) c.caraZ(-3.4 + k * 1.1, 0.6, 6.02, 0.8, 1.8, 'il-s1');                 // las bahías U.2 del frente
  for (let k = 0; k < 6; k++) c.punto(-3.2 + k * 1.7, 4.6, 6.02, 4, 'il-ventila');                    // los ventiladores del frente
  // la bandeja de GPUs, sacada hacia el frente: las ocho B200 con sus disipadores y los dos NVSwitch
  c.caja(-2, 0, 8, 9, 0.6, 7, 'il-s2', { tapa: 'il-n2' });
  for (let k = 0; k < 8; k++) c.caja(-1.6 + (k % 4) * 2.1, 0.6, 8.6 + Math.floor(k / 4) * 3.6, 1.7, 1.6, 2.6, 'il-g', { tapa: 'il-a' });
  c.caja(2.6, 0.6, 11.7, 0.9, 0.5, 0.8, 'il-o'); c.caja(3.8, 0.6, 11.7, 0.9, 0.5, 0.8, 'il-o');
  // NVLink de las GPUs a los NVSwitch
  for (let k = 0; k < 4; k++) cable(c, [[-0.8 + k * 2.1, 2.3, 10.4], [3.6, 1.4, 12.1]], 'il-cable il-cable--a');
  // la memoria y los dos CPUs, arriba del chasis
  c.caja(-3, 7, -1, 3.4, 0.4, 3, 'il-s1');
  for (let k = 0; k < 6; k++) c.caja(-2.8 + k * 0.55, 7.4, -0.6, 0.2, 0.9, 2.2, 'il-y');
  c.caja(1.2, 7, -1, 2.2, 0.8, 2.2, 'il-o');
  writeFileSync(join(OUT, 'dgx-por-dentro.svg'), c.svg('Un servidor DGX B200 abierto, con la bandeja de las ocho GPUs sacada al frente y sus dos NVSwitch, los ventiladores, las bahías de discos y la memoria'));
}

// ---------------------------------------------------------------- Visión en tiempo real: la banda, la viga de cámaras y el gabinete del borde
{
  const c = lienzo(150, 30);
  c.tapa(-12, 0, -6, 30, 16, 'il-piso');
  // la banda con sus cajas
  c.caja(-11, 0, 3, 24, 1.6, 3, 'il-n', { tapa: 'il-n2' });
  for (let k = 0; k < 5; k++) c.caja(-10 + k * 4.6, 1.6, 3.5, 1.8, 1.4, 2, k === 3 ? 'il-o' : 'il-y');
  // la viga sobre la banda, con sus postes y cuatro cámaras mirando hacia abajo
  c.caja(-11, 0, 1.6, 0.6, 9, 0.6, 'il-s2'); c.caja(12.4, 0, 1.6, 0.6, 9, 0.6, 'il-s2');
  c.caja(-11, 9, 1.6, 24, 0.6, 0.6, 'il-s2', { tapa: 'il-s1' });
  for (let k = 0; k < 4; k++) {
    const x = -8.4 + k * 5.6;
    c.caja(x, 7.6, 2.4, 1.2, 1.4, 1.6, 'il-s1');
    c.punto(x + 0.6, 7.6, 4.0, 3.2, 'il-n');
    c.punto(x + 0.6, 7.6, 4.0, 1.4, k === 1 ? 'il-led2' : 'il-led');
  }
  // el cable de cada cámara por la viga hasta el gabinete
  cable(c, [[-7.8, 9.6, 1.9], [13.6, 9.6, 1.9], [15.4, 9.6, 1.9], [15.4, 7.6, 1.9]], 'il-cable il-cable--a');
  cable(c, [[-2.2, 9.7, 2.1], [15.6, 9.7, 2.1], [15.6, 7.6, 2.1]], 'il-cable il-cable--y');
  // el gabinete del borde en la pared: el switch con sus puertos y la Jetson
  c.caja(14, 2, -3, 4, 5.6, 4.6, 'il-n', { tapa: 'il-n2' });
  c.caraZ(14.3, 2.3, 1.61, 3.4, 5, 'il-hueco');
  c.caraZ(14.5, 6.2, 1.62, 3, 0.8, 'il-s2');
  for (let k = 0; k < 6; k++) c.caraZ(14.7 + k * 0.45, 6.4, 1.63, 0.3, 0.35, k < 4 ? 'il-led' : 'il-n2');
  c.caraZ(14.8, 3.0, 1.62, 2.4, 1.8, 'il-g');
  c.caraZ(15.1, 4.1, 1.63, 0.5, 0.5, 'il-led2');
  writeFileSync(join(OUT, 'vision.svg'), c.svg('Una banda con cajas bajo una viga con cuatro cámaras, y sus cables que van a un gabinete en la pared con el switch y la Jetson'));
}

// ---------------------------------------------------------------- El modelo gigante: la bandeja de 8 GPUs con la columna de memoria de cada una y una capa de expertos
{
  const c = lienzo(150, 30);
  c.tapa(-10, 0, -6, 30, 16, 'il-piso');
  // la bandeja de GPUs, como en «El DGX por dentro»: ocho GPUs con sus disipadores
  c.caja(-4, 0, -2, 13, 0.6, 9, 'il-s2', { tapa: 'il-n2' });
  // sobre cada GPU, su memoria: los pesos abajo, el KV encima; la última, llena hasta rebasar
  const kv = [1.4, 2.0, 1.1, 2.6, 1.7, 2.3, 1.0, 3.6];
  for (let k = 0; k < 8; k++) {
    const x = -3.4 + (k % 4) * 3.1, z = -1.2 + Math.floor(k / 4) * 4.2;
    c.caja(x, 0.6, z, 2.2, 1.2, 3, 'il-g', { tapa: 'il-a' });
    c.caja(x + 0.5, 1.8, z + 0.8, 1.2, 4.6, 1.2, 'il-a');
    c.caja(x + 0.5, 6.4, z + 0.8, 1.2, Math.min(kv[k], 2.8), 1.2, 'il-g');
    if (kv[k] > 2.8) c.caja(x + 0.5, 9.2, z + 0.8, 1.2, kv[k] - 2.8, 1.2, 'il-o');
    else c.caja(x + 0.5, 6.4 + kv[k], z + 0.8, 1.2, 2.8 - kv[k], 1.2, 'il-hueco');
  }
  // una capa de expertos a un lado: unos cuantos prendidos
  const prendidos = new Set([2, 5, 9, 14, 18, 21, 27, 30]);
  for (let k = 0; k < 32; k++) c.caja(12 + (k % 4) * 1.1, 0, -1 + Math.floor(k / 4) * 1.1, 0.8, prendidos.has(k) ? 0.9 : 0.3, 0.8, prendidos.has(k) ? 'il-y' : 'il-s1');
  writeFileSync(join(OUT, 'modelo-gigante.svg'), c.svg('La bandeja de ocho GPUs de un DGX con una columna de memoria sobre cada una, los pesos abajo y las conversaciones encima, una de ellas rebasada, y a un lado una capa de expertos con unos cuantos prendidos'));
}
