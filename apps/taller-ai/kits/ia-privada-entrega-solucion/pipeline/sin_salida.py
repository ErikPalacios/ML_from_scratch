"""Paso 4: la prueba de que nada sale. La pila instalada, revisada desde adentro, y su evidencia en resultados/.

    python pipeline/sin_salida.py

Que el servidor «no tenga internet» es una promesa; esto la convierte en evidencia que el despacho puede archivar.
Tres preguntas: ¿las redes de la pila están cerradas?, ¿desde adentro se puede salir? (se intenta, a propósito), y
¿alguna pieza intentó salir por su cuenta? (sus registros).

Contrato (lo revisa verificar.py sin_salida):
- redes() → {nombre: {"interna": bool, "servicios": [...]}} de las redes del proyecto despacho en el servidor
  (docker network inspect), más la LAN del servidor (dojo-entrega-lan, en el Docker de tu Mac).
- intentar(red) → {"dns", "ip", "registro", "adentro"}: desde un contenedor desechable en esa red, con una imagen
  que YA está en el servidor (la de tu RAG: trae Python), ¿resuelve huggingface.co?, ¿abre 1.1.1.1:443?, ¿abre
  registry-1.docker.io:443?, y como control, ¿llega al gateway (gateway:4000) por adentro? Cada valor:
  {"salio": bool, "detalle": "…"}. El contenedor corre con --pull never y se borra al terminar.
- registros() → {servicio: [líneas]}: las líneas del log de cada servicio de la pila que delatan un intento de
  salir (INTENTOS: «Failed to fetch», «huggingface.co», «githubusercontent», «registry-1.docker.io»,
  «Temporary failure in name resolution», «Could not establish connection», «Name or service not known»).
- avisos() → {servicio: [líneas]}: las que mencionan telemetría o estadísticas de uso (AVISOS: «telemetry device»,
  «telemetry_1ds», «usage stats»), que no son un intento de salir pero dicen que esa pieza trae algo que lo haría si
  pudiera. Las líneas, sin los códigos de color de la terminal.
- probar() → escribe resultados/sin_salida.json: {"fecha", "version", "redes", "intentos": {red: intentar(red)},
  "registros", "avisos", "zona": lo que anotó el registro de Python de la zona (.taller/salidas.log), "ok"}.
  ok = las redes de la pila que no son «oficina» son internas, nada salió de ninguna red, el control de adentro sí
  llegó, ningún registro tiene intentos, y la zona no anotó nada.
"""
from __future__ import annotations

import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
from mundo import pila  # noqa: E402
from mundo.comun import (ESTADO, PROYECTO, RED_LAN, RESULTADOS, SALIDAS, VERSIONES, contenedores, escribir_json, fabrica,  # noqa: E402
                         leer_json, servidor)

INTENTOS = ["Failed to fetch", "huggingface.co", "githubusercontent", "registry-1.docker.io",
            "Temporary failure in name resolution", "Could not establish connection", "Name or service not known"]
AVISOS = ["telemetry device", "telemetry_1ds", "usage stats", "usage_stats"]

PRUEBA = r"""
import json, socket
def t(f):
    try:
        f(); return {"salio": True, "detalle": "conectó"}
    except Exception as e:
        return {"salio": False, "detalle": f"{type(e).__name__}: {e}"[:160]}
r = {"dns": t(lambda: socket.getaddrinfo("huggingface.co", 443)),
     "ip": t(lambda: socket.create_connection(("1.1.1.1", 443), timeout=5).close()),
     "registro": t(lambda: socket.create_connection(("registry-1.docker.io", 443), timeout=5).close()),
     "adentro": t(lambda: socket.create_connection(("gateway", 4000), timeout=5).close())}
print(json.dumps(r))
"""


def imagen_con_python() -> str:
    man = leer_json(VERSIONES / (leer_json(ESTADO, {}) or {}).get("actual", "-") / "MANIFIESTO.json", {}) or {}
    rag = man.get("imagenes", {}).get("rag")
    if not rag:
        raise SystemExit("✗ no hay una versión instalada (servidor/estado.json): instala primero (paso 3)")
    return rag["digest"]


