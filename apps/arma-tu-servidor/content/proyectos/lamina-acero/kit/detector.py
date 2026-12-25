"""Un detector que solo ha visto lámina buena. Guarda un banco de «así se ve lo normal» y mide qué tan lejos cae cada celda.
Es la idea de PatchCore (Roth y otros, 2022) con rasgos sencillos de calcular en vez de una red: corre en CPU, con numpy."""
import numpy as np


# region rasgos
def rasgos(par, celda=16):
    """par: (2, alto, ancho), campo claro y campo oscuro ya parejos → (filas, columnas, 24) números por celda."""
    _, alto, ancho = par.shape
    f, c = alto // celda, ancho // celda
    par = par[:, :f * celda, :c * celda]
    dy, dx = np.abs(np.diff(par, axis=1, append=par[:, -1:])), np.abs(np.diff(par, axis=2, append=par[:, :, -1:]))
    en_celdas = lambda z: z.reshape(2, f, celda, c, celda)
    p = en_celdas(par)
    media = p.mean((2, 4))
    lista = [media, p.std((2, 4)), p.max((2, 4)), p.min((2, 4)), en_celdas(dy).mean((2, 4)), en_celdas(dx).mean((2, 4))]
    propios = np.concatenate(lista).transpose(1, 2, 0)                       # 6 medidas × 2 campos
    # cada celda también mira a sus 8 vecinas: un defecto tenue se nota más junto con lo que lo rodea
    borde = np.pad(propios, ((1, 1), (1, 1), (0, 0)), "edge")
    vecinas = sum(borde[i:i + f, j:j + c] for i in range(3) for j in range(3)) / 9
    return np.concatenate([propios, vecinas], 2).astype(np.float32)
# endregion


# region banco
class Banco:
    def __init__(self, buenos, tamano=400, semilla=3):
        """buenos: (n, 24) rasgos de celdas de lámina buena."""
        self.media, self.escala = buenos.mean(0), buenos.std(0) + 1e-6
        z = (buenos - self.media) / self.escala
        azar = np.random.default_rng(semilla)
        z = z[azar.permutation(len(z))[:20000]]
        # coreset voraz: toma siempre el vector más lejano a los que ya tienes, para cubrir todo lo normal con pocos
        elegidos, lejos = [0], ((z - z[0]) ** 2).sum(1)
        for _ in range(tamano - 1):
            i = int(lejos.argmax())
            elegidos.append(i)
            lejos = np.minimum(lejos, ((z - z[i]) ** 2).sum(1))
        self.banco, self.umbral = z[elegidos], np.inf
        self.norma = (self.banco ** 2).sum(1)

    def distancia(self, r):
        """Qué tan lejos queda cada celda de lo más parecido que hay en el banco."""
        z = (r.reshape(-1, r.shape[-1]) - self.media) / self.escala
        d2 = (z ** 2).sum(1)[:, None] + self.norma - 2 * z @ self.banco.T
        return np.sqrt(np.maximum(d2.min(1), 0)).reshape(r.shape[:-1])

    def calibrar(self, otros_buenos, margen):
        """El umbral sale de lámina buena que NO entró al banco: la peor celda buena, por un margen."""
        self.umbral = float(self.distancia(otros_buenos).max() * margen)
        return self.umbral
# endregion


# region manchas
def manchas(par, dist, umbral, celda=16):
    """Junta las celdas vecinas que pasaron el umbral y describe cada mancha: dónde está, qué mide y qué parece."""
    pend, salida = {tuple(p) for p in np.argwhere(dist > umbral)}, []
    while pend:
        cola, grupo = [pend.pop()], []
        while cola:
            f, c = cola.pop(); grupo.append((f, c))
            for v in [(f + i, c + j) for i in (-1, 0, 1) for j in (-1, 0, 1)]:
                if v in pend:
                    pend.remove(v); cola.append(v)
        g = np.array(grupo); (f0, c0), (f1, c1) = g.min(0), g.max(0) + 1
        claro, oscuro = par[:, f0 * celda:f1 * celda, c0 * celda:c1 * celda]
        baja, sube = 1 - np.percentile(claro, 0.5) / np.median(claro), np.percentile(oscuro, 99.5) / np.median(oscuro)
        peso = np.maximum(np.median(claro) - claro, 0) ** 2 + np.maximum(oscuro - np.median(oscuro), 0) ** 2
        yy, xx = np.indices(claro.shape); total = peso.sum() + 1e-9
        salida.append(dict(fila0=f0 * celda, col0=c0 * celda, fila=f0 * celda + float((yy * peso).sum() / total), col=c0 * celda + float((xx * peso).sum() / total),
                           celdas=len(g), alto=(f1 - f0) * celda, ancho=(c1 - c0) * celda, puntos=float(dist[g[:, 0], g[:, 1]].max() / umbral), baja=float(baja), sube=float(sube)))
    return salida
# endregion
