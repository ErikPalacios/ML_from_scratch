"""Mete una falla en el despacho en miniatura (la configuración, la infraestructura o el mundo), como pasaría en el
despacho. Nunca toca tu código (pipeline/).

    python romper.py                       # una falla al azar, escondida (ronda Romper solo)
    python romper.py --mostrar             # al azar, y dice cuál fue (ronda Romper con ayuda; lo lee Claude)
    python romper.py --mostrar --falla X   # una falla concreta
    python romper.py --verificar           # ¿ya quedó? corre verificar.py; si todo pasa, dice cuál era y restaura
    python romper.py --revelar             # me rindo: explica la falla y restaura
    python romper.py --restaurar           # deshace la falla activa y deja todo sano

Antes de romper, todo tiene que pasar verificar.py con el despacho arriba (≈ 1 min). La falla activa se guarda como
un hash en .taller/: ni tú ni Claude la pueden leer ahí.
"""
from __future__ import annotations

import argparse
import hashlib
import re
import secrets
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

RAIZ = Path(__file__).resolve().parent
sys.path.insert(0, str(RAIZ))
from mundo.comun import GATEWAY_YAML, MOTORES_ENV, OBS, PROM, TALLER, compose, editar_env, escribir_json, leer_json, vivo  # noqa: E402

ESTADO_ROMPER = TALLER / "romper.json"
RESPALDO = TALLER / "respaldo"
ARCHIVOS = [OBS / "prometheus.yml", OBS / "reglas.yml", GATEWAY_YAML, MOTORES_ENV]


def py(*args: str, timeout: float = 300) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, *args], cwd=RAIZ, capture_output=True, text=True, timeout=timeout)


def ultima(r: subprocess.CompletedProcess) -> str:
    return ((r.stdout + r.stderr).strip().splitlines() or ["(sin salida)"])[-1]


def respaldar() -> None:
    shutil.rmtree(RESPALDO, ignore_errors=True)
    RESPALDO.mkdir(parents=True)
    for f in ARCHIVOS:
        shutil.copy(f, RESPALDO / f.name)


def devolver() -> None:
    for f in ARCHIVOS:
        shutil.copy(RESPALDO / f.name, f)


# ---------------------------------------------------------------- las fallas
def absent_up(_e: dict) -> None:
    p = OBS / "reglas.yml"
    lineas = p.read_text().splitlines()
    i = next((k for k, l in enumerate(lineas) if re.search(r"alert:\s*ReplicaCaida\b", l)), None)
    j = next((k for k in range(i + 1, len(lineas)) if re.match(r"\s*expr:", lineas[k])), None) if i is not None else None
    if j is None:
        sys.exit("no encontré el expr de ReplicaCaida en reglas.yml")
    sangria = re.match(r"(\s*)", lineas[j]).group(1)
    fin = j + 1
    if re.match(r"\s*expr:\s*[|>]", lineas[j]):
        while fin < len(lineas) and (not lineas[fin].strip() or len(re.match(r"(\s*)", lineas[fin]).group(1)) > len(sangria)):
            fin += 1
    lineas[j:fin] = [f'{sangria}expr: absent(up{{job="vllm-chat"}})']
    p.write_text("\n".join(lineas) + "\n")
    print("  el despacho recarga Prometheus: " + ultima(py("mundo/recargar.py", "prometheus")))


def etiqueta_persona(_e: dict) -> None:
    s = GATEWAY_YAML.read_text()
    s = re.sub(r"^[ \t]*prometheus_exclude_labels:.*\n", "", s, flags=re.M)
    s = re.sub(r"^([ \t]*)callbacks:(.*)$", r"\1callbacks:\2\n\1enable_end_user_cost_tracking_prometheus_only: true", s, count=1, flags=re.M)
    GATEWAY_YAML.write_text(s)
    print("  el despacho reinicia el gateway: " + ultima(py("mundo/gateway.py", "arrancar")))


def prometheus_caido(_e: dict) -> None:
    compose("stop", "prometheus", timeout=120)
    print("  docker compose stop prometheus")


def sonda_sin_documento(_e: dict) -> None:
    from mundo.servicio import indexar

    i = indexar(sin={"PRUEBA-0001"})
    print(f"  el índice se rearmó con {len(i['documentos'])} documentos")


