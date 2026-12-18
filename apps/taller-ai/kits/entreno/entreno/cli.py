"""entreno: la CLI del gimnasio diario.

    uv run entreno hoy            qué toca hoy
    uv run entreno inspeccionar   mira los datos y contesta 2–3 preguntas exactas
    uv run entreno revisar        corre las pruebas de tu solución con 3 semillas
    uv run entreno predecir       predice la salida antes de verla
    uv run entreno bitacora "…"   una línea de qué te costó
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Optional

import typer
from rich.console import Console
from rich.markup import escape
from rich.panel import Panel
from rich.syntax import Syntax
from rich.table import Table

from . import catalogo, historial, nombres
from .catalogo import KIT, MUNDO, TIPOS, Ejercicio
from .comparar import mostrar, normalizar_salida, respuesta_correcta
from .prueba import entorno_shell

app = typer.Typer(add_completion=False, no_args_is_help=True, rich_markup_mode="rich",
                  help="Entreno: 25–30 minutos al día para que el código de todos los días te salga sin buscarlo.")
consola = Console(highlight=False)

SEMANA_ABIERTA = 0  # esta versión del kit trae la semana 0; las siguientes se abren al terminar la anterior
PROXIMA = "Llega en la próxima actualización del kit (junto con los repasos, que empiezan en la semana 1)."


def rel(ruta: Path) -> str:
    try:
        return str(ruta.relative_to(KIT))
    except ValueError:
        return str(ruta)


def de_la_semana() -> list[Ejercicio]:
    return [ej for ej in catalogo.todos() if ej.semana <= SEMANA_ABIERTA]


def esta_pasado(ej: Ejercicio, pasados: set[str]) -> bool:
    return ej.id in pasados


def siguiente(lista: list[Ejercicio], condicion=lambda ej: True) -> Ejercicio | None:
    pasados = historial.pasados()
    for ej in lista:
        if not esta_pasado(ej, pasados) and condicion(ej):
            return ej
    return None


def elegir(texto: Optional[str], condicion=lambda ej: True, para: str = "") -> Ejercicio:
    lista = de_la_semana()
    if texto:
        ej = catalogo.buscar(texto, catalogo.todos())
        if ej is None:
            consola.print(f"[red]No encontré el ejercicio «{escape(texto)}».[/] Mira la lista con [bold]uv run entreno hoy[/].")
            raise typer.Exit(2)
        if ej.semana > SEMANA_ABIERTA:
            consola.print(f"[yellow]{ej.corto} es de la semana {ej.semana}: todavía no está abierta.[/]")
            raise typer.Exit(2)
        return ej
    ej = siguiente(lista, condicion) or next((e for e in lista if condicion(e)), None)
    if ej is None:
        consola.print(f"[yellow]No hay ejercicios {para}en la semana abierta.[/]")
        raise typer.Exit(1)
    return ej


def guardar_resumen() -> None:
    historial.escribir_resumen(catalogo.todos())


# ---------------------------------------------------------------- hoy

HERRAMIENTAS = {
    "ffmpeg": ("brew install ffmpeg", "sudo apt install -y ffmpeg"),
    "ffprobe": ("brew install ffmpeg", "sudo apt install -y ffmpeg"),
    "jq": ("brew install jq", "sudo apt install -y jq"),
    "bash": ("(viene con macOS)", "(viene con Ubuntu)"),
}


def en_wsl() -> bool:
    return "microsoft" in os.uname().release.lower() if hasattr(os, "uname") else False


def revisar_herramientas() -> bool:
    faltan = [nombre for nombre in HERRAMIENTAS if shutil.which(nombre) is None]
    for nombre in faltan:
        mac, wsl = HERRAMIENTAS[nombre]
        consola.print(f"[red]Falta {nombre}.[/] Instálalo con: [bold]{wsl if en_wsl() or sys.platform.startswith('linux') else mac}[/]")
    if en_wsl() and str(KIT).startswith("/mnt/"):
        consola.print("[yellow]El kit está en el disco de Windows (/mnt/…): ahí todo corre lento y con permisos raros. "
                      "Muévelo a tu carpeta de Linux: cp -r … ~/entreno[/]")
    return not faltan


def asegurar_mundo() -> None:
    if (MUNDO / ".listo").exists():
        return
    from .mundo import generar_mundo

    consola.print("[bold]Generando el mundo de Alba[/] (una sola vez, con semilla; tarda unos segundos):")
    with consola.status("…"):
        generar_mundo(MUNDO, avisar=lambda texto: consola.print(f"  · {texto}"))
    consola.print(f"  listo en [bold]{rel(MUNDO)}/[/]\n")


@app.command()
def hoy() -> None:
    """Qué toca hoy: los ejercicios de la semana abierta y la rutina del día."""
    if not revisar_herramientas():
        raise typer.Exit(1)
    asegurar_mundo()
    lista = de_la_semana()
    pasados = historial.pasados()
    tabla = Table(title=f"Semana {SEMANA_ABIERTA} · Arranque: uv, pathlib y la terminal", title_justify="left", show_lines=False)
    tabla.add_column("", width=2)
    tabla.add_column("Ejercicio")
    tabla.add_column("Tipo")
    tabla.add_column("Min", justify="right")
    tabla.add_column("Conceptos", style="dim")
    for ej in lista:
        marca = "[green]✓[/]" if esta_pasado(ej, pasados) else "·"
        tabla.add_row(marca, ej.corto, TIPOS.get(ej.tipo, ej.tipo), str(ej.minutos), ", ".join(ej.conceptos[:3]) + (" …" if len(ej.conceptos) > 3 else ""))
    consola.print(tabla)
    pendientes = [ej for ej in lista if not esta_pasado(ej, pasados)]
    if not pendientes:
        consola.print(Panel("[green]Terminaste la semana 0.[/] La semana 1 (Python de proyecto) llega con la próxima "
                            "actualización del kit. Mientras: escribe en la bitácora qué tan largos se sintieron los "
                            "ejercicios y cuánto tardaste cada día.", title="Hoy"))
        return
    para_hoy = [ej for ej in pendientes if ej.tipo != "reto"][:2] or pendientes[:1]
    lineas = []
    for ej in para_hoy:
        lineas.append(f"[bold]{ej.corto}[/] · {escape(ej.titulo)} ({TIPOS.get(ej.tipo, ej.tipo)}, ≈ {ej.minutos} min)\n"
                      f"   lee [cyan]{rel(ej.carpeta)}/ENUNCIADO.md[/]")
    rutina = (
        "\n".join(lineas) + "\n\n"
        "[bold]La rutina[/] (25–30 min):\n"
        "  3 min  [cyan]uv run entreno inspeccionar[/]   mira los datos y contesta\n"
        " 15 min  escribe en [cyan]solucion/[/], pruébalo contra [cyan]uv run entreno datos <ej>[/] y luego [cyan]uv run entreno revisar[/]\n"
        "  2 min  [cyan]uv run entreno predecir[/]       predice antes de ver la salida\n"
        "  3 min  [cyan]uv run entreno bitacora \"…\"[/]   una línea de qué te costó\n\n"
        "[dim]Repasos: empiezan en la semana 1. Si te atoras, pídele a Claude Code una pista (no la solución).[/]"
    )
    consola.print(Panel(rutina, title="Para hoy", expand=False))


# ---------------------------------------------------------------- revisar

def _revisar_interactivo(ej: Ejercicio) -> tuple[bool, str]:
    if ej.tipo == "inspecciona":
        ok = historial.inspeccion_completa(ej.id)
        return ok, ("Contestaste todas las preguntas bien en una misma semilla." if ok else
                    f"Te falta contestar bien todas sus preguntas en una vuelta: uv run entreno inspeccionar {ej.numero}")
    hechos = historial.items_predichos(ej.id)
    faltan = [n for n in range(1, len(ej.predicciones) + 1) if n not in hechos]
    if faltan:
        return False, f"Te faltan {len(faltan)} de {len(ej.predicciones)} predicciones: uv run entreno predecir {ej.numero}"
    return True, "Predijiste todas. Acertar no es requisito: lo que cuenta es haberlo pensado antes de verlo."


def _revisar_uno(ej: Ejercicio, semillas: list[int]) -> bool:
    consola.rule(f"[bold]{ej.corto}[/] · {escape(ej.titulo)}")
    if ej.interactivo:
        ok, mensaje = _revisar_interactivo(ej)
        consola.print(("[green]✓[/] " if ok else "[red]✗[/] ") + mensaje)
        historial.anotar_intento(ej.id, "revisar", [], ok, mensaje)
        return ok
    faltan = [a for a in ej.archivos if not (ej.solucion / a).exists()]
    if faltan:
        mensaje = "Falta " + ", ".join(f"{rel(ej.solucion)}/{a}" for a in faltan) + ". El ENUNCIADO.md dice qué va adentro."
        consola.print(f"[red]✗[/] {mensaje}")
        historial.anotar_intento(ej.id, "revisar", [], False, mensaje)
        return False
    malos = [m for a in ej.archivos if a.endswith(".py") for m in nombres.revisar(ej.solucion / a)]
    if malos:
        consola.print("[red]✗ Antes de correr las pruebas, los nombres:[/]")
        for mensaje in malos:
            consola.print(f"   {escape(mensaje)}")
        historial.anotar_intento(ej.id, "revisar", [], False, "\n".join(malos))
        return False
    todo_ok, detalle = True, []
    for semilla in semillas:
        with consola.status(f"semilla {semilla}: preparando datos y corriendo…"):
            datos = catalogo.preparar(ej, semilla)
            try:
                proceso = subprocess.run([sys.executable, "-m", "entreno.correr", str(ej.carpeta), str(semilla), str(datos),
                                          str(ej.solucion)], capture_output=True, text=True, timeout=300, cwd=KIT)
            except subprocess.TimeoutExpired:
                proceso = None
        if proceso is None:
            consola.print(f"[red]✗ semilla {semilla}:[/] las pruebas tardaron más de 5 minutos. ¿Un bucle que no termina?")
            todo_ok = False
            detalle.append(f"{semilla}: timeout")
            break
        resultados = [json.loads(l) for l in proceso.stdout.splitlines() if l.startswith("{")]
        if proceso.returncode != 0 and not resultados:
            consola.print(f"[red]✗ semilla {semilla}:[/] no se pudieron correr las pruebas:\n{escape(proceso.stderr[-2000:])}")
            todo_ok = False
            break
        bien = [r for r in resultados if r["ok"]]
        mal = [r for r in resultados if not r["ok"]]
        if mal:
            todo_ok = False
            consola.print(f"[red]✗ semilla {semilla}[/] · {len(bien)} bien, falló: [bold]{escape(mal[0]['que'])}[/]")
            consola.print(Panel(escape(mal[0]["mensaje"]), border_style="red", expand=False))
            consola.print(f"[dim]  Los datos de esta semilla: {rel(datos)}/  (pruébalo ahí a mano)[/]")
            detalle.append(f"{semilla}: {mal[0]['que']}: {mal[0]['mensaje'][:500]}")
            break
        consola.print(f"[green]✓ semilla {semilla}[/] · {len(bien)} pruebas: " + "; ".join(escape(r["que"]) for r in bien))
    historial.anotar_intento(ej.id, "revisar", semillas, todo_ok, "\n".join(detalle))
    if todo_ok:
        consola.print(f"[green bold]Pasa con las {len(semillas)} semillas.[/]")
    return todo_ok


@app.command()
def revisar(
    ejercicio: Optional[str] = typer.Argument(None, help="04, find-pesados… (sin nada: el siguiente pendiente)"),
    semillas: Optional[str] = typer.Option(None, help="Las 3 semillas, separadas por coma (sin nada: 3 nuevas)"),
    todos: bool = typer.Option(False, "--todos", help="Revisa todos los de la semana abierta"),
) -> None:
    """Corre las pruebas de tu solución con 3 semillas y te dice qué salió y qué se esperaba."""
    lista_semillas = [int(s) for s in semillas.split(",")] if semillas else catalogo.semillas_nuevas(3)
    objetivos = de_la_semana() if todos else [elegir(ejercicio)]
    resultados = [_revisar_uno(ej, lista_semillas) for ej in objetivos]
    guardar_resumen()
    if todos:
        consola.print(f"\n[bold]{sum(resultados)} de {len(resultados)} pasan.[/]")
    raise typer.Exit(0 if all(resultados) else 1)


# ---------------------------------------------------------------- inspeccionar

def _leer(prompt: str) -> str:
    consola.print(prompt, end="")
    try:
        return input()
    except EOFError:
        consola.print()
        raise typer.Exit(1)


@app.command()
def inspeccionar(
    ejercicio: Optional[str] = typer.Argument(None, help="Sin nada: el siguiente pendiente que tenga preguntas"),
    semilla: Optional[int] = typer.Option(None, help="Sin nada: una semilla nueva"),
) -> None:
    """Mira los datos del ejercicio y contesta 2–3 preguntas con respuesta exacta (cambian con la semilla)."""
    ej = elegir(ejercicio, lambda e: bool(e.preguntas), "con preguntas ")
    if not ej.preguntas:
        consola.print(f"[yellow]{ej.corto} no tiene preguntas de inspección.[/]")
        raise typer.Exit(1)
    semilla = semilla or catalogo.semillas_nuevas(1)[0]
    with consola.status("preparando los datos…"):
        datos = catalogo.preparar(ej, semilla)
        correctas = catalogo.modulo_datos(ej).respuestas(semilla, datos)
    consola.rule(f"[bold]Inspecciona[/] · {ej.corto} · semilla {semilla}")
    consola.print(f"Abre otra terminal y párate en los datos:\n\n   [bold cyan]cd {datos}[/]\n\n"
                  "Mira antes de contestar ([bold]ls[/], [bold]head[/], [bold]wc[/], [bold]find[/], [bold]jq[/]…). "
                  "Tienes 2 intentos por pregunta.\n")
    variables = correctas.get("_vars", {})

    def llenar(texto: str) -> str:
        for llave, valor in variables.items():
            texto = texto.replace("{" + llave + "}", str(valor))
        return texto

    todas_bien = True
    for numero, pregunta in enumerate(ej.preguntas, 1):
        correcta = correctas[pregunta["id"]]
        consola.print(f"[bold]{numero}.[/] {escape(llenar(pregunta['pregunta']))}")
        if pregunta.get("con"):
            consola.print(f"   [dim]con: {escape(llenar(pregunta['con']))}[/]")
        acierto = False
        for intento in (1, 2):
            escrita = _leer("   → ")
            acierto = respuesta_correcta(escrita, correcta)
            historial.anotar_respuesta(ej.id, semilla, pregunta["id"], escrita, mostrar(correcta), acierto)
            if acierto:
                consola.print("   [green]✓ exacto[/]")
                break
            if intento == 1:
                consola.print("   [yellow]no. Vuelve a mirar los datos.[/]")
        if not acierto:
            todas_bien = False
            consola.print(f"   [red]✗ era:[/] [bold]{escape(mostrar(correcta))}[/]")
            if pregunta.get("por_que"):
                consola.print(f"   [dim]{escape(pregunta['por_que'])}[/]")
    historial.anotar_intento(ej.id, "inspeccionar", [semilla], todas_bien)
    guardar_resumen()
    consola.print("\n[green]Todas bien.[/]" if todas_bien else "\n[yellow]Vuelve a intentarlo otro día con otra semilla: las preguntas son las mismas, los números no.[/]")


# ---------------------------------------------------------------- predecir

def _correr_prediccion(item: dict, ej: Ejercicio) -> str:
    if item.get("donde") == "kit":
        cwd = KIT
    else:
        cwd = catalogo.preparar(ej, 1)
        cwd = cwd.with_name("predecir")
        if not cwd.exists():
            shutil.copytree(catalogo.preparar(ej, 1), cwd)
    entorno = entorno_shell()
    entorno["PATH"] = str(Path(sys.executable).parent) + os.pathsep + entorno.get("PATH", "")  # python = el del kit
    proceso = subprocess.run(["bash", "-c", item["codigo"]], cwd=cwd, capture_output=True, text=True,
                             timeout=120, env=entorno)
    salida = proceso.stdout
    if not salida.strip() and proceso.stderr.strip():
        salida = proceso.stderr  # cuando lo único que sale es un error, eso es lo que hay que predecir
    return salida


@app.command()
def predecir(ejercicio: Optional[str] = typer.Argument(None, help="Sin nada: el siguiente pendiente con predicciones")) -> None:
    """Te muestra un comando, tapa la salida y la destapa cuando escribes la tuya. Guarda tu racha."""
    ej = elegir(ejercicio, lambda e: bool(e.predicciones), "con predicciones ")
    if not ej.predicciones:
        consola.print(f"[yellow]{ej.corto} no tiene predicciones.[/]")
        raise typer.Exit(1)
    consola.rule(f"[bold]Predice[/] · {ej.corto}")
    consola.print("Escribe lo que crees que imprime [bold]antes[/] de verlo. Los espacios de sobra no cuentan.\n")
    for numero, item in enumerate(ej.predicciones, 1):
        salida = _correr_prediccion(item, ej)
        esperadas = normalizar_salida(salida)
        consola.print(f"[bold]{numero}/{len(ej.predicciones)}[/]" + (f"  [dim]{escape(item['contexto'])}[/]" if item.get("contexto") else ""))
        consola.print(Syntax(item["codigo"], "bash", theme="ansi_dark", word_wrap=True, background_color="default"))
        if len(esperadas) >= 2:
            consola.print(f"   [dim]La salida tiene {len(esperadas)} líneas: escribe una por una.[/]")
            mias = [_leer("   → ") for _ in esperadas]
        else:
            mias = [_leer("   → ")]
        acierto = normalizar_salida("\n".join(mias)) == esperadas
        historial.anotar_prediccion(ej.id, numero, "\n".join(mias), salida, acierto)
        mostrada = salida.rstrip("\n") if salida.strip() else "(nada)"
        consola.print(("   [green]✓ exacto[/]" if acierto else "   [red]✗ salió:[/]") + ("" if acierto else f"\n{escape(mostrada)}"))
        if item.get("por_que"):
            consola.print(f"   [dim]{escape(item['por_que'])}[/]")
        consola.print()
    aciertos, total, racha, mejor = historial.racha_predicciones()
    guardar_resumen()
    consola.print(f"Racha: [bold]{racha}[/] seguidas · mejor racha: {mejor} · en total {aciertos} de {total}.")


# ---------------------------------------------------------------- bitácora

@app.command()
def bitacora(
    texto: Optional[list[str]] = typer.Argument(None, help="Qué te costó, en una línea"),
    ejercicio: Optional[str] = typer.Option(None, "--ejercicio", "-e", help="Sin nada: el último que tocaste"),
) -> None:
    """Una línea de qué te costó hoy. Va a BITACORA.md, a progreso.sqlite y a taller/progreso.json."""
    linea = " ".join(texto or []).strip() or _leer("¿Qué te costó hoy? → ").strip()
    if not linea:
        consola.print("[yellow]Nada que anotar.[/]")
        raise typer.Exit(1)
    if ejercicio:
        ej = catalogo.buscar(ejercicio)
        ej_id = ej.id if ej else ejercicio
    else:
        ej_id = historial.ultimo_ejercicio()
    fecha = historial.anotar_bitacora(ej_id, linea)
    titulo = f"## {fecha[:10]} {fecha[11:16]} · semana {SEMANA_ABIERTA}" + (f" · {ej_id.split('/')[-1]}" if ej_id else "")
    with (KIT / "BITACORA.md").open("a", encoding="utf-8") as archivo:
        archivo.write(f"\n{titulo}\n- {linea}\n")
    guardar_resumen()
    consola.print(f"[green]Anotado[/] en BITACORA.md ({fecha}).")


# ---------------------------------------------------------------- datos y mundo

@app.command()
def datos(
    ejercicio: str = typer.Argument(..., help="04, find-pesados…"),
    semilla: int = typer.Option(1, help="La semilla de los datos"),
) -> None:
    """Genera los datos de un ejercicio para una semilla y te dice dónde quedaron, para probar a mano."""
    ej = elegir(ejercicio)
    with consola.status("preparando…"):
        carpeta = catalogo.preparar(ej, semilla)
    consola.print(f"Datos de [bold]{ej.corto}[/] con semilla {semilla}:\n\n   [bold cyan]cd {carpeta}[/]")


@app.command()
def mundo(rehacer: bool = typer.Option(False, "--rehacer", help="Bórralo y vuélvelo a generar")) -> None:
    """Genera mundo/: Alba en miniatura (publicaciones, logs del clasificador y videos de producto)."""
    if rehacer and MUNDO.exists():
        for hijo in MUNDO.iterdir():
            if hijo.name != "LEEME.md":
                shutil.rmtree(hijo) if hijo.is_dir() else hijo.unlink()
    asegurar_mundo()
    consola.print(f"[green]mundo/ listo.[/] Míralo: [bold]ls {rel(MUNDO)}[/]")


# ---------------------------------------------------------------- lo que viene

@app.command()
def pista(ejercicio: Optional[str] = typer.Argument(None)) -> None:
    """(Próximamente) La pista de un ejercicio: qué función o comando usar."""
    consola.print(f"[yellow]Todavía no.[/] {PROXIMA} Mientras, pídele una pista a Claude Code en esta carpeta.")


@app.command()
def abrir(semana: Optional[int] = typer.Argument(None)) -> None:
    """(Próximamente) Abre la semana siguiente antes de terminar la actual."""
    consola.print(f"[yellow]Todavía no.[/] {PROXIMA}")


@app.command()
def progreso() -> None:
    """(Próximamente) Tu avance por concepto y tus rachas. Hoy: taller/progreso.json."""
    aciertos, total, racha, mejor = historial.racha_predicciones()
    pasados = historial.pasados()
    lista = de_la_semana()
    consola.print(f"Semana {SEMANA_ABIERTA}: {sum(ej.id in pasados for ej in lista)} de {len(lista)} ejercicios pasados · "
                  f"predicciones {aciertos}/{total}, racha {racha} (mejor {mejor}).")
    consola.print(f"[dim]La vista por concepto {PROXIMA[0].lower() + PROXIMA[1:]}[/]")


if __name__ == "__main__":
    app()
