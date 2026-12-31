# /// script
# requires-python = ">=3.11"
# dependencies = ["prometheus-client==0.27.0", "fastapi==0.170.8", "uvicorn==0.58.0"]
# ///
"""Hoja rápida de Prometheus y Grafana.

Las consultas corren contra un Prometheus de verdad que trae un día de métricas de Alba con horas fijas (`datos.py`), y
siempre a la misma hora: por eso su resultado no cambia de una corrida a otra. Pide, en la Mac, `prometheus` y `promtool`
(`brew install prometheus`), jq y Docker (Alertmanager y Grafana). Usa los puertos 18040 a 18046 y borra lo suyo al terminar.

    uv run generar.py --mostrar        (las demás opciones están en tools/hoja_rapida.py)
"""

from __future__ import annotations

import atexit
import os
import shutil
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

AQUI = Path(__file__).resolve().parent
sys.path[:0] = [str(AQUI.parents[2] / "tools"), str(AQUI)]
sys.dont_write_bytecode = True

import datos  # noqa: E402
from hoja_rapida import PATH_LIMPIO, Hoja  # noqa: E402

ALERTMANAGER, GRAFANA = "prom/alertmanager:v0.35.1", "grafana/grafana:13.4.1"
PROCESOS: list[subprocess.Popen] = []

CONSULTA = r"""#!/bin/sh
# corre una consulta siempre a la misma hora y deja 4 decimales
promtool query instant --time=2026-11-03T12:00:00Z "$PROM" "$(cat "$1")" |
awk -F' => ' 'NF == 2 {n++; split($2, v, " "); x = sprintf("%.4f", v[1])
  sub(/\.?0+$/, "", x); print $1, "=>", x}
  END {if (!n) print "(vacío: ninguna serie)"}'
"""

PANEL = r"""#!/bin/sh
# le pide a Grafana la gráfica de las últimas N horas y enseña lo que Grafana le mandó a Prometheus
fin=1793707200000   # 2026-11-03 12:00 UTC, en milisegundos
jq -n --rawfile q "$1" --argjson fin $fin --argjson h "$2" '{from: ($fin - $h * 3600000 | tostring), to: ($fin | tostring),
  queries: [{refId: "A", datasource: {uid: "prom"}, expr: ($q | rtrimstr("\n")), range: true, maxDataPoints: 1000, intervalMs: ([15000, $h * 3600] | max)}]}' |
curl -s "$GRAFANA/api/ds/query" -H 'Content-Type: application/json' -d @- | jq -r '.results.A.frames[0].schema.meta.executedQueryString'
"""

SERVICIO_VIVO = '''
import time
from prometheus_client import Counter, start_http_server
pedidos = Counter("gateway_requests", "Requests atendidos", ["status"])
for status, n in (("200", 1840), ("422", 12), ("500", 3)):
    pedidos.labels(status=status).inc(n)
start_http_server(18041, addr="127.0.0.1")
while True:
    pedidos.labels(status="200").inc()
    pedidos.labels(status="500").inc(0.1)
    time.sleep(1)
'''

PROMETHEUS_VIVO = """\
global: {scrape_interval: 5s, evaluation_interval: 5s}
rule_files: [alertas.yml]
alerting:
  alertmanagers:
    - static_configs: [{targets: ["localhost:18042"]}]
scrape_configs:
  - job_name: prometheus
    static_configs: [{targets: ["localhost:18040"]}]
  - job_name: gateway
    static_configs: [{targets: ["localhost:18041"]}]
  - job_name: clasificador
    static_configs: [{targets: ["localhost:18043"]}]
"""

ALERTAS_VIVAS = """\
groups:
  - name: alba
    rules:
      - alert: ServicioCaido
        expr: up == 0
        for: 10s
        labels: {severity: page}
      - alert: GatewayConErrores
        expr: rate(gateway_requests_total{status="5.."}[1m]) > 0
        labels: {severity: page}
      - alert: ErroresPorStatus
        expr: gateway_requests_total / on(job) gateway_requests_total > 0.01
        labels: {severity: ticket}
"""

ALERTMANAGER_YML = """\
route:
  receiver: slack-ml
  group_by: [alertname, job]
receivers:
  - name: slack-ml
"""

ALERTA_CAIDO = """\
groups:
  - name: disponibilidad
    rules:
      - alert: ServicioCaido
        expr: up == 0
        for: 5m
        labels:
          severity: page
        annotations:
          summary: "{{ $labels.instance }} no contesta"
"""

REGLA_GRABADA = """\
groups:
  - name: gateway
    interval: 30s
    rules:
      - record: job:gateway_requests:rate5m
        expr: sum by (job) (rate(gateway_requests_total[5m]))
"""


def esperar(url: str, segundos: int = 60) -> None:
    for _ in range(segundos * 2):
        try:
            urllib.request.urlopen(url, timeout=2).read()
            return
        except OSError:
            time.sleep(0.5)
    raise SystemExit(f"no contestó {url}")


def apagar() -> None:
    for p in PROCESOS:
        p.terminate()
    for p in PROCESOS:
        p.wait(timeout=20)
    subprocess.run(["docker", "rm", "-f", "-v", "hoja-prom-alertmanager", "hoja-prom-grafana"], capture_output=True)


def crear_mundo(raiz: Path) -> None:
    """La carpeta de las tarjetas y, aparte, los servicios: Prometheus con sus datos, un gateway vivo y Alertmanager."""
    raiz.mkdir(parents=True)
    for nombre, texto in (("consulta", CONSULTA), ("panel", PANEL)):
        (raiz / nombre).write_text(texto, encoding="utf-8")
        (raiz / nombre).chmod(0o755)

    vivo = raiz.parent / "servicios"
    (vivo / "am").mkdir(parents=True)
    os.environ["AM_CONF"] = HOJA.entorno["AM_CONF"] = str(vivo / "am")
    (vivo / "am" / "alertmanager.yml").write_text(ALERTMANAGER_YML)
    (vivo / "prometheus.yml").write_text(PROMETHEUS_VIVO)
    (vivo / "alertas.yml").write_text(ALERTAS_VIVAS)
    (vivo / "gateway.py").write_text(SERVICIO_VIVO)
    print("· escribiendo un día de métricas y metiéndolas a Prometheus", flush=True)
    datos.escribir(vivo / "metricas.txt")
    subprocess.run(["promtool", "tsdb", "create-blocks-from", "openmetrics", "--max-block-duration=48h", "-q", "metricas.txt", "tsdb"],
                   cwd=vivo, check=True, stdout=subprocess.DEVNULL)
    (vivo / "metricas.txt").unlink()
    atexit.register(apagar)
    subprocess.run(["docker", "rm", "-f", "-v", "hoja-prom-alertmanager", "hoja-prom-grafana"], capture_output=True)
    subprocess.run(["docker", "run", "-d", "--rm", "--name", "hoja-prom-alertmanager", "-p", "127.0.0.1:18042:9093", "-v", f"{vivo / 'am'}:/etc/alertmanager",
                    ALERTMANAGER, "--config.file=/etc/alertmanager/alertmanager.yml", "--storage.path=/alertmanager"], check=True, stdout=subprocess.DEVNULL)
    esperar("http://127.0.0.1:18042/-/ready")
    silencio = {"cwd": vivo, "stdout": subprocess.DEVNULL, "stderr": subprocess.DEVNULL}
    PROCESOS.append(subprocess.Popen([sys.executable, "gateway.py"], **silencio))
    PROCESOS.append(subprocess.Popen(["prometheus", "--config.file=prometheus.yml", "--storage.tsdb.path=tsdb", "--storage.tsdb.retention.time=10y",
                                      "--web.listen-address=127.0.0.1:18040", "--web.enable-lifecycle"], **silencio))
    esperar("http://127.0.0.1:18040/-/ready")
    time.sleep(25)   # lo que tarda la alerta de un servicio caído en pasar de pending a firing


def primera(*orden: str) -> str:
    r = subprocess.run(orden, capture_output=True, text=True)
    return (r.stdout + r.stderr).splitlines()[0].split(" (")[0].strip()


def versiones() -> list[str]:
    import fastapi
    from importlib.metadata import version
    return [f"Prometheus y promtool {primera('promtool', '--version').split()[-1]} · Alertmanager {ALERTMANAGER.split(':v')[1]} (con amtool) · "
            f"Grafana {GRAFANA.split(':')[1]} · prometheus-client {version('prometheus-client')} · FastAPI {fastapi.__version__} · "
            f"Python {sys.version.split()[0]}"]


