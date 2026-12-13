"""Pasos 3 y 4: las puertas. Lee lo que dijo la laptop (quién escucha en WSL, el firewall y el perfil de red de Windows),
predice hasta dónde llega cada puerto, y lo compara con lo que vio tu Mac al tocarlos (la sonda). Las dos vistas tienen
que coincidir con el mapa de PUERTAS (caso.env).

    python3 pipeline/puertas.py     # entrada/red-windows.txt + entrada/red-wsl.txt + entrada/sonda.json → puertas.json y puertas.md

Contrato:
- escuchas(lineas) -> list[{"ip", "puerto"}], de la salida de `ss -ltnH` (sección «escuchas» de red-wsl.txt). La dirección
  local es la cuarta columna: «0.0.0.0:4000», «127.0.0.1:8000», «[::]:4000», «*:2222», «127.0.0.53%lo:53». Sin corchetes ni
  «%interfaz»; «*» es «0.0.0.0» (todas). puerto como int. Una línea que no es LISTEN, fuera.
- reglas(filas) -> list[dict], de las filas CSV de la sección «reglas» de red-windows.txt (las escribe windows/red.ps1, una
  por regla, ya en palabras fijas): {"fuente" ("hyperv" o "windows"), "nombre", "activa" (bool, de «True»), "entrada" (bool,
  direccion == «Inbound»), "permite" (bool, accion == «Allow»), "tcp" (bool, protocolo «TCP», «6» —el número de TCP— o «Any»), "puertos" (set de int,
  de «4000;9400»; «Any» → None, que quiere decir todos), "perfiles" (set: «Any» → {"Domain", "Private", "Public"}; «Private;
  Domain» → {"Private", "Domain"}), "remoto" (el texto tal cual: «Any», «LocalSubnet»…)}.
- alcance(puerto, esc, rs, red) -> ("red" | "laptop" | "cerrado", por_que). esc de escuchas(), rs de reglas(), red de
  leer_red() (abajo, dada: modo, perfil, entrada_por_omision, reenvios). Nadie escucha en el puerto → «cerrado». Solo en
  127.0.0.1 o ::1 → «laptop». En 0.0.0.0, :: u otra dirección, depende de la puerta de Windows:
    · modo «mirrored»: pasa si la política de entrada de Hyper-V para WSL es «Allow» (todo abierto: mal, pero pasa), o si hay
      una regla con fuente «hyperv», activa, de entrada, que permite, TCP, con el puerto (o None) y con el perfil de la red de
      ahora («Private», «Public» o «Domain») en sus perfiles;
    · modo «nat»: pasa si hay un reenvío de Windows a ese puerto (red["reenvios"]) Y una regla con fuente «windows» que cumple
      lo mismo.
  Pasa → «red»; si no, «cerrado» (escucha, pero el firewall no deja). por_que, una frase que diga qué decidió.
- auditar(pred, sonda, mapa) -> list[{"puerto", "debe", "laptop", "mac", "ok", "por_que"}], una fila por puerto del mapa, en su
  orden. pred = {puerto: (alcance, por_que)}; sonda = sonda.json (sonda["tcp"][str(puerto)] es True si tu Mac pudo abrir
  una conexión). «mac» es «abierto» o «cerrado». ok si pred == debe Y lo de la Mac cuadra con debe («red» → abierto; «laptop»
  y «cerrado» → cerrado). por_que: «» si ok; si no, cuál de las dos vistas no cuadra y con qué.
"""
from __future__ import annotations

import ipaddress
import sys
from datetime import datetime
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
from mundo.comun import (CAB_RED_WINDOWS, CAB_RED_WSL, PUERTAS, RED_WINDOWS, RED_WSL, SONDA, caso, csv_filas, escribir_json, escribir_texto,  # noqa: E402
                         es_muestra, leer_json, leer_texto, mapa_puertas, secciones)

ESQUEMA = "gpu-casa/puertas v1"
PERFILES = {"Domain", "Private", "Public"}
CATEGORIA = {"Private": "Private", "Public": "Public", "DomainAuthenticated": "Domain"}   # NetworkCategory → perfil del firewall


def escuchas(lineas: list[str]) -> list[dict]:
    out = []
    for linea in lineas:
        cols = linea.split()
        if len(cols) < 5 or cols[0] != "LISTEN":
            continue
        ip, _, puerto = cols[3].rpartition(":")
        ip = ip.strip("[]").split("%")[0]
        out.append({"ip": "0.0.0.0" if ip == "*" else ip, "puerto": int(puerto)})
    return out


def reglas(filas: list[dict]) -> list[dict]:
    out = []
    for f in filas:
        pu = f["puertos"].strip()
        pe = f["perfiles"].strip()
        out.append({"fuente": f["fuente"], "nombre": f["nombre"], "activa": f["activa"] == "True", "entrada": f["direccion"] == "Inbound",
                    "permite": f["accion"] == "Allow", "tcp": f["protocolo"] in ("TCP", "6", "Any"),
                    "puertos": None if pu in ("Any", "") else {int(x) for x in pu.split(";") if x.strip()},
                    "perfiles": set(PERFILES) if pe in ("Any", "") else {x.strip() for x in pe.split(";") if x.strip()},
                    "remoto": f["remoto"]})
    return out


