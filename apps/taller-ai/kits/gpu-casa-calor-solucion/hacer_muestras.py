"""Escribe las MUESTRAS de la estación 7 (kits/gpu-casa-calor/entrada/ y mundo/muestras/) con un modelo térmico simple y una
semilla. NO son de ninguna laptop: tienen la forma exacta de lo que dejan laptop/registrador.sh, laptop/motor.sh,
windows/pl.ps1 y mundo/sostenida.py, y sus números salen de este modelo, que es inventado a propósito:

- la GPU se calienta como una taza de café al revés: dT/dt = (Tamb + P × R − T) ÷ τ, con R (°C por watt) según dónde está
  la laptop (en la mesa, 1.10; levantada, 0.72) y τ = 150 s;
- la potencia sube con el reloj y con la temperatura (los transistores calientes gastan más), y no pasa de power.limit (80 W):
  si la pasaría, baja el reloj (sw_power_cap, bit 0x4);
- arriba de 87 °C el driver baja el reloj poco a poco hasta que deja de subir (sw_thermal_slowdown, bit 0x20);
- los tokens/s del motor siguen al reloj a la 0.7 (escribir tokens depende más de la memoria que del reloj), desde los de la
  estación 6 en frío (llama-8 con 8: 187.5 tokens/s; con 4, 133.3: las MUESTRAS de la estación 6, también inventadas);
- el contador de llama.cpp (tokens_predicted_total) sube hasta que TERMINA cada respuesta; el de pasos (n_decode_total), en
  cada paso. Así se vio en la Mac con llama.cpp 1.1.0.

    python3 hacer_muestras.py
"""
import json
import random
import shutil
from datetime import datetime, timedelta, timezone
from pathlib import Path

SOL = Path(__file__).resolve().parent
KIT = SOL.parent / "gpu-casa-calor"
MX = timezone(timedelta(hours=-6))
MUESTRA = "MUESTRA del kit: no es de ninguna laptop"
CAMPOS = "timestamp, temperature.gpu, clocks.sm [MHz], clocks.max.sm [MHz], power.draw [W], power.limit [W], utilization.gpu [%], pstate, fan.speed [%], clocks_event_reasons.active"
SHA_PREG = json.loads((KIT / "mundo" / "preguntas.json").read_text())
CRITERIO = {"RETENCION_MIN_PCT": 85, "TEMP_MAX_C": 85, "ERRORES_MAX": 0, "EMPATE_PCT": 5}


def huella():
    import hashlib
    return hashlib.sha256(json.dumps(CRITERIO, sort_keys=True).encode()).hexdigest()


