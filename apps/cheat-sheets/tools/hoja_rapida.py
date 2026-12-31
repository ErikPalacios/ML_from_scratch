"""Motor de las hojas rápidas: corre el código de cada tarjeta, guarda lo que salió y arma la página.

Cada hoja es `sheets/<id>/fuentes/generar.py`: declara sus tarjetas como datos y llama a `Hoja(...).main()`.
La forma de una tarjeta y las reglas están en `sheets/GUIA.md`. Lo que se ve como salida es
siempre lo que imprimió el comando: nada se escribe a mano.

    uv run generar.py               corre solo lo nuevo o lo que cambió, y escribe la página
    uv run generar.py --todo        vuelve a correr todo
    uv run generar.py --solo git-3,ramas     vuelve a correr esas tarjetas o pestañas
    uv run generar.py --render      no corre nada: arma la página con las salidas guardadas
    uv run generar.py --mostrar     además imprime cada código con su salida, para revisarlas
"""

from __future__ import annotations

import hashlib
import html
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import textwrap
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

PLANTILLA = Path(__file__).resolve().parent / "plantilla-hoja-rapida.html"
PATH_LIMPIO = "/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin"
LENGUAJES = ("cmd", "py", "yaml", "dockerfile", "promql", "proto", "json", "toml", "http", "texto")
NOMBRES = {"py": "Python", "yaml": "YAML", "dockerfile": "Dockerfile", "promql": "PromQL", "proto": "pbtxt",
           "json": "JSON", "toml": "TOML", "http": "HTTP", "texto": "texto"}
CAMPOS = {"titulo", "fn", "params", "ojo", "archivo", "correr", "antes", "despues", "sin_correr", "lineas", "marca_salida",
          "bien", "bien_correr", "bien_antes", "bien_sin_correr", *LENGUAJES}

# ------------------------------------------------------------------------------------------------ colores del código

PALABRAS = {
    "py": r"\b(?:False|None|True|and|as|assert|async|await|break|class|continue|def|del|elif|else|except|finally|for|from|global|if|import|in|is|lambda|nonlocal|not|or|pass|raise|return|try|while|with|yield|match|case)\b",
    "dockerfile": r"(?m:^(?:FROM|RUN|CMD|ENTRYPOINT|COPY|ADD|WORKDIR|ENV|ARG|EXPOSE|USER|LABEL|VOLUME|HEALTHCHECK|SHELL|STOPSIGNAL)\b)|\bAS\b",
    "promql": r"\b(?:sum|avg|min|max|count|topk|bottomk|by|without|on|ignoring|group_left|group_right|offset|and|or|unless|rate|irate|increase|histogram_quantile|absent|absent_over_time|avg_over_time|max_over_time|min_over_time|predict_linear|clamp_min|changes|resets|label_replace|vector|time)\b",
    "json": r"\b(?:true|false|null)\b", "yaml": r"\b(?:true|false|null)\b", "toml": r"\b(?:true|false)\b",
}
TOKENS_SH = re.compile(
    r"(?P<com>(?:(?<=\s)|^)#[^\n]*)|(?P<txt>'[^']*'|\"(?:\\.|[^\"\\])*\")|(?P<op>\|\||&&|2>&1|2>|>>|[|;>])"
    r"|(?P<pal>[^\s'\"|;>&]+)|(?P<esp>\s+|.)", re.M)


def _span(clase: str | None, texto: str) -> str:
    return f'<span class="{clase}">{html.escape(texto)}</span>' if clase else html.escape(texto)


