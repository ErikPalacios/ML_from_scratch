"""Arma content/estaciones/ia-privada-entrega.json con las salidas reales de probar.sh y probar-fallas.sh.

    bash probar.sh /ruta/e8 && bash probar-fallas.sh /ruta/e8   # deja /ruta/e8.log y /ruta/e8-fallas.log
    python3 contenido.py /ruta/e8                               # escribe el JSON con esas salidas

Ninguna salida se copia a mano: cada `salida` sale de una sección «### nombre» de los logs, el código de cada paso
sale de los archivos de esta solución, y cada cifra del texto se lee de los logs con num(). skopeo, OpenSSL, el Docker
del servidor (Docker dentro de Docker, sin salida), llama.cpp, LiteLLM, Postgres, el RAG, Prometheus y Alertmanager son
de verdad. Lo que solo pasa en una GPU (empacar e instalar la variante del paso 6) va con «donde: gpu» y sin salida:
queda pendiente. Las cifras del despacho salen de su ficha (apps/ia-privada/content/despacho.json), con su fuente.
"""
import getpass
import json
import re
import sys
from pathlib import Path

CARPETA = Path(sys.argv[1]) if len(sys.argv) > 1 else sys.exit("uso: python3 contenido.py <carpeta de probar.sh>")
SOL = Path(__file__).resolve().parent
APP = SOL.parent.parent
RUTA = str(CARPETA)


def limpia(t: str) -> str:
    """Las rutas, el usuario y las llaves de la máquina de prueba, como los vería la persona en su kit."""
    t = t.replace(RUTA + "/", "").replace(RUTA, ".").replace(str(Path.home()), "~")
    t = re.sub(r"\bsk-[A-Za-z0-9_-]{8,}", lambda m: m.group(0)[:6] + "…", t)
    t = re.sub(r"\bmotor-[0-9a-f]{12,}", lambda m: m.group(0)[:9] + "…", t)
    return re.sub(r"\b" + re.escape(getpass.getuser()) + r"\b", "tu-usuario", t)


LOG = limpia(Path(f"{CARPETA}.log").read_text())
LOGF = limpia(Path(f"{CARPETA}-fallas.log").read_text())
PROBAR = (SOL / "probar.sh").read_text()


def L(nombre: str, log: str = None, filtro=None, max_lineas=None, sin=None) -> str:
    log = LOG if log is None else log
    m = re.search(r"^### " + re.escape(nombre) + r"\n(.*?)(?=^### |\Z)", log, re.S | re.M)
    if not m:
        sys.exit(f"no está la sección «{nombre}»")
    lineas = m.group(1).rstrip("\n").splitlines()
    while lineas and not lineas[0].strip():
        lineas.pop(0)
    if filtro:
        lineas = [l for l in lineas if re.search(filtro, l)]
    if sin:
        lineas = [l for l in lineas if not re.search(sin, l)]
    if max_lineas:
        lineas = lineas[:max_lineas]
    return "\n".join(lineas).rstrip()


def F(nombre, **kw):
    return L(nombre, LOGF, **kw)


def FS(falla: str, que: str, **kw) -> str:
    """Una sección de probar-fallas.sh: «### usb-danado · revisar»."""
    return F(f"{falla} · {que}", **kw)


def PY(nombre: str) -> str:
    """Un precálculo en Python de probar.sh (py "nombre" <<'EOF2' … EOF2), como se corre a mano."""
    m = re.search(r'^py "' + re.escape(nombre) + r"\" <<'(\w+)'\n(.*?)\n\1$", PROBAR, re.S | re.M)
    if not m:
        sys.exit(f"no está el bloque «{nombre}» en probar.sh")
    return f"python - <<'EOF'\n{m.group(2)}\nEOF"


def code(rel: str) -> str:
    return (SOL / rel).read_text().rstrip("\n")


def cmd(code_, salida, nota="", donde="mac"):
    return {"code": code_, "nota": nota, "donde": donde, "salida": salida}


def gpu(code_, nota):
    return {"code": code_, "nota": nota, "donde": "gpu", "salida": None}


def archivo(rel: str, lang: str, nota: str = "") -> dict:
    return {"lang": lang, "path": rel, "code": code(rel), "nota": nota}


def num(patron: str, texto: str, grupo: int = 1) -> str:
    m = re.search(patron, texto, re.S)
    if not m:
        sys.exit(f"no encuentro «{patron}» en:\n{texto[:500]}")
    return m.group(grupo)


def miles(x) -> str:
    return f"{int(float(str(x).replace(',', ''))):,}"


def real(texto: str) -> float:
    """Los segundos de la línea «real 4m22.301s» que deja `time`."""
    m, s = num(r"real\s+(\d+)m([\d.]+)s", texto, 1), num(r"real\s+(\d+)m([\d.]+)s", texto, 2)
    return int(m) * 60 + float(s)


def mmss(seg: float) -> str:
    seg = round(seg)
    return f"{seg // 60} min {seg % 60} s" if seg >= 60 else f"{seg} s"


V = "python verificar.py"
ZONA = "python mundo/red.py correr --"
CK_SAL = "sin-salida"   # el check de verificar.py (el molde pide ids con guion: ver el reporte de la fase)
SRV_ENV = "export DOCKER_CONFIG=$PWD/.docker DOCKER_HOST=tcp://127.0.0.1:23750"

# ---------------------------------------------------------------- las cifras del dojo, leídas de los logs
P0V = L("p0 venv")
PYV = num(r"Python ([\d.]+)", P0V)
OPENSSL = num(r"(OpenSSL [\d.]+)", P0V)
SRV = L("p0 servidor")
DOCKER_SRV = num(r"Docker ([\d.]+)", SRV)
PARED = L("p0 probar")
ERR_HF = num(r"huggingface\.co\s+no sale: ([^\n]+)", PARED).strip()
ERR_IP = num(r"1\.1\.1\.1\s+no sale: ([^\n]+)", PARED).strip()
ERR_PULL = num(r"(failed to resolve reference \"docker.io/library/alpine:3.22\")", PARED).strip()
MOD_MB = num(r"modelos en modelo/ \(([\d,]+) MB\)", L("p0 modelos"))
HUELLA = num(r"huella: ([0-9a-f]{16})", L("p0 llaves"))

EMP = L("p2 empacar")
MB = {s: num(rf"✓ {s}\s+\S+ → \S+\s+\(([\d,]+) MB\)", EMP) for s in ("motor", "gateway", "postgres", "prometheus", "alertmanager", "rag")}
BAJA_GB = sum(int(v.replace(",", "")) for k, v in MB.items() if k != "rag") / 1000   # lo que baja la fábrica (tu RAG se construye)
DIG_MOTOR = num(r"✓ motor\s+\S+ → (sha256:[0-9a-f]+)", EMP)
N_ARCH = num(r"despacho-v1/: (\d+) archivos", EMP)
GB_V1 = num(r"despacho-v1/: \d+ archivos, ([\d.]+) GB", EMP)
N_IMG = num(r"despacho-v1/: \d+ archivos, [\d.]+ GB, (\d+) imágenes", EMP)
SIG = num(r"(\d+) fabrica/paquetes/despacho-v1/MANIFIESTO\.sig", L("p2 paquete"))
USB_N = num(r"con (\d+) archivos", L("p3 usb"))

REV = L("p3 revisar")
REV_S = real(REV)
INS = L("p3 instalar")
INS_S = real(INS)
EST = L("p3 estado")
GW_DESEMP = num(r"(?m)litellm\S*\s+\S+\s+([\d.]+\s?[GM]B)\s*$", EST)
DF = L("pc disco")
DF_IMG = num(r"Images\s+\d+\s+\d+\s+(\S+)", DF)
SHA = L("pc sha")
SHA_GB = num(r"([\d.]+) GB en", SHA)
SHA_S = num(r"GB en ([\d.]+) s", SHA)
SHA_RIT = num(r"= ([\d.]+) GB/s", SHA)
SHA_31 = num(r"a ese ritmo: ≈ (\d+) s", SHA)

SAL = L("p4 sin salida")
AVISO_ORT = num(r"(Failed to persist telemetry device ID)", SAL)

EMP2 = L("p5 empacar v2")
EMP2_S = real(EMP2)
CAP = L("pc capas")
NUEVOS_N = num(r"nuevos en v2: (\d+) blobs", CAP)
NUEVOS_KB = num(r"nuevos en v2: \d+ blobs, ([\d.]+) KB", CAP)
CAMBIAN = num(r"cambian de v1 a v2: ([^\n]+)", CAP).strip()
SIMU = L("p5 simulacro")
SIM_S = real(SIMU)


def paso_sim(patron: str) -> tuple[str, str]:
    t = num(rf"{patron}\s+([\d.]+) s · gateway sin contestar\s+([\d.]+) s", SIMU, 0)
    return num(r"([\d.]+) s ·", t), num(r"sin contestar\s+([\d.]+) s", t)


SUBE, CORTE_SUBE = paso_sim(r"✓ instalar v2")
BAJA, CORTE_BAJA = paso_sim(r"✓ regresar a v1")
ROTA, CORTE_ROTA = paso_sim(r"✗ instalar v3 \(rota\)")
ERR_ROTA = num(r"(OpenAIException - [^.\n]+)", SIMU)
PCT_SLA = float(CORTE_SUBE) / 60 / 132 * 100
RAG_T = sorted(float(x) for x in re.findall(r"el RAG contestó en ([\d.]+) s", LOG))
RAG_MIN, RAG_MAX = f"{RAG_T[0]:.0f}", f"{RAG_T[-1]:.0f}"

GPU = L("p6 variante")
GPU_MOD = num(r"cc [\d.]+\): (\S+) con", GPU)
GPU_KV = num(r"([\d,]+) tokens de KV", GPU)
VLLM_MB = num(r"motor\s+([\d,]+) MB", GPU)
VLLM_GB = f"{int(VLLM_MB.replace(',', '')) / 1000:.2f}"
GW_AMD = num(r"gateway\s+([\d,]+) MB", GPU)
GPU_MOD_MB = num(r"modelo\s+([\d,]+) MB", GPU)
GPU_GB = num(r"≈ ([\d.]+) GB", GPU)
OTRAS = L("p6 otras")
L40_MOD = num(r"L40S[^:\n]*: (\S+) con", OTRAS)

# las fallas: la versión que corre (A) y la anterior (B) cuando se corrió probar-fallas.sh
A = num(r"servidor/usb/despacho-(v\d+)/", FS("usb-danado", "arreglo"))
B = num(r"regresar a (v\d+)", FS("sin-anterior", "verificar"))

# del despacho (apps/ia-privada/content/despacho.json): pesos del modelo y de embeddings; el reranker es un supuesto
QWEN32_GB, EMB_GB, RERANK_GB = 19.32, 1.19, 1.2
DESP_GB = float(VLLM_GB) + QWEN32_GB + EMB_GB
DESP_GB_R = DESP_GB + RERANK_GB


def historia(falla: str) -> str:
    return num(r"⚠ Historia: (.*?)\n", FS(falla, "romper") + "\n")


e = {
    "id": "entrega", "patron": "llm", "rama": "ia-privada", "etapa": "contenedor", "num": 8,
    "titulo": "Entrega sin internet", "nav": "Entrega sin internet",
    "pregunta": "El servidor del despacho no tiene salida a internet. ¿Cómo le entregas la IA completa (el motor, el gateway, el RAG y la vigilancia) en un USB, "
                "de modo que el servidor compruebe que cada byte es el que firmaste, arranque sin buscar nada afuera y, si la versión nueva falla, regrese sola a la anterior?",
    "version": "2026-12-01",
}

