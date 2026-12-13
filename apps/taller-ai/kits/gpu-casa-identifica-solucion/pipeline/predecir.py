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
    t = cat["turing"]
    f = next((g for g in cat["gpus"] if re.search(g["patron"], gpu["nombre"])), None)
    cc = gpu.get("cc")
    if cc is None and f:
        cc = f["cc"]
    sobre = (lambda umbral: None if cc is None else cc >= umbral)
    out = {"cc": cc, "bf16": sobre(t["bf16_desde_cc"]), "flash_attention": sobre(t["flash_attention_desde_cc"]), "vllm": sobre(t["vllm_desde_cc"])}
    if not f:
        return {"id": None, "nombre": None, "arquitectura": None, "tensor_cores": None, "fp16_nan": None, "vram_gb_catalogo": None,
                "vram_coincide": None, "cambia": "fuera de la tabla de la rama: la rama se escribió para las series 20 y 16 de laptop; "
                "lo que vale es lo que dicen su compute capability y su VRAM", **out}
    return {"id": f["id"], "nombre": f["nombre"], "arquitectura": f["arquitectura"], "tensor_cores": f["tensor_cores"], "cambia": f["cambia"],
            "fp16_nan": f["fp16_nan"], "vram_gb_catalogo": f["vram_gb"], "vram_coincide": round(gpu["vram_mib"] / 1024) == f["vram_gb"], **out}


def kv_por_token(m: dict) -> int:
    return 2 * m["capas"] * m["cabezas_kv"] * m["dim_cabeza"] * 2


def escalera(vram_mib: int, cc: float | None, modelos: list[dict], caso: dict) -> list[dict]:
    presupuesto = vram_mib / 1024 * caso["UTIL"] - caso["PROGRAMA_GIB"]
    vllm_ok = cc is not None and cc >= VLLM_DESDE_CC
    out = []
    for m in modelos:
        pesos = m["bytes_pesos"] / GIB
        kv_conv = caso["CONTEXTO"] * kv_por_token(m) / GIB
        conv = max(0, math.floor((presupuesto - pesos) / kv_conv))
        motores = [x for x in m["motores"] if x != "vllm" or vllm_ok]
        cabe = "no" if conv == 0 or not motores else ("sí" if conv >= caso["A_LA_VEZ"] else "con menos")
        out.append({"repo": m["repo"], "formato": m["formato"], "motores": motores, "pesos_gib": round(pesos, 2), "kv_conv_gib": round(kv_conv, 2),
                    "presupuesto_gib": round(presupuesto, 2), "conversaciones": conv, "cabe": cabe})
    return out


def avisos(ficha: dict, caso: dict, cat: dict) -> list[dict]:
    g, w, out = ficha["gpu"], ficha["windows"], []
    add = lambda que, estado, texto: out.append({"que": que, "estado": estado, "texto": texto})  # noqa: E731
    if float(g["driver"]) < caso["DRIVER_MIN"]:
        add("driver", "falta", f"driver {g['driver']} (CUDA hasta {g['cuda_max']}): la imagen de vLLM pide la rama {caso['DRIVER_MIN']} o más nueva. Se actualiza en la estación 2, solo en Windows (nunca dentro de WSL)")
    else:
        add("driver", "ok", f"driver {g['driver']} (CUDA hasta {g['cuda_max']}): alcanza para la imagen de vLLM")
    if w["build"] >= caso["MIRRORED_BUILD"]:
        add("mirrored", "ok", f"{w['nombre']} (build {w['build']}): hay modo mirrored en WSL2, la Mac llega directo a la laptop")
    elif w["build"] >= 22000:
        add("mirrored", "ojo", f"{w['nombre']} (build {w['build']}): sin mirrored hasta el build {caso['MIRRORED_BUILD']} (Windows 11 22H2). Actualiza Windows, o usa el reenvío de puerto")
    else:
        add("mirrored", "ojo", f"{w['nombre']} (build {w['build']}): Windows 10 no tiene mirrored aunque diga «22H2»; queda el reenvío de puerto (netsh interface portproxy)")
    d = ficha["disco"]
    if d["libre_gb"] < caso["DISCO_GB"]:
        add("disco", "falta", f"el disco {d['unidad']} tiene {d['libre_gb']} GB libres y las estaciones 2 a 8 ocupan ≈ {caso['DISCO_GB']} GB. Libera espacio antes de la estación 2")
    else:
        add("disco", "ok", f"el disco {d['unidad']} tiene {d['libre_gb']} GB libres: alcanza para las ≈ {caso['DISCO_GB']} GB de las estaciones 2 a 8")
    wsl = ficha["ram_gib"] / 2
    if wsl < caso["RAM_WSL_MIN_GB"]:
        add("ram", "ojo", f"{ficha['ram_gib']} GiB de RAM: WSL2 toma la mitad por omisión ({wsl:.1f} GiB), menos de {caso['RAM_WSL_MIN_GB']}. La estación 2 sube el límite en .wslconfig")
    else:
        add("ram", "ok", f"{ficha['ram_gib']} GiB de RAM: WSL2 tendrá ≈ {wsl:.1f} GiB por omisión")
    c = ficha["cpu"]
    if c["virtualizacion_firmware"] or c["hipervisor"]:
        add("virtualizacion", "ok", "la virtualización está prendida" + (" (ya corre un hipervisor)" if c["hipervisor"] else " en el firmware"))
    else:
        add("virtualizacion", "falta", "la virtualización está apagada en el firmware: WSL2 no arranca sin ella. Se prende en el BIOS (estación 2)")
    if not ficha["bateria"]:
        add("bateria", "ojo", "sin batería: un corte de luz la apaga sin aviso. Las corridas largas se guardan por partes, y la estación 8 hace que todo arranque solo")
    if ficha["cargador"] is None:
        add("cargador", "ojo", "sin el dato del cargador: lee la etiqueta (OUTPUT, en voltios y amperes) y vuelve a capturar con -Voltios y -Amperes")
    else:
        k = ficha["cargador"]
        add("cargador", "ok", f"cargador de {k['watts']} W ({k['voltios']} V × {k['amperes']} A): sin batería, es la única fuente; la estación 7 lo compara con lo que la laptop pide bajo carga")
    p = ficha["actualizaciones"]["pendientes"]
    if p is None:
        add("actualizaciones", "ojo", "no se pudo saber si hay actualizaciones pendientes: revísalo en Configuración → Windows Update")
    elif p > 0:
        add("actualizaciones", "falta", f"{p} actualizaciones de Windows pendientes: instálalas y reinicia antes de la estación 2")
    else:
        add("actualizaciones", "ok", "Windows al día")
    if ficha["muestra"]:
        add("muestra", "ojo", "esta ficha es una MUESTRA del kit, no tu equipo: corre leer-equipo.ps1 en tu laptop (paso 7)")
    return out


def predecir(ficha: dict, cat: dict, caso: dict, huella: str) -> dict:
    f = fila(ficha["gpu"], cat)
    e = escalera(ficha["gpu"]["vram_mib"], f["cc"], cat["modelos"], caso)
    return {"huella_equipo": huella, "equipo": ficha['equipo']['modelo'] or ficha['equipo']['fabricante'], "fila": f, "escalera": e,
            "mejor": next((x["repo"] for x in e if x["cabe"] == "sí"), None), "avisos": avisos(ficha, caso, cat), "caso": caso}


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
