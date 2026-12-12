"""Escribe las capturas de muestra del kit (kits/gpu-casa-identifica/mundo/muestras/*.txt) y la entrada con la que
abre el kit (entrada/equipo-crudo.txt = la del laboratorio). Son MUESTRAS escritas para el kit con la forma exacta de lo
que imprime windows/leer-equipo.ps1 (y, dentro, nvidia-smi): no son capturas de una máquina. Los números de cada una son
coherentes entre sí (driver de NVIDIA ↔ el de Windows ↔ su CUDA, build ↔ versión), y la corrida real del dueño las
reemplaza por la suya.

    python3 hacer_muestras.py
"""
from pathlib import Path

KIT = Path(__file__).resolve().parent.parent / "gpu-casa-identifica"
MUESTRAS = KIT / "mundo" / "muestras"

LINEA_VIEJA = "+-------------------------------+----------------------+----------------------+"
LINEA_NUEVA = "+-----------------------------------------+------------------------+----------------------+"


def tabla_vieja(fecha, driver, cuda, nombre, vram, uso, w, cap):
    return [
        f"{fecha}       ",
        "+-----------------------------------------------------------------------------+",
        f"| NVIDIA-SMI {driver}       Driver Version: {driver}       CUDA Version: {cuda}     |",
        "|-------------------------------+----------------------+----------------------+",
        "| GPU  Name            TCC/WDDM | Bus-Id        Disp.A | Volatile Uncorr. ECC |",
        "| Fan  Temp  Perf  Pwr:Usage/Cap|         Memory-Usage | GPU-Util  Compute M. |",
        "|                               |                      |               MIG M. |",
        "|===============================+======================+======================|",
        f"|   0  {nombre:<17} WDDM  | 00000000:01:00.0 Off |                  N/A |",
        f"| N/A   45C    P8    {w:>2}W / {cap:>4} |    {uso:>3}MiB / {vram:>5}MiB |      0%      Default |",
        "|                               |                      |                  N/A |",
        LINEA_VIEJA,
        "",
        "+-----------------------------------------------------------------------------+",
        "| Processes:                                                                  |",
        "|  GPU   GI   CI        PID   Type   Process name                  GPU Memory |",
        "|        ID   ID                                                   Usage      |",
        "|=============================================================================|",
        "|    0   N/A  N/A      7412    C+G   ...ekyb3d8bbwe\\YourPhone.exe    N/A      |",
        "+-----------------------------------------------------------------------------+",
    ]


def tabla_nueva(fecha, driver, cuda, nombre, vram, uso, w, cap):
    return [
        f"{fecha}       ",
        "+-----------------------------------------------------------------------------------------+",
        f"| NVIDIA-SMI {driver}                 Driver Version: {driver}         CUDA Version: {cuda}     |",
        "+-----------------------------------------+------------------------+----------------------+",
        "| GPU  Name                  Driver-Model | Bus-Id          Disp.A | Volatile Uncorr. ECC |",
        "| Fan  Temp   Perf          Pwr:Usage/Cap |           Memory-Usage | GPU-Util  Compute M. |",
        "|                                         |                        |               MIG M. |",
        "|=========================================+========================+======================|",
        f"|   0  {nombre:<26}    WDDM  |   00000000:01:00.0 Off |                  N/A |",
        f"| N/A   44C    P8             {w:>3}W / {cap:>5} |     {uso:>4}MiB / {vram:>5}MiB |      0%      Default |",
        "|                                         |                        |                  N/A |",
        LINEA_NUEVA,
        "",
        "+-----------------------------------------------------------------------------------------+",
        "| Processes:                                                                              |",
        "|  GPU   GI   CI              PID   Type   Process name                        GPU Memory |",
        "|        ID   ID                                                               Usage      |",
        "|=========================================================================================|",
        "|    0   N/A  N/A            7412    C+G   ...ekyb3d8bbwe\\PhoneExperienceHost.exe      N/A |",
        "+-----------------------------------------------------------------------------------------+",
    ]


CAMPOS = "name, memory.total [MiB], compute_cap, driver_version, power.limit [W], power.max_limit [W]"
CAMPOS_SIN_CC = "name, memory.total [MiB], driver_version, power.limit [W], power.max_limit [W]"


