"""¿El contenedor le cuesta FPS o memoria a la banda, y con qué límite de memoria corre? Lee sobrecosto.txt (los mismos segundos
fuera y dentro del contenedor), la decisión de la estación 4 (la memoria libre), tus arranques.json e imagen-revisada.json, y
cómo llegó la imagen (mandar.txt, jalar.txt), y escribe contenedor.json, contenedor.md y decision.json (borde/contenedor v1)
para las estaciones 6 y 7.

    python3 pipeline/contenedor.py        (después de pipeline/imagen.py y pipeline/arranques.py)
"""
from __future__ import annotations

import json
import math
import shlex
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
from mundo.comun import (ARRANQUES, CONTENEDOR, DECISION, ENTRADA, IMAGEN_REVISADA, captura, caso, es_muestra,  # noqa: E402
                         escribir_json, escribir_texto, kv, leer_json, leer_texto, secciones, sha256_de)


def num(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def sobrecosto(texto: str, c: dict) -> dict:
    """sobrecosto.txt → {fps_fuera, fps_dentro, pct (cuánto pierde dentro, en % de fuera), oom, codigo_dentro, pico_mb (lo que el
    cgroup del contenedor vio en su pico), nvmap_mb (lo de la GPU, de toda la Jetson), memavail_fuera_mb, memavail_dentro_mb,
    memoria_prueba_mb, problemas}.

    - pct ≤ SOBRECOSTO_FPS_MAX_PCT (un contenedor no es una máquina virtual: es un proceso con otra vista del sistema)
    - dentro no murió por memoria (oom no) y terminó con código 0"""
    s = secciones(texto)
    cf, fu, fm, de, dm = (kv(s.get(n, [])) for n in ("config", "fuera", "fuera-memoria", "dentro", "dentro-memoria"))
    ff, fd = num(fu.get("fps_punta")), num(de.get("fps_punta"))
    pct = round((ff - fd) / ff * 100, 1) if ff and fd is not None else None
    problemas = []
    if ff is None or fd is None:
        problemas.append("sobrecosto.txt no trae fps_punta de las dos corridas (¿se cortó alguna?)")
    elif pct > c["SOBRECOSTO_FPS_MAX_PCT"]:
        problemas.append(f"dentro pierde {pct} % de los FPS ({ff} → {fd}): más de SOBRECOSTO_FPS_MAX_PCT ({c['SOBRECOSTO_FPS_MAX_PCT']} %)")
    if de.get("oom") == "si":
        problemas.append(f"el kernel mató al contenedor por memoria con --memory {cf.get('memoria_mb')}m (OOMKilled): el límite es muy bajo")
    elif de.get("codigo") != "0":
        problemas.append(f"el contenedor terminó con código {de.get('codigo')}")
    pico = num(dm.get("cgroup_pico_mb"))
    if pico is None:
        problemas.append("no hay cgroup_pico_mb de dentro: muestrear.py no encontró el cgroup del contenedor")
    return {"fps_fuera": ff, "fps_dentro": fd, "pct": pct, "oom": de.get("oom") == "si", "codigo_dentro": int(de.get("codigo", -1)),
            "pico_mb": pico, "nvmap_mb": num(dm.get("nvmap_max_mb")), "memavail_fuera_mb": num(fm.get("memavailable_min_mb")),
            "memavail_dentro_mb": num(dm.get("memavailable_min_mb")), "memoria_prueba_mb": num(cf.get("memoria_mb")),
            "segundos": num(cf.get("segundos")), "problemas": problemas}


def limite(pico_mb: float, libre_mb: float, c: dict) -> dict:
    """El límite de memoria de la banda: el pico que vio el cgroup + MARGEN_MB, redondeado HACIA ARRIBA a MEMORIA_PASO_MB. El tope:
    lo que la estación 4 dejó libre con la banda corriendo, más lo que la banda ya usa (pico_mb). → {limite_mb, tope_mb, cabe}."""
    paso = c["MEMORIA_PASO_MB"]
    lim = int(math.ceil((pico_mb + c["MARGEN_MB"]) / paso) * paso)
    tope = round(libre_mb + pico_mb, 1)
    return {"limite_mb": lim, "tope_mb": tope, "cabe": lim <= tope}


def comando(texto: str) -> list[str]:
    """Los flags del docker run de una captura de correr.sh, sin la imagen ni lo que va después. Sin --name (va aparte) ni --memory
    (el límite de esta estación se agrega después), y sin las variables DOJO_* de prueba: DOJO_TARJETA sí se queda (sin ella
    arranque.py no sabe qué tarjeta es, la llave cambia y el engine se vuelve a construir)."""
    linea = kv(secciones(texto).get("comando", []))
    partes = shlex.split("docker " + linea.get("docker", ""))[2:]
    flags, i = [], 0
    while i < len(partes) and partes[i].startswith("-"):
        con_valor = partes[i] in ("--name", "-v", "-e", "--runtime", "--network", "--memory", "--cap-add") and "=" not in partes[i]
        par = partes[i:i + 2] if con_valor else partes[i:i + 1]
        fuera = par[0] in ("--name", "--memory") or (par[0] == "-e" and par[-1].startswith("DOJO_") and not par[-1].startswith("DOJO_TARJETA="))
        if not fuera:
            flags += par
        i += len(par)
    return flags


def todo(c: dict, carpeta: Path = ENTRADA) -> dict:
    img, arr = leer_json(IMAGEN_REVISADA), leer_json(ARRANQUES)
    if not img or not arr:
        raise SystemExit("✗ faltan imagen-revisada.json o arranques.json: python3 pipeline/imagen.py y python3 pipeline/arranques.py")
    d4 = leer_json(carpeta / "estacion4" / "decision.json")
    if not d4 or d4.get("esquema") != "borde/memoria v1":
        raise SystemExit("✗ falta la decisión de la estación 4 (entrada/estacion4/decision.json, esquema borde/memoria v1)")
    t_sob = leer_texto(captura("sobrecosto", carpeta))
    sob = sobrecosto(t_sob, c)
    lim = limite(sob["pico_mb"] or 0, d4["libre_mb"], c) if sob["pico_mb"] is not None else {"limite_mb": None, "tope_mb": None, "cabe": False}
    problemas = list(sob["problemas"])
    if sob["pico_mb"] is not None and not lim["cabe"]:
        problemas.append(f"el límite ({lim['limite_mb']} MB) no cabe en lo que la estación 4 dejó libre más lo que ya usa la banda ({lim['tope_mb']} MB)")
    if not img["ok"]:
        problemas.append("la imagen tiene problemas (imagen-revisada.json): " + "; ".join(img["problemas"]))
    if not arr["ok"]:
        problemas.append("los arranques tienen problemas (arranques.json): " + "; ".join(arr["problemas"]))
    t_arr2 = leer_texto(captura("arranque-2", carpeta))
    flags = comando(t_arr2)
    if lim["limite_mb"]:
        flags += ["--memory", f"{lim['limite_mb']}m"]
    prep = kv(secciones(leer_texto(captura("preparar", carpeta))).get("version", []))
    envio = {}
    for n, ok in (("mandar", lambda s: kv(s.get("alla", [])).get("igual") == "si"), ("jalar", lambda s: kv(s.get("pull", [])).get("codigo") == "0")):
        p = captura(n, carpeta)
        envio[{"mandar": "save", "jalar": "registro"}[n]] = p.exists() and ok(secciones(leer_texto(p)))
    muestra = arr["muestra"] or es_muestra(t_sob) or bool(d4.get("muestra"))
    r = {"esquema": "borde/contenedor-revision v1", "muestra": muestra, "sobrecosto": sob, "memoria": lim,
         "memoria_libre_b4_mb": d4["libre_mb"], "docker_run": flags, "envio": envio,
         "docker_jetson": (prep.get("servidor") or "").split(" ")[0] or None, "problemas": problemas, "ok": not problemas,
         "huellas": {"sobrecosto.txt": sha256_de(captura("sobrecosto", carpeta)), "arranque-2.txt": sha256_de(captura("arranque-2", carpeta))}}
    return r


def decision(r: dict, c: dict) -> dict:
    img, arr = leer_json(IMAGEN_REVISADA), leer_json(ARRANQUES)
    etiqueta = img["etiqueta"].rsplit(":", 1)[-1]
    return {"esquema": "borde/contenedor v1", "muestra": r["muestra"], "para": "estaciones 6 (offline) y 7 (ota)",
            "imagen": f"{c['IMAGEN']}:{etiqueta}", "etiqueta": etiqueta, "config_id": img["config_id"],
            "base": c["BASE_IMAGEN"], "base_digest": img["base_digest"], "plataforma": img["arquitectura"],
            "contenedor": c["CONTENEDOR"], "volumen": c["VOLUMEN"], "llave_engine": arr["primero"]["llave"],
            "tensorrt": arr["primero"]["tensorrt"], "s_primer_arranque": arr["primero"]["s_arranque"], "s_reuso": arr["segundo"]["s_arranque"],
            "docker_run": r["docker_run"], "memoria_mb": r["memoria"]["limite_mb"], "sobrecosto_pct": r["sobrecosto"]["pct"],
            "fps_dentro": r["sobrecosto"]["fps_dentro"], "envio": r["envio"], "docker_jetson": r["docker_jetson"],
            "huellas": {"imagen-revisada.json": sha256_de(IMAGEN_REVISADA), "arranques.json": sha256_de(ARRANQUES),
                        "contenedor.json": sha256_de(CONTENEDOR)}}


def markdown(r: dict, d: dict) -> str:
    s, m = r["sobrecosto"], r["memoria"]
    probs = "\n".join(f"- ✗ {p}" for p in r["problemas"]) or "- ✓ lista para las estaciones 6 y 7"
    return f"""# El contenedor {'(MUESTRAS del kit)' if r['muestra'] else '(tu Jetson)'}

## Sobrecosto ({s['segundos']:.0f} s de cámara, lector tubo)

| | FPS de punta a punta | MemAvailable mínimo (MB) |
|---|---:|---:|
| fuera del contenedor | {s['fps_fuera']} | {s['memavail_fuera_mb']} |
| dentro (--memory {s['memoria_prueba_mb']:.0f}m) | {s['fps_dentro']} | {s['memavail_dentro_mb']} |

Pierde {s['pct']} % · OOM {'sí' if s['oom'] else 'no'} · el cgroup vio {s['pico_mb']} MB en su pico; la GPU (nvmap) tenía {s['nvmap_mb']} MB
de toda la Jetson. Si el pico del cgroup es mucho menor que lo que la banda usa en total, la memoria de la GPU no cuenta contra
--memory: el límite cubre lo de la CPU, no el engine ni los búferes de la GPU.

## Límite de memoria

{s['pico_mb']} + {d.get('margen_mb', '')} margen → **{m['limite_mb']} MB** (tope: {m['tope_mb']} MB = lo libre de la estación 4 + lo que ya usa).

## El docker run de la banda

```
docker run --name {d['contenedor']} {' '.join(shlex.quote(x) for x in d['docker_run'])} {d['imagen']}
```

Llegó por: {', '.join(k for k, v in r['envio'].items() if v) or 'nada todavía'} · Docker de la Jetson {r['docker_jetson']}.

{probs}
"""


def main() -> None:
    c = caso()
    r = todo(c)
    escribir_json(CONTENEDOR, r)
    d = decision(r, c)
    d["margen_mb"] = c["MARGEN_MB"]
    escribir_json(DECISION, d)
    escribir_texto(CONTENEDOR.with_suffix(".md"), markdown(r, d))
    s = r["sobrecosto"]
    print(f"{'✓' if r['ok'] else '✗'} fuera {s['fps_fuera']} FPS, dentro {s['fps_dentro']} ({s['pct']} %) · límite {r['memoria']['limite_mb']} MB"
          f"{' (MUESTRAS)' if r['muestra'] else ''} → contenedor.json, contenedor.md, decision.json")
    for p in r["problemas"]:
        print(f"  ✗ {p}")


if __name__ == "__main__":
    main()