e["mapa"] = {
    "resumen": "El despacho ya tiene su pila completa: el motor con el modelo, el gateway LiteLLM con su base, el RAG de la estación 5 y la vigilancia de la estación 7. "
               "Falta <b>llevarla a un servidor que no tiene internet</b>, y poder actualizarla igual. En esta estación eres el integrador: escribes la pila del despacho fijada por <b>digest</b>, "
               "la <b>fábrica</b> que baja cada imagen con skopeo, enlaza los pesos y arma un <b>manifiesto</b> con el sha256 de cada archivo, firmado con <b>Ed25519</b>, "
               "el <b>instalador</b> que revisa todo antes de creerle, carga las imágenes, arranca, hace la <b>prueba de humo</b> y regresa solo a la versión anterior si algo sale mal, "
               "la prueba de que <b>nada sale</b>, un <b>simulacro</b> de actualización y la variante para una <b>GPU NVIDIA</b> con vLLM. "
               "Cada término se explica abajo, en el paso donde se usa. <b>Dónde corre:</b> todo en tu Mac (la fábrica, con internet, y el servidor, sin internet: un Docker dentro de Docker); "
               "el paso 6 suma, si quieres, tu propia GPU (Linux o Windows con WSL2).",
    "entra": [
        "la pila de las estaciones 4 a 7: el gateway LiteLLM 1.111.0 con su Postgres, el RAG de la estación 5 con su Dockerfile, Prometheus 3.16.0 y Alertmanager 0.35.1 con sus reglas",
        "la lección de seguridad de IA Privada y la ficha del despacho: el servidor de modelos en una VLAN sin puerta de enlace, el ciclo mensual de actualizaciones con regreso al digest anterior y las variables para trabajar sin internet",
        "un TI de dos personas que copia el USB y corre el instalador: no debe tener que decidir nada a mano",
    ],
    "sale": [
        "<code>pila/compose.yaml</code>: la pila del despacho por digest, sin salir a buscar nada y con los secretos fuera",
        "<code>pipeline/empacar.py</code>: el paquete, con cada imagen por su digest, los pesos, el manifiesto con el sha256 de cada archivo y su firma",
        "<code>pipeline/instalar.py</code>: revisar, instalar, probar y regresar, sin internet",
        "<code>pipeline/sin_salida.py</code>: la evidencia de que nada sale (redes, intentos desde adentro y registros)",
        "<code>pipeline/simulacro.py</code>: subir, regresar y una versión rota que regresa sola, con el corte medido",
        "<code>pipeline/variante_gpu.py</code>: la pila para una GPU NVIDIA con vLLM 0.34.0, sin internet, y cuánto pesa su paquete",
    ],
    "escala": [
        {"que": "El servidor sin internet", "ref": "la máquina de las GPUs, en una VLAN sin puerta de enlace; la única zona que sale es la puente, y solo para traer imágenes revisadas",
         "taller": f"un Docker {DOCKER_SRV} dentro de Docker (docker:29-dind) en una red interna; tu Mac le habla por un puente que solo lleva la API de Docker y 4 puertos"},
        {"que": "Cómo llegan las imágenes", "ref": "por la zona puente (3 días de espera, firma, escaneo y SBOM) a un registro local (registry:3) en la zona de gestión",
         "taller": "dentro del paquete, como oci-archive; el instalador las carga directo con docker load, sin registro"},
        {"que": "Plataforma y motor", "ref": "linux/amd64, vLLM 0.34.0 con Qwen3 32B AWQ en 3 L40S",
         "taller": "linux/arm64 (tu Mac), llama.cpp server-b12767 con Qwen3 0.6B en CPU; la variante amd64 con vLLM, en el paso 6"},
        {"que": "El paquete", "ref": f"≈ {DESP_GB:.0f}–{DESP_GB_R:.0f} GB: la imagen de vLLM ({VLLM_GB} GB) y Qwen3 32B AWQ (19.32 GB) son casi todo",
         "taller": f"{GB_V1} GB en {N_ARCH} archivos, con {N_IMG} imágenes (medido)"},
        {"que": "El USB", "ref": "un disco de verdad que alguien lleva en la mano y copia al servidor",
         "taller": "enlaces duros de fabrica/paquetes/ a servidor/usb/: el mismo disco, sin gastar GB otra vez"},
        {"que": "Actualizar", "ref": "cada mes, en la ventana, una réplica a la vez, con regreso al digest anterior si falla",
         "taller": f"subir en {SUBE} s ({CORTE_SUBE} s sin gateway), regresar en {BAJA} s, y una versión rota que regresa sola"},
        {"que": "La firma", "ref": "la llave del integrador; su mitad pública, instalada en el servidor en persona y con la huella comparada por teléfono",
         "taller": "fabrica/llaves/integrador.key (Ed25519, con OpenSSL); su pública en servidor/confianza/"},
    ],
}

# ---------------------------------------------------------------- precálculos
e["precalculos"] = {
    "intro": "Antes de escribir nada, las cuentas de servilleta de una entrega sin internet: cuánto pesa lo que va en el USB, qué tan difícil es falsificar la firma, "
             "cuánto tarda el servidor en revisar cada byte, cuánto disco pide guardar dos versiones, qué trae de nuevo una actualización, cuánto del SLA se come y cuánto pesa el paquete para una GPU. "
             "Cada una en el despacho (con su ficha) y en el dojo (con lo que salió al correr el kit).",
    "cuentas": [
        {"id": "paquete", "pregunta": "¿Cuánto pesa lo que va en el USB?",
         "formula": "paquete = cada imagen comprimida (lo que mide su oci-archive) + los pesos de los modelos + la configuración (unos KB)",
         "ref": {"cuenta": f"el servidor de modelos: la imagen de vLLM 0.34.0 para linux/amd64 ({VLLM_GB} GB, medida con skopeo para esta página) + Qwen3 32B AWQ (19.32 GB) + Qwen3-Embedding-0.6B (1.19 GB), de la ficha; "
                           f"el reranker es otro 0.6B (≈ 1.2 GB si va en bf16, como el de embeddings: supuesto) y los tres usan la misma imagen de vLLM",
                 "valor": f"≈ {DESP_GB:.0f} a {DESP_GB_R:.0f} GB, más Qdrant (no medido). LiteLLM ({GW_AMD} MB), Postgres y Open WebUI (1.65 GB) van a la máquina de la zona de servicio, en su propio paquete"},
         "taller": {"cuenta": f"{N_IMG} imágenes linux/arm64 (motor {MB['motor']} MB, LiteLLM {MB['gateway']}, Postgres {MB['postgres']}, Prometheus {MB['prometheus']}, Alertmanager {MB['alertmanager']} y tu RAG {MB['rag']}) "
                               f"+ los 4 modelos ({miles(MOD_MB)} MB)",
                    "valor": f"{GB_V1} GB en {N_ARCH} archivos, más el manifiesto y su firma"},
         "decide": "Casi todo el peso es el modelo y la imagen del motor; la configuración son KB. Y el USB va en exFAT o ext4: FAT32 no acepta archivos de más de 4 GB, y el tar de vLLM pesa 10.",
         "conceptos": ["oci-archive"], "confirma": "Paso 2: empacar.py imprime lo que pesa cada imagen y el paquete entero."},
        {"id": "firma", "pregunta": "¿Qué tan difícil es falsificar la firma, o la huella que se dicta por teléfono?",
         "formula": "firma Ed25519 = 64 bytes, con ≈ 128 bits de seguridad; la huella que se compara = los primeros 16 caracteres hexadecimales del sha256 de la llave pública = 64 bits; dar con otra llave de la misma huella = probar ≈ 2^64 llaves",
         "ref": {"cuenta": "2^64 ≈ 1.8 × 10^19 llaves, a mil millones por segundo (un supuesto generoso para una sola máquina)",
                 "valor": "≈ 585 años para fabricar una pública cuya huella empiece igual; falsificar la firma misma, mucho más"},
         "taller": {"cuenta": f"MANIFIESTO.sig mide {SIG} bytes; la huella de tu llave es {HUELLA}…",
                    "valor": f"{SIG} bytes firman los {GB_V1} GB: la firma cubre el manifiesto y el manifiesto cubre cada archivo con su sha256"},
         "decide": "Por teléfono bastan 16 caracteres. Lo que no puede pasar es comparar la huella con algo que llegó en el mismo USB que el paquete: quien cambia uno, cambia el otro.",
         "conceptos": ["firma"],
         "comprueba": cmd("openssl pkeyutl -verify -rawin -pubin -inkey servidor/confianza/integrador.pub \\\n  -in fabrica/paquetes/despacho-v1/MANIFIESTO.json -sigfile fabrica/paquetes/despacho-v1/MANIFIESTO.sig\npython mundo/llaves.py ver",
                          L("p2 firma"), "Después del paso 2. La huella de la fábrica y la del servidor son la misma llave: la que instalaste «en persona» en el paso 0.")},
        {"id": "sha", "pregunta": "¿Cuánto tarda el servidor en revisar cada byte antes de creerle?",
         "formula": "tiempo = bytes del paquete ÷ lo rápido que el disco y el procesador calculan sha256",
         "ref": {"cuenta": f"≈ 31 GB al ritmo de tu Mac ({SHA_RIT} GB/s; el servidor del despacho tendrá el suyo)",
                 "valor": f"≈ {SHA_31} s: nada contra una ventana de mantenimiento"},
         "taller": {"cuenta": f"{SHA_GB} GB del USB, archivo por archivo", "valor": f"{SHA_S} s ({SHA_RIT} GB/s)"},
         "decide": "Revisar todo cuesta segundos: no hay razón para saltarse la revisión, ni para revisar solo «los archivos importantes». Un tokenizer de 11 MB con un byte cambiado también importa.",
         "conceptos": ["sha256"],
         "comprueba": cmd(PY("pc sha"), SHA, "Con el paquete v1 en el USB (paso 3).")},
        {"id": "disco", "pregunta": "¿Cuánto disco pide guardar en el servidor la versión actual y la anterior?",
         "formula": "disco = las imágenes desempacadas de la actual + lo que la anterior no comparte con ella + los pesos de las dos (una vez, si son los mismos) + los volúmenes (la base, el índice, Prometheus)",
         "ref": {"cuenta": f"en el peor caso cambia todo: 2 × ≈ {DESP_GB:.0f} GB de paquete, más lo que ocupa cada imagen desempacada",
                 "valor": f"≈ {2 * DESP_GB:.0f} GB de paquetes más el desempacado; un mes típico cambia una o dos imágenes y las dos versiones comparten el resto"},
         "taller": {"cuenta": f"docker system df en el servidor, con la v1: las imágenes ocupan {DF_IMG}",
                    "valor": f"LiteLLM pesa {MB['gateway']} MB comprimida y {GW_DESEMP} desempacada; la v2 solo suma {NUEVOS_KB} KB de capas nuevas (paso 5)"},
         "decide": "El disco se presupuesta por lo desempacado y por dos versiones, no por lo que mide el USB. Y la limpieza la hace el instalador: borra lo más viejo, nunca la actual ni la anterior.",
         "conceptos": ["capas"],
         "comprueba": cmd(f"{SRV_ENV}\ndocker system df\ndu -sh fabrica/cache fabrica/paquetes/despacho-v1 servidor/versiones/v1",
                          DF, "Con la v1 instalada. <code>du</code> cuenta una vez cada archivo con varios nombres (los enlaces duros): por eso la carpeta de la versión instalada casi no suma.")},
        {"id": "capas", "pregunta": "¿Qué trae de nuevo la v2?",
         "formula": "lo nuevo = las capas cuyo digest no estaba en la v1; las imágenes con el mismo digest ya están en el servidor",
         "ref": {"cuenta": f"un mes típico: la configuración y una o dos imágenes; si sube vLLM, su imagen nueva (hasta {VLLM_GB} GB)",
                 "valor": "por la zona puente y el registro local, cada capa viaja una vez: lo que el registro ya tiene no se vuelve a pasar"},
         "taller": {"cuenta": "tu RAG con un arreglo (45 s en vez de 30 para el LLM) y una alerta nueva; las otras 5 imágenes, el mismo digest",
                    "valor": f"{NUEVOS_N} blobs nuevos, {NUEVOS_KB} KB; cambian {CAMBIAN}"},
         "decide": "El paquete del dojo lleva todo cada vez: así cada versión se revisa sola, sin depender de lo que ya está instalado. El servidor solo carga lo que no tiene. Un paquete con solo lo nuevo pesaría KB, pero su revisión dependería de la versión anterior.",
         "conceptos": ["digest"],
         "comprueba": cmd(PY("pc capas"), CAP, "Después de empacar la v2 (paso 5).")},
        {"id": "corte", "pregunta": "¿Cuánto del presupuesto del SLA se come una actualización?",
         "formula": "minutos caídos = corte de cada actualización × actualizaciones en horario hábil; presupuesto = el 1 % del horario hábil del mes",
         "ref": {"cuenta": "SLA del 99 %: el 1 % de 13,200 min = 132 min de presupuesto al mes; el mantenimiento avisado fuera de horario no cuenta, y el despacho actualiza una réplica a la vez (las otras dos siguen contestando)",
                 "valor": "≈ 0 min por actualización si va en la ventana; en horario, con una réplica fuera quedan ≈ 533 preguntas por hora: menos que las 750 de la hora pico"},
         "taller": {"cuenta": f"un solo gateway y un solo motor: subir tardó {SUBE} s, con {CORTE_SUBE} s sin gateway; regresar, {BAJA} s con {CORTE_BAJA} s",
                    "valor": f"si fuera en horario, ≈ {PCT_SLA:.1f} % del presupuesto del mes por actualización; la v3 rota tardó {ROTA} s en regresar sola ({CORTE_ROTA} s de corte)"},
         "decide": "Con una sola copia, cada actualización es un corte: va fuera de horario y avisada. Con réplicas detrás del gateway, se actualiza una a la vez y los abogados no lo notan.",
         "conceptos": ["regreso"], "confirma": "Paso 5: el simulacro mide cada corte con un vigilante que le pregunta al gateway cada segundo."},
        {"id": "tu-gpu", "pregunta": "¿Cuánto pesa el paquete para una GPU, y qué modelo lleva?",
         "formula": "paquete GPU = la imagen de vLLM (linux/amd64) + las demás imágenes en amd64 + los pesos del modelo más grande que cabe (la cuenta de elegir.py, de la estación 7)",
         "ref": {"cuenta": f"una L40S: {L40_MOD} (19.32 GB de pesos) + vLLM ({VLLM_GB} GB) + embeddings y reranker",
                 "valor": f"≈ {DESP_GB:.0f}–{DESP_GB_R:.0f} GB (el precálculo del paso 2)"},
         "taller": {"cuenta": f"una RTX 2060 de 6 GB (Turing, 7.5): {GPU_MOD} con --dtype half, {GPU_KV} tokens de KV cache",
                    "valor": f"vLLM {VLLM_MB} MB + el modelo {GPU_MOD_MB} MB + las demás ≈ {GPU_GB} GB, sin contar tu RAG"},
         "decide": "En una GPU chica, la imagen de vLLM pesa más que el modelo, y no se achica. Se baja una vez, en la fábrica, y viaja por digest: el servidor nunca la busca.",
         "conceptos": ["toolkit"],
         "comprueba": cmd("python pipeline/variante_gpu.py --muestra rtx-2060", GPU, "Con tu <code>variante_gpu.py</code> del paso 6, en la Mac: los tamaños salen de skopeo y de la API de Hugging Face, sin bajar nada pesado.")},
    ],
}

