"""entreno: la CLI del gimnasio diario.

    uv run entreno hoy            qué toca hoy
    uv run entreno inspeccionar   mira los datos y contesta 2–3 preguntas exactas
    uv run entreno revisar        corre las pruebas de tu solución con 3 semillas
    uv run entreno predecir       predice la salida antes de verla
    uv run entreno bitacora "…"   una línea de qué te costó
    uv run entreno ui             lo mismo, en una página de tu navegador

La lógica vive en acciones.py (la usan la CLI y la página); aquí solo se enseña en la terminal.
"""

from __future__ import annotations

import shutil
from typing import Optional

import typer
from rich.console import Console
from rich.markup import escape
from rich.panel import Panel
from rich.syntax import Syntax
from rich.table import Table

from . import acciones, catalogo
from .acciones import PROXIMA, SEMANA_ABIERTA, rel
from .catalogo import MUNDO, Ejercicio

app = typer.Typer(add_completion=False, no_args_is_help=True, rich_markup_mode="rich",
                  help="Entreno: 25–30 minutos al día para que el código de todos los días te salga sin buscarlo.")
consola = Console(highlight=False)


def elegir(texto: Optional[str], condicion=lambda ej: True, para: str = "") -> Ejercicio:
    if texto:
        try:
            return acciones.buscar_abierto(texto)
        except ValueError as error:
            consola.print(f"[red]{escape(str(error))}[/] Mira la lista con [bold]uv run entreno hoy[/].")
            raise typer.Exit(2)
    ej = acciones.siguiente(condicion)
    if ej is None:
        consola.print(f"[yellow]No hay ejercicios {para}en la semana abierta.[/]")
        raise typer.Exit(1)
    return ej


def _leer(prompt: str) -> str:
    consola.print(prompt, end="")
    try:
        return input()
    except EOFError:
        consola.print()
        raise typer.Exit(1)


# ---------------------------------------------------------------- hoy

def revisar_herramientas() -> bool:
    faltan = acciones.herramientas_faltantes()
    for nombre, como in faltan:
        consola.print(f"[red]Falta {nombre}.[/] Instálalo con: [bold]{como}[/]")
    if acciones.kit_en_disco_de_windows():
        consola.print("[yellow]El kit está en el disco de Windows (/mnt/…): ahí todo corre lento y con permisos raros. "
                      "Muévelo a tu carpeta de Linux: cp -r … ~/entreno[/]")
    return not faltan


def asegurar_mundo() -> None:
    if acciones.mundo_listo():
        return
    consola.print("[bold]Generando el mundo de Alba[/] (una sola vez, con semilla; tarda unos segundos):")
    with consola.status("…"):
        acciones.generar_mundo(avisar=lambda texto: consola.print(f"  · {texto}"))
    consola.print(f"  listo en [bold]{rel(MUNDO)}/[/]\n")