def captura(*, hora, smi, windows, equipo, cpu, disco, video, bateria, cargador, actualizaciones, instaladas):
    o = [f"# equipo-crudo | leer-equipo.ps1 v1 | 2026-12-12T{hora}-06:00 | MUESTRA del kit (no es una captura de tu equipo)"]
    for nombre, lineas in [*smi, ("windows", windows), ("equipo", equipo), ("cpu", cpu), ("disco", disco), ("video", video),
                           ("bateria", bateria), ("cargador", cargador), ("actualizaciones", actualizaciones), ("ultimas-instaladas", instaladas)]:
        o.append(f"### {nombre}")
        o += lineas
    return "\r\n".join(o) + "\r\n"     # como lo deja Windows: CRLF


def win(caption, product, version, build, ubr):
    return [f"Caption: {caption}", f"ProductName: {product}", f"DisplayVersion: {version}", f"CurrentBuild: {build}", f"UBR: {ubr}", "OSArchitecture: 64-bit"]


def eq(modelo, ram):
    return ["Manufacturer: HP", f"Model: {modelo}", f"TotalPhysicalMemory: {ram}"]


def proc(nombre, nucleos, hilos, virt="True", hyper="False"):
    return [f"Name: {nombre}", f"NumberOfCores: {nucleos}", f"NumberOfLogicalProcessors: {hilos}", f"VirtualizationFirmwareEnabled: {virt}", f"HypervisorPresent: {hyper}"]


def dsk(size, free):
    return ["DeviceID: C:", f"Size: {size}", f"FreeSpace: {free}"]


INTEL_630 = "Name: Intel(R) UHD Graphics 630 | AdapterRAM: 1073741824 | DriverVersion: 26.20.100.7262"
SIN_BAT = ["(sin bateria)"]
CON_BAT = ["Name: Primary | EstimatedChargeRemaining: 100"]
SIN_CARGADOR = ["(sin dato: vuelve a correr con -Voltios y -Amperes, de la etiqueta del cargador)"]
OMEN = "OMEN by HP Laptop 15-dc1xxx"
I7_9750H = ("Intel(R) Core(TM) i7-9750H CPU @ 2.60GHz", 6, 12)
F1 = "Sat Dec 12 10:20:31 2026"