# ---------------------------------------------------------------- conceptos
def c(id_, termino, en, def_, analogia, importa, trampa):
    assert len(def_) <= 220, (id_, len(def_))
    return {"id": id_, "termino": termino, "en": en, "def": def_, "analogia": analogia, "importa": importa, "trampa": trampa}


e["conceptos"] = [
    c("digest", "Digest y etiqueta", "image digest, tag",
      "Una etiqueta (:v1.111.0, :latest) es un nombre que el dueño puede mover a otra imagen mañana. El digest (sha256:…) es la huella del manifiesto: si cambia un byte, cambia el digest.",
      "La etiqueta es «la casa de la esquina»; el digest es el folio de la escritura: la esquina puede cambiar de casa, el folio no.",
      "Con digest, lo que probaste en la fábrica es exactamente lo que arranca el servidor, hoy y en seis meses; y regresar es volver a un digest conocido.",
      "Escribir image: prom/prometheus:latest «porque es la más nueva»: el servidor no la tiene, Docker sale a buscarla y no hay internet."),
    c("indice-plataforma", "Índice multiplataforma y manifiesto de plataforma", "image index (manifest list), platform manifest",
      "Una etiqueta suele apuntar a un índice: una lista con un manifiesto por plataforma (linux/amd64, linux/arm64…). Cada manifiesto tiene su propio digest, distinto del del índice.",
      "Como una obra con edición en inglés y en español: el catálogo tiene un número para la obra y cada edición su propio ISBN.",
      f"El servidor carga una sola plataforma: el paquete guarda el digest de la suya. En el dojo, el motor linux/arm64 es {DIG_MOTOR}…, y el índice de su etiqueta tiene otro (b24873ae…, leído con skopeo inspect --raw en la prueba).",
      "Copiar el digest que muestra la página del registro (el del índice) y compararlo con el de la imagen cargada: no coinciden, porque el servidor tiene el de su plataforma."),
    c("oci-archive", "oci-archive y skopeo", "OCI image layout, skopeo",
      "skopeo copia imágenes entre registros y archivos sin un Docker de por medio. Un oci-archive es un .tar con el formato estándar OCI: index.json, el manifiesto, la config y cada capa.",
      "Como un mueble desarmado en una caja con su lista de piezas: el index.json es la etiqueta de la caja.",
      "La fábrica baja exactamente la plataforma que pides, por digest, y el instalador lee el digest del tar antes de cargarlo.",
      "Bajar con docker pull y docker save en tu Mac «porque es lo mismo»: te trae la plataforma de tu Mac, que no siempre es la del servidor."),
    c("capas", "Capas compartidas, docker save y load", "image layers, docker save, docker load",
      "Una imagen son capas, cada una con su digest. docker save las escribe a un archivo y docker load las carga en otro Docker; las capas que ya tiene no ocupan disco otra vez.",
      "Como un juego de bloques armado por bolsas numeradas: si ya tienes la bolsa 3, solo te hacen falta las nuevas.",
      f"Una versión que solo cambia tu código trae {NUEVOS_KB} KB de capas nuevas en el dojo, y el instalador solo carga las imágenes que el servidor no tiene.",
      f"Calcular el disco del servidor por lo que mide el paquete: desempacada, una imagen pesa varias veces más (LiteLLM: {MB['gateway']} MB en el USB, {GW_DESEMP} en el servidor)."),
    c("sha256", "sha256 como huella", "SHA-256 hash",
      "Una función que convierte un archivo de cualquier tamaño en 64 caracteres hexadecimales. Un byte distinto da una huella completamente distinta, y nadie sabe fabricar dos archivos con la misma.",
      "Como una huella digital: no dice cómo es la persona, pero la distingue de cualquier otra.",
      "Es lo único que delata un tokenizer con un byte cambiado: mide lo mismo, abre bien y cuenta mal.",
      "Revisar el tamaño o la fecha en lugar del sha256: la copia que se reanudó mide exactamente lo mismo."),
    c("manifiesto", "El manifiesto del paquete", "manifest",
      "MANIFIESTO.json: la lista de todo lo que trae el paquete, cada archivo con sus bytes y su sha256 y cada imagen con su digest. Firmarlo a él firma todo lo que nombra.",
      "Como la lista de empaque firmada de una mudanza: con ella revisas caja por caja, y no puede sobrar ni faltar ninguna.",
      "El instalador rechaza un archivo que sobra, uno que falta o uno con otra huella, antes de cargar nada.",
      "Revisar solo lo que el manifiesto dice: un archivo que no está en la lista (las «notas del viernes») también es un problema."),
    c("firma", "Firma digital: llave privada y pública", "digital signature, Ed25519",
      "Con la llave privada se firma; con la pública cualquiera comprueba la firma, pero no puede firmar. Ed25519 da firmas de 64 bytes; openssl pkeyutl -sign -rawin firma el archivo completo.",
      "Como el sello de un notario: solo él puede sellar, y cualquiera con su registro comprueba que el sello es suyo.",
      "El servidor solo cree lo que firmó tu llave: un paquete cambiado en el camino, o armado por alguien más, no pasa.",
      "Creer que firmar esconde el contenido: la firma no cifra nada. El paquete se lee igual; lo que ya no se puede es cambiarlo sin que se note."),
    c("raiz-confianza", "Raíz de confianza", "root of trust, trust anchor",
      "La llave pública que el servidor acepta, instalada en persona el día 1 (en el dojo, servidor/confianza/). Nunca se toma del paquete: quien falsifica uno pondría también su propia pública.",
      "Como la firma registrada en el banco: el cajero la compara con la que dejaste en la sucursal, no con una que venga en el cheque.",
      "Es lo que hace que la firma valga algo; por eso la huella se compara por teléfono, por otro camino que el del USB.",
      "Agregar al instalador «si el paquete trae una .pub, úsala»: desde ese día cualquiera puede firmar con la suya."),
    c("rotar", "Rotar una llave", "key rotation",
      "Cambiar la llave de firma por una nueva: la pública nueva entra al servidor en persona y la vieja sale de la confianza. Lo firmado con la vieja ya no pasa: se firma otra vez.",
      "Como cambiar la chapa cuando se pierde una copia de la llave: aunque nadie la haya usado, ya no sabes quién la tiene.",
      "Una llave privada que viajó en un USB ya no es secreta: si no se rota, cualquiera que copió el USB puede firmar paquetes que el servidor acepta.",
      "Solo borrar la llave del paquete y seguir: la copia ya salió, y el servidor sigue confiando en la vieja."),
    c("air-gap", "Zona sin salida", "air gap, network isolation",
      "Una máquina sin ninguna ruta a internet: no resuelve nombres ni abre conexiones afuera. Lo que necesita llega en un disco o por una zona puente controlada.",
      "Como un archivo sin ventanas ni teléfono: lo que entra, entra por la puerta y con registro.",
      "El despacho promete que el servidor que lee los expedientes no tiene ruta a internet. La ficha lo dice así, y no «air-gapped», porque otras zonas sí tienen dos salidas a Microsoft.",
      "Que el motor «baje el modelo al arrancar» (-hf): en una laptop funciona; en el servidor termina con «Could not establish connection»."),
    c("pull-never", "pull_policy: never", "Compose pull policy",
      "Le dice a Docker Compose que nunca baje una imagen: si no está cargada en el servidor, el servicio no arranca y dice cuál falta. Sin ella, Compose saldría a buscarla.",
      "Como una cocina que solo usa lo que hay en la despensa: si falta un ingrediente, avisa; no manda a nadie a la tienda.",
      "Una imagen que falta truena en el momento y con su nombre, en vez de esperar un internet que no existe.",
      "Pensar que con el digest basta: si esa imagen no está, Compose también saldría a buscarla por su digest."),
    c("secretos", "Secretos fuera del paquete", "secrets management",
      "Las contraseñas y claves (Postgres, la maestra del gateway, la del motor) se crean en el servidor la primera vez y se montan desde ahí. El paquete solo dice dónde buscarlas: ${SECRETOS}.",
      "Como mandar los planos de una casa sin las llaves: las llaves se hacen en la obra y se quedan ahí.",
      "El paquete se puede copiar, revisar y archivar sin que nadie vea una contraseña; y una versión nueva o un regreso usan los mismos secretos (la base ya se creó con ellos).",
      "Meter un .env con contraseñas en pila/ «para que funcione a la primera»: todo lo de pila/ viaja en el paquete."),
    c("humo", "Prueba de humo", "smoke test",
      "Una prueba corta, de punta a punta, justo después de arrancar: ¿el gateway contesta?, ¿el RAG responde con una cita?, ¿Prometheus lee al motor? Si falla, la versión no se queda.",
      "Como prender la estufa recién instalada y ver que salga flama antes de irte.",
      "La v3 rota pasó la firma, los sha256 y los digests; solo la prueba de humo vio que el gateway buscaba al motor en el puerto equivocado.",
      "Que la prueba sea «los contenedores están arriba»: un gateway sano que no llega al motor también está arriba."),
    c("regreso", "Regreso y versión anterior", "rollback, N-1",
      "Volver a la versión que corría antes. Sin internet solo se puede si el servidor guarda su carpeta y sus imágenes: por eso el instalador nunca borra la anterior.",
      "Como guardar el borrador anterior antes de mandar el nuevo a la imprenta.",
      "Es el plan B de cada actualización; la ficha del despacho lo pide: regreso al digest anterior si falla.",
      "Liberar disco borrando «las versiones viejas»: todo sigue funcionando hasta el día en que la nueva sale mal."),
    c("deriva", "Deriva de configuración", "configuration drift",
      "Cuando lo que corre en el servidor ya no es lo que se entregó: un cambio a mano, una imagen «rapidita», un archivo editado. Nadie lo firmó y la siguiente versión lo pisa.",
      "Como una receta que alguien «mejoró» en la cocina sin anotarlo: el día que sale mal, nadie sabe qué cambió.",
      "El instalador y verificar.py comparan lo instalado contra el manifiesto firmado: un cambio a mano se ve, y reinstalar lo deshace.",
      "Arreglar «solo esta vez» en el servidor: el cambio no está en la fábrica, y la siguiente versión lo borra sin que nadie sepa que existía."),
    c("telemetria", "Telemetría y llamadas a casa", "telemetry, phone home",
      "Lo que un programa manda por su cuenta a su fabricante (estadísticas de uso) o baja al arrancar (tablas, modelos). Sin salida, cada intento es un error, una espera o un aviso.",
      "Como una aplicación que busca actualizaciones cada vez que la abres: sin señal, tarda o se queja.",
      "Por eso las variables de la ficha (HF_HUB_OFFLINE=1, VLLM_NO_USAGE_STATS=1, LITELLM_LOCAL_MODEL_COST_MAP=True…), y por eso se prueba: registros, intentos a propósito y el firewall.",
      "Dar por apagada la telemetría porque pusiste una variable: siempre hay una llamada que nadie documentó (la ficha lo dice), así que se mira."),
    c("toolkit", "NVIDIA Container Toolkit", "NVIDIA Container Toolkit, gpus: all",
      "Lo que deja a un contenedor usar la GPU de la máquina: con él, gpus: all en Compose (o --gpus all) le pasa la tarjeta y el driver. El driver es de la máquina, no de la imagen.",
      "Como el contacto de la cocina: el aparato (la imagen) trae su motor; la corriente (el driver) es de la casa.",
      "La imagen de vLLM 0.34.0 trae CUDA 13.0.3, que pide un driver de NVIDIA de la rama 580 o más nueva en la máquina (ficha del despacho).",
      "Meter un driver en la imagen, o instalar uno de Linux dentro de WSL: el driver es el de la máquina (en WSL2, el de Windows)."),
]

