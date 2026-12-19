"""Lo que hace Entreno, sin imprimir nada: lo usan la CLI (cli.py) y la página local (ui.py).

Cada función devuelve datos (dicts y listas); quien la llama decide cómo enseñarlos. Todo se anota en el mismo
progreso.sqlite y taller/progreso.json.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

from . import catalogo, historial, nombres
from .catalogo import KIT, MUNDO, TIPOS, Ejercicio
from .comparar import mostrar, normalizar_salida, respuesta_correcta
from .prueba import entorno_shell

# Esta versión del kit abre la semana 0; las siguientes se abren al terminar la anterior (`entreno abrir`, que llega
# con la semana 1). ENTRENO_SEMANA_ABIERTA es para probar el kit completo (lo usa probar.py), no para el día a día.
SEMANA_ABIERTA = int(os.environ.get("ENTRENO_SEMANA_ABIERTA", "0"))
PROXIMA = "Llega en la próxima actualización del kit (junto con los repasos, que empiezan en la semana 1)."


def rel(ruta: Path) -> str:
    try:
        return str(ruta.relative_to(KIT))
    except ValueError:
        return str(ruta)


def de_la_semana() -> list[Ejercicio]:
    return [ej for ej in catalogo.todos() if ej.semana <= SEMANA_ABIERTA]


def guardar_resumen() -> None:
    historial.escribir_resumen(catalogo.todos())


def buscar_abierto(texto: str) -> Ejercicio:
    """El ejercicio por número o nombre; ValueError si no existe o es de una semana cerrada.

    Los números se repiten entre semanas (cada una tiene su 01): primero se busca en la semana más nueva abierta."""
    abiertos = de_la_semana()
    ej = catalogo.buscar(texto, sorted(abiertos, key=lambda e: -e.semana)) or catalogo.buscar(texto, catalogo.todos())
    if ej is None:
        raise ValueError(f"No encontré el ejercicio «{texto}».")
    if ej.semana > SEMANA_ABIERTA:
        raise ValueError(f"{ej.corto} es de la semana {ej.semana} ({catalogo.titulo_semana(ej.semana)}): todavía no está abierta.")
    return ej


def siguiente(condicion=lambda ej: True) -> Ejercicio | None:
    """El primer pendiente que cumpla la condición (o el primero que la cumpla, si ya pasaste todos)."""
    lista = de_la_semana()
    pasados = historial.pasados()
    return (next((ej for ej in lista if ej.id not in pasados and condicion(ej)), None)
            or next((ej for ej in lista if condicion(ej)), None))


def para_hoy(lista: list[Ejercicio], pasados: set[str]) -> list[Ejercicio]:
    pendientes = [ej for ej in lista if ej.id not in pasados]
    return [ej for ej in pendientes if ej.tipo != "reto"][:2] or pendientes[:1]


def estado_semana() -> dict:
    """La semana abierta: cada ejercicio con su estado (pendiente, paso, fallo) y cuáles tocan hoy."""
    lista = de_la_semana()
    pasados = historial.pasados()
    ultimos = historial.ultimo_revisar()
    hoy = {ej.id for ej in para_hoy(lista, pasados)}
    aciertos, total, racha, mejor = historial.racha_predicciones()
    ejercicios = []
    for ej in lista:
        estado = "paso" if ej.id in pasados else ("fallo" if ultimos.get(ej.id) is False else "pendiente")
        ejercicios.append({
            "id": ej.id, "corto": ej.corto, "numero": ej.numero, "slug": ej.slug, "titulo": ej.titulo,
            "tipo": ej.tipo, "tipo_nombre": TIPOS.get(ej.tipo, ej.tipo), "area": ej.area, "tema": ej.tema, "minutos": ej.minutos,
            "semana": ej.semana, "carpeta": rel(ej.carpeta),
            "conceptos": ej.conceptos, "estado": estado, "para_hoy": ej.id in hoy,
            "preguntas": len(ej.preguntas), "predicciones": len(ej.predicciones),
        })
    return {"semana": SEMANA_ABIERTA, "titulo": catalogo.titulo_semana(SEMANA_ABIERTA),
            "siguiente_titulo": catalogo.titulo_semana(SEMANA_ABIERTA + 1), "ejercicios": ejercicios,
            "pasados": sum(1 for e in ejercicios if e["estado"] == "paso"),
            "predicciones": {"aciertos": aciertos, "total": total, "racha": racha, "mejor_racha": mejor}}


def detalle(ej: Ejercicio) -> dict:
    """Lo que enseña la página de un ejercicio: su enunciado (sin el encabezado de datos) y dónde va tu solución."""
    texto = (ej.carpeta / "ENUNCIADO.md").read_text(encoding="utf-8")
    if texto.startswith("---\n"):
        texto = texto[texto.index("\n---", 4) + 4:].lstrip("\n")
    con_bug = sorted(p.name for patron in ("con_bug.*", "roto.*") for p in ej.carpeta.glob(patron))
    return {
        "id": ej.id, "corto": ej.corto, "numero": ej.numero, "slug": ej.slug, "titulo": ej.titulo, "tipo": ej.tipo,
        "tipo_nombre": TIPOS.get(ej.tipo, ej.tipo), "area": ej.area, "tema": ej.tema, "minutos": ej.minutos, "conceptos": ej.conceptos,
        "semana": ej.semana, "enunciado": texto, "carpeta": rel(ej.carpeta), "solucion": rel(ej.solucion),
        "solucion_absoluta": str(ej.solucion), "archivos": ej.archivos,
        "existen": [a for a in ej.archivos if (ej.solucion / a).exists()], "con_bug": con_bug,
        "interactivo": ej.interactivo, "preguntas": len(ej.preguntas), "predicciones": len(ej.predicciones),
        "predichos": sorted(historial.items_predichos(ej.id)) if ej.predicciones else [],
        "inspeccion_completa": historial.inspeccion_completa(ej.id) if ej.preguntas else False,
    }


# ---------------------------------------------------------------- herramientas y mundo

HERRAMIENTAS = {
    "ffmpeg": ("brew install ffmpeg", "sudo apt install -y ffmpeg"),
    "ffprobe": ("brew install ffmpeg", "sudo apt install -y ffmpeg"),
    "jq": ("brew install jq", "sudo apt install -y jq"),
    "bash": ("(viene con macOS)", "(viene con Ubuntu)"),
}


def en_wsl() -> bool:
    return "microsoft" in os.uname().release.lower() if hasattr(os, "uname") else False


def herramientas_faltantes() -> list[tuple[str, str]]:
    """[(programa, cómo instalarlo)] de lo que falta en esta máquina."""
    linux = en_wsl() or sys.platform.startswith("linux")
    return [(n, HERRAMIENTAS[n][1 if linux else 0]) for n in HERRAMIENTAS if shutil.which(n) is None]


def kit_en_disco_de_windows() -> bool:
    return en_wsl() and str(KIT).startswith("/mnt/")


def mundo_listo() -> bool:
    return (MUNDO / ".listo").exists()


def generar_mundo(avisar=lambda texto: None) -> None:
    from .mundo import generar_mundo as generar

    generar(MUNDO, avisar=avisar)


# ---------------------------------------------------------------- revisar

def _revisar_interactivo(ej: Ejercicio) -> tuple[bool, str]:
    if ej.tipo == "inspecciona":
        ok = historial.inspeccion_completa(ej.id)
        return ok, ("Contestaste todas las preguntas bien en una misma semilla." if ok else
                    f"Te falta contestar bien todas sus preguntas en una vuelta (Inspeccionar, o uv run entreno inspeccionar {ej.numero}).")
    hechos = historial.items_predichos(ej.id)
    faltan = [n for n in range(1, len(ej.predicciones) + 1) if n not in hechos]
    if faltan:
        return False, (f"Te faltan {len(faltan)} de {len(ej.predicciones)} predicciones "
                       f"(Predecir, o uv run entreno predecir {ej.numero}).")
    return True, "Predijiste todas. Acertar no es requisito: lo que cuenta es haberlo pensado antes de verlo."


def revisar(ej: Ejercicio, semillas: list[int], avisar=lambda texto: None) -> dict:
    """Corre las pruebas de tu solución con cada semilla, cada una en su proceso. Se detiene en la primera que falla.

    Devuelve {"ok", "mensaje", "nombres": [...], "semillas": [{"semilla", "ok", "pruebas": [{"que","ok","mensaje"}],
    "datos", "error"}]} y lo anota en el historial.
    """
    resultado = {"ejercicio": ej.id, "ok": False, "mensaje": "", "nombres": [], "semillas": []}

    def cerrar(ok: bool, detalle_texto: str) -> dict:
        resultado["ok"] = ok
        historial.anotar_intento(ej.id, "revisar", [s["semilla"] for s in resultado["semillas"]], ok, detalle_texto)
        guardar_resumen()
        return resultado

    if ej.interactivo:
        ok, mensaje = _revisar_interactivo(ej)
        resultado["mensaje"] = mensaje
        return cerrar(ok, mensaje)
    faltan = [a for a in ej.archivos if not (ej.solucion / a).exists()]
    if faltan:
        resultado["mensaje"] = "Falta " + ", ".join(f"{rel(ej.solucion)}/{a}" for a in faltan) + ". El ENUNCIADO.md dice qué va adentro."
        return cerrar(False, resultado["mensaje"])
    malos = [m for a in ej.archivos if a.endswith(".py") for m in nombres.revisar(ej.solucion / a)]
    if malos:
        resultado["nombres"] = malos
        resultado["mensaje"] = "Antes de correr las pruebas, los nombres:"
        return cerrar(False, "\n".join(malos))
    detalle_texto = []
    for semilla in semillas:
        avisar(f"semilla {semilla}: preparando datos y corriendo…")
        datos = catalogo.preparar(ej, semilla)
        una = {"semilla": semilla, "ok": False, "pruebas": [], "datos": rel(datos), "error": None}
        resultado["semillas"].append(una)
        try:
            proceso = subprocess.run([sys.executable, "-m", "entreno.correr", str(ej.carpeta), str(semilla), str(datos),
                                      str(ej.solucion)], capture_output=True, text=True, timeout=300, cwd=KIT)
        except subprocess.TimeoutExpired:
            una["error"] = "Las pruebas tardaron más de 5 minutos. ¿Un bucle que no termina?"
            detalle_texto.append(f"{semilla}: timeout")
            return cerrar(False, "\n".join(detalle_texto))
        una["pruebas"] = [json.loads(l) for l in proceso.stdout.splitlines() if l.startswith("{")]
        if proceso.returncode != 0 and not una["pruebas"]:
            una["error"] = "No se pudieron correr las pruebas:\n" + proceso.stderr[-2000:]
            return cerrar(False, una["error"])
        mal = [p for p in una["pruebas"] if not p["ok"]]
        if mal:
            detalle_texto.append(f"{semilla}: {mal[0]['que']}: {mal[0]['mensaje'][:500]}")
            return cerrar(False, "\n".join(detalle_texto))
        una["ok"] = True
    resultado["mensaje"] = f"Pasa con las {len(semillas)} semillas."
    return cerrar(True, "")


# ---------------------------------------------------------------- inspeccionar

class Inspeccion:
    """Una vuelta de preguntas sobre los datos de una semilla. 2 intentos por pregunta; se anota al cerrar todas."""

    INTENTOS = 2

    def __init__(self, ej: Ejercicio, semilla: int | None = None):
        if not ej.preguntas:
            raise ValueError(f"{ej.corto} no tiene preguntas de inspección.")
        self.ej = ej
        self.semilla = semilla or catalogo.semillas_nuevas(1)[0]
        self.carpeta = catalogo.preparar(ej, self.semilla)
        self.correctas = catalogo.modulo_datos(ej).respuestas(self.semilla, self.carpeta)
        variables = self.correctas.get("_vars", {})

        def llenar(texto: str) -> str:
            for llave, valor in variables.items():
                texto = texto.replace("{" + llave + "}", str(valor))
            return texto

        self.preguntas = [{"id": p["id"], "texto": llenar(p["pregunta"]), "con": llenar(p["con"]) if p.get("con") else None}
                          for p in ej.preguntas]
        self.por_que = {p["id"]: p.get("por_que") for p in ej.preguntas}
        self.intentos = {p["id"]: 0 for p in ej.preguntas}
        self.aciertos: dict[str, bool] = {}
        self.anotada = False

    def publica(self) -> dict:
        return {"ejercicio": self.ej.id, "semilla": self.semilla, "carpeta": str(self.carpeta), "preguntas": self.preguntas,
                "estado": {i: {"intentos": self.intentos[i], "cerrada": i in self.aciertos, "acierto": self.aciertos.get(i)}
                           for i in self.intentos}}

    def responder(self, pregunta_id: str, escrita: str) -> dict:
        if pregunta_id in self.aciertos:
            raise ValueError("Esa pregunta ya está cerrada.")
        correcta = self.correctas[pregunta_id]
        self.intentos[pregunta_id] += 1
        acierto = respuesta_correcta(escrita, correcta)
        historial.anotar_respuesta(self.ej.id, self.semilla, pregunta_id, escrita, mostrar(correcta), acierto)
        cerrada = acierto or self.intentos[pregunta_id] >= self.INTENTOS
        if cerrada:
            self.aciertos[pregunta_id] = acierto
        respuesta = {"acierto": acierto, "cerrada": cerrada, "intentos": self.intentos[pregunta_id],
                     "correcta": None if acierto or not cerrada else mostrar(correcta),
                     "por_que": self.por_que.get(pregunta_id) if cerrada and not acierto else None}
        if self.terminada and not self.anotada:
            historial.anotar_intento(self.ej.id, "inspeccionar", [self.semilla], self.todas_bien)
            guardar_resumen()
            self.anotada = True
        respuesta.update({"terminada": self.terminada, "todas_bien": self.todas_bien if self.terminada else None})
        return respuesta

    @property
    def terminada(self) -> bool:
        return len(self.aciertos) == len(self.intentos)

    @property
    def todas_bien(self) -> bool:
        return self.terminada and all(self.aciertos.values())


# ---------------------------------------------------------------- predecir

def salida_prediccion(ej: Ejercicio, numero: int) -> str:
    """Corre el comando número `numero` (desde 1) y devuelve lo que imprime. Si solo sale un error, ese es la salida."""
    item = ej.predicciones[numero - 1]
    if item.get("donde") == "kit":
        cwd = KIT
    else:
        base = catalogo.preparar(ej, 1)
        cwd = base.with_name("predecir")
        if not cwd.exists():
            shutil.copytree(base, cwd)
    entorno = entorno_shell()
    entorno["PATH"] = str(Path(sys.executable).parent) + os.pathsep + entorno.get("PATH", "")  # python = el del kit
    proceso = subprocess.run(["bash", "-c", item["codigo"]], cwd=cwd, capture_output=True, text=True,
                             timeout=120, env=entorno)
    salida = proceso.stdout
    if not salida.strip() and proceso.stderr.strip():
        salida = proceso.stderr
    return salida


def item_prediccion(ej: Ejercicio, numero: int, salida: str) -> dict:
    """Lo que se enseña antes de predecir: el comando, su contexto y cuántas líneas tiene la salida (si son 2 o más)."""
    item = ej.predicciones[numero - 1]
    lineas = len(normalizar_salida(salida))
    return {"ejercicio": ej.id, "numero": numero, "total": len(ej.predicciones), "codigo": item["codigo"],
            "contexto": item.get("contexto"), "lineas": lineas if lineas >= 2 else None}


def comprobar_prediccion(ej: Ejercicio, numero: int, prediccion: str, salida: str) -> dict:
    """Compara tu predicción con la salida real, la anota y devuelve la racha."""
    acierto = normalizar_salida(prediccion) == normalizar_salida(salida)
    historial.anotar_prediccion(ej.id, numero, prediccion, salida, acierto)
    aciertos, total, racha, mejor = historial.racha_predicciones()
    guardar_resumen()
    return {"acierto": acierto, "salida": salida.rstrip("\n") if salida.strip() else "(nada)",
            "por_que": ej.predicciones[numero - 1].get("por_que"),
            "racha": racha, "mejor_racha": mejor, "aciertos": aciertos, "total": total}


# ---------------------------------------------------------------- bitácora

def anotar_bitacora(texto: str, ejercicio: str | None = None) -> dict:
    """Una línea a BITACORA.md, a progreso.sqlite y a taller/progreso.json."""
    texto = " ".join(texto.split())
    if not texto:
        raise ValueError("Nada que anotar.")
    if ejercicio:
        ej = catalogo.buscar(ejercicio)
        ej_id = ej.id if ej else ejercicio
    else:
        ej_id = historial.ultimo_ejercicio()
    fecha = historial.anotar_bitacora(ej_id, texto)
    titulo = f"## {fecha[:10]} {fecha[11:16]} · semana {SEMANA_ABIERTA}" + (f" · {ej_id.split('/')[-1]}" if ej_id else "")
    with (KIT / "BITACORA.md").open("a", encoding="utf-8") as archivo:
        archivo.write(f"\n{titulo}\n- {texto}\n")
    guardar_resumen()
    return {"fecha": fecha, "ejercicio": ej_id, "texto": texto}


def bitacora_reciente(n: int = 5) -> list[dict]:
    with historial.conectar() as conexion:
        filas = conexion.execute("SELECT fecha, ejercicio, texto FROM bitacora ORDER BY id DESC LIMIT ?", (n,)).fetchall()
    return [{"fecha": f, "ejercicio": e, "texto": t} for f, e, t in filas]
