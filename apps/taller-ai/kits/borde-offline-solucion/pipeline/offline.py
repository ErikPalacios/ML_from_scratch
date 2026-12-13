"""Las cuentas de la estación y lo que se llevan las estaciones 7 y 8. Lee caso.env, las capturas (mac-py36: los bytes por
evento medidos con SQLite 3.22; sin-red: lo que la Jetson escribió a la microSD; servicio: los docker run) y lo que dejaron
entrega.py, cortes.py y disco.py, y escribe cuentas.json, offline.md y decision.json (esquema borde/offline v1).

    python3 pipeline/offline.py
"""
from __future__ import annotations

import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
from mundo.comun import (CORTES, CUENTAS, DECISION, DISCO, ENTRADA, ENTREGA, ESTACION5, captura, caso, es_muestra,  # noqa: E402
                         escribir_json, escribir_texto, kv, leer_json, leer_texto, secciones, sha256_de)

ESQUEMA = "borde/offline v1"
CAMPOS_EVENTO = ["id", "banda", "arranque", "seq", "hora", "hora_mono", "producto", "orden", "veredicto", "top1", "confianza",
                 "p_min", "cuadros", "modelo", "engine", "foto", "fuente"]


def num(x):
    try:
        return float(str(x).split(" ")[0])
    except (TypeError, ValueError):
        return None


def cuentas(c: dict, medido: dict) -> dict:
    """Las cuentas de un día de banda. medido = {json_bytes, base_bytes_por_evento, escritos_por_evento_mac,
    escritos_por_evento_jetson (o None), muestra_jetson}. Devuelve:

    - eventos_dia = HORAS_DIA · 3600 / SEG_PRODUCTO
    - eventos_mb_dia = json_bytes · eventos_dia / 10⁶ (lo que viaja por la red)
    - video_mb_dia = VIDEO_MBPS · 10⁶ / 8 · 3600 · HORAS_DIA / 10⁶ (el video si se mandara) y veces = video / eventos
    - fotos_dia_max = FOTO_MAX_HORA · HORAS_DIA; fotos_mb_dia = fotos_dia_max · FOTO_KB / 1024; dias_fotos = FOTOS_MAX_MB / fotos_mb_dia
    - buffer_mb_dia = base_bytes_por_evento · eventos_dia / 10⁶ (lo que crece buffer.db sin enviar);
      dias_buffer = BUFFER_MAX_MB / buffer_mb_dia, y alcanza = dias_buffer ≥ DIAS_MIN
    - escritura_mb_dia_mac = escritos_por_evento_mac · eventos_dia / 10⁶ (WAL + checkpoints + fsync: lo que de verdad se escribe)
      y amplificacion = escritos_por_evento_mac / json_bytes; lo mismo con lo medido en la Jetson si lo hay"""
    eventos_dia = c["HORAS_DIA"] * 3600 / c["SEG_PRODUCTO"]
    jb = medido["json_bytes"]
    ev_mb = jb * eventos_dia / 1e6
    video_mb = c["VIDEO_MBPS"] * 1e6 / 8 * 3600 * c["HORAS_DIA"] / 1e6
    fotos_dia = c["FOTO_MAX_HORA"] * c["HORAS_DIA"]
    fotos_mb = fotos_dia * c["FOTO_KB"] / 1024
    buf_mb = medido["base_bytes_por_evento"] * eventos_dia / 1e6
    r = {"eventos_dia": round(eventos_dia), "json_bytes": jb, "eventos_mb_dia": round(ev_mb, 1),
         "video_mb_dia": round(video_mb), "veces": round(video_mb / ev_mb),
         "fotos_dia_max": fotos_dia, "fotos_mb_dia": round(fotos_mb, 1), "dias_fotos": round(c["FOTOS_MAX_MB"] / fotos_mb, 1),
         "buffer_mb_dia": round(buf_mb, 1), "dias_buffer": round(c["BUFFER_MAX_MB"] / buf_mb, 1),
         "escritura_mb_dia_mac": round(medido["escritos_por_evento_mac"] * eventos_dia / 1e6),
         "amplificacion_mac": round(medido["escritos_por_evento_mac"] / jb)}
    r["alcanza"] = r["dias_buffer"] >= c["DIAS_MIN"]
    if medido.get("escritos_por_evento_jetson"):
        r["escritura_mb_dia_jetson"] = round(medido["escritos_por_evento_jetson"] * eventos_dia / 1e6)
        r["amplificacion_jetson"] = round(medido["escritos_por_evento_jetson"] / jb)
    return r