def kv_recortado(_e: dict) -> None:
    editar_env("MEMORIA_R2", "0.55", MOTORES_ENV)
    py("mundo/motores.py", "parar", "r2")
    print("  el despacho reinicia la réplica r2: " + ultima(py("mundo/motores.py", "arrancar", "r2")))


def scrape_puerto(_e: dict) -> None:
    p = OBS / "prometheus.yml"
    s = p.read_text()
    s2 = s.replace(":8203", ":8230", 1)
    if s2 == s:
        sys.exit("no encontré el target :8203 en prometheus.yml")
    p.write_text(s2)
    print("  el despacho recarga Prometheus: " + ultima(py("mundo/recargar.py", "prometheus")))


FALLAS = {
    "absent-up": dict(
        tipo="config", titulo="Se cayó una réplica toda la mañana y nadie recibió el correo", aplicar=absent_up,
        historia="Un compañero leyó en un foro que absent() «es la forma correcta de alertar cuando algo falta» y simplificó la regla de réplica caída en reglas.yml. promtool check rules pasó y recargó Prometheus.",
        explica="ReplicaCaida quedó como absent(up{job=\"vllm-chat\"}): absent() avisa solo si NO existe ninguna serie up de ese job. Con una réplica caída, su up sigue existiendo, en 0, así que absent() no devuelve nada y la alerta calla. Con las tres caídas, igual (tres series en 0). Solo avisaría si Prometheus dejara de tener el job en su lista, y si el caído es Prometheus no evalúa nada. Se ve con python verificar.py ocultas (los escenarios de réplica caída no avisan) y en http://localhost:9972/alerts. Arreglo: sum(up{job=\"vllm-chat\"}) < 3 de vuelta (up vale 1 o 0: su suma cuenta las vivas) y python mundo/recargar.py prometheus. Que promtool check rules pase solo dice que es PromQL válido, no que avise cuando debe: para eso son las pruebas."),
    "etiqueta-persona": dict(
        tipo="config", titulo="La dirección quiere ver «cuánto usa cada abogada» en el tablero", aplicar=etiqueta_persona,
        historia="La dirección pidió el uso por persona en el tablero. Alguien prendió en gateway.yaml el gasto por persona para Prometheus, quitó la lista de etiquetas excluidas «porque estorbaba» y reinició el gateway. Todo sigue contestando.",
        explica="gateway.yaml quedó con enable_end_user_cost_tracking_prometheus_only: true y sin prometheus_exclude_labels: cada histograma de LiteLLM lleva ahora end_user (el campo user de cada pregunta). Con 200 abogadas, cada histograma de 20 series se vuelve 200 veces más grande (en una prueba del dojo con un solo modelo detrás, 4 personas llevaron las series de LiteLLM de 191 a 414). El disco de Prometheus pasa de unos GB a decenas, las consultas se alentan, y el tablero muestra el nombre de quién preguntó qué y cuándo. Se ve con python verificar.py gateway (3 personas nuevas dejan series con su nombre) y con curl a /metrics/ con la llave de Prometheus. Arreglo: quitar enable_end_user_cost_tracking_prometheus_only, devolver prometheus_exclude_labels (end_user, user y las de la clave) y python mundo/gateway.py arrancar. Quién usó cuánto sale del registro del gateway, no de Prometheus."),
    "prometheus-caido": dict(
        tipo="infra", titulo="Fin de semana tranquilo: ninguna alerta", aplicar=prometheus_caido,
        historia="El viernes, para liberarle memoria a la máquina de gestión, alguien paró un contenedor «que nadie usaba». El fin de semana no llegó ninguna alerta y el lunes todo parecía en orden.",
        explica="Prometheus está parado (docker compose stop prometheus): nadie lee /metrics ni evalúa reglas, así que ninguna alerta puede prenderse, tampoco la de réplica caída. absent(up) no sirve aquí: sin Prometheus no hay quién la evalúe. Lo que lo delata es el silencio del «sigo vivo»: SigoVivo deja de llegar al buzón y, a los 3 min sin latido, el buzón anota SIN LATIDO (en el despacho, el correo diario que no llega). Ojo: Alertmanager sigue mandando el latido unos minutos más, hasta que vence la alerta que ya tenía. Se ve con python verificar.py latido (y scrape, reglas o sonda: Prometheus no contesta) y python mundo/buzon.py leer. Arreglo: DOCKER_CONFIG=$PWD/.docker docker compose start prometheus (o python mundo/despacho.py arrancar). Por eso Prometheus vive en su propia máquina y algo de afuera vigila que siga vivo."),
    "sonda-sin-documento": dict(
        tipo="mundo", titulo="Todo está up y en verde, pero el SLA del mes marca minutos caídos", aplicar=sonda_sin_documento,
        historia="Para «limpiar» el índice del servicio de preguntas, alguien lo rearmó sin la carpeta de pruebas: «no son expedientes, nadie los usa».",
        explica="El índice del servicio quedó sin PRUEBA-0001, el documento de la pregunta de prueba. Todas las piezas contestan (up = 1 en todo) y los abogados no notan nada, pero la sonda ya no recibe GIRASOL-7 ni la cita: probe_success = 0, y a los 2 de 5 minutos SondaPreguntaCaida avisa. El SLA se mide con la sonda, así que esos minutos cuentan como caídos aunque nada esté caído. Se ve con python verificar.py sonda y con python mundo/servicio.py estado (PRUEBA-0001 NO está). Arreglo: python mundo/servicio.py indexar (el índice completo). El documento de la sonda es parte del sistema: se documenta, no se limpia."),
    "kv-recortado": dict(
        tipo="infra", titulo="Una de cada tres respuestas se detiene y vuelve a empezar en la hora pico", aplicar=kv_recortado,
        historia="Para dejarle lugar al modelo de embeddings en la misma tarjeta, alguien le puso a la réplica 2 MEMORIA_R2=0.55 en motores.env y la reinició. Arrancó bien y contesta.",
        explica="La réplica r2 arrancó con --gpu-memory-utilization 0.55: menos los pesos (≈ 18 GiB) y lo del programa, su KV cache quedó en ≈ 19 mil tokens, para 8 conversaciones de ≈ 6,500 (≈ 52 mil). Contesta y está up, pero con varias conversaciones largas se queda sin bloques: saca a una (preemption) y la vuelve a leer después, y en las métricas sube vllm:num_preemptions_total y vllm:kv_cache_usage_perc (la alerta MemoriaDelMotor, para mañana). Las otras dos réplicas están bien: una copia distinta de las demás es una falla esperando la hora pico. Se ve con python verificar.py motores (vllm:cache_config_info de cada réplica). Arreglo: MEMORIA_R2= (vacío) en motores.env, python mundo/motores.py parar r2 y arrancar r2. Compartir la tarjeta se cobra en KV cache."),
    "scrape-puerto": dict(
        tipo="config", titulo="Llega la alerta de réplica caída, pero la réplica 3 contesta perfecto", aplicar=scrape_puerto,
        historia="Al corregir a mano un comentario en prometheus.yml, a alguien se le fue un cambio en un puerto. Recargó Prometheus sin error.",
        explica="prometheus.yml quedó con la réplica 3 en host.docker.internal:8230 en vez de :8203: ahí no hay nada, así que up{replica=\"r3\"} = 0 y a los 2 min llega ReplicaCaida, aunque r3 contesta sus preguntas (el gateway sí sabe dónde está). up = 0 quiere decir «Prometheus no pudo leer», no «el servidor murió». Se ve con python verificar.py scrape (r3 down con connection refused, y la réplica sí contesta en tu Mac) y en http://localhost:9972/targets. Arreglo: el puerto 8203 de vuelta y python mundo/recargar.py prometheus. Antes de reiniciar una réplica por una alerta, se mira si de verdad no contesta."),
}