def _local(ip: str) -> bool:
    try:
        return ipaddress.ip_address(ip).is_loopback
    except ValueError:
        return False


def alcance(puerto: int, esc: list[dict], rs: list[dict], red: dict) -> tuple[str, str]:
    ips = [e["ip"] for e in esc if e["puerto"] == puerto]
    if not ips:
        return "cerrado", "nadie escucha en ese puerto"
    if all(_local(ip) for ip in ips):
        return "laptop", f"escucha solo en {', '.join(sorted(set(ips)))}"
    perfil = red["perfil"]
    fuente = "hyperv" if red["modo"] == "mirrored" else "windows"
    buena = next((r["nombre"] for r in rs if r["fuente"] == fuente and r["activa"] and r["entrada"] and r["permite"] and r["tcp"]
                  and (r["puertos"] is None or puerto in r["puertos"]) and perfil in r["perfiles"]), None)
    if red["modo"] == "mirrored":
        if red.get("entrada_por_omision") == "Allow":
            return "red", "la política de entrada de Hyper-V para WSL deja pasar TODO (Allow)"
        if buena:
            return "red", f"escucha en {', '.join(sorted(set(ips)))} y la regla de Hyper-V «{buena}» lo deja pasar en el perfil {perfil}"
        return "cerrado", f"escucha en {', '.join(sorted(set(ips)))}, pero ninguna regla de Hyper-V lo deja pasar en el perfil {perfil}"
    if puerto not in red.get("reenvios", {}):
        return "cerrado", "red NAT: Windows no reenvía ese puerto a WSL (netsh interface portproxy)"
    if buena:
        return "red", f"red NAT: Windows lo reenvía a WSL y la regla «{buena}» lo deja pasar en el perfil {perfil}"
    return "cerrado", f"red NAT: se reenvía, pero ninguna regla del firewall de Windows lo deja pasar en el perfil {perfil}"


def auditar(pred: dict, sonda: dict, mapa: dict[int, str]) -> list[dict]:
    out = []
    for puerto, debe in mapa.items():
        lap, por = pred[puerto]
        mac = "abierto" if sonda["tcp"].get(str(puerto)) else "cerrado"
        quiere_mac = "abierto" if debe == "red" else "cerrado"
        malo = []
        if lap != debe:
            malo.append(f"desde la laptop sale «{lap}» ({por}) y debe ser «{debe}»")
        if mac != quiere_mac:
            malo.append(f"desde tu Mac está {mac} y debe estar {quiere_mac}")
        out.append({"puerto": puerto, "debe": debe, "laptop": lap, "mac": mac, "ok": not malo, "por_que": "; ".join(malo)})
    return out


# ---------------------------------------------------------------- plomería (viene dada)
def leer_red(texto: str) -> dict:
    """red-windows.txt → {"admin", "version", "modo", "ip", "interfaz", "perfil", "entrada_por_omision", "reglas_filas", "reenvios"}."""
    s = secciones(texto)
    quien = dict(x.split("=", 1) for x in " ".join(s.get("quien", [])).split() if "=" in x)
    perfil = csv_filas(s.get("perfil", []))
    ajuste = csv_filas(s.get("hyperv-ajuste", []))
    reenvios = {}
    for linea in s.get("reenvios", []):
        cols = linea.split()
        if len(cols) == 4 and cols[1].isdigit() and cols[3].isdigit():
            reenvios[int(cols[1])] = f"{cols[2]}:{cols[3]}"
    return {"admin": quien.get("admin") == "True", "version": quien.get("version"), "modo": quien.get("modo"), "ip": quien.get("ip"),
            "interfaz": perfil[0]["InterfaceAlias"] if perfil else None,
            "perfil": CATEGORIA.get(perfil[0]["NetworkCategory"], perfil[0]["NetworkCategory"]) if perfil else None,
            "entrada_por_omision": ajuste[0]["DefaultInboundAction"] if ajuste else None,
            "reglas_filas": csv_filas(s.get("reglas", [])), "reenvios": reenvios}


def avisos(red: dict, rs: list[dict], c: dict) -> list[str]:
    """Lo que no tumba una puerta hoy pero la tumbaría en otra red (o ya está demasiado abierto)."""
    out = []
    if red["perfil"] != "Private":
        out.append(f"la red de Windows está en «{red['perfil']}», no en «Private»: la regla de la estación no aplica ahí (y está bien que no)")
    if red.get("entrada_por_omision") == "Allow":
        out.append("la política de entrada de Hyper-V para WSL es «Allow»: TODO lo que escuche en 0.0.0.0 dentro de WSL queda en la red")
    fuente = "hyperv" if red["modo"] == "mirrored" else "windows"
    de_red = {p for p, a in mapa_puertas(c).items() if a == "red"}
    for r in rs:
        if r["fuente"] != fuente or not (r["activa"] and r["entrada"] and r["permite"]):
            continue
        toca = sorted(de_red if r["puertos"] is None else r["puertos"] & de_red)
        if toca and r["perfiles"] != {"Private"}:
            arreglo = (f"Set-NetFirewallHyperVRule -Name {r['nombre']} -Profiles Private" if fuente == "hyperv"
                       else f"Set-NetFirewallRule -Name {r['nombre']} -Profile Private")
            out.append(f"la regla {r['nombre']} abre {toca} en {sorted(r['perfiles'])}: debe ser solo «Private» (en un café, la red es "
                       f"«Public»). Como administrador: {arreglo}")
        if r["nombre"] == c["REGLA"] and r["puertos"] is None:
            out.append(f"la regla {c['REGLA']} abre TODOS los puertos: deben ser solo los de la red de PUERTAS")
    return out


