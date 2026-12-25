"""Los límites de ISO 5817:2023 para una unión a tope de más de 3 mm, y la decisión."""

import math

# region limites
FACTORES = {  # nivel: (sobremonta k·b, su tope), (socavado k·t, su tope), (poro k·s, su tope)
    "B": ((0.10, 5.0), (0.05, 0.5), (0.0, 0.0)),
    "C": ((0.15, 7.0), (0.10, 0.5), (0.2, 2.0)),
    "D": ((0.25, 10.0), (0.20, 1.0), (0.3, 3.0)),
}


def limites(nivel, espesor, ancho):
    (kb, tb), (kt, tt), (kp, tp) = FACTORES[nivel]
    return {"alto": min(1 + kb * ancho, tb), "socavado": min(kt * espesor, tt), "poro": min(kp * espesor, tp)}
# endregion


# region decidir
def decidir(m, cfg, perdidos=0):
    """Regresa ("OK" | "NG" | "SIN MEDIDA", causas). Si el sistema duda de sí mismo, no aprueba nada."""
    q, p = cfg["calidad"], cfg["pieza"]
    if abs(m.largo - p["largo"]) > p["tolerancia_largo"]:
        return "SIN MEDIDA", [f"la pieza mide {m.largo:.1f} mm de largo y debe medir {p['largo']:.0f}"]
    if m.invalidos > q["invalidos_max"]:
        return "SIN MEDIDA", [f"{m.invalidos:.0%} de los puntos se perdieron"]
    if m.invalidos_pie > q["pie_max"]:
        return "SIN MEDIDA", [f"la orilla del cordón no se ve: falta {m.invalidos_pie:.0%} en un tramo"]
    if not all(math.isfinite(v) for v in vars(m).values()):
        return "SIN MEDIDA", ["una de las medidas no es un número"]       # nan > límite es falso: sin esto, pasaría
    if perdidos:
        return "SIN MEDIDA", [f"la cámara perdió {perdidos} disparos"]
    lim, u = limites(q["nivel"], p["espesor"], m.ancho), q["incertidumbre"]
    causas = [f"{k} {getattr(m, k):.2f} > {max(v - u, 0):.2f} (límite {v:.2f} menos la guarda)" for k, v in lim.items() if getattr(m, k) > max(v - u, 0)]
    if m.sin_soldar > 0.5:
        causas.append(f"faltan {m.sin_soldar:.1f} mm de soldadura")
    return ("NG", causas) if causas else ("OK", [])
# endregion
