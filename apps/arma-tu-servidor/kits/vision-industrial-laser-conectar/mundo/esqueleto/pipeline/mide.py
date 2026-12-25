"""De la nube de puntos a lo que le importa al inspector: alto, ancho, socavado, poros y tramos sin soldar."""
import math
from dataclasses import dataclass

import numpy as np
from scipy import ndimage as ndi

from calibra import a_mm

DY = 0.05                                          # mm, la malla a lo ancho
Y = np.arange(-32, 32 + DY / 2, DY)


@dataclass
class Medida:
    """En mm. Todo nace en nan: lo que nadie midió no vale 0, porque un 0 parece una medida."""
    largo: float = math.nan
    alto: float = math.nan                         # el punto más alto del cordón
    ancho: float = math.nan                        # el ancho medio
    socavado: float = math.nan                     # la zanja más honda junto al cordón
    poro: float = math.nan                         # la dimensión mayor del hueco más grande
    sin_soldar: float = math.nan                   # mm de cordón que faltan
    invalidos: float = math.nan                    # parte de los puntos que no se pudieron medir
    invalidos_pie: float = math.nan                # lo mismo, en el peor tramo de la orilla del cordón


# region nube
def nube(filas, h):
    """Perfiles en píxeles → alturas en una malla pareja (perfil, y). Donde no hubo línea queda NaN."""
    col, z = np.arange(filas.shape[1]), np.full((len(filas), len(Y)), np.nan, np.float32)
    for i, f in enumerate(filas):
        ok = np.isfinite(f)
        if ok.sum() < 200:
            continue
        y, zz = a_mm(h, col[ok], f[ok])
        z[i] = np.interp(Y, y, zz)
        cerca = np.searchsorted(y, Y).clip(1, len(y) - 1)
        z[i, np.minimum(np.abs(Y - y[cerca - 1]), np.abs(Y - y[cerca])) > 1.5 * DY] = np.nan   # no se inventa lo que no se vio
    return z
# endregion


def promedio(z, n):
    """Promedio de n × n que no se contagia con los huecos."""
    ok = np.isfinite(z)
    peso = ndi.uniform_filter(ok.astype(np.float32), n)
    return np.where(peso > 0.3, ndi.uniform_filter(np.where(ok, z, 0), n) / np.maximum(peso, 1e-6), np.nan)


# region placa
def enderezar(z):
    """Quita las placas: una recta por lado, lejos del cordón. Lo que queda es altura sobre la placa, venga chueca o no."""
    sobre = np.empty_like(z)
    for lado in (-1, 1):
        a, b = ((Y * lado > lo) & (Y * lado < hi) for lo, hi in ((13, 19), (24, 30)))
        za, zb = np.nanmedian(z[:, a], 1), np.nanmedian(z[:, b], 1)          # la mediana ignora salpicaduras
        m = (zb - za) / 11.0
        mio = Y * lado >= 0
        sobre[:, mio] = z[:, mio] - (za[:, None] + m[:, None] * (np.abs(Y[mio]) - 16.0))
    return sobre
# endregion


def orillas(h, c):
    """Dónde empieza y dónde acaba el cordón: se cruzan las alturas de 0.15 y 0.30 y se prolonga hasta la placa."""
    salen = []
    for lado in (-1, 1):
        zona = np.flatnonzero((Y - c) * lado > 0)[::lado]                    # del centro hacia afuera
        cruces = [np.argmax(h[:, zona] < u, axis=1) for u in (0.30, 0.15)]
        y30, y15 = Y[zona][cruces[0]], Y[zona][cruces[1]]
        salen.append(2 * y15 - y30)
    return salen


# region medir
def medir(filas, h, paso):
    z = nube(filas, h)
    hay = np.nanmedian(np.where(np.isfinite(z), z, -99), axis=1) > -3        # -99 = nada; la banda vacía está 6 mm abajo
    m = Medida(largo=float(hay.sum() * paso))
    if hay.sum() < 50:
        return m, None
    z = z[hay][5:-5]                                                         # sin las orillas de la placa
    m.invalidos = float(np.mean(~np.isfinite(z[:, np.abs(Y) < 25])))
    crudo = enderezar(z)
    sobre = promedio(crudo, 5)
    cerca = np.abs(Y) < 9
    centro = float(np.nanmedian(np.nansum(np.where(sobre[:, cerca] > 0.5, Y[cerca], 0), 1) / np.maximum((sobre[:, cerca] > 0.5).sum(1), 1)))
    izq, der = orillas(np.nan_to_num(sobre, nan=0.0), centro)
    nucleo = np.nan_to_num(crudo[:, np.abs(Y - centro) < 1.5], nan=-1.0)     # si el hoyo tapa la vista, cuenta como hoyo
    falta = np.median(nucleo, 1) < 0.0                                       # el cordón quedó abajo de la placa…
    falta = ndi.binary_opening(falta, np.ones(int(3 / paso)))                # …por 3 mm o más; si es más corto, es un poro
    m.sin_soldar = float(falta.sum() * paso)
    lejos = ~ndi.binary_dilation(falta, iterations=int(3 / paso))            # lo demás se mide fuera de ese tramo
    if lejos.sum() < 20:
        m.alto = m.ancho = m.socavado = m.poro = m.invalidos_pie = 0.0       # no hay cordón: con lo que falta basta para apartarla
        return m, sobre
    cordon = np.abs(Y - centro) < 4
    m.alto = float(np.nanpercentile(np.nanmax(sobre[lejos][:, cordon], 1), 99))
    m.ancho = float(np.median((der - izq)[lejos]))
    pie = (np.abs(Y - centro) > 4.6) & (np.abs(Y - centro) < 7)
    ciego = ~np.isfinite(crudo[lejos])                                       # lo que no se vio no está sano: se cuenta aparte
    m.invalidos_pie = float(max(ndi.uniform_filter1d(ciego[:, pie & (lado * (Y - centro) > 0)].mean(1), 11).max() for lado in (-1, 1)))
    zanja = -np.nanmin(np.where(np.isfinite(sobre), sobre, 0)[lejos][:, pie], 1)
    m.socavado = float(max(ndi.median_filter(zanja, 11).max(), 0))           # 11 perfiles seguidos: un punto malo no cuenta
    m.poro = buscar_poros(np.where(lejos[:, None], crudo, np.nan)[:, cordon], lejos, paso)
    return m, sobre
# endregion


# region poros
def buscar_poros(h, lejos, paso):
    """Un poro es un lugar que cae de golpe, o que la cámara no alcanza a ver porque su borde lo tapa."""
    vecinos = promedio(h, 41)
    hueco = (~np.isfinite(h) | (h - vecinos < -0.25)) & lejos[:, None]
    hueco = ndi.binary_opening(hueco, np.ones((3, 3)))                       # fuera los puntos sueltos
    marcas, n = ndi.label(hueco)
    tam = [max((s.stop - s.start) * paso, (y.stop - y.start) * DY) for s, y in ndi.find_objects(marcas)]
    return float(max(tam, default=0.0))
# endregion