# ---------------------------------------------------------------- comandos
def h(sal: str, falla: str) -> str:
    return hashlib.sha256(f"{sal}|{falla}".encode()).hexdigest()


def activa(e: dict) -> str | None:
    return next((f for f in FALLAS if h(e["sal"], f) == e["hash"]), None) if e else None


def verificar(silencio: bool = True, ids: list[str] | None = None) -> list[str]:
    import verificar as v

    r = v.correr(ids or list(v.CHECKS), silencio=silencio)
    return [k for k, (ok, _) in r.items() if not ok]


def romper(mostrar: bool, cual: str | None) -> None:
    if leer_json(ESTADO_ROMPER):
        sys.exit("✗ ya hay una falla activa: python romper.py --verificar (o --restaurar)")
    if cual and cual not in FALLAS:
        sys.exit(f"✗ no existe la falla «{cual}». Hay: {', '.join(FALLAS)}")
    print("  revisando que todo esté sano (≈ 1 min)…")
    esperar_sano(120)
    malos = verificar()
    if malos:
        sys.exit(f"✗ antes de romper, todo tiene que pasar verificar.py con el despacho arriba (falla: {', '.join(malos)})")
    falla = cual or secrets.choice(list(FALLAS))
    e = {"sal": secrets.token_hex(8), "inicio": datetime.now(timezone.utc).isoformat(), "mostrada": mostrar}
    e["hash"] = h(e["sal"], falla)
    f = FALLAS[falla]
    print("  rompiendo…")
    respaldar()
    escribir_json(ESTADO_ROMPER, e)
    f["aplicar"](e)
    if mostrar:
        print(f"\n[solo para Claude] falla: {falla} · tipo: {f['tipo']} · {f['titulo']}\n  {f['explica']}\n")
    print(f"⚠ Historia: {f['historia']}")
    print(f"\nEmpezó: {datetime.now():%H:%M}. Tu turno: python verificar.py, y a diagnosticar.")