def simular(corrida, config, a_la_vez, r_th, tps_frio, nota, semilla, inicio, carga_min=20, reposo_s=30, enfriar_min=5,
            reinicia_en=None, corta_en=None, t_amb=25.0):
    rnd = random.Random(semilla)
    t0 = inicio.timestamp()
    total = reposo_s + carga_min * 60 + enfriar_min * 60
    T, tok, pasos = 42.0, 0, 0
    slots = [{"lleva": 0.0, "largo": rnd.randint(140, 256)} for _ in range(a_la_vez)]
    paso_acum, k_th = 0.0, 1.0
    lineas, medidas = [], []
    pedidas, hechas = 0, []
    deriva = 0.0
    for s in range(total):
        if corta_en is not None and s >= corta_en:
            break
        carga = reposo_s <= s < reposo_s + carga_min * 60
        f = 1680.0
        frenos = 0
        if carga:
            # la potencia que pediría a 1680 MHz, con la fuga por calor; si pasa de 80 W, baja el reloj
            p = 80.0 * (a_la_vez / 8) ** 0.35 * (1 + 0.0045 * (T - 45))
            if p > 80:
                f, p, frenos = 1680 * 80 / p, 80.0, frenos | 0x4
            # el freno térmico del driver: arriba de 87 °C baja el reloj poco a poco; abajo de 85.5 lo regresa
            if T >= 87:
                k_th = max(0.45, k_th * 0.985)
            elif T < 85.5:
                k_th = min(1.0, k_th * 1.004)
            if k_th < 0.999:
                f, p, frenos = f * k_th, p * k_th, frenos | 0x20
            p *= rnd.uniform(0.98, 1.0)
            util, pst = rnd.choice([98, 99, 100]), "P0"
        else:
            f, p, util, pst, frenos = 300.0, rnd.uniform(5.8, 7.2), 0, "P8", 0x1
        T += (t_amb + p * r_th - T) / 150 + rnd.uniform(-0.15, 0.15)
        if carga:
            tasa = tps_frio * (f / 1680) ** 0.7 * rnd.uniform(0.97, 1.03)
            por_slot = tasa / a_la_vez
            paso_acum += por_slot
            pasos += int(paso_acum)
            paso_acum -= int(paso_acum)
            for sl in slots:
                sl["lleva"] += por_slot
                if sl["lleva"] >= sl["largo"]:
                    n = sl["largo"]
                    tok += n
                    fin_s = s + 1 - reposo_s
                    medidas.append({"id": f"q{rnd.randint(1, 48):02d}", "ok": True, "status": 200, "error": "", "tokens_prompt": rnd.randint(84, 97),
                                    "tokens_salida": n, "ttft_ms": round(rnd.uniform(120, 260), 1), "e2e_ms": round(n / por_slot * 1000, 1),
                                    "inicio_s": round(max(0.0, fin_s - n / por_slot), 3), "fin_s": float(fin_s)})
                    sl["lleva"], sl["largo"] = sl["lleva"] - n, rnd.randint(140, 256)
        if reinicia_en is not None and s == reinicia_en:
            tok, pasos = 0, 0
        deriva += 0.00025
        t = t0 + s + rnd.uniform(0.0, 0.004)
        win = datetime.fromtimestamp(t + deriva, MX).strftime("%Y/%m/%d %H:%M:%S.") + f"{int((t + deriva) % 1 * 1000):03d}"
        lineas.append(f"{t:.3f},{tok},{pasos},{win}, {round(T)}, {round(f)} MHz, 2100 MHz, {p:.2f} W, 80.00 W, {util} %, {pst}, [N/A], 0x{frenos:016x}")
    fases = [f"reposo {t0:.3f}", f"carga {t0 + reposo_s + 0.4:.3f}"]
    if corta_en is None or corta_en > reposo_s + carga_min * 60:
        fases.append(f"fin-carga {t0 + reposo_s + carga_min * 60 + 0.6:.3f}")
        if corta_en is None:
            fases.append(f"fin {t0 + total + 0.2:.3f}")
    cab = f"# registro | registrador.sh v1 | {corrida} | {inicio.isoformat()} | OMEN-LAB | {MUESTRA}"
    texto = "\n".join([cab, "", "### corrida",
                       f"corrida={corrida} config={config} a_la_vez={a_la_vez} contador=llamacpp:tokens_predicted_total pasos=llamacpp:n_decode_total muestreo_s=1 sensores=si",
                       f"nota={nota}", f"consulta=timestamp,temperature.gpu,clocks.sm,clocks.max.sm,power.draw,power.limit,utilization.gpu,pstate,fan.speed,clocks_event_reasons.active",
                       "### gpu", "name, power.limit [W], enforced.power.limit [W], power.default_limit [W], power.min_limit [W], power.max_limit [W]",
                       "NVIDIA GeForce RTX 2060, 80.00 W, 80.00 W, 80.00 W, 1.00 W, 80.00 W",
                       "### energia", "GUID del plan de energía: 381b4222-f694-41f0-9685-ff5bb260df2e  (Equilibrado)",
                       "### fases", *fases, "### registro", "t,tokens,pasos," + CAMPOS, *lineas, "### fin", ""])
    carga = {"corrida": corrida, "config": config, "personas": a_la_vez, "minutos": carga_min, "url": "http://127.0.0.1:8700/v1",
             "fecha": (inicio + timedelta(seconds=reposo_s)).isoformat(), "duracion_s": carga_min * 60 + 2.1,
             "preguntas_sha256": "b56286fe0228db1cb468f7daee4ee081afb6117abf65ae259325200fe1bb731a", "criterio": CRITERIO, "criterio_sha256": huella(),
             "medicion": {"MAX_TOKENS": 256, "TEMPERATURA": 0, "SEMILLA": 11, "PAUSA_S": 0},
             "peticiones": len(medidas), "errores": 0, "tokens": sum(m["tokens_salida"] for m in medidas), "medidas": medidas, "muestra": MUESTRA}
    return texto, carga


def captura(corrida, config, a_la_vez, inicio):
    return "\n".join([f"# captura | motor.sh v3 | {corrida} | {inicio.isoformat()} | OMEN-LAB | {MUESTRA}", "", "### config",
                      f"config={config} corrida={corrida} imagen=ghcr.io/ggml-org/llama.cpp:server-cuda12-v1.1.1 a_la_vez={a_la_vez}",
                      "### windows-antes", "NVIDIA GeForce RTX 2060, 6144 MiB, 312 MiB, 621.47", "### arranque", "estado=listo segundos=14",
                      "### windows-arriba", f"NVIDIA GeForce RTX 2060, 6144 MiB, {3260 + a_la_vez * 290} MiB, 621.47",
                      "### windows-despues", f"NVIDIA GeForce RTX 2060, 6144 MiB, {3290 + a_la_vez * 290} MiB, 621.47", "### log",
                      f"srv    load_model: n_slots = {a_la_vez}, n_ctx_slot = 2048, kv_unified = 'false'",
                      f"llama_kv_cache:      CUDA0 KV buffer size = {a_la_vez * 288:.2f} MiB", "load_tensors: offloaded 37/37 layers to GPU", "### fin", ""])


