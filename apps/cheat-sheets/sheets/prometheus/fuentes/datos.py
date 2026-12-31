"""Las métricas de Alba con horas fijas: del 2 de noviembre de 2026 a las 10:00 al 3 a las 12:00 (UTC), una lectura cada 15 s.

Se escriben en formato OpenMetrics y `promtool tsdb create-blocks-from openmetrics` las mete a una base de Prometheus.
Lo que pasa en esos datos (lo dice el bloque «de partida» de la hoja):

- gateway-1 atiende el triple que gateway-2; gateway-2 es más lento y se reinicia a las 11:45 (sus contadores vuelven a 0);
- desde las 11:30 hay errores 500;
- desde las 6:00 del día 3 llegan más celulares que el día anterior;
- la GPU de nodo-gpu-2 se calienta a las 11:30 y su exporter deja de responder a las 11:45.
"""

from __future__ import annotations

from collections.abc import Iterator
from datetime import datetime, timezone
from pathlib import Path


def hora(dia: int, h: int, m: int = 0) -> int:
    return int(datetime(2026, 11, dia, h, m, tzinfo=timezone.utc).timestamp())


PASO = 15
INICIO, FIN = hora(2, 10), hora(3, 12)
ERRORES, REINICIO, MAS_CELULARES, GPU_CAIDA = hora(3, 11, 30), hora(3, 11, 45), hora(3, 6), hora(3, 11, 45)
TICS = range(INICIO, FIN + 1, PASO)
Serie = tuple[str, dict[str, str], list[tuple[int, float]]]


def contador(por_tic, reinicio: int | None = None) -> list[tuple[int, float]]:
    """La historia de un contador: por_tic(t) es lo que sube en cada lectura; en `reinicio` vuelve a empezar de 0."""
    total, puntos = 0.0, []
    for t in TICS:
        if t == reinicio:
            total = 0.0
        total = round(total + por_tic(t), 4)
        puntos.append((t, total))
    return puntos


def histograma(nombre: str, labels: dict[str, str], por_tic: dict[str, int], suma: float, reinicio: int | None = None) -> Iterator[Serie]:
    for le, n in por_tic.items():
        yield f"{nombre}_bucket", {**labels, "le": le}, contador(lambda t, n=n: n, reinicio)
    yield f"{nombre}_count", labels, contador(lambda t: por_tic["+Inf"], reinicio)
    yield f"{nombre}_sum", labels, contador(lambda t: suma, reinicio)


def familias() -> Iterator[tuple[str, str, list[Serie]]]:
    gw = [({"job": "gateway", "instance": "gateway-1:8000"}, 90, 3, 3, None), ({"job": "gateway", "instance": "gateway-2:8000"}, 30, 1, 1, REINICIO)]
    series: list[Serie] = []
    for labels, ok, malos, errores, reinicio in gw:
        series.append(("gateway_requests_total", {**labels, "status": "200"}, contador(lambda t, n=ok: n, reinicio)))
        series.append(("gateway_requests_total", {**labels, "status": "422"}, contador(lambda t, n=malos: n, reinicio)))
        series.append(("gateway_requests_total", {**labels, "status": "500"}, contador(lambda t, n=errores: n if t > ERRORES else 0, reinicio)))
    yield "gateway_requests", "counter", series

    rapido = {"0.05": 40, "0.1": 80, "0.2": 96, "0.3": 96, "0.5": 96, "1.0": 96, "2.5": 96, "+Inf": 96}
    lento = {"0.05": 4, "0.1": 10, "0.2": 20, "0.3": 26, "0.5": 30, "1.0": 32, "2.5": 32, "+Inf": 32}
    yield "gateway_latencia_seconds", "histogram", [
        *histograma("gateway_latencia_seconds", gw[0][0], rapido, 6.4), *histograma("gateway_latencia_seconds", gw[1][0], lento, 6.8, REINICIO)]

    def vuelo(t: int, base: int) -> int:
        return base + (t // PASO) % 4 + (30 if hora(3, 11, 20) <= t < hora(3, 11, 25) else 0)
    yield "gateway_en_vuelo", "gauge", [("gateway_en_vuelo", labels, [(t, vuelo(t, base)) for t in TICS]) for (labels, *_), base in zip(gw, (3, 1))]

    antes = {"v3": (29, 29, 19, 19), "v4": (7, 7, 5, 5)}
    ahora = {"v3": (19, 48, 15, 14), "v4": (5, 12, 4, 3)}
    cl = {"v3": {"job": "clasificador", "instance": "clasificador-1:8001"}, "v4": {"job": "clasificador", "instance": "clasificador-2:8001"}}
    yield "modelo_predicciones", "counter", [
        ("modelo_predicciones_total", {**cl[v], "modelo": v, "categoria": c}, contador(lambda t, v=v, i=i: (ahora if t > MAS_CELULARES else antes)[v][i]))
        for v in cl for i, c in enumerate(("Bicicletas", "Celulares", "Guitarras", "Joyería"))]
    yield "modelo_confianza", "histogram", [
        *histograma("modelo_confianza", {**cl["v3"], "modelo": "v3"}, {"0.5": 5, "0.7": 17, "0.8": 29, "0.9": 52, "1.0": 96, "+Inf": 96}, 80.6),
        *histograma("modelo_confianza", {**cl["v4"], "modelo": "v4"}, {"0.5": 5, "0.7": 10, "0.8": 14, "0.9": 19, "1.0": 24, "+Inf": 24}, 16.8)]

    nodos = [{"job": "dcgm", "instance": f"nodo-gpu-{n}:9400", "Hostname": f"nodo-gpu-{n}", "gpu": "0"} for n in (1, 2)]
    gpu = {"DCGM_FI_DEV_GPU_UTIL": (lambda t: 55 + (t // PASO) % 5 * 5, lambda t: 97), "DCGM_FI_DEV_FB_USED": (lambda t: 9800, lambda t: 15200),
           "DCGM_FI_DEV_FB_FREE": (lambda t: 6200, lambda t: 800), "DCGM_FI_DEV_GPU_TEMP": (lambda t: 61, lambda t: 89 if t >= ERRORES else 74)}
    for nombre, valores in gpu.items():
        yield nombre, "gauge", [(nombre, nodo, [(t, f(t)) for t in TICS if nodo is nodos[0] or t < GPU_CAIDA]) for nodo, f in zip(nodos, valores)]

    objetivos = [(labels, None) for labels, *_ in gw] + [(x, None) for x in cl.values()] + [
        ({"job": "dcgm", "instance": "nodo-gpu-1:9400"}, None), ({"job": "dcgm", "instance": "nodo-gpu-2:9400"}, GPU_CAIDA)]
    yield "up", "gauge", [("up", labels, [(t, 0 if caida and t >= caida else 1) for t in TICS]) for labels, caida in objetivos]


def escribir(destino: Path) -> None:
    with destino.open("w", encoding="utf-8") as f:
        for familia, tipo, series in familias():
            f.write(f"# TYPE {familia} {tipo}\n")
            for nombre, labels, puntos in series:
                cabeza = nombre + "{" + ",".join(f'{k}="{v}"' for k, v in labels.items()) + "}"
                f.writelines(f"{cabeza} {valor!r} {t}\n" for t, valor in puntos)
        f.write("# EOF\n")