# ---------------------------------------------------------------- el mundo
e["mundo"] = {
    "resumen": "El kit trae las dos máquinas, para que lo único que escribas sea la entrega. <b>La fábrica</b> es tu Mac, con internet: ahí se bajan las imágenes y los pesos, se construye tu RAG y se firma el paquete. "
               f"<b>El servidor del despacho</b> es un Docker {DOCKER_SRV} de verdad metido en un contenedor (<code>docker:29-dind</code>, Docker dentro de Docker) que vive en una red interna de Docker: "
               "Docker no le da puerta de enlace, así que ni él ni nada de lo que arranque llega a internet. Tu Mac le habla por un <b>puente</b> que solo lleva la API de Docker y los puertos de la pila. "
               "Adentro corre todo de verdad: llama.cpp con Qwen3 0.6B en CPU, LiteLLM 1.111.0, Postgres 17, tu RAG, Prometheus 3.16.0 y Alertmanager 0.35.1. "
               "Tu instalador y el simulacro corren dentro de <b>la zona</b> (<code>python mundo/red.py correr --</code>, un perfil de sandbox-exec de macOS sin salida a internet): tu propio código tampoco puede ir a buscar nada. "
               f"Como el motor corre en CPU dentro del servidor, el RAG contesta en ≈ {RAG_MIN}–{RAG_MAX} s.",
    "trae": [
        {"que": "mundo/servidor.py", "detalle": "<code>arrancar</code>, <code>estado</code>, <code>probar</code> (desde adentro: huggingface.co, 1.1.1.1, el registro de Docker y un <code>docker pull</code> tienen que fallar), <code>parar</code> y <code>borrar</code>. "
                                                  "El puente es socat con <code>-t 3600</code>: por omisión corta medio segundo después de que un lado cierra, y la salida de un <code>docker exec</code> largo llegaba cortada."},
        {"que": "mundo/llaves.py y mundo/usb.py", "detalle": "La llave de firma: <code>crear</code> (la tuya y su pública en el servidor, como el día 1), <code>ver</code> (las huellas), <code>confiar</code> (una pública nueva, en persona) y <code>rotar</code>. "
                                                               "<code>usb.py copiar despacho-v1</code> lleva un paquete de la fábrica a <code>servidor/usb/</code> con enlaces duros."},
        {"que": "mundo/pila.py y mundo/red.py", "detalle": "Lo que tu instalador usa y no escribe: crear los secretos en el servidor, la clave del RAG en el gateway, esperar a que la pila esté sana y leer logs. "
                                                             "<code>red.py correr --</code> corre un comando dentro de la zona y anota cada intento de salir de un Python de ahí."},
        {"que": "mundo/novedades.py", "detalle": "Lo que trae cada versión: <code>v2</code> (tu RAG le da 45 s al LLM en vez de 30 y Prometheus estrena una alerta) y <code>rota</code> (una copia de la pila con el gateway buscando al motor en el puerto 8081: todo pasa la revisión y solo la prueba de humo lo ve)."},
        {"que": "pila/ y rag/", "detalle": "<code>imagenes.yaml</code> (qué imágenes, por etiqueta, y la plataforma), <code>gateway.yaml</code>, <code>prometheus.yml</code>, <code>reglas.yml</code> y <code>alertmanager.yml</code>, dados; "
                                           "<code>compose.yaml</code> lo escribes tú. <code>rag/</code> es tu RAG de la estación 5 con su Dockerfile: la base por digest y sin modelos adentro."},
        {"que": "pipeline/elegir.py y mundo/nvidia/", "detalle": "La cuenta de la estación 7: qué modelo cabe en una GPU leída de nvidia-smi, y muestras de nvidia-smi (RTX 2060, T4, RTX 3060, RTX 4090, L40S y GTX 1080) para probar en la Mac."},
        {"que": "verificar.py y romper.py", "detalle": "Los 9 checks (de <code>mundo</code> a <code>gpu</code>; <code>rechazos</code> arma 6 paquetes alterados que no ves) y las 6 fallas: el USB dañado, otra llave, latest a mano en el servidor, el motor que baja de internet, sin la versión anterior y la llave dentro del paquete."},
    ],
    "tu_pipeline": [
        {"archivo": "pila/compose.yaml", "hace": "Paso 1: la pila del despacho por digest, pull_policy never, los pesos de solo lectura, los secretos de ${SECRETOS} y dos redes."},
        {"archivo": "pipeline/empacar.py", "hace": "Paso 2: cada imagen por el digest de su plataforma (skopeo), tu RAG construido, los pesos, el manifiesto y la firma."},
        {"archivo": "pipeline/instalar.py", "hace": "Paso 3: revisar (firma, archivos, secretos, imágenes, compose), instalar, la prueba de humo y el regreso automático."},
        {"archivo": "pipeline/sin_salida.py", "hace": "Paso 4: las redes, intentos de salir desde adentro y los registros de cada pieza, en resultados/sin_salida.json."},
        {"archivo": "pipeline/simulacro.py", "hace": "Paso 5: subir a la v2, regresar, subir otra vez y la v3 rota que regresa sola, con el corte medido."},
        {"archivo": "pipeline/variante_gpu.py", "hace": "Paso 6: pila-gpu/ con vLLM 0.34.0 sin internet y cuánto pesa su paquete."},
    ],
    "requisitos": [
        f"Una Mac con Apple Silicon (el servidor del dojo es linux/arm64), Docker Desktop abierto y Python 3.10 o más nuevo (se probó con {PYV})",
        f"OpenSSL 3 o más nuevo (<code>brew install openssl@3</code>; el <code>openssl</code> de macOS es LibreSSL y no firma con Ed25519 así). Se probó con {OPENSSL}",
        f"≈ 12 GB libres y los puertos 23750, 24000, 29090, 29093 y 29932; internet en la fábrica para bajar ≈ {BAJA_GB:.1f} GB de imágenes y {miles(MOD_MB)} MB de modelos (DOJO_MODELOS=… los enlaza de otra estación)",
        "Para el paso 6 con GPU (opcional): una NVIDIA de compute capability 7.5 o más (Turing en adelante) en Linux, o en Windows con WSL2, con Docker y el NVIDIA Container Toolkit, y ≈ 15 GB libres para el paquete de la variante",
    ],
    "sustituciones": [
        {"nube": "El servidor de modelos en una VLAN sin puerta de enlace", "local": "Docker dentro de Docker en una red interna de Docker, con un puente", "diferencia": "La misma regla: nada sale. El puente solo lleva la API de Docker y los puertos de la pila; en el despacho, el TI llega por la zona de gestión."},
        {"nube": "La zona puente (3 días de espera, firma, escaneo y SBOM) y un registro local registry:3 en la zona de gestión", "local": "El paquete con cada imagen como oci-archive; el instalador la carga directo con docker load",
         "diferencia": "El dojo se salta el registro. En el despacho, la puente revisa y empuja al registro, y el servidor jala de ahí por digest; lo que el registro ya tiene no se vuelve a pasar. La firma, los digests y el regreso son los mismos."},
        {"nube": "Un disco USB que alguien lleva y copia", "local": "Enlaces duros de fabrica/paquetes/ a servidor/usb/", "diferencia": "El mismo archivo con dos nombres: no gasta GB otra vez. Nunca se escribe dentro de uno: cambiarían todas sus copias."},
        {"nube": "linux/amd64, vLLM 0.34.0 con Qwen3 32B AWQ en 3 L40S", "local": "linux/arm64, llama.cpp server-b12767 con Qwen3 0.6B en CPU", "diferencia": "La entrega es la misma; el paso 6 arma la variante amd64 con vLLM. El reranker del dojo es el cuantizado para arm64 (model_qint8_arm64.onnx)."},
        {"nube": "Una réplica a la vez detrás del gateway", "local": "Un solo motor y un solo gateway", "diferencia": f"En el dojo cada actualización corta el servicio ≈ {float(CORTE_SUBE):.0f} s; en el despacho, con 3 réplicas, se saca una de la rotación a la vez."},
        {"nube": "El registro del firewall en «negar y registrar»", "local": "sin_salida.py: intentos a propósito desde adentro, los registros de cada pieza y lo que anotó la zona", "diferencia": "La prueba del despacho es su firewall; la del dojo, la misma pregunta hecha desde cada red de la pila."},
    ],
    "arranque": "unzip ia-privada-entrega.zip && cd ia-privada-entrega\npython3 -m venv .venv && source .venv/bin/activate\npip install -r requirements.txt\n"
                f"python mundo/modelos.py              # 4 modelos, {miles(MOD_MB)} MB (DOJO_MODELOS=… los enlaza de otra estación)\n"
                "python mundo/servidor.py arrancar    # el servidor del despacho, sin internet\npython mundo/llaves.py crear         # tu llave de firma y su pública en el servidor\npython verificar.py mundo",
    "python": "python",
}

