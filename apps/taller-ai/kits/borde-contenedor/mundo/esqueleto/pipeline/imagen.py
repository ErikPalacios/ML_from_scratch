"""¿Qué va dentro de la imagen y qué no? Lee entrada/imagen.json (lo que mac/inspeccionar.sh vio de tu imagen, en tu Mac) y
escribe imagen-revisada.json e imagen.md: arquitectura, base por digest, nada que el runtime de NVIDIA monta desde la Jetson,
ningún engine, el tamaño por capa y lo que viaja a la Jetson la primera vez contra una actualización de solo código.

    python3 pipeline/imagen.py
"""
from __future__ import annotations

import math
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
from mundo.comun import IMAGEN_JSON, IMAGEN_REVISADA, caso, escribir_json, escribir_texto, leer_json, sha256_de  # noqa: E402

MB = 1e6


def capas_propias(img: dict) -> list[dict]:
    """Las capas que agregó TU Dockerfile (las de la base no), de abajo arriba, solo las que pesan."""
    return [c for c in img["capas"] if not c["de_la_base"] and c["bytes"] > 0]


def revisar(img: dict, c: dict) -> dict:
    """La revisión de la imagen. Devuelve {problemas: [texto…], sospechosos_nuevos, choques_nuevos, nvidia_visible, …}.

    - arquitectura arm64 y Linux (la Jetson es aarch64: una imagen amd64 se carga pero truena con «exec format error»)
    - la base es la del contrato, por digest (BASE_DIGEST de caso.env) y no solo por tag
    - nada sospechoso que no traiga ya la base: un .engine (es de UNA Jetson y UN TensorRT), libcudart, libnvinfer, libcudnn
      (los monta el runtime desde la Jetson: dentro de la imagen chocan o pesan de más)
    - ninguna ruta de los .csv de montaje que tu Dockerfile haya agregado (lo que ya trae la base no cuenta)
    - NVIDIA_VISIBLE_DEVICES=all (sin ella, el runtime no monta nada aunque uses --runtime nvidia)
    - arranque.py de ENTRYPOINT, el volumen /motores, HEALTHCHECK, STOPSIGNAL SIGINT
    - no más de IMAGEN_MAX_MB descomprimida
    """
    raise NotImplementedError("paso 3: revisar")


def viaje(img: dict, c: dict) -> dict:
    """Lo que viaja a la Jetson. La primera vez: todo (docker save | gzip -1, gz_bytes), a RED_MB_S. Una actualización de solo
    código: la capa de arranque.py y caso.env (el registro y docker pull solo mandan las capas cuyo contenido cambió: las demás
    dicen «Layer already exists» / «Already exists»). Devuelve {gz_mb, s_primera, capa_modelo_mb, actualizacion_codigo_kb,
    s_actualizacion, modelo_antes_que_codigo}."""
    raise NotImplementedError("paso 4: viaje")


def todo(c: dict, ruta: Path = IMAGEN_JSON) -> dict:
    img = leer_json(ruta)
    if not img or img.get("esquema") != "borde/imagen v1":
        raise SystemExit(f"✗ {ruta.name} no está o no es de mac/inspeccionar.sh (esquema borde/imagen v1): bash mac/inspeccionar.sh")
    i, b = img["imagen"], img["base"]
    propias = capas_propias(img)
    return {"esquema": "borde/imagen-revisada v1", "real": img.get("real", False), "fecha": img.get("fecha"),
            "etiqueta": i["etiqueta"], "config_id": i.get("config_id"), "arquitectura": f"{i['os']}/{i['arquitectura']}",
            "base": b["nombre"], "base_digest": b.get("digest_label"),
            "mb": round(i["bytes"] / MB, 1), "base_mb": round(b["bytes"] / MB, 1), "propias_mb": round(sum(x["bytes"] for x in propias) / MB, 1),
            "capas": i["capas"], "capas_base": b["capas"],
            "capas_propias": [{"creada_por": x["creada_por"][:90], "mb": round(x["bytes"] / MB, 3)} for x in propias],
            **revisar(img, c), "viaje": viaje(img, c), "huella_imagen_json": sha256_de(ruta)}


def markdown(r: dict) -> str:
    v = r["viaje"]
    filas = "\n".join(f"| {x['creada_por'][:70]} | {x['mb']:,.3f} |" for x in r["capas_propias"])
    probs = "\n".join(f"- ✗ {p}" for p in r["problemas"]) or "- ✓ nada que no deba ir, nada que falte"
    return f"""# La imagen {r['etiqueta']}

{r['arquitectura']} · {r['mb']:,.0f} MB descomprimida ({r['base_mb']:,.0f} de la base {r['base']}, {r['propias_mb']:,.1f} tuyos) · {r['capas']} capas
({r['capas_base']} de la base) · ID (config) `{r['config_id']}` · {'REAL, de tu Mac' if r['real'] else 'muestra'}

## Revisión

{probs}

## Tus capas (de abajo arriba)

| Instrucción | MB |
|---|---:|
{filas}

## Lo que viaja a la Jetson

- La primera vez: {v['gz_mb']} MB (docker save | gzip -1) ≈ {v['s_primera']} s a la red del caso.
- Una actualización de solo código: la capa de arranque.py, {v['actualizacion_codigo_kb']} KB ≈ {v['s_actualizacion']} s (las demás
  capas ya están allá). El modelo ({v['capa_modelo_mb']} MB) {'va ANTES que el código: un cambio de código no lo vuelve a construir' if v['modelo_antes_que_codigo'] else 'va DESPUÉS del código: cada cambio de código vuelve a copiar el modelo, y esa capa cambia y viaja otra vez'}.
"""


def main() -> None:
    c = caso()
    r = todo(c)
    escribir_json(IMAGEN_REVISADA, r)
    escribir_texto(RAIZ / "imagen.md", markdown(r))
    print(f"{'✓' if r['ok'] else '✗'} {r['etiqueta']} {r['arquitectura']} · {r['mb']:,.0f} MB · primera vez {r['viaje']['gz_mb']} MB, "
          f"actualización de código {r['viaje']['actualizacion_codigo_kb']} KB → imagen-revisada.json, imagen.md")
    for p in r["problemas"]:
        print(f"  ✗ {p}")


if __name__ == "__main__":
    main()
