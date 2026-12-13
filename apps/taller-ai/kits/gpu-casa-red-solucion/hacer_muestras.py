"""Escribe las MUESTRAS de la estación 8 (kits/gpu-casa-red/mundo/muestras/ y entrada/). NO son de ninguna laptop: tienen la forma
exacta de lo que dejan windows/red.ps1, laptop/casa.sh estado, laptop/al-arrancar.sh, mundo/sonda.py, mundo/aula.py y
mundo/simulacro.py (la de la Mac salió del ensayo de verdad en tu Mac: corridas/mac-ensayo/), y sus números son inventados a
propósito:

- la decisión de la estación 6 (informe-a6.json) es la MUESTRA de la 6, y la de la 7 (estable-a7.json) es lo que da la
  solución de la 7 con sus MUESTRAS (fijos/estable-a7.json): llama-8 «ventilada»;
- la laptop, en mirrored (Windows 11) en 192.168.1.50 de la red 192.168.1.0/24, con la regla de la estación bien puesta y la
  de SSH de la estación 2 abierta en todos los perfiles (así la dejó preparar-windows.ps1: el aviso es de verdad); y otra en
  NAT (Windows 10) para el camino de reenvío;
- la carga: un modelo de fila sencillo. 8 lugares; cada respuesta, el TTFT (≈ 175 ms directo, como en la muestra de la 6, más
  ≈ 35 ms de la red y el gateway) más 42.7 ms por token (187.5 tokens/s ÷ 8); la que no cabe espera a que se libere un lugar;
- el apagón: la línea de tiempo de una laptop de 2020 que prende con el botón (≈ 2.4 min de punta a punta), con el reloj de la
  laptop 1.84 s adelantado.

    python3 hacer_muestras.py
"""
import heapq
import json
import random
import shutil
import sys
from pathlib import Path

SOL = Path(__file__).resolve().parent
KIT = SOL.parent / "gpu-casa-red"
A7 = SOL.parent / "gpu-casa-calor"
sys.path.insert(0, str(KIT))
from mundo.comun import CAB_LAPTOP, CAB_MAC, CAB_RED_WINDOWS, CAB_RED_WSL, PREGUNTAS, caso, huella_criterio, sha256_de  # noqa: E402

MUESTRA = "MUESTRA del kit: no es de ninguna laptop"
M = KIT / "mundo" / "muestras"
IP = "192.168.1.50"
C = caso()


def escribir(p: Path, texto: str) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(texto)


def red_windows(modo: str, perfil: str = "Private", dojo_perfiles: str = "Private") -> str:
    if modo == "mirrored":
        quien = f"admin=True version=10.0.26100.0 modo=mirrored ip={IP} subred=192.168.1.0/24 accion=leer"
        ajuste = ['"DefaultInboundAction","AllowHostPolicyMerge"', '"Block","True"']
        reglas = ['"hyperv","WSL-SSH","True","Inbound","Allow","TCP","2222","Any","Any"',
                  f'"hyperv","Dojo-Casa","True","Inbound","Allow","TCP","4000;9400","{dojo_perfiles}","192.168.1.0/24"']
        reenvios = []
        wsl = ["[general]", "instanceIdleTimeout=-1", "[wsl2]", "networkingMode=mirrored", "vmIdleTimeout=-1"]
    else:
        quien = f"admin=True version=10.0.19045.0 modo=nat ip={IP} subred=192.168.1.0/24 accion=leer"
        ajuste = ['"DefaultInboundAction","AllowHostPolicyMerge"', '"(sin firewall de Hyper-V: Windows 10)",""']
        reglas = ['"windows","WSL-SSH-reenvio","True","Inbound","Allow","TCP","2222","Private","LocalSubnet"',
                  f'"windows","Dojo-Casa","True","Inbound","Allow","TCP","4000;9400","{dojo_perfiles}","LocalSubnet"']
        reenvios = ["Listen on ipv4:             Connect to ipv4:", "Address         Port        Address         Port",
                    "--------------- ----------  --------------- ----------"] + \
                   [f"0.0.0.0         {p}        172.24.181.93   {p}" for p in (2222, 4000, 9400)]
        wsl = ["[general]", "instanceIdleTimeout=-1"]
    return "\n".join([f"{CAB_RED_WINDOWS} | 2026-12-14T19:02:11-06:00 | {MUESTRA}", "", "### quien", quien, "### perfil",
                      '"InterfaceAlias","NetworkCategory"', f'"Wi-Fi","{perfil}"', "### hyperv-ajuste", *ajuste, "### reglas",
                      '"fuente","nombre","activa","direccion","accion","protocolo","puertos","perfiles","remoto"', *reglas,
                      "### reenvios", *reenvios, "### wslconfig", *wsl, "### fin", ""])


