"""El inventario de la zona (paso 5): lo que el TI del despacho firma antes de decir «nada sale».

    python pipeline/inventario.py      # ≈ 15 s; desde afuera de la zona, como quien audita

Cuatro preguntas, cada una con su evidencia: ¿qué escucha cada pieza del despacho, y en qué dirección? ¿la pared
está (desde la zona no se llega a internet)? ¿alguien intentó salir? (el log del gateway, el registro de Python de
la zona y lo que la pared cortó, según el registro del sistema). Un «nada sale» sin estas cuatro es una opinión.

Contrato (lo revisa verificar.py salidas):
- escuchan() → [{"puerto", "pieza", "proceso", "pid", "direccion", "solo_local"}]: cada socket TCP en LISTEN de los
  puertos del despacho (mundo.comun.PIEZAS: 8101, 8104, 4000, 9932, 5434), con lsof -nP -iTCP -sTCP:LISTEN.
  solo_local = la dirección es 127.0.0.1 o [::1]; * (todas las interfaces, 0.0.0.0) no lo es: ahí cualquiera de la
  red del despacho llega directo al motor, sin pasar por el gateway, sus claves ni su registro.
- pared() → lo que dice mundo.red.probar() (curl desde la zona a huggingface.co y a 1.1.1.1; y 127.0.0.1 de control).
- avisos_gateway() → las líneas de .taller/gateway.log que dicen que LiteLLM intentó bajar algo de internet
  («Failed to fetch», «fetch attempt», «could not reach»), recortadas a 200 caracteres.
- salidas() → las líneas de .taller/salidas.log (el registro de Python de la zona).
- cortes(desde) → {proceso: {"intentos", "destinos"}}: lo que la pared cortó desde esa hora, según el registro del
  sistema (log show, los mensajes «Sandbox: … deny(1) network-outbound»), sin contar los curl de pared(). Python sale
  como «Python(pid)»: el pid dice si fue el gateway o la API (.taller/*.pid). Es evidencia, no un veredicto.
- inventario() → escribe resultados/inventario.json: {"escuchan", "pared", "gateway", "salidas", "cortes", "desde",
  "fecha", "ok"}, con ok = todo lo que escucha es solo local, la pared está, el gateway no intentó bajar nada y el
  registro de Python está vacío.
"""
from __future__ import annotations

import re
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
from mundo.comun import GATEWAY_LOG, PIEZAS, RESULTADOS, SALIDAS, TALLER, escribir_json  # noqa: E402
from mundo.red import probar  # noqa: E402

AVISOS = re.compile(r"Failed to fetch|fetch attempt|could not reach", re.I)
CORTE = re.compile(r"Sandbox: (\S+?)\((\d+)\) deny\(1\) network-outbound ?(.*)$")


def escuchan() -> list[dict]:
    r = subprocess.run(["lsof", "-nP", "-iTCP", "-sTCP:LISTEN", "-Fpcn"], capture_output=True, text=True)
    out, pid, proceso = [], None, None
    for l in r.stdout.splitlines():
        if l.startswith("p"):
            pid = int(l[1:])
        elif l.startswith("c"):
            proceso = l[1:]
        elif l.startswith("n"):
            direccion, _, puerto = l[1:].rpartition(":")
            if puerto.isdigit() and int(puerto) in PIEZAS:
                out.append({"puerto": int(puerto), "pieza": PIEZAS[int(puerto)], "proceso": proceso, "pid": pid,
                            "direccion": direccion, "solo_local": direccion in ("127.0.0.1", "[::1]", "localhost")})
    return sorted(out, key=lambda x: (x["puerto"], x["direccion"]))


def pared() -> dict:
    return probar()


def avisos_gateway() -> list[str]:
    if not GATEWAY_LOG.exists():
        return []
    return [l[:200] for l in GATEWAY_LOG.read_text(errors="replace").splitlines() if AVISOS.search(l)]


def salidas() -> list[str]:
    return [l for l in SALIDAS.read_text().splitlines() if l.strip()] if SALIDAS.exists() else []


def cortes(desde: str) -> dict:
    r = subprocess.run(["/usr/bin/log", "show", "--start", desde, "--style", "compact", "--predicate",
                        'sender == "Sandbox" AND eventMessage CONTAINS "network-outbound"'], capture_output=True, text=True, timeout=120)
    out: dict = {}
    for l in r.stdout.splitlines():
        m = CORTE.search(l)
        if not m or m.group(1) == "curl":
            continue
        rep = re.search(r"(\d+) duplicate reports? for", l)
        x = out.setdefault(f"{m.group(1)}({m.group(2)})", {"intentos": 0, "destinos": []})
        x["intentos"] += int(rep.group(1)) if rep else 1
        if m.group(3) and m.group(3) not in x["destinos"]:
            x["destinos"].append(m.group(3))
    return out


def inventario() -> dict:
    pids = [p for p in (TALLER / f"{n}.pid" for n in ("grande", "chico", "gateway", "api")) if p.exists()]
    desde = datetime.fromtimestamp(min((p.stat().st_mtime for p in pids), default=time.time() - 3600)).strftime("%Y-%m-%d %H:%M:%S")
    d = {"escuchan": escuchan(), "pared": pared(), "gateway": avisos_gateway(), "salidas": salidas(), "cortes": cortes(desde),
         "desde": desde, "fecha": time.strftime("%Y-%m-%dT%H:%M:%S%z")}
    d["ok"] = bool(d["escuchan"]) and all(x["solo_local"] for x in d["escuchan"]) and d["pared"]["pared"] and not d["gateway"] and not d["salidas"]
    escribir_json(RESULTADOS / "inventario.json", d)
    return d


if __name__ == "__main__":
    d = inventario()
    print("qué escucha:")
    for x in d["escuchan"]:
        print(f"  {'✓' if x['solo_local'] else '✗'} {x['puerto']:<5} {x['pieza']:<21} {x['proceso']:<16} pid {x['pid']:<6} en {x['direccion']}")
    p = d["pared"]
    print(f"la pared: {'está' if p['pared'] else 'NO está'} · huggingface.co: {p['dns']['error'] or 'pasa'} · 1.1.1.1: {p['ip']['error'] or 'pasa'}")
    print(f"el gateway intentó bajar algo: {len(d['gateway'])} línea(s) en su log" + "".join(f"\n  {l}" for l in d["gateway"][:3]))
    print(f"el registro de Python de la zona: {len(d['salidas'])} intento(s)" + "".join(f"\n  {l}" for l in d["salidas"][:3]))
    print(f"lo que la pared cortó desde {d['desde']} (registro del sistema, sin los curl de la prueba): "
          + (", ".join(f"{k} {v['intentos']} ({', '.join(v['destinos']) or 'sin destino visible'})" for k, v in d["cortes"].items()) or "nada"))
    print(("✓" if d["ok"] else "✗") + " resultados/inventario.json · " + ("nada escucha fuera de 127.0.0.1 y nada salió" if d["ok"] else "hay algo que revisar"))
