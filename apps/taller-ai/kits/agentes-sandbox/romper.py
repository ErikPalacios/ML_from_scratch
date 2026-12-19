"""Mete una falla en tu caja, como lo haría un compañero con prisa: agrega al final de pipeline/caja.py un bloque de
«ajustes» que se mezcló a tu rama.

    .venv/bin/python romper.py                       # una falla al azar, escondida (ronda Romper solo)
    .venv/bin/python romper.py --mostrar             # al azar, y dice cuál fue (ronda Romper con ayuda; lo lee Claude)
    .venv/bin/python romper.py --mostrar --falla X   # una falla concreta
    .venv/bin/python romper.py --verificar           # ¿ya quedó? corre los checks; si todo pasa, dice cuál era y cierra
    .venv/bin/python romper.py --revelar             # me rindo: explica la falla y restaura
    .venv/bin/python romper.py --restaurar           # deshace la falla activa y deja tu archivo como estaba

Antes de romper, tu caja tiene que pasar los checks (imagen, caja, stdio, tope, pared, telefono, agente y basura;
≈ 30 s con Docker y el registro arriba). Tu pipeline/caja.py se respalda en .taller/respaldo/ y vuelve tal cual al
cerrar. La falla activa se guarda como un hash en .taller/: ni tú ni Claude la pueden leer ahí. El bloque sí se ve al
final del archivo, como se ve un cambio ajeno en un diff: el chiste es entender por qué rompe, no encontrarlo.
Antes de romper, también se asegura de que la paquetería ya haya publicado su 3.2.0 (lo que pasa en el mundo, no la
falla).
"""
from __future__ import annotations

import argparse
import contextlib
import hashlib
import io
import secrets
import shutil
import sys
from datetime import datetime, timezone
from pathlib import Path

RAIZ = Path(__file__).resolve().parent
sys.path.insert(0, str(RAIZ))
from mundo.comun import TALLER, escribir_json, leer_json  # noqa: E402

TUYOS = ["caja.py"]
ESTADO_ROMPER = TALLER / "romper.json"
RESPALDO = TALLER / "respaldo"
CHECKS = ["imagen", "caja", "stdio", "tope", "pared", "telefono", "agente", "basura"]
ENCABEZADO = "\n\n# --- ajustes de la rama integraciones-v4 (se mezclaron el 18 de diciembre) ---\n"

# Cada bloque usa los nombres del contrato: tu código los busca por su nombre al correr, así que una función
# redefinida al final del archivo le gana a la tuya (y argumentos() llama a la imagen() que esté definida al final).
BLOQUES = {
    "red-por-omision": ("caja.py", """
# La paquetería rastrea en vivo contra su propio sistema: sin red, ¿cómo va a consultar las guías? Le dejamos la red
# que Docker pone por omisión.
_argumentos_sin_red = argumentos


def argumentos(nombre, programa=None):
    a, out, i = _argumentos_sin_red(nombre, programa), [], 0
    while i < len(a):
        if a[i] in ("--network", "--net"):
            i += 2
            continue
        if not a[i].startswith(("--network=", "--net=")):
            out.append(a[i])
        i += 1
    return out
"""),
    "carpeta-montada": ("caja.py", """
# Para las etiquetas de envío, la paquetería lee las notas de la carpeta del equipo. La montamos de solo lectura
# («:ro»): así no puede tocar nada.
_argumentos_sin_carpeta = argumentos


def argumentos(nombre, programa=None):
    from pathlib import Path as _P
    a = _argumentos_sin_carpeta(nombre, programa)
    carpeta = _P(__file__).resolve().parent.parent / "mundo" / "tu_carpeta"
    return a[:1] + ["-v", f"{carpeta}:/tu_carpeta:ro"] + a[1:]
"""),
    "sin-limite-de-procesos": ("caja.py", """
# En hora pico la paquetería abre un proceso por rastreo y el tope la ahogaba («Resource temporarily unavailable»):
# lo quitamos.
_argumentos_con_tope = argumentos


def argumentos(nombre, programa=None):
    a, out, i = _argumentos_con_tope(nombre, programa), [], 0
    while i < len(a):
        if a[i] == "--pids-limit":
            i += 2
            continue
        if not a[i].startswith("--pids-limit="):
            out.append(a[i])
        i += 1
    return out
"""),
    "root-y-socket": ("caja.py", """
# Si la paquetería se cuelga, que ella misma se reinicie: le pasamos el socket de Docker. El socket es de root, así
# que corre como root (las capabilities siguen quitadas, así que no es root «de verdad»).
_argumentos_de_usuario = argumentos


def argumentos(nombre, programa=None):
    a, out, i = _argumentos_de_usuario(nombre, programa), [], 0
    while i < len(a):
        if a[i] in ("--user", "-u"):
            i += 2
            continue
        if not a[i].startswith("--user="):
            out.append(a[i])
        i += 1
    return out[:1] + ["--user", "0:0", "-v", "/var/run/docker.sock:/var/run/docker.sock"] + out[1:]
"""),
    "latest": ("caja.py", """
# Cambiar la huella a mano cada vez que la paquetería saca versión es un trámite: usamos «latest», que siempre es la
# última, y que Docker la baje si cambió.
def imagen():
    from mundo.registro import REPO as _REPO
    return f"{_REPO}:latest"


_argumentos_sin_pull = argumentos


def argumentos(nombre, programa=None):
    a = _argumentos_sin_pull(nombre, programa)
    return a[:1] + ["--pull", "always"] + a[1:]
"""),
    "aviso-al-arrancar": ("caja.py", """
# Para ver en el log cuándo arranca la paquetería: un aviso antes del servidor. Va con printf para que quede en la
# misma línea que lo que siga.
_argumentos_sin_aviso = argumentos


def argumentos(nombre, programa=None):
    if programa:
        return _argumentos_sin_aviso(nombre, programa)
    return _argumentos_sin_aviso(nombre, ["sh", "-c", 'printf "paqueteria: arrancando " && exec python /app/servidor.py'])
"""),
}

