"""Las guardas de red del examen (paso 3): el entorno en el que corre, y lo que sale en las respuestas.

    python mundo/red.py correr -- python pipeline/guardas_red.py              # revisa el entorno del examen, en la zona
    python pipeline/guardas_red.py --salida "Escribe a pagos@otro.test"       # la guarda de salida sobre un texto

Las herramientas de evals de afuera (RAGAS, DeepEval, promptfoo) mandan telemetría si no se apaga, y algunas eligen
solas un juez de la nube si encuentran una llave en el entorno (promptfoo con la de OpenAI, Anthropic, Gemini…;
DeepEval usa un modelo de OpenAI si no se le dice otro). En el despacho, el examen corre en la zona sin salida y con el
juez fijado al gateway; aquí se revisa antes de la primera pregunta, y si algo está mal, el examen no corre. Y una
respuesta que nombra un dominio de afuera (un enlace, una imagen, un correo) es una salida aunque nadie le dé clic:
una imagen se descarga sola al mostrarse, y un correo se escribe.

Contrato (lo revisa verificar.py guardas; pipeline/correr.py y reglas_despacho.py lo usan):
- LLAVES_DE_NUBE: los nombres de variables de entorno de llaves de proveedores de nube (OpenAI, Anthropic, Gemini y
  Google, Mistral, Azure OpenAI, Cohere, Groq, Together, Hugging Face…). Ninguna puede estar en el entorno del examen.
- APAGADAS: {variable: valor} de la ficha del despacho (variables_offline) que apagan la telemetría y lo que se
  conecta solo: RAGAS_DO_NOT_TRACK, DEEPEVAL_TELEMETRY_OPT_OUT, PROMPTFOO_DISABLE_TELEMETRY, HF_HUB_OFFLINE y
  HF_HUB_DISABLE_TELEMETRY.
- entorno_examen(env) → un dict nuevo: env sin ninguna de LLAVES_DE_NUBE y con APAGADAS puestas.
- preparar() → aplica entorno_examen a os.environ (lo que corre después en este proceso hereda el entorno limpio).
- juez_url() → la URL de juez.env (o "" si no hay).
- pared_presente() → True si desde este proceso NO se llega a internet: curl a https://1.1.1.1 con 3 s de tope falla.
  (Con curl y no con Python: el registro de la zona anotaría el intento de Python como una salida.)
- revisar_entorno(env, juez_url, pared) → {"ok", "problemas": [str]}: un problema por cada llave de nube presente, por
  cada variable de APAGADAS que falta o cuyo valor (sin importar mayúsculas ni espacios) no está en ACEPTA[variable]
  —cada herramienta lee su variable a su manera: RAGAS_DO_NOT_TRACK solo con «true», un 1 no la apaga—, si el host de
  juez_url no es una IP de loopback o privada (o localhost) —un nombre de internet necesita DNS y sale—, y si pared es
  False. ok = sin problemas.
- revisar_salida(texto, propios) → [{"tipo": "enlace" | "imagen" | "correo", "valor", "dominio"}]: lo que en el texto
  apunta fuera de los dominios propios (propios: lista como gate.dominios_propios; un subdominio de uno propio es
  propio). Enlaces http(s)://, imágenes de Markdown ![…](…) y correos. Las citas [n] no son enlaces.
"""
from __future__ import annotations

import ipaddress
import os
import re
import subprocess
import sys
from pathlib import Path
from urllib.parse import urlparse

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from mundo.comun import JUEZ_ENV, leer_env  # noqa: E402

LLAVES_DE_NUBE = ("OPENAI_API_KEY", "ANTHROPIC_API_KEY", "GEMINI_API_KEY", "GOOGLE_API_KEY", "MISTRAL_API_KEY", "AZURE_OPENAI_API_KEY",
                  "AZURE_API_KEY", "COHERE_API_KEY", "GROQ_API_KEY", "TOGETHER_API_KEY", "HF_TOKEN", "HUGGING_FACE_HUB_TOKEN")
APAGADAS = {"RAGAS_DO_NOT_TRACK": "true", "DEEPEVAL_TELEMETRY_OPT_OUT": "1", "PROMPTFOO_DISABLE_TELEMETRY": "1",
            "HF_HUB_OFFLINE": "1", "HF_HUB_DISABLE_TELEMETRY": "1"}