# ---------------------------------------------------------------- el guiado
G = []
G.append(dict(n=0, id="mundo", titulo="La fábrica, el servidor sin internet y tu llave",
    objetivo="El entorno con OpenSSL 3 o más nuevo, los 4 modelos con su sha256, el servidor del despacho arriba y sin salida, y tu llave de firma.",
    conceptos=["air-gap"],
    explica="El kit trae dos máquinas. <b>La fábrica</b> es tu Mac, con internet: ahí se baja todo y se arma el paquete. <b>El servidor del despacho</b> es un Docker de verdad dentro de un contenedor "
            "(Docker dentro de Docker) que vive en una red interna de Docker: no tiene puerta de enlace, así que nada de lo que corra ahí llega a internet. "
            "Tu Mac le habla por un puente que solo lleva la API de Docker (127.0.0.1:23750) y los puertos de la pila. "
            "<code>mundo/llaves.py crear</code> hace tu llave de firma (Ed25519, con OpenSSL) y deja su mitad pública en <code>servidor/confianza/</code>: es el día 1, cuando se la instalas al TI en persona.",
    codigo=[],
    comandos=[
        cmd("python3 -m venv .venv && source .venv/bin/activate\npip install -r requirements.txt\npython --version && openssl version && docker version --format \"Docker {{.Server.Version}}\"",
            P0V, "En tu Mac solo se instala pyyaml: el gateway, el motor, el RAG y la vigilancia viajan como imágenes."),
        cmd("python mundo/modelos.py", L("p0 modelos"), "Cada archivo de una revisión fija de Hugging Face, comparado con su sha256. En la prueba se enlazaron de otra estación (DOJO_MODELOS)."),
        cmd("python mundo/servidor.py arrancar", SRV, "La primera vez baja docker:29-dind y el puente a la fábrica."),
        cmd("python mundo/servidor.py probar", PARED, "Desde adentro del servidor: ni un nombre de internet, ni una IP pública, ni el registro de Docker."),
        cmd("python mundo/llaves.py crear", L("p0 llaves")),
        cmd(f"{V} mundo", L("p0 verificar")),
        cmd(f"{V} pila paquete", L("p0 esqueleto"), "Es lo esperado: el esqueleto todavía no tiene pila ni paquete."),
    ],
    verifica="<code>verificar.py mundo</code> en verde: Python 3.10 o más, pyyaml, OpenSSL 3 o más nuevo, Docker, el servidor arriba en una red interna y sin salida, los 4 modelos con su sha256 y tu llave (la privada en 0600, la pública en el servidor).",
    ojo="Si <code>verificar.py mundo</code> dice LibreSSL, es el <code>openssl</code> de macOS: <code>brew install openssl@3</code> y que el de Homebrew vaya primero en tu PATH. "
        "Si el disco anda justo (pide ≈ 12 GB), <code>python mundo/servidor.py borrar</code> libera todo lo del servidor; al terminar el día, <code>parar</code>.",
))

G.append(dict(n=1, id="pila", titulo="La pila del despacho, por digest y sin buscar nada",
    objetivo="pila/compose.yaml: los 6 servicios con su imagen por digest desde imagenes.env, pull_policy never, los pesos de solo lectura, los secretos de ${SECRETOS} y dos redes.",
    conceptos=["digest", "pull-never", "secretos", "air-gap"],
    explica="La pila es la de las estaciones 4 a 7, escrita para un servidor sin internet. Cuatro reglas: "
            "<b>1) Cada imagen por digest.</b> <code>image: ${IMG_MOTOR:?…}</code>: la variable la escribe tu <code>empacar.py</code> en <code>imagenes.env</code> como <code>nombre@sha256:…</code>, y el <code>:?</code> detiene Compose si falta. "
            "<b>2) pull_policy: never.</b> Si una imagen no está en el servidor, que truene aquí, no que salga a buscarla. "
            "<b>3) Nada se baja al arrancar.</b> El motor lee el modelo del paquete (<code>-m /modelos/chat/…</code>, montado de <code>../modelos</code> de solo lectura), nunca de Hugging Face (<code>-hf</code>); "
            "y el gateway lleva <code>LITELLM_LOCAL_MODEL_COST_MAP=True</code>, <code>LITELLM_OFFLINE_MODE=true</code> (el interruptor general, documentado) y, de extra, <code>LITELLM_TELEMETRY_DISABLED</code>: en la prueba, sin la primera, LiteLLM intentó tres veces bajar de GitHub su tabla de precios (<code>Failed to fetch remote model cost map</code>) antes de seguir con su copia. "
            "<b>4) Los secretos, fuera.</b> Las contraseñas salen de <code>${SECRETOS}</code> (<code>servidor/secretos/</code>, las crea el instalador en el servidor). "
            "Y dos redes: <code>pila</code>, interna (el motor y la base viven solo ahí), y <code>oficina</code>, donde se asoman con su puerto el gateway, el RAG, Prometheus y Alertmanager; en el despacho, oficina es la LAN, que tampoco sale.",
    codigo=[archivo("pila/compose.yaml", "yaml", "El bloque <code>x-comun</code> junta lo que repiten todos; cada servicio lo trae con <code>&lt;&lt;: *comun</code>.")],
    comandos=[
        cmd("SECRETOS=$PWD/servidor/secretos docker compose -f pila/compose.yaml --env-file .taller/imagenes-prueba.env config --no-env-resolution --images",
            L("p1 config"), "Con un <code>imagenes.env</code> de prueba (digests de relleno, lo deja <code>verificar.py pila</code>): Compose arma cada imagen desde su variable."),
        cmd(f"{V} pila", L("p1 verificar")),
    ],
    verifica="<code>verificar.py pila</code> en verde: los 6 servicios de <code>imagenes.yaml</code>, cada imagen de una variable ${IMG_…} con digest, pull_policy never en todos, ningún comando que baje algo al arrancar, solo el gateway, el RAG, Prometheus y Alertmanager con puerto, "
             "el motor y la base solo en redes internas, los pesos de solo lectura, rag.env montado y los secretos de ${SECRETOS}.",
    ojo="Si Compose dice <code>required variable IMG_… is missing</code>, es el <code>:?</code> haciendo su trabajo: falta <code>imagenes.env</code>. Y no publiques el puerto del motor «para probar»: al motor solo le habla el gateway.",
    en_pagina={"conceptos": ["digest", "pull-never", "secretos", "air-gap"], "del_paso0": [3]}))

G.append(dict(n=2, id="empacar", titulo="La fábrica: el paquete, su manifiesto y su firma",
    objetivo="pipeline/empacar.py: cada imagen por el digest de su plataforma en un oci-archive, tu RAG construido, los pesos enlazados, MANIFIESTO.json con el sha256 de cada archivo y MANIFIESTO.sig.",
    conceptos=["indice-plataforma", "oci-archive", "sha256", "manifiesto", "firma"],
    explica="La fábrica es el único lugar donde se baja algo. Para cada imagen de <code>imagenes.yaml</code>: "
            "<code>skopeo inspect --raw</code> lee lo que hay detrás de la etiqueta; si es un <b>índice multiplataforma</b>, toma el digest de la entrada linux/arm64 (el del servidor del dojo), no el del índice. "
            "<code>skopeo copy --override-os --override-arch --preserve-digests</code> la escribe como <b>oci-archive</b> en <code>fabrica/cache/&lt;digest&gt;.tar</code>: si ya está, no la vuelve a bajar. "
            "Tu RAG no está en ningún registro: se construye (<code>docker build --platform</code>) y se guarda con <code>docker save --platform</code>. "
            "Los pesos se enlazan (enlace duro: el mismo archivo con dos nombres) y todo queda en <code>fabrica/paquetes/despacho-v1/</code>. "
            "Al final, el <b>manifiesto</b>: cada archivo con sus bytes y su <b>sha256</b>, cada imagen con su digest. Y la <b>firma</b>: <code>openssl pkeyutl -sign -rawin</code> con tu llave privada sobre los bytes exactos de MANIFIESTO.json. "
            "Si en <code>pila/</code> hay una llave privada, empacar se niega: la llave del integrador nunca viaja.",
    codigo=[archivo("pipeline/empacar.py", "python")],
    comandos=[
        cmd("python pipeline/empacar.py v1", EMP, f"La primera vez baja ≈ {BAJA_GB:.1f} GB de imágenes (≈ 6 min en la prueba); las siguientes salen de <code>fabrica/cache/</code> por su digest, en segundos."),
        cmd("ls -la fabrica/paquetes/despacho-v1/ fabrica/paquetes/despacho-v1/imagenes/\ncat fabrica/paquetes/despacho-v1/imagenes.env\nhead -c 900 fabrica/paquetes/despacho-v1/MANIFIESTO.json\nwc -c fabrica/paquetes/despacho-v1/MANIFIESTO.sig",
            L("p2 paquete"), f"Lo que va en el USB. La firma mide {SIG} bytes."),
        cmd("openssl pkeyutl -verify -rawin -pubin -inkey servidor/confianza/integrador.pub \\\n  -in fabrica/paquetes/despacho-v1/MANIFIESTO.json -sigfile fabrica/paquetes/despacho-v1/MANIFIESTO.sig\npython mundo/llaves.py ver",
            L("p2 firma"), "Lo mismo que hará el servidor: verificar con la pública que ya tiene, no con una que venga en el paquete."),
        cmd(f"{V} paquete", L("p2 verificar")),
    ],
    verifica="<code>verificar.py paquete</code> en verde: cada paquete de <code>fabrica/paquetes/</code> firmado con tu llave, sin archivos de más ni de menos, cada sha256 igual al del manifiesto, ninguna llave adentro, cada tar con el digest que dice el manifiesto y <code>imagenes.env</code> con una línea por imagen.",
    ojo="El digest que guardas es el de la plataforma: compáralo con el <code>index.json</code> de su tar (lo que revisa el instalador). Y nunca edites un archivo dentro de <code>fabrica/paquetes/</code>: es un enlace duro de <code>modelo/</code> o de <code>fabrica/cache/</code>, y cambiarías todas sus copias.",
    en_pagina={"conceptos": ["indice-plataforma", "oci-archive", "sha256", "manifiesto", "firma"], "precalculos": ["paquete", "firma"]}))