def red_wsl(motor_en: str = "127.0.0.1") -> str:
    esc = ["LISTEN 0      4096         0.0.0.0:4000       0.0.0.0:*", "LISTEN 0      4096         0.0.0.0:9400       0.0.0.0:*",
           f"LISTEN 0      4096       {motor_en:>9}:8000       0.0.0.0:*", "LISTEN 0      128          0.0.0.0:2222       0.0.0.0:*",
           "LISTEN 0      4096   127.0.0.53%lo:53         0.0.0.0:*", "LISTEN 0      4096      127.0.0.54:53         0.0.0.0:*",
           "LISTEN 0      4096            [::]:4000          [::]:*", "LISTEN 0      4096            [::]:9400          [::]:*",
           "LISTEN 0      128             [::]:2222          [::]:*"]
    cont = ["gateway running 0.0.0.0:4000->4000/tcp, [::]:4000->4000/tcp", "metricas running 0.0.0.0:9400->9400/tcp, [::]:9400->9400/tcp",
            f"motor-llama running {motor_en}:8000->8000/tcp", "postgres running 5432/tcp"]
    return "\n".join([f"{CAB_RED_WSL} | 2026-12-14T19:03:40-06:00 | {MUESTRA}", "", "### escuchas", *esc, "### contenedores", *cont, "### fin", ""])


def sonda() -> dict:
    http = [("gateway sin llave: /v1/models", 401, 401), ("gateway con la llave del aula: /v1/models", 200, 200),
            ("la llave del aula intenta crear una llave (/key/generate)", [401, 403], 401), ("/metrics/ del gateway sin llave", 401, 401),
            ("/metrics/ del gateway con la llave de Prometheus", 200, 200), ("la llave de Prometheus intenta preguntarle al modelo", [401, 403], 403),
            ("la llave de Prometheus intenta crear una llave (/key/generate)", [401, 403], 403), ("métricas de la GPU sin token", 401, 401),
            ("métricas de la GPU con el token", 200, 200)]
    return {"muestra": True, "fecha": "2026-12-14T19:10:05-06:00", "ip": IP,
            "tcp": {"2222": True, "4000": True, "9400": True, "8000": False, "5432": False},
            "http": [{"que": q, "esperado": e, "status": s} for q, e, s in http], "maestra_en_mac": False}