def _pintar(codigo: str, tramos: list[tuple[int, int, str]], piezas: list[str]) -> str:
    """Cada letra lleva su clase; encima, en amarillo, lo que enseña la tarjeta (también si junta varias palabras)."""
    clases: list[str | None] = [None] * len(codigo)
    for desde, hasta, clase in tramos:
        clases[desde:hasta] = [clase] * (hasta - desde)
    for pieza in piezas:
        # los bordes solo cuentan junto a letras: «on» no pinta «runs-on», ni «--force» a «--force-with-lease»
        antes = r"(?<![\w-])" if re.match(r"[\w-]", pieza) else ""
        despues = r"(?![\w-])" if re.search(r"[\w-]$", pieza) else ""
        for m in re.finditer(antes + re.escape(pieza) + despues, codigo):
            if clases[m.start()] != "com":
                clases[m.start():m.end()] = ["fn"] * (m.end() - m.start())
    partes, i = [], 0
    while i < len(codigo):
        j = i
        while j < len(codigo) and clases[j] == clases[i]:
            j += 1
        partes.append(_span(clases[i], codigo[i:j]))
        i = j
    return "".join(partes)


def colorear(codigo: str, lenguaje: str, piezas: list[str]) -> str:
    if lenguaje == "texto":
        return _pintar(codigo, [], piezas)
    if lenguaje == "cmd":
        tramos = []
        for m in TOKENS_SH.finditer(codigo):
            tipo = m.lastgroup
            clase = tipo if tipo in ("com", "txt", "op") else "flag" if tipo == "pal" and m.group().startswith("-") else None
            if clase:
                tramos.append((m.start(), m.end(), clase))
        return _pintar(codigo, tramos, piezas)
    comentario = r"//[^\n]*" if lenguaje == "json" else r"(?:(?<=\s)|^)#[^\n]*"
    patron = re.compile(
        rf"(?P<com>{comentario})|(?P<txt>\"\"\"[\s\S]*?\"\"\"|\"(?:\\.|[^\"\\\n])*\"|'(?:\\.|[^'\\\n])*')"
        rf"|(?P<llave>{r'(?m:^[ \t-]*[\w./-]+(?=:(?:\s|$)))' if lenguaje in ('yaml', 'http') else r'(?!)'})"
        rf"|(?P<kw>{PALABRAS.get(lenguaje, r'(?!)')})|(?P<num>(?<![\w.])\d[\d_.]*(?:e[+-]?\d+)?\b)", re.M)
    clases = {"com": "com", "txt": "txt", "llave": "flag", "kw": "kw", "num": "num"}
    return _pintar(codigo, [(m.start(), m.end(), clases[m.lastgroup]) for m in patron.finditer(codigo)], piezas)


# ------------------------------------------------------------------------------------------------ correr


@dataclass
class Tarea:
    """Un código que hay que correr. `orden` es lo que de verdad se ejecuta con bash."""
    id: str
    orden: str
    antes: str = ""      # preparación que no se ve en la hoja (deja el mundo en el estado que dice la tarjeta)
    despues: str = ""    # limpieza (borrar un contenedor, soltar un puerto)

    @property
    def firma(self) -> str:
        return hashlib.sha256("\0".join([self.orden, self.antes, self.despues]).encode()).hexdigest()[:16]


PY_ULTIMA = r'''
import ast, sys
codigo = open(sys.argv[1], encoding="utf-8").read()
arbol = ast.parse(codigo)
ultima = None
if arbol.body and isinstance(arbol.body[-1], ast.Expr):
    ultima = ast.Expression(arbol.body.pop().value)
espacio = {"__name__": "__main__"}
sys.path.insert(0, ".")
try:
    exec(compile(arbol, "<tarjeta>", "exec"), espacio)
    if ultima is not None:
        valor = eval(compile(ultima, "<tarjeta>", "eval"), espacio)
        if valor is not None:
            print(repr(valor))
except Exception as error:
    sys.stdout.flush()
    print(f"{type(error).__name__}: {(str(error).splitlines() or [''])[0]}")
    sys.exit(1)
'''


