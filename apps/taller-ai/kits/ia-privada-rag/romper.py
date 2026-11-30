"""Mete una falla en el despacho (gateway.env, motores.env, rag.env o la clave de tu RAG en el gateway), como lo haría
alguien del despacho, y reinicia lo que haga falta. Nunca toca tu código (pipeline/) ni gateway.yaml.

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
import secrets
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

RAIZ = Path(__file__).resolve().parent
sys.path.insert(0, str(RAIZ))
from mundo.comun import (GATEWAY_ENV, MOTORES_ENV, RAG_ENV, TALLER, editar_env, escribir_json, gw, leer_env, leer_json, maestra,  # noqa: E402
                         mensaje)

ESTADO_ROMPER = TALLER / "romper.json"
RESPALDO = TALLER / "respaldo"
ARCHIVOS = (GATEWAY_ENV, MOTORES_ENV, RAG_ENV)


def respaldar() -> None:
    shutil.rmtree(RESPALDO, ignore_errors=True)
    RESPALDO.mkdir(parents=True)
    for f in ARCHIVOS:
        shutil.copy(f, RESPALDO / f.name)


def cambiado(f: Path) -> bool:
    return f.read_text() != (RESPALDO / f.name).read_text()


def devolver() -> None:
    for f in ARCHIVOS:
        shutil.copy(RESPALDO / f.name, f)


def correr(*args: str, timeout: float = 600) -> str:
    r = subprocess.run([sys.executable, *args], cwd=RAIZ, capture_output=True, text=True, timeout=timeout)
    salida = (r.stdout.strip().splitlines() or [r.stderr.strip()[-200:] or "(sin salida)"])
    return salida[-1] if r.returncode == 0 else f"salió con código {r.returncode}: {salida[-1]}"


def reiniciar_gateway() -> None:
    """Lo que hace el despacho después de cambiar gateway.env: reiniciar el servicio (≈ 1 min)."""
    print("  el despacho reinicia el gateway: python mundo/gateway.py arrancar (≈ 1 min)", flush=True)
    print("  " + correr("mundo/gateway.py", "arrancar"))


def reiniciar_motor(n: str) -> None:
    print(f"  y reinicia el motor {n}: python mundo/motores.py parar {n} && python mundo/motores.py arrancar {n}", flush=True)
    correr("mundo/motores.py", "parar", n)
    print("  " + correr("mundo/motores.py", "arrancar", n))


# ---------------------------------------------------------------- las fallas
def mapa_de_precios(_e: dict) -> None:
    editar_env("LITELLM_LOCAL_MODEL_COST_MAP", None, GATEWAY_ENV)
    editar_env("LITELLM_OFFLINE_MODE", None, GATEWAY_ENV)
    reiniciar_gateway()


def motor_a_la_red(_e: dict) -> None:
    editar_env("HOST", "0.0.0.0", MOTORES_ENV)
    reiniciar_motor("grande")
    reiniciar_motor("chico")


def app_con_la_maestra(_e: dict) -> None:
    editar_env("CLAVE", maestra(), RAG_ENV)


def respaldo_sin_permiso(_e: dict) -> None:
    k = leer_env(RAG_ENV).get("CLAVE", "")
    print("  en la interfaz del gateway: /key/update de la clave «rag» con models: [chat-grande]", flush=True)
    st, d, _ = gw("/key/update", {"key": k, "models": ["chat-grande"]}, maestra())
    if st != 200:
        raise SystemExit(f"no pude cambiar la clave «rag» ({st}): {mensaje(d)}")


def contexto_del_respaldo(_e: dict) -> None:
    editar_env("CHICO_CONTEXTO", "1024", MOTORES_ENV)
    reiniciar_motor("chico")


def razonamiento_prendido(_e: dict) -> None:
    editar_env("GRANDE_RAZONAMIENTO", "on", MOTORES_ENV)
    reiniciar_motor("grande")


ARRANCAR = "<code>python mundo/gateway.py arrancar</code>"
FALLAS = {
    "mapa-de-precios": dict(
        tipo="entorno", titulo="Todo contesta igual, y el gateway intenta salir a internet cada vez que arranca", aplicar=mapa_de_precios,
        historia="Revisando gateway.env, alguien vio dos variables «que no hacen nada» (el gateway contestaba igual sin ellas en su laptop), las borró para dejarlo limpio y reinició el gateway.",
        explica="gateway.env quedó sin LITELLM_LOCAL_MODEL_COST_MAP ni LITELLM_OFFLINE_MODE. Sin ellas, LiteLLM intenta bajar de GitHub su tabla de precios de modelos cada vez que arranca: tres intentos y luego usa la copia del paquete. Lo hace con un cliente en Rust que no pasa por el módulo socket de Python: el registro de Python de la zona (.taller/salidas.log) queda vacío. Lo cortó la pared (sandbox-exec), y quedó en dos lugares: el log del gateway («Failed to fetch remote model cost map … dns error») y el registro del sistema (Python con el pid del gateway, deny network-outbound /private/var/run/mDNSResponder). Se ve con python verificar.py entorno salidas. Arreglo: las dos variables de vuelta en gateway.env y " + ARRANCAR + ". Que la pared lo corte no basta: un gateway bien configurado no lo intenta, y el día que alguien abra un hueco en el firewall, sale."),
    "motor-a-la-red": dict(
        tipo="infra", titulo="Todo funciona, y los motores contestan a cualquiera en la red del despacho", aplicar=motor_a_la_red,
        historia="El equipo de datos quería probar el modelo desde su laptop; alguien cambió HOST en motores.env «para que se vea en la red» y reinició los motores.",
        explica="motores.env quedó con HOST=0.0.0.0: los dos llama-server escuchan en todas las interfaces (lsof dice *:8101 y *:8104). Nada falla: el gateway y tu RAG siguen hablando por 127.0.0.1. Pero cualquiera en la red del despacho le pregunta directo al motor, sin el gateway: sin clave de app, sin cuota, sin respaldo y sin registro (la clave de los motores se comparte en un chat y listo). La pared de salida no ayuda: corta lo que sale, no lo que entra. Se ve con python verificar.py salidas o python pipeline/inventario.py. Arreglo: HOST=127.0.0.1 en motores.env y reiniciar los motores (python mundo/motores.py parar grande, arrancar grande, y lo mismo con chico). En el despacho: la IP de la zona de servicio y un firewall que solo deja entrar al gateway."),
    "app-con-la-maestra": dict(
        tipo="config", titulo="Tu RAG contesta perfecto… con la llave de todo el gateway", aplicar=app_con_la_maestra,
        historia="Después de un cambio, la API daba 401; para salir del paso, alguien pegó en rag.env «la clave que sí funciona», la de gateway.env.",
        explica="rag.env quedó con la clave maestra. La API contesta igual (la maestra puede todo), pero ahora cualquiera que lea la configuración de la API, o un respaldo de ella, crea claves, borra presupuestos y lee el registro del gateway; y el registro ya no dice que fue el RAG (sin la clave «rag», sin su cuota). Se ve con python verificar.py claves. Arreglo: python pipeline/claves.py (vuelve a escribir rag.env con la clave «rag»), y si la maestra se filtró de verdad, se cambia LITELLM_MASTER_KEY. Cada app con su clave virtual, con solo sus modelos."),
    "respaldo-sin-permiso": dict(
        tipo="config", titulo="Todo contesta, hasta el día que se cae el motor grande", aplicar=respaldo_sin_permiso,
        historia="En la revisión de seguridad alguien aplicó «mínimo privilegio»: el RAG pide chat-grande, así que su clave solo debería poder chat-grande. Lo cambió en la interfaz del gateway.",
        explica="La clave «rag» quedó con models: [chat-grande]. Mientras el grande esté arriba no pasa nada. Cuando se cae, el gateway busca el respaldo (chat-chico), ve que esta clave no lo puede usar y se lo salta: la pregunta falla aunque el chico esté sano. El respaldo de un modelo es parte de lo que la app necesita. Se ve con python verificar.py claves respaldo (un prompt directo a chat-chico con la clave «rag» recibe 403; y con el grande caído, la API cierra con error y el gateway explica «Fallback to chat-chico was skipped because the caller is not authorized to call it»). Arreglo: python pipeline/claves.py (vuelve a poner los dos modelos en la clave). Mínimo privilegio, sí: el mínimo incluye el respaldo."),
    "contexto-del-respaldo": dict(
        tipo="infra", titulo="El respaldo contesta las preguntas cortas y truena con las largas", aplicar=contexto_del_respaldo,
        historia="Para que el motor chico ocupe menos memoria («casi nunca contesta»), alguien le bajó el contexto a 1,024 tokens en motores.env y lo reinició.",
        explica="motores.env quedó con CHICO_CONTEXTO=1024, y el gateway sigue anunciando chat-chico con max_input_tokens 8192. Tu cliente arma el prompt con la ventana que anuncia el gateway (la menor de chat-grande y su respaldo: 8,192), así que cuando el grande se cae, todo prompt de más de 1,024 tokens revienta en el chico. Hoy muchas preguntas del RAG caben (≈ 800 a 1,000 tokens) y otras no (hasta ≈ 1,450): nadie ve un patrón. Se ve con python verificar.py respaldo (el /props del chico dice 1,024 y un prompt de ≈ 1,400 tokens directo a chat-chico falla). Arreglo: CHICO_CONTEXTO=8192 de vuelta y reiniciar el chico; si de verdad se quiere un contexto menor, se baja también max_input_tokens de chat-chico en gateway.yaml, y tu cliente usará la menor para todos."),
    "razonamiento-prendido": dict(
        tipo="infra", titulo="Las respuestas tardan el doble y a veces llegan cortadas y sin citas", aplicar=razonamiento_prendido,
        historia="Alguien leyó que Qwen3 contesta mejor «pensando» y prendió el razonamiento del motor grande en motores.env. Lo reinició.",
        explica="motores.env quedó con GRANDE_RAZONAMIENTO=on. Qwen3 escribe primero su razonamiento (llama-server lo manda aparte, en reasoning_content, y tu API no lo muestra) y después la respuesta; los dos salen del mismo max_tokens (256). En unas preguntas piensa ≈ 130 tokens y contesta; en otras se acaba el presupuesto pensando: la respuesta llega a la mitad, sin citas (fin=length). Y el primer token visible tarda el doble. Se ve con python verificar.py api (los tokens generados no cuadran con la respuesta que llegó). Arreglo: GRANDE_RAZONAMIENTO=off y reiniciar el grande. El despacho lo apaga (la ficha: enable_thinking=false) por esto: tokens y segundos que nadie lee."),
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
    gw_cambio, ahora, antes = cambiado(GATEWAY_ENV), leer_env(MOTORES_ENV), leer_env(RESPALDO / MOTORES_ENV.name)
    if como == "✓ arreglado":   # tu arreglo ya pasó verificar.py: se queda (devolver la copia de antes lo desharía,
        gw_cambio, ahora = False, antes   # p. ej. una clave «rag» rotada volvería a la vieja, que ya no existe)
    else:
        devolver()
    ESTADO_ROMPER.unlink()
    shutil.rmtree(RESPALDO, ignore_errors=True)
    for n in ("grande", "chico"):   # solo el motor cuya configuración cambió (HOST cambia a los dos)
        if any(ahora.get(k) != antes.get(k) for k in antes if k == "HOST" or k.startswith(n.upper() + "_")):
            reiniciar_motor(n)
    if gw_cambio:
        reiniciar_gateway()
    print("  y corre python pipeline/claves.py", flush=True)
    print("  " + correr("pipeline/claves.py"))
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
