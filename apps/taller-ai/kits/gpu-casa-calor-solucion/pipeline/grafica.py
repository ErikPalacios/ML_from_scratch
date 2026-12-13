"""Paso 4: la gráfica. Dibuja curva.json en un SVG, sin matplotlib: solo texto. Dos paneles: (1) tokens/s y temperatura contra
minutos, una línea por corrida (la temperatura, punteada y con su propio eje a la derecha); (2) tokens/s contra temperatura,
un punto por ventana. Un SVG es un archivo de texto que el navegador dibuja: <path d="M x,y L x,y …"> es una línea.

    python3 pipeline/grafica.py        # curva.json → curva.svg (ábrelo con: open curva.svg)

Contrato:
- escala(v, d0, d1, p0, p1) -> float: lleva v del rango de datos [d0, d1] al rango de pixeles [p0, p1], en línea recta
  (p0 + (v − d0) ÷ (d1 − d0) × (p1 − p0)). p1 puede ser menor que p0 (el eje y del SVG crece hacia abajo). Si d0 == d1,
  el centro (p0 + p1) ÷ 2.
- ruta(xs, ys, caja, dx, dy) -> str: el atributo d de un <path>: «M x,y L x,y L …» con cada punto llevado a la caja
  (x0, y0, x1, y1) en pixeles: x con dx = (d0, d1) a [x0, x1], y con dy a [y1, y0] (lo alto arriba). Un punto con x o y
  None corta la línea: el siguiente empieza con «M» otra vez. Coordenadas con 1 decimal. Sin puntos, "".
- dispersion(corridas) -> list[tuple]: un (temp, tokens_s, corrida) por cada ventana de cada corrida que tenga los dos.
- dominio(valores, margen=0.05) -> (min, max): el rango de los valores sin None, abierto un margen a cada lado; si todos son
  iguales, ±1; si no hay, (0, 1).
"""
from __future__ import annotations

import sys
from pathlib import Path
from xml.sax.saxutils import escape

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
from mundo.comun import CURVA, GRAFICA, escribir_texto, leer_json  # noqa: E402


def escala(v: float, d0: float, d1: float, p0: float, p1: float) -> float:
    if d1 == d0:
        return (p0 + p1) / 2
    return p0 + (v - d0) / (d1 - d0) * (p1 - p0)


def ruta(xs: list, ys: list, caja: tuple, dx: tuple, dy: tuple) -> str:
    x0, y0, x1, y1 = caja
    partes, nuevo = [], True
    for x, y in zip(xs, ys):
        if x is None or y is None:
            nuevo = True
            continue
        px, py = escala(x, dx[0], dx[1], x0, x1), escala(y, dy[0], dy[1], y1, y0)
        partes.append(f"{'M' if nuevo else 'L'} {px:.1f},{py:.1f}")
        nuevo = False
    return " ".join(partes)


def dispersion(corridas: list[dict]) -> list[tuple]:
    return [(v["temp"], v["tokens_s"], r["corrida"]) for r in corridas for v in r["curva"] if v["temp"] is not None and v["tokens_s"] is not None]


def dominio(valores, margen: float = 0.05) -> tuple[float, float]:
    xs = [v for v in valores if v is not None]
    if not xs:
        return (0.0, 1.0)
    a, b = min(xs), max(xs)
    if a == b:
        return (a - 1, b + 1)
    m = (b - a) * margen
    return (a - m, b + m)


# ---------------------------------------------------------------- plomería (viene dada)
COLORES = ["#2f6fdf", "#e07b00", "#1a9e5a", "#b0399a", "#6b6b6b"]
W, H = 960, 420