def pl(admin=True):
    out = [f"# pl | pl.ps1 v1 | 2026-12-12T09:12:40-06:00 | OMEN-LAB | {MUESTRA}", "", "### quien", f"admin={admin}", "### power",
           "==============NVSMI LOG==============", "Timestamp                                 : Sat Dec 12 09:12:38 2026", "Driver Version                            : 621.47",
           "CUDA Version                              : 13.2", "Attached GPUs                             : 1", "GPU 00000000:01:00.0",
           "    GPU Power Readings", "        Average Power Draw                : N/A", "        Instantaneous Power Draw          : 6.42 W",
           "        Current Power Limit               : 80.00 W", "        Requested Power Limit             : 80.00 W", "        Default Power Limit               : 80.00 W",
           "        Min Power Limit                   : 1.00 W", "        Max Power Limit                   : 80.00 W", "    Power Samples",
           "        Duration                          : 2.36 sec", "        Number of Samples                 : 119", "### temperatura",
           "==============NVSMI LOG==============", "GPU 00000000:01:00.0", "    Temperature", "        GPU Current Temp                  : 44 C",
           "        GPU T.Limit Temp                  : N/A", "        GPU Shutdown Temp                 : 98 C", "        GPU Slowdown Temp                 : 93 C",
           "        GPU Max Operating Temp            : 87 C", "        GPU Target Temperature            : N/A", "        Memory Current Temp               : N/A",
           "        Memory Max Operating Temp         : N/A", "### limites-antes",
           "name, power.limit [W], enforced.power.limit [W], power.default_limit [W], power.min_limit [W], power.max_limit [W]",
           "NVIDIA GeForce RTX 2060, 80.00 W, 80.00 W, 80.00 W, 1.00 W, 80.00 W", "### pl-pedido", "antes=80 pedido=75", "### pl-windows"]
    if admin:
        out += ["Changing power management limit is not supported for GPU: 00000000:01:00.0.", "Treating as warning and moving on.", "All done."]
    else:
        out += ["Changing power management limit for GPU 00000000:01:00.0 is not allowed: Insufficient Permissions", "Treating as warning and moving on.", "All done."]
    out += ["### pl-wsl", "Changing power management limit is not supported for GPU: 00000000:01:00.0.", "Treating as warning and moving on.", "All done.",
            "### limites-despues", "name, power.limit [W], enforced.power.limit [W], power.default_limit [W], power.min_limit [W], power.max_limit [W]",
            "NVIDIA GeForce RTX 2060, 80.00 W, 80.00 W, 80.00 W, 1.00 W, 80.00 W", "### energia",
            "GUID del plan de energía: 381b4222-f694-41f0-9685-ff5bb260df2e  (Equilibrado)", "### fin", ""]
    return "\n".join(out)


def escribir(p: Path, t: str):
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(t)


def main():
    m, e = KIT / "mundo" / "muestras", KIT / "entrada"
    shutil.rmtree(m, ignore_errors=True)
    for x in ("base", "ventilada", "ajustada"):
        shutil.rmtree(e / x, ignore_errors=True)
    dia = datetime(2026, 12, 12, 9, 20, tzinfo=MX)
    corridas = [("base", "llama-8", 8, 1.10, 187.5, "en la mesa, 25 °C", 7, dia),
                ("ventilada", "llama-8", 8, 0.72, 187.5, "levantada 3 cm sobre dos libros, 25 °C", 8, dia + timedelta(minutes=45)),
                ("ajustada", "llama-4", 4, 0.72, 133.3, "levantada 3 cm, 4 a la vez, 25 °C", 9, dia + timedelta(minutes=90))]
    for corrida, config, n, r, tps, nota, sem, ini in corridas:
        reg, car = simular(corrida, config, n, r, tps, nota, sem, ini)
        for base in (e / corrida, m / "laptop" / corrida):
            escribir(base / "registro.txt", reg)
            escribir(base / "carga.json", json.dumps(car, ensure_ascii=False, indent=1) + "\n")
            escribir(base / "captura.txt", captura(corrida, config, n, ini))
    # dos que salen mal: el motor se reinició a media corrida, y un apagón (la laptop no tiene batería)
    reg, _ = simular("reinicio", "llama-8", 8, 1.10, 187.5, "el motor se cayó al minuto 3", 10, dia, carga_min=6, enfriar_min=1, reinicia_en=30 + 180)
    escribir(m / "rotos" / "reinicio.txt", reg)
    reg, _ = simular("apagon", "llama-8", 8, 1.10, 187.5, "se fue la luz al minuto 4", 11, dia, carga_min=20, corta_en=30 + 240)
    escribir(m / "rotos" / "apagon.txt", reg)
    escribir(e / "pl.txt", pl(True))
    escribir(m / "pl" / "laptop.txt", pl(True))
    escribir(m / "pl" / "sin-admin.txt", pl(False))
    shutil.copy2(e / "informe-a6.json", m / "informe-a6.json")
    print("muestras escritas:", sorted(str(p.relative_to(KIT)) for p in m.rglob("*") if p.is_file()))


if __name__ == "__main__":
    main()
