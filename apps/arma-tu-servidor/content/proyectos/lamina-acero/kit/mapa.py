"""Del bloque al rollo: junta los eventos, les pone metro y distancia a la orilla, y los escribe donde los demás los leen."""
import csv
import json


# region tipo
def tipo(m):
    """Un nombre provisional por cómo se ve en los dos campos. Decide una persona hasta tener ejemplos para entrenar un clasificador."""
    if m["sube"] > 3.2 and m["baja"] < 0.45:
        return "raya"                                        # brilla en campo oscuro y casi no se ve en el claro
    if m["baja"] > 0.6:
        return "picadura"                                    # un hoyo: se traga la luz
    return "cascarilla" if m["baja"] > 0.38 else "marca tenue"
# endregion


def gravedad(e, reglas):
    """1 leve, 2 media, 3 grave. La tabla vive en config.yaml y la firma calidad."""
    return 3 if e["hasta"] - e["desde"] > reglas["largo_grave_mm"] else reglas["tipos"][e["tipo"]]


class Mapa:
    def __init__(self, paso_mm, pixel_mm, origen=0):
        """origen: el pulso en que empezó este rollo."""
        self.paso, self.pixel, self.origen, self.visto, self.eventos, self.ciegos = paso_mm, pixel_mm, origen, 0.0, [], []

    # region agregar
    def agregar(self, manchas, primer_pulso, hueco=6.0):
        """La fila de la mancha y el pulso del encoder dan el milímetro del rollo. Nadie usa el reloj para esto."""
        inicio = (primer_pulso - self.origen) * self.paso
        for m in manchas:
            y, x, alto, ancho = inicio + 2 * m["fila"] * self.paso, m["col"] * self.pixel, m["alto"] * self.pixel, m["ancho"] * self.pixel
            y0, x0 = inicio + 2 * m["fila0"] * self.paso, m["col0"] * self.pixel
            e = dict(y=y, x=x, tipo=tipo(m), puntos=m["puntos"], desde=y0, hasta=y0 + alto, x0=x0, x1=x0 + ancho, baja=m["baja"], sube=m["sube"], avisado=False)
            # un defecto largo llega en pedazos, uno por bloque: si los pedazos se tocan, es el mismo
            otro = next((o for o in self.eventos[-32:] if e["desde"] - o["hasta"] < hueco and o["desde"] - e["hasta"] < hueco
                         and e["x0"] - o["x1"] < hueco and o["x0"] - e["x1"] < hueco), None)
            if otro is None:
                self.eventos.append(e); continue
            junto = dict(desde=min(e["desde"], otro["desde"]), hasta=max(e["hasta"], otro["hasta"]), x0=min(e["x0"], otro["x0"]), x1=max(e["x1"], otro["x1"]), avisado=otro["avisado"])
            otro.update(e if e["puntos"] > otro["puntos"] else {}, **junto)          # manda el pedazo más claro
    # endregion

    # region avisar
    def por_avisar(self, largo_max=1000.0):
        """Los eventos que ya terminaron, una sola vez cada uno. Una raya de kilómetros no espera: se avisa al pasar un metro."""
        for e in self.eventos:
            if not e["avisado"] and (self.visto - e["hasta"] > 10 or e["hasta"] - e["desde"] > largo_max):
                e["avisado"] = True
                yield e
    # endregion

    def ciego(self, desde_pulso, hasta_pulso, causa):
        d, h = ((p - self.origen) * self.paso / 1000 for p in (desde_pulso, hasta_pulso))
        if self.ciegos and self.ciegos[-1]["causa"] == causa and abs(self.ciegos[-1]["hasta"] - d) < 1e-6:
            self.ciegos[-1]["hasta"] = h                                               # sigue el mismo tramo
        else:
            self.ciegos.append(dict(desde=d, hasta=h, causa=causa))

    def bloque(self, b):
        """Lo que entrega el ciclo de inspecciona.py por cada bloque."""
        for tramo in b["ciegos"]:
            self.ciego(*tramo)
        self.agregar(b["manchas"], b["desde"]); self.visto = (b["hasta"] - self.origen) * self.paso

    @property
    def metros_ciegos(self):
        return sum(c["hasta"] - c["desde"] for c in self.ciegos)

    def csv(self, ruta):
        with open(ruta, "w", newline="") as f:
            w = csv.writer(f)
            w.writerow(["metro", "orilla_mm", "tipo", "puntos", "largo_mm", "ancho_mm"])
            for e in sorted(self.eventos, key=lambda e: e["y"]):
                w.writerow([f"{e['y'] / 1000:.3f}", f"{e['x']:.1f}", e["tipo"], f"{e['puntos']:.1f}", f"{e['hasta'] - e['desde']:.1f}", f"{e['x1'] - e['x0']:.1f}"])

    def json(self, ruta, **cabecera):
        with open(ruta, "w") as f:
            json.dump(dict(cabecera, eventos=self.eventos, sin_inspeccion=self.ciegos), f, ensure_ascii=False, indent=1)

    def dibujo(self, metros, ancho_mm, renglones=5):
        """El mapa en texto: a lo largo, los metros; a lo ancho, la distancia a la orilla."""
        tabla = [["·"] * 72 for _ in range(renglones)]
        for e in self.eventos:
            fila, col = min(int(e["x"] / ancho_mm * renglones), renglones - 1), min(int(e["y"] / 1000 / metros * 72), 71)
            tabla[fila][col] = {"raya": "/", "picadura": "o", "cascarilla": "#"}.get(e["tipo"], "=")
        return "\n".join("  " + "".join(r) for r in tabla) + "\n  0 m" + f"{metros:g} m".rjust(68)