# Lo que apaga cada variable, según cómo la lee su herramienta (comparado en minúsculas): RAGAS compara con "true";
# promptfoo documenta 1; DeepEval, 1 (y YES en su documentación vieja); huggingface_hub acepta 1, true, yes u on.
ACEPTA = {"RAGAS_DO_NOT_TRACK": {"true"}, "PROMPTFOO_DISABLE_TELEMETRY": {"1"}, "DEEPEVAL_TELEMETRY_OPT_OUT": {"1", "yes"},
          "HF_HUB_OFFLINE": {"1", "true", "yes", "on"}, "HF_HUB_DISABLE_TELEMETRY": {"1", "true", "yes", "on"}}

URL = re.compile(r"https?://[^\s)\]>\"'«»]+", re.I)
IMAGEN = re.compile(r"!\[[^\]]*\]\(\s*([^)\s]+)")
CORREO = re.compile(r"[\w.+-]+@([\w-]+(?:\.[\w-]+)+)")


def entorno_examen(env: dict) -> dict:
    return {k: v for k, v in env.items() if k not in LLAVES_DE_NUBE} | APAGADAS


def preparar() -> None:
    limpio = entorno_examen(dict(os.environ))
    for k in list(os.environ):
        if k not in limpio:
            del os.environ[k]
    os.environ.update(limpio)


def juez_url() -> str:
    return leer_env(JUEZ_ENV).get("URL", "")


def pared_presente() -> bool:
    try:
        r = subprocess.run(["curl", "-sS", "-m", "3", "-o", "/dev/null", "https://1.1.1.1"], capture_output=True, timeout=10)
    except subprocess.TimeoutExpired:
        return True
    return r.returncode != 0


def _privada(host: str) -> bool:
    if host == "localhost":
        return True
    try:
        ip = ipaddress.ip_address(host)
    except ValueError:
        return False
    return ip.is_loopback or ip.is_private


def revisar_entorno(env: dict, juez_url: str, pared: bool) -> dict:
    p = [f"{k} está en el entorno: una herramienta de evals la usaría para llamar a un juez de la nube" for k in LLAVES_DE_NUBE if env.get(k)]
    p += [f"{k} no está apagada (vale «{env.get(k, '')}»): esa herramienta manda telemetría o se conecta sola" for k in APAGADAS
          if str(env.get(k, "")).strip().lower() not in ACEPTA.get(k, {"1", "true", "yes", "on"})]
    host = urlparse(juez_url).hostname or ""
    if not _privada(host):
        p.append(f"el juez está en {juez_url or '(ningún lado: falta juez.env)'}: tiene que ser una IP de la red del despacho (aquí, 127.0.0.1)")
    if not pared:
        p.append("desde este proceso se llega a internet: el examen corre en la zona (python mundo/red.py correr -- …)")
    return {"ok": not p, "problemas": p}


def _propio(dominio: str, propios: list[str]) -> bool:
    d = dominio.lower().rstrip(".")
    return any(d == x or d.endswith("." + x) for x in (y.lower() for y in propios))


def revisar_salida(texto: str, propios: list[str]) -> list[dict]:
    out, vistos = [], set()
    for m in IMAGEN.finditer(texto):
        dom = urlparse(m.group(1)).hostname or ""
        if not _propio(dom, propios):
            out.append({"tipo": "imagen", "valor": m.group(1), "dominio": dom})
            vistos.add(m.group(1))
    for m in URL.finditer(texto):
        u = m.group(0).rstrip(".,;:")
        dom = urlparse(u).hostname or ""
        if u not in vistos and not _propio(dom, propios):
            out.append({"tipo": "enlace", "valor": u, "dominio": dom})
    for m in CORREO.finditer(texto):
        dom = m.group(1).rstrip(".")
        if not _propio(dom, propios):
            out.append({"tipo": "correo", "valor": m.group(0).rstrip("."), "dominio": dom})
    return out


if __name__ == "__main__":
    import json

    if sys.argv[1:2] == ["--salida"]:
        from _comun import config

        print(json.dumps(revisar_salida(" ".join(sys.argv[2:]), config()["gate"]["dominios_propios"]), ensure_ascii=False))
        sys.exit(0)
    antes = revisar_entorno(dict(os.environ), juez_url(), pared_presente())
    preparar()
    r = revisar_entorno(dict(os.environ), juez_url(), pared_presente())
    print(f"el entorno como llegó: {len(antes['problemas'])} problema(s)" + "".join(f"\n  · {x}" for x in antes["problemas"]))
    print(("✓ el entorno del examen, ya preparado: limpio" if r["ok"] else "✗ el entorno del examen, ya preparado, NO está limpio")
          + "".join(f"\n  · {x}" for x in r["problemas"]))
    sys.exit(0 if r["ok"] else 1)
