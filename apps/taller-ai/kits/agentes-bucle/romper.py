"""Mete una falla en la configuración (agente.env, servidor.env o servir.sh) y, si hace falta, reinicia el servidor,
como lo haría alguien de la empresa. Nunca toca tu código (pipeline/).

    python3 romper.py                       # una falla al azar, escondida (ronda Romper solo)
    python3 romper.py --mostrar             # al azar, y dice cuál fue (ronda Romper con ayuda; lo lee Claude)
    python3 romper.py --mostrar --falla X   # una falla concreta
    python3 romper.py --verificar           # ¿ya quedó? corre verificar.py; si todo pasa, dice cuál era y restaura
    python3 romper.py --revelar             # me rindo: explica la falla y restaura
    python3 romper.py --restaurar           # deshace la falla activa y deja todo sano

Antes de romper, todo tiene que pasar verificar.py con el 4B arriba (python3 mundo/servidor.py arrancar).
La falla activa se guarda como un hash en .taller/: ni tú ni Claude la pueden leer ahí.
"""
from __future__ import annotations

import argparse
import hashlib
import re
import secrets
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

RAIZ = Path(__file__).resolve().parent
sys.path.insert(0, str(RAIZ))
from mundo.comun import AGENTE_ENV, ENV, TALLER, editar_env, escribir_json, leer_json  # noqa: E402

SERVIR = RAIZ / "servir.sh"
ESTADO_ROMPER = TALLER / "romper.json"
RESPALDO = TALLER / "respaldo"
ARCHIVOS = [ENV, SERVIR, AGENTE_ENV]
# Lo que verifica romper.py antes y después: todo menos la medición (que no cambia con una falla y tarda en hacerse)
CHECKS = ["mundo", "servidor", "a-mano", "api", "validar", "ids", "crudo", "tope", "real"]


def respaldar() -> None:
    shutil.rmtree(RESPALDO, ignore_errors=True)
    RESPALDO.mkdir(parents=True)
    for f in ARCHIVOS:
        shutil.copy(f, RESPALDO / f.name)


def devolver() -> None:
    for f in ARCHIVOS:
        shutil.copy(RESPALDO / f.name, f)


def reiniciar() -> None:
    """Lo que hace la empresa después de cambiar cómo se sirve el modelo: reiniciar el servicio (el 4B)."""
    print("  la empresa reinicia el servidor: python3 mundo/servidor.py arrancar")
    r = subprocess.run([sys.executable, "mundo/servidor.py", "arrancar"], cwd=RAIZ, capture_output=True, text=True, timeout=200)
    print("  " + (r.stdout.strip().splitlines() or ["(sin salida)"])[-1] if r.returncode == 0 else f"  salió con código {r.returncode}")


def editar_servir(fn) -> None:
    """Cambia el comando de servir.sh (las líneas con «\\» al final se juntan en una)."""
    s = SERVIR.read_text()
    i = s.find("exec llama-server")
    if i < 0:
        raise SystemExit("no pude cambiar servir.sh: no encuentro `exec llama-server …`")
    cmd = re.sub(r"[ \t]{2,}", " ", s[i:].replace("\\\n", " "))      # solo el comando, en una línea; los comentarios no
    cmd2 = fn(cmd)
    if cmd2 == cmd:
        raise SystemExit("no pude cambiar servir.sh: ¿tiene `exec llama-server …` con --jinja y --reasoning?")
    SERVIR.write_text(s[:i] + cmd2)


# ---------------------------------------------------------------- las fallas
def razonamiento(_e: dict) -> None:
    editar_servir(lambda s: re.sub(r"\s+--reasoning\s+(\"[^\"]*\"|\S+)", "", s, count=1))
    reiniciar()


def sin_jinja(_e: dict) -> None:
    editar_servir(lambda s: re.sub(r"\s--jinja\b", " --no-jinja", s, count=1))
    reiniciar()


def max_tokens(_e: dict) -> None:
    editar_env("MAX_TOKENS", "20", AGENTE_ENV)


def sin_tope(_e: dict) -> None:
    editar_env("TOPE_PASOS", "500", AGENTE_ENV)


def required(_e: dict) -> None:
    editar_env("TOOL_CHOICE", "required", AGENTE_ENV)


def contexto(_e: dict) -> None:
    editar_env("CONTEXTO", "768", ENV)
    reiniciar()