# ---------------------------------------------------------------- plomería (dada)
def medido() -> dict:
    """Lo medido: mac-py36 (REAL: SQLite 3.22 en Docker en tu Mac) y la sección «### escrituras» de sin-red (la Jetson)."""
    p = captura("mac-py36")
    if not p.exists():
        raise SystemExit("✗ falta entrada/mac-py36.txt: bash mac/probar-py36.sh (≈ 10 min, en tu Mac)")
    e = kv(secciones(leer_texto(p)).get("escrituras", []))
    out = {"json_bytes": num(e.get("json_bytes")), "base_bytes_por_evento": num(e.get("base_bytes_por_evento")),
           "escritos_por_evento_mac": num(e.get("bytes_por_evento")), "escritos_por_evento_jetson": None, "muestra_jetson": None}
    if None in (out["json_bytes"], out["base_bytes_por_evento"], out["escritos_por_evento_mac"]):
        raise SystemExit("✗ mac-py36.txt no tiene «### escrituras» completa (json_bytes, bytes_por_evento, base_bytes_por_evento)")
    s = captura("sin-red")
    if s.exists():
        t = leer_texto(s)
        j = kv(secciones(t).get("escrituras", []))
        out["escritos_por_evento_jetson"] = num(j.get("bytes_por_evento"))
        out["muestra_jetson"] = es_muestra(t)
    return out


def comandos() -> dict:
    """Los dos docker run de servicio.sh instalar (la Jetson; si no está, el de tu Mac) y la imagen y el receptor que usó."""
    for nombre in ("servicio", "mac-servicio"):
        p = captura(nombre)
        if p.exists():
            t = leer_texto(p)
            s = secciones(t)
            cmd = [l for l in s.get("comandos", []) if l.startswith("docker run")]
            cfg = kv(s.get("config", []))
            return {"de": nombre, "muestra": es_muestra(t), "banda": cmd[0] if cmd else None,
                    "enviador": cmd[1] if len(cmd) > 1 else None, "imagen": cfg.get("imagen"), "receptor": cfg.get("receptor")}
    raise SystemExit("✗ falta entrada/servicio.txt (la Jetson: servicio.sh instalar; o la MUESTRA del kit)")


def problemas(c: dict, cu: dict, ent: dict, cor: dict, dis: dict, cmd: dict) -> list[str]:
    p = []
    if not cu["alcanza"]:
        p.append(f"el buffer aguanta {cu['dias_buffer']} días sin red: menos que DIAS_MIN ({c['DIAS_MIN']}); sube BUFFER_MAX_MB")
    for nombre, d in (("entrega", ent), ("cortes", cor), ("disco", dis)):
        if d is None:
            p.append(f"falta {nombre}.json: python3 pipeline/{nombre}.py")
            continue
        for k, r in d.items():
            if r and r["problemas"]:
                p.append(f"{nombre} ({k}): {r['problemas'][0]}")
    for k in ("banda", "enviador"):
        x = cmd.get(k) or ""
        if "--restart unless-stopped" not in x:
            p.append(f"el docker run de {k} no tiene --restart unless-stopped")
    if "readonly" not in (cmd.get("enviador") or "") or "/run/secretos/token" not in (cmd.get("enviador") or ""):
        p.append("el enviador no monta el token como archivo de solo lectura (--mount …,dst=/run/secretos/token,readonly)")
    return p


def decision(c: dict, cu: dict, cmd: dict, muestra: bool) -> dict:
    e5 = leer_json(ESTACION5 / "decision.json", {})
    hu = {p.name: sha256_de(p) for p in (CUENTAS, ENTREGA, CORTES, DISCO) if p.exists()}
    return {"esquema": ESQUEMA, "muestra": muestra, "para": "estaciones 7 (ota: reentrenar con las fotos dudosas) y 8 (vigila)",
            "imagen": cmd["imagen"], "base_b5": e5.get("imagen"), "contenedores": {"banda": c["CONTENEDOR_BANDA"],
            "enviador": c["CONTENEDOR_ENVIADOR"]}, "volumen_datos": c["VOLUMEN_DATOS"], "volumen_motores": c["VOLUMEN_MOTORES"],
            "docker_run": {"banda": cmd["banda"], "enviador": cmd["enviador"]}, "receptor": cmd["receptor"],
            "token": {"mac": "~/dojo-b6/secretos/token", "jetson": "~/dojo/offline/secretos/token",
                      "contenedor": "/run/secretos/token (solo lectura)"},
            "recibido": {"base": "~/dojo-b6/recibido/recibido.db", "fotos": "~/dojo-b6/recibido/fotos/"},
            "evento": {"version": "evento v1", "id": "<banda>-<arranque8>-<seq>", "campos": CAMPOS_EVENTO},
            "entrega": "al menos una vez + id idempotente (INSERT OR IGNORE en la Mac): efectivamente una vez",
            "transporte": "HTTP en claro + Bearer token en la red local (riesgo escrito en la página; HMAC y TLS: lo que cambia)",
            "topes": {k: c[k] for k in ("BUFFER_MAX_MB", "DISCO_RESERVA_MB", "FOTOS_MAX_MB", "FOTO_MAX_HORA", "UMBRAL_DUDA",
                                        "RETENER_ENVIADOS_S", "LOTE", "ESPERA_MAX_S", "MAX_CUERPO", "MAX_FOTO")},
            "cuentas": cu, "huellas": hu}


