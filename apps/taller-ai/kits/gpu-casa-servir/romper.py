"""Mete una falla en la estación (caso.env, un resultado de carga o el script de la laptop), como pasaría con
una laptop de verdad. Nunca toca tu código (pipeline/).

    python3 romper.py                       # una falla al azar, escondida (ronda Romper solo)
    python3 romper.py --mostrar             # al azar, y dice cuál fue (ronda Romper con ayuda; lo lee Claude)
    python3 romper.py --mostrar --falla X   # una falla concreta
    python3 romper.py --verificar           # ¿ya quedó? corre verificar.py; si todo pasa, dice cuál era y la cierra
    python3 romper.py --revelar             # me rindo: explica la falla y restaura
    python3 romper.py --restaurar           # deshace la falla activa y deja todo como estaba

Antes de romper, todo tiene que pasar verificar.py (≈ 3 s). La falla activa se guarda como un hash en .taller/: ni tú ni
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
from mundo.comun import ANTERIORES, CASO_ENV, MUESTRAS, SCRIPTS_SH, TALLER, carpeta, escribir_json, leer_json  # noqa: E402

ESTADO_ROMPER = TALLER / "romper.json"
RESPALDO = TALLER / "respaldo"
MOTOR_SH = SCRIPTS_SH[0]
V2 = carpeta("vllm-2")
ARCHIVOS = {"caso.env": CASO_ENV, "motor.sh": MOTOR_SH, "vllm-2-carga.json": V2 / "carga.json"}


def respaldar() -> None:
    shutil.rmtree(RESPALDO, ignore_errors=True)
    RESPALDO.mkdir(parents=True)
    for n, f in ARCHIVOS.items():
        shutil.copy2(f, RESPALDO / n)
    if ANTERIORES.exists():
        shutil.copytree(ANTERIORES, RESPALDO / "anteriores")


def devolver() -> None:
    for n, f in ARCHIVOS.items():
        shutil.copy2(RESPALDO / n, f)
    shutil.rmtree(ANTERIORES, ignore_errors=True)
    if (RESPALDO / "anteriores").exists():
        shutil.copytree(RESPALDO / "anteriores", ANTERIORES)


def editar_caso(clave: str, valor: str) -> None:
    s = CASO_ENV.read_text()
    s2 = re.sub(rf"^{clave}=[^#\n]*", f"{clave}={valor}", s, count=1, flags=re.M)
    if s2 == s:
        sys.exit(f"no encontré {clave} en caso.env")
    CASO_ENV.write_text(s2)


def a_anteriores(p: Path, nombre: str) -> None:
    ANTERIORES.mkdir(parents=True, exist_ok=True)
    shutil.copy2(p, ANTERIORES / f"{nombre}-{datetime.now():%Y%m%d-%H%M%S}{p.suffix}")


# ---------------------------------------------------------------- las fallas
def cambiar(p: Path, viejo: str, nuevo: str) -> None:
    s = p.read_text()
    if viejo not in s:
        sys.exit(f"no encontré «{viejo}» en {p.relative_to(RAIZ)}")
    p.write_text(s.replace(viejo, nuevo))


def sin_max_len(_e: dict) -> None:
    cambiar(MOTOR_SH, 'AJUSTE=(--max-model-len "$CONTEXTO" --gpu-memory-utilization "$UTIL")', 'AJUSTE=(--gpu-memory-utilization "$UTIL")')


def seqs_de_mas(_e: dict) -> None:
    editar_caso("SEQS_SEGURO", "8")


def llama_ctx_total(_e: dict) -> None:
    cambiar(MOTOR_SH, '-c $(( SEGURO * SLOT_SEGURO ))', '-c "$SLOT_SEGURO"')
    cambiar(MOTOR_SH, '-c $(( APUESTA * SLOT_APUESTA ))', '-c "$SLOT_APUESTA"')


def criterio_despues(_e: dict) -> None:
    editar_caso("TTFT_P95_MS", "9000")


def carga_mezclada(_e: dict) -> None:
    a_anteriores(V2 / "carga.json", "vllm-2-carga")
    shutil.copy2(carpeta("vllm-8") / "carga.json", V2 / "carga.json")


def puerto_abierto(_e: dict) -> None:
    cambiar(MOTOR_SH, "-p 127.0.0.1:8000:8000", "-p 8000:8000")


FALLAS = {
    "sin-max-len": dict(
        tipo="config", titulo="vLLM ya no arranca con nada", aplicar=sin_max_len,
        historia="«Qwen3 aguanta 40,960 tokens de contexto: ¿por qué recortarlo a 4,096?» Alguien quitó --max-model-len \"$CONTEXTO\" de la línea AJUSTE de laptop/motor.sh.",
        explica="La línea AJUSTE de laptop/motor.sh quedó solo con --gpu-memory-utilization. Sin --max-model-len, vLLM toma el contexto del modelo: 40,960 tokens. Antes de servir revisa que UNA conversación de ese largo quepa en su KV cache: 40,960 × 144 KiB = 5.62 GiB, y en 6 GB con UTIL=0.90 solo quedan ≈ 1.42 GiB (10,318 tokens). Se niega a arrancar con «To serve at least one request with the model's max seq len (40960), (5.62 GiB KV cache is needed, which is larger than the available KV cache memory …». Es lo mismo que le pasa a vllm-omision, a propósito. Se ve con python3 verificar.py scripts. Arreglo: AJUSTE=(--max-model-len \"$CONTEXTO\" --gpu-memory-utilization \"$UTIL\"). La lección: en una tarjeta chica, el contexto máximo es una decisión tuya, no del modelo."),
    "seqs-de-mas": dict(
        tipo="config", titulo="Ocho conversaciones «garantizadas» en una tarjeta de 6 GB", aplicar=seqs_de_mas,
        historia="«Si llama.cpp atiende a 8, vLLM también: SEQS_SEGURO=8 y listo.» Alguien lo cambió en caso.env.",
        explica="caso.env quedó con SEQS_SEGURO=8. vllm-2 es la configuración SEGURA: deja pasar solo las conversaciones que caben completas (4,096 tokens) en el KV cache. Caben 10,318 / 4,096 = 2 (la cuenta de elegir.py de IA Privada). Con 8, vllm-2 se vuelve una apuesta: si las 8 crecen a la vez, vLLM se queda sin bloques y saca a la última (preemption) para recalcularla después. Para eso ya existe vllm-8, que se mide aparte y se llama apuesta. Se ve con python3 verificar.py cupo. Arreglo: SEQS_SEGURO=2, y python3 pipeline/cupo.py e informe.py."),
    "llama-ctx-total": dict(
        tipo="config", titulo="llama.cpp le da 512 tokens a cada quien", aplicar=llama_ctx_total,
        historia="«-c es el contexto: 4,096 para llama-2 y 2,048 para llama-8, igual que en vLLM.» Alguien cambió -c $(( N * S )) por -c \"$S\" en las dos líneas de llama de laptop/motor.sh.",
        explica="En llama-server, -c es el contexto TOTAL del KV cache, y con -np N se reparte entre los N slots (cada uno recibe n_ctx/N). Con -c 4096 -np 2, cada persona tiene 2,048; con -c 2048 -np 8, apenas 256: ni la pregunta (≈ 90 tokens) más una respuesta de 256 caben, y el servidor corta o contesta con error. Además la comparación con vLLM, que le reserva 4,096 a cada conversación, deja de ser justa. En el log se ve en «n_ctx_slot = …». Se ve con python3 verificar.py scripts. Arreglo: -c $(( SEGURO * SLOT_SEGURO )) y -c $(( APUESTA * SLOT_APUESTA ))."),
    "criterio-despues": dict(
        tipo="mundo", titulo="El criterio se movió después de medir", aplicar=criterio_despues,
        historia="Después de ver los números, alguien pensó «3 s es muy estricto; con 9 s vLLM atiende a más» y puso TTFT_P95_MS=9000 en caso.env.",
        explica="caso.env quedó con TTFT_P95_MS=9000, pero CRITERIO.md (escrito ANTES de medir) dice 3000, y cada carga.json guarda la huella (sha256) del criterio con el que se midió. Mover la vara después de ver los resultados es el error más caro de una evaluación: el criterio termina eligiendo al ganador que ya querías. Se ve con python3 verificar.py criterio. Arreglo: TTFT_P95_MS=3000. Si de verdad 3 s no sirve para tu aula, se cambia CRITERIO.md con su fecha y su por qué, y se vuelve a medir TODO (bash mac/carga.sh …)."),
    "carga-mezclada": dict(
        tipo="mundo", titulo="vllm-2 atiende a 8", aplicar=carga_mezclada,
        historia="Alguien copió resultados a mano y dejó en entrada/vllm-2/carga.json el de vllm-8 (el bueno se movió a entrada/anteriores/).",
        explica="entrada/vllm-2/carga.json es de vllm-8: su campo config lo dice. El informe pondría los números de la apuesta en la fila de la configuración segura. Cada archivo dice de qué configuración es: antes de comparar, se revisa. Se ve con python3 verificar.py entrada (y con grep '\"config\"' entrada/*/carga.json). Arreglo: el bueno está en entrada/anteriores/: de vuelta a entrada/vllm-2/carga.json, y python3 pipeline/informe.py."),
    "puerto-abierto": dict(
        tipo="entorno", titulo="Tu LLM, abierto a toda la casa", aplicar=puerto_abierto,
        historia="«Para la prueba de carga, que la Mac le pegue directo a la laptop: el túnel agrega latencia.» Alguien cambió -p 127.0.0.1:8000:8000 por -p 8000:8000 en laptop/motor.sh.",
        explica="laptop/motor.sh quedó publicando el puerto como -p 8000:8000. Sin IP, Docker lo publica en TODAS las interfaces de la laptop (0.0.0.0), por encima del firewall de Ubuntu; con el networking en espejo de WSL2, eso es la red de tu casa. vLLM y llama-server no traen llave por omisión: cualquiera en tu Wi-Fi le manda prompts a tu GPU. Y el túnel no agrega latencia que importe: en tu red local son décimas de milisegundo contra cientos de TTFT. Se ve con python3 verificar.py scripts. Arreglo: -p 127.0.0.1:8000:8000; servirlo a la casa con llaves es la estación 8."),
}


# ---------------------------------------------------------------- comandos
def h(sal: str, falla: str) -> str:
    return hashlib.sha256(f"{sal}|{falla}".encode()).hexdigest()


def activa(e: dict) -> str | None:
    return next((f for f in FALLAS if h(e["sal"], f) == e["hash"]), None) if e else None


def verificar(silencio: bool = True) -> list[str]:
    r = subprocess.run([sys.executable, "verificar.py"], cwd=RAIZ, capture_output=True, text=True, timeout=600)
    if not silencio:
        print(r.stdout.rstrip())
    return [l.split()[1] for l in r.stdout.splitlines() if l.startswith("✗ ")]


def romper(mostrar: bool, cual: str | None) -> None:
    if leer_json(ESTADO_ROMPER):
        sys.exit("✗ ya hay una falla activa: python3 romper.py --verificar (o --restaurar)")
    if cual and cual not in FALLAS:
        sys.exit(f"✗ no existe la falla «{cual}». Hay: {', '.join(FALLAS)}")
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
    print(f"\nEmpezó: {datetime.now():%H:%M}. Tu turno: python3 verificar.py, y a diagnosticar.")


def regenerar() -> None:
    """Después de restaurar los archivos: cupo.json e informe.json otra vez de lo sano (con tu código)."""
    for s in ("pipeline/cupo.py", "pipeline/informe.py"):
        subprocess.run([sys.executable, s], cwd=RAIZ, capture_output=True, text=True, timeout=120)


def cerrar(e: dict, falla: str, como: str) -> None:
    f = FALLAS[falla]
    if como != "Restaurada":  # arreglada o revelada: queda en taller/progreso.json con su tiempo, para tu tablero
        from taller.registro import anotar_falla

        anotar_falla(falla, e["inicio"], e.get("mostrada", False), rendido=como == "Revelada")
    minutos = (datetime.now(timezone.utc) - datetime.fromisoformat(e["inicio"])).total_seconds() / 60
    print(f"{como}: era «{falla}» · {f['titulo']} · {minutos:.0f} min\n  {f['explica']}")
    if como != "✓ arreglado":
        devolver()
        regenerar()
    ESTADO_ROMPER.unlink()
    shutil.rmtree(RESPALDO, ignore_errors=True)
    malos = verificar()
    print("✓ listo para otra falla" if not malos else f"⚠ después de cerrar falla: {', '.join(malos)} (corre python3 verificar.py)")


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