@dataclass
class Hoja:
    id: str
    titulo: str                      # <title> de la página: el mismo "title" de sheets.json
    h1: str                          # el título grande, corto
    kicker: str
    descripcion: str
    lead: str                        # HTML; %%N%% y %%S%% son los números de tarjetas y de pestañas
    datos_titulo: str                # HTML del resumen del bloque «de partida»
    datos: list[tuple[str, str]]     # (nombre, texto) de lo que se ve en ese bloque
    secciones: list[dict]
    fuentes: Path                    # la carpeta fuentes/ de la hoja
    crear_mundo: Callable[[Path], None] = lambda raiz: raiz.mkdir(parents=True, exist_ok=True)
    versiones: Callable[[], list[str]] = lambda: []   # con qué versiones se corrió (créditos)
    entorno: dict[str, str] = field(default_factory=dict)
    python: str = sys.executable     # el Python con el que corren las tarjetas `py`
    normalizar: Callable[[str], str] = lambda texto: texto   # solo para quitar rutas o usuarios de esta máquina
    tope: int = 180                  # segundos por tarjeta

    # ---- tareas
    def _codigo(self, tarjeta: dict) -> tuple[str, str]:
        presentes = [x for x in LENGUAJES if x in tarjeta]
        if len(presentes) != 1:
            raise SystemExit(f"{self.id}: «{tarjeta.get('titulo')}» debe tener exactamente uno de {LENGUAJES}")
        return textwrap.dedent(tarjeta[presentes[0]]).strip("\n"), presentes[0]

    def _tareas(self) -> list[Tarea]:
        lista, ids = [], set()
        for seccion in self.secciones:
            if not re.fullmatch(r"[a-z0-9]+", seccion["id"]) or seccion["id"] in ids:
                raise SystemExit(f"id de pestaña inválido (sin guiones) o repetido: {seccion['id']}")
            ids.add(seccion["id"])
            for n, t in enumerate(seccion["tarjetas"], start=1):
                if extra := set(t) - CAMPOS:
                    raise SystemExit(f"{seccion['id']}-{n}: campos que no existen: {extra}")
                codigo, lenguaje = self._codigo(t)
                base = f"{seccion['id']}-{n}"
                for sufijo, cod, correr, sin, antes in (
                    ("", codigo, t.get("correr"), t.get("sin_correr"), t.get("antes", "")),
                    ("-bien", t.get("bien"), t.get("bien_correr"), t.get("bien_sin_correr"), t.get("bien_antes", t.get("antes", "")))):
                    if cod is None or sin:
                        continue
                    cod = textwrap.dedent(cod).strip("\n")
                    if t.get("archivo") and lenguaje != "cmd":   # el código de la tarjeta queda escrito en ese archivo
                        fin = f"_FIN_{base.replace('-', '_')}"
                        antes = f"mkdir -p \"$(dirname '{t['archivo']}')\"\ncat > '{t['archivo']}' <<'{fin}'\n{cod}\n{fin}\n{antes}"
                    if correr:
                        orden = textwrap.dedent(correr).strip("\n")
                    elif lenguaje == "cmd":
                        orden = cod
                    elif lenguaje == "py":
                        fin = f"_PY_{base.replace('-', '_')}"
                        antes = f"{antes}\ncat > \"$TARJETA_PY\" <<'{fin}'\n{cod}\n{fin}"
                        orden = '"$PYTHON" "$CORRER_PY" "$TARJETA_PY"'
                    else:
                        raise SystemExit(f"{base}{sufijo}: un {lenguaje} necesita `correr` (el comando que lo prueba) o `sin_correr` (por qué no)")
                    lista.append(Tarea(base + sufijo, orden, antes, t.get("despues", "")))
        return lista

    def _correr(self, tarea: Tarea, mundo: Path, trabajo: Path) -> dict:
        carpeta = trabajo / "alba"
        shutil.rmtree(carpeta, ignore_errors=True)
        shutil.copytree(mundo, carpeta, symlinks=True)
        entorno = {"PATH": PATH_LIMPIO, "HOME": os.environ["HOME"], "LANG": "es_MX.UTF-8", "LC_ALL": "en_US.UTF-8", "TERM": "dumb",
                   "TZ": "UTC", "NO_COLOR": "1", "PYTHONDONTWRITEBYTECODE": "1", "PYTHON": self.python, "FUENTES": str(self.fuentes),
                   "TARJETA_PY": str(trabajo / "tarjeta.py"), "CORRER_PY": str(trabajo / "correr.py"), **self.entorno}
        def bash(codigo: str) -> subprocess.CompletedProcess:
            return subprocess.run(["/bin/bash", "-c", codigo], cwd=carpeta, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                  stdin=subprocess.DEVNULL, env=entorno, timeout=self.tope)
        try:
            if tarea.antes.strip():
                previo = bash("set -e\n" + tarea.antes)
                if previo.returncode:
                    raise SystemExit(f"{tarea.id}: falló `antes` ({previo.returncode}):\n{previo.stdout.decode('utf-8', 'replace')}")
            r = bash(tarea.orden)
            texto = r.stdout.decode("utf-8", "replace").replace(str(carpeta.resolve()), "/alba").replace(str(carpeta), "/alba")
            texto = re.sub(r"\x1b\[[0-9;?]*[A-Za-z]", "", texto)
            texto = "\n".join(linea.rsplit("\r", 1)[-1] if "\r" in linea.rstrip("\r") else linea.rstrip("\r") for linea in texto.split("\n"))
            return {"out": self.normalizar(texto), "code": r.returncode, "firma": tarea.firma}
        finally:
            if tarea.despues.strip():
                bash(tarea.despues)

    # ---- página
    def _caja(self, salida: dict, tarjeta: dict) -> str:
        texto = salida["out"].strip("\n")
        lineas = texto.split("\n")
        if (tope := tarjeta.get("lineas")) and len(lineas) > tope:
            texto = "\n".join(lineas[:tope]) + f"\n… ({len(lineas) - tope} líneas más)"
        # una tabla de docker o kubectl (encabezado en mayúsculas) se desliza de lado: partida en dos líneas no se lee
        tabla = " tabla" if re.search(r"(?m)^[A-Z][A-Z()/_-]+(?: [A-Z]+)? {2,}[A-Z]", texto) else ""
        cuerpo = html.escape(texto) if texto else '<span class="vacio">(no imprime nada)</span>'
        codigo = f'<span class="cod">código de salida {salida["code"]}</span>' if salida["code"] else ""
        return f'<div class="salida-caja"><div class="salida-k">{html.escape(tarjeta.get("marca_salida", "salida"))}{codigo}</div><pre class="salida{tabla}">{cuerpo}</pre></div>'

    def _bloque(self, codigo: str, lenguaje: str, piezas: list[str], archivo: str | None) -> str:
        codigo = textwrap.dedent(codigo).strip("\n")
        if lenguaje != "cmd":
            nombre = f'<div class="archivo-k">{html.escape(archivo or NOMBRES[lenguaje])}</div>'
            return f'{nombre}<pre class="codigo">{colorear(codigo, lenguaje, piezas)}</pre>'
        filas, seguida = [], False
        for linea in codigo.split("\n"):   # la línea que sigue a una «\» no lleva $
            filas.append(f'<span class="pr">{"  " if seguida else "$ "}</span>' + colorear(linea, "cmd", piezas))
            seguida = linea.endswith("\\")
        return f'<pre class="codigo">{chr(10).join(filas)}</pre>'

    def _resultado(self, tarjeta: dict, id_tarea: str, salidas: dict, correr: str | None, sin: str | None) -> str:
        if sin:
            return f'<div class="sin-correr">Sin correr aquí: {html.escape(sin)}</div>'
        orden = ""
        if correr:
            lineas = textwrap.dedent(correr).strip("\n").split("\n")
            filas = [("  " if i and lineas[i - 1].endswith("\\") else "$ ") + html.escape(x) for i, x in enumerate(lineas)]
            orden = f'<pre class="orden">{chr(10).join(filas)}</pre>'
        return orden + self._caja(salidas[id_tarea], tarjeta)

    def _tarjeta(self, seccion: dict, n: int, t: dict, salidas: dict) -> str:
        base = f"{seccion['id']}-{n}"
        codigo, lenguaje = self._codigo(t)
        fn = t.get("fn") or ""
        piezas = [fn] if fn else []
        p = [f'<article class="tarjeta" id="{base}">',
             f'<header class="tarjeta-cab"><a class="numero" href="#{base}">{n}</a><h3>{html.escape(t["titulo"])}</h3>',
             f'<span class="fn-chip">{html.escape(fn)}</span>' if fn else "", "</header>"]
        if "bien" in t:
            p.append('<div class="marca mal">✖ así</div>')
        p.append(self._bloque(codigo, lenguaje, piezas, t.get("archivo")))
        p.append(self._resultado(t, base, salidas, t.get("correr"), t.get("sin_correr")))
        if "bien" in t:
            p.append('<div class="marca bien">✔ así sí</div>')
            p.append(self._bloque(t["bien"], lenguaje, piezas, t.get("archivo")))
            p.append(self._resultado(t, base + "-bien", salidas, t.get("bien_correr"), t.get("bien_sin_correr")))
        if t.get("params"):
            p.append('<table class="params">' + "".join(
                f'<tr><td><span class="pz">{html.escape(a)}</span></td><td>{html.escape(b)}</td></tr>' for a, b in t["params"]) + "</table>")
        if t.get("ojo"):
            p.append(f'<div class="ojo">{html.escape(t["ojo"])}</div>')
        return "".join(p) + "</article>"

    def _pagina(self, salidas: dict, versiones: list[str], corrida: str) -> str:
        pestanas, paneles = [], []
        for pos, s in enumerate(self.secciones, start=1):
            fns = " · ".join(dict.fromkeys(t["fn"] for t in s["tarjetas"] if t.get("fn")))
            pestanas.append(
                f'<a class="pestana" role="tab" href="#{s["id"]}" data-panel="{s["id"]}" style="--c:{s["color"]}">'
                f'<span class="pestana-num">{pos}</span><span class="pestana-texto"><b>{html.escape(s["corto"])}</b>'
                f'<small>{html.escape(fns)}</small></span></a>')
            tarjetas = "".join(self._tarjeta(s, n, t, salidas) for n, t in enumerate(s["tarjetas"], start=1))
            atajos = "".join(f'<a href="#{s["id"]}-{n}"><span class="numero">{n}</span>{html.escape(t["titulo"])}</a>'
                             for n, t in enumerate(s["tarjetas"], start=1))
            paneles.append(
                f'<section class="panel" id="{s["id"]}" role="tabpanel" style="--c:{s["color"]}">'
                f'<div class="panel-cab"><div class="panel-tit"><span class="panel-num">{pos}</span><h2>{html.escape(s["titulo"])}</h2></div>'
                f'<p class="panel-que">{html.escape(s["que"])}</p><nav class="atajos">{atajos}</nav></div>'
                f'<div class="rejilla">{tarjetas}</div></section>')
        datos = "".join(f'<div class="dato"><div class="dato-nombre">{html.escape(a)}</div><pre class="salida">{html.escape(b.strip(chr(10)))}</pre></div>'
                        for a, b in self.datos)
        valores = {
            "TITULO": html.escape(self.titulo), "DESCRIPCION": html.escape(self.descripcion), "KICKER": html.escape(self.kicker),
            "H1": html.escape(self.h1), "LEAD": self.lead, "DATOS_TITULO": self.datos_titulo,
            "REGENERAR": f"uv run sheets/{self.id}/fuentes/generar.py", "PIE": "<br>".join(html.escape(v) for v in versiones),
            "FECHA": corrida, "PRIMERA": self.secciones[0]["id"], "N": str(sum(len(s["tarjetas"]) for s in self.secciones)),
            "S": str(len(self.secciones)), "PESTANAS": "".join(pestanas), "DATOS": datos, "PANELES": "".join(paneles)}
        pagina = PLANTILLA.read_text(encoding="utf-8")
        # el contenido va al final, para que un %% de una tarjeta no se tome por un marcador
        for clave, valor in valores.items():
            pagina = pagina.replace(f"%%{clave}%%", valor)
        return pagina

    # ---- entrada
    def main(self) -> None:
        guardadas = self.fuentes / "salidas.json"
        previo = json.loads(guardadas.read_text(encoding="utf-8")) if guardadas.exists() else {"salidas": {}, "versiones": [], "corrida": ""}
        tareas = self._tareas()
        args = sys.argv[1:]
        solo = set(args[args.index("--solo") + 1].split(",")) if "--solo" in args else set()
        def toca(t: Tarea) -> bool:
            if "--render" in args:
                return False
            vieja = previo["salidas"].get(t.id)
            return "--todo" in args or not vieja or vieja["firma"] != t.firma or bool(solo & {t.id, t.id.split("-")[0], t.id.removesuffix("-bien")})
        pendientes = [t for t in tareas if toca(t)]
        salidas = {t.id: previo["salidas"][t.id] for t in tareas if t.id in previo["salidas"]}
        if "--render" in args and (faltan := [t.id for t in tareas if t.id not in salidas or salidas[t.id]["firma"] != t.firma]):
            raise SystemExit(f"--render: faltan o cambiaron {', '.join(faltan)}")
        versiones, corrida = previo["versiones"], previo["corrida"]
        if pendientes:
            with tempfile.TemporaryDirectory(prefix=f"hoja-{self.id}-") as temporal:
                trabajo = Path(temporal).resolve()
                (trabajo / "correr.py").write_text(PY_ULTIMA, encoding="utf-8")
                self.crear_mundo(trabajo / "mundo")
                for t in pendientes:
                    print("· corriendo", t.id, flush=True)
                    salidas[t.id] = self._correr(t, trabajo / "mundo", trabajo)
                    guardadas.write_text(json.dumps({"corrida": corrida, "versiones": versiones, "salidas": salidas}, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
            versiones, corrida = self.versiones(), date.today().isoformat()
        guardadas.write_text(json.dumps({"corrida": corrida, "versiones": versiones, "salidas": salidas}, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        destino = self.fuentes.parent / f"{self.id}.html"
        destino.write_text(self._pagina(salidas, versiones, corrida), encoding="utf-8")
        if "--mostrar" in args:
            for t in tareas:
                print(f"\n=== {t.id} (código {salidas[t.id]['code']})\n{t.orden}\n---\n{salidas[t.id]['out']}", end="")
        usuario = Path.home().name
        for t in tareas:
            s = salidas[t.id]["out"]
            for malo, motivo in ((usuario, "trae tu usuario"), ("/private/var", "trae una ruta temporal"), ("/var/folders", "trae una ruta temporal"),
                                 ("Unable to find image", "bajó una imagen: córrela otra vez"), ("Cannot connect to the Docker daemon", "corrió sin Docker"),
                                 ("docker.sock", "corrió sin Docker"), ("toomanyrequests", "chocó con un límite de descargas")):
                if malo in s:
                    print(f"  aviso: {t.id} {motivo}")
            if not s.strip():
                print(f"  aviso: {t.id} no imprimió nada")
            if len(s.splitlines()) > 22:
                print(f"  aviso: {t.id} imprime {len(s.splitlines())} líneas (usa `lineas` o un comando más corto)")
        n = sum(len(s["tarjetas"]) for s in self.secciones)
        print(f"listo: {destino} · {len(self.secciones)} pestañas · {n} tarjetas · {len(pendientes)} códigos corridos de {len(tareas)}")