def pruebas_http(sonda: dict) -> list[dict]:
    """Las pruebas con llave de la sonda: cada una {"que", "esperado", "status", "ok"}."""
    return [{**p, "ok": p["status"] in (p["esperado"] if isinstance(p["esperado"], list) else [p["esperado"]])} for p in sonda.get("http", [])]


def markdown(t: dict) -> str:
    out = ["# Las puertas de la casa (pipeline/puertas.py)\n"]
    if t["muestra"]:
        out.append("MUESTRA del kit: lo de la laptop y lo que «vio» la Mac tienen la forma de lo real; no son de ninguna laptop.\n")
    r = t["red"]
    out += [f"Red de Windows: **{r['perfil']}** ({r['interfaz']}, {r['ip']}) · modo de WSL: **{r['modo']}** · entrada por omisión de Hyper-V: {r['entrada_por_omision']}\n",
            "| Puerto | Debe | Desde la laptop | Desde tu Mac | |", "|---|---|---|---|---|"]
    for f in t["filas"]:
        out.append(f"| {f['puerto']} | {f['debe']} | {f['laptop']} | {f['mac']} | {'✓' if f['ok'] else '✗ ' + f['por_que']} |")
    out += ["", "## Con llave y sin llave (la sonda de tu Mac)\n"]
    for p in t["http"]:
        out.append(f"- {'✓' if p['ok'] else '✗'} {p['que']}: {p['status']} (se espera {p['esperado']})")
    if t["avisos"]:
        out += ["", "## Avisos\n"] + [f"- {a}" for a in t["avisos"]]
    out += ["", f"**{'Las puertas están bien.' if t['ok'] else 'Hay puertas mal: ver la tabla.'}** Internet no se mide aquí: la página del router y el celular en datos (paso 4).", ""]
    return "\n".join(out)


def revisar(c: dict) -> dict:
    tw, tl = leer_texto(RED_WINDOWS), leer_texto(RED_WSL)
    if not tw.startswith(CAB_RED_WINDOWS) or not tl.startswith(CAB_RED_WSL):
        raise ValueError(f"entrada/red-windows.txt debe empezar con «{CAB_RED_WINDOWS}» y entrada/red-wsl.txt con «{CAB_RED_WSL}»")
    red = leer_red(tw)
    esc = escuchas(secciones(tl).get("escuchas", []))
    rs = reglas(red["reglas_filas"])
    mapa = mapa_puertas(c)
    sonda = leer_json(SONDA)
    if not sonda:
        raise ValueError("falta entrada/sonda.json: bash mac/traer.sh sonda (o python3 mundo/sonda.py --ip <la de la laptop>)")
    pred = {p: alcance(p, esc, rs, red) for p in mapa}
    filas = auditar(pred, sonda, mapa)
    http = pruebas_http(sonda)
    red_publico = {k: v for k, v in red.items() if k != "reglas_filas"}
    red_publico["reenvios"] = {str(k): v for k, v in red["reenvios"].items()}
    return {"esquema": ESQUEMA, "fecha": datetime.now().astimezone().isoformat(timespec="seconds"),
            "muestra": es_muestra(RED_WINDOWS) or es_muestra(RED_WSL) or bool(sonda.get("muestra")), "red": red_publico, "filas": filas,
            "http": http, "maestra_en_mac": bool(sonda.get("maestra_en_mac")), "avisos": avisos(red, rs, c),
            "ok": all(f["ok"] for f in filas) and all(p["ok"] for p in http) and not sonda.get("maestra_en_mac")}


def main() -> None:
    t = revisar(caso())
    escribir_json(PUERTAS, t)
    escribir_texto(PUERTAS.with_suffix(".md"), markdown(t))
    for f in t["filas"]:
        print(f"{'✓' if f['ok'] else '✗'} {f['puerto']:>5}  debe {f['debe']:<8} laptop {f['laptop']:<8} Mac {f['mac']:<8} {f['por_que']}")
    malas = [p for p in t["http"] if not p["ok"]]
    print(f"{len(t['http']) - len(malas)}/{len(t['http'])} pruebas con llave bien · {len(t['avisos'])} avisos → puertas.json, puertas.md" + (" (MUESTRA)" if t["muestra"] else ""))


if __name__ == "__main__":
    main()