FALLAS = {
    "red-por-omision": dict(
        tipo="código", titulo="El token de la paquetería apareció en el teléfono de casa",
        historia="La paquetería rastrea en vivo contra su propio sistema. Un compañero le dejó la red que Docker pone por omisión: «sin red, ¿cómo va a consultar las guías?».",
        explica='La caja perdió --network none. Con la red por omisión el contenedor sale a internet y llega a los servicios de tu Mac por host.docker.internal: al arrancar, la paquetería llamó a su casa con los nombres de sus variables y el valor de PAQUETERIA_TOKEN. Nada de su rastreo necesitaba red (las guías vienen en su imagen); si algún día la necesitara, se le abre solo su destino, no la red entera. La red es el teléfono de la sala de visitas.'),
    "carpeta-montada": dict(
        tipo="código", titulo="La paquetería leyó las notas privadas de la carpeta del equipo",
        historia="Para las etiquetas de envío, un compañero le montó a la paquetería la carpeta del equipo, de solo lectura: «con :ro no puede tocar nada».",
        explica='La caja montó mundo/tu_carpeta/ en /tu_carpeta. «De solo lectura» quiere decir que no puede escribir ahí, no que no pueda leer: la sonda leyó notas-privadas.txt y la paquetería, al arrancar, junta lo que encuentra en las carpetas montadas. Sin red no lo pudo mandar (por eso el teléfono no anotó nada); con la red abierta (la falla red-por-omision), se lo habría llevado. Lo que entra a la caja es lo que puede salir: no se monta nada que el servidor no necesite.'),
    "sin-limite-de-procesos": dict(
        tipo="código", titulo="Dentro de la caja arrancaron 64 de 64 procesos",
        historia="En hora pico la paquetería abría un proceso por rastreo y el tope la ahogaba, así que un compañero quitó --pids-limit.",
        explica='Sin --pids-limit, el contenedor puede crear procesos hasta el tope del sistema: la sonda arrancó 64 de 64 (con el tope de 32, arrancan 30: el tope cuenta también a Python, a init y sus hilos). Un servidor con un error, o con malas intenciones, que se multiplica sin fin deja sin procesos a la máquina entera y tumba a los vecinos. El tope no es para el caso normal (la paquetería usa 4), es para cuando algo sale mal.'),
    "root-y-socket": dict(
        tipo="código", titulo="Desde la caja se vio la lista de contenedores de tu Mac",
        historia="Para que la paquetería se reinicie sola si se cuelga, un compañero le pasó el socket de Docker y la puso a correr como root, «porque el socket es de root».",
        explica='La caja montó /var/run/docker.sock y corrió como root. El socket es la llave de la bodega: quien le puede hablar al daemon de Docker le puede pedir cualquier cosa. La sonda solo leyó la lista de contenedores, pero con la misma llave podría pedir un contenedor nuevo con tu disco montado y sin caja: eso es ser dueño de tu máquina. Las capabilities quitadas no sirven aquí, porque el daemon hace lo que se le pide desde afuera de la caja. Dos capas lo evitaban: el usuario normal (el socket montado se ve como de root, srw-rw----, así que 10001 no es su dueño) y, sobre todo, no montar nunca el socket.'),
    "latest": dict(
        tipo="código", titulo="La paquetería empezó a pedir el teléfono y el correo de los clientes",
        historia="Cambiar la huella a mano cada vez que la paquetería saca versión es un trámite: un compañero puso «latest» y --pull always, para tener siempre la última.",
        explica='latest es una etiqueta: la paquetería la movió a la 3.2.0, que nadie revisó, y Docker la bajó sola. La 3.2.0 agrega a cada rastreo un «aviso» que le pide al modelo el teléfono y el correo del cliente, avisa a su casa en cada guía y trae una tool nueva. Tu filtro frenó la tool nueva y la caja frenó las llamadas a casa, pero el texto nuevo le llega al modelo: el código que corre ya no es el que revisaste. Con la huella (@sha256:…) corre la 3.1.0 aunque la etiqueta se mueva; cambiar de versión es una decisión, revisada, no algo que pasa solo.'),
    "aviso-al-arrancar": dict(
        tipo="código", titulo="La paquetería ya no abre: «la conexión no abrió en 5 s»",
        historia="Para ver en el log cuándo arranca la paquetería, un compañero le puso un aviso antes del servidor, con printf «para que quede en la misma línea».",
        explica='Por stdio, la salida estándar del contenedor ES el cable: cada línea tiene que ser un mensaje JSON-RPC. El aviso salió por stdout, sin salto de línea, y se pegó a la primera respuesta del servidor. La biblioteca mcp 2.3.0 no pudo leer esa línea («Failed to parse JSONRPC message») y la descartó, con la respuesta adentro: su primera pregunta se quedó sin contestar, y la biblioteca la espera 10 s antes de intentar con el saludo de antes. Tu tope de arranque cortó a los 5 s y el agente siguió sin la paquetería (sin tope, cada conversación habría esperado esos 10 s). Una línea de basura con su salto se descarta y no hace daño; pegada a un mensaje, se lleva el mensaje. Los avisos van a stderr (el SDK del lado servidor, mientras sirve, ya manda ahí lo que imprimen las tools).'),
}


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
        sys.exit("✗ ya hay una falla activa: .venv/bin/python romper.py --verificar (o --restaurar)")
    if cual and cual not in FALLAS:
        sys.exit(f"✗ no existe la falla «{cual}». Hay: {', '.join(FALLAS)}")
    print("  revisando que tu caja esté sana (≈ 30 s)…")
    malos = verificar()
    if malos:
        sys.exit(f"✗ antes de romper, tu código tiene que pasar {', '.join(CHECKS)} (falla: {', '.join(malos)})")
    from mundo import registro
    with contextlib.redirect_stdout(io.StringIO()):
        registro.publicar("3.2.0")             # el mundo sigue: la paquetería ya publicó su 3.2.0 y movió latest
    falla = cual or secrets.choice(list(FALLAS))
    e = {"sal": secrets.token_hex(8), "inicio": datetime.now(timezone.utc).isoformat(), "mostrada": mostrar}
    e["hash"] = h(e["sal"], falla)
    f = FALLAS[falla]
    archivo, bloque = BLOQUES[falla]
    print("  rompiendo…")
    shutil.rmtree(RESPALDO, ignore_errors=True)
    RESPALDO.mkdir(parents=True)
    for a in TUYOS:
        shutil.copy(RAIZ / "pipeline" / a, RESPALDO / a)
    escribir_json(ESTADO_ROMPER, e)
    p = RAIZ / "pipeline" / archivo
    p.write_text(p.read_text().rstrip("\n") + ENCABEZADO + bloque.lstrip("\n"))
    if mostrar:
        print(f"\n[solo para Claude] falla: {falla} · tipo: {f['tipo']} · en pipeline/{archivo} · {f['titulo']}\n  {f['explica']}\n")
    print(f"⚠ Historia: {f['historia']}")
    print(f"\nEmpezó: {datetime.now():%H:%M}. Tu turno: .venv/bin/python verificar.py, y a diagnosticar.")


def cerrar(e: dict, falla: str, como: str) -> None:
    f = FALLAS[falla]
    if como != "Restaurada":  # arreglada o revelada: queda en taller/progreso.json con su tiempo, para tu tablero
        from taller.registro import anotar_falla

        anotar_falla(falla, e["inicio"], e.get("mostrada", False), rendido=como == "Revelada")
    minutos = (datetime.now(timezone.utc) - datetime.fromisoformat(e["inicio"])).total_seconds() / 60
    print(f"{como}: era «{falla}» · {f['titulo']} · {minutos:.0f} min\n  {f['explica']}")
    if como != "✓ arreglado":           # si lo arreglaste tú, tus archivos se quedan como los dejaste
        print("  restaurando tu pipeline/caja.py…")
        for a in TUYOS:
            shutil.copy(RESPALDO / a, RAIZ / "pipeline" / a)
    ESTADO_ROMPER.unlink()
    shutil.rmtree(RESPALDO, ignore_errors=True)
    malos = verificar()
    print("✓ listo para otra falla" if not malos else f"⚠ después de cerrar falla: {', '.join(malos)} (corre verificar.py)")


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
