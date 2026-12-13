"""¿Vuelve sola la banda después de un corte de luz, y con la base sana? Lee despues-del-corte.txt (y antes-del-corte.txt) de
la Jetson y mac-corte.txt (tu Mac: docker kill + docker start, que NO es un corte de luz), y escribe cortes.json y cortes.md.

    python3 pipeline/cortes.py
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
from mundo.comun import CORTES, ENTRADA, captura, caso, es_muestra, escribir_json, escribir_texto, json_de, kv, leer_texto, secciones  # noqa: E402


def num(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def contenedores(lineas: list[str]) -> dict:
    """«banda estado=running salud=healthy reinicios=0 … desde_boot_s=74.2» → {banda: {estado, salud, reinicios, desde_boot_s}}."""
    out = {}
    for l in lineas:
        nombre, _, resto = l.partition(" ")
        out[nombre] = dict(re.findall(r"(\w+)=(\S+)", resto))
    return out


def cortes(texto: str, antes: dict, c: dict, jetson: bool) -> dict:
    """Una captura de despues-del-corte.sh (y el JSON de «### antes» de antes-del-corte) → {banda, enviador, desde_boot_s,
    integrity, arranque_nuevo, perdidos_confirmados, argus, temporales, ext4, problemas: […], muestra}.

    Secciones: «### contenedores» (una línea por contenedor: estado=… salud=… reinicios=… desde_boot_s=…; el primero es la
    banda), «### camara» (argus_socket socket), «### systemd» (failed_to_start N), «### buffer» (el JSON de servicio.py revisar)
    y «### ext4» (lo que dmesg dijo del journal).

    Criterios:
    - banda y enviador «running» sin que nadie los arrancara. RestartCount vuelve a 0 cuando arranca dockerd: no se usa.
    - en la Jetson (jetson=True): la banda arriba en ≤ ARRANQUE_MAX_S desde que arrancó Linux (desde_boot_s, reloj monotónico);
      el socket de la cámara es un socket (no un directorio que Docker creó); ningún «failed to start container».
      En la Mac no hay boot (docker start): esos tres no se juzgan.
    - integrity_check ok y ningún temporal suelto en fotos/
    - perdidos_confirmados = lo que antes-del-corte ya tenía guardado y ya no está: los eventos de los arranques viejos
      (guardados − los del arranque nuevo) tienen que ser ≥ los guardados de antes. Debe ser 0 (synchronous=FULL).
    - hubo un arranque nuevo (otro id de arranque que el último de antes) y su seq empezó en 1"""
    s = secciones(texto)
    cs = contenedores(s.get("contenedores", []))
    nombres = list(cs)
    banda, env = (cs[nombres[0]] if nombres else {}), (cs[nombres[1]] if len(nombres) > 1 else {})
    buf = json_de(s.get("buffer", []))
    contar, revisar = buf.get("contar", {}), buf.get("revisar", {})
    ult = contar.get("ultimos_arranques") or [{}]
    nuevo = ult[-1]
    ant = antes.get("contar", {})
    ant_arr = (ant.get("ultimos_arranques") or [{}])[-1].get("arranque")
    viejos = (contar.get("guardados") or 0) - (nuevo.get("eventos") or 0)
    r = {"banda": banda.get("estado"), "enviador": env.get("estado"), "desde_boot_s": num(banda.get("desde_boot_s")),
         "integrity": revisar.get("integrity_check"), "temporales": revisar.get("temporales"),
         "arranque_nuevo": nuevo.get("arranque") if nuevo.get("arranque") != ant_arr else None,
         "seq_min_nuevo": nuevo.get("seq_min"), "guardados_antes": ant.get("guardados"), "guardados_viejos": viejos,
         "perdidos_confirmados": max(0, ant["guardados"] - viejos) if "guardados" in ant else None,
         "argus": kv(s.get("camara", [])).get("argus_socket"), "failed_to_start": num(kv(s.get("systemd", [])).get("failed_to_start")),
         "ext4": s.get("ext4", [])[-3:], "jetson": jetson, "muestra": es_muestra(texto)}
    p = []
    for nombre, x in (("banda", banda), ("enviador", env)):
        if x.get("estado") != "running":
            p.append(f"{nombre} no volvió sola (estado {x.get('estado')}): ¿--restart unless-stopped? ¿docker.service habilitado?")
    if jetson:
        if r["desde_boot_s"] is None or r["desde_boot_s"] > c["ARRANQUE_MAX_S"]:
            p.append(f"la banda tardó {r['desde_boot_s']} s desde que arrancó Linux: más de ARRANQUE_MAX_S ({c['ARRANQUE_MAX_S']})")
        if r["argus"] not in (None, "socket"):
            p.append(f"/tmp/argus_socket es «{r['argus']}», no un socket: la cámara no va a funcionar")
        if r["failed_to_start"]:
            p.append(f"Docker no pudo arrancar {int(r['failed_to_start'])} contenedor(es) al arrancar (journalctl -u docker -b)")
    if r["integrity"] != "ok":
        p.append(f"integrity_check dice «{r['integrity']}»")
    if r["temporales"]:
        p.append(f"quedaron {r['temporales']} temporales en fotos/ (limpiar() los borra al arrancar: ¿arrancó banda.py?)")
    if r["perdidos_confirmados"] is None:
        p.append("no hay antes-del-corte: no se puede saber si se perdió algo ya guardado (despues-del-corte.sh --antes)")
    elif r["perdidos_confirmados"] > 0:
        p.append(f"se perdieron {r['perdidos_confirmados']} eventos que ya estaban guardados: ¿synchronous=FULL?")
    if not r["arranque_nuevo"]:
        p.append("no hay arranque nuevo: banda.py no volvió a empezar después del corte")
    elif r["seq_min_nuevo"] not in (1, None):
        p.append(f"el arranque nuevo empieza en seq {r['seq_min_nuevo']}: se perdieron sus primeros eventos")
    r["problemas"] = p
    return r


# ---------------------------------------------------------------- plomería (dada)
def markdown(rs: dict, c: dict) -> str:
    out = ["# El corte de luz", "", f"Un commit por evento: un corte se lleva a lo más el evento en curso (PERDIDOS_LUZ_MAX = "
           f"{c['PERDIDOS_LUZ_MAX']}); lo que ya tenía commit se queda.", ""]
    for nombre, r in rs.items():
        if r is None:
            out += [f"## {nombre}: falta la captura", ""]
            continue
        de = "MUESTRA del kit" if r["muestra"] else "REAL"
        out += [f"## {nombre} ({de}{'' if r['jetson'] else ', docker kill + docker start: no es un corte de luz'})", "",
                f"- banda {r['banda']} · enviador {r['enviador']} · desde el boot {r['desde_boot_s']} s · socket de la cámara {r['argus']}",
                f"- integrity_check {r['integrity']} · temporales {r['temporales']} · arranque nuevo {r['arranque_nuevo']} (seq desde {r['seq_min_nuevo']})",
                f"- guardados antes {r['guardados_antes']} · de los arranques viejos después {r['guardados_viejos']} · perdidos {r['perdidos_confirmados']}",
                f"- ext4: {' / '.join(r['ext4']) or '(nada en dmesg)'}", ""]
        out += [f"- ✗ {x}" for x in r["problemas"]] or ["- ✓ volvió sola y sana"]
        out.append("")
    return "\n".join(out)


def main() -> None:
    c = caso()
    rs = {}
    for nombre, antes_n, jetson in (("despues-del-corte", "antes-del-corte", True), ("mac-corte", None, False)):
        p = captura(nombre, ENTRADA)
        if not p.exists():
            rs[nombre] = None
            continue
        texto = leer_texto(p)
        a = captura(antes_n, ENTRADA) if antes_n else None
        antes = json_de(secciones(leer_texto(a)).get("antes", [])) if a and a.exists() else json_de(secciones(texto).get("antes", []))
        rs[nombre] = cortes(texto, antes, c, jetson)
    if rs["despues-del-corte"] is None:
        raise SystemExit("✗ falta entrada/despues-del-corte.txt (la Jetson: despues-del-corte.sh; o la MUESTRA del kit)")
    escribir_json(CORTES, rs)
    escribir_texto(CORTES.with_suffix(".md"), markdown(rs, c))
    for nombre, r in rs.items():
        if r:
            print(f"{nombre}: banda {r['banda']} · integrity {r['integrity']} · perdidos {r['perdidos_confirmados']} · "
                  f"{'✓' if not r['problemas'] else '✗ ' + r['problemas'][0]}")
    print(f"→ {CORTES.name} y {CORTES.with_suffix('.md').name}")


if __name__ == "__main__":
    main()