MUESTRAS_KIT = {
    # La laptop del laboratorio, recién sacada del cajón: driver de 2020 (no conoce compute_cap), Windows 11 23H2 sin
    # actualizar, sin batería. Es la entrada con la que abre el kit.
    "laboratorio-rtx2060": captura(
        hora="10:20:31",
        smi=[("nvidia-smi-consulta", ['Field "compute_cap" is not a valid field to query.', ""]),
             ("nvidia-smi-consulta-sin-cc", [CAMPOS_SIN_CC, "GeForce RTX 2060, 6144 MiB, 456.71, [Not Supported], [Not Supported]"]),
             ("nvidia-smi", tabla_vieja(F1, "456.71", "11.1", "GeForce RTX 2060", 6144, 164, 3, "N/A"))],
        windows=win("Microsoft Windows 11 Home", "Windows 10 Home", "23H2", 22631, 4460),
        equipo=eq(OMEN, 17025859584), cpu=proc(*I7_9750H), disco=dsk(510965022720, 183467429888),
        video=[INTEL_630, "Name: NVIDIA GeForce RTX 2060 | AdapterRAM: 4293918720 | DriverVersion: 27.21.14.5671"],
        bateria=SIN_BAT, cargador=["Voltios: 19.5", "Amperes: 10.3"],
        actualizaciones=["Pendientes: 3", "- Windows 11, version 25H2", "- Security Intelligence Update for Microsoft Defender Antivirus - KB2267602",
                         "- Windows Malicious Software Removal Tool x64 - v5.143 (KB890830)"],
        instaladas=["KB5046633 | 2024-11-14", "KB5045935 | 2024-10-24", "KB5044285 | 2024-10-09", "KB5043145 | 2024-09-26", "KB5043076 | 2024-09-11"]),
    # La misma laptop después de la estación 2: Windows al día y el driver 581.57 (ya conoce compute_cap).
    "laboratorio-rtx2060-al-dia": captura(
        hora="18:42:07",
        smi=[("nvidia-smi-consulta", [CAMPOS, "NVIDIA GeForce RTX 2060, 6144 MiB, 7.5, 581.57, [N/A], [N/A]"]),
             ("nvidia-smi", tabla_nueva("Sat Dec 12 18:42:07 2026", "581.57", "13.0", "NVIDIA GeForce RTX 2060", 6144, 312, 4, "N/A"))],
        windows=win("Microsoft Windows 11 Home", "Windows 10 Home", "25H2", 26200, 7462),
        equipo=eq(OMEN, 17025859584), cpu=proc(*I7_9750H, hyper="True"), disco=dsk(510965022720, 176203517952),
        video=[INTEL_630, "Name: NVIDIA GeForce RTX 2060 | AdapterRAM: 4293918720 | DriverVersion: 32.0.15.8157"],
        bateria=SIN_BAT, cargador=["Voltios: 19.5", "Amperes: 10.3"],
        actualizaciones=["Pendientes: 0"], instaladas=["KB5072033 | 2026-12-12", "KB5071546 | 2026-12-12"]),
    # Una RTX 2060 Max-Q con Windows 10 22H2: el «22H2» que no tiene mirrored, y poco disco.
    "envy-rtx2060-maxq-win10": captura(
        hora="11:05:12",
        smi=[("nvidia-smi-consulta", [CAMPOS, "NVIDIA GeForce RTX 2060 with Max-Q Design, 6144 MiB, 7.5, 537.42, 65.00 W, 65.00 W"]),
             ("nvidia-smi", tabla_nueva("Sat Dec 12 11:05:12 2026", "537.42", "12.2", "NVIDIA GeForce RTX 2060 ...", 6144, 233, 5, "65W"))],
        windows=win("Microsoft Windows 10 Pro", "Windows 10 Pro", "22H2", 19045, 6456),
        equipo=eq("HP ENVY Laptop 15-ep0xxx", 17025859584), cpu=proc("Intel(R) Core(TM) i7-10750H CPU @ 2.60GHz", 6, 12),
        disco=dsk(1023486980096, 31418912768),
        video=["Name: Intel(R) UHD Graphics | AdapterRAM: 1073741824 | DriverVersion: 31.0.101.2125",
               "Name: NVIDIA GeForce RTX 2060 with Max-Q Design | AdapterRAM: 4293918720 | DriverVersion: 31.0.15.3742"],
        bateria=CON_BAT, cargador=["Voltios: 19.5", "Amperes: 7.7"],
        actualizaciones=["Pendientes: 0"], instaladas=["KB5068781 | 2026-11-12", "KB5066791 | 2026-10-15"]),
    # Una GTX 1660 Ti (sin Tensor Cores) con 8 GB de RAM; la búsqueda de actualizaciones falló y no se dio el cargador.
    "pavilion-gtx1660ti": captura(
        hora="12:31:48",
        smi=[("nvidia-smi-consulta", [CAMPOS, "NVIDIA GeForce GTX 1660 Ti with Max-Q Design, 6144 MiB, 7.5, 552.22, [N/A], [N/A]"]),
             ("nvidia-smi", tabla_nueva("Sat Dec 12 12:31:48 2026", "552.22", "12.4", "NVIDIA GeForce GTX 1660 ...", 6144, 187, 3, "N/A"))],
        windows=win("Microsoft Windows 11 Home Single Language", "Windows 10 Home Single Language", "22H2", 22621, 4317),
        equipo=eq("HP Pavilion Gaming Laptop 15-dk0xxx", 8463507456), cpu=proc("Intel(R) Core(TM) i5-9300H CPU @ 2.40GHz", 4, 8),
        disco=dsk(510965022720, 95377342464),
        video=[INTEL_630, "Name: NVIDIA GeForce GTX 1660 Ti with Max-Q Design | AdapterRAM: 4293918720 | DriverVersion: 31.0.15.5222"],
        bateria=CON_BAT, cargador=SIN_CARGADOR,
        actualizaciones=["(no se pudo buscar: Exception from HRESULT: 0x8024402C)"], instaladas=["KB5044285 | 2024-10-09"]),
    # Una GTX 1650 de 4 GB, con Hyper-V ya prendido (la virtualización «apagada» en el firmware es mentira: la usa el hipervisor).
    "victus-gtx1650": captura(
        hora="13:14:02",
        smi=[("nvidia-smi-consulta", [CAMPOS, "NVIDIA GeForce GTX 1650, 4096 MiB, 7.5, 560.94, 50.00 W, 50.00 W"]),
             ("nvidia-smi", tabla_nueva("Sat Dec 12 13:14:02 2026", "560.94", "12.6", "NVIDIA GeForce GTX 1650", 4096, 141, 2, "50W"))],
        windows=win("Microsoft Windows 11 Home", "Windows 10 Home", "24H2", 26100, 2605),
        equipo=eq("Victus by HP Laptop 16-d0xxx", 17025859584), cpu=proc("11th Gen Intel(R) Core(TM) i5-11400H @ 2.70GHz", 6, 12, virt="False", hyper="True"),
        disco=dsk(510965022720, 210338619392),
        video=["Name: Intel(R) UHD Graphics | AdapterRAM: 1073741824 | DriverVersion: 31.0.101.4502",
               "Name: NVIDIA GeForce GTX 1650 | AdapterRAM: 4293918720 | DriverVersion: 32.0.15.6094"],
        bateria=CON_BAT, cargador=["Voltios: 19.5", "Amperes: 7.7"],
        actualizaciones=["Pendientes: 0"], instaladas=["KB5070773 | 2026-11-20"]),
    # Una RTX 2050: 4 GB, y no es Turing (Ampere, 8.6).
    "victus15-rtx2050": captura(
        hora="14:47:55",
        smi=[("nvidia-smi-consulta", [CAMPOS, "NVIDIA GeForce RTX 2050, 4096 MiB, 8.6, 581.57, [N/A], [N/A]"]),
             ("nvidia-smi", tabla_nueva("Sat Dec 12 14:47:55 2026", "581.57", "13.0", "NVIDIA GeForce RTX 2050", 4096, 98, 2, "N/A"))],
        windows=win("Microsoft Windows 11 Home", "Windows 10 Home", "25H2", 26200, 7462),
        equipo=eq("Victus by HP Laptop 15-fa0xxx", 8287371264), cpu=proc("12th Gen Intel(R) Core(TM) i5-12450H", 8, 12),
        disco=dsk(510965022720, 120175616000),
        video=["Name: Intel(R) UHD Graphics | AdapterRAM: 2147483648 | DriverVersion: 32.0.101.6874",
               "Name: NVIDIA GeForce RTX 2050 | AdapterRAM: 4293918720 | DriverVersion: 32.0.15.8157"],
        bateria=CON_BAT, cargador=["Voltios: 19.5", "Amperes: 6.15"],
        actualizaciones=["Pendientes: 2", "- 2026-12 Cumulative Update for Windows 11 Version 25H2 for x64-based Systems",
                         "- Security Intelligence Update for Microsoft Defender Antivirus - KB2267602"],
        instaladas=["KB5068861 | 2026-11-12"]),
    # La laptop del laboratorio con Windows recién reinstalado: sin el driver de NVIDIA no hay nvidia-smi.
    "sin-driver": captura(
        hora="09:02:44",
        smi=[("nvidia-smi-consulta", ["(no hay nvidia-smi: falta el driver de NVIDIA, o no esta en el PATH)"])],
        windows=win("Microsoft Windows 11 Home", "Windows 10 Home", "25H2", 26200, 7462),
        equipo=eq(OMEN, 17025859584), cpu=proc(*I7_9750H), disco=dsk(510965022720, 402331172864),
        video=[INTEL_630, "Name: Microsoft Basic Display Adapter | AdapterRAM: 0 | DriverVersion: 10.0.26100.1"],
        bateria=SIN_BAT, cargador=["Voltios: 19.5", "Amperes: 10.3"],
        actualizaciones=["Pendientes: 0"], instaladas=["KB5072033 | 2026-12-12"]),
}

