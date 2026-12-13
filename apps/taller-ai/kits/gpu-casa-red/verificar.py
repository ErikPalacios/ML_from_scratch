"""Revisa los criterios de «listo» de la estación, uno por check. Solo lee: no escribe nada fuera de taller/.

    python3 verificar.py                     # todos (≈ 2 s)
    python3 verificar.py plan puertas        # algunos

Corre en tu Mac con el Python del sistema (3.11 o más nuevo, solo la biblioteca estándar). Prueba tu código con entradas
armadas a mano y con las MUESTRAS del kit (plan, puertas, arranque, informe), revisa que los scripts de la laptop y de
Windows sigan diciendo lo que deben (scripts), y lo que dejaron tus corridas (entrada, criterio, mac y listo).
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent
sys.path.insert(0, str(RAIZ))
from mundo.comun import (APAGON, ARRANQUE, CAB_LAPTOP, CAB_MAC, CAB_RED_WINDOWS, CAB_RED_WSL, CARGA, CASA, CASA_ENV, CORRIDAS,  # noqa: E402
                         CRITERIO_MD, ESTABLE_A7, INFORME, INFORME_A6, MUESTRAS, PLAN, PREGUNTAS, PUERTAS, RED_WINDOWS, RED_WSL, SCRIPTS_PS1,
                         SCRIPTS_SH, SHA_PREGUNTAS, SONDA, caso, criterio, huella_criterio, leer_json, leer_texto, mapa_puertas, secciones,
                         sha256_de)

CASO = {"GATEWAY_PUERTO": 4000, "METRICAS_PUERTO": 9400, "MOTOR_PUERTO": 8000, "SSH_PUERTO": 2222, "MODELO_AULA": "aula",
        "MAX_TOKENS": 256, "TEMPERATURA": 0, "SEMILLA": 11, "LITELLM_IMAGEN": "ghcr.io/berriai/litellm:v1.111.0",
        "DISTRO": "Ubuntu-24.04", "REGLA": "Dojo-Casa"}
POR_QUE = {
    "GATEWAY_PUERTO": "el gateway en el 4000, el de IA Privada 4 y 7", "METRICAS_PUERTO": "las métricas de la laptop en el 9400",
    "MOTOR_PUERTO": "el motor en el 8000, el de las estaciones 5 a 7", "SSH_PUERTO": "el sshd de WSL en el 2222, el de la estación 2",
    "MODELO_AULA": "el aula pide «aula»: casa/gateway.yaml lo manda al motor", "MAX_TOKENS": "256 tokens, los de la estación 6",
    "TEMPERATURA": "temperatura 0, la de la estación 6", "SEMILLA": "la semilla de la estación 6",
    "LITELLM_IMAGEN": "LiteLLM 1.111.0 en su imagen única (desde la 1.111.0 ya no hay «litellm-database»), la versión de IA Privada",
    "DISTRO": "la distro de la estación 2", "REGLA": "el nombre de la regla del firewall de esta estación (red.ps1 la busca así)",
}


class Falla(Exception):
    pass


def exige(cond, msg) -> None:
    if not cond:
        raise Falla(msg() if callable(msg) else msg)


def modulo(nombre: str):
    import importlib

    try:
        return importlib.reload(importlib.import_module(f"pipeline.{nombre}"))
    except ModuleNotFoundError as e:
        raise Falla(f"no puedo importar pipeline/{nombre}.py: {e}")
    except SyntaxError as e:
        raise Falla(f"pipeline/{nombre}.py no es Python válido: {e}")


def sin_hacer(f, *a, **k):
    try:
        return f(*a, **k)
    except NotImplementedError as e:
        raise Falla(f"{f.__name__} todavía es el esqueleto ({e})")


def caso_sano(*llaves: str) -> dict:
    c = caso()
    for k in llaves:
        exige(c.get(k) == CASO[k], f"caso.env: {k}={c.get(k)}, y la estación usa {CASO[k]}: {POR_QUE[k]}")
    return c


def red_de(texto: str, reglas: list[str], perfil: str = "Private", modo: str = "mirrored", omision: str = "Block", reenvios: str = "") -> str:
    """Un red-windows.txt armado a mano, con la forma del de windows/red.ps1."""
    return "\n".join([f"{CAB_RED_WINDOWS} | prueba", "", "### quien", f"admin=True version=10.0.26100.0 modo={modo} ip=192.168.1.50 {texto}",
                      "### perfil", '"InterfaceAlias","NetworkCategory"', f'"Wi-Fi","{perfil}"', "### hyperv-ajuste",
                      '"DefaultInboundAction","AllowHostPolicyMerge"', f'"{omision}","True"', "### reglas",
                      '"fuente","nombre","activa","direccion","accion","protocolo","puertos","perfiles","remoto"', *reglas,
                      "### reenvios", *([reenvios] if reenvios else []), "### fin", ""])


def mismo_simulacro(tm: str, ta: str) -> None:
    """laptop.txt tiene que ser del arranque de ESTE simulacro: Windows arrancó entre «cae» y «primera-respuesta» de la Mac."""
    from datetime import datetime, timedelta

    def hora(texto: str, evento: str):
        for l in secciones(texto).get("eventos", []):
            p = l.split()
            if len(p) > 1 and p[1] == evento:
                return datetime.fromisoformat(p[0])
        return None
    d = dict(x.split("=", 1) for x in " ".join(secciones(tm).get("desfase", [])).split() if "=" in x)
    ajuste = timedelta(seconds=float(d.get("desfase_s", 0) or 0))
    cae, pri, win = hora(tm, "cae"), hora(tm, "primera-respuesta"), hora(ta, "windows-arranco")
    exige(cae and win, "entrada/apagon/: falta «cae» en mac.txt o «windows-arranco» en laptop.txt (¿el simulacro terminó?)")
    fin = (pri or cae + timedelta(hours=1)) + ajuste
    exige(cae + ajuste <= win <= fin,
          f"entrada/apagon/laptop.txt es de OTRO arranque: Windows arrancó {win:%Y-%m-%d %H:%M:%S}, y el simulacro de tu Mac va de "
          f"{cae + ajuste:%Y-%m-%d %H:%M:%S} a {fin:%H:%M:%S} (en el reloj de la laptop). Juntar dos días da una línea de tiempo que no pasó: "
          "busca el bueno en entrada/anteriores/ o tráelo otra vez (bash mac/apagon.sh traer, si la laptop no ha vuelto a arrancar)")


# ---------------------------------------------------------------- checks
def check_mundo() -> str:
    exige(sys.version_info >= (3, 11), f"Python {sys.version.split()[0]}: el kit pide 3.11 o más nuevo")
    exige(sha256_de(PREGUNTAS) == SHA_PREGUNTAS, "mundo/preguntas.json cambió: son las 48 de la estación 6; con otras, la carga no se compara")
    cuenta = {d: len([p for p in (MUESTRAS / d).glob("*") if p.is_file()]) for d in ("laptop", "mac", "apagon", "rotos")}
    exige(cuenta == {"laptop": 3, "mac": 2, "apagon": 2, "rotos": 4} and (MUESTRAS / "informe-a6.json").exists() and (MUESTRAS / "estable-a7.json").exists(),
          f"mundo/muestras/ cambió: {cuenta} (el kit trae 3 de la laptop, 2 de la Mac, 2 del apagón, 4 rotos y las decisiones de la 6 y la 7)")
    exige(CRITERIO_MD.exists(), "falta CRITERIO.md: el criterio escrito antes de medir")
    c = caso_sano(*CASO)
    mapa = mapa_puertas(c)
    exige(mapa.get(c["MOTOR_PUERTO"]) == "laptop" and mapa.get(5432) == "cerrado",
          f"caso.env: PUERTAS dice {mapa}. El motor (8000) es «laptop»: sin llave, quien lo alcance usa la GPU sin pasar por el gateway. "
          "Postgres (5432) es «cerrado»: guarda las llaves del gateway")
    return f"Python {sys.version.split()[0]} · las 48 preguntas intactas · 13 muestras · LiteLLM 1.111.0 · el motor solo en la laptop, Postgres cerrado"


def check_scripts() -> str:
    for p in SCRIPTS_SH:
        b, r = p.read_bytes(), p.relative_to(RAIZ)
        exige(b"\r" not in b, f"{r} tiene saltos de línea de Windows (CR LF): bash los lee como parte del comando. sed -i '' 's/\\r$//' {r}")
        exige(b.startswith(b"#!/usr/bin/env bash\n"), f"{r} no empieza con «#!/usr/bin/env bash»")
    for p in SCRIPTS_PS1:
        malos = sum(1 for ch in p.read_bytes() if ch > 127)
        exige(malos == 0, f"{p.relative_to(RAIZ)} tiene {malos} bytes fuera de ASCII: Windows PowerShell 5.1 lee mal los acentos de un .ps1 sin BOM")
    comp = (CASA / "compose.yaml").read_text()
    servicios = re.findall(r"^  ([a-z-]+):\n", comp, re.M)
    exige(set(servicios) == {"motor-llama", "motor-vllm", "gateway", "postgres", "metricas"},
          f"casa/compose.yaml trae los servicios {servicios}: son motor-llama, motor-vllm, gateway, postgres y metricas")
    exige(len(re.findall(r"^    restart: unless-stopped", comp, re.M)) == 5,
          "casa/compose.yaml: cada servicio lleva «restart: unless-stopped». Sin eso, después de un corte de luz Docker arranca… y deja todo abajo")
    exige(comp.count('ports: ["${MOTOR_PUBLICA}:8000"]') == 2 and "${GATEWAY_PUBLICA}:4000" in comp and "${METRICAS_PUBLICA}:9400" in comp,
          "casa/compose.yaml publica los puertos con *_PUBLICA de casa/casa.env (lo que decidió plan.py), no con una dirección escrita a mano")
    pg = comp[comp.index("  postgres:"):comp.index("  metricas:")]
    exige(not re.search(r"^ +ports:", pg, re.M), "casa/compose.yaml publica el Postgres del gateway: ahí viven las llaves. Sin «ports», solo lo ven los otros contenedores")
    gw = (CASA / "gateway.yaml").read_text()
    exige("master_key: os.environ/LITELLM_MASTER_KEY" in gw and "require_auth_for_metrics_endpoint: true" in gw and "sk-" not in gw,
          "casa/gateway.yaml: la maestra sale de una variable (os.environ/), nunca escrita en el archivo, y /metrics pide llave")
    red = SCRIPTS_PS1[0].read_text()
    exige("-Profiles Private" in red and "-Profile Private" in red and "-Profiles Any" not in red and "-RemoteAddress LocalSubnet" in red
          and "-RemoteAddresses $Subred" in red,
          "windows/red.ps1: la regla abre SOLO en el perfil Private (Hyper-V: -Profiles Private; Windows: -Profile Private) y solo desde tu red. "
          "Con Any, la laptop abre sus puertas también en el Wi-Fi de un café")
    arr = SCRIPTS_PS1[1].read_text()
    exige("-AtLogOn" in arr and "-AtStartup" not in arr and "RunLevel Highest" in arr,
          "windows/arranque.ps1: la tarea va «al iniciar sesión» (-AtLogOn). «Al arrancar» corre en la sesión 0, y desde ahí WSL no arranca "
          "(«Launching WSL from session zero does not currently work», notas de WSL)")
    tr = (RAIZ / "mac" / "traer.sh").read_text()
    copia = re.findall(r"for f in ([^;]+); do", tr)
    exige(copia[:1] == ["aula.llave prometheus.llave metricas.token"] and not re.search(r"scp[^\n#]*(maestra|gateway\.env)", tr),
          "mac/traer.sh llaves copia algo más que aula.llave, prometheus.llave y metricas.token. La maestra NUNCA sale de la laptop: con ella se crean llaves")
    al = (RAIZ / "laptop" / "al-arrancar.sh").read_text()
    exige(al.rstrip().endswith("exec sleep infinity"),
          "laptop/al-arrancar.sh ya no se queda vivo (exec sleep infinity). Los servicios de systemd NO mantienen viva a WSL: sin un proceso, WSL apaga Ubuntu")
    me = (RAIZ / "laptop" / "metricas.py").read_text()
    exige("hmac.compare_digest" in me and "except ValueError:" in me,
          "laptop/metricas.py: el token se compara con hmac.compare_digest, y un campo [N/A] de nvidia-smi se salta (dentro de WSL, la utilización no está soportada)")
    return "7 .sh con saltos de Linux y 3 .ps1 en ASCII · compose: 5 servicios que vuelven solos, Postgres sin publicar · regla solo Private · tarea al iniciar sesión · la maestra no viaja"


def check_entrada() -> str:
    a6, a7 = leer_json(INFORME_A6), leer_json(ESTABLE_A7)
    exige(a6 and (a6.get("decision") or {}).get("config"), "falta entrada/informe-a6.json con su decisión: el informe.json de la estación 6 (el kit trae la MUESTRA)")
    exige(a7 and "decision" in a7, "falta entrada/estable-a7.json: el estable.json de la estación 7 (el kit trae la MUESTRA)")
    tw, tl = leer_texto(RED_WINDOWS), leer_texto(RED_WSL)
    exige(tw.startswith(CAB_RED_WINDOWS) and "\n### fin" in tw, f"entrada/red-windows.txt no es la salida completa de windows/red.ps1 (empieza con «{CAB_RED_WINDOWS}», cierra con «### fin»)")
    exige(tl.startswith(CAB_RED_WSL) and "\n### fin" in tl and secciones(tl).get("escuchas"), f"entrada/red-wsl.txt no es la salida de laptop/casa.sh estado (con sus escuchas)")
    s = leer_json(SONDA)
    exige(s and "tcp" in s and "http" in s, "falta entrada/sonda.json: bash mac/traer.sh sonda")
    cg = leer_json(CARGA)
    exige(cg and cg.get("preguntas_sha256") == SHA_PREGUNTAS and {t["nombre"] for t in cg["tandas"]} == {"directo", "red", "fila"},
          "entrada/carga.json falta, se midió con otras preguntas o no trae las tres tandas (directo, red, fila): bash mac/carga.sh")
    tm, ta = leer_texto(APAGON / "mac.txt"), leer_texto(APAGON / "laptop.txt")
    exige(tm.startswith(CAB_MAC) and ta.startswith(CAB_LAPTOP), f"entrada/apagon/mac.txt empieza con «{CAB_MAC}» y laptop.txt con «{CAB_LAPTOP}»: bash mac/apagon.sh")
    mismo_simulacro(tm, ta)
    muestras = sum(["MUESTRA" in tw.splitlines()[0], "MUESTRA" in tl.splitlines()[0], bool(s.get("muestra")), bool(cg.get("muestra")),
                    "MUESTRA" in tm.splitlines()[0], "MUESTRA" in ta.splitlines()[0]])
    de = f"{muestras} de 6 son MUESTRAS" if muestras else "todo tuyo"
    return f"las decisiones de la 6 ({a6['decision']['config']}) y la 7 ({(a7['decision'] or {}).get('config')}) · red de Windows y de WSL · sonda · carga · apagón ({de})"


def check_plan() -> str:
    pl = modulo("plan")
    c = caso()
    a6 = {"decision": {"config": "llama-8", "motor": "llama", "atiende": 8}}
    p = sin_hacer(pl.motor, a6, {"decision": {"corrida": "ventilada", "config": "llama-8"}}, c)
    exige(p["config"] == "llama-8" and p["a_la_vez"] == 8 and p["motor"] == "llama", f"motor(6: llama-8, 7: llama-8) = {p}")
    p = pl.motor(a6, {"decision": {"corrida": "ajustada", "config": "llama-4"}}, c)
    exige(p["config"] == "llama-4" and p["a_la_vez"] == 4, f"motor(): si la 7 dijo «ajustada» (llama-4), van 4 lugares: {p}")
    p = pl.motor(a6, {"decision": {"corrida": None, "config": None}}, c)
    exige(p["config"] == f"llama-{c['AJUSTADA_A_LA_VEZ']}" and "no está medido" in p["por_que"],
          f"motor(): sin configuración estable de la 7, el motor de la 6 con AJUSTADA_A_LA_VEZ lugares, y «por_que» dice que no está medido: {p}")
    for malo, que in [({"decision": {"corrida": "base", "config": "vllm-4"}}, "otro motor"), (None, "sin decisión de la 6")]:
        try:
            pl.motor(a6 if malo else {"decision": None}, malo or {"decision": {"config": "llama-8"}}, c)
            exige(False, f"motor() con {que} no se quejó: se mediría una cosa y se serviría otra")
        except ValueError:
            pass
    pub = sin_hacer(pl.publicar, mapa_puertas(c), c)
    exige(pub == {"gateway": "0.0.0.0:4000", "metricas": "0.0.0.0:9400", "motor": "127.0.0.1:8000", "postgres": None},
          lambda: f"publicar(PUERTAS) = {pub}. «red» → 0.0.0.0, «laptop» → 127.0.0.1, «cerrado» → None")
    otro = dict(mapa_puertas(c))
    otro[8000] = "red"
    exige(pl.publicar(otro, c)["motor"] == "0.0.0.0:8000", "publicar(): si el mapa dijera 8000 «red», el motor se publicaría en 0.0.0.0 (el mapa manda)")
    del otro[9400]
    try:
        pl.publicar(otro, c)
        exige(False, "publicar() con un servicio sin línea en PUERTAS no se quejó: nada se publica «por si acaso»")
    except ValueError:
        pass
    texto = sin_hacer(pl.env, {"config": "llama-8", "motor": "llama", "a_la_vez": 8}, pub, c)
    v = dict(x.split("=", 1) for x in texto.splitlines() if x and not x.startswith("#"))
    exige(list(v) == pl.ENV_COMPOSE and v["COMPOSE_PROFILES"] == "llama" and v["LUGARES"] == "8" and v["CTX_TOTAL"] == "16384"
          and v["MOTOR_PUBLICA"] == "127.0.0.1:8000" and v["LITELLM_IMAGEN"] == c["LITELLM_IMAGEN"] and texto.startswith("#"),
          lambda: f"env(): {v}. Las de ENV_COMPOSE en su orden; perfil = motor; CTX_TOTAL = LUGARES × ctx_slot(LUGARES) (llama-8: 16384); un comentario arriba")
    v2 = dict(x.split("=", 1) for x in pl.env({"config": "llama-2", "motor": "llama", "a_la_vez": 2}, pub, c).splitlines() if x and not x.startswith("#"))
    exige(v2["CTX_TOTAL"] == "8192", lambda: f"env() con llama-2: CTX_TOTAL={v2['CTX_TOTAL']}. La estación 6 midió llama-2 con 2 lugares de 4,096 (-c 8192): usa ctx_slot() de mundo/comun.py, no un contexto fijo")
    exige(not any(" " in x or '"' in x for x in v.values()), "env(): sin espacios ni comillas (compose los tomaría como parte del valor)")
    return "motor (6 y 7 de acuerdo, ajustada, ninguna estable, otro motor) · publicar con el mapa · casa.env con 19 variables y su perfil"


def check_puertas() -> str:
    pu = modulo("puertas")
    esc = sin_hacer(pu.escuchas, ["LISTEN 0 4096 0.0.0.0:4000 0.0.0.0:*", "LISTEN 0 4096 127.0.0.1:8000 0.0.0.0:*", "LISTEN 0 4096 [::]:9400 [::]:*",
                                  "LISTEN 0 128 *:2222 *:*", "LISTEN 0 4096 127.0.0.53%lo:53 0.0.0.0:*", "ESTAB 0 0 10.0.0.2:22 10.0.0.1:5000"])
    exige(esc == [{"ip": "0.0.0.0", "puerto": 4000}, {"ip": "127.0.0.1", "puerto": 8000}, {"ip": "::", "puerto": 9400}, {"ip": "0.0.0.0", "puerto": 2222},
                  {"ip": "127.0.0.53", "puerto": 53}],
          lambda: f"escuchas() = {esc}. La cuarta columna; sin corchetes ni «%lo»; «*» es 0.0.0.0; puerto int; lo que no es LISTEN, fuera")
    filas = [{"fuente": "hyperv", "nombre": "Dojo-Casa", "activa": "True", "direccion": "Inbound", "accion": "Allow", "protocolo": "TCP",
              "puertos": "4000;9400", "perfiles": "Private", "remoto": "192.168.1.0/24"},
             {"fuente": "windows", "nombre": "X", "activa": "False", "direccion": "Outbound", "accion": "Block", "protocolo": "UDP",
              "puertos": "Any", "perfiles": "Any", "remoto": "Any"}]
    rs = sin_hacer(pu.reglas, filas)
    exige(rs[0]["activa"] and rs[0]["entrada"] and rs[0]["permite"] and rs[0]["tcp"] and rs[0]["puertos"] == {4000, 9400} and rs[0]["perfiles"] == {"Private"}
          and not rs[1]["activa"] and not rs[1]["entrada"] and not rs[1]["tcp"] and rs[1]["puertos"] is None and rs[1]["perfiles"] == {"Domain", "Private", "Public"},
          lambda: f"reglas() = {rs}. «Any» en puertos → None (todos); en perfiles → los tres; los demás, bool")
    red = {"modo": "mirrored", "perfil": "Private", "entrada_por_omision": "Block", "reenvios": {}}
    casos = [(4000, esc, rs, red, "red", "escucha en 0.0.0.0 y la regla deja pasar en Private"),
             (8000, esc, rs, red, "laptop", "solo en 127.0.0.1"),
             (5432, esc, rs, red, "cerrado", "nadie escucha"),
             (2222, esc, rs, red, "cerrado", "escucha, pero la regla no incluye el 2222"),
             (4000, esc, rs, {**red, "perfil": "Public"}, "cerrado", "la red es Public: la regla Private no aplica"),
             (2222, esc, rs, {**red, "entrada_por_omision": "Allow"}, "red", "Hyper-V deja pasar todo (Allow)"),
             (4000, esc, [{**rs[0], "fuente": "windows"}], {**red, "modo": "nat"}, "cerrado", "NAT sin reenvío"),
             (4000, esc, [{**rs[0], "fuente": "windows"}], {**red, "modo": "nat", "reenvios": {4000: "172.24.1.2:4000"}}, "red", "NAT con reenvío y regla de Windows"),
             (4000, esc, rs, {**red, "modo": "nat", "reenvios": {4000: "172.24.1.2:4000"}}, "cerrado", "NAT: la regla de Hyper-V no cuenta")]
    for puerto, e, r, rd, debe, que in casos:
        a, por = sin_hacer(pu.alcance, puerto, e, r, rd)
        exige(a == debe and isinstance(por, str) and por, lambda a=a, debe=debe, que=que, puerto=puerto: f"alcance({puerto}) con {que}: salió «{a}», debe ser «{debe}»")
    pred = {4000: ("red", "x"), 8000: ("laptop", "x"), 9400: ("cerrado", "firewall")}
    mapa = {4000: "red", 8000: "laptop", 9400: "red"}
    au = sin_hacer(pu.auditar, pred, {"tcp": {"4000": True, "8000": True, "9400": False}}, mapa)
    exige([f["puerto"] for f in au] == [4000, 8000, 9400] and au[0]["ok"] and not au[1]["ok"] and "Mac" in au[1]["por_que"] and not au[2]["ok"]
          and "laptop" in au[2]["por_que"] and au[1]["mac"] == "abierto",
          lambda: f"auditar() = {au}. 4000 bien; 8000 la laptop dice «laptop» pero tu Mac lo abrió (¿otro programa? ¿la regla?): mal; 9400 la laptop dice cerrado")
    c = caso()
    mr = pu.leer_red(leer_texto(MUESTRAS / "laptop" / "red-windows.txt"))
    mrs = pu.reglas(mr["reglas_filas"])
    me = pu.escuchas(secciones(leer_texto(MUESTRAS / "laptop" / "red-wsl.txt"))["escuchas"])
    filas = pu.auditar({p: pu.alcance(p, me, mrs, mr) for p in mapa_puertas(c)}, leer_json(MUESTRAS / "mac" / "sonda.json"), mapa_puertas(c))
    av = pu.avisos(mr, mrs, c)
    exige(all(f["ok"] for f in filas) and len(av) == 1 and "WSL-SSH" in av[0],
          lambda: f"con las MUESTRAS: {[(f['puerto'], f['ok'], f['por_que']) for f in filas]}, avisos {av}. Todas las puertas bien y un aviso: "
                  "la regla de SSH de la estación 2 abre en todos los perfiles")
    a = pu.leer_red(leer_texto(MUESTRAS / "rotos" / "red-windows-any.txt"))
    av = pu.avisos(a, pu.reglas(a["reglas_filas"]), c)
    exige(any("Dojo-Casa" in x and "Public" in x for x in av), f"la regla Dojo-Casa en Any (mundo/muestras/rotos/red-windows-any.txt) tiene que dar aviso: {av}")
    n = pu.leer_red(leer_texto(MUESTRAS / "laptop" / "red-windows-nat.txt"))
    exige(n["modo"] == "nat" and set(n["reenvios"]) == {2222, 4000, 9400}, f"la muestra NAT (Windows 10): {n['modo']}, reenvíos {n['reenvios']}")
    exige(pu.alcance(4000, esc, pu.reglas(n["reglas_filas"]), n)[0] == "red", "con la muestra NAT, el 4000 llega a la red (reenvío + regla de Windows)")
    return "escuchas (*, [::], %lo) · reglas · alcance en 9 casos (mirrored, NAT, Public, Allow) · auditar con dos vistas · las MUESTRAS: todo bien y el aviso de SSH"


def check_informe() -> str:
    inf = modulo("informe")
    c = caso()
    crit, h = criterio(c), huella_criterio(c)

    def m(ok=True, st=200, ttft=200.0, tok=200):
        return {"id": "q", "ok": ok, "status": st, "error": "" if ok else "x", "tokens_prompt": 40, "tokens_salida": tok if ok else 0,
                "ttft_ms": ttft if ok else None, "e2e_ms": 9000.0, "inicio_s": 0.0, "fin_s": 9.0}
    r = sin_hacer(inf.resumir, {"nombre": "red", "url": "u", "personas": 2, "medidas": [m(ttft=100), m(ttft=300), m(ok=False, st=429), m(ok=False, st=0)]})
    exige(r["peticiones"] == 4 and r["errores"] == 2 and r["ttft_p50_ms"] == 200 and r["ttft_p95_ms"] == 290 and r["tokens"] == 400
          and r["status"] == {"200": 2, "429": 1, "0": 1},
          lambda: f"resumir() = {r}. Percentiles solo de las buenas (100 y 300: p50 200, p95 290); status como texto, 0 incluido")

    def res(d95, r95, rerr=0, ferr=0, fst=None):
        base = {"personas": 8, "peticiones": 24, "ttft_p50_ms": 1, "e2e_p95_ms": 1, "tokens": 1}
        return {"directo": {**base, "nombre": "directo", "errores": 0, "ttft_p95_ms": d95, "status": {"200": 24}},
                "red": {**base, "nombre": "red", "errores": rerr, "ttft_p95_ms": r95, "status": {"200": 24 - rerr, **({"500": rerr} if rerr else {})}},
                "fila": {**base, "nombre": "fila", "personas": 16, "errores": ferr, "ttft_p95_ms": 9000, "status": fst or {"200": 48}}}
    k = {"criterio_sha256": h}
    cmp = sin_hacer(inf.comparar, res(200, 240), crit, h, k)
    exige(cmp == {"sobrecosto_ms": 40, "no_cumple": []}, f"comparar(200 → 240) = {cmp}: suma 40 ms y cumple")
    exige(len(inf.comparar(res(200, 600), crit, h, k)["no_cumple"]) == 1, "comparar(200 → 600): suma 400 ms (> 300): una razón")
    exige(len(inf.comparar(res(2900, 3100, rerr=1), crit, h, k)["no_cumple"]) == 2, "comparar(): por la red 3,100 ms (> 3,000) y 1 error: dos razones (el sobrecosto, 200, pasa)")
    fila = inf.comparar(res(200, 240, ferr=8, fst={"200": 40, "429": 8}), crit, h, k)["no_cumple"]
    exige(len(fila) == 1 and "429" in fila[0], f"comparar(): la fila con 8 rechazos 429 → una razón que diga 429 (el gateway rechazó en vez de dejar esperar): {fila}")
    exige(len(inf.comparar(res(200, 240), crit, h, {"criterio_sha256": "otra"})["no_cumple"]) == 1, "comparar(): medido con otro criterio → no cuenta")
    sin_red = {x: y for x, y in res(200, 240).items() if x != "red"}
    exige(inf.comparar(sin_red, crit, h, k)["sobrecosto_ms"] is None and any("red" in x for x in inf.comparar(sin_red, crit, h, k)["no_cumple"]),
          "comparar() sin la tanda «red»: sobrecosto None y una razón que diga que falta")
    rot = leer_json(MUESTRAS / "rotos" / "carga-429.json")
    cr = inf.comparar({t["nombre"]: inf.resumir(t) for t in rot["tandas"]}, crit, h, rot)
    exige(any("429" in x for x in cr["no_cumple"]), f"mundo/muestras/rotos/carga-429.json (un tope por llave muy bajo) tiene que salir con 429: {cr}")
    pu = {"filas": [{"puerto": 8000, "ok": False, "por_que": "desde tu Mac está abierto"}], "http": [{"que": "sin llave", "ok": False, "status": 200, "esperado": 401}],
          "maestra_en_mac": True}
    v = sin_hacer(inf.veredicto, pu, {"no_cumple": []}, None)
    exige(not v["lista"] and [p["parte"] for p in v["partes"]] == ["puertas", "carga", "arranque"] and len(v["partes"][0]["razones"]) == 3
          and v["partes"][1]["ok"] and "arranque.py" in v["partes"][2]["razones"][0],
          lambda: f"veredicto() = {v}. Puertas con 3 razones (la fila, la prueba con llave y la maestra), carga bien, arranque falta (qué correr)")
    ok = inf.veredicto({"filas": [], "http": [], "maestra_en_mac": False}, {"no_cumple": []}, {"no_cumple": []})
    exige(ok["lista"], "veredicto(): con las tres partes bien, lista")
    return "resumir (percentiles de las buenas, status) · comparar en 7 casos (sobrecosto, raya, 429 en la fila, otra huella) · veredicto de tres partes"


def check_arranque() -> str:
    ar = modulo("arranque")
    ev = sin_hacer(ar.eventos, "# x\n### eventos\n2026-12-14T20:00:00-06:00 cae tcp4000=sin-respuesta\n2026-12-14T20:01:00-06:00 vuelve-luz\n### fin\n")
    exige(len(ev) == 2 and ev[0]["evento"] == "cae" and ev[0]["detalle"] == "tcp4000=sin-respuesta" and ev[1]["detalle"] == "" and ev[0]["t"].tzinfo,
          lambda: f"eventos() = {ev}")
    try:
        ar.eventos("### eventos\nayer cae\n")
        exige(False, "eventos() con una hora que no se lee («ayer») no se quejó")
    except ValueError:
        pass
    from datetime import datetime, timedelta

    def e(seg, nombre, det=""):
        return {"t": datetime.fromisoformat("2026-12-14T20:00:00-06:00") + timedelta(seconds=seg), "evento": nombre, "detalle": det}
    mac = [e(0, "cae"), e(60, "vuelve-luz"), e(80, "prende", "boton"), e(230, "primera-respuesta"), e(240, "a-mano", "no")]
    lap = [e(95, "windows-arranco"), e(130, "tarea", "quien=tarea"), e(140, "docker"), e(190, "motor-listo"), e(225, "gateway-listo")]
    l = sin_hacer(ar.linea, mac, lap, 2.0)
    exige(l["total_s"] == 150 and l["sin_luz_s"] == 60 and l["nivel"] == "con-boton" and l["falta"] == []
          and [x["s"] for x in l["tramos"]] == [13.0, 35.0, 10.0, 50.0, 35.0, 7.0] and abs(sum(x["s"] for x in l["tramos"]) - l["total_s"]) < 0.5,
          lambda: f"linea() = {l}. La laptop va 2 s adelantada: prende (Mac 80 → 82 en su reloj) → windows-arranco 95 = 13 s; … gateway-listo 225 → "
                  "primera-respuesta (Mac 230 → 232) = 7 s. total_s de la Mac sola: 230 − 80 = 150")
    exige(ar.linea([*mac[:2], e(80, "prende", "sola"), *mac[3:]], lap, 2.0)["nivel"] == "sola", "linea(): «prende sola» → nivel sola")
    exige(ar.linea(mac, [*lap[:1], e(130, "tarea", "quien=a-mano"), *lap[2:]], 2.0)["nivel"] == "a-mano", "linea(): la tarea la corrió una persona → a-mano")
    exige(ar.linea([*mac[:4], e(240, "a-mano", "si")], lap, 2.0)["nivel"] == "a-mano", "linea(): en la Mac «a-mano si» → a-mano")
    sin = ar.linea(mac[1:4], lap[:3], 2.0)
    exige(sin["falta"] == ["motor-listo", "gateway-listo", "cae"], f"linea(): falta {sin['falta']}: los de la cadena que no aparecen, en su orden, y «cae»")
    c = caso()
    crit, h = criterio(c), huella_criterio(c)
    bien = {**l, "prometheus": {"vio_caida": True}, "criterio_sha256": h}
    exige(sin_hacer(ar.cumple, bien, crit, h) == [], f"cumple(150 s, con-boton, Prometheus vio, misma huella) = {ar.cumple(bien, crit, h)}")
    malo = {**bien, "total_s": crit["ARRANQUE_MAX_MIN"] * 60 + 100, "nivel": "a-mano", "falta": ["cae"], "prometheus": {"vio_caida": False}, "criterio_sha256": "otra"}
    exige(len(ar.cumple(malo, crit, h)) == 5, f"cumple(): {malo['total_s']} s (más que ARRANQUE_MAX_MIN), a-mano, sin «cae», Prometheus ciego y otra huella → 5 razones: {ar.cumple(malo, crit, h)}")
    exige(len(ar.cumple({**bien, "total_s": None}, crit, h)) == 1, "cumple(): sin total (nunca contestó) → una razón")
    tm = leer_texto(MUESTRAS / "apagon" / "mac.txt")
    lm = ar.linea(ar.eventos(tm), ar.eventos(leer_texto(MUESTRAS / "apagon" / "laptop.txt")), ar.desfase(tm))
    exige(lm["nivel"] == "con-boton" and lm["total_s"] == 141.0 and lm["falta"] == [],
          lambda: f"con las MUESTRAS: {lm['total_s']} s, {lm['nivel']}, falta {lm['falta']} (se espera 141 s, con-boton, nada falta)")
    tl = leer_texto(MUESTRAS / "rotos" / "apagon-a-mano-laptop.txt")
    lm = ar.linea(ar.eventos(tm), ar.eventos(tl), 1.84)
    exige(lm["nivel"] == "a-mano", f"mundo/muestras/rotos/apagon-a-mano-laptop.txt (alguien abrió Ubuntu) → a-mano, salió {lm['nivel']}")
    return "eventos con zona · la línea con dos relojes (desfase de 2 s) · nivel sola/con-boton/a-mano · cumple con 5 razones · la MUESTRA: 141 s con el botón"


def check_criterio() -> str:
    c = caso()
    md = CRITERIO_MD.read_text()
    exige(f"`TTFT_P95_MS={c['TTFT_P95_MS']}`" in md and f"`SOBRECOSTO_MS={c['SOBRECOSTO_MS']}`" in md and f"`ARRANQUE_MAX_MIN={c['ARRANQUE_MAX_MIN']}`" in md
          and f"`ARRANQUE_MINIMO={c['ARRANQUE_MINIMO']}`" in md and f"`ERRORES_MAX={c['ERRORES_MAX']}`" in md,
          lambda: f"caso.env dice {criterio(c)} y CRITERIO.md dice otras cifras: el criterio cambió después de escribirse. Después de una tarde con el "
                  "firewall o de esperar 8 minutos a que vuelva la laptop, mover la raya es lo más tentador y lo que más engaña: regrésalo a lo que dice "
                  "CRITERIO.md, o cambia los dos ANTES de medir y vuelve a medir todo")
    exige(c["ARRANQUE_MINIMO"] in ("sola", "con-boton", "a-mano"), f"ARRANQUE_MINIMO={c['ARRANQUE_MINIMO']}: es sola, con-boton o a-mano")
    h = huella_criterio(c)
    cg = leer_json(CARGA) or {}
    exige(cg.get("criterio_sha256") == h, "entrada/carga.json se midió con otro criterio (PUERTAS o las rayas cambiaron DESPUÉS de medir): esa carga no cuenta")
    tm = leer_texto(APAGON / "mac.txt")
    exige(f"criterio_sha256={h}" in tm, "entrada/apagon/mac.txt se midió con otro criterio: ese simulacro no cuenta")
    return f"CRITERIO.md y caso.env dicen lo mismo (TTFT p95 ≤ {c['TTFT_P95_MS']} ms, suma ≤ {c['SOBRECOSTO_MS']} ms, vuelve en ≤ {c['ARRANQUE_MAX_MIN']} min, " \
           f"{c['ARRANQUE_MINIMO']}) · la carga y el apagón se midieron con él"


def check_mac() -> str:
    base = CORRIDAS / "mac-ensayo"
    exige((base / "captura.txt").exists(), "falta corridas/mac-ensayo/: bash mac/ensayo.sh (≈ 6 min; antes Docker Desktop, brew install llama.cpp y el GGUF en modelos/)")
    cap = leer_texto(base / "captura.txt")
    exige("\n### fin" in cap, "corridas/mac-ensayo/captura.txt no tiene «### fin»: el ensayo no terminó (léelo: arriba dice dónde se quedó)")
    s = leer_json(base / "sonda.json") or {}
    exige(s.get("tcp", {}).get("4000") and s.get("tcp", {}).get("9400") and not s.get("tcp", {}).get("8000") and not s.get("tcp", {}).get("5432"),
          f"en el ensayo, tu Mac vio {s.get('tcp')}: lo publicado en 0.0.0.0 (4000, 9400) se alcanza por la IP de la red; lo de 127.0.0.1 y lo no publicado, no")
    malas = [p["que"] for p in s.get("http", []) if p["status"] not in (p["esperado"] if isinstance(p["esperado"], list) else [p["esperado"]])]
    exige(s.get("http") and not malas, f"en el ensayo, estas pruebas con llave no dieron lo esperado: {malas}")
    exige("8601 cerrado-en-la-red" in cap, "en el ensayo, el llama-server de tu Mac (solo en 127.0.0.1:8601) se alcanzó por la IP de la red: no debería")
    cg = leer_json(base / "carga.json") or {}
    t = {x["nombre"]: x for x in cg.get("tandas", [])}
    exige(set(t) == {"directo", "red", "fila"} and all(m["ok"] for x in t.values() for m in x["medidas"]),
          f"el ensayo de carga no trae las tres tandas sin errores: {[(n, sum(not m['ok'] for m in x['medidas'])) for n, x in t.items()]}")
    exige("motor-con-otro-nombre status=" in cap and "gateway-responde model=" in cap, "la captura del ensayo no trae la prueba del nombre del modelo (paso 7b)")
    am = leer_texto(base / "apagon-mac.txt")
    exige(" cae " in am and " primera-respuesta " in am and "vio_caida=si" in am,
          "el simulacro del ensayo no vio caer y volver al gateway, o Prometheus no vio la caída (vio_caida=si): lee corridas/mac-ensayo/apagon-mac.txt")
    from mundo.comun import percentil

    d = percentil([m["ttft_ms"] for m in t["directo"]["medidas"]], 95)
    r = percentil([m["ttft_ms"] for m in t["red"]["medidas"]], 95)
    return f"tu Mac: 0.0.0.0 se ve y 127.0.0.1 no · {len(s['http'])} pruebas con llave bien · 3 tandas sin errores (TTFT p95 directo {d} ms, por el gateway {r} ms) · Prometheus vio la caída"


def check_listo() -> str:
    pl, pu, ar, inf = modulo("plan"), modulo("puertas"), modulo("arranque"), modulo("informe")
    c = caso()
    p = leer_json(PLAN)
    exige(p and CASA_ENV.exists(), "falta plan.json o casa/casa.env: python3 pipeline/plan.py")
    hoy = pl.motor(leer_json(INFORME_A6), leer_json(ESTABLE_A7), c)
    exige(p["plan"] == hoy and CASA_ENV.read_text() == pl.env(hoy, pl.publicar(mapa_puertas(c), c), c),
          "plan.json o casa/casa.env no son lo que da plan.py hoy (¿cambiaste caso.env o las entradas?): python3 pipeline/plan.py, y llévalo a la laptop (mac/traer.sh kit)")
    q = leer_json(PUERTAS)
    exige(q, "falta puertas.json: python3 pipeline/puertas.py")
    exige(q["filas"] == pu.revisar(c)["filas"], "puertas.json no es de lo que hay hoy en entrada/: python3 pipeline/puertas.py")
    a = leer_json(ARRANQUE)
    exige(a, "falta arranque.json: python3 pipeline/arranque.py")
    exige(a["no_cumple"] == ar.revisar(c)["no_cumple"], "arranque.json no es del simulacro que hay hoy en entrada/apagon/: python3 pipeline/arranque.py")
    i = leer_json(INFORME)
    exige(i, "falta informe.json: python3 pipeline/informe.py")
    cg = leer_json(CARGA)
    cmp = inf.comparar({t["nombre"]: inf.resumir(t) for t in cg["tandas"]}, criterio(c), huella_criterio(c), cg)
    exige(i["veredicto"] == inf.veredicto(q, cmp, a), "el veredicto de informe.json no es el que da veredicto() hoy: python3 pipeline/informe.py")
    v = i["veredicto"]
    de = "con MUESTRAS" if i["muestra"] else "tu laptop"
    if not v["lista"]:
        malas = [x["parte"] for x in v["partes"] if not x["ok"]]
        return f"{de}: TODAVÍA NO está lista ({', '.join(malas)}); informe.md dice por qué"
    return f"{de}: la casa está LISTA · {i['config']} para {i['a_la_vez']} a la vez · la red suma {i['sobrecosto_ms']} ms · vuelve sola (con el botón) después de un corte"


CHECKS = {"mundo": check_mundo, "scripts": check_scripts, "entrada": check_entrada, "plan": check_plan, "puertas": check_puertas,
          "informe": check_informe, "arranque": check_arranque, "criterio": check_criterio, "mac": check_mac, "listo": check_listo}


def correr(ids: list[str], silencio: bool = False) -> dict[str, tuple[bool, str]]:
    out = {}
    for i in ids:
        try:
            ok, msg = True, CHECKS[i]()
        except Falla as e:
            ok, msg = False, str(e)
        except Exception as e:  # noqa: BLE001 — un error inesperado también es un check que no pasa
            ok, msg = False, f"{type(e).__name__}: {e}"
        out[i] = (ok, msg)
        if not silencio:
            print(f"{'✓' if ok else '✗'} {i:<10} {msg}", flush=True)
    return out


if __name__ == "__main__":
    pedidos = sys.argv[1:] or list(CHECKS)
    desconocidos = [p for p in pedidos if p not in CHECKS]
    if desconocidos:
        sys.exit(f"checks desconocidos: {desconocidos}. Hay: {', '.join(CHECKS)}")
    r = correr(pedidos)
    from taller.registro import anotar_verificacion  # la corrida queda en taller/progreso.json, para tu tablero

    anotar_verificacion({k: ok for k, (ok, _) in r.items()})
    malos = [k for k, (ok, _) in r.items() if not ok]
    print(f"\n{len(r) - len(malos)}/{len(r)} en verde" + (f" · falta: {', '.join(malos)}" if malos else ""))
    sys.exit(1 if malos else 0)