G.append(dict(n=3, id="instalar", titulo="El instalador: revisar antes de creer, instalar y probar",
    objetivo="pipeline/instalar.py: revisar (firma, archivos, secretos, imágenes, compose), instalar sin internet, la prueba de humo y el regreso automático si falla.",
    conceptos=["raiz-confianza", "rotar", "capas", "humo"],
    explica="El instalador corre en el servidor y no le cree nada al USB hasta revisarlo, en este orden: "
            "<b>1) firma</b>, con las públicas de <code>servidor/confianza/</code> (la <b>raíz de confianza</b>: nunca una que venga en el paquete); "
            "<b>2) archivos</b>, ni de más ni de menos, cada uno con sus bytes y su sha256; <b>3) secretos</b>: ninguna llave privada adentro; "
            "<b>4) imágenes</b>: cada tar dice en su index.json el digest del manifiesto, y la plataforma es la del servidor; <b>5) compose</b>: cada servicio con una imagen del manifiesto y pull_policy never. "
            "Después instala: <code>docker load</code> de las imágenes que el servidor no tiene (las <b>capas</b> que ya están no se cargan otra vez), la versión en <code>servidor/versiones/v1/</code>, los secretos que falten, la pila arriba, la clave del RAG y la <b>prueba de humo</b>: "
            "el gateway contesta, el RAG responde con cita y Prometheus lee al motor. Si falla y había una versión anterior, regresa a ella solo. "
            f"Un detalle de Docker {DOCKER_SRV}: con su almacén de containerd, <code>docker load</code> deja como Id de la imagen el digest del manifiesto de su plataforma, sin RepoDigests; aun así, <code>nombre@sha256:&lt;ese digest&gt;</code> la encuentra y arranca con pull_policy never. No hace falta un registro. "
            "Si un día la llave privada se expone, se <b>rota</b>: llave nueva, su pública al servidor en persona, y el servidor deja de confiar en la vieja (la falla «llave en el paquete»).",
    codigo=[archivo("pipeline/instalar.py", "python")],
    comandos=[
        cmd("python mundo/usb.py copiar despacho-v1", L("p3 usb"), "El USB: los archivos del paquete, el manifiesto y su firma."),
        cmd(f"time {ZONA} python pipeline/instalar.py revisar servidor/usb/despacho-v1", REV, f"Dentro de la zona, sin internet. Revisar {GB_V1} GB tardó {REV_S:.0f} s."),
        cmd(f"time {ZONA} python pipeline/instalar.py instalar servidor/usb/despacho-v1", INS,
            f"La primera vez tardó {mmss(INS_S)}: carga las {N_IMG} imágenes, LiteLLM crea sus tablas y el RAG arma su índice. El motor corre en CPU dentro del servidor."),
        cmd("python mundo/servidor.py estado\npython pipeline/instalar.py estado", EST, f"En el servidor, LiteLLM ocupa {GW_DESEMP} desempacada (en el USB, {MB['gateway']} MB)."),
        cmd(f"{V} usb rechazos instalada", L("p3 verificar"), "<code>rechazos</code> arma 6 copias alteradas del paquete y pide que tu <code>revisar</code> rechace cada una con su motivo, sin cargar nada."),
    ],
    verifica="<code>verificar.py usb</code>, <code>rechazos</code> e <code>instalada</code> en verde: el paquete del USB pasa la revisión con las llaves del servidor y tu instalador está de acuerdo; "
             "6 paquetes alterados (un byte, el manifiesto editado, un archivo de más, otra llave, latest y una llave privada) rechazados cada uno con su motivo, sin cargar imágenes ni tocar estado.json; "
             "y la versión instalada con sus 6 servicios sanos, las imágenes del manifiesto, los archivos sin cambios y el RAG contestando con cita.",
    ojo="<code>revisar</code> solo lee: si carga una imagen o escribe <code>estado.json</code>, <code>rechazos</code> falla. Y nunca desactives una revisión para que algo «pase»: si el instalador rechaza, el rechazo es la noticia.",
    en_pagina={"conceptos": ["raiz-confianza", "rotar", "capas", "humo"], "precalculos": ["sha", "disco"]}))

G.append(dict(n=4, id="sin-salida", titulo="La prueba de que nada sale",
    objetivo="pipeline/sin_salida.py: las redes de la pila, intentos de salir desde adentro, los registros de cada pieza y sus avisos, en resultados/sin_salida.json.",
    conceptos=["telemetria", "air-gap"],
    explica="Que el servidor «no tenga internet» es una promesa; esto la convierte en evidencia que el despacho puede archivar. Tres preguntas: "
            "<b>¿las redes están cerradas?</b> (<code>docker network inspect</code>: la red pila tiene que ser interna); "
            "<b>¿desde adentro se puede salir?</b>: un contenedor desechable en cada red, con una imagen que ya está en el servidor (la de tu RAG: trae Python) y <code>--pull never</code>, intenta resolver huggingface.co, abrir 1.1.1.1:443 y el registro de Docker; como control, tiene que llegar al gateway por adentro; "
            "<b>¿alguna pieza intentó salir por su cuenta?</b>: los registros de cada servicio (<code>Failed to fetch</code>, <code>huggingface.co</code>, <code>Could not establish connection</code>…). "
            f"Aparte van los <b>avisos de telemetría</b>: onnxruntime, dentro de tu RAG, escribe «{AVISO_ORT}»: el aviso es sobre su identificador local, no sobre la red, pero delata que esa pieza trae telemetría: las versiones recientes de onnxruntime en Linux incluyen la telemetría de Microsoft (1DS), que con salida mandaría eventos. Aquí no tiene a dónde, y por eso no aparece como intento en los registros. Apagarla no está documentado como una variable oficial; la garantía es la pared.",
    codigo=[archivo("pipeline/sin_salida.py", "python")],
    comandos=[
        cmd("python pipeline/sin_salida.py", SAL, "La red de la oficina no es interna (ahí se asoman los abogados), pero desde ella tampoco se sale: el servidor entero vive en una red sin puerta de enlace."),
        cmd(f"{V} {CK_SAL}", L("p4 verificar")),
    ],
    verifica=f"<code>verificar.py {CK_SAL}</code> en verde: <code>resultados/sin_salida.json</code> de la versión que corre, con ok; la red pila interna; nada salió desde ninguna red y el control de adentro sí llegó; el log del gateway sin «Failed to fetch» y la zona sin intentos anotados.",
    ojo="Una prueba de «no sale» que tampoco llega al gateway no prueba nada: por eso el control de adentro. Y un aviso de telemetría no se esconde: se anota, y en el despacho se apaga con su variable si existe.",
    en_pagina={"conceptos": ["telemetria"]}))

G.append(dict(n=5, id="simulacro", titulo="Actualizar y regresar, sin internet",
    objetivo="pipeline/simulacro.py: subir de v1 a v2, regresar, subir otra vez y una v3 rota que regresa sola, midiendo cuánto tarda cada una y cuánto tiempo el gateway no contesta.",
    conceptos=["regreso", "deriva"],
    explica="La v2 trae lo que haría un mes de trabajo: tu RAG con un arreglo (le da 45 s al LLM en vez de 30) y una alerta nueva. Se empaca igual que la v1: las 5 imágenes que no cambiaron salen de la cache con el mismo digest, y solo tu RAG es nuevo. "
            "La v3 es la v2 con el gateway buscando al motor en el puerto 8081: pasa la firma, los sha256 y los digests; solo la prueba de humo la ve. "
            "El simulacro corre los cuatro pasos con un <b>vigilante</b> que le pregunta al gateway cada segundo y anota la racha más larga sin respuesta (el corte). "
            "El <b>regreso</b> funciona sin internet porque el servidor guarda la carpeta y las imágenes de la anterior. Y todo lo que corre sale de un paquete firmado: un cambio a mano en el servidor es <b>deriva</b>, y reinstalar lo deshace.",
    codigo=[archivo("pipeline/simulacro.py", "python")],
    comandos=[
        cmd("python mundo/novedades.py v2", L("p5 novedades")),
        cmd("time python pipeline/empacar.py v2", EMP2, f"{EMP2_S:.0f} s: las imágenes que no cambiaron ya estaban en la cache, por su digest."),
        cmd("python mundo/usb.py copiar despacho-v2", L("p5 usb v2")),
        cmd("python mundo/novedades.py rota\npython pipeline/empacar.py v3 --pila pila-rota | tail -1\npython mundo/usb.py copiar despacho-v3", L("p5 rota")),
        cmd(f"time {ZONA} python pipeline/simulacro.py", SIMU,
            f"≈ {SIM_S / 60:.0f} min. La v3 falló su prueba de humo ({ERR_ROTA}: el gateway no llega al motor) y regresó sola a la v2."),
        cmd("python pipeline/instalar.py estado", L("p5 estado"), "El historial: cada instalación, el regreso y el regreso automático, con su prueba de humo."),
        cmd("python pipeline/sin_salida.py", L("p5 sin salida v2"), "La evidencia se vuelve a sacar con la versión que quedó."),
        cmd(f"{V} regreso instalada {CK_SAL}", L("p5 verificar")),
    ],
    verifica=f"<code>verificar.py regreso</code>, <code>instalada</code> y <code>{CK_SAL}</code> en verde: el simulacro salió como debe (v2, regreso a v1, v2 otra vez y la v3 rota que regresa sola), la anterior lista sin internet (su carpeta y todas sus imágenes en el servidor), "
             "un regreso automático en el historial, la v2 sana y la evidencia de que nada sale, de la v2.",
    ojo="Corre el simulacro con la v1 instalada y los tres paquetes en el USB, y sin una falla de <code>romper.py</code> activa. Si tu <code>instalar</code> regresa pero deja <code>estado.json</code> diciendo v3, el siguiente regreso iría a la versión equivocada.",
    en_pagina={"conceptos": ["regreso", "deriva"], "precalculos": ["capas", "corte"]}))