@app.command()
def hoy() -> None:
    """Qué toca hoy: los ejercicios de la semana abierta y la rutina del día."""
    if not revisar_herramientas():
        raise typer.Exit(1)
    asegurar_mundo()
    semana = acciones.estado_semana()
    tabla = Table(title=f"Semana {semana['semana']} · {semana['titulo']}", title_justify="left")
    tabla.add_column("", width=2)
    tabla.add_column("Ejercicio")
    tabla.add_column("Tipo")
    tabla.add_column("Min", justify="right")
    tabla.add_column("Tema")
    marcas = {"paso": "[green]✓[/]", "fallo": "[red]✗[/]", "pendiente": "·"}
    for ej in semana["ejercicios"]:
        tema = f"[bold]{ej['area']}[/] · {escape(ej['tema'])}" if ej["area"] else escape(ej["tema"])
        tabla.add_row(marcas[ej["estado"]], ej["corto"], ej["tipo_nombre"], str(ej["minutos"]), tema)
    consola.print(tabla)
    hoy_lista = [ej for ej in semana["ejercicios"] if ej["para_hoy"]]
    if not hoy_lista:
        consola.print(Panel(f"[green]Terminaste la semana {semana['semana']}.[/] La semana {semana['semana'] + 1} "
                            f"({escape(semana['siguiente_titulo'])}) llega con la próxima actualización del kit. Mientras: "
                            "escribe en la bitácora qué tan largos se sintieron los ejercicios y cuánto tardaste cada día.",
                            title="Hoy"))
        return
    lineas = [f"[bold]{ej['corto']}[/] · {escape(ej['titulo'])} ({ej['tipo_nombre']}, ≈ {ej['minutos']} min)\n"
              f"   tema: [bold]{ej['area']}[/] · {escape(ej['tema'])}\n"
              f"   lee [cyan]{ej['carpeta']}/ENUNCIADO.md[/]" for ej in hoy_lista]
    rutina = (
        "\n".join(lineas) + "\n\n"
        "[bold]La rutina[/] (25–30 min):\n"
        "  3 min  [cyan]uv run entreno inspeccionar[/]   mira los datos y contesta\n"
        " 15 min  escribe en [cyan]solucion/[/], pruébalo contra [cyan]uv run entreno datos <ej>[/] y luego [cyan]uv run entreno revisar[/]\n"
        "  2 min  [cyan]uv run entreno predecir[/]       predice antes de ver la salida\n"
        "  3 min  [cyan]uv run entreno bitacora \"…\"[/]   una línea de qué te costó\n\n"
        "[dim]Repasos: empiezan en la semana 1. Si te atoras, pídele a Claude Code una pista (no la solución).\n"
        "¿Prefieres verlo en el navegador? uv run entreno ui[/]"
    )
    consola.print(Panel(rutina, title="Para hoy", expand=False))


# ---------------------------------------------------------------- revisar

def _enseñar_revision(ej: Ejercicio, resultado: dict) -> None:
    consola.rule(f"[bold]{ej.corto}[/] · {escape(ej.titulo)}")
    if resultado["nombres"]:
        consola.print(f"[red]✗ {resultado['mensaje']}[/]")
        for mensaje in resultado["nombres"]:
            consola.print(f"   {escape(mensaje)}")
        return
    if not resultado["semillas"]:
        consola.print(("[green]✓[/] " if resultado["ok"] else "[red]✗[/] ") + escape(resultado["mensaje"]))
        return
    for una in resultado["semillas"]:
        if una["error"]:
            consola.print(f"[red]✗ semilla {una['semilla']}:[/] {escape(una['error'])}")
            continue
        bien = [p for p in una["pruebas"] if p["ok"]]
        mal = [p for p in una["pruebas"] if not p["ok"]]
        if mal:
            consola.print(f"[red]✗ semilla {una['semilla']}[/] · {len(bien)} bien, falló: [bold]{escape(mal[0]['que'])}[/]")
            consola.print(Panel(escape(mal[0]["mensaje"]), border_style="red", expand=False))
            consola.print(f"[dim]  Los datos de esta semilla: {una['datos']}/  (pruébalo ahí a mano)[/]")
        else:
            consola.print(f"[green]✓ semilla {una['semilla']}[/] · {len(bien)} pruebas: " + "; ".join(escape(p["que"]) for p in bien))
    if resultado["ok"]:
        consola.print(f"[green bold]{resultado['mensaje']}[/]")


@app.command()
def revisar(
    ejercicio: Optional[str] = typer.Argument(None, help="04, find-pesados… (sin nada: el siguiente pendiente)"),
    semillas: Optional[str] = typer.Option(None, help="Las 3 semillas, separadas por coma (sin nada: 3 nuevas)"),
    todos: bool = typer.Option(False, "--todos", help="Revisa todos los de la semana abierta"),
) -> None:
    """Corre las pruebas de tu solución con 3 semillas y te dice qué salió y qué se esperaba."""
    lista_semillas = [int(s) for s in semillas.split(",")] if semillas else catalogo.semillas_nuevas(3)
    objetivos = acciones.de_la_semana() if todos else [elegir(ejercicio)]
    resultados = []
    for ej in objetivos:
        with consola.status(f"{ej.corto}…") as estado:
            resultado = acciones.revisar(ej, lista_semillas, avisar=lambda texto: estado.update(texto))
        _enseñar_revision(ej, resultado)
        resultados.append(resultado["ok"])
    if todos:
        consola.print(f"\n[bold]{sum(resultados)} de {len(resultados)} pasan.[/]")
    raise typer.Exit(0 if all(resultados) else 1)