if __name__ == "__main__":
    MUESTRAS.mkdir(parents=True, exist_ok=True)
    for nombre, texto in MUESTRAS_KIT.items():
        (MUESTRAS / f"{nombre}.txt").write_bytes(texto.encode("utf-8"))
        print(f"mundo/muestras/{nombre}.txt · {len(texto.splitlines())} líneas")
    (KIT / "entrada").mkdir(exist_ok=True)
    (KIT / "entrada" / "equipo-crudo.txt").write_bytes(MUESTRAS_KIT["laboratorio-rtx2060"].encode("utf-8"))
    print("entrada/equipo-crudo.txt = la muestra del laboratorio (la reemplazas por tu captura en el paso 7)")
    # Dos fichas de ejemplo, hechas con la solución: la forma que pide equipo.schema.json (una con todo y otra con nulos).
    # verificar.py esquema las usa antes de que exista tu ficha.py.
    import json
    import sys

    sys.path[:0] = [str(KIT), str(Path(__file__).resolve().parent / "pipeline")]
    import ficha as fc
    from mundo.comun import catalogo, sha256_de

    ej = {n: fc.armar_ficha(fc.leer_crudo(MUESTRAS / f"{n}.txt"), sha256_de(MUESTRAS / f"{n}.txt"), catalogo(), f"mundo/muestras/{n}.txt")
          for n in ("laboratorio-rtx2060", "pavilion-gtx1660ti")}
    (KIT / "mundo" / "fichas-ejemplo.json").write_text(json.dumps(ej, ensure_ascii=False, indent=2) + "\n")
    print("mundo/fichas-ejemplo.json: la ficha del laboratorio y la de la Pavilion (con nulos)")
