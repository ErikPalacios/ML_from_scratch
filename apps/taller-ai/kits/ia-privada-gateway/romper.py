"""Mete una falla en el gateway (config.yaml, cuota.env, webui.env o un motor), como lo haría alguien del despacho, y
reinicia lo que haga falta. Nunca toca tu código (pipeline/).

    python romper.py                       # una falla al azar, escondida (ronda Romper solo)
    python romper.py --mostrar             # al azar, y dice cuál fue (ronda Romper con ayuda; lo lee Claude)
    python romper.py --mostrar --falla X   # una falla concreta
    python romper.py --verificar           # ¿ya quedó? corre verificar.py; si todo pasa, dice cuál era y restaura
    python romper.py --revelar             # me rindo: explica la falla y restaura
    python romper.py --restaurar           # deshace la falla activa y deja todo sano

Antes de romper, todo tiene que pasar verificar.py. La falla activa se guarda como un hash en .taller/: ni tú ni
Claude la pueden leer ahí.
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
from mundo.comun import CONFIG, CUOTA_ENV, TALLER, WEBUI_ENV, editar_env, escribir_json, leer_json, maestra, motor_vivo  # noqa: E402

ESTADO_ROMPER = TALLER / "romper.json"
RESPALDO = TALLER / "respaldo"
ARCHIVOS = (CONFIG, CUOTA_ENV, WEBUI_ENV)


def respaldar() -> None:
    shutil.rmtree(RESPALDO, ignore_errors=True)
    RESPALDO.mkdir(parents=True)
    for f in ARCHIVOS:
        shutil.copy(f, RESPALDO / f.name)


def devolver() -> None:
    for f in ARCHIVOS:
        shutil.copy(RESPALDO / f.name, f)


def correr(*args: str, timeout: float = 600) -> str:
    r = subprocess.run([sys.executable, *args], cwd=RAIZ, capture_output=True, text=True, timeout=timeout)
    salida = (r.stdout.strip().splitlines() or [r.stderr.strip()[-200:] or "(sin salida)"])
    return salida[-1] if r.returncode == 0 else f"salió con código {r.returncode}: {salida[-1]}"


def reiniciar_gateway() -> None:
    """Lo que hace el despacho después de cambiar config.yaml: reiniciar el servicio (≈ 1 min)."""
    print("  el despacho reinicia el gateway: python mundo/gateway.py arrancar (≈ 1 min)", flush=True)
    print("  " + correr("mundo/gateway.py", "arrancar"))


def aplicar_claves() -> None:
    print("  y corre python pipeline/claves.py", flush=True)
    print("  " + correr("pipeline/claves.py"))


def editar_config(fn) -> None:
    s = CONFIG.read_text()
    s2 = fn(s)
    if s2 == s:
        raise SystemExit("no pude cambiar config.yaml: ¿tiene las secciones del paso 2?")
    CONFIG.write_text(s2)


# ---------------------------------------------------------------- las fallas
def cuota_ficha(_e: dict) -> None:
    editar_env("TPM_PERSONA", "936", CUOTA_ENV)
    aplicar_claves()


def respaldo_internet(_e: dict) -> None:
    def fn(s: str) -> str:
        s = s.replace("router_settings:", "  - model_name: chat-nube                      # «por si se cae todo»\n"
                                          "    litellm_params: {model: openai/gpt-4.1-mini, api_key: os.environ/OPENAI_API_KEY}\n\nrouter_settings:", 1)
        return re.sub(r'(fallbacks:\s*\[\{\s*"chat-grande":\s*\[)"chat-chico"', r'\1"chat-chico", "chat-nube"', s, count=1)
    editar_config(fn)
    reiniciar_gateway()


def maestra_webui(_e: dict) -> None:
    editar_env("OPENAI_API_KEY", maestra(), WEBUI_ENV)


def copia_caida(_e: dict) -> None:
    print("  el TI reinició la L40S de copia-3 para actualizar el driver: python mundo/motores.py parar copia-3", flush=True)
    print("  " + correr("mundo/motores.py", "parar", "copia-3"))


def registro_texto(_e: dict) -> None:
    def fn(s: str) -> str:
        s = re.sub(r"^\s*turn_off_message_logging:.*\n", "", s, count=1, flags=re.M)
        return s.replace("general_settings:", "general_settings:\n  store_prompts_in_spend_logs: true             # para depurar «solo esta semana»", 1)
    editar_config(fn)
    reiniciar_gateway()


def timeout_corto(_e: dict) -> None:
    editar_config(lambda s: re.sub(r"(request_timeout:\s*)\d+", r"\g<1>10", s, count=1))
    reiniciar_gateway()


ARRANCAR = "<code>python mundo/gateway.py arrancar</code>"
FALLAS = {
    "cuota-de-la-ficha": dict(
        tipo="config", titulo="Ninguna abogada puede preguntar nada: todo recibe 429", aplicar=cuota_ficha,
        historia="Alguien comparó cuota.env con la ficha del despacho, vio que la ficha dice «≈ 936 tokens/min por persona», lo corrigió («19,500 está 20 veces más alto») y corrió pipeline/claves.py.",
        explica="cuota.env quedó con TPM_PERSONA=936 y el presupuesto «abogada» con tpm_limit 936. En LiteLLM el tpm_limit es una ventana de 1 minuto que revisa la pregunta ANTES de mandarla: una pregunta del despacho son ≈ 6,500 tokens, así que no cabe nunca. Cada abogada recibe 429 desde la primera, aunque diga «Remaining: 936». Se ve con python verificar.py cuota. Arreglo: TPM_PERSONA=19500 (la cubeta de 3) y python pipeline/claves.py. Los 936 de la ficha son el promedio sostenido: van en el presupuesto por hora (TOKENS_HORA=56160), no en la ventana de un minuto."),
    "respaldo-a-internet": dict(
        tipo="config", titulo="Todo funciona, y el gateway ya sabe cómo mandar expedientes a internet", aplicar=respaldo_internet,
        historia="Después de un susto (se cayeron las 3 copias un viernes), alguien agregó a config.yaml «un respaldo en la nube, por si se cae todo» y reinició el gateway. Nadie lo notó: todo contesta igual.",
        explica="config.yaml quedó con un modelo chat-nube (openai/gpt-4.1-mini) y el respaldo de chat-grande va a chat-chico y luego a chat-nube. Hoy no pasa nada (ni siquiera hay llave de OpenAI), pero el día que fallen las copias y el chico, las preguntas, con sus expedientes, salen a una API pública: justo lo que el despacho prometió que no pasa. Se ve con python verificar.py config. Arreglo: quitar chat-nube del model_list y del respaldo, y " + ARRANCAR + ". El respaldo es otro modelo local; si no hay, un 503 con un mensaje claro."),
    "maestra-en-webui": dict(
        tipo="config", titulo="Open WebUI funciona perfecto… con la llave de todo", aplicar=maestra_webui,
        historia="Open WebUI mostraba «no autorizado» al elegir un modelo nuevo; para salir del paso, alguien pegó en webui.env «la clave que sí funciona», la de gateway.env.",
        explica="webui.env quedó con la clave maestra. Open WebUI contesta igual, pero ahora cualquiera que lea su configuración (o un respaldo de ella) puede crear claves, borrar presupuestos y leer el registro del gateway. Se ve con python verificar.py claves. Arreglo: python pipeline/claves.py (vuelve a escribir webui.env con la clave «open-webui»), y si una clave maestra se filtró de verdad, se cambia LITELLM_MASTER_KEY. Cada app con su clave virtual, con solo sus modelos."),
    "copia-caida": dict(
        tipo="infra", titulo="Nadie se queja, y el despacho tiene una L40S menos", aplicar=copia_caida,
        historia="El TI reinició la L40S de copia-3 para actualizar el driver y se fue a comer. El servicio de vLLM de esa tarjeta no volvió a arrancar.",
        explica="copia-3 está caída (python mundo/motores.py estado). Las preguntas siguen contestando: el gateway reintenta en otra copia y, tras varias fallas, saca a copia-3 de la rotación 30 s, una y otra vez. Nada da error; en la hora pico, 2 copias no alcanzan (≈ 533 preguntas/h contra 750) y el TTFT sube. Se ve con python verificar.py copias (/health del gateway: una enferma). Arreglo: python mundo/motores.py arrancar. Que el gateway esconda la falla es bueno para el abogado y malo si nadie mira /health: por eso va en el tablero."),
    "registro-con-texto": dict(
        tipo="config", titulo="El registro del gateway ahora es una copia de los expedientes", aplicar=registro_texto,
        historia="Para depurar una queja («el asistente contestó cualquier cosa»), alguien prendió en config.yaml que el registro guarde las preguntas, «solo esta semana», y quitó la línea que apagaba los mensajes. Reinició el gateway.",
        explica="config.yaml quedó con store_prompts_in_spend_logs: true y sin turn_off_message_logging. Cada fila de /spend/logs (90 días en Postgres, con respaldos) guarda ahora el texto de la pregunta: fragmentos de expedientes en una base que no se cifró ni se pensó para eso. Se ve con python verificar.py registro (la marca de la pregunta aparece en el registro) y config. Arreglo: quitar store_prompts_in_spend_logs, turn_off_message_logging: true de vuelta y " + ARRANCAR + ". Para depurar, el call id de la queja y los números de la fila, no el texto."),
    "timeout-corto": dict(
        tipo="config", titulo="Las respuestas cortas salen bien y las largas fallan después de un minuto", aplicar=timeout_corto,
        historia="Leyendo config.yaml, alguien vio «request_timeout: 300» y pensó que 5 minutos es absurdo para una API web. Lo bajó a 10 s y reinició el gateway.",
        explica="config.yaml quedó con request_timeout: 10. Una respuesta del despacho de 500 tokens tarda más que eso (≈ 27 s en la hora pico): a los 10 s el gateway la corta, la reintenta 2 veces (otros 20 s), la manda al respaldo, que también se corta, y al final contesta 408, después de ≈ 1 minuto. Las respuestas cortas siguen saliendo bien, así que nadie ve un patrón. Se ve con python verificar.py config y con python mundo/preguntar.py ana 1 --salida 500. Arreglo: request_timeout: 300 de vuelta y " + ARRANCAR + ". El timeout de un LLM es varias veces la respuesta más larga que esperas, no el de una API web."),
}


# ---------------------------------------------------------------- comandos
def h(sal: str, falla: str) -> str:
    return hashlib.sha256(f"{sal}|{falla}".encode()).hexdigest()


def activa(e: dict) -> str | None:
    return next((f for f in FALLAS if h(e["sal"], f) == e["hash"]), None) if e else None


def verificar(silencio: bool = True) -> list[str]:
    import verificar as v

    r = v.correr(list(v.CHECKS), silencio=silencio)
    return [k for k, (ok, _) in r.items() if not ok]


def romper(mostrar: bool, cual: str | None) -> None:
    if leer_json(ESTADO_ROMPER):
        sys.exit("✗ ya hay una falla activa: python romper.py --verificar (o --restaurar)")
    if cual and cual not in FALLAS:
        sys.exit(f"✗ no existe la falla «{cual}». Hay: {', '.join(FALLAS)}")
    print("  revisando que todo esté sano (≈ 1 min)…", flush=True)
    malos = verificar()
    if malos:
        sys.exit(f"✗ antes de romper, todo tiene que pasar verificar.py (falla: {', '.join(malos)})")
    falla = cual or secrets.choice(list(FALLAS))
    e = {"sal": secrets.token_hex(8), "inicio": datetime.now(timezone.utc).isoformat(), "mostrada": mostrar}
    e["hash"] = h(e["sal"], falla)
    f = FALLAS[falla]
    print("  rompiendo…", flush=True)
    respaldar()
    escribir_json(ESTADO_ROMPER, e)
    f["aplicar"](e)
    if mostrar:
        print(f"\n[solo para Claude] falla: {falla} · tipo: {f['tipo']} · {f['titulo']}\n  {f['explica']}\n")
    print(f"⚠ Historia: {f['historia']}")
    print(f"\nEmpezó: {datetime.now():%H:%M}. Tu turno: python verificar.py, y a diagnosticar.")


def cerrar(e: dict, falla: str, como: str) -> None:
    f = FALLAS[falla]
    if como != "Restaurada":  # arreglada o revelada: queda en taller/progreso.json con su tiempo, para tu tablero
        from taller.registro import anotar_falla

        anotar_falla(falla, e["inicio"], e.get("mostrada", False), rendido=como == "Revelada")
    minutos = (datetime.now(timezone.utc) - datetime.fromisoformat(e["inicio"])).total_seconds() / 60
    print(f"{como}: era «{falla}» · {f['titulo']} · {minutos:.0f} min\n  {f['explica']}")
    print("  restaurando…", flush=True)
    cambio_config = CONFIG.read_text() != (RESPALDO / CONFIG.name).read_text()
    cambio_cuota = CUOTA_ENV.read_text() != (RESPALDO / CUOTA_ENV.name).read_text()
    devolver()
    ESTADO_ROMPER.unlink()
    shutil.rmtree(RESPALDO, ignore_errors=True)
    if not all(motor_vivo(n) for n in ("copia-1", "copia-2", "copia-3", "chico")):
        print("  " + correr("mundo/motores.py", "arrancar"))
    if cambio_config:
        reiniciar_gateway()
    if cambio_cuota or falla == "maestra-en-webui":
        aplicar_claves()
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
        malos = verificar(silencio=False)
        if malos:
            sys.exit(f"\n✗ todavía no: {len(malos)} check(s) sin pasar")
        print()
        return cerrar(e, falla, "✓ arreglado")
    cerrar(e, falla, "Revelada" if a.revelar else "Restaurada")


if __name__ == "__main__":
    main()
