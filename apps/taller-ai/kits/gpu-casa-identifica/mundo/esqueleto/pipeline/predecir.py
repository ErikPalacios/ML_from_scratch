"""Pasos 5 y 6: qué cabe en tu equipo y qué falta antes de seguir, a partir de la ficha (equipo.json).

    python pipeline/predecir.py                           # equipo.json → prediccion.json y prediccion.md
    python pipeline/predecir.py --muestra victus-gtx1650   # con una captura de mundo/muestras/: imprime, no escribe

Contrato:
- fila(gpu, cat) → dict: la fila de cat["gpus"] cuyo "patron" coincide con gpu["nombre"] (re.search, en el orden del
  catálogo). Devuelve {"id", "nombre", "arquitectura", "tensor_cores", "cambia", "fp16_nan", "cc", "bf16",
  "flash_attention", "vllm", "vram_gb_catalogo", "vram_coincide"}. cc es la de la ficha, o la del catálogo si la ficha
  trae None. bf16, flash_attention y vllm: cc ≥ cat["turing"]["bf16_desde_cc"], ["flash_attention_desde_cc"] y
  ["vllm_desde_cc"]. vram_coincide: round(vram_mib / 1024) == vram_gb del catálogo. Si ninguna fila coincide: id None,
  lo que se pueda calcular con la cc de la ficha (arquitectura, tensor_cores, nombre, vram_gb_catalogo y fp16_nan en
  None) y cambia = "fuera de la tabla de la rama: …".
- kv_por_token(m) → bytes de KV cache por token: 2 (K y V) × capas × cabezas_kv × dim_cabeza × 2 bytes (FP16).
- escalera(vram_mib, cc, modelos, caso) → [dict], uno por modelo y en el orden del catálogo:
    presupuesto_gib = vram_mib / 1024 × UTIL − PROGRAMA_GIB
    pesos_gib       = bytes_pesos / 2**30
    kv_conv_gib     = CONTEXTO × kv_por_token / 2**30          (una conversación completa)
    conversaciones  = floor((presupuesto_gib − pesos_gib) / kv_conv_gib), y 0 si sale negativo
  motores: los del catálogo, sin "vllm" si cc es None o < vllm_desde_cc. cabe: "sí" si conversaciones ≥ A_LA_VEZ,
  "con menos" si ≥ 1, "no" si 0 o si no queda motor. Cada dict: repo, formato, motores, pesos_gib, kv_conv_gib,
  presupuesto_gib (redondeados a 2 decimales), conversaciones y cabe.
- avisos(ficha, caso, cat) → [{"que", "estado", "texto"}], estado "ok", "falta" u "ojo", en este orden y con estos
  "que": driver (falta si el número de NVIDIA < DRIVER_MIN), mirrored (ok si build ≥ MIRRORED_BUILD; si no, ojo),
  disco (falta si libre_gb < DISCO_GB), ram (ojo si ram_gib / 2 < RAM_WSL_MIN_GB), virtualizacion (ok si
  virtualizacion_firmware o hipervisor; si no, falta), bateria (ojo si no tiene), cargador (ojo si no hay dato),
  actualizaciones (falta si pendientes > 0; ojo si es None) y muestra (solo si la ficha es una muestra del kit: ojo).
- predecir(ficha, cat, caso, huella) → {"huella_equipo", "equipo", "fila", "escalera", "mejor", "avisos", "caso"}:
  mejor es el repo del primer modelo con cabe == "sí", o None; caso, los valores de caso.env que usaste.
- informe(p) → el texto en Markdown de prediccion.md.
- main: huella = sha256 del archivo equipo.json; escribe prediccion.json y prediccion.md e imprime el informe.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
sys.path.insert(0, str(RAIZ / "pipeline"))
VLLM_DESDE_CC = 7.5    # lo mismo que catalogo["turing"]["vllm_desde_cc"]: vLLM pide Turing o más nuevo
from mundo.comun import EQUIPO, GIB, MUESTRAS, PREDICCION, PREDICCION_MD, caso as leer_caso, catalogo, escribir_json, sha256_de  # noqa: E402


def fila(gpu: dict, cat: dict) -> dict:
    raise NotImplementedError("paso 5: fila")


def kv_por_token(m: dict) -> int:
    raise NotImplementedError("paso 6: kv_por_token")


def escalera(vram_mib: int, cc: float | None, modelos: list[dict], caso: dict) -> list[dict]:
    raise NotImplementedError("paso 6: escalera")


def avisos(ficha: dict, caso: dict, cat: dict) -> list[dict]:
    raise NotImplementedError("paso 5: avisos")


def predecir(ficha: dict, cat: dict, caso: dict, huella: str) -> dict:
    raise NotImplementedError("paso 6: predecir")


def informe(p: dict) -> str:
    f = p["fila"]
    si_no = lambda v: "?" if v is None else ("sí" if v else "no")  # noqa: E731
    o = [f"# Lo que cabe en {p['equipo']}", "",
         f"**La fila:** {f['nombre'] or 'fuera de la tabla'} · {f['arquitectura'] or '?'} · compute capability {f['cc']} · "
         f"Tensor Cores {si_no(f['tensor_cores'])} · BF16 {si_no(f['bf16'])} · FlashAttention {si_no(f['flash_attention'])} · vLLM {si_no(f['vllm'])}",
         "", f"Lo que cambia: {f['cambia']}."]
    if f["vram_coincide"] is False:
        o.append(f"Ojo: la VRAM de la ficha no es la de la tabla ({f['vram_gb_catalogo']} GB): revisa el modelo exacto.")
    c = p["caso"]
    o += ["", f"## La escalera ({c['A_LA_VEZ']} conversaciones de {c['CONTEXTO']:,} tokens, UTIL {c['UTIL']}, {c['PROGRAMA_GIB']} GiB de programa)", "",
          "| Modelo | Formato | Pesos (GiB) | Conversaciones | ¿Cabe? | Motor |", "|---|---|---|---|---|---|"]
    for x in p["escalera"]:
        o.append(f"| {x['repo']} | {x['formato']} | {x['pesos_gib']} | {x['conversaciones']} | {x['cabe']} | {', '.join(x['motores']) or '—'} |")
    o += ["", f"**El más grande que cabe:** {p['mejor'] or 'ninguno con ' + str(c['A_LA_VEZ']) + ' conversaciones'}", "", "## Antes de la estación 2", ""]
    icono = {"ok": "✓", "falta": "✗", "ojo": "!"}
    o += [f"- {icono[a['estado']]} **{a['que']}**: {a['texto']}" for a in p["avisos"]]
    o += ["", f"Huella de equipo.json: `{p['huella_equipo'][:12]}…`", ""]
    return "\n".join(o)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--muestra", help="una de mundo/muestras/*.txt, sin la extensión")
    a = ap.parse_args()
    cat, caso = catalogo(), leer_caso()
    if a.muestra:
        import ficha as fc

        p = MUESTRAS / f"{a.muestra}.txt"
        try:
            ficha = fc.armar_ficha(fc.leer_crudo(p), sha256_de(p), cat, str(p.relative_to(RAIZ)))
        except ValueError as e:
            sys.exit(f"✗ {e}")
        huella = hashlib.sha256(json.dumps(ficha, ensure_ascii=False, indent=2).encode()).hexdigest()
    else:
        if not EQUIPO.exists():
            sys.exit("✗ falta equipo.json: primero python pipeline/ficha.py")
        ficha, huella = json.loads(EQUIPO.read_text()), sha256_de(EQUIPO)
    p = predecir(ficha, cat, caso, huella)
    texto = informe(p)
    print(texto)
    if not a.muestra:
        escribir_json(PREDICCION, p)
        PREDICCION_MD.write_text(texto)
        print(f"✓ prediccion.json y prediccion.md escritos · huella de equipo.json {huella[:12]}…")


if __name__ == "__main__":
    main()