ARRANCAR = "python3 mundo/servidor.py arrancar"
FALLAS = {
    "razonamiento-prendido": dict(
        tipo="infra", titulo="El agente se volvió lento y nadie cambió el código", aplicar=razonamiento,
        historia="Para «limpiar», alguien quitó de servir.sh las opciones que «ya vienen por omisión» y reinició el servidor. El agente sigue contestando bien, pero cada turno tarda varias veces más.",
        explica="servir.sh quedó sin --reasoning off, y por omisión es auto: Qwen3 vuelve a «pensar» antes de cada respuesta. Escribe un borrador de razonamiento (reasoning_content, en inglés) que nadie lee antes de cada tool call: la misma tool call pasa de ≈ 26 tokens de salida a ≈ 150, y cada vuelta del bucle tarda varias veces más. Se ve con python3 verificar.py servidor (el modelo razonó) y con la respuesta cruda de curl. Arreglo: --reasoning \"$RAZONAMIENTO\" de vuelta en servir.sh y " + ARRANCAR + ". Lo que viene por omisión cambia entre versiones: lo que importa se escribe."),
    "sin-jinja": dict(
        tipo="infra", titulo="Todas las preguntas contestan «no puedo consultar tu información»", aplicar=sin_jinja,
        historia="Un tutorial decía que --no-jinja «arranca más rápido y usa menos memoria». Alguien lo cambió en servir.sh y reinició el servidor.",
        explica="servir.sh quedó con --no-jinja: llama-server ya no usa la plantilla de chat del GGUF. Una petición con tools da HTTP 500 «tools param requires --jinja flag», así que cada turno termina en error_modelo y el cliente lee SIN_SERVICIO. Y sin tools (el modo a mano) el modelo escribe un bloque <think> en inglés dentro del texto antes de la papeleta (≈ 130 tokens de salida en vez de ≈ 26): lo que apagaba el razonamiento vivía en la plantilla. Se ve con python3 verificar.py servidor (HTTP 500) y a-mano. Arreglo: --jinja de vuelta en servir.sh y " + ARRANCAR + ". La plantilla es la que escribe las tools en el prompt, y con ella llama-server sabe leer las <tool_call> de la respuesta."),
    "max-tokens-bajo": dict(
        tipo="config", titulo="El agente dice «no pude terminar» a todo lo que pide un pedido", aplicar=max_tokens,
        historia="Para que las respuestas salieran «más cortas y baratas», alguien bajó MAX_TOKENS en agente.env a 20.",
        explica="agente.env quedó con MAX_TOKENS=20. Una tool call de get_order son ≈ 26 tokens: el modelo se corta a la mitad de los argumentos y llama-server devuelve finish_reason «length» con tool_calls cuyos arguments vienen a medias ('{\"order_id\": \"A-1'): aquí sí sale JSON roto del modelo de verdad. Tu bucle no ejecuta nada (bien) y dice «no terminé». Los saludos siguen bien porque caben en 20 tokens. Se ve con python3 verificar.py real y python3 pipeline/turno.py --temp 0 \"¿Qué trae mi pedido A-1003?\". Arreglo: MAX_TOKENS=512 en agente.env. max_tokens no es «respuestas más cortas»: es un tope que corta, también a la mitad de una tool call."),
    "sin-tope": dict(
        tipo="config", titulo="Una conversación hizo 500 llamadas al modelo", aplicar=sin_tope,
        historia="Un cliente se quejó de que «el agente no terminaba de revisar». Para «darle más tiempo», alguien subió TOPE_PASOS en agente.env a 500.",
        explica="agente.env quedó con TOPE_PASOS=500. Con un modelo que repite la misma llamada (el guion del ciclo), tu bucle hace 500 llamadas antes de parar: cada una reenvía toda la conversación, cada vez más larga. Con el 4B real, cada vuelta suma ≈ 210 tokens: hacia la vuelta 37 la conversación ya no cabe en los 8,192 de contexto y el turno acaba en error del servidor, tras ≈ 160,000 tokens de entrada para nada. Se ve con python3 verificar.py tope. Arreglo: TOPE_PASOS=6 (como mucho 12, el del caso) en agente.env. Un tope alto no le da «más tiempo» al agente: le deja gastar más cuando está atorado."),
    "tool-choice-required": dict(
        tipo="config", titulo="El agente ya no saluda: a «hola» le contesta con una consulta", aplicar=required,
        historia="Como el modelo «contestaba de memoria» las políticas, alguien puso TOOL_CHOICE=required en agente.env «para que siempre consulte».",
        explica="agente.env quedó con TOOL_CHOICE=required. Con llama-server 1.2.0 eso obliga a llamar una tool en CADA llamada: «Hola, buenas tardes» dispara una tool, y como la respuesta final también es una llamada al modelo, el bucle no puede terminar bien: «hola» acaba en el tope después de 6 búsquedas, y la respuesta a un pedido se queda escribiendo hasta max_tokens. En la medición de esta estación, con required el 4B llamó en 9 de las 10 peticiones que no necesitaban una tool. Se ve con python3 verificar.py real. Arreglo: TOOL_CHOICE=auto en agente.env. required sirve para UNA llamada que sabes que tiene que ser una tool, no para todo el turno; lo de contestar de memoria se arregla con el prompt, la descripción de las tools y el examen."),
    "contexto-chico": dict(
        tipo="infra", titulo="Las respuestas salen cortadas a la mitad, o el agente «no puede consultar»", aplicar=contexto,
        historia="Para ahorrar memoria, alguien bajó CONTEXTO en servidor.env a 768 tokens: «el agente solo manda preguntas cortas». Y reinició el servidor.",
        explica="servidor.env quedó con CONTEXTO=768. La primera llamada cabe (≈ 515 tokens: las reglas, las 2 tools y la pregunta), pero la segunda lleva además la tool call y su resultado: con un pedido de un artículo apenas cabe y la respuesta se corta al llenarse el contexto (finish_reason «length»); con uno de dos artículos (el A-1015) ya no cabe y llama-server contesta HTTP 400 («request (806 tokens) exceeds the available context size (768 tokens)»). Tu bucle lo dice honesto en los dos casos. Se ve con python3 verificar.py servidor (contexto de 768) y real. Arreglo: CONTEXTO=8192 en servidor.env y " + ARRANCAR + ". Cada vuelta del bucle reenvía todo: el contexto se cuenta con la llamada más larga del turno, no con la pregunta."),
}


