"""¿Qué rodillo deja la marca? Lo que se repite en la lámina con la distancia de una circunferencia delata al rodillo."""
import numpy as np


def filas(eventos, tolerancia_x=8.0, minimo=4):
    """Las marcas de un rodillo caen siempre a la misma distancia de la orilla de la LÁMINA (no de la foto: la lámina camina)."""
    ev, grupos = sorted(eventos, key=lambda e: e["x"]), []
    for e in ev:
        if grupos and e["x"] - np.mean([g["x"] for g in grupos[-1]]) < tolerancia_x:
            grupos[-1].append(e)
        else:
            grupos.append([e])
    return [g for g in grupos if len(g) >= minimo]


# region periodo
def periodo(ys, circunferencia, holgura=0.01, pasos=401):
    """Enrolla los metros sobre un cilindro de circunferencia P: si las marcas son de ese rodillo, caen todas en el mismo punto.
    Devuelve (nota 0–1, periodo medido). La nota junta dos cosas: qué tan encimadas caen y cuántas de las esperadas aparecieron."""
    ys = np.sort(np.asarray(ys, float))
    P = circunferencia * np.linspace(1 - holgura, 1 + holgura, pasos)
    encimadas = np.abs(np.exp(2j * np.pi * ys[:, None] / P).mean(0))          # 1 = todas en el mismo ángulo
    vueltas = np.round((ys[-1] - ys[0]) / P) + 1                              # cuántas marcas tendría que haber
    aparecen = np.minimum(1, len(ys) / vueltas)                               # un rodillo de la mitad «encima» igual, pero le faltan marcas
    i = int((encimadas * aparecen).argmax())
    return float(encimadas[i] * aparecen[i]), float(P[i])


def nota_minima(marcas):
    """Con pocas marcas, cuatro defectos sueltos se alinean por casualidad: se pide que caigan casi exactas. Con muchas se perdona más."""
    return 0.995 if marcas < 5 else 0.98 if marcas < 7 else 0.9 if marcas < 10 else 0.8


def culpable(eventos, rodillos):
    """rodillos: {nombre: diámetro medido en mm}. Devuelve una lista con cada marca repetida y su rodillo (o None)."""
    salida = []
    for g in filas(eventos):
        ys = [e["y"] for e in g]
        notas = sorted(((*periodo(ys, np.pi * d), n, d) for n, d in rodillos.items()), reverse=True)
        nota, p, nombre, d = notas[0]
        separacion, seguro = float(np.median(np.diff(sorted(ys)))), nota >= nota_minima(len(g))
        salida.append(dict(x=float(np.mean([e["x"] for e in g])), marcas=len(g), separacion=separacion, notas=notas,
                           rodillo=nombre if seguro else None, periodo=p if seguro else separacion))
    return salida
# endregion
