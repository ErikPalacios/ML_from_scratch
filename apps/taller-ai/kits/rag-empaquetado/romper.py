"""Mete una falla en lo que rodea a tu pila: las variables de llm.env y rag.env, config.yaml, el corpus del almacén o
lo que corre en tu Mac. Nunca toca lo tuyo (Dockerfile, .dockerignore, compose.yaml, pipeline/indexar.py y
pipeline/listo.py) ni tus corridas.

    python romper.py                       # una falla al azar, escondida (ronda Romper solo)
    python romper.py --mostrar             # al azar, y dice cuál fue (ronda Romper con ayuda; lo lee Claude)
    python romper.py --mostrar --falla X   # una falla concreta
    python romper.py --verificar           # ¿ya quedó? corre verificar.py; si todo pasa, dice cuál era y restaura
    python romper.py --revelar             # me rindo: explica la falla y restaura
    python romper.py --restaurar           # deshace la falla activa y deja todo sano

Antes de romper, todo tiene que pasar verificar.py --rapido (≈ 1 min: todo menos el examen; la pila arriba). Después de
meter la falla, romper.py vuelve a levantar la pila (docker compose up -d), como lo haría quien la metió. Al restaurar
devuelve los archivos y la levanta otra vez. La falla activa se guarda como un hash en .taller/: ni tú ni Claude la
pueden leer ahí.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import secrets
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

RAIZ = Path(__file__).resolve().parent
sys.path.insert(0, str(RAIZ))
from mundo.comun import ALMACEN, TALLER, escribir_json, leer_json  # noqa: E402

ESTADO_ROMPER = TALLER / "romper.json"
RESPALDO = TALLER / "respaldo"
ARCHIVOS = ("config.yaml", "llm.env", "rag.env", "almacen/corpus/vigente.json")


def sh(*a: str, timeout: int = 300) -> subprocess.CompletedProcess:
    return subprocess.run(a, cwd=RAIZ, capture_output=True, text=True, timeout=timeout)


def editar(archivo: str, clave: str, valor: str) -> None:
    """Cambia una línea «clave: valor» (config.yaml) o «CLAVE=valor» (un .env), sin perder los comentarios."""
    p = RAIZ / archivo
    s = p.read_text()
    if archivo.endswith(".yaml"):
        s2 = re.sub(rf'(?m)^(\s*{clave}:\s*)(\[[^\]]*\]|"[^"]*"|\S+)', lambda m: m.group(1) + valor, s, count=1)
    else:
        s2 = re.sub(rf"(?m)^({clave}=).*$", lambda m: m.group(1) + valor, s, count=1)
    if s2 == s:
        raise SystemExit(f"no encontré {clave} en {archivo}")
    p.write_text(s2)


def respaldar() -> None:
    shutil.rmtree(RESPALDO, ignore_errors=True)
    for rel in ARCHIVOS:
        (RESPALDO / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(RAIZ / rel, RESPALDO / rel)


def levantar(esperar: bool = False) -> None:
    """docker compose up -d (como quien metió la falla); con esperar, --wait y --build (al restaurar)."""
    print("  docker compose up -d" + (" --build --wait" if esperar else ""))
    sh("docker", "compose", "up", "-d", *(["--build", "--wait"] if esperar else []), timeout=600)


def devolver() -> None:
    for rel in ARCHIVOS:
        if (RAIZ / rel).read_bytes() != (RESPALDO / rel).read_bytes():
            escribir = RAIZ / rel
            tmp = escribir.with_name(escribir.name + ".tmp")
            shutil.copy(RESPALDO / rel, tmp)
            os.replace(tmp, escribir)          # de un jalón: la API lee el almacén por un montaje
    from mundo.api import parar, vivo
    if vivo():
        print("  parando la API de tu Mac: python mundo/api.py parar")
        parar()
    levantar(esperar=True)
    import verificar as v
    st, cuerpo = v.http(f"{v.URL}/listo", timeout=30)
    if st != 200:                              # el alias se movió y la API tiene abierto el índice de antes
        print("  docker compose restart api")
        sh("docker", "compose", "restart", "api")
        levantar(esperar=True)


# ---------------------------------------------------------------- las fallas
def llm_localhost(_e: dict) -> None:
    editar("rag.env", "LLM_URL", "http://127.0.0.1:8080/v1")
    levantar()


def llave_rotada(_e: dict) -> None:
    editar("llm.env", "LLAMA_API_KEY", "dojo-rotada-" + secrets.token_hex(3))
    levantar()


def contexto_grande(_e: dict) -> None:
    editar("llm.env", "LLAMA_ARG_CTX_SIZE", "40960")
    levantar()


def corpus_nuevo(_e: dict) -> None:
    p = ALMACEN / "corpus" / "vigente.json"
    c = json.loads(p.read_text())
    c["version"] = "corpus-2026-11-23"
    k = next(k for k in sorted(c["chunks"]) if "reembols" in c["chunks"][k]["texto"].lower())
    c["chunks"][k]["texto"] += " Desde el 23 de noviembre, el reembolso a tarjeta se solicita desde el panel de pedidos."
    escribir_json(p, c)


def config_sin_reconstruir(_e: dict) -> None:
    editar("config.yaml", "max_tokens", "512")
    levantar()


def otra_api(_e: dict) -> None:
    print("  python mundo/api.py arrancar   (la API de tu Mac, en el 9932)")
    sh("docker", "compose", "rm", "-sf", "api")     # quitado, no solo parado: un contenedor parado guarda su último estado de salud
    sh(sys.executable, "mundo/api.py", "arrancar")
    levantar()


ARREGLO = "Arreglo: el valor de fábrica"
FALLAS = {
    "llm-localhost": dict(
        tipo="config", titulo="La API arranca y nunca queda lista", aplicar=llm_localhost,
        historia="Alguien probó la API contra el LLM de su Mac y dejó en rag.env la URL que le funcionó: «en mi máquina sí jala».",
        explica="rag.env quedó con LLM_URL=http://127.0.0.1:8080/v1. Dentro de un contenedor, 127.0.0.1 es el mismo contenedor: ahí no hay ningún LLM. El proceso vive (/health dice ok) pero /listo da 503 con «llm: sin respuesta», el HEALTHCHECK falla y la API queda unhealthy. Se ve con python verificar.py listo y en docker compose ps. " + ARREGLO + " (LLM_URL=http://llm:8080/v1): dentro de compose, cada servicio se encuentra por su nombre (el DNS interno de Docker). Después, docker compose up -d --wait recrea la API con su nueva variable."),
    "llave-rotada": dict(
        tipo="config", titulo="El LLM está sano y cada pregunta falla con 401", aplicar=llave_rotada,
        historia="Seguridad pidió rotar la llave del LLM. Alguien la cambió en llm.env y levantó la pila.",
        explica="llm.env quedó con otra LLAMA_API_KEY y rag.env sigue con la vieja en LLM_CLAVE. El healthcheck del LLM le pega a /health, que no pide llave: dice ok. La API pide /v1/models con su llave y recibe 401: /listo da 503 y cada pregunta termina en error. Se ve con python verificar.py listo y secretos. Arreglo: la misma llave en los dos archivos (la nueva o la de fábrica) y docker compose up -d --wait. Una llave que viven dos servicios se rota en los dos a la vez; en C11 sale de un solo gestor de secretos."),
    "contexto-grande": dict(
        tipo="infra", titulo="El LLM se reinicia solo, una y otra vez", aplicar=contexto_grande,
        historia="Para que «quepan más documentos», alguien subió el contexto del LLM en llm.env al máximo que acepta el modelo: 40,960 tokens.",
        explica="llm.env quedó con LLAMA_ARG_CTX_SIZE=40960. La caché KV crece con el contexto: 40,960 × 28 capas × 2 (K y V) × 8 cabezas × 128 × 2 bytes ≈ 4.4 GiB, más ≈ 0.6 GiB de pesos reacomodados para la CPU: solo eso pasa el mem_limit (4 GiB). El kernel mata el proceso (código 137, OOM), compose lo reinicia (restart: unless-stopped) y vuelve a morir. La API se queda «unhealthy»: su /listo no alcanza al LLM. Se ve con docker compose ps (el LLM con segundos arriba, a veces Restarting (137)), con docker events (oom, die 137) y con python verificar.py llm. " + ARREGLO + " (8192, el del precálculo «memoria»). Si de verdad hiciera falta más contexto, se sube mem_limit con la cuenta, no a ciegas."),
    "corpus-nuevo": dict(
        tipo="mundo", titulo="La API dice que no está lista desde que llegó el corpus de hoy", aplicar=corpus_nuevo,
        historia="La ingestión de anoche trajo una política de reembolsos actualizada (corpus-2026-11-23). Nadie tocó la pila.",
        explica="almacen/corpus/vigente.json cambió: otra versión y otro sha256. El índice del volumen tiene la huella del corpus de ayer; /listo lo compara con la de hoy y da 503 («hay que reindexar»). Si no lo revisara, la API seguiría contestando con el texto viejo de la política, citado como si fuera vigente. Se ve con python verificar.py listo. Arreglo: correr indexar otra vez (docker compose up -d --wait lo vuelve a correr: construye el índice nuevo al lado y mueve el alias) y reiniciar la API (docker compose restart api), que tiene abierto el índice de antes. Cambiar de índice sin reiniciar es la estación 11."),
    "config-sin-reconstruir": dict(
        tipo="config", titulo="Cambiaron config.yaml y el contenedor no se enteró", aplicar=config_sin_reconstruir,
        historia="Para respuestas más completas, alguien subió llm.max_tokens a 512 en config.yaml y levantó la pila. Las respuestas siguen igual.",
        explica="config.yaml de tu carpeta quedó con max_tokens: 512, pero el de la imagen dice 256: config.yaml viaja DENTRO de la imagen (se copió en el build) y docker compose up -d no reconstruye. El contenedor corre la configuración de antes, y nadie sabe cuál es la que está en producción. Se ve con python verificar.py imagen. Arreglo: o se devuelve (max_tokens: 256), o se reconstruye (docker compose up -d --build --wait). Y un cambio de config es un cambio como cualquier otro: pasa por el gate de la estación 9 antes de salir."),
    "otra-api": dict(
        tipo="infra", titulo="Todo contesta, pero no es tu contenedor", aplicar=otra_api,
        historia="Para comparar tiempos, alguien dejó arriba la API de su Mac (python mundo/api.py arrancar) y después levantó la pila.",
        explica="La API de tu Mac quedó escuchando en 127.0.0.1:9932. Cuando compose quiso publicar el puerto del contenedor, ya estaba ocupado: el contenedor de la API no arranca, y lo que contesta en el 9932 es la API de tu Mac (con el LLM de tu Mac). Un examen o una prueba de humo pasarían… contra otro sistema. Se ve con python verificar.py red (/listo dice «donde»: «mac») y en docker compose ps. Arreglo: python mundo/api.py parar y docker compose up -d --wait. Antes de probar, se revisa QUÉ contesta, no solo que conteste."),
}


# ---------------------------------------------------------------- comandos
def h(sal: str, falla: str) -> str:
    return hashlib.sha256(f"{sal}|{falla}".encode()).hexdigest()


def activa(e: dict) -> str | None:
    return next((f for f in FALLAS if h(e["sal"], f) == e["hash"]), None) if e else None


def verificar(silencio: bool = True) -> list[str]:
    import verificar as v

    r = v.correr(v.RAPIDOS, silencio=silencio)
    return [k for k, (ok, _) in r.items() if not ok]


def romper(mostrar: bool, cual: str | None) -> None:
    if leer_json(ESTADO_ROMPER):
        sys.exit("✗ ya hay una falla activa: python romper.py --verificar (o --restaurar)")
    if cual and cual not in FALLAS:
        sys.exit(f"✗ no existe la falla «{cual}». Hay: {', '.join(FALLAS)}")
    print("  revisando que todo esté sano (≈ 1 min, sin el examen)…")
    malos = verificar()
    if malos:
        sys.exit(f"✗ antes de romper, todo tiene que pasar verificar.py (falla: {', '.join(malos)})")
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
    print(f"\nEmpezó: {datetime.now():%H:%M}. Tu turno: python verificar.py, y a diagnosticar.")


def cerrar(e: dict, falla: str, como: str) -> None:
    f = FALLAS[falla]
    if como != "Restaurada":  # arreglada o revelada: queda en taller/progreso.json con su tiempo, para tu tablero
        from taller.registro import anotar_falla

        anotar_falla(falla, e["inicio"], e.get("mostrada", False), rendido=como == "Revelada")
    minutos = (datetime.now(timezone.utc) - datetime.fromisoformat(e["inicio"])).total_seconds() / 60
    print(f"{como}: era «{falla}» · {f['titulo']} · {minutos:.0f} min\n  {f['explica']}")
    print("  restaurando…")
    devolver()
    ESTADO_ROMPER.unlink()
    shutil.rmtree(RESPALDO, ignore_errors=True)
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
