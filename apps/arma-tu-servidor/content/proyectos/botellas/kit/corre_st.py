# /// script
# requires-python = ">=3.12"
# dependencies = ["numpy>=2", "opencv-python-headless>=4.10"]
# ///
"""Corre plc/rechazo.st, el mismo archivo que se carga en el PLC, contra la banda simulada. `uv run corre_st.py`.

Traduce a Python el pedazo de texto estructurado que usa el bloque (IF, FOR, arreglos, INT, DINT, REAL). No es un PLC:
no simula el tiempo de ciclo ni el sistema operativo. Sirve para probar la lógica antes de tocar una máquina.
"""
import re
from pathlib import Path

from banda import PERFILES, correr

ST = (Path(__file__).parent / "plc" / "rechazo.st").read_text()


class Dint(int):
    """32 bits con signo, que dan la vuelta como en el PLC."""
    def __new__(cls, x): return int.__new__(cls, (int(x) + 2**31) % 2**32 - 2**31)
    def __add__(self, o): return Dint(int(self) + int(o))
    def __sub__(self, o): return Dint(int(self) - int(o))
    __radd__ = __add__


def div(a, b):
    return int(a / b) if isinstance(a, int) and isinstance(b, int) else a / b      # INT / INT corta la fracción


def traducir(st):
    st = re.sub(r"\(\*.*?\*\)|//[^\n]*", "", st, flags=re.S)
    decl = " ".join(re.findall(r"VAR(?:_\w+| CONSTANT)?\b(.*?)END_VAR", st, flags=re.S))
    cuerpo = st[st.rindex("END_VAR") + 7:st.index("END_FUNCTION_BLOCK")]
    v, tipos = {}, {}
    for nombres, arr, tipo, ini in re.findall(r"([\w, \n]+):\s*(ARRAY\[0\.\.31\] OF )?(\w+)(?:\s*:=\s*([-\w.]+))?;", decl):
        cero = {"BOOL": False, "REAL": 0.0, "INT": 0, "DINT": Dint(0)}[tipo]
        for n in re.findall(r"\w+", nombres):
            v[n] = [cero] * 32 if arr else (type(cero)(float(ini)) if ini else cero)
            tipos[n] = tipo
    py, nivel = [], 0
    for linea in (x.strip() for x in cuerpo.splitlines()):
        if not linea:
            continue
        if re.match(r"END_(IF|FOR);", linea):
            nivel -= 1
            continue
        x = re.sub(r"(?<![:<>])=", "==", linea).replace(":=", "=").replace("<>", "!=").rstrip(";")
        for a, b in (("AND", "and"), ("OR", "or"), ("NOT", "not"), ("MOD", "%"), ("TRUE", "True"), ("FALSE", "False")):
            x = re.sub(rf"\b{a}\b", b, x)
        x = re.sub(r"(\w*\([^()]*\)|\w+(?:\[\w+\])?) / (\w+)", r"div(\1, \2)", x.replace("DINT_TO_REAL", "float").replace("REAL_TO_DINT", "Dint"))
        if m := re.match(r"FOR (\w+) = (\d+) TO (\d+) DO", x):
            x = f"for {m[1]} in range({m[2]}, {m[3]} + 1):"
        x = re.sub(r"^ELSIF (.*) THEN$", r"elif \1:", re.sub(r"^IF (.*) THEN$", r"if \1:", x)).replace("ELSE", "else:")
        py.append("    " * (nivel - (x.startswith(("elif", "else")))) + x)
        nivel += x.startswith(("if ", "for "))
    return compile("\n".join(py), "rechazo.st", "exec"), v, tipos


class PorPLC:
    """Con la misma forma que registro.PorEncoder: la banda no sabe quién está del otro lado."""

    def __init__(self, cuenta0=0, muda_desde=None, rompe=None, desde=3000, boton_trabado=False):
        """rompe: "fotocelda" (se soltó su cable al PLC), "encoder" (dejó de contar), "invertido" (A y B cruzadas) o "reinicio"."""
        self.cuenta0, self.muda_desde, self.alarma = cuenta0, muda_desde, 0
        self.rompe, self.desde, self.boton, self.quieta, self.buzon = rompe, desde, boton_trabado, None, [-1] * 32
        self.encender()

    def encender(self):
        self.codigo, self.v, self.tipos = traducir(ST)
        self.v["Buzon"] = self.buzon

    @property
    def id(self): return self.v["IdActual"]                    # lo que la visión le pregunta al PLC

    def ciclo(self, cuenta, sensor, salida, t):
        if self.rompe and t >= self.desde:
            self.quieta = cuenta if self.quieta is None else self.quieta
            if self.rompe == "reinicio":
                self.rompe = None
                self.encender()
            sensor = sensor and self.rompe != "fotocelda"
            cuenta = {"encoder": self.quieta, "invertido": 2 * self.quieta - cuenta}.get(self.rompe, cuenta)
        v = self.v
        v |= dict(Cuenta=Dint(cuenta + self.cuenta0), Sensor=sensor, SensorSalida=salida, Reconocer=self.boton)
        if self.muda_desde is None or t < self.muda_desde:
            v["Latido"] = int(t / 100) % 1000
        exec(self.codigo, {"Dint": Dint, "div": div, "float": float, "ABS": abs}, v)
        assert all(-32768 <= v[n] <= 32767 for n, x in self.tipos.items() if x == "INT" and not isinstance(v[n], list)), "un INT se desbordó"
        self.alarma = v["Alarma"]
        return v["Valvula"]


if __name__ == "__main__":
    print("20 s de línea con plc/rechazo.st   botellas  malas   malas que pasan   buenas tiradas   alarma")
    casos = {**{n: (p, {}, {}) for n, p in PERFILES.items()},
             "la cuenta da la vuelta": (PERFILES["paro y arranque"], dict(cuenta0=2**31 - 200_000), {}),
             "5 de 100 sin dictamen": (PERFILES["velocidad fija"], {}, dict(sin_dictamen=0.05)),
             "la visión enmudece": (PERFILES["velocidad fija"], dict(muda_desde=8000), {}),
             "resbalan 5 %": (PERFILES["velocidad fija"], {}, dict(resbala=0.05)),
             "fotocelda desconectada a los 3 s": (PERFILES["velocidad fija"], dict(rompe="fotocelda"), {}),
             "encoder desconectado a los 3 s": (PERFILES["velocidad fija"], dict(rompe="encoder"), {}),
             "encoder conectado al revés": (PERFILES["velocidad fija"], dict(rompe="invertido", desde=0), {}),
             "el PLC se reinicia a los 3 s": (PERFILES["velocidad fija"], dict(rompe="reinicio"), {}),
             "sin aire y el botón trabado": (PERFILES["velocidad fija"], dict(boton_trabado=True), dict(aire=False))}
    for nombre, (perfil, plc, banda) in casos.items():
        r = correr(PorPLC(**plc), perfil, **banda)
        fin = f"{r['alarma']}, paró en {r['paro_s']:.1f} s" if r["alarma"] else "ninguna"
        print(f"{nombre:32s} {r['botellas']:10d} {r['malas']:6d} {r['malas_que_pasan']:17d} {r['buenas_tiradas']:16d}   {fin}")