SECCIONES = [
    {
        "id": "metricas", "titulo": "Métricas: contar y medir en tu servicio", "corto": "Métricas", "color": "#1F5FAE",
        "que": "Una métrica es un número con nombre que tu servicio lleva en memoria. Hay tres tipos que se usan a diario: Counter, Gauge e Histogram.",
        "tarjetas": [
            {
                "titulo": "Contar algo que solo sube",
                "fn": "Counter",
                "py": """
                    from prometheus_client import CollectorRegistry, Counter, generate_latest

                    R = CollectorRegistry()
                    pedidos = Counter("gateway_requests", "Requests atendidos", registry=R)
                    pedidos.inc()
                    pedidos.inc(4)
                    print(generate_latest(R).decode())
                    """,
                "params": [("Counter", "un contador: solo sube, y vuelve a 0 cuando el proceso se reinicia"),
                           (".inc(4)", "suma 4; sin nada, suma 1"), ("_total", "el sufijo que la librería le pone al nombre de todo Counter"),
                           ("registry=R", "una lista aparte, para ver solo esta métrica; en tu servicio no se pone"),
                           ("_created", "a ti te salen además unas líneas _created, con la hora en que nació cada serie; aquí se apagan con PROMETHEUS_DISABLE_CREATED_SERIES=true")],
                "ojo": "El número crudo casi no dice nada: 5 desde que arrancó. Se lee con rate, en la pestaña PromQL.",
            },
            {
                "titulo": "Medir algo que sube y baja",
                "fn": "Gauge",
                "py": """
                    from prometheus_client import CollectorRegistry, Gauge, generate_latest

                    R = CollectorRegistry()
                    en_vuelo = Gauge("gateway_en_vuelo", "Requests en proceso", registry=R)
                    en_vuelo.inc()
                    en_vuelo.inc()
                    en_vuelo.dec()
                    print(generate_latest(R).decode())
                    """,
                "params": [("Gauge", "el valor de ahora: requests en proceso, cola, memoria, temperatura"),
                           (".inc() y .dec()", "suma y resta 1"), (".set(12)", "pone el valor directo"),
                           ("with en_vuelo.track_inprogress():", "sube al entrar y baja al salir, también si truena. Como decorador (@) de un async def no sirve: se queda en 0")],
                "ojo": "Prometheus solo ve el valor del momento en que lee: un pico entre dos lecturas no queda en ningún lado.",
            },
            {
                "titulo": "Repartir tiempos en cajones",
                "fn": "Histogram",
                "py": """
                    from prometheus_client import CollectorRegistry, Histogram, generate_latest

                    R = CollectorRegistry()
                    latencia = Histogram("gateway_latencia_seconds", "Latencia por request",
                                         buckets=(0.1, 0.2, 0.3), registry=R)
                    for segundos in (0.08, 0.15, 0.18, 0.9):
                        latencia.observe(segundos)
                    print(generate_latest(R).decode())
                    """,
                "params": [("buckets", "los bordes de los cajones, en segundos; +Inf se agrega solo"),
                           ("le", "less or equal: cuántas observaciones fueron menores o iguales a ese borde"),
                           ("_sum y _count", "la suma de todos los valores y cuántos fueron")],
                "ojo": "Los cajones son acumulados: le=\"0.3\" incluye a los de 0.1 y 0.2. Sin buckets usa los de fábrica, de 5 ms a 10 s, que rara vez traen el número de tu meta de latencia.",
            },
            {
                "titulo": "Partir una métrica con labels",
                "fn": "labels",
                "py": """
                    from prometheus_client import CollectorRegistry, Counter, generate_latest

                    R = CollectorRegistry()
                    pedidos = Counter("gateway_requests", "Requests atendidos", ["status"], registry=R)
                    for status in ("200", "422", "500"):
                        pedidos.labels(status=status)
                    pedidos.labels(status="200").inc()
                    print(generate_latest(R).decode())
                    """,
                "params": [("[\"status\"]", "los nombres de los labels (etiquetas), al crear la métrica"),
                           (".labels(status=\"200\")", "elige la serie: cada valor distinto es una serie, con su propia historia"),
                           ("el for", "crea las tres series en 0 desde el arranque")],
                "ojo": "Sin ese for, la serie de los 500 no existe hasta el primer error: la gráfica dice «No data» en vez de 0.",
            },
            {
                "titulo": "Contar también cuando algo truena",
                "fn": "finally",
                "archivo": "clasificar.py",
                "py": """
                    import time
                    from metricas import latencia, modelo, pedidos

                    def clasificar(foto):
                        inicio, status = time.perf_counter(), "500"
                        try:
                            clase = modelo(foto)
                            status = "200"
                            return clase
                        finally:
                            pedidos.labels(status=status).inc()
                            latencia.observe(time.perf_counter() - inicio)
                    """,
                "antes": """cat > metricas.py <<'FIN'
from prometheus_client import Counter, Histogram
pedidos = Counter("gateway_requests", "Requests atendidos", ["status"])
latencia = Histogram("gateway_latencia_seconds", "Latencia por request")
def modelo(foto):
    return {"bici.jpg": "Bicicletas"}[foto]
FIN
cat > prueba.py <<'FIN'
from prometheus_client import generate_latest
from clasificar import clasificar
for foto in ("bici.jpg", "rota.jpg"):
    try:
        print(foto, "->", clasificar(foto))
    except KeyError:
        print(foto, "-> KeyError")
print(generate_latest().decode())
FIN""",
                "correr": "python prueba.py | grep -e '->' -e '_total{status' -e '_count'",
                "params": [("status = \"500\"", "se empieza en error y se cambia a 200 al final: lo que truene a la mitad queda como 500"),
                           ("finally", "corre siempre, con return o con excepción"),
                           ("perf_counter()", "reloj para medir duraciones; time.time() puede brincar si se ajusta la hora"),
                           ("prueba.py", "clasifica una foto buena y una rota: las dos quedan contadas")],
                "ojo": "Si la métrica va después del trabajo y sin finally, los requests que truenan no se cuentan: la tasa de errores sale en 0.",
            },
            {
                "titulo": "Exponer /metrics en FastAPI",
                "fn": "generate_latest",
                "archivo": "app.py",
                "py": """
                    from fastapi import FastAPI, Response
                    from prometheus_client import CONTENT_TYPE_LATEST, generate_latest

                    app = FastAPI()

                    @app.get("/metrics", include_in_schema=False)
                    def metrics():
                        return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)
                    """,
                "antes": "printf 'from app import app\\nfrom prometheus_client import Counter\\nCounter(\"gateway_requests\", \"Requests atendidos\").inc(3)\\n' > servicio.py\nuvicorn servicio:app --port 18045 >/dev/null 2>&1 &\necho $! > pid\nfor i in $(seq 40); do curl -s localhost:18045/openapi.json >/dev/null && break; sleep 0.25; done",
                "correr": "curl -si localhost:18045/metrics | grep -e content-type -e gateway",
                "despues": "kill $(cat pid)",
                "params": [("generate_latest()", "el texto con todas las métricas del proceso; aquí, un contador que ya va en 3"),
                           ("CONTENT_TYPE_LATEST", "el tipo de contenido: desde Prometheus 3, uno que no conoce hace fallar la lectura"),
                           ("start_http_server(8001)", "para un script sin web: abre /metrics en un hilo aparte")],
                "ojo": "Con uvicorn --workers 4 son cuatro procesos, cada uno con su propia cuenta, y /metrics contesta con la de uno al azar. Usa un worker por contenedor, o el modo multiproceso (PROMETHEUS_MULTIPROC_DIR).",
            },
            {
                "titulo": "Revisar los nombres de tus métricas",
                "fn": "check metrics",
                "cmd": "python metricas.py | promtool check metrics",
                "antes": """cat > metricas.py <<'FIN'
from prometheus_client import CollectorRegistry, Counter, Gauge, generate_latest
R = CollectorRegistry()
Gauge("gateway_latencia_milliseconds", "Latencia de la última request", registry=R)
Gauge("gateway_errores_total", "", registry=R)
print(generate_latest(R).decode(), end="")
FIN""",
                "params": [("check metrics", "lee el texto de /metrics y marca lo que se sale de las reglas de nombres"),
                           ("metricas.py", "imprime dos Gauge mal nombrados: gateway_latencia_milliseconds y gateway_errores_total"),
                           ("con tu servicio", "curl -s localhost:8000/metrics | promtool check metrics"),
                           ("código 3", "así termina cuando encuentra algo: sirve para detener el CI (las pruebas que corren solas en cada cambio)")],
                "ojo": "La regla: unidad base al final (_seconds, _bytes) y _total solo en contadores. Cambiar el nombre después rompe gráficas y alertas.",
            },
        ],
    },
    {
        "id": "scrape", "titulo": "Scrape: que Prometheus te lea", "corto": "Scrape", "color": "#3D5AFE",
        "que": "Tu servicio no manda nada. Prometheus visita su /metrics cada cierto tiempo: a esa lectura se le dice scrape, y a cada dirección que visita, target.",
        "tarjetas": [
            {
                "titulo": "El prometheus.yml mínimo",
                "fn": "scrape_configs",
                "archivo": "prometheus.yml",
                "yaml": """
                    global:
                      scrape_interval: 15s
                      evaluation_interval: 15s
                    rule_files:
                      - alertas.yml
                    alerting:
                      alertmanagers:
                        - static_configs:
                            - targets: ["alertmanager:9093"]
                    scrape_configs:
                      - job_name: gateway
                        static_configs:
                          - targets: ["gateway:8000"]
                    """,
                "antes": f"cat > alertas.yml <<'FIN'\n{ALERTA_CAIDO}FIN",
                "correr": "promtool check config prometheus.yml",
                "params": [("scrape_interval", "cada cuánto lee; si no lo escribes es 1m, no 15s"),
                           ("evaluation_interval", "cada cuánto calcula las reglas y las alertas"),
                           ("alerting", "a qué Alertmanager (el programa que manda los avisos) le pasa las alertas; sin esto no le llegan a nadie"),
                           ("targets", "host:puerto, sin http:// ni ruta; la ruta es metrics_path (/metrics si no dices otra)"),
                           ("para arrancarlo", "prometheus --config.file=prometheus.yml; en la imagen prom/prometheus el archivo va en /etc/prometheus/prometheus.yml")],
                "ojo": "check config no visita a nadie: revisa la forma y que existan los archivos de reglas. Que el target conteste se ve con up.",
            },
            {
                "titulo": "¿Qué targets contestan?",
                "fn": "up",
                "archivo": "up.promql",
                "promql": "up",
                "correr": "./consulta up.promql",
                "params": [("up", "la escribe Prometheus después de cada scrape: 1 si pudo leer, 0 si no"),
                           ("job", "el job_name de la configuración"), ("instance", "el host:puerto que visitó"),
                           ("./consulta", "un atajo de esta hoja: corre lo que hay en el archivo. Tú pega la consulta en http://localhost:9090, en Query, o usa promtool query instant \"$PROM\" 'up'")],
                "ojo": "Si tu servicio ni siquiera sale en la lista, Prometheus no sabe que existe: falta en scrape_configs. Eso no da ningún error.",
            },
            {
                "titulo": "Cambiar la configuración sin reiniciar",
                "fn": "/-/reload",
                "cmd": "curl -s -w '%{http_code}\\n' -X POST \"$PROM/-/reload\"\npromtool query instant \"$PROM\" prometheus_config_last_reload_successful",
                "params": [("-X POST", "la recarga es un POST; solo funciona si Prometheus arrancó con --web.enable-lifecycle"),
                           ("last_reload_successful", "1 si la última recarga salió bien, 0 si no; existe solo si Prometheus se lee a sí mismo (un job con localhost:9090)"),
                           ("kill -HUP", "lo mismo, con una señal al proceso; no pide esa opción"),
                           ("$PROM", "la dirección de tu Prometheus, casi siempre http://localhost:9090")],
                "ojo": "Con un error en el archivo nuevo, el POST contesta 500 y dice la línea, pero Prometheus sigue trabajando con la configuración anterior. Con kill -HUP el error solo queda en su log.",
            },
        ],
    },
    {
        "id": "promql", "titulo": "PromQL: preguntarle a los datos", "corto": "PromQL", "color": "#8E5BE6",
        "que": "PromQL es el lenguaje de consultas de Prometheus. Casi todo empieza igual: eliges series, les sacas el rate y las sumas. Pega cada consulta en http://localhost:9090, en Query, o en Grafana: ./consulta solo la corre desde un archivo.",
        "tarjetas": [
            {
                "titulo": "Elegir series con un filtro",
                "fn": "=~",
                "archivo": "errores.promql",
                "promql": "gateway_requests_total{status=~\"5..\"}",
                "correr": "./consulta errores.promql",
                "params": [("{…}", "filtros por label; sin llaves salen todas las series de la métrica"),
                           ("=~", "cumple una regex (patrón de texto): aquí, un 5 y dos caracteres más"),
                           ("= y !=", "igual y distinto, texto exacto"), ("!~", "no cumple la regex")],
                "ojo": "La regex tiene que cubrir el valor completo: \"5\" solo no encuentra 500. Lo que sale es el conteo desde que arrancó cada proceso.",
            },
            {
                "titulo": "Requests por segundo",
                "fn": "rate",
                "archivo": "velocidad.promql",
                "promql": "rate(gateway_requests_total{status=\"200\"}[5m])",
                "correr": "./consulta velocidad.promql",
                "params": [("rate", "cuánto subió el contador por segundo, en promedio, en la ventana"),
                           ("[5m]", "la ventana: los últimos 5 minutos de lecturas"),
                           ("reinicios", "si el contador vuelve a 0, rate lo nota y no lo cuenta como bajada")],
                "ojo": "Solo para contadores. Y la ventana debe traer al menos 4 lecturas: con scrape de 15 s, [1m] o más.",
            },
            {
                "titulo": "Juntar todas las copias del servicio",
                "fn": "sum by",
                "archivo": "por-status.promql",
                "promql": "sum by (status) (\n  rate(gateway_requests_total[5m])\n)",
                "correr": "./consulta por-status.promql",
                "params": [("sum by (status)", "suma y deja solo ese label: una línea por status"),
                           ("sum(…)", "sin by, un solo número para todo"),
                           ("sum without (instance)", "al revés: quita ese label y deja los demás")],
                "ojo": "Siempre rate adentro y sum afuera. Al revés, el reinicio de una copia inventa un pico (Trampas, tarjeta 1).",
            },
            {
                "titulo": "Cuántos en la última hora",
                "fn": "increase",
                "archivo": "ultima-hora.promql",
                "promql": "sum by (status) (\n  increase(gateway_requests_total[1h])\n)",
                "correr": "./consulta ultima-hora.promql",
                "params": [("increase", "cuánto subió el contador en toda la ventana: es rate por los segundos que dura"),
                           ("[1h]", "la última hora")],
                "ojo": "Es un estimado: completa los bordes de la ventana, y por eso puede dar decimales aunque cuentes cosas enteras. Para facturar, cuenta en la base de datos.",
            },
            {
                "titulo": "Porcentaje de errores",
                "fn": "/",
                "archivo": "tasa-errores.promql",
                "promql": "100 *\n  sum(rate(gateway_requests_total{status=~\"5..\"}[5m]))\n/\n  sum(rate(gateway_requests_total[5m]))",
                "correr": "./consulta tasa-errores.promql",
                "params": [("arriba", "errores por segundo"), ("abajo", "todos los requests por segundo"),
                           ("/", "divide las series que tienen los mismos labels; aquí ninguna trae, por el sum")],
                "ojo": "Agrega igual de los dos lados: si un lado conserva un label y el otro no, no hay pareja y sale vacío (Trampas, tarjeta 8).",
            },
            {
                "titulo": "Los más altos",
                "fn": "topk",
                "archivo": "mas-altos.promql",
                "promql": "topk(2,\n  sum by (categoria) (rate(modelo_predicciones_total[5m]))\n)",
                "correr": "./consulta mas-altos.promql",
                "params": [("topk(2, …)", "las 2 series con el valor más alto, con sus labels"), ("bottomk", "las más bajas"),
                           ("… > 1", "otra forma de recortar: una comparación deja solo las series que la cumplen")],
                "ojo": "En una gráfica, topk se calcula de nuevo en cada punto: pueden salir más de 2 líneas. Queda mejor en una tabla.",
            },
            {
                "titulo": "Promedio y máximo de un gauge",
                "fn": "max_over_time",
                "archivo": "en-vuelo.promql",
                "promql": "max_over_time(gateway_en_vuelo[1h])",
                "correr": "./consulta en-vuelo.promql",
                "params": [("max_over_time", "el valor más alto que se leyó en la ventana"),
                           ("avg_over_time", "el promedio"), ("min_over_time", "el más bajo"),
                           ("offset 1d", "después de la ventana, la mueve un día atrás: [1h] offset 1d")],
                "ojo": "sum y max juntan series distintas en un instante; las _over_time juntan las lecturas de una misma serie en el tiempo.",
            },
        ],
    },
    {
        "id": "histogramas", "titulo": "Histogramas y percentiles", "corto": "Percentiles", "color": "#0C7A5B",
        "que": "El promedio esconde a quien espera mucho. Un percentil no: p99 = 0.68 s quiere decir que 99 de cada 100 requests tardaron 0.68 s o menos.",
        "tarjetas": [
            {
                "titulo": "Ver los cajones",
                "fn": "le",
                "archivo": "cajones.promql",
                "promql": "sum by (le) (\n  increase(gateway_latencia_seconds_bucket[5m])\n)",
                "correr": "./consulta cajones.promql | sort -t '\"' -k 2 -g",
                "params": [("_bucket", "una serie por cajón"), ("le", "el borde: cuántos tardaron eso o menos, en segundos"),
                           ("+Inf", "todos"), ("| sort …", "solo acomoda los renglones por borde")],
                "ojo": "Son acumulados: entre 0.3 y 0.5 s cayó la resta de esos dos renglones, no el número de 0.5.",
            },
            {
                "titulo": "El p99 de todo el servicio",
                "fn": "histogram_quantile",
                "archivo": "p99.promql",
                "promql": "histogram_quantile(0.99,\n  sum by (le) (rate(gateway_latencia_seconds_bucket[5m]))\n)",
                "correr": "./consulta p99.promql",
                "params": [("0.99", "el percentil, de 0 a 1: 0.5 es la mediana"), ("sum by (le)", "junta las copias del servicio y conserva los cajones"),
                           ("rate", "solo lo de los últimos 5 minutos, no desde que arrancó")],
                "ojo": "Es un estimado: sabe que cayó en el cajón de 0.5 a 1 s, no en qué punto. Si cae en +Inf devuelve el último borde con número, aquí 2.5: aunque tarden 20 s, verás 2.5.",
            },
            {
                "titulo": "El p99 de cada copia",
                "fn": "instance",
                "archivo": "p99-instancia.promql",
                "promql": "histogram_quantile(0.99,\n  sum by (le, instance) (\n    rate(gateway_latencia_seconds_bucket[5m])\n  )\n)",
                "correr": "./consulta p99-instancia.promql",
                "params": [("by (le, instance)", "un percentil por cada valor de instance; le siempre se queda"),
                           ("otros cortes", "modelo, ruta o región, si la métrica trae ese label")],
                "ojo": "Aquí se ve quién es el lento: gateway-2. En el p99 de todo el servicio eso no se nota.",
            },
            {
                "titulo": "El promedio",
                "fn": "_sum",
                "archivo": "promedio.promql",
                "promql": "sum(rate(gateway_latencia_seconds_sum[5m]))\n/\nsum(rate(gateway_latencia_seconds_count[5m]))",
                "correr": "./consulta promedio.promql",
                "params": [("_sum", "segundos acumulados"), ("_count", "requests observados"), ("la división", "segundos por request")],
                "ojo": "El promedio sale de unos 100 ms mientras el p99 pasa de 600 ms: por eso una meta de latencia no se pone sobre el promedio.",
            },
            {
                "titulo": "Qué parte tardó 300 ms o menos",
                "fn": "le=\"0.3\"",
                "archivo": "bajo-300ms.promql",
                "promql": "sum(rate(gateway_latencia_seconds_bucket{le=\"0.3\"}[5m]))\n/\nsum(rate(gateway_latencia_seconds_count[5m]))",
                "correr": "./consulta bajo-300ms.promql",
                "params": [("le=\"0.3\"", "el cajón de 300 ms o menos"), ("_count", "todos"), ("resultado", "de 0 a 1: la fracción que cumplió"),
                           ("un borde entero", "lleva decimal: le=\"1.0\". Desde Prometheus 3, le=\"1\" no encuentra nada")],
                "ojo": "Es exacto, sin estimar, pero solo si 0.3 es uno de tus buckets. Pon tu meta como borde al crear el Histogram.",
            },
        ],
    },
    {
        "id": "modelo", "titulo": "Vigilar un modelo", "corto": "Modelo", "color": "#B4237A",
        "que": "Un modelo puede contestar rápido, sin errores, y equivocarse. Estas métricas avisan que algo cambió aunque todavía no tengas la respuesta correcta.",
        "tarjetas": [
            {
                "titulo": "Registrar cada predicción",
                "fn": "observe",
                "py": """
                    from prometheus_client import CollectorRegistry, Counter, Histogram, generate_latest

                    R = CollectorRegistry()
                    predicciones = Counter("modelo_predicciones", "Clases", ["modelo", "categoria"], registry=R)
                    confianza = Histogram("modelo_confianza", "De 0 a 1", ["modelo"],
                                          buckets=(0.5, 0.7, 0.8, 0.9, 1.0), registry=R)

                    for categoria, p in (("Bicicletas", 0.97), ("Celulares", 0.45), ("Celulares", 0.88)):
                        predicciones.labels("v4", categoria).inc()
                        confianza.labels("v4").observe(p)
                    lineas = generate_latest(R).decode().splitlines()
                    print(*[l for l in lineas if "_total{" in l or 'le="0.5"' in l], sep="\\n")
                    """,
                "params": [("modelo", "la versión que contestó: sin ella no puedes comparar v3 con v4"),
                           ("categoria", "son 4 clases: 4 series por versión"),
                           ("buckets", "de 0 a 1: los de fábrica son para segundos"),
                           ("lo impreso", "solo tres líneas de todas: 1 Bicicletas, 2 Celulares y 1 predicción con confianza de 0.5 o menos")],
                "ojo": "El id de la publicación no va como label: va en el log. En una métrica sería una serie nueva por cada foto.",
            },
            {
                "titulo": "Qué parte se lleva cada clase",
                "fn": "group_left",
                "archivo": "por-clase.promql",
                "promql": "sum by (categoria) (rate(modelo_predicciones_total[1h]))\n/ ignoring(categoria) group_left\nsum(rate(modelo_predicciones_total[1h]))",
                "correr": "./consulta por-clase.promql",
                "params": [("ignoring(categoria)", "empareja sin fijarse en ese label, que solo existe de un lado"),
                           ("group_left", "varias series de la izquierda usan la misma de la derecha: el total")],
                "ojo": "Una clase que cae a casi 0 o que se come a las demás es la señal más barata de que algo se rompió: el modelo, las fotos o el código que las prepara.",
            },
            {
                "titulo": "¿Cambió contra ayer?",
                "fn": "offset",
                "archivo": "cambio.promql",
                "promql": """
                    (
                      sum by (categoria) (rate(modelo_predicciones_total[1h]))
                      / ignoring(categoria) group_left sum(rate(modelo_predicciones_total[1h]))
                    ) - (
                      sum by (categoria) (rate(modelo_predicciones_total[1h] offset 1d))
                      / ignoring(categoria) group_left sum(rate(modelo_predicciones_total[1h] offset 1d))
                    )
                    """,
                "correr": "./consulta cambio.promql",
                "params": [("offset 1d", "la misma cuenta, un día atrás; va pegado a la ventana"), ("resultado", "0.2 = esa clase subió 20 puntos"),
                           ("offset 1w", "la semana pasada, si el tráfico cambia entre semana y fin de semana")],
                "ojo": "Drift es que los datos se vayan pareciendo menos a los de antes. Esto dice que cambió, no que esté mal: puede ser una venta de celulares. Revisa fotos reales antes de reentrenar.",
            },
            {
                "titulo": "Comparar la confianza de v3 y v4",
                "fn": "modelo",
                "archivo": "poca-confianza.promql",
                "promql": "sum by (modelo) (rate(modelo_confianza_bucket{le=\"0.5\"}[1h]))\n/\nsum by (modelo) (rate(modelo_confianza_count[1h]))",
                "correr": "./consulta poca-confianza.promql",
                "params": [("le=\"0.5\"", "predicciones con confianza de 0.5 o menos"), ("by (modelo)", "igual arriba y abajo: cada versión contra su propio total")],
                "ojo": "Compara tasas, no conteos: v4 recibe menos tráfico. Y la confianza no es acierto: un modelo puede estar muy seguro y equivocado.",
            },
            {
                "titulo": "Memoria de la GPU",
                "fn": "DCGM_FI_DEV_FB_USED",
                "archivo": "gpu.promql",
                "promql": "DCGM_FI_DEV_FB_USED\n/\n(DCGM_FI_DEV_FB_USED + DCGM_FI_DEV_FB_FREE)",
                "correr": "./consulta gpu.promql",
                "params": [("DCGM_…", "las publica dcgm-exporter, el programa de NVIDIA que expone sus GPU en el puerto 9400"),
                           ("FB_USED y FB_FREE", "memoria usada y libre, en MiB"),
                           ("DCGM_FI_DEV_GPU_UTIL", "% del tiempo con algo corriendo en la GPU"),
                           ("DCGM_FI_DEV_GPU_TEMP", "temperatura, en °C")],
                "ojo": "Falta nodo-gpu-2: su exporter no contesta desde las 11:45, y no sale en 0, sale ausente. GPU_UTIL en 100 tampoco quiere decir que la aproveches bien.",
            },
        ],
    },
    {
        "id": "reglas", "titulo": "Reglas, alertas y Alertmanager", "corto": "Alertas", "color": "#8F6210",
        "que": "Prometheus calcula las reglas y decide si una alerta dispara. Alertmanager recibe las que dispararon, las agrupa y avisa a quien toca.",
        "tarjetas": [
            {
                "titulo": "Guardar una consulta cara como serie nueva",
                "fn": "record",
                "archivo": "reglas.yml",
                "yaml": REGLA_GRABADA,
                "correr": "promtool check rules reglas.yml",
                "params": [("record", "recording rule: corre la consulta cada interval y guarda el resultado con ese nombre"),
                           ("job:…:rate5m", "la costumbre para nombrarlas: labels que quedan, métrica y operación"),
                           ("interval", "si falta, el evaluation_interval general")],
                "ojo": "Empieza a guardar desde que la cargas: la gráfica de la semana pasada sale vacía. promtool tsdb create-blocks-from rules rellena la historia.",
            },
            {
                "titulo": "Una alerta que espera antes de sonar",
                "fn": "for",
                "archivo": "alertas.yml",
                "yaml": ALERTA_CAIDO,
                "correr": "promtool check rules alertas.yml",
                "params": [("expr", "cada serie que devuelve es una alerta"),
                           ("for", "cuánto tiene que durar; mientras tanto está en pending y no avisa. Después pasa a firing"),
                           ("labels", "deciden a quién le llega. En esta hoja, page es «despierta a alguien» y ticket, «míralo mañana»"), ("annotations", "el texto para la persona; acepta $labels y $value")],
                "ojo": "Con for, una sola evaluación sin resultado regresa la cuenta a 0. keep_firing_for hace lo contrario: la mantiene sonando un rato después de que se arregla.",
            },
            {
                "titulo": "Probar una alerta sin tirar nada",
                "fn": "test rules",
                "archivo": "prueba.yml",
                "yaml": """
                    rule_files: [alertas.yml]
                    evaluation_interval: 1m
                    tests:
                      - interval: 1m
                        input_series:
                          - series: 'up{job="gateway", instance="gateway-2:8000"}'
                            values: '1 1 0x10'
                        alert_rule_test:
                          - eval_time: 4m
                            alertname: ServicioCaido
                            exp_alerts: []
                          - eval_time: 8m
                            alertname: ServicioCaido
                            exp_alerts:
                              - exp_labels: {severity: page, job: gateway, instance: "gateway-2:8000"}
                                exp_annotations: {summary: "gateway-2:8000 no contesta"}
                    """,
                "antes": f"cat > alertas.yml <<'FIN'\n{ALERTA_CAIDO}FIN",
                "correr": "promtool test rules prueba.yml",
                "params": [("values", "una lectura por interval: 1, 1 y luego 0 once veces (0x10 = el 0 y 10 repeticiones)"),
                           ("exp_alerts: []", "a los 4 minutos no debe sonar: el for de 5m no se cumple"),
                           ("exp_labels", "la alerta completa que esperas, sin alertname"),
                           ("exp_annotations", "si la regla tiene annotations, van aquí o la prueba falla")],
                "ojo": "Corre esto en CI junto con check rules: una alerta mal escrita no da error en producción, solo no suena.",
            },
            {
                "titulo": "A quién le llega cada alerta",
                "fn": "routes",
                "archivo": "alertmanager.yml",
                "yaml": """
                    route:
                      receiver: slack-ml
                      group_by: [alertname, job]
                      group_wait: 30s
                      group_interval: 5m
                      repeat_interval: 4h
                      routes:
                        - matchers: ['severity="page"']
                          receiver: guardia
                    receivers:
                      - name: guardia
                        pagerduty_configs:
                          - routing_key_file: /etc/alertmanager/pagerduty
                      - name: slack-ml
                        slack_configs:
                          - {api_url_file: /etc/alertmanager/slack, channel: '#ml', send_resolved: true}
                    """,
                "correr": "amtool check-config alertmanager.yml",
                "params": [("receiver", "el destino si ninguna ruta de adentro acepta la alerta. guardia usa PagerDuty, un servicio que le llama por teléfono a alguien"),
                           ("group_by", "las que comparten esos labels salen en un solo mensaje"),
                           ("group_wait", "cuánto junta antes del primer aviso"),
                           ("group_interval", "cada cuánto avisa si el grupo cambió"),
                           ("repeat_interval", "cada cuánto insiste si todo sigue igual")],
                "ojo": "En Slack y en email, send_resolved viene apagado: sin escribirlo, nadie se entera de que ya se arregló.",
            },
            {
                "titulo": "Preguntar la ruta sin mandar nada",
                "fn": "routes test",
                "cmd": "amtool config routes test --config.file=alertmanager.yml --tree \\\n  alertname=ServicioCaido severity=page",
                "antes": """cat > alertmanager.yml <<'FIN'
route:
  receiver: slack-ml
  routes:
    - matchers: ['severity="page"']
      receiver: guardia
receivers:
  - name: guardia
  - name: slack-ml
FIN""",
                "params": [("nombre=valor", "los labels de la alerta que imaginas"), ("--tree", "dibuja el camino que tomó"),
                           ("--verify.receivers=guardia", "falla si el destino no es ese: sirve para CI"),
                           ("amtool", "la herramienta de Alertmanager; viene en su imagen: docker exec tu-contenedor amtool … El archivo es el de la tarjeta 4, resumido")],
                "ojo": "Gana la primera ruta que cumple y ahí se detiene, salvo que tenga continue: true. El orden de routes importa.",
            },
            {
                "titulo": "Callar una alerta durante un mantenimiento",
                "fn": "silence add",
                "cmd": "amtool silence add job=clasificador --duration=1h --author=guardia \\\n  --comment='cambio de disco' --alertmanager.url=$AM\namtool silence query --alertmanager.url=$AM",
                "despues": "amtool silence expire $(amtool silence query -q --alertmanager.url=$AM) --alertmanager.url=$AM",
                "params": [("job=clasificador", "qué callar: todas las alertas con ese label"), ("--duration", "cuánto; 1h si no lo dices"),
                           ("--comment", "obligatorio: por qué"), ("silence expire ID", "lo quita antes de tiempo"),
                           ("$AM", "la dirección de Alertmanager, casi siempre http://localhost:9093")],
                "ojo": "La alerta sigue en firing en Prometheus: solo no avisa. Un silencio largo «por si acaso» tapa la siguiente falla de verdad.",
            },
            {
                "titulo": "Si ya sonó lo grave, callar lo demás",
                "fn": "inhibit_rules",
                "archivo": "alertmanager.yml",
                "yaml": """
                    route:
                      receiver: slack-ml
                    receivers:
                      - name: slack-ml
                    inhibit_rules:
                      - source_matchers: ['alertname="ServicioCaido"']
                        target_matchers: ['severity="ticket"']
                        equal: [job]
                    """,
                "antes": "cp \"$AM_CONF/alertmanager.yml\" antes.yml\nalertmanager-con alertmanager.yml\namtool alert add alertname=ServicioCaido job=gateway severity=page --alertmanager.url=$AM\namtool alert add alertname=GatewayLento job=gateway severity=ticket --alertmanager.url=$AM\nsleep 2",
                "despues": "alertmanager-con antes.yml",
                "correr": "amtool alert query job=gateway -o simple --alertmanager.url=$AM\necho '--- inhibidas'\namtool alert query job=gateway -i -o simple --alertmanager.url=$AM",
                "params": [("source_matchers", "la alerta que manda"), ("target_matchers", "las que se callan mientras tanto"),
                           ("equal", "solo si comparten ese label: que se caiga un job no calla a otro"),
                           ("-i", "enseña las inhibidas: las que calló esta regla. Antes se mandaron dos alertas de prueba, una page y una ticket")],
                "ojo": "Si a las dos alertas les falta el label de equal, cuentan como iguales y se calla de más.",
            },
        ],
    },
    {
        "id": "grafana", "titulo": "Grafana: verlo en una pantalla", "corto": "Grafana", "color": "#0E7490",
        "que": "Grafana no guarda métricas: le manda PromQL a Prometheus y dibuja la respuesta. La conexión (datasource) y los tableros de gráficas (dashboards) van en archivos, para tenerlos en git.",
        "tarjetas": [
            {
                "titulo": "Conectar Prometheus por archivo",
                "fn": "datasources",
                "archivo": "grafana/datasources/prometheus.yml",
                "yaml": """
                    apiVersion: 1
                    datasources:
                      - name: Prometheus
                        type: prometheus
                        uid: prom
                        access: proxy
                        url: http://host.docker.internal:18040
                        isDefault: true
                        jsonData:
                          timeInterval: 15s
                    """,
                "antes": "grafana-arriba",
                "correr": "curl -s \"$GRAFANA/api/datasources\" | jq -c '.[] | {name, uid, url, jsonData}'\ncurl -s \"$GRAFANA/api/datasources/uid/prom/health\" | jq -r .message",
                "despues": "docker rm -f hoja-prom-grafana",
                "params": [("la carpeta", "en el contenedor es /etc/grafana/provisioning/datasources; se lee al arrancar"),
                           ("url", "Prometheus visto desde Grafana: en Docker Compose, http://prometheus:9090"),
                           ("uid", "el nombre fijo con que lo usan los dashboards"),
                           ("timeInterval", "el scrape_interval de tu Prometheus: de ahí sale $__rate_interval"),
                           ("curl", "este Grafana no pide contraseña; al tuyo dale -u usuario:contraseña")],
                "ojo": "url: http://localhost:9090 desde un contenedor apunta al propio Grafana: «connection refused».",
            },
            {
                "titulo": "Un dashboard en git",
                "fn": "providers",
                "archivo": "grafana/dashboards/alba.yml",
                "yaml": """
                    apiVersion: 1
                    providers:
                      - name: alba
                        type: file
                        folder: Alba
                        allowUiUpdates: false
                        options:
                          path: /etc/grafana/provisioning/dashboards
                    """,
                "antes": """cat > grafana/dashboards/gateway.json <<'FIN'
{"uid": "gateway", "title": "Gateway", "schemaVersion": 41, "time": {"from": "now-6h", "to": "now"},
 "panels": [{"id": 1, "type": "timeseries", "title": "Requests por segundo", "gridPos": {"x": 0, "y": 0, "w": 12, "h": 8},
  "datasource": {"type": "prometheus", "uid": "prom"}, "fieldConfig": {"defaults": {"unit": "reqps"}, "overrides": []},
  "targets": [{"refId": "A", "expr": "sum by (status) (rate(gateway_requests_total[$__rate_interval]))", "legendFormat": "{{status}}"}]}]}
FIN
grafana-arriba""",
                "correr": "jq -c '.panels[] | {title, expr: .targets[0].expr}' grafana/dashboards/gateway.json\ncurl -s \"$GRAFANA/api/search?type=dash-db\" | jq -c '.[] | {title, folderTitle, url}'",
                "despues": "docker rm -f hoja-prom-grafana",
                "params": [("path", "la carpeta con los JSON; aquí uno, gateway.json"),
                           ("el JSON", "ármalo en la pantalla, bájalo con Export → Export as code (modelo Classic) y súbelo a git"),
                           ("allowUiUpdates: false", "no deja guardar cambios desde la pantalla: entran por git"),
                           ("folder", "la carpeta donde aparecen en Grafana")],
                "ojo": "El JSON pide el datasource por su uid. Si en otro Grafana ese uid no existe, el dashboard abre con todas las gráficas en error.",
            },
            {
                "titulo": "La ventana que se ajusta al zoom",
                "fn": "$__rate_interval",
                "archivo": "panel.promql",
                "promql": "rate(gateway_requests_total[$__rate_interval])",
                "antes": """mkdir -p grafana/datasources
cat > grafana/datasources/prometheus.yml <<'FIN'
apiVersion: 1
datasources:
  - {name: Prometheus, type: prometheus, uid: prom, access: proxy, url: "http://host.docker.internal:18040", jsonData: {timeInterval: 15s}}
FIN
grafana-arriba""",
                "correr": "./panel panel.promql 1      # la última hora\n./panel panel.promql 168    # los últimos 7 días",
                "despues": "docker rm -f hoja-prom-grafana",
                "params": [("$__rate_interval", "Grafana lo cambia por una ventana que nunca baja de 4 lecturas"),
                           ("Step", "cada cuánto pide un punto: con más días, puntos más separados"),
                           ("./panel", "un atajo de esta hoja: enseña lo que Grafana le mandó a Prometheus. En la pantalla: menú de la gráfica → Inspect → Query")],
                "ojo": "Con [1m] fijo y 7 días en pantalla, cada punto mira solo su último minuto: lo de en medio no se ve. En las reglas de Prometheus esta variable no existe: ahí va fija, [5m].",
            },
            {
                "titulo": "Un menú para elegir la versión",
                "fn": "label_values",
                "archivo": "variable.json",
                "json": """
                    {
                      "name": "modelo",
                      "type": "query",
                      "query": "label_values(modelo_confianza_count, modelo)",
                      "multi": true,
                      "includeAll": true
                    }
                    """,
                "correr": "curl -sG \"$PROM/api/v1/label/modelo/values\" \\\n  -d 'match[]=modelo_confianza_count' | jq -c .data",
                "params": [("label_values(métrica, label)", "los valores que existen: eso trae el menú. La salida es lo que Prometheus le contesta a Grafana"),
                           ("en el JSON", "va en templating.list del dashboard"),
                           ("en la consulta", "modelo_confianza_count{modelo=~\"$modelo\"}"), ("multi", "deja elegir varias")],
                "ojo": "Con varias elegidas, Grafana las une así: (v3|v4). Con = en vez de =~ no encuentra nada, y la gráfica sale vacía sin error.",
            },
        ],
    },
    {
        "id": "slos", "titulo": "SLOs: cuánto puedes fallar", "corto": "SLOs", "color": "#6150D9",
        "que": "Un SLO es la meta que prometes: «99.9 % de los requests, sin error, en 30 días». Lo que sobra hasta 100 es tu presupuesto de errores.",
        "tarjetas": [
            {
                "titulo": "Cuánto es 99.9 % en minutos",
                "fn": "slo",
                "py": """
                    minutos = 30 * 24 * 60
                    for slo in (99, 99.5, 99.9, 99.99):
                        print(f"{slo:>5} %  {minutos * (100 - slo) / 100:6.1f} min caído al mes")
                    """,
                "params": [("SLI", "lo que mides: la fracción de requests buenos"), ("SLO", "la meta para ese número en un periodo"),
                           ("error budget", "el presupuesto de errores: 100 − SLO")],
                "ojo": "Cada nueve de más deja diez veces menos margen, y cuesta. Elige el que tus usuarios notan, no el más bonito.",
            },
            {
                "titulo": "Qué tan rápido gastas el presupuesto",
                "fn": "0.001",
                "archivo": "burn.promql",
                "promql": """
                    # burn rate con un SLO de 99.9 %: el presupuesto es 0.001
                    sum(rate(gateway_requests_total{status=~"5.."}[1h]))
                    / sum(rate(gateway_requests_total{status!~"4.."}[1h]))
                    / 0.001
                    """,
                "correr": "./consulta burn.promql",
                "params": [("burn rate", "1 = lo gastas justo en los 30 días; 10 = en 3 días"),
                           ("0.001", "1 − 0.999, el presupuesto"),
                           ("status!~\"4..\"", "fuera los errores de quien llama, como una foto dañada: no son falla tuya")],
                "ojo": "Un error que parece chico quema rápido: con 1.6 % de errores en una hora, el presupuesto del mes dura menos de 2 días.",
            },
            {
                "titulo": "La alerta por burn rate, con dos ventanas",
                "fn": "14.4",
                "archivo": "slo.yml",
                "yaml": """
                    groups:
                      - name: slo-gateway
                        rules:
                          - record: gateway:errores:ratio_rate5m
                            expr: sum(rate(gateway_requests_total{status=~"5.."}[5m])) / sum(rate(gateway_requests_total{status!~"4.."}[5m]))
                          - record: gateway:errores:ratio_rate1h
                            expr: sum(rate(gateway_requests_total{status=~"5.."}[1h])) / sum(rate(gateway_requests_total{status!~"4.."}[1h]))
                          - alert: GatewayQuemaPresupuesto
                            expr: |
                              gateway:errores:ratio_rate1h > (14.4 * 0.001)
                              and
                              gateway:errores:ratio_rate5m > (14.4 * 0.001)
                            labels: {severity: page}
                    """,
                "antes": """cat > prueba-slo.yml <<'FIN'
rule_files: [slo.yml]
evaluation_interval: 1m
tests:
  - interval: 1m
    input_series:
      - {series: 'gateway_requests_total{status="200"}', values: '0+980x120'}
      - {series: 'gateway_requests_total{status="500"}', values: '0+20x60 1200x60'}
    alert_rule_test:
      - {eval_time: 60m, alertname: GatewayQuemaPresupuesto, exp_alerts: [{exp_labels: {severity: page}}]}
      - {eval_time: 70m, alertname: GatewayQuemaPresupuesto, exp_alerts: []}
FIN""",
                "correr": "promtool check rules slo.yml\npromtool test rules prueba-slo.yml",
                "params": [("14.4", "a ese ritmo, en una hora se va el 2 % del presupuesto de 30 días"),
                           ("ventana de 1h", "que sea en serio, no un pico"), ("ventana de 5m", "que siga pasando ahora: al arreglarse, la alerta se quita pronto"),
                           ("prueba-slo.yml", "2 % de errores por una hora: suena; 10 minutos después de arreglarse: ya no")],
                "ojo": "No lleva for: las dos ventanas ya filtran los picos. Para un gasto más lento agrega otra alerta igual, con 6 en vez de 14.4 y ventanas de 6 h y 30 min.",
            },
            {
                "titulo": "Cuánto presupuesto te queda",
                "fn": "increase",
                "archivo": "queda.promql",
                "promql": """
                    1 - (
                      sum(increase(gateway_requests_total{status=~"5.."}[1d]))
                      / sum(increase(gateway_requests_total{status!~"4.."}[1d]))
                    ) / 0.001
                    """,
                "correr": "./consulta queda.promql",
                "params": [("1", "intacto"), ("0", "ya se gastó"), ("negativo", "rompiste el SLO"),
                           ("[1d]", "aquí un día, lo que hay guardado; en producción, [30d]")],
                "ojo": "Prometheus guarda 15 días si no le dices otra cosa: con [30d] y esa retención, mide solo 15 y no avisa. Se cambia en prometheus.yml, en storage.tsdb.retention.time; la opción --storage.tsdb.retention.time quedó obsoleta (deprecated).",
            },
        ],
    },
    {
        "id": "diagnostico", "titulo": "No hay datos, no contesta, no sonó", "corto": "Diagnóstico", "color": "#C9461C",
        "que": "Sigue el camino en orden: ¿el target contesta?, ¿la serie existe?, ¿la regla calcula?, ¿Alertmanager la recibió?",
        "tarjetas": [
            {
                "titulo": "Target down: por qué no contesta",
                "fn": "lastError",
                "cmd": "curl -s \"$PROM/api/v1/targets?state=active\" |\n  jq -r '.data.activeTargets[] | [.labels.job, .health, .lastError] | join(\"  \")'",
                "params": [("health", "up, down o unknown (todavía no lo lee)"), ("lastError", "el error de la última lectura"),
                           ("en la pantalla", "Status → Target health")],
                "ojo": "«connection refused»: nadie escucha en ese puerto. Si Prometheus corre en Docker, localhost es su propio contenedor: usa el nombre del servicio, clasificador:8001.",
            },
            {
                "titulo": "No data: ¿la serie existe?",
                "fn": "query series",
                "cmd": "promtool query series --match='gateway_requests_total{status=~\"5..\"}' \\\n  --start=2026-11-03T11:00:00Z --end=2026-11-03T12:00:00Z \"$PROM\"",
                "params": [("--match", "un selector, como en PromQL"), ("--start y --end", "el rango donde buscar, aquí una hora de los datos de la hoja; sin ellos, casi todo lo guardado"),
                           ("query labels", "los valores de un label: promtool query labels \"$PROM\" status")],
                "ojo": "Vacío no es cero: es que no hay serie con ese nombre y esos labels. Busca primero sin filtros y agrega uno por uno hasta que desaparezca.",
            },
            {
                "titulo": "Salió vacío: leer los avisos de Prometheus",
                "fn": "warnings",
                "cmd": "curl -sG \"$PROM/api/v1/query\" -d time=2026-11-03T12:00:00Z --data-urlencode \\\n  'query=histogram_quantile(0.99, sum(rate(gateway_latencia_seconds_bucket[5m])))' |\n  jq '{resultado: .data.result, warnings, infos}'",
                "params": [("resultado", "vacío: el sum borró el label le"), ("warnings", "la consulta corrió, pero algo está mal"),
                           ("infos", "algo sospechoso, como un rate sobre un gauge"),
                           ("time", "la hora de la consulta, aquí la de los datos de la hoja; quítalo para preguntar por ahora")],
                "ojo": "La pantalla de Prometheus también los enseña, pero una regla de alerta no: esa consulta en una alerta se queda callada para siempre.",
            },
            {
                "titulo": "La alerta nunca sonó: ¿en qué estado está?",
                "fn": "state",
                "cmd": "curl -s \"$PROM/api/v1/rules?type=alert\" |\n  jq -r '.data.groups[].rules[] | [.name, .state, .health, .lastError[0:62]] | join(\"  \")'",
                "params": [("inactive", "la expr no devuelve nada: todo bien, o está mal escrita"), ("pending", "se cumple, falta que pase el for"),
                           ("firing", "ya disparó: si nadie recibió nada, busca en Alertmanager"), ("health err", "la consulta truena al calcularse; al final sale el motivo, recortado a 62 letras")],
                "ojo": "GatewayConErrores está inactive y sana, con errores 500 de verdad: su expr filtra status=\"5..\" con = y nunca encuentra nada. Agrega .query a la lista para ver la expr de cada una.",
            },
            {
                "titulo": "Disparó, pero ¿Alertmanager la tiene?",
                "fn": "alert query",
                "cmd": "curl -s \"$PROM/api/v1/alertmanagers\" | jq -c '.data.activeAlertmanagers'\namtool alert query alertname=ServicioCaido job=clasificador --alertmanager.url=$AM",
                "params": [("activeAlertmanagers", "a cuáles les manda; una lista vacía es que falta alerting en prometheus.yml"),
                           ("alert query", "las que tiene y sí avisa"), ("-s y -i", "las silenciadas y las inhibidas"),
                           ("si está aquí y no llegó", "revisa la ruta (routes test) y el destino, en el log de Alertmanager")],
                "ojo": "Para saber si toda la cadena vive, deja una alerta que siempre suene (expr: vector(1)) hacia un servicio de afuera que avise cuando deje de llegar.",
            },
        ],
    },
    {
        "id": "trampas", "titulo": "Trampas que no truenan", "corto": "Trampas", "color": "#C2441D",
        "que": "Consultas y métricas que corren sin error y dan una respuesta falsa. En cada una: ✖ así se ve el error, ✔ así sí se arregla.",
        "tarjetas": [
            {
                "titulo": "Sumar antes del rate inventa un pico",
                "fn": "sum",
                "archivo": "total.promql",
                "promql": "rate(sum(gateway_requests_total)[30m:15s])",
                "correr": "./consulta total.promql",
                "bien": "sum(rate(gateway_requests_total[30m]))",
                "bien_correr": "./consulta total.promql",
                "ojo": "gateway-2 se reinició a las 11:45 y la suma bajó: rate creyó que todo volvió a 0 y contó el total otra vez. Pasa igual si grabas la suma con una regla y luego le sacas rate.",
            },
            {
                "titulo": "Promediar percentiles",
                "fn": "avg",
                "archivo": "p99.promql",
                "promql": "avg(\n  histogram_quantile(0.99,\n    sum by (le, instance) (rate(gateway_latencia_seconds_bucket[5m])))\n)",
                "correr": "./consulta p99.promql",
                "bien": "histogram_quantile(0.99,\n  sum by (le) (rate(gateway_latencia_seconds_bucket[5m]))\n)",
                "bien_correr": "./consulta p99.promql",
                "ojo": "El promedio de dos p99 no es el p99 de nadie: con una meta de 600 ms, el primero dice que cumples. Junta los cajones y saca el percentil al final.",
            },
            {
                "titulo": "Un label con un valor por cada foto",
                "fn": "labelnames",
                "py": """
                    from prometheus_client import Counter

                    c = Counter("predicciones", "Predicciones", labelnames=["publicacion"])
                    for n in range(1001, 6001):
                        c.labels(publicacion=f"P-{n}").inc()
                    print(sum(s.name.endswith("_total") for s in c.collect()[0].samples), "series")
                    """,
                "bien": """
                    from prometheus_client import Counter

                    c = Counter("predicciones", "Predicciones", labelnames=["categoria"])
                    for n in range(1001, 6001):
                        c.labels(categoria=["Bicicletas", "Celulares", "Guitarras", "Joyería"][n % 4]).inc()
                    print(sum(s.name.endswith("_total") for s in c.collect()[0].samples), "series")
                    """,
                "ojo": "Cada valor distinto es una serie que Prometheus guarda en memoria: con ids, usuarios o textos libres puede quedarse sin memoria semanas después. Eso va en el log.",
            },
            {
                "titulo": "Una ventana más corta que dos lecturas",
                "fn": "15s",
                "archivo": "corta.promql",
                "promql": "sum(rate(gateway_requests_total[15s]))",
                "correr": "./consulta corta.promql",
                "bien": "sum(rate(gateway_requests_total[1m]))",
                "bien_correr": "./consulta corta.promql",
                "ojo": "Con scrape de 15 s, en 15 s cabe una lectura y rate necesita dos. Usa al menos 4 veces el scrape_interval: así aguanta una lectura perdida.",
            },
            {
                "titulo": "La alerta que calla cuando se cae todo",
                "fn": "up",
                "archivo": "gpu-caliente.promql",
                "promql": "DCGM_FI_DEV_GPU_TEMP > 85",
                "correr": "./consulta gpu-caliente.promql",
                "bien": "DCGM_FI_DEV_GPU_TEMP > 85\nor\nup{job=\"dcgm\"} == 0",
                "bien_correr": "./consulta gpu-caliente.promql",
                "ojo": "La GPU de nodo-gpu-2 llegó a 89 °C y a las 11:45 su exporter dejó de contestar: sin datos no hay alerta. Vigila también up, y con absent(up{job=\"dcgm\"}) que el target exista.",
            },
            {
                "titulo": "= con un patrón no encuentra nada",
                "fn": "status",
                "archivo": "errores.promql",
                "promql": "sum(rate(gateway_requests_total{status=\"5..\"}[5m]))",
                "correr": "./consulta errores.promql",
                "bien": "sum(rate(gateway_requests_total{status=~\"5..\"}[5m]))",
                "bien_correr": "./consulta errores.promql",
                "ojo": "= busca el texto literal «5..». Vacío se lee como «cero errores», y una alerta escrita así nunca suena.",
            },
            {
                "titulo": "rate sobre algo que sube y baja",
                "fn": "gateway_en_vuelo",
                "archivo": "vuelo.promql",
                "promql": "rate(gateway_en_vuelo[5m])",
                "correr": "./consulta vuelo.promql",
                "bien": "avg_over_time(gateway_en_vuelo[5m])",
                "bien_correr": "./consulta vuelo.promql",
                "ojo": "rate toma cada bajada por un reinicio y suma de más: el número no significa nada. Para un gauge, avg_over_time o max_over_time; para ver si crece, deriv.",
            },
            {
                "titulo": "Dividir lados con labels distintos",
                "fn": "status",
                "archivo": "reparto.promql",
                "promql": "sum by (status) (rate(gateway_requests_total[5m]))\n/\nsum(rate(gateway_requests_total[5m]))",
                "correr": "./consulta reparto.promql",
                "bien": "sum by (status) (rate(gateway_requests_total[5m]))\n/ ignoring(status) group_left\nsum(rate(gateway_requests_total[5m]))",
                "bien_correr": "./consulta reparto.promql",
                "ojo": "A la izquierda hay un label status y a la derecha no: ninguna serie tiene pareja y todas desaparecen, sin error.",
            },
        ],
    },
]

