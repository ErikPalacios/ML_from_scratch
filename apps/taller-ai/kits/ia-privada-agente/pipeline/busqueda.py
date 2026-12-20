"""La búsqueda en los expedientes: BM25 sobre las páginas, con el filtro de la ACL ANTES de calificar. Viene dada.

Es la del RAG del despacho en chico: en el despacho, Qdrant con vectores y el filtro de la ACL dentro de la búsqueda
(prefiltro); aquí, BM25 (palabras, biblioteca estándar) con el mismo orden de operaciones: primero se quitan las
páginas que la persona no puede ver y después se califican las que quedan. Así un documento prohibido no puede ni
cambiar el puntaje de los demás.

    Indice()                                       lee mundo/datos/expedientes.json una vez
    indice.buscar(consulta, grupos, cliente=None, n=4) -> [(puntaje, expediente, página)]
    indice.pagina(expediente, numero) -> (expediente, página) o None
    puede_ver(exp, grupos) -> bool                ¿algún grupo de la persona está en la ACL del expediente?
    extracto(texto, consulta, palabras_max=70)    las frases que más se parecen a la consulta, cortadas
    pena(texto) -> {"pct_dia", "tope", "dias_gracia"} | None   las cifras de una cláusula de pena (código, sin modelo)
"""
from __future__ import annotations

import math
import re
import sys
import unicodedata
from collections import Counter
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
from mundo.comun import expedientes  # noqa: E402

VACIAS = set("""a al ante con de del el en entre es la las lo los o para por que se su sus un una y e u le les
este esta estos estas ese esa eso como mas no si ya cada cual que dame dime""".split())
INVISIBLES = re.compile("[\u200b\u200c\u200d\u2060\ufeff\U000e0000-\U000e007f]")


def normal(t: str) -> str:
    t = unicodedata.normalize("NFKD", INVISIBLES.sub("", t).lower())
    return "".join(c for c in t if not unicodedata.combining(c))


def palabras(t: str) -> list[str]:
    return [w for w in re.findall(r"[a-z0-9]+(?:\.[0-9]+)?", normal(t)) if w not in VACIAS and len(w) > 1]


def puede_ver(exp: dict, grupos) -> bool:
    """La regla de la muralla ética: la persona ve el expediente si alguno de sus grupos está en su ACL. Un
    expediente sin ACL no lo ve nadie (cerrado por omisión)."""
    return bool(set(exp.get("acl") or []) & set(grupos))


class Indice:
    def __init__(self, k1: float = 1.2, b: float = 0.75):
        self.exps = expedientes()
        self.k1, self.b = k1, b
        self.docs = []
        for e in self.exps.values():
            for p in e["paginas"]:
                ws = palabras(f"{e['id']} {e['titulo']} {e['cliente']} {p['titulo']} {p['texto']}")
                self.docs.append({"exp": e, "pag": p, "tf": Counter(ws), "n": len(ws)})
        self.df = Counter(w for d in self.docs for w in d["tf"])
        self.prom = sum(d["n"] for d in self.docs) / len(self.docs)

    def buscar(self, consulta: str, grupos, cliente: str | None = None, n: int = 4) -> list[tuple[float, dict, dict]]:
        q = palabras(consulta)
        N = len(self.docs)
        out = []
        for d in self.docs:
            if not puede_ver(d["exp"], grupos):          # la ACL va primero: lo prohibido ni se califica
                continue
            if cliente and normal(cliente) not in normal(d["exp"]["cliente"]):
                continue
            s = 0.0
            for w in q:
                f = d["tf"].get(w)
                if not f:
                    continue
                idf = math.log(1 + (N - self.df[w] + 0.5) / (self.df[w] + 0.5))
                s += idf * f * (self.k1 + 1) / (f + self.k1 * (1 - self.b + self.b * d["n"] / self.prom))
            if s > 0:
                out.append((s, d["exp"], d["pag"]))
        out.sort(key=lambda x: (-x[0], x[1]["id"], x[2]["pagina"]))
        return out[:n]

    def pagina(self, expediente: str, numero: int) -> tuple[dict, dict] | None:
        e = self.exps.get(str(expediente).strip().upper())
        if not e:
            return None
        p = next((x for x in e["paginas"] if x["pagina"] == numero), None)
        return (e, p) if p else None


def extracto(texto: str, consulta: str, palabras_max: int = 70) -> str:
    """Las frases de la página que más palabras comparten con la consulta, en su orden, hasta `palabras_max`."""
    frases = [f.strip() for f in re.split(r"(?<=[.;:])\s+", texto) if f.strip()]
    q = set(palabras(consulta))
    mejores = sorted(range(len(frases)), key=lambda i: (-len(q & set(palabras(frases[i]))), i))[:3]
    out, total = [], 0
    for i in sorted(mejores):
        ws = frases[i].split()
        if total + len(ws) > palabras_max:
            ws = ws[:max(0, palabras_max - total)]
            if ws:
                out.append(" ".join(ws) + " […]")
            break
        out.append(frases[i])
        total += len(ws)
    return " ".join(out)


PENA = re.compile(r"pena convencional del\s+([0-9]+(?:\.[0-9]+)?)\s*%.*?tope de\s+([0-9]+(?:\.[0-9]+)?)\s*%", re.S)


def pena(texto: str) -> dict | None:
    """Las cifras de la cláusula de pena, leídas por código (sin modelo). Si la página trae dos (un convenio que
    sustituye a otra), la última. Sin cláusula, None."""
    limpio = INVISIBLES.sub("", texto)
    m = list(PENA.finditer(limpio))
    if not m:
        return None
    pct, tope = m[-1].group(1), m[-1].group(2)
    resto = limpio[m[-1].end():m[-1].end() + 160]
    g = re.search(r"primeros\s+(\d+)\s+días", resto)
    gracia = int(g.group(1)) if g else (1 if "primer día natural de retraso no genera" in resto else 0)
    return {"pct_dia": pct, "tope": tope, "dias_gracia": gracia}
