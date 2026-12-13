"""Mete una falla en la estación (la configuración, una captura, un resultado o el script de la laptop), como pasaría con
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
AWQ = carpeta("awq-vllm")
ARCHIVOS = {"caso.env": CASO_ENV, "motor.sh": MOTOR_SH, "awq-captura.txt": AWQ / "captura.txt", "awq-examen.json": AWQ / "examen.json"}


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
def bf16(_e: dict) -> None:
    editar_caso("VLLM_DTYPE", "bfloat16")


def util_uno(_e: dict) -> None:
    editar_caso("UTIL", "1.0")


def max_len_17b(_e: dict) -> None:
    editar_caso("CONTEXTO_17B", "4096")


def con_thinking(_e: dict) -> None:
    a_anteriores(AWQ / "examen.json", "awq-vllm-examen")
    shutil.copy2(MUESTRAS / "resultados" / "con-thinking-examen.json", AWQ / "examen.json")


def captura_otra(_e: dict) -> None:
    a_anteriores(AWQ / "captura.txt", "awq-vllm-captura")
    shutil.copy2(MUESTRAS / "capturas" / "otra-rtx2050-awq-vllm.txt", AWQ / "captura.txt")


def puerto_abierto(_e: dict) -> None:
    s = MOTOR_SH.read_text()
    s2 = s.replace("-p 127.0.0.1:8000:8000", "-p 8000:8000")
    if s2 == s:
        sys.exit("no encontré -p 127.0.0.1:8000:8000 en laptop/motor.sh")
    MOTOR_SH.write_text(s2)


FALLAS = {
    "bf16": dict(
        tipo="config", titulo="vLLM se detiene antes de cargar nada", aplicar=bf16,
        historia="«Los pesos de Qwen3 vienen en BF16: que vLLM los cargue tal cual, sin convertir.» Alguien puso VLLM_DTYPE=bfloat16 en caso.env.",
        explica="caso.env quedó con VLLM_DTYPE=bfloat16. BF16 (bfloat16) es un formato de 16 bits con el rango de FP32; las Tensor Cores lo traen desde Ampere (compute capability 8.0). Tu RTX 2060 es Turing (7.5): vLLM lo revisa al arrancar y se detiene con «Bfloat16 is only supported on GPUs with compute capability of at least 8.0. Your NVIDIA GeForce RTX 2060 GPU has compute capability 7.5. You can use float16 instead … --dtype=half». En la laptop, motor.sh deja eso en la sección error de la captura y captura.py lo diagnostica como «bf16». Aquí se ve con python3 verificar.py cabe (y listo: la predicción dice que ningún vLLM cabe). Arreglo: VLLM_DTYPE=half, y python3 pipeline/cabe.py y tabla.py. FP16 tiene menos rango que BF16, pero para INFERIR un modelo de 4B no se nota; para entrenar, sí (por eso la estación 4 usó escala de pérdida)."),
    "util-uno": dict(
        tipo="config", titulo="vLLM pide toda la tarjeta", aplicar=util_uno,
        historia="«Que vLLM use el 100 % de la GPU: más KV cache, más contexto.» Alguien puso UTIL=1.0 en caso.env.",
        explica="caso.env quedó con UTIL=1.0. --gpu-memory-utilization es la parte de TODA la VRAM (6 GiB) que vLLM se presupuesta: pesos + programa + KV cache. Pero la tarjeta la comparte con Windows (≈ 300 MiB del escritorio, más lo que pida después un navegador o un video). Con 1.0, vLLM 0.35 hace una de dos: si su KV cache extensible funciona en WSL2, arranca y se come TODO lo libre, y cuando Windows pide memoria la GPU se queda sin margen (tirones, o el motor se cae a media respuesta); si no, se niega a arrancar con «Free memory on device … is less than desired GPU memory utilization». Las dos son malas. Se ve con python3 verificar.py cabe (presupuesto: 6.00 GiB no caben en 5.71 libres). Arreglo: UTIL=0.90 (lo de IA Privada 7 en esta tarjeta), y cabe.py y tabla.py. Cuánto margen exacto necesita tu Windows lo afina la estación 6."),
    "max-len-17b": dict(
        tipo="config", titulo="El 1.7B ya no arranca", aplicar=max_len_17b,
        historia="«Si el 4B tiene 4,096 tokens de contexto, el 1.7B también: así la comparación es justa.» Alguien puso CONTEXTO_17B=4096.",
        explica="caso.env quedó con CONTEXTO_17B=4096. El 1.7B en FP16 pesa 3.78 GiB: de los 5.40 GiB de vLLM, tras su programa (1.5) quedan ≈ 119 MiB para el KV cache. Cada token pide 112 KiB (2 × 28 capas × 8 cabezas × 128 × 2 bytes): caben ≈ 1,081 tokens. Una conversación de 4,096 pide 448 MiB. vLLM lo revisa ANTES de servir: «To serve at least one request with the model's max seq len (4096), (0.44 GiB KV cache is needed, which is larger than the available KV cache memory (0.12 GiB). Based on the available memory, the estimated maximum model length is …», y no arranca. Se ve con python3 verificar.py cabe. Arreglo: CONTEXTO_17B=1024, y cabe.py y tabla.py. La lección: un modelo más chico en FP16 puede dejarte MENOS contexto que uno más grande en 4 bits. El precio del 1.7B es que no le cabe el prompt largo (2,930 tokens): por eso su lectura del largo sale como error en la tabla."),
    "con-thinking": dict(
        tipo="mundo", titulo="El 4B en AWQ reprueba el examen", aplicar=con_thinking,
        historia="Alguien volvió a medir awq-vllm con un motor.sh viejo, sin --default-chat-template-kwargs. Su examen.json quedó en entrada/awq-vllm/ (el bueno se movió a entrada/anteriores/).",
        explica="entrada/awq-vllm/examen.json es de un motor con el razonamiento de Qwen3 PRENDIDO: tres respuestas empiezan con «<think>» y se cortan a los 40 tokens, antes de contestar. El modelo no es peor: gastó su presupuesto pensando en voz alta. Qwen3 piensa por omisión; vLLM lo apaga con --default-chat-template-kwargs '{\"enable_thinking\": false}' (llama.cpp, con --reasoning off), y el examen de IA Privada 2 se calificó así. Se ve con python3 verificar.py entrada (pensando > 0) y con grep -c '<think>' entrada/awq-vllm/examen.json. Arreglo: el bueno está en entrada/anteriores/: de vuelta a entrada/awq-vllm/examen.json y python3 pipeline/tabla.py. Si el tuyo de verdad trae <think>, revisa laptop/motor.sh y vuelve a medir (bash mac/correr.sh awq-vllm)."),
    "captura-otra": dict(
        tipo="mundo", titulo="El AWQ tiene 7 veces menos KV cache", aplicar=captura_otra,
        historia="Un compañero mandó la captura de su laptop para comparar. Alguien la dejó en entrada/awq-vllm/captura.txt; la tuya se movió a entrada/anteriores/.",
        explica="entrada/awq-vllm/captura.txt es de una RTX 2050 de 4 GB (otra laptop): en su tarjeta, vLLM se quedó con 1,529 tokens de KV cache y una concurrencia de 0.37x (ni una conversación de 4,096 completa). Tu ficha y las otras capturas son de la RTX 2060 de 6 GB. tabla.py mezclaría la memoria de una tarjeta con la velocidad de otra. Se ve con python3 verificar.py entrada (revisar(): la sección windows-antes no es la GPU de la ficha) y con grep -A1 '^### windows-antes' entrada/*/captura.txt. Arreglo: la tuya está en entrada/anteriores/: de vuelta a entrada/awq-vllm/captura.txt y python3 pipeline/tabla.py. Cada captura dice de qué tarjeta es: antes de comparar, se revisa."),
    "puerto-abierto": dict(
        tipo="entorno", titulo="Tu LLM, abierto a toda la casa", aplicar=puerto_abierto,
        historia="«El túnel de SSH es un paso de más: que la Mac le hable directo a la laptop.» Alguien cambió -p 127.0.0.1:8000:8000 por -p 8000:8000 en laptop/motor.sh.",
        explica="laptop/motor.sh quedó publicando el puerto como -p 8000:8000. Sin IP, Docker lo publica en TODAS las interfaces de la laptop (0.0.0.0), y lo hace por su cuenta, por encima del firewall de Ubuntu. Con el networking en espejo de WSL2, eso es la red de tu casa: cualquiera en tu Wi-Fi (o un invitado, o un foco «inteligente» comprometido) le puede mandar prompts a tu GPU, sin llave y sin cifrado. vLLM y llama-server no traen autenticación por omisión. Se ve con python3 verificar.py scripts. Arreglo: -p 127.0.0.1:8000:8000 otra vez; tu Mac llega por el túnel de SSH (mac/correr.sh lo abre: 8500 → 8000), que sí va cifrado y pide tu llave. Servirlo a la casa de verdad, con un gateway y llaves, es la estación 8."),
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
    """Después de restaurar los archivos: prediccion.json y tabla.json otra vez de lo sano (con tu código)."""
    for s in ("pipeline/cabe.py", "pipeline/tabla.py"):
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