def markdown(c: dict, cu: dict, cmd: dict, probs: list[str], med: dict) -> str:
    jet = (f"- En la Jetson{' (MUESTRA)' if med['muestra_jetson'] else ''}: {cu['escritura_mb_dia_jetson']} MB/día "
           f"({cu['amplificacion_jetson']}× el JSON)." if "escritura_mb_dia_jetson" in cu else "- En la Jetson: sin medir todavía.")
    return f"""# Sin internet: las cuentas

## Lo que viaja

| | por día |
|---|---:|
| eventos ({cu['eventos_dia']:,} de {cu['json_bytes']:.0f} B) | {cu['eventos_mb_dia']} MB |
| fotos dudosas (tope {cu['fotos_dia_max']} × {c['FOTO_KB']} KB) | {cu['fotos_mb_dia']} MB |
| el video a {c['VIDEO_MBPS']} Mb/s, si se mandara | {cu['video_mb_dia']:,} MB |

Los eventos pesan **{cu['veces']:,} veces menos** que el video.

## Lo que aguanta sin red

- buffer.db crece {cu['buffer_mb_dia']} MB/día → con BUFFER_MAX_MB = {c['BUFFER_MAX_MB']}: **{cu['dias_buffer']} días** (DIAS_MIN = {c['DIAS_MIN']}).
- Las fotos: FOTOS_MAX_MB = {c['FOTOS_MAX_MB']} → {cu['dias_fotos']} días al tope.

## Lo que se escribe en la microSD (un commit por evento)

- En tu Mac (SQLite 3.22 en Docker, REAL): {cu['escritura_mb_dia_mac']} MB/día ({cu['amplificacion_mac']}× el JSON): WAL, checkpoints y fsync.
{jet}

## Los dos contenedores ({'MUESTRA' if cmd['muestra'] else cmd['de']})

```
{cmd['banda']}
{cmd['enviador']}
```

{chr(10).join(f'- ✗ {x}' for x in probs) or '- ✓ lista para las estaciones 7 y 8'}
"""


def main() -> None:
    c = caso()
    med = medido()
    cu = cuentas(c, med)
    cmd = comandos()
    ent, cor, dis = leer_json(ENTREGA), leer_json(CORTES), leer_json(DISCO)
    probs = problemas(c, cu, ent, cor, dis, cmd)
    muestra = bool(cmd["muestra"] or med["muestra_jetson"] or any(r and r.get("muestra") for d in (ent, cor, dis) if d for r in d.values()))
    escribir_json(CUENTAS, {"cuentas": cu, "medido": med, "problemas": probs})
    escribir_texto(RAIZ / "offline.md", markdown(c, cu, cmd, probs, med))
    print(f"eventos {cu['eventos_mb_dia']} MB/día · video {cu['video_mb_dia']:,} MB/día ({cu['veces']:,}×) · buffer {cu['dias_buffer']} días · "
          f"microSD {cu['escritura_mb_dia_mac']} MB/día (Mac)")
    if probs:
        for x in probs:
            print(f"✗ {x}")
        print("→ cuentas.json y offline.md (sin decision.json: arregla lo de arriba)")
        DECISION.unlink(missing_ok=True)
        raise SystemExit(1)
    escribir_json(DECISION, decision(c, cu, cmd, muestra))
    print(f"→ cuentas.json, offline.md y decision.json ({ESQUEMA}{', MUESTRA' if muestra else ''})")


if __name__ == "__main__":
    main()
