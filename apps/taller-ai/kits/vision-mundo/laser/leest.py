"""Un lector de texto estructurado, para probar `plc/celda.st` en tu compu sin instalar un PLC. Lo trae el kit.

Entiende solo lo que usa esa celda: asignaciones, IF / ELSIF / ELSE, AND / OR / NOT / MOD, arreglos, y los bloques R_TRIG
(flanco) y TON (retardo). No es un compilador. Que pase aquí dice que la lógica está bien; que lo compile un PLC se
comprueba con el de Docker.
"""
import re
from types import SimpleNamespace

TOPE = 2**32


class Error(Exception):
    pass


class Vuelta(int):
    """Un UDINT: al restar da la vuelta en 2³², igual que el contador del encoder."""

    def __sub__(self, o):
        return Vuelta(int.__sub__(self, o) % TOPE)

    def __add__(self, o):
        return Vuelta(int.__add__(self, o) % TOPE)


class R_TRIG:
    def __init__(self):
        self.Q = self.antes = False

    def __call__(self, dt, CLK):
        self.Q, self.antes = bool(CLK) and not self.antes, bool(CLK)


class TON:
    def __init__(self):
        self.Q = self.IN = False
        self.lleva = 0.0

    def __call__(self, dt, IN, PT):
        self.lleva = self.lleva + dt if IN else 0.0          # el ciclo en que se prende ya cuenta, como en celda_sim.py
        self.IN, self.Q = bool(IN), bool(IN) and self.lleva >= PT - 1e-9


INICIO = {"BOOL": False, "UINT": 0, "UDINT": Vuelta(0)}


def _valor(x):
    x = x.strip()
    return {"TRUE": True, "FALSE": False}[x] if x in ("TRUE", "FALSE") else Vuelta(int(x))


class Programa:
    """`p = Programa(texto)`; se ponen las entradas con `p.v["Fotocelda"] = True` y se corre un ciclo con `p.ciclo(0.01)`."""

    def __init__(self, texto):
        if re.search(r"^Falta;", texto, re.M):
            raise NotImplementedError("celda.st todavía tiene un «Falta;» donde va lo tuyo")
        renglones = re.sub(r"\(\*.*?\*\)", lambda m: "\n" * m[0].count("\n"), texto, flags=re.S)       # sin comentarios, con sus renglones
        self.v = {}
        for bloque in re.finditer(r"\bVAR(?:_INPUT|_OUTPUT)?(?:\s+CONSTANT)?\b(.*?)\bEND_VAR", renglones, re.S):
            for nombres, tipo, valor in re.findall(r"([\w\s,]+?)\s*:\s*(ARRAY\[\d+\.\.\d+\] OF \w+|\w+)\s*(?::=\s*([^;]+))?;", bloque[1]):
                for n in (x.strip() for x in nombres.split(",")):
                    if m := re.match(r"ARRAY\[0\.\.(\d+)\] OF (\w+)", tipo):
                        self.v[n] = [INICIO[m[2]]] * (int(m[1]) + 1)
                    else:
                        self.v[n] = {"R_TRIG": R_TRIG, "TON": TON}[tipo]() if tipo in ("R_TRIG", "TON") else _valor(valor) if valor else INICIO[tipo]
        cuerpo = re.sub(r"\bVAR(?:_INPUT|_OUTPUT)?(?:\s+CONSTANT)?\b.*?\bEND_VAR", lambda m: "\n" * m[0].count("\n"), renglones, flags=re.S)
        cuerpo = re.sub(r"^\s*(PROGRAM|FUNCTION_BLOCK)\s+\w+|\bEND_(PROGRAM|FUNCTION_BLOCK)\b", "", cuerpo)
        self.codigo = compile(self._traduce(cuerpo), "celda.st", "exec")

    def _expr(self, e, r):
        e = re.sub(r"16#([0-9A-Fa-f]+)", lambda m: str(int(m[1], 16)), e)
        e = re.sub(r"T#(\d+)(MS|S)\b", lambda m: str(int(m[1]) / (1000 if m[2] == "MS" else 1)), e)
        e = e.replace("<>", " != ")
        e = re.sub(r"(?<![<>:!=])=(?!=)", "==", e)
        for a, b in (("AND", "and"), ("OR", "or"), ("NOT", "not"), ("MOD", "%"), ("TRUE", "True"), ("FALSE", "False")):
            e = re.sub(rf"\b{a}\b", b, e)
        for n in re.findall(r"(?<![.\w])[A-Za-z_]\w*", e):
            if n not in self.v and n not in ("and", "or", "not", "True", "False"):
                raise Error(f"celda.st, renglón {r}: no conozco «{n}». ¿Lo escribiste igual que en VAR?")
        py = re.sub(r"(?<![.\w])([A-Za-z_]\w*)", lambda m: m[1] if m[1] in ("and", "or", "not", "True", "False") else f"v['{m[1]}']", e).strip()
        try:
            compile(py, "celda.st", "eval")
        except SyntaxError:
            raise Error(f"celda.st, renglón {r}: no entiendo «{' '.join(e.split())[:60]}». ¿Falta un punto y coma o un paréntesis?") from None
        return py

    def _traduce(self, cuerpo):
        sale, nivel, i, abiertos = [], 0, 0, []
        pon = lambda x: sale.append("    " * nivel + x)
        while i < len(cuerpo):
            if cuerpo[i].isspace():
                i += 1
                continue
            r, resto = cuerpo.count("\n", 0, i) + 1, cuerpo[i:]
            if m := re.match(r"(IF|ELSIF)\b(.*?)\bTHEN\b", resto, re.S):
                if m[1] == "ELSIF":
                    if not abiertos:
                        raise Error(f"celda.st, renglón {r}: ELSIF sin su IF")
                    nivel -= 1
                else:
                    abiertos.append(r)
                pon(f"{'if' if m[1] == 'IF' else 'elif'} {self._expr(m[2], r)}:")
                nivel += 1
                pon("pass")
            elif m := re.match(r"ELSE\b", resto):
                nivel -= 1
                pon("else:")
                nivel += 1
                pon("pass")
            elif m := re.match(r"END_IF\s*;", resto):
                if not abiertos:
                    raise Error(f"celda.st, renglón {r}: sobra un END_IF")
                abiertos.pop()
                nivel -= 1
            elif m := re.match(r"(\w+(?:\[[^\]]+\])?)\s*:=([^;]*);", resto):
                pon(f"{self._expr(m[1], r)} = {self._expr(m[2], r)}")
            elif m := re.match(r"(\w+)\s*\(((?:[^;])*)\)\s*;", resto):
                args = [a.split(":=", 1) for a in re.split(r",\s*(?=\w+\s*:=)", m[2])]
                pon(f"{self._expr(m[1], r)}(dt, {', '.join(f'{a.strip()}={self._expr(b, r)}' for a, b in args)})")
            elif m := re.match(r";", resto):
                pass
            else:
                raise Error(f"celda.st, renglón {r}: no entiendo «{resto.splitlines()[0].strip()[:60]}». ¿Falta un punto y coma?")
            i += m.end()
        if abiertos:
            raise Error(f"celda.st: el IF del renglón {abiertos[-1]} no tiene su END_IF")
        return "\n".join(sale) or "pass"

    def ciclo(self, dt=0.01, **entradas):
        for k, x in entradas.items():
            self.v[k] = Vuelta(x % TOPE) if isinstance(self.v[k], Vuelta) else x
        exec(self.codigo, {"v": self.v, "dt": dt})
        return SimpleNamespace(**{k: x for k, x in self.v.items() if not isinstance(x, (list, R_TRIG, TON))})