# ---------------------------------------------------------------- inspeccionar

@app.command()
def inspeccionar(
    ejercicio: Optional[str] = typer.Argument(None, help="Sin nada: el siguiente pendiente que tenga preguntas"),
    semilla: Optional[int] = typer.Option(None, help="Sin nada: una semilla nueva"),
) -> None:
    """Mira los datos del ejercicio y contesta 2–3 preguntas con respuesta exacta (cambian con la semilla)."""
    ej = elegir(ejercicio, lambda e: bool(e.preguntas), "con preguntas ")
    try:
        with consola.status("preparando los datos…"):
            vuelta = acciones.Inspeccion(ej, semilla)
    except ValueError as error:
        consola.print(f"[yellow]{escape(str(error))}[/]")
        raise typer.Exit(1)
    consola.rule(f"[bold]Inspecciona[/] · {ej.corto} · semilla {vuelta.semilla}")
    consola.print(f"Abre otra terminal y párate en los datos:\n\n   [bold cyan]cd {vuelta.carpeta}[/]\n\n"
                  "Mira antes de contestar ([bold]ls[/], [bold]head[/], [bold]wc[/], [bold]find[/]…). "
                  "Tienes 2 intentos por pregunta.\n")
    for numero, pregunta in enumerate(vuelta.preguntas, 1):
        consola.print(f"[bold]{numero}.[/] {escape(pregunta['texto'])}")
        if pregunta["con"]:
            consola.print(f"   [dim]con: {escape(pregunta['con'])}[/]")
        while True:
            respuesta = vuelta.responder(pregunta["id"], _leer("   → "))
            if respuesta["acierto"]:
                consola.print("   [green]✓ exacto[/]")
                break
            if not respuesta["cerrada"]:
                consola.print("   [yellow]no. Vuelve a mirar los datos. ¿Estás en la carpeta de arriba? Revísalo con [bold]pwd[/].[/]")
                continue
            consola.print(f"   [red]✗ era:[/] [bold]{escape(respuesta['correcta'])}[/]")
            if respuesta["por_que"]:
                consola.print(f"   [dim]{escape(respuesta['por_que'])}[/]")
            break
    consola.print("\n[green]Todas bien.[/]" if vuelta.todas_bien else "\n[yellow]Vuelve a intentarlo otro día con otra semilla: las preguntas son las mismas, los números no.[/]")


# ---------------------------------------------------------------- predecir

@app.command()
def predecir(ejercicio: Optional[str] = typer.Argument(None, help="Sin nada: el siguiente pendiente con predicciones")) -> None:
    """Te muestra un comando, tapa la salida y la destapa cuando escribes la tuya. Guarda tu racha."""
    ej = elegir(ejercicio, lambda e: bool(e.predicciones), "con predicciones ")
    if not ej.predicciones:
        consola.print(f"[yellow]{ej.corto} no tiene predicciones.[/]")
        raise typer.Exit(1)
    consola.rule(f"[bold]Predice[/] · {ej.corto}")
    consola.print("Escribe lo que crees que imprime [bold]antes[/] de verlo. Los espacios de sobra no cuentan.\n")
    resultado = None
    for numero in range(1, len(ej.predicciones) + 1):
        salida = acciones.salida_prediccion(ej, numero)
        item = acciones.item_prediccion(ej, numero, salida)
        consola.print(f"[bold]{numero}/{item['total']}[/]" + (f"  [dim]{escape(item['contexto'])}[/]" if item["contexto"] else ""))
        consola.print(Syntax(item["codigo"], "bash", theme="ansi_dark", word_wrap=True, background_color="default"))
        if item["lineas"]:
            consola.print(f"   [dim]La salida tiene {item['lineas']} líneas: escribe una por una.[/]")
            mias = [_leer("   → ") for _ in range(item["lineas"])]
        else:
            mias = [_leer("   → ")]
        resultado = acciones.comprobar_prediccion(ej, numero, "\n".join(mias), salida)
        consola.print("   [green]✓ exacto[/]" if resultado["acierto"] else f"   [red]✗ salió:[/]\n{escape(resultado['salida'])}")
        if resultado["por_que"]:
            consola.print(f"   [dim]{escape(resultado['por_que'])}[/]")
        consola.print()
    consola.print(f"Racha: [bold]{resultado['racha']}[/] seguidas · mejor racha: {resultado['mejor_racha']} · "
                  f"en total {resultado['aciertos']} de {resultado['total']}.")