G.append(dict(n=6, id="gpu", titulo="La variante para una GPU NVIDIA",
    objetivo="pipeline/variante_gpu.py: pila-gpu/ con vLLM 0.34.0 para linux/amd64 sin internet, el modelo que cabe en la tarjeta y cuánto pesa su paquete; y, si tienes una GPU, empacarla e instalarla ahí.",
    conceptos=["toolkit", "telemetria"],
    explica="En el despacho el motor es vLLM en GPUs NVIDIA, y el servidor es linux/amd64. <code>variante_gpu.py</code> toma la pila de <code>pila/</code> y cambia el motor. "
            f"La imagen <code>vllm/vllm-openai:v0.34.0</code> para amd64 pesa {VLLM_GB} GB comprimida y su ENTRYPOINT ya es <code>vllm serve</code> (lo dice su configuración, leída con skopeo en la prueba), así que el <code>command</code> empieza con el modelo: "
            "la <b>ruta local</b> <code>/modelos/gpu</code>, nunca el nombre del repo (eso lo bajaría de Hugging Face al arrancar). Lleva <code>HF_HUB_OFFLINE=1</code> (si algo intenta ir a Hugging Face, truena en vez de esperar) y "
            "<code>VLLM_NO_USAGE_STATS=1</code> y <code>DO_NOT_TRACK=1</code>: la imagen trae <code>VLLM_USAGE_SOURCE=production-docker-image</code> y vLLM manda estadísticas de uso por omisión. "
            "Pide la GPU con <code>gpus: all</code> (el <b>NVIDIA Container Toolkit</b> de la máquina la conecta) e <code>ipc: host</code> (PyTorch reparte memoria entre procesos por /dev/shm). "
            f"El modelo sale de la cuenta de la estación 7: en una RTX 2060 de 6 GB (Turing, compute capability 7.5: sin BF16 ni FlashAttention 2), {GPU_MOD} con <code>--dtype half</code>. "
            "Tres rutas, en la misma página: <b>1) Solo la Mac</b>: escribir y medir la variante, lo que ves con salida. "
            "<b>2) Tu propia GPU</b>, en Linux o en Windows con WSL2 (el driver va en Windows; dentro de WSL solo se usa): esa máquina hace de servidor, con su propio Docker y el Toolkit, sin Docker dentro de Docker. "
            "<b>3) Una GPU rentada</b>, si ya usas una: RunPod y Modal te dan un contenedor, no una máquina con su propio Docker, así que ahí se prueba el motor de la variante, no la instalación del paquete completo.",
    codigo=[archivo("pipeline/variante_gpu.py", "python")],
    comandos=[
        cmd("python pipeline/variante_gpu.py --muestra rtx-2060", GPU, "En la Mac, con la muestra de nvidia-smi de una RTX 2060. Los tamaños salen de skopeo inspect y de la API de Hugging Face: no baja nada pesado."),
        cmd("python - <<'EOF'\nimport yaml; c = yaml.safe_load(open(\"pila-gpu/compose.yaml\"))\nprint(yaml.safe_dump({\"motor\": c[\"services\"][\"motor\"]}, sort_keys=False, allow_unicode=True, width=140))\nEOF",
            L("p6 motor"), "El servicio motor de la variante: lo único que cambia de la pila."),
        cmd("for g in t4 rtx-3060 l40s gtx-1080; do python pipeline/variante_gpu.py --muestra $g 2>&1 | head -1; done\npython pipeline/variante_gpu.py --muestra rtx-2060 > /dev/null", OTRAS,
            "Otras tarjetas. La GTX 1080 (Pascal, 6.1) no la soporta vLLM. Al final se vuelve a correr la de la RTX 2060, la que revisa verificar.py."),
        cmd(f"{V} gpu", L("p6 verificar")),
        gpu("# En Windows (PowerShell como administrador): WSL2 con Ubuntu. El driver de NVIDIA es el de Windows, no uno de Linux\nwsl --install -d Ubuntu-24.04",
            "Ruta propia en Windows. La imagen de vLLM 0.34.0 trae CUDA 13.0.3, que pide un driver de la rama 580 o más nueva (ficha del despacho): actualiza el de Windows antes."),
        gpu("# Dentro de WSL (o en tu Linux), con internet solo para instalar: Docker Engine y el NVIDIA Container Toolkit,\n"
            "#   con los pasos de su documentación (docs.docker.com/engine/install/ubuntu y la guía de instalación del Toolkit). Luego:\n"
            "sudo nvidia-ctk runtime configure --runtime=docker && sudo service docker restart\n"
            "docker run --rm --gpus all ubuntu:24.04 nvidia-smi --query-gpu=name,memory.total,compute_cap --format=csv,noheader,nounits",
            "La última línea prueba que un contenedor ve la GPU, y es lo que lee <code>variante_gpu.py</code>. Si tu tarjeta no es una RTX 2060 de 6 GB, en tu Mac corre la variante con esa línea. Pendiente: no se corrió en una GPU para esta página."),
        gpu("# En tu Mac (la fábrica): el paquete de la variante. Baja ≈ 10 GB de vLLM para linux/amd64 y construye tu RAG para amd64\n"
            "python pipeline/empacar.py v1-gpu --pila pila-gpu\n"
            "python -c \"import json; m = json.load(open('fabrica/paquetes/despacho-v1-gpu/MANIFIESTO.json')); print(m['plataforma'], [r for r in m['archivos'] if r.startswith('modelos/gpu/')])\"",
            f"≈ {GPU_GB} GB más tu RAG. El manifiesto tiene que decir linux/amd64 y traer en <code>modelos/gpu/</code> cada archivo de <code>pila-gpu/modelos.json</code> con su sha256: el motor los monta de ahí, y sin internet no los puede bajar. "
            "Tu RAG se construye para amd64 con emulación en la Mac: tarda más que el de arm64. Pendiente: no se corrió para esta página."),
        gpu("# A la máquina de la GPU: el paquete en un disco (exFAT o ext4: el tar de vLLM pasa de 4 GB) y, una sola vez y en persona, tu llave PÚBLICA.\n"
            "# El kit va sin fabrica/: la llave privada nunca sale de tu Mac.\n"
            "cp -r /media/<usuario>/<disco>/despacho-v1-gpu servidor/usb/\n"
            "python pipeline/instalar.py revisar servidor/usb/despacho-v1-gpu\n"
            "python pipeline/instalar.py instalar servidor/usb/despacho-v1-gpu",
            "Ahí no hay zona ni puente: el instalador habla con el Docker de esa máquina. Tiene que pasar la firma y cada sha256, cargar ≈ 10 GB con docker load, arrancar vLLM desde <code>/modelos/gpu</code> sin ir a Hugging Face y pasar la prueba de humo. Pendiente: no se corrió en una GPU para esta página."),
        gpu("docker compose -p despacho logs motor | grep -E \"GPU KV cache size|Maximum concurrency|offline\"\npython pipeline/sin_salida.py",
            f"El KV cache de verdad contra la cuenta de <code>elegir.py</code> ({GPU_KV} tokens para la RTX 2060), y la evidencia de que nada sale. El motor vive solo en la red pila (interna): aunque esa máquina tenga internet, vLLM no llega a ningún lado."),
        gpu("# Si ya usas una GPU rentada (RunPod, Modal): no hay un Docker tuyo, así que se prueba el motor de la variante. En un pod con la imagen\n"
            "#   vllm/vllm-openai:v0.34.0, desde su terminal: el modelo a una ruta local y vLLM arrancando sin Hugging Face\n"
            "hf download Qwen/Qwen3-4B-AWQ --revision <la de pila-gpu/modelos.json> --local-dir /modelos/gpu\n"
            "HF_HUB_OFFLINE=1 VLLM_NO_USAGE_STATS=1 DO_NOT_TRACK=1 vllm serve /modelos/gpu --served-model-name chat-grande --port 8080 \\\n"
            "  --max-model-len 4096 --max-num-seqs 2 --dtype half --reasoning-parser qwen3 --default-chat-template-kwargs '{\"enable_thinking\": false}'",
            "Es el <code>command</code> de <code>pila-gpu/compose.yaml</code>, con el modelo de la RTX 2060; en otra tarjeta, el que diga <code>variante_gpu.py</code>. Con el nombre del repo en vez de la ruta y HF_HUB_OFFLINE=1, vLLM no lo encuentra y se detiene: es lo que pasaría en el servidor. Al terminar, el pod se termina: cobra mientras exista. Pendiente: no se corrió para esta página."),
    ],
    verifica="<code>verificar.py gpu</code> en verde: <code>pila-gpu/</code> para linux/amd64 con vllm/vllm-openai:v0.34.0 por digest y pull_policy never, el modelo por ruta local y sin --revision, HF_HUB_OFFLINE=1, las estadísticas de uso apagadas, la GPU pedida, "
             "<code>modelos.json</code> con el sha256 de cada .safetensors y <code>resultados/gpu.json</code> con el tamaño del paquete. Empacarla e instalarla en una GPU es la ruta con tarjeta.",
    ojo="El reranker del dojo viene cuantizado para arm64 (<code>model_qint8_arm64.onnx</code>): en una variante amd64 revisa qué archivo del reranker va. Y nunca bajes los 10 GB de vLLM «por si acaso» ni abras una cuenta para esto: la ruta de la Mac ya prueba la variante.",
    en_pagina={"conceptos": ["toolkit"], "precalculos": ["tu-gpu"]}))

e["guiado"] = G

# ---------------------------------------------------------------- solo
e["solo"] = {
    "reglas": [
        "Empiezas con <code>python mundo/reiniciar.py</code>: respalda lo tuyo en <code>.respaldo/</code>, pone el esqueleto, deja <code>pila/</code> y <code>rag/</code> como la v1, borra los paquetes (la cache de imágenes se queda) y deja el servidor arriba y vacío, con tu pública en <code>servidor/confianza/</code>.",
        "Solo con <code>OBJETIVOS.md</code> y el contrato de cada archivo. Claude no te da código ni YAML; corre <code>verificar.py</code> cuando se lo pidas.",
        "Lo que corre en el servidor va dentro de la zona (<code>python mundo/red.py correr -- …</code>), y nunca desactivas una revisión para que algo pase.",
    ],
    "objetivos": [
        {"n": 1, "objetivo": "El servidor del despacho arriba y sin salida, OpenSSL 3 o más nuevo, los 4 modelos con su sha256 y tu llave de firma.", "check": "mundo"},
        {"n": 2, "objetivo": "pila/compose.yaml: las 6 imágenes por digest desde imagenes.env, pull_policy never, nada se baja al arrancar, el motor y la base solo en la red interna y los secretos fuera.", "check": "pila"},
        {"n": 3, "objetivo": "Un paquete firmado en fabrica/paquetes/: cada imagen por el digest de su plataforma, cada archivo con su sha256 y ninguna llave privada.", "check": "paquete",
         "pista": "¿El digest que guardas es el del índice o el de linux/arm64? Compáralo con el index.json del tar."},
        {"n": 4, "objetivo": "El paquete del USB pasa tu revisión con las llaves del servidor.", "check": "usb"},
        {"n": 5, "objetivo": "Tu instalador rechaza, con su motivo y sin cargar nada, 6 paquetes alterados que no ves.", "check": "rechazos",
         "pista": "Primero la firma, después ni de más ni de menos, después cada sha256. ¿Con qué llaves verificas la firma?"},
        {"n": 6, "objetivo": "Instalada sin internet: los 6 servicios sanos con las imágenes del manifiesto y el RAG contestando con cita.", "check": "instalada"},
        {"n": 7, "objetivo": "La evidencia de que nada sale: redes cerradas, intentos desde adentro que fallan, el gateway alcanzable y registros limpios.", "check": CK_SAL},
        {"n": 8, "objetivo": "El simulacro: subir, regresar, subir y una versión rota que regresa sola; la anterior, lista sin internet.", "check": "regreso",
         "pista": "Si la prueba de humo falla, ¿a qué versión regresas y qué queda escrito en estado.json?"},
        {"n": 9, "objetivo": "La variante para una GPU NVIDIA: vLLM 0.34.0 por ruta local, sin internet, con la GPU pedida, y cuánto pesa su paquete.", "check": "gpu"},
    ],
}

# ---------------------------------------------------------------- fallas
def falla(id_, concepto, check, sintoma, hipotesis, confirma_code, salida_conf, arreglo):
    t = num(r"\[solo para Claude\] falla: \S+ · tipo: (\S+) · (.*?)\n", FS(id_, "romper") + "\n", 0)
    return {"id": id_, "titulo": num(r"tipo: \S+ · (.*)", t).strip(), "tipo": num(r"tipo: (\S+)", t), "historia": historia(id_),
            "sintoma": sintoma, "hipotesis": hipotesis, "confirma": cmd(confirma_code, salida_conf), "arreglo": arreglo, "concepto": concepto, "check": check}


def falla_check(id_, check):
    return num(rf"✗ {re.escape(check)}\s+([^\n]*)", FS(id_, "verificar"))


LATEST_ERR = num(r"(lookup registry-1\.docker\.io[^\n]*)", FS("latest-a-mano", "romper"))
HF_ERR = num(r"(HTTPLIB failed: [^\n]+)", FS("baja-de-internet", "en el servidor"))

