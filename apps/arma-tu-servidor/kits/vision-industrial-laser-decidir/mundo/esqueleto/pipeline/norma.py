"""Los límites de ISO 5817:2023 para una unión a tope de más de 3 mm, y la decisión."""

import math

# region limites
FACTORES = {  # nivel: (sobremonta k·b, su tope), (socavado k·t, su tope), (poro k·s, su tope)
    "B": ((0.10, 5.0), (0.05, 0.5), (0.0, 0.0)),
    "C": ((0.15, 7.0), (0.10, 0.5), (0.2, 2.0)),
    "D": ((0.25, 10.0), (0.20, 1.0), (0.3, 3.0)),
}


def limites(nivel, espesor, ancho):
    """Los tres límites de ISO 5817 para esta pieza."""
    raise NotImplementedError("limites() todavía está vacía")
# endregion


# region decidir
def decidir(m, cfg, perdidos=0):
    """Regresa ("OK" | "NG" | "SIN MEDIDA", causas). Si el sistema duda de sí mismo, no aprueba nada."""
    raise NotImplementedError("decidir() todavía está vacía")
# endregion
