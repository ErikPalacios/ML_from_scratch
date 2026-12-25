"""Un lector de texto estructurado, para probar `plc/celda.st` en tu compu sin instalar un PLC. Lo trae el kit.

Entiende solo lo que usa esa celda: asignaciones, IF / ELSIF / ELSE, AND / OR / NOT / MOD, arreglos, y los bloques R_TRIG
(flanco) y TON (retardo). Da igual si escribes en mayúsculas o en minúsculas, como en el lenguaje de verdad. Sí avisa si
guardas un número en un BOOL o al revés, pero no revisa todos los tipos: no es un compilador. Que pase aquí dice que la
lógica está bien; que lo compile un PLC se comprueba con el de Docker.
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


def _region(texto, cual):
    """El mismo texto con todo en blanco menos las variables y esa región. Los renglones conservan su número."""
    lineas, fin_var = texto.split("\n"), max(i for i, x in enumerate(texto.split("\n")) if "END_VAR" in x)
    a = next((i for i, x in enumerate(lineas) if re.search(rf"\bregion {cual}\b", x)), None)
    b = next((i for i in range((a or 0) + 1, len(lineas)) if "endregion" in lineas[i]), None)
    if a is None or b is None:
        raise Error(f"celda.st: ya no encuentro «(* region {cual} *)» con su «(* endregion *)». Esos dos comentarios se quedan")
    return "\n".join(x if i <= fin_var or a < i < b else "" for i, x in enumerate(lineas))


def _guarda(x, tipo, nombre, r):
    if tipo == "BOOL" and not isinstance(x, bool):
        raise Error(f"celda.st, renglón {r}: {nombre} es BOOL: se le pone TRUE, FALSE o una comparación, no un número")
    if tipo != "BOOL" and isinstance(x, bool):
        raise Error(f"celda.st, renglón {r}: {nombre} es {tipo}, un número, y le estás poniendo TRUE, FALSE o una comparación")
    return x


def _cond(x, r):
    if not isinstance(x, bool):
        raise Error(f"celda.st, renglón {r}: entre IF y THEN va algo que sea verdadero o falso, y ahí quedó un número. Compáralo: Pide = 1")
    return x


PALABRAS = r"\b(IF|THEN|ELSIF|ELSE|END_IF|AND|OR|NOT|MOD|TRUE|FALSE)\b"


class Programa:
    """`p = Programa(texto)`; se ponen las entradas con `p.v["Fotocelda"] = True` y se corre un ciclo con `p.ciclo(0.01)`.
    Con `solo="latido"` corre nada más esa región, así se prueba una aunque la otra siga vacía."""

    def __init__(self, texto, solo=None):
        if solo:
            texto = _region(texto, solo)
        if re.search(r"^Falta;", texto, re.M):
            raise NotImplementedError("todavía está vacía: en celda.st sigue el «Falta;» donde va lo tuyo")
        renglones = re.sub(r"\(\*.*?\*\)", lambda m: "\n" * m[0].count("\n"), texto, flags=re.S)       # sin comentarios, con sus renglones
        renglones = re.sub(r"//[^\n]*", "", renglones)
        self.v, self.tipo = {}, {}
        for bloque in re.finditer(r"\bVAR(?:_INPUT|_OUTPUT)?(?:\s+CONSTANT)?\b(.*?)\bEND_VAR", renglones, re.S):
            for nombres, tipo, valor in re.findall(r"([\w\s,]+?)\s*:\s*(ARRAY\[\d+\.\.\d+\] OF \w+|\w+)\s*(?::=\s*([^;]+))?;", bloque[1]):
                for n in (x.strip() for x in nombres.split(",")):
                    self.tipo[n] = tipo.split()[-1]
                    if m := re.match(r"ARRAY\[0\.\.(\d+)\] OF (\w+)", tipo):
                        self.v[n] = [INICIO[m[2]]] * (int(m[1]) + 1)
                    else:
                        self.v[n] = {"R_TRIG": R_TRIG, "TON": TON}[tipo]() if tipo in ("R_TRIG", "TON") else _valor(valor) if valor else INICIO[tipo]
        cuerpo = re.sub(r"\bVAR(?:_INPUT|_OUTPUT)?(?:\s+CONSTANT)?\b.*?\bEND_VAR", lambda m: "\n" * m[0].count("\n"), renglones, flags=re.S)
        cuerpo = re.sub(r"^\s*(PROGRAM|FUNCTION_BLOCK)\s+\w+|\bEND_(PROGRAM|FUNCTION_BLOCK)\b", "", cuerpo)
        self.igual = {n.lower(): n for n in self.v}                              # Muerta, muerta y MUERTA son la misma
        cuerpo = re.sub(PALABRAS, lambda m: m[0].upper(), cuerpo, flags=re.I)
        self.codigo = compile(self._traduce(cuerpo), "celda.st", "exec")

    def _expr(self, e, r):
        e = re.sub(r"(?<![.\w#])[A-Za-z_]\w*", lambda m: self.igual.get(m[0].lower(), m[0]), e)
        e = re.sub(r"\.(q|in)\b", lambda m: m[0].upper(), e, flags=re.I)
        e = re.sub(r"16#([0-9A-Fa-f]+)", lambda m: str(int(m[1], 16)), e)
        e = re.sub(r"\bT(?:IME)?#(\d+(?:\.\d+)?)(MS|S)\b", lambda m: str(float(m[1]) / (1000 if m[2].upper() == "MS" else 1)), e, flags=re.I)
        if "%" in e:
            raise Error(f"celda.st, renglón {r}: aquí no existe %: el residuo se escribe MOD. Y para el contador no hace falta, porque la resta ya da la vuelta")
        if m := re.search(r"\bNOT\s+([\w.]+(?:\[[^\]]+\])?)\s*(<>|<=|>=|=|<|>)", e):
            raise Error(f"celda.st, renglón {r}: NOT va antes que la comparación: «NOT {m[1]} {m[2]} …» se lee como «(NOT {m[1]}) {m[2]} …». Usa <> o pon paréntesis: NOT ({m[1]} {m[2]} …)")
        if (m := re.search(r"\bNOT\s+(\w+)\b(?!\s*[\[.])", e)) and self.tipo.get(m[1]) in ("UINT", "UDINT"):
            raise Error(f"celda.st, renglón {r}: {m[1]} es {self.tipo[m[1]]}, un número, y NOT es para BOOL. Compáralo: {m[1]} = 0")
        if re.search(r"==|!=", e):
            raise Error(f"celda.st, renglón {r}: aquí se compara con un solo =, y «diferente» es <>")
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
                if ";" in m[2]:
                    raise Error(f"celda.st, renglón {r}: a este {m[1]} le falta su THEN al final de la condición. Aquí no se usan los dos puntos de Python")
                pon(f"{'if' if m[1] == 'IF' else 'elif'} cond({self._expr(m[2], r)}, {r}):")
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
                n = self.igual.get(m[1].split("[")[0].lower(), m[1])
                pon(f"{self._expr(m[1], r)} = guarda({self._expr(m[2], r)}, {self.tipo.get(n)!r}, {n!r}, {r})")
            elif m := re.match(r"(\w+)\s*\(((?:[^;])*)\)\s*;", resto):
                args = [a.split(":=", 1) for a in re.split(r",\s*(?=\w+\s*:=)", m[2])]
                pon(f"{self._expr(m[1], r)}(dt, {', '.join(f'{a.strip().upper()}={self._expr(b, r)}' for a, b in args)})")
            elif m := re.match(r";", resto):
                pass
            else:
                suyo = resto.splitlines()[0].strip()[:60]
                raise Error(f"celda.st, renglón {r}: no entiendo «{suyo}». " + (
                    "Se escribe ELSIF" if re.match(r"(ELSE ?IF|ELIF)\b", suyo, re.I) else
                    "Le falta su THEN al final de la condición. Aquí no se usan los dos puntos de Python" if re.match(r"(IF|ELSIF)\b", suyo) else
                    "Los comentarios van entre (* y *)" if suyo.startswith("#") else
                    "Aquí no existe +=: se escribe completo, x := x + 1;" if re.match(r"\w+\s*[+-]=", suyo) else
                    "Para guardar se usa :=. El = solo compara" if re.match(r"\w+(\[[^\]]+\])?\s*=", suyo) else "¿Falta un punto y coma?"))
            i += m.end()
        if abiertos:
            raise Error(f"celda.st: el IF del renglón {abiertos[-1]} no tiene su END_IF. Si escribiste ELSE IF, va junto: ELSIF")
        return "\n".join(sale) or "pass"

    def ciclo(self, dt=0.01, **entradas):
        for k, x in entradas.items():
            self.v[k] = Vuelta(x % TOPE) if isinstance(self.v[k], Vuelta) else x
        exec(self.codigo, {"v": self.v, "dt": dt, "guarda": _guarda, "cond": _cond})
        return SimpleNamespace(**{k: x for k, x in self.v.items() if not isinstance(x, (list, R_TRIG, TON))})