def tanda(nombre: str, personas: int, lugares: int, extra_ms: float, semilla: int, rechaza_desde: int | None = None) -> dict:
    """Una fila FIFO con `lugares`: cada persona manda su siguiente pregunta en cuanto le contestan (POR_PERSONA cada una)."""
    rnd = random.Random(semilla)
    banco = json.loads(PREGUNTAS.read_text())["preguntas"]
    orden = random.Random(C["SEMILLA"]).sample(banco, len(banco))
    libres = [0.0] * lugares                      # cuándo se libera cada lugar (s)
    heapq.heapify(libres)
    listos = [(0.0, p) for p in range(personas)]  # (cuándo pregunta, quién)
    heapq.heapify(listos)
    hechas = {p: 0 for p in range(personas)}
    out, k = [], 0
    while listos:
        sale, p = heapq.heappop(listos)
        q = orden[k % len(orden)]
        k += 1
        if rechaza_desde is not None and k > rechaza_desde:          # el tope del gateway: 429 al momento, sin esperar
            fin = sale + 0.012
            out.append({"id": q["id"], "ok": False, "status": 429, "error": '{"error":{"message":"Rate limit exceeded … rpm_limit"}}',
                        "tokens_prompt": 0, "tokens_salida": 0, "ttft_ms": None, "e2e_ms": 12.0, "inicio_s": round(sale, 3), "fin_s": round(fin, 3)})
        else:
            libre = heapq.heappop(libres)
            empieza = max(sale, libre)
            ttft = (empieza - sale) + (175 + extra_ms + rnd.gauss(0, 12)) / 1000
            tokens = rnd.randint(150, 256)
            fin = sale + ttft + tokens * 0.0427 * rnd.uniform(0.97, 1.03)
            heapq.heappush(libres, fin)
            out.append({"id": q["id"], "ok": True, "status": 200, "error": "", "tokens_prompt": rnd.randint(38, 64), "tokens_salida": tokens,
                        "ttft_ms": round(ttft * 1000, 1), "e2e_ms": round((fin - sale) * 1000, 1), "inicio_s": round(sale, 3), "fin_s": round(fin, 3)})
        hechas[p] += 1
        if hechas[p] < C["POR_PERSONA"]:
            heapq.heappush(listos, (fin, p))
    url = "http://127.0.0.1:8800/v1" if nombre == "directo" else f"http://{IP}:4000/v1"
    return {"nombre": nombre, "url": url, "personas": personas, "duracion_s": round(max(m["fin_s"] for m in out), 1),
            "medidas": sorted(out, key=lambda m: m["inicio_s"])}


def carga(rechaza_desde: int | None = None) -> dict:
    return {"muestra": True, "config": "llama-8", "a_la_vez": 8, "fecha": "2026-12-14T19:20:44-06:00", "ip": IP,
            "criterio_sha256": huella_criterio(C), "preguntas_sha256": sha256_de(PREGUNTAS),
            "medicion": {k: C[k] for k in ("MAX_TOKENS", "TEMPERATURA", "SEMILLA", "POR_PERSONA")},
            "tandas": [tanda("directo", 8, 8, 0, 1), tanda("red", 8, 8, 35, 2), tanda("fila", 16, 8, 35, 3, rechaza_desde)]}


def apagon(quien: str = "tarea", a_mano: str = "no") -> tuple[str, str]:
    mac = [("2026-12-14T20:12:40-06:00", "antes status=200 segundos=0.6"), ("2026-12-14T20:13:02-06:00", "cae tcp4000=sin-respuesta"),
           ("2026-12-14T20:14:05-06:00", "vuelve-luz"), ("2026-12-14T20:14:31-06:00", "prende boton"),
           ("2026-12-14T20:15:22-06:00", "ssh-abierto"), ("2026-12-14T20:16:31-06:00", "gateway-abierto"),
           ("2026-12-14T20:16:52-06:00", "primera-respuesta status=200 segundos=0.7"), ("2026-12-14T20:17:10-06:00", f"a-mano {a_mano}")]
    # el reloj de la laptop va 1.84 s adelantado: sus horas son las de la Mac + 1.84
    lap = [("2026-12-14T20:14:44-06:00", "windows-arranco apagado-inesperado=si"), ("2026-12-14T20:15:17-06:00", f"tarea quien={quien}"),
           ("2026-12-14T20:15:31-06:00", "docker"), ("2026-12-14T20:16:18-06:00", "motor-listo"), ("2026-12-14T20:16:52-06:00", "gateway-listo")]
    tm = "\n".join([f"{CAB_MAC} | 2026-12-14T20:17:14-06:00 | {MUESTRA}", "", "### simulacro",
                    f"criterio_sha256={huella_criterio(C)} ip={IP} cada_s={C['SONDA_CADA_S']} max_min={C['SIMULACRO_MAX_MIN']}",
                    "### desfase", "desfase_s=1.84 rtt_ms=38.2 como=«ssh -o ConnectTimeout=10 laptop-dojo date +%s.%N»",
                    "### prometheus", "vio_caida=si muestras_en_cero=16 series=1", "### eventos", *[f"{a} {b}" for a, b in mac], ""])
    tl = "\n".join([f"{CAB_LAPTOP} | 2026-12-14T20:15:17-06:00 | {MUESTRA}", "", "### eventos", *[f"{a} {b}" for a, b in lap], "### fin", ""])
    return tm, tl