# ---------------------------------------------------------------- bitácora

@app.command()
def bitacora(
    texto: Optional[list[str]] = typer.Argument(None, help="Qué te costó, en una línea"),
    ejercicio: Optional[str] = typer.Option(None, "--ejercicio", "-e", help="Sin nada: el último que tocaste"),
) -> None:
    """Una línea de qué te costó hoy. Va a BITACORA.md, a progreso.sqlite y a taller/progreso.json."""
    linea = " ".join(texto or []).strip() or _leer("¿Qué te costó hoy? → ").strip()
    try:
        anotada = acciones.anotar_bitacora(linea, ejercicio)
    except ValueError as error:
        consola.print(f"[yellow]{escape(str(error))}[/]")
        raise typer.Exit(1)
    consola.print(f"[green]Anotado[/] en BITACORA.md ({anotada['fecha']}).")


# ---------------------------------------------------------------- datos, mundo y la página

@app.command()
def datos(
    ejercicio: str = typer.Argument(..., help="04, find-pesados…"),
    semilla: int = typer.Option(1, help="La semilla de los datos"),
    rehacer: bool = typer.Option(False, "--rehacer", help="Bórralos y vuélvelos a generar (si tu script movió o borró cosas)"),
) -> None:
    """Genera los datos de un ejercicio para una semilla y te dice dónde quedaron, para probar a mano."""
    ej = elegir(ejercicio)
    with consola.status("preparando…"):
        carpeta = catalogo.preparar(ej, semilla, rehacer=rehacer)
    consola.print(f"Datos de [bold]{ej.corto}[/] con semilla {semilla}" + (" (recién hechos)" if rehacer else "") +
                  f":\n\n   [bold cyan]cd {carpeta}[/]")


@app.command()
def mundo(rehacer: bool = typer.Option(False, "--rehacer", help="Bórralo y vuélvelo a generar")) -> None:
    """Genera mundo/: Alba en miniatura (publicaciones, logs del clasificador y videos de producto)."""
    if rehacer and MUNDO.exists():
        for hijo in MUNDO.iterdir():
            if hijo.name != "LEEME.md":
                shutil.rmtree(hijo) if hijo.is_dir() else hijo.unlink()
    asegurar_mundo()
    consola.print(f"[green]mundo/ listo.[/] Míralo: [bold]ls {rel(MUNDO)}[/]")


@app.command()
def ui(
    puerto: int = typer.Option(8765, help="El puerto local (si está ocupado, prueba los siguientes)"),
    sin_navegador: bool = typer.Option(False, "--sin-navegador", help="No abras el navegador; solo imprime la dirección"),
) -> None:
    """Abre Entreno en tu navegador: la semana, cada ejercicio y los botones de revisar, inspeccionar y predecir.

    Corre solo en tu máquina (127.0.0.1), sin internet. Ctrl+C para apagarla.
    """
    from .ui import servir

    if not revisar_herramientas():
        raise typer.Exit(1)
    asegurar_mundo()
    servir(puerto, abrir=not sin_navegador, avisar=lambda texto: consola.print(texto))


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
    semana = acciones.estado_semana()
    pred = semana["predicciones"]
    consola.print(f"Semana {SEMANA_ABIERTA}: {semana['pasados']} de {len(semana['ejercicios'])} ejercicios pasados · "
                  f"predicciones {pred['aciertos']}/{pred['total']}, racha {pred['racha']} (mejor {pred['mejor_racha']}).")
    consola.print(f"[dim]La vista por concepto {PROXIMA[0].lower() + PROXIMA[1:]}[/]")


if __name__ == "__main__":
    app()