def sanar() -> None:
    """Deja todo como estaba: los archivos del respaldo, el índice completo y lo que corre, de nuevo con ellos."""
    from mundo.servicio import indexar

    devolver()
    indexar()
    if not vivo(PROM, "/-/ready"):
        compose("start", "prometheus", timeout=120)
    py("mundo/motores.py", "parar", "r2")
    py("mundo/motores.py", "arrancar", "r2")
    py("mundo/gateway.py", "arrancar")
    py("mundo/recargar.py", "prometheus")
    esperar_sano()


def esperar_sano(segundos: float = 300) -> bool:
    """Lo reiniciado tarda en volver a reportar: Prometheus lee cada 15 s y la sonda cada 60 s. Mira lo que ya midió
    Prometheus (sin hacer preguntas de prueba: la clave de la sonda tiene cuota de 5 por minuto)."""
    import time

    from mundo.comun import buzon, objetivos, prom

    t0 = time.time()
    while time.time() - t0 < segundos:
        try:
            up = all(t["health"] == "up" for t in objetivos())
            sonda = [float(x["value"][1]) for x in prom('probe_success{job="sonda-despacho"}')] == [1.0]
            if up and sonda and buzon()["latido"]["vivo"]:
                return True
        except OSError:
            pass
        time.sleep(10)
    return False


def cerrar(e: dict, falla: str, como: str) -> None:
    f = FALLAS[falla]
    if como != "Restaurada":  # arreglada o revelada: queda en taller/progreso.json con su tiempo, para tu tablero
        from taller.registro import anotar_falla

        anotar_falla(falla, e["inicio"], e.get("mostrada", False), rendido=como == "Revelada")
    minutos = (datetime.now(timezone.utc) - datetime.fromisoformat(e["inicio"])).total_seconds() / 60
    print(f"{como}: era «{falla}» · {f['titulo']} · {minutos:.0f} min\n  {f['explica']}")
    print("  restaurando (≈ 1 min)…")
    sanar()
    ESTADO_ROMPER.unlink()
    shutil.rmtree(RESPALDO, ignore_errors=True)
    malos = verificar()
    print("✓ listo para otra falla" if not malos else f"⚠ después de restaurar falla: {', '.join(malos)} (corre verificar.py; el latido tarda unos minutos en volver)")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--mostrar", action="store_true")
    ap.add_argument("--falla")
    g = ap.add_mutually_exclusive_group()
    g.add_argument("--verificar", action="store_true")
    g.add_argument("--revelar", action="store_true")
    g.add_argument("--restaurar", action="store_true")
    a = ap.parse_args()
    e = leer_json(ESTADO_ROMPER)
    if not (a.verificar or a.revelar or a.restaurar):
        return romper(a.mostrar, a.falla)
    falla = activa(e)
    if not falla:
        sys.exit("No hay ninguna falla activa.")
    if a.verificar:
        malos = verificar(silencio=False)
        if malos:
            sys.exit(f"\n✗ todavía no: {len(malos)} check(s) sin pasar")
        print()
        return cerrar(e, falla, "✓ arreglado")
    cerrar(e, falla, "Revelada" if a.revelar else "Restaurada")


if __name__ == "__main__":
    main()