def main() -> None:
    shutil.rmtree(M, ignore_errors=True)
    M.mkdir(parents=True)
    shutil.copy(A7 / "entrada" / "informe-a6.json", M / "informe-a6.json")      # la MUESTRA de la estación 6
    shutil.copy(SOL / "fijos" / "estable-a7.json", M / "estable-a7.json")        # lo que da la 7 con sus MUESTRAS
    escribir(M / "laptop" / "red-windows.txt", red_windows("mirrored"))
    escribir(M / "laptop" / "red-windows-nat.txt", red_windows("nat"))
    escribir(M / "laptop" / "red-wsl.txt", red_wsl())
    escribir(M / "mac" / "sonda.json", json.dumps(sonda(), ensure_ascii=False, indent=2) + "\n")
    escribir(M / "mac" / "carga.json", json.dumps(carga(), ensure_ascii=False, indent=2) + "\n")
    tm, tl = apagon()
    escribir(M / "apagon" / "mac.txt", tm)
    escribir(M / "apagon" / "laptop.txt", tl)
    # los rotos: lo que sale mal de verdad (y verificar.py sabe que debe salir mal)
    escribir(M / "rotos" / "red-windows-any.txt", red_windows("mirrored", dojo_perfiles="Any"))
    escribir(M / "rotos" / "red-windows-publica.txt", red_windows("mirrored", perfil="Public"))
    escribir(M / "rotos" / "carga-429.json", json.dumps(carga(rechaza_desde=40), ensure_ascii=False, indent=2) + "\n")
    _, tl_mano = apagon(quien="a-mano", a_mano="si")
    escribir(M / "rotos" / "apagon-a-mano-laptop.txt", tl_mano)
    # entrada/: el kit arranca con las MUESTRAS (las tuyas las reemplazan con mac/traer.sh, mac/carga.sh y mac/apagon.sh)
    E = KIT / "entrada"
    shutil.rmtree(E, ignore_errors=True)
    (E / "apagon").mkdir(parents=True)
    for a, b in [("informe-a6.json", "informe-a6.json"), ("estable-a7.json", "estable-a7.json"), ("laptop/red-windows.txt", "red-windows.txt"),
                 ("laptop/red-wsl.txt", "red-wsl.txt"), ("mac/sonda.json", "sonda.json"), ("mac/carga.json", "carga.json"),
                 ("apagon/mac.txt", "apagon/mac.txt"), ("apagon/laptop.txt", "apagon/laptop.txt")]:
        shutil.copy(M / a, E / b)
    n = len([p for p in M.rglob("*") if p.is_file()])
    print(f"✓ {n} muestras en mundo/muestras/ y 8 en entrada/ · huella del criterio {huella_criterio(C)[:12]}…")
    d = json.loads((M / "mac" / "carga.json").read_text())
    for tn in d["tandas"]:
        ok = [m["ttft_ms"] for m in tn["medidas"] if m["ok"]]
        print(f"  {tn['nombre']:<8} {tn['personas']:>2} a la vez · {len(tn['medidas'])} preguntas · TTFT máx {max(ok):.0f} ms")


if __name__ == "__main__":
    main()