HOJA = Hoja(
    id="prometheus",
    titulo="Prometheus y Grafana",
    h1="Prometheus y Grafana",
    kicker="Monitoreo · hoja rápida",
    descripcion="Hoja rápida de Prometheus y Grafana: métricas en Python, scrape, PromQL, percentiles, alertas, Alertmanager, SLOs y diagnóstico, con la salida real de cada consulta.",
    lead="%%N%% tarjetas en %%S%% pestañas. Prometheus lee los números de tus servicios cada pocos segundos y los guarda; Grafana los dibuja. "
         "Cada salida es real: las consultas corrieron en un Prometheus con un día de métricas de <b>Alba</b>, siempre a la misma hora. Lo resaltado en "
         "amarillo es lo que enseña la tarjeta, «Ojo» es lo que falla sin avisar y ← → cambian de pestaña.",
    datos_titulo="<b>Las métricas de partida</b> lo que le pasó a Alba en esos datos y cómo se corren las consultas. Se cierra solo al cambiar de pestaña.",
    datos=[
        ("qué métricas hay", """
Counter
  gateway_requests_total     status
  modelo_predicciones_total  modelo
                             categoria
Histogram (y le)
  gateway_latencia_seconds
  modelo_confianza           modelo
Gauge
  gateway_en_vuelo
  DCGM_FI_DEV_…              gpu
  up

Todas traen además job e instance.
Una lectura cada 15 s, del 2 nov 10:00
al 3 nov 12:00 (UTC)."""),
        ("qué pasó ese día", """
06:00  llegan más celulares que ayer
11:20  un pico de requests en proceso
11:30  empiezan los errores 500
11:30  se calienta la GPU de nodo-gpu-2
11:45  gateway-2 se reinicia: contadores a 0
11:45  nodo-gpu-2 deja de contestar
12:00  aquí se hacen todas las consultas

gateway-1 atiende el triple que gateway-2,
que es el lento. v3 recibe el 80 % del
tráfico y v4, el 20 %."""),
        ("cómo corres tú una consulta", """
En la pantalla de Prometheus
  http://localhost:9090 → Query:
  pega la consulta y dale Execute

Con curl
  curl -sG "$PROM/api/v1/query" \\
    --data-urlencode 'query=up' |
    jq -c '.data.result[]'

Con promtool
  promtool query instant "$PROM" 'up'"""),
        ("./consulta, el atajo de esta hoja", CONSULTA),
        ("las direcciones", """
$PROM     Prometheus, casi siempre
          http://localhost:9090
$AM       Alertmanager, casi siempre
          http://localhost:9093
$GRAFANA  Grafana, casi siempre
          http://localhost:3000"""),
    ],
    secciones=SECCIONES,
    fuentes=AQUI,
    crear_mundo=crear_mundo,
    versiones=versiones,
    entorno={"PATH": f"{AQUI / 'bin'}:{Path(sys.executable).parent}:{PATH_LIMPIO}", "PROM": "http://localhost:18040",
             "AM": "http://host.docker.internal:18042", "GRAFANA": "http://localhost:18044", "PROMETHEUS_DISABLE_CREATED_SERIES": "true"},
)

if __name__ == "__main__":
    HOJA.main()