# ---------------------------------------------------------------- comandos
def h(sal: str, falla: str) -> str:
    return hashlib.sha256(f"{sal}|{falla}".encode()).hexdigest()


def activa(e: dict) -> str | None:
    return next((f for f in FALLAS if h(e["sal"], f) == e["hash"]), None) if e else None


def verificar(silencio: bool = True) -> list[str]:
    import verificar as v

    r = v.correr(CHECKS, silencio=silencio)
    return [k for k, (ok, _) in r.items() if not ok]


def romper(mostrar: bool, cual: str | None) -> None:
    if leer_json(ESTADO_ROMPER):
        sys.exit("✗ ya hay una falla activa: python3 romper.py --verificar (o --restaurar)")
    if cual and cual not in FALLAS:
        sys.exit(f"✗ no existe la falla «{cual}». Hay: {', '.join(FALLAS)}")
    print("  revisando que todo esté sano (≈ 30 s)…")
    malos = verificar()
    if malos:
        sys.exit(f"✗ antes de romper, todo tiene que pasar verificar.py con el 4B arriba (falla: {', '.join(malos)})")
    falla = cual or secrets.choice(list(FALLAS))
    e = {"sal": secrets.token_hex(8), "inicio": datetime.now(timezone.utc).isoformat(), "mostrada": mostrar}
    e["hash"] = h(e["sal"], falla)
    f = FALLAS[falla]
    print("  rompiendo…")
    respaldar()
    escribir_json(ESTADO_ROMPER, e)
    f["aplicar"](e)
    if mostrar:
        print(f"\n[solo para Claude] falla: {falla} · tipo: {f['tipo']} · {f['titulo']}\n  {f['explica']}\n")
    print(f"⚠ Historia: {f['historia']}")
    print(f"\nEmpezó: {datetime.now():%H:%M}. Tu turno: python3 verificar.py, y a diagnosticar.")


def cerrar(e: dict, falla: str, como: str) -> None:
    f = FALLAS[falla]
    if como != "Restaurada":  # arreglada o revelada: queda en taller/progreso.json con su tiempo, para tu tablero
        from taller.registro import anotar_falla

        anotar_falla(falla, e["inicio"], e.get("mostrada", False), rendido=como == "Revelada")
    minutos = (datetime.now(timezone.utc) - datetime.fromisoformat(e["inicio"])).total_seconds() / 60
    print(f"{como}: era «{falla}» · {f['titulo']} · {minutos:.0f} min\n  {f['explica']}")
    print("  restaurando…")
    cambio_servidor = any((RESPALDO / x.name).read_text() != x.read_text() for x in (ENV, SERVIR))
    devolver()
    ESTADO_ROMPER.unlink()
    shutil.rmtree(RESPALDO, ignore_errors=True)
    if cambio_servidor or f["aplicar"] in (razonamiento, sin_jinja, contexto):
        reiniciar()
    malos = verificar()
    print("✓ listo para otra falla" if not malos else f"⚠ después de restaurar falla: {', '.join(malos)} (corre verificar.py)")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--mostrar", action="store_true")
    ap.add_argument("--falla")
    g = ap.add_mutually_exclusive_group()
    g.add_argument("--verificar", action="store_true")
    g.add_argument("--revelar", action="store_true")
    g.add_argument("--restaurar", action="store_true")
    a = ap.parse_args()
    e = leer_json(ESTADO_ROMPER)
    if not (a.verificar or a.revelar or a.restaurar):
        return romper(a.mostrar, a.falla)
    falla = activa(e)
    if not falla:
        sys.exit("No hay ninguna falla activa.")
    if a.verificar:
        import verificar as v

        r = v.correr(CHECKS)
        malos = [k for k, (ok, _) in r.items() if not ok]
        if malos:
            sys.exit(f"\n✗ todavía no: {len(malos)} check(s) sin pasar")
        print()
        return cerrar(e, falla, "✓ arreglado")
    cerrar(e, falla, "Revelada" if a.revelar else "Restaurada")


if __name__ == "__main__":
    main()