def redes() -> dict:
    out = {}
    r = servidor("network", "ls", "--filter", f"label=com.docker.compose.project={PROYECTO}", "--format", "{{.Name}}")
    for nombre in r.stdout.split():
        d = json.loads(servidor("network", "inspect", nombre).stdout)[0]
        out[nombre] = {"interna": d.get("Internal", False),
                       "servicios": sorted(c["Name"].split("-")[1] if c["Name"].count("-") >= 2 else c["Name"] for c in d.get("Containers", {}).values())}
    r = fabrica("network", "inspect", RED_LAN)
    if r.returncode == 0:                                       # en tu Mac: la red del servidor (el dind)
        lan = json.loads(r.stdout)[0]
        out[RED_LAN] = {"interna": lan.get("Internal", False), "servicios": ["el servidor"]}
    return out


def intentar(red: str) -> dict:
    r = servidor("run", "--rm", "--pull", "never", "--network", red, "--entrypoint", "python", imagen_con_python(), "-c", PRUEBA, timeout=120)
    if r.returncode:
        return {"error": (r.stdout + r.stderr).strip()[-300:]}
    return json.loads(r.stdout.strip().splitlines()[-1])


def _buscar(patrones: list[str]) -> dict:
    out = {}
    for c in contenedores():
        limpio = re.sub(r"\x1b\[[0-9;]*m", "", pila.log(c["servicio"], 2000))      # sin los códigos de color de la terminal
        lineas = [l.strip()[:300] for l in limpio.splitlines() if any(re.search(re.escape(p), l, re.I) for p in patrones)]
        if lineas:
            out[c["servicio"]] = lineas[:5]
    return out


def registros() -> dict:
    return _buscar(INTENTOS)


def avisos() -> dict:
    return _buscar(AVISOS)


def probar() -> dict:
    rs = redes()
    intentos = {red: intentar(red) for red in rs if red != RED_LAN}
    reg, avi = registros(), avisos()
    zona = [l for l in SALIDAS.read_text().splitlines() if l.strip()] if SALIDAS.exists() else []
    ok = (all(x["interna"] for n, x in rs.items() if not n.endswith("_oficina"))
          and all("error" not in i and not any(i[k]["salio"] for k in ("dns", "ip", "registro")) and i["adentro"]["salio"]
                  for i in intentos.values())
          and not reg and not zona)
    r = {"fecha": datetime.now(timezone.utc).isoformat(timespec="seconds"), "version": (leer_json(ESTADO, {}) or {}).get("actual"),
         "redes": rs, "intentos": intentos, "registros": reg, "avisos": avi, "zona": zona, "ok": ok}
    escribir_json(RESULTADOS / "sin_salida.json", r)
    return r


if __name__ == "__main__":
    r = probar()
    for n, x in r["redes"].items():
        print(f"  red {n:<24} {'interna' if x['interna'] else 'con puerta de enlace':<20} {', '.join(x['servicios'])}")
    for red, i in r["intentos"].items():
        if "error" in i:
            print(f"  ✗ desde {red}: no se pudo probar: {i['error']}")
            continue
        for k in ("dns", "ip", "registro", "adentro"):
            x = i[k]
            bien = x["salio"] if k == "adentro" else not x["salio"]
            print(f"  {'✓' if bien else '✗'} desde {red:<20} {k:<9} {'llega' if x['salio'] else 'no llega'} · {x['detalle'][:90]}")
    print(f"  registros con intentos de salir: {r['registros'] or 'ninguno'}")
    print(f"  avisos (telemetría): {r['avisos'] or 'ninguno'}")
    print(f"  la zona anotó: {len(r['zona'])} intento(s)")
    print(("✓" if r["ok"] else "✗") + f" nada sale de la versión {r['version']} (resultados/sin_salida.json)" if r["ok"] else
          "✗ algo sale, o algo intentó salir (resultados/sin_salida.json)")
    sys.exit(0 if r["ok"] else 1)