def _ejes(caja, dx, dy, etx, ety, ety2=None, dy2=None) -> list[str]:
    x0, y0, x1, y1 = caja
    out = [f'<rect x="{x0}" y="{y0}" width="{x1 - x0}" height="{y1 - y0}" fill="none" stroke="#bbb"/>']
    for i in range(6):
        vx = dx[0] + (dx[1] - dx[0]) * i / 5
        px = escala(vx, dx[0], dx[1], x0, x1)
        out.append(f'<text x="{px:.1f}" y="{y1 + 16}" font-size="11" text-anchor="middle" fill="#555">{vx:.0f}</text>')
        vy = dy[0] + (dy[1] - dy[0]) * i / 5
        py = escala(vy, dy[0], dy[1], y1, y0)
        out.append(f'<text x="{x0 - 6}" y="{py + 4:.1f}" font-size="11" text-anchor="end" fill="#555">{vy:.0f}</text>')
        out.append(f'<line x1="{x0}" y1="{py:.1f}" x2="{x1}" y2="{py:.1f}" stroke="#eee"/>')
        if dy2:
            v2 = dy2[0] + (dy2[1] - dy2[0]) * i / 5
            out.append(f'<text x="{x1 + 6}" y="{py + 4:.1f}" font-size="11" fill="#a33">{v2:.0f}</text>')
    out.append(f'<text x="{(x0 + x1) / 2}" y="{y1 + 34}" font-size="12" text-anchor="middle">{escape(etx)}</text>')
    out.append(f'<text x="{x0 - 40}" y="{(y0 + y1) / 2}" font-size="12" text-anchor="middle" transform="rotate(-90 {x0 - 40} {(y0 + y1) / 2})">{escape(ety)}</text>')
    if ety2:
        out.append(f'<text x="{x1 + 40}" y="{(y0 + y1) / 2}" font-size="12" fill="#a33" text-anchor="middle" transform="rotate(90 {x1 + 40} {(y0 + y1) / 2})">{escape(ety2)}</text>')
    return out


def svg(datos: dict) -> str:
    rs = datos["corridas"]
    a = (70, 40, 470, 340)
    b = (570, 40, 900, 340)
    mins = [v["min"] for r in rs for v in r["curva"]]
    tps = [v["tokens_s"] for r in rs for v in r["curva"]]
    temps = [v["temp"] for r in rs for v in r["curva"]]
    dx, dy, dt = (0, max(mins + [1])), (0, dominio(tps)[1]), dominio(temps)
    titulo = "Calor y throttling" + (" · MUESTRA del kit (no es tu laptop)" if datos.get("muestra") else "")
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" font-family="system-ui, sans-serif">',
           '<rect width="100%" height="100%" fill="#fff"/>',
           f'<text x="{W / 2}" y="22" font-size="15" text-anchor="middle" font-weight="600">{escape(titulo)}</text>']
    out += _ejes(a, dx, dy, "minutos de carga", "tokens/s (todo el motor)", "temperatura °C (punteada)", dt)
    con_temp = [p for p in dispersion(rs)]
    out += _ejes(b, dominio([p[0] for p in con_temp]), dominio([p[1] for p in con_temp]) if con_temp else (0, 1), "temperatura de la GPU (°C)", "tokens/s")
    for i, r in enumerate(rs):
        col = COLORES[i % len(COLORES)]
        xs = [v["min"] for v in r["curva"]]
        out.append(f'<path d="{ruta(xs, [v["tokens_s"] for v in r["curva"]], a, dx, dy)}" fill="none" stroke="{col}" stroke-width="2"/>')
        if r["sensores"]:
            out.append(f'<path d="{ruta(xs, [v["temp"] for v in r["curva"]], a, dx, dt)}" fill="none" stroke="{col}" stroke-width="1.5" stroke-dasharray="4 3"/>')
        out.append(f'<text x="{a[0] + 8}" y="{a[1] + 16 + 15 * i}" font-size="12" fill="{col}">■ {escape(r["corrida"])} ({escape(r["config"] or "")}, {r["a_la_vez"]} a la vez)</text>')
    if con_temp:
        dxs, dys = dominio([p[0] for p in con_temp]), dominio([p[1] for p in con_temp])
        nombres = [r["corrida"] for r in rs]
        for tx, ty, cor in con_temp:
            col = COLORES[nombres.index(cor) % len(COLORES)]
            out.append(f'<circle cx="{escala(tx, dxs[0], dxs[1], b[0], b[2]):.1f}" cy="{escala(ty, dys[0], dys[1], b[3], b[1]):.1f}" r="3" fill="{col}" fill-opacity="0.7"/>')
    else:
        out.append(f'<text x="{(b[0] + b[2]) / 2}" y="{(b[1] + b[3]) / 2}" font-size="12" text-anchor="middle" fill="#777">sin temperatura (corrida sin sensores)</text>')
    out.append("</svg>")
    return "\n".join(out) + "\n"


def main() -> None:
    datos = leer_json(CURVA)
    if not datos:
        sys.exit("✗ falta curva.json: python3 pipeline/curva.py")
    texto = svg(datos)
    escribir_texto(GRAFICA, texto)
    print(f"→ {GRAFICA.name}: {texto.count('<path')} líneas y {texto.count('<circle')} puntos ({len(texto):,} bytes). Ábrela: open {GRAFICA.name}")


if __name__ == "__main__":
    main()