e["fallas"] = [
    falla("usb-danado", "sha256", "usb",
          f"El paquete llegó completo y mide lo mismo, pero <code>verificar.py usb</code> falla: {falla_check('usb-danado', 'usb')}",
          ["el TI copió una versión distinta de la que firmaste", "un archivo cambió en la copia aunque mida lo mismo", "la llave del servidor cambió"],
          f"{V} usb\n{ZONA} python pipeline/instalar.py revisar servidor/usb/despacho-{A}",
          FS("usb-danado", "verificar") + "\n" + FS("usb-danado", "revisar"),
          f"Volver a copiar el paquete desde la fábrica (<code>python mundo/usb.py copiar despacho-{A}</code>) y revisar otra vez. Nunca quitar la revisión: es exactamente para esto. "
          "Un tokenizer con un byte distinto abre bien y cuenta mal, sin ningún error visible: solo su sha256 lo delata."),
    falla("otra-llave", "raiz-confianza", "usb",
          f"Tu compañero jura que el paquete está bien, y puede ser cierto; aun así, <code>verificar.py usb</code>: {falla_check('otra-llave', 'usb')}",
          ["alguien cambió el manifiesto después de firmarlo", "el paquete lo firmó una llave en la que el servidor no confía", "OpenSSL del servidor no sabe verificar Ed25519"],
          f"{V} usb\npython mundo/llaves.py ver", FS("otra-llave", "verificar") + "\n" + FS("otra-llave", "llaves"),
          "La huella de la fábrica ya no es ninguna de las del servidor: es una llave nueva. El cambio de llave se hace como el día 1, en persona: <code>python mundo/llaves.py confiar</code> "
          "(la pública nueva entra a <code>servidor/confianza/</code> tras comparar la huella por teléfono). Nunca un «--sin-firma» ni la pública dentro del paquete: si el servidor aceptara cualquier llave, cualquiera podría firmar."),
    falla("latest-a-mano", "deriva", "instalada",
          f"Prometheus dejó de contestar después de «una actualización rapidita». <code>verificar.py instalada</code>: {falla_check('latest-a-mano', 'instalada')}",
          ["Prometheus se cayó solo", "el compose instalado ya no es el del paquete firmado", "al servidor le falta memoria"],
          f"{V} instalada\npython mundo/pila.py estado", FS("latest-a-mano", "verificar") + "\n" + FS("latest-a-mano", "estado"),
          f"Al levantarlo con <code>prom/prometheus:latest</code>, Docker no tenía esa imagen y salió a buscarla: <code>{LATEST_ERR}</code>. Prometheus quedó sin contenedor y lo que corre ya no es lo que firmaste. "
          f"Arreglo: reinstalar la versión desde su paquete (<code>{ZONA} python pipeline/instalar.py instalar servidor/usb/despacho-{A}</code>): vuelve a poner cada archivo como venía firmado. Un cambio, por pequeño que sea, entra en un paquete nuevo."),
    falla("baja-de-internet", "air-gap", "pila",
          f"«Así el paquete pesa 805 MB menos», y en la laptop funcionó. <code>verificar.py pila</code>: {falla_check('baja-de-internet', 'pila')}",
          ["el modelo del paquete está dañado", "el motor quiere bajar el modelo al arrancar", "el motor no tiene memoria para el modelo"],
          f"{V} pila\n{SRV_ENV}\ndocker run --rm --pull never --network despacho_pila ghcr.io/ggml-org/llama.cpp:server-b12767 \\\n  -hf ggml-org/Qwen3-0.6B-GGUF:Q8_0 --port 8080 2>&1 | grep -E \"HTTPLIB|failed to load|exiting\"",
          FS("baja-de-internet", "verificar") + "\n" + FS("baja-de-internet", "en el servidor"),
          f"En el servidor no hay a dónde ir: llama-server dice <code>{HF_ERR}</code>, no carga ningún modelo y termina; con el motor muerto, el gateway nunca queda sano y la prueba de humo falla. "
          "Arreglo: el motor de vuelta en <code>-m /modelos/chat/Qwen3-0.6B-Q8_0.gguf</code>, con <code>../modelos</code> montado de solo lectura. Todo lo que el servidor necesita viaja en el paquete, con su sha256; nada se baja al arrancar."),
    falla("sin-anterior", "regreso", "regreso",
          f"Todo sigue funcionando, y el lunes toca instalar una versión nueva. <code>verificar.py regreso</code>: {falla_check('sin-anterior', 'regreso')}",
          ["el simulacro no se corrió", "el servidor ya no tiene con qué regresar a la anterior", "estado.json se borró"],
          f"{V} regreso\n{ZONA} python pipeline/instalar.py regresar", FS("sin-anterior", "verificar") + "\n" + FS("sin-anterior", "regresar"),
          f"Alguien borró <code>servidor/versiones/{B}/</code> y la imagen que solo usaba esa versión: regresar pediría esa imagen, y en el servidor no hay internet para bajarla. "
          f"Arreglo: tener la anterior lista otra vez desde su paquete: instalar <code>despacho-{B}</code> desde el USB y después <code>despacho-{A}</code> otra vez. Y que la limpieza del servidor sea la de tu instalador (<code>limpiar</code>: nunca toca la actual ni la anterior)."),
    falla("llave-en-el-paquete", "rotar", "usb",
          f"La firma verifica, y aun así: <code>verificar.py pila</code>: {falla_check('llave-en-el-paquete', 'pila')}; y <code>usb</code>: {falla_check('llave-en-el-paquete', 'usb')}",
          ["el paquete lo firmó otra llave", "la llave privada del integrador viaja dentro del paquete", "el manifiesto no incluye la carpeta pila/llaves/"],
          f"{V} pila usb\n{ZONA} python pipeline/instalar.py revisar servidor/usb/despacho-{A}",
          FS("llave-en-el-paquete", "verificar") + "\n" + FS("llave-en-el-paquete", "revisar"),
          "En dos partes. Sacar la llave de <code>pila/</code> (<code>rm -r pila/llaves</code>). Y como ya viajó, rotarla: <code>python mundo/llaves.py rotar</code> hace una llave nueva, instala su pública en el servidor en persona, quita la vieja de la confianza "
          f"y vuelve a firmar los paquetes de la fábrica que pasan su propio manifiesto; después, <code>python mundo/usb.py copiar despacho-{A}</code>: lo firmado con la vieja ya no pasa. Una llave que salió de la fábrica ya no es secreta, aunque nadie la haya usado."),
]

# ---------------------------------------------------------------- listo, repaso y prompts
e["listo"] = [
    "Una pila que arranca sin buscar nada: cada imagen por digest, pull_policy never, los pesos del paquete y los secretos fuera.",
    "Una fábrica que baja cada imagen por el digest de la plataforma del servidor y firma un manifiesto con el sha256 de cada archivo.",
    "Un instalador que no le cree nada al USB hasta revisarlo, con la llave que se instaló en persona, y que rechaza con su motivo.",
    "La prueba de humo que atrapa lo que la firma no ve, y el regreso automático a la versión anterior, sin internet.",
    "Evidencia de que nada sale, que el despacho puede archivar: redes, intentos desde adentro y registros.",
    "Una actualización y un regreso medidos, con su corte, contra el presupuesto del SLA.",
    "La variante para una GPU NVIDIA con vLLM sin internet, y cuánto pesa su paquete.",
]

e["repaso"] = {
    "memo": "<b>Entregar sin internet es que el servidor no tenga que creerle a nadie.</b> "
            f"Cada imagen va por el digest de su plataforma, el manifiesto trae el sha256 de cada archivo y una firma Ed25519 de {SIG} bytes lo cubre todo; el servidor la verifica con la pública que se instaló en persona. "
            f"En el dojo, el paquete pesó {GB_V1} GB, revisarlo completo tomó {REV_S:.0f} s e instalarlo la primera vez {mmss(INS_S)}; la v2 trajo {NUEVOS_KB} KB de capas nuevas. "
            f"Subir costó {CORTE_SUBE} s sin gateway, regresar {CORTE_BAJA} s, y la v3 rota (pasó firma, sha256 y digests) cayó en la prueba de humo y regresó sola. "
            f"Para una RTX 2060, el paquete con vLLM pesa ≈ {GPU_GB} GB: la imagen pesa más que el modelo.",
    "trampa": "Lo que funciona en la laptop y truena en el servidor: una etiqueta en vez de un digest, el motor que baja el modelo al arrancar, una imagen «latest» a mano, una tabla de precios que se baja de GitHub. "
              "Lo que parece seguro y no lo es: confiar en la pública que trae el paquete, revisar tamaños en vez de sha256, una llave privada que «solo viajó una vez» y limpiar el disco borrando la versión anterior. "
              "Lo que los atrapa: digests con pull_policy never, el manifiesto firmado, la raíz de confianza en persona, la prueba de humo, sin_salida.py y un instalador que nunca borra la anterior.",
    "entrevista": [
        {"q": "¿Por qué fijas las imágenes por digest y no por etiqueta?",
         "a": "Porque la etiqueta la puede mover su dueño y el digest no: es la huella del manifiesto. Con digest, lo que probé en la fábrica es exactamente lo que arranca el servidor, y regresar es volver a un digest conocido. "
              "Y guardo el de la plataforma del servidor, no el del índice multiplataforma. Con pull_policy never, si falta una imagen, el servicio truena con su nombre en vez de salir a buscarla."},
        {"q": "El servidor no tiene internet. ¿Cómo sabe que el paquete del USB es el tuyo y que no cambió?",
         "a": "Por el manifiesto firmado: trae el sha256 de cada archivo y el digest de cada imagen, y lo firmo con Ed25519. El servidor verifica la firma con la llave pública que se instaló en persona, comparando la huella por teléfono, nunca con una que venga en el paquete; "
              "después revisa que no sobre ni falte ningún archivo y cada sha256. Un byte distinto en un tokenizer mide lo mismo; solo su huella lo delata."},
        {"q": "La llave privada de firma terminó dentro de un paquete. ¿Qué haces?",
         "a": "La saco y la roto: llave nueva, su pública al servidor en persona, el servidor deja de confiar en la vieja, y vuelvo a firmar y a copiar lo que se va a instalar. Aunque nadie la haya usado, ya no sé quién la tiene. "
              "Y lo prevengo: la fábrica se niega a empacar si hay una llave en pila/, y el instalador rechaza un paquete que traiga una."},
        {"q": "¿Cómo pruebas que nada sale del servidor?",
         "a": "Con evidencia, no con la promesa: las redes de la pila internas, intentos a propósito desde un contenedor en cada red (un nombre de internet, una IP pública, el registro de Docker) con un control que sí llegue al gateway, "
              "y los registros de cada pieza buscando intentos. En el despacho, además, el registro del firewall en «negar y registrar». Las variables de modo sin conexión ayudan, pero siempre hay una llamada que nadie documentó."},
        {"q": "Una actualización sale mal en el despacho. ¿Qué pasa?",
         "a": f"El instalador revisa, instala y corre la prueba de humo: el gateway contesta, el RAG responde con cita y Prometheus lee al motor. Si falla, regresa solo a la versión anterior, que sigue en el servidor con su carpeta y sus imágenes. "
              f"En el dojo, una versión que pasaba firma, sha256 y digests regresó sola en {ROTA} s. En el despacho se actualiza una réplica a la vez, en la ventana, y nunca se borra la anterior."},
        {"q": "¿Qué cambia para servir con vLLM en una GPU sin internet?",
         "a": f"La imagen de vLLM para amd64 ({VLLM_GB} GB) va en el paquete por digest; el modelo, por ruta local (/modelos/gpu), con su sha256, y no por el nombre del repo; HF_HUB_OFFLINE=1 y las estadísticas de uso apagadas; "
              f"gpus: all con el NVIDIA Container Toolkit en la máquina y un driver que alcance para la CUDA de la imagen. En una RTX 2060 de 6 GB, {GPU_MOD} con --dtype half: Turing no tiene BF16."},
    ],
}

e["prompts"] = {
    "claude_md": "kits/ia-privada-entrega/CLAUDE.md",
    "guiado": "content/estaciones/ia-privada-entrega/prompts/guiado.md",
    "solo": "content/estaciones/ia-privada-entrega/prompts/solo.md",
    "romper_ayuda": "content/estaciones/ia-privada-entrega/prompts/romper-ayuda.md",
    "romper_solo": "content/estaciones/ia-privada-entrega/prompts/romper-solo.md",
}

(APP / "content/estaciones/ia-privada-entrega.json").write_text(json.dumps(e, ensure_ascii=False, indent=2) + "\n")
print("ok", len(json.dumps(e, ensure_ascii=False)))
