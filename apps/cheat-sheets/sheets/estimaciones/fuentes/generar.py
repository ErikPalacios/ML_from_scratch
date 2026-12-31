# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""Hoja rápida de estimaciones: las cuentas de servilleta de un sistema de ML, escritas como código y corridas.

Todas las tarjetas usan el mismo caso (Alba, 3 millones de fotos al día), así que el resultado de una es la entrada de
otra. Los tiempos del modelo y los precios son de ejemplo y la hoja lo dice; lo demás sale de la hoja larga archivada
(archivo/estimaciones/) o de la documentación oficial.

    uv run generar.py --mostrar
"""

from __future__ import annotations

import platform
import sys
from pathlib import Path

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI.parents[2] / "tools"))
from hoja_rapida import Hoja  # noqa: E402

SECCIONES = [
    {
        "id": "constantes",
        "titulo": "Números para saberse",
        "corto": "Números",
        "que": "Los que salen en todas las cuentas: segundos, horas, bits, bytes y cuánto tarda cada cosa.",
        "color": "#1F5FAE",
        "tarjetas": [
            {
                "titulo": "Un millón al día son 11.6 por segundo",
                "fn": "segundos_por_dia",
                "py": """
                    segundos_por_dia = 24 * 60 * 60
                    print(segundos_por_dia, "segundos")
                    print(round(1e6 / segundos_por_dia, 1), "por segundo")
                """,
                "params": [("segundos_por_dia", "86,400: el divisor de toda cuenta de tráfico"),
                           ("1e6", "un millón, escrito corto en Python (1e9: mil millones)"),
                           ("11.6", "por cada millón al día: 3 millones ≈ 35 por segundo, 10 millones ≈ 116")],
                "ojo": "Redondear el día a 100,000 segundos es cómodo, pero te deja un 14 % abajo.",
            },
            {
                "titulo": "Un mes de renta son 730 horas",
                "fn": "horas_por_mes",
                "py": """
                    horas_por_mes = 365 * 24 / 12
                    dias_por_mes = 365 / 12
                    print(horas_por_mes, "horas")
                    print(round(dias_por_mes, 1), "días")
                """,
                "params": [("horas_por_mes", "para pasar un precio por hora a un precio por mes"),
                           ("dias_por_mes", "para pasar peticiones al día a peticiones al mes")],
                "ojo": "Para disponibilidad se suele contar un mes de 30 días: 720 horas. Di cuál de los dos usas.",
            },
            {
                "titulo": "De gigabits a megabytes",
                "fn": "megabytes_por_s",
                "py": """
                    red_gigabits_por_s = 10
                    megabytes_por_s = red_gigabits_por_s * 1000 / 8
                    print(megabytes_por_s, "MB/s")
                """,
                "params": [("red_gigabits_por_s", "así se vende la red: 1, 10 o 25 Gb/s"),
                           ("/ 8", "1 byte = 8 bits"),
                           ("megabytes_por_s", "así se miden los archivos y los discos")],
                "ojo": "b minúscula es bit, B mayúscula es byte: 10 Gb/s son 1.25 GB/s, no 10.",
            },
            {
                "titulo": "GB y GiB no son lo mismo",
                "fn": "memoria_gib",
                "py": """
                    memoria_gib = 16
                    memoria_gb = memoria_gib * 1024**3 / 1000**3
                    print(round(memoria_gb, 2), "GB")
                """,
                "params": [("GB", "1000³ bytes: discos, redes y casi todas las cuentas a mano"),
                           ("GiB", "1024³ bytes: la RAM, y los límites de memoria en Kubernetes (Gi)"),
                           ("MiB", "1024² bytes: lo que enseña nvidia-smi")],
                "ojo": "La diferencia es de 7 % en gigas y de 10 % en teras. Muchos programas escriben GB cuando miden GiB.",
            },
            {
                "titulo": "Cuántos bytes ocupa cada número",
                "fn": "bytes_por_numero",
                "py": """
                    numeros_por_foto = 3 * 224 * 224
                    bytes_por_numero = {"FP32": 4, "FP16": 2,
                                        "INT8": 1, "INT4": 0.5}
                    for tipo, tamano in bytes_por_numero.items():
                        kb = numeros_por_foto * tamano / 1000
                        print(tipo, round(kb), "KB")
                """,
                "params": [("3 * 224 * 224", "canales × alto × ancho: la foto como entra al modelo"),
                           ("FP32, FP16", "decimales de 32 y de 16 bits"),
                           ("INT8, INT4", "enteros de 8 y de 4 bits: el modelo cuantizado")],
                "ojo": "La misma tabla sirve para los pesos, las activaciones (los resultados intermedios del modelo) y lo que viaja por la red.",
            },
            {
                "titulo": "Cuánto tarda en cargar un modelo de 16 GB",
                "fn": "modelo_mb",
                "py": """
                    modelo_mb = 16_000
                    megabytes_por_s = {
                        "disco de nube": 131, "disco duro": 150,
                        "red de 10 Gb/s": 1250, "SSD NVMe": 3000}
                    for medio, velocidad in megabytes_por_s.items():
                        print(medio, round(modelo_mb / velocidad), "s")
                """,
                "params": [("disco de nube", "gp3 de AWS sin pagar extra: 125 MiB/s = 131 MB/s"),
                           ("disco duro", "típico, leyendo de corrido"),
                           ("SSD NVMe", "el que va dentro de la máquina: de 3,000 MB/s para arriba")],
                "ojo": "Es el piso de cuánto tarda en arrancar una réplica (otra copia del servicio), sin contar la descarga de la imagen de Docker.",
            },
            {
                "titulo": "Cuántas esperas seguidas caben en 100 ms",
                "fn": "espera_ms",
                "py": """
                    espera_ms = {
                        "leer de la RAM": 0.0001, "leer de un SSD": 0.15,
                        "ir a otro servidor y volver": 0.5,
                        "buscar en un disco duro": 10,
                        "ir a otro continente y volver": 150}
                    for paso, ms in espera_ms.items():
                        print(f"{paso}: {int(100 / ms):,}")
                """,
                "params": [("0.0001 ms", "100 nanosegundos"),
                           ("0.15 ms", "una lectura chica al azar; un SSD nuevo tarda menos"),
                           ("0.5 ms", "dentro del mismo centro de datos"),
                           ("150 ms", "California–Países Bajos, ida y vuelta")],
                "ojo": "Son órdenes de magnitud, no medidas de hoy. 200 consultas a la base, una por una, ya se comen los 100 ms.",
            },
        ],
    },
    {
        "id": "trafico",
        "titulo": "Tráfico: cuántas peticiones por segundo",
        "corto": "Tráfico",
        "que": "De los usuarios al número con el que se dimensiona todo lo demás: promedio, pico y diseño.",
        "color": "#3D5AFE",
        "tarjetas": [
            {
                "titulo": "De personas a fotos por día",
                "fn": "fotos_por_dia",
                "py": """
                    vendedores_por_dia = 500_000
                    publicaciones = 2     # por vendedor
                    fotos = 3             # por publicación
                    fotos_por_dia = vendedores_por_dia * publicaciones * fotos
                    print(f"{fotos_por_dia:,} fotos/día")
                """,
                "params": [("vendedores_por_dia", "los que publican ese día, no los registrados"),
                           ("fotos", "cada foto es una petición al clasificador")],
                "ojo": "Los usuarios registrados suelen ser muchos más que los activos. Pregunta cuál de los dos te dieron.",
            },
            {
                "titulo": "Peticiones por segundo, en promedio",
                "fn": "promedio_por_s",
                "py": """
                    fotos_por_dia = 3_000_000
                    promedio_por_s = fotos_por_dia / 86_400
                    print(round(promedio_por_s, 1), "fotos/s")
                """,
                "params": [("fotos_por_dia", "peticiones al día"),
                           ("86_400", "segundos de un día"),
                           ("QPS o RPS", "queries o requests per second: el nombre de esta cuenta en el trabajo")],
                "ojo": "El promedio sirve para el disco y para lo que se cobra por uso. Para contar máquinas se usa el pico.",
            },
            {
                "titulo": "El pico del día",
                "fn": "pico_por_s",
                "py": """
                    promedio_por_s = 34.7
                    parte_en_la_hora_pico = 0.125
                    factor_pico = parte_en_la_hora_pico * 24
                    pico_por_s = promedio_por_s * factor_pico
                    print(factor_pico, "veces el promedio")
                    print(round(pico_por_s), "fotos/s")
                """,
                "params": [("parte_en_la_hora_pico", "de todo el día, qué parte llega en la hora más cargada: 12.5 %"),
                           ("factor_pico", "típico, de 2 a 5; si no hay datos, di 3 y que es un supuesto")],
                "ojo": "Es el promedio de la hora más cargada. Adentro de esa hora hay segundos peores: para eso es el margen.",
            },
            {
                "titulo": "El tráfico para el que diseñas",
                "fn": "diseno_por_s",
                "py": """
                    pico_por_s = 104
                    margen = 1.4
                    diseno_por_s = pico_por_s * margen
                    print(round(diseno_por_s), "fotos/s")
                """,
                "params": [("margen", "de 1.3 a 1.5: ráfagas y lo que crezca el negocio"),
                           ("diseno_por_s", "se redondea hacia arriba: en el resto de la hoja son 150 fotos/s")],
                "ojo": "Pon el margen una sola vez. Si cada paso agrega el suyo, acabas pagando el doble sin saber por qué.",
            },
            {
                "titulo": "Cuántas peticiones hay adentro a la vez",
                "fn": "en_vuelo",
                "py": """
                    llegan_por_s = 150
                    latencia_promedio_s = 0.12
                    en_vuelo = llegan_por_s * latencia_promedio_s
                    print(round(en_vuelo), "a la vez")
                """,
                "params": [("ley de Little", "L = λ × W: adentro = las que llegan por segundo × lo que se queda cada una"),
                           ("latencia_promedio_s", "en segundos, y el promedio: no el peor caso"),
                           ("en_vuelo", "la concurrencia: cuántos workers (procesos que atienden) o conexiones ocupas")],
                "ojo": "Si la latencia sube al triple, las peticiones adentro también, con el mismo tráfico. Así se acaban las conexiones.",
            },
        ],
    },
    {
        "id": "latencia",
        "titulo": "Latencia: en qué se van los milisegundos",
        "corto": "Latencia",
        "que": "Repartir el tiempo entre los pasos, leer percentiles y saber cuándo la fila se dispara.",
        "color": "#8E5BE6",
        "tarjetas": [
            {
                "titulo": "Repartir el tiempo entre los pasos",
                "fn": "margen_ms",
                "py": """
                    objetivo_p99_ms = 200
                    pasos_ms = {"recibir la foto": 40, "abrirla": 60,
                                "red al modelo": 10, "esperar batch": 5,
                                "modelo": 20, "responder": 5}
                    usados_ms = sum(pasos_ms.values())
                    margen_ms = objetivo_p99_ms - usados_ms
                    print(usados_ms, "usados,", margen_ms, "de margen")
                """,
                "params": [("objetivo_p99_ms", "la meta (SLO): 99 de cada 100 peticiones salen en este tiempo o menos"),
                           ("pasos_ms", "lo más que le permites a cada paso; son valores de ejemplo"),
                           ("esperar batch", "juntar varias fotos para pasarlas al modelo de una vez"),
                           ("margen_ms", "lo que no está en la lista: filas, pausas, reintentos")],
                "ojo": "Los p99 no se suman de verdad: la suma sirve para repartir. El p99 real se mide de punta a punta.",
            },
            {
                "titulo": "Promedio, p50 y p99 de las mismas peticiones",
                "fn": "p99",
                "py": """
                    # 100 peticiones, en ms
                    latencias = [120] * 90 + [400] * 8 + [2000] * 2
                    en_orden = sorted(latencias)
                    p50, p99 = en_orden[49], en_orden[98]
                    print("promedio", sum(latencias) / 100)
                    print("p50", p50, "· p99", p99)
                """,
                "params": [("p50", "la mediana: la mitad tarda eso o menos (la número 50 en orden)"),
                           ("p99", "99 de 100 tardan eso o menos (la número 99 en orden)"),
                           ("[49] y [98]", "Python cuenta desde 0")],
                "ojo": "El promedio (180) pasaría un objetivo de 200 ms, y aun así 2 de cada 100 personas esperan 2 segundos.",
            },
            {
                "titulo": "La fila se dispara cerca del 100 %",
                "fn": "tiempo_total_ms",
                "py": """
                    servicio_ms = 8
                    for uso in (0.5, 0.7, 0.9, 0.95):
                        tiempo_total_ms = servicio_ms / (1 - uso)
                        print(f"{uso:.0%}", round(tiempo_total_ms), "ms")
                """,
                "params": [("W = S / (1 − ρ)", "tiempo total = tiempo de servicio ÷ lo que queda libre"),
                           ("servicio_ms", "lo que tarda una petición sin fila"),
                           ("uso", "ρ: qué parte del tiempo está ocupado el servidor")],
                "ojo": "Es el promedio de una fila sencilla (M/M/1: llegadas al azar, un servidor). La forma de la curva es lo que importa.",
            },
            {
                "titulo": "Del promedio al p99 de una fila",
                "fn": "math.log",
                "py": """
                    import math
                    servicio_ms, uso = 8, 0.6
                    tiempo_total_ms = servicio_ms / (1 - uso)
                    p99_ms = math.log(100) * tiempo_total_ms
                    print("promedio", round(tiempo_total_ms), "ms")
                    print("p99", round(p99_ms), "ms")
                """,
                "params": [("math.log(100)", "≈ 4.6: en esta fila, el p99 es 4.6 veces el promedio"),
                           ("p95", "≈ 3 veces el promedio: math.log(20)")],
                "ojo": "Vale para la misma fila sencilla (M/M/1). En un sistema real el factor cambia: úsalo para dudar, no para prometer.",
            },
            {
                "titulo": "Si esperas a varias, te toca la más lenta",
                "fn": "alguna_lenta",
                "py": """
                    una_lenta = 0.01
                    for fotos in (1, 3, 10):
                        alguna_lenta = 1 - (1 - una_lenta) ** fotos
                        print("con", fotos, "→", f"{alguna_lenta:.1%}")
                """,
                "params": [("una_lenta", "1 %: lo que queda arriba del p99 de una foto"),
                           ("alguna_lenta", "la probabilidad de que al menos una lo sea"),
                           ("fotos", "llamadas en paralelo; la publicación termina con la última")],
                "ojo": "El p99 de una llamada se vuelve casi el p90 de quien espera 10. Supone que las lentas caen al azar.",
            },
        ],
    },
    {
        "id": "gpus",
        "titulo": "GPUs: cuántas poner",
        "corto": "GPUs",
        "que": "Primero cuánto da una (se mide), luego cuánto le dejas cargar y al final una de repuesto.",
        "color": "#0C7A5B",
        "tarjetas": [
            {
                "titulo": "Cuántas fotos por segundo da una GPU",
                "fn": "ms_por_batch",
                "py": """
                    ms_por_batch = {1: 8, 8: 20, 32: 64}
                    for fotos, ms in ms_por_batch.items():
                        fotos_por_s = fotos / ms * 1000
                        print("de", fotos, "→", round(fotos_por_s), "fotos/s")
                """,
                "params": [("batch", "las fotos que la GPU procesa juntas en una pasada"),
                           ("ms_por_batch", "se mide; estos son de ejemplo y cambian con el modelo, la GPU y el motor (PyTorch, ONNX Runtime, TensorRT)"),
                           ("throughput", "el nombre en inglés de fotos por segundo")],
                "ojo": "De 8 a 32 sube poco lo que da la GPU y cada foto espera más del triple: el batch más grande no siempre conviene.",
            },
            {
                "titulo": "Cuánto se espera para llenar un batch",
                "fn": "llenar_ms",
                "py": """
                    llegan_por_s = 75
                    fotos_por_batch = 8
                    llenar_ms = (fotos_por_batch - 1) / llegan_por_s * 1000
                    print(round(llenar_ms), "ms")
                """,
                "params": [("llegan_por_s", "a cada GPU: 150 entre 2"),
                           ("fotos_por_batch - 1", "la primera foto espera a que lleguen las otras 7"),
                           ("tope de espera", "al cumplirse, el batch sale como esté; en Triton (el servidor de modelos de NVIDIA), max_queue_delay_microseconds")],
                "ojo": "Sin tope, esperar se lleva casi la mitad de los 200 ms. Con 5 ms de tope y poco tráfico, el batch sale casi vacío: es lo normal.",
            },
            {
                "titulo": "Cuántas GPUs, con margen y repuesto",
                "fn": "math.ceil",
                "py": """
                    import math
                    diseno_por_s = 150
                    por_gpu = 400 * 0.6
                    por_carga = math.ceil(diseno_por_s / por_gpu)
                    print(por_carga, "por carga")
                    print(por_carga + 1, "con la de repuesto")
                """,
                "params": [("400", "el máximo medido de una GPU, con batch de 8"),
                           ("0.6", "uso objetivo: de 0.5 a 0.7 si alguien espera la respuesta; más arriba la fila se dispara"),
                           ("math.ceil", "redondea hacia arriba: no existe media GPU"),
                           ("+ 1", "N+1: si una se cae, las demás aguantan")],
                "ojo": "Redondear va antes de sumar la de repuesto. Y ponlas en zonas (centros de datos) distintas: si se cae una zona, la otra GPU sigue.",
            },
            {
                "titulo": "Si se cae una, ¿aguantan las demás?",
                "fn": "uso",
                "py": """
                    diseno_por_s = 150
                    maximo_por_gpu = 400
                    for gpus_vivas in (2, 1):
                        uso = diseno_por_s / (gpus_vivas * maximo_por_gpu)
                        print("GPUs vivas:", gpus_vivas, "→", f"{uso:.0%}")
                """,
                "params": [("gpus_vivas", "las que quedan atendiendo"),
                           ("uso", "tiene que quedar abajo del objetivo (60 %) también con una menos")],
                "ojo": "Un uso normal de 19 % parece desperdicio: es lo que cuesta que una falla no se note.",
            },
            {
                "titulo": "Al revés: cuánto aguanta lo que ya tienes",
                "fn": "fotos_por_dia",
                "py": """
                    gpus = 2
                    diseno_por_s = (gpus - 1) * 400 * 0.6
                    margen, factor_pico = 1.4, 3
                    promedio_por_s = diseno_por_s / margen / factor_pico
                    fotos_por_dia = promedio_por_s * 86_400
                    print(round(fotos_por_dia / 1e6, 1), "millones al día")
                """,
                "params": [("gpus - 1", "la de repuesto no se cuenta"),
                           ("400 * 0.6", "el máximo de una GPU por el uso objetivo"),
                           ("/ margen / factor_pico", "la cadena de tráfico, recorrida al revés")],
                "ojo": "Responde «¿y si crecemos?»: hoy son 3 millones. Revisa también la CPU y la red, que pueden llenarse antes.",
            },
        ],
    },
    {
        "id": "cpu",
        "titulo": "CPU: preparar las fotos y servir sin GPU",
        "corto": "CPU",
        "que": "Abrir un JPEG y recortarlo lo hace la CPU. Y a veces la CPU sola alcanza también para el modelo.",
        "color": "#B4237A",
        "tarjetas": [
            {
                "titulo": "Milisegundos de CPU por foto",
                "fn": "ms_por_foto",
                "py": """
                    chicas_ms = 0.85 * 5      # del celular
                    grandes_ms = 0.15 * 60    # originales
                    ms_por_foto = chicas_ms + grandes_ms
                    print(round(ms_por_foto, 2), "ms por foto")
                    print(f"en grandes: {grandes_ms / ms_por_foto:.0%}")
                """,
                "params": [("0.85 y 0.15", "qué parte del tráfico es de cada tipo; suman 1"),
                           ("5 y 60", "ms para abrir, reducir y recortar; de ejemplo, mídelos con tus fotos")],
                "ojo": "El 15 % de las fotos se lleva el 68 % de la CPU. Si mides solo con fotos chicas, te quedas muy corto.",
            },
            {
                "titulo": "Cuántas vCPU para preparar las fotos",
                "fn": "ocupadas",
                "py": """
                    diseno_por_s = 150
                    segundos_por_foto = 0.01325
                    uso_objetivo = 0.6
                    ocupadas = diseno_por_s * segundos_por_foto
                    print(round(ocupadas, 1), "ocupadas")
                    print(round(ocupadas / uso_objetivo, 1), "por pedir")
                """,
                "params": [("segundos_por_foto", "13.25 ms, en segundos"),
                           ("ocupadas", "la ley de Little otra vez: tráfico × tiempo"),
                           ("vCPU", "en las máquinas Intel de nube, un hilo: medio núcleo físico")],
                "ojo": "Pasa los ms a segundos antes de multiplicar: sin eso, la cuenta sale mil veces más grande.",
            },
            {
                "titulo": "De vCPU a máquinas",
                "fn": "maquinas",
                "py": """
                    import math
                    vcpu_por_pedir = 3.3
                    vcpu_por_maquina = 4
                    zonas = 2
                    por_carga = math.ceil(vcpu_por_pedir / vcpu_por_maquina)
                    maquinas = max(por_carga, zonas)
                    print(maquinas, "máquinas")
                """,
                "params": [("zonas", "centros de datos separados: al menos una máquina en cada uno"),
                           ("max", "gana el mayor: aquí manda la disponibilidad, no la carga")],
                "ojo": "Kubernetes y el sistema apartan parte de cada máquina: de 4 vCPU no te quedan 4 para tu servicio.",
            },
            {
                "titulo": "¿Y si el modelo corre sin GPU?",
                "fn": "segundos_por_foto",
                "py": """
                    diseno_por_s, uso_objetivo = 150, 0.6
                    segundos_por_foto = {"FP32": 0.06, "INT8": 0.015}
                    for tipo, segundos in segundos_por_foto.items():
                        vcpu = diseno_por_s * segundos / uso_objetivo
                        print(tipo, round(vcpu, 1), "vCPU en el pico")
                """,
                "params": [("FP32", "ResNet-50 en una vCPU: de 0.04 a 0.08 s por foto"),
                           ("INT8", "cuantizado: de 0.008 a 0.025 s, según el procesador")],
                "ojo": "Mide las dos cosas la primera semana: los segundos por foto en tu CPU y cuánta exactitud pierde INT8.",
            },
        ],
    },
    {
        "id": "vram",
        "titulo": "VRAM: ¿cabe en la GPU?",
        "corto": "VRAM",
        "que": "La memoria de la GPU. En visión casi siempre sobra; en un LLM y al entrenar es lo primero que se acaba.",
        "color": "#8F6210",
        "tarjetas": [
            {
                "titulo": "Cuánto pesan los pesos",
                "fn": "parametros",
                "py": """
                    parametros = 23_516_228
                    bytes_por_parametro = 2      # FP16
                    pesos_mb = parametros * bytes_por_parametro / 1e6
                    print(round(pesos_mb), "MB")
                """,
                "params": [("parametros", "los números que aprendió el modelo: aquí, ResNet-50 con 4 categorías"),
                           ("bytes_por_parametro", "FP32: 4 · FP16: 2 · INT8: 1")],
                "ojo": "Es el piso, no el total: faltan los resultados intermedios (activaciones) y lo que aparta CUDA, el software de NVIDIA para usar la GPU.",
            },
            {
                "titulo": "Memoria total para servir un modelo de visión",
                "fn": "copias",
                "py": """
                    cuda_gb = 0.5
                    pesos_gb = 0.047
                    activaciones_gb = 0.1
                    copias = 2
                    cada_copia_gb = pesos_gb + activaciones_gb
                    total_gb = cuda_gb + copias * cada_copia_gb
                    print(round(total_gb, 1), "GB")
                """,
                "params": [("cuda_gb", "contexto de CUDA y librerías, una vez por proceso: de 0.3 a 0.8 GB"),
                           ("activaciones_gb", "los resultados intermedios, aquí con batch de 8; crecen con él"),
                           ("copias", "cuántas veces cargas el modelo en la misma GPU")],
                "ojo": "PyTorch aparta memoria y no la suelta: nvidia-smi enseña lo apartado, no lo que el modelo necesita.",
            },
            {
                "titulo": "Cuánto pesan los pesos de un LLM",
                "fn": "parametros",
                "py": """
                    parametros = 8_030_261_248      # Llama 3 8B
                    bytes_por_parametro = {"FP16": 2, "INT8": 1, "INT4": 0.5}
                    for tipo, tamano in bytes_por_parametro.items():
                        pesos_gb = parametros * tamano / 1e9
                        print(tipo, round(pesos_gb, 1), "GB")
                """,
                "params": [("8B", "8 mil millones de parámetros: en FP16, los GB son el doble de los B"),
                           ("INT4", "cuantizado a 4 bits: medio byte por parámetro")],
                "ojo": "Un archivo de 4 bits pesa algo más que esto: guarda también las escalas y deja algunas capas sin cuantizar.",
            },
            {
                "titulo": "Lo que guarda un LLM por cada token",
                "fn": "kv_por_token",
                "py": """
                    capas, cabezas_kv, tamano_cabeza = 32, 8, 128
                    bytes_por_numero = 2      # FP16
                    kv_por_token = (2 * capas * cabezas_kv * tamano_cabeza
                                    * bytes_por_numero)
                    print(kv_por_token / 1024, "KiB por token")
                """,
                "params": [("KV cache", "lo que el LLM recuerda de cada token para no volver a calcularlo"),
                           ("2 *", "una llave (K) y un valor (V)"),
                           ("cabezas_kv", "num_key_value_heads en config.json: 8 en Llama 3 8B, no las 32 de atención"),
                           ("tamano_cabeza", "hidden_size ÷ num_attention_heads = 4096 ÷ 32")],
                "ojo": "Con las 32 cabezas de atención saldría 4 veces más: busca la llave correcta en config.json.",
            },
            {
                "titulo": "Cuántas conversaciones caben a la vez",
                "fn": "conversaciones",
                "py": """
                    gpu_gb, pesos_gb = 24, 16.1
                    libre_gb = gpu_gb * 0.9 - pesos_gb
                    kv_gb_por_token = 131_072 / 1e9
                    tokens_que_caben = libre_gb / kv_gb_por_token
                    conversaciones = tokens_que_caben / 2_000
                    print(int(conversaciones), "a la vez")
                """,
                "params": [("0.9", "se deja 10 % para CUDA y activaciones"),
                           ("131_072", "128 KiB por token, en bytes"),
                           ("2_000", "tokens por conversación: lo que preguntan más lo que contesta el modelo")],
                "ojo": "Con textos de 8,000 tokens caben 4 veces menos. Al atender a muchos a la vez, esta memoria suele acabarse antes que el cómputo.",
            },
            {
                "titulo": "Entrenar: 16 bytes por parámetro",
                "fn": "bytes_por_parametro",
                "py": """
                    bytes_por_parametro = 4 + 4 + 8
                    modelos = {"ResNet-50": 23_516_228,
                               "Llama 3 8B": 8_030_261_248}
                    for nombre, parametros in modelos.items():
                        gb = parametros * bytes_por_parametro / 1e9
                        print(nombre, round(gb, 1), "GB")
                """,
                "params": [("4 + 4", "el peso y su gradiente (hacia dónde corregirlo), en FP32"),
                           ("8", "Adam, el optimizador, guarda dos números más por parámetro, de 4 bytes cada uno"),
                           ("LoRA", "entrena solo unas capas chicas: gradientes y Adam casi desaparecen de la cuenta")],
                "ojo": "Faltan las activaciones, que se suman aparte. Que un modelo quepa para servir no dice que quepa para entrenar.",
            },
            {
                "titulo": "Entrenar: lo que suma cada foto del batch",
                "fn": "activaciones_gb",
                "py": """
                    numeros_por_foto = 21_000_000
                    bytes_por_numero = 4      # FP32
                    fotos_por_batch = 64
                    bytes_por_foto = numeros_por_foto * bytes_por_numero
                    activaciones_gb = bytes_por_foto * fotos_por_batch / 1e9
                    print(round(activaciones_gb, 1), "GB")
                """,
                "params": [("numeros_por_foto", "los resultados intermedios que se guardan para los gradientes: aproximado, para ResNet-50 con foto de 224 × 224"),
                           ("bytes_por_numero", "con precisión mixta (AMP) baja a casi la mitad"),
                           ("fotos_por_batch", "la perilla para bajar la memoria")],
                "ojo": "Con foto de 448 × 448 es 4 veces más: el doble de alto y el doble de ancho. Por eso truena al subir la resolución.",
            },
        ],
    },
    {
        "id": "red",
        "titulo": "Red y almacenamiento",
        "corto": "Red",
        "que": "Lo que viaja se cuenta en bits por segundo; lo que se guarda, en bytes por los días que lo guardas.",
        "color": "#0E7490",
        "tarjetas": [
            {
                "titulo": "Cuánta red ocupan las fotos que llegan",
                "fn": "megabits_por_s",
                "py": """
                    fotos_por_s = 150
                    kb_por_foto = 200
                    megabits_por_s = fotos_por_s * kb_por_foto * 8 / 1000
                    print(megabits_por_s, "Mb/s")
                """,
                "params": [("kb_por_foto", "un JPEG de 1600 × 1200 que ya achicó la app. Si el 15 % llegara original, de 3 MB, el promedio subiría a 620 KB y la cuenta al triple"),
                           ("* 8", "de bytes a bits"), ("/ 1000", "de kilo a mega")],
                "ojo": "La red se dimensiona con el pico (150/s) y el disco con el promedio del día.",
            },
            {
                "titulo": "Lo que viaja del gateway al modelo",
                "fn": "bytes_por_foto",
                "py": """
                    bytes_por_foto = {"JPEG": 200_000,
                                      "tensor FP32": 602_112,
                                      "tensor INT8": 150_528}
                    for formato, tamano in bytes_por_foto.items():
                        gigabits_por_s = 150 * tamano * 8 / 1e9
                        print(formato, round(gigabits_por_s, 2), "Gb/s")
                """,
                "params": [("gateway", "el servicio que recibe la foto y llama al modelo"),
                           ("tensor", "la foto ya abierta y recortada: 3 × 224 × 224 números"),
                           ("602_112", "4 bytes por número"),
                           ("150_528", "1 byte por número (enteros de 0 a 255); del lado del modelo se pasa a decimales")],
                "ojo": "Compara con la red sostenida, no con el «hasta»: una c6i.xlarge de AWS llega a 12.5 Gb/s, pero sostiene 1.56.",
            },
            {
                "titulo": "Cuánto pesan las fotos de un día y de un año",
                "fn": "tb_por_dia",
                "py": """
                    fotos_por_dia = 3_000_000
                    mb_por_foto = 0.2
                    tb_por_dia = fotos_por_dia * mb_por_foto / 1_000_000
                    print(round(tb_por_dia, 1), "TB por día")
                    print(round(tb_por_dia * 365), "TB por año")
                """,
                "params": [("mb_por_foto", "200 KB"),
                           ("/ 1_000_000", "de MB a TB")],
                "ojo": "Si también guardas miniaturas u otros tamaños, súmalos: cada versión de la foto cuenta.",
            },
            {
                "titulo": "Retención y copias",
                "fn": "dias_guardados",
                "py": """
                    tb_por_dia = 0.6
                    dias_guardados = 90
                    copias = 3
                    datos_tb = tb_por_dia * dias_guardados
                    print(round(datos_tb), "TB de datos")
                    print(round(datos_tb * copias), "TB en disco")
                """,
                "params": [("dias_guardados", "la retención: después de esos días se borran"),
                           ("copias", "3 es lo común si tú administras el disco (Kafka, Ceph, HDFS)")],
                "ojo": "S3 y similares ya guardan copias por dentro y te cobran una sola vez: ahí la cuenta es 54 TB, no 162.",
            },
            {
                "titulo": "Cuánto pesan los logs",
                "fn": "bytes_por_registro",
                "py": """
                    fotos_por_dia = 3_000_000
                    bytes_por_registro = 300
                    gb_por_dia = fotos_por_dia * bytes_por_registro / 1e9
                    gb_por_mes = gb_por_dia * 30
                    print(gb_por_mes, "GB al mes en JSON")
                    print(gb_por_mes / 5, "GB al mes en Parquet")
                """,
                "params": [("bytes_por_registro", "una línea JSON por foto: id, modelo, categoría, probabilidad y latencia"),
                           ("/ 5", "Parquet, un formato de tabla comprimido, ocupa de 5 a 10 veces menos")],
                "ojo": "Pesan poquísimo junto a las fotos (18 TB al mes). Pero un servicio de logs cobra por GB que entra: revisa su precio.",
            },
        ],
    },
    {
        "id": "costo",
        "titulo": "Costo al mes y por mil fotos",
        "corto": "Costo",
        "que": "Los precios de esta pestaña son redondos e inventados para la cuenta. Cámbialos por los de tu proveedor, con la fecha en que los viste.",
        "color": "#6150D9",
        "tarjetas": [
            {
                "titulo": "Lo que cuestan las máquinas encendidas",
                "fn": "usd_por_hora",
                "py": """
                    horas_por_mes = 730
                    maquinas = {"GPU": (2, 1.00), "CPU": (2, 0.20)}
                    for tipo, (cuantas, usd_por_hora) in maquinas.items():
                        usd_por_mes = cuantas * usd_por_hora * horas_por_mes
                        print(tipo, round(usd_por_mes), "USD/mes")
                """,
                "params": [("(2, 1.00)", "cuántas máquinas y cuánto cuesta cada una por hora"),
                           ("usd_por_hora", "precio de ejemplo, no el de ningún proveedor")],
                "ojo": "Se paga por hora encendida, no por foto: la GPU cuesta igual a las 4 de la mañana.",
            },
            {
                "titulo": "Lo que se cobra por uso",
                "fn": "usd_por_gb",
                "py": """
                    usd_por_gb = 0.02
                    gb_por_mes = {"fotos guardadas": 54_000,
                                  "red entre zonas": 27_500}
                    for concepto, gb in gb_por_mes.items():
                        print(concepto, round(gb * usd_por_gb), "USD/mes")
                """,
                "params": [("usd_por_gb", "de ejemplo, igual para los dos; en la nube cada servicio trae el suyo"),
                           ("54_000", "0.6 TB al día durante 90 días"),
                           ("27_500", "la mitad de los tensores FP32 del mes, si el reparto entre 2 zonas es al azar")],
                "ojo": "La red entre zonas no aparece en la lista de máquinas y casi siempre se olvida. Mandar cada foto al modelo de su zona la quita.",
            },
            {
                "titulo": "Costo por mil fotos",
                "fn": "usd_por_mil",
                "py": """
                    usd_por_mes = 1460 + 292 + 1080 + 550
                    fotos_por_mes = 3_000_000 * 30.4
                    usd_por_mil = usd_por_mes / fotos_por_mes * 1000
                    print(usd_por_mes, "USD/mes")
                    print(round(usd_por_mil, 3), "USD por mil fotos")
                """,
                "params": [("usd_por_mes", "GPU + CPU + fotos guardadas + red entre zonas"),
                           ("fotos_por_mes", "las que de verdad llegaron: con el promedio, no con el pico")],
                "ojo": "Aquí faltan logs, balanceador y la gente que lo opera. Di qué incluye tu número, o no se puede comparar.",
            },
            {
                "titulo": "¿GPU siempre encendida o CPU que crece y baja?",
                "fn": "vcpu_promedio",
                "py": """
                    gpu_usd = 2 * 1.00 * 730
                    vcpu_promedio = 35 * 0.06 / 0.6
                    cpu_usd = vcpu_promedio * 0.05 * 730
                    print("GPU", round(gpu_usd), "USD/mes")
                    print("CPU", round(cpu_usd), "USD/mes")
                """,
                "params": [("35", "fotos por segundo en promedio: la CPU sigue la curva del día"),
                           ("0.06 / 0.6", "0.06 s por foto (FP32) y 60 % de uso"),
                           ("0.05", "USD por vCPU y hora, de ejemplo")],
                "ojo": "Solo vale si el autoescalado baja de verdad, y siempre queda un mínimo encendido. Con un modelo más pesado, la CPU deja de cumplir la latencia.",
            },
            {
                "titulo": "Costo por millón de tokens de un LLM propio",
                "fn": "tokens_por_s",
                "py": """
                    usd_por_hora = 1.00
                    tokens_por_s = 1000
                    for uso in (1.0, 0.1):
                        tokens_por_hora = tokens_por_s * 3600 * uso
                        usd_por_millon = usd_por_hora / tokens_por_hora * 1e6
                        print(f"{uso:.0%}:", round(usd_por_millon, 2), "USD")
                """,
                "params": [("tokens_por_s", "los de toda la GPU con muchas conversaciones a la vez, no los de una; de ejemplo"),
                           ("uso", "qué parte del día hay trabajo de verdad")],
                "ojo": "Con la GPU ocupada una décima parte del día, cada token cuesta 10 veces más. Haz esa cuenta antes de compararte con una API.",
            },
        ],
    },
    {
        "id": "backfill",
        "titulo": "Backfill: volver a pasar todo el catálogo",
        "corto": "Backfill",
        "que": "Sale el modelo v4 y hay que clasificar otra vez los 200 millones de fotos que ya estaban.",
        "color": "#C9461C",
        "tarjetas": [
            {
                "titulo": "El paso más lento pone el ritmo",
                "fn": "min",
                "py": """
                    fotos_por_s = {"descargar": 125 / 0.2,
                                   "abrir y recortar": 8 / 0.01325,
                                   "modelo": 8 / 0.020}
                    paso_lento = min(fotos_por_s, key=fotos_por_s.get)
                    print(paso_lento, fotos_por_s[paso_lento], "fotos/s")
                """,
                "params": [("125 / 0.2", "MB/s de una red de 1 Gb/s ÷ MB por foto: 625 fotos/s"),
                           ("8 / 0.01325", "vCPU de la máquina ÷ segundos por foto: 604 fotos/s"),
                           ("8 / 0.020", "fotos del batch ÷ segundos que tarda: 400 fotos/s")],
                "ojo": "Con 4 vCPU por máquina el freno sería abrir las fotos (302/s) y la GPU estaría esperando. Pasa seguido.",
            },
            {
                "titulo": "Cuánto tarda",
                "fn": "horas",
                "py": """
                    fotos = 200_000_000
                    maquinas = 4
                    fotos_por_s = 400      # de cada máquina
                    horas = fotos / (maquinas * fotos_por_s) / 3600
                    print(round(horas, 1), "horas")
                """,
                "params": [("fotos_por_s", "el del paso más lento; aquí la GPU puede ir al 100 %, nadie espera"),
                           ("/ 3600", "de segundos a horas")],
                "ojo": "Supone que nada falla. Hazlo por partes y guarda cuáles terminaron, para seguir donde se quedó.",
            },
            {
                "titulo": "Más máquinas: menos horas, mismo costo",
                "fn": "horas_gpu",
                "py": """
                    fotos, fotos_por_s = 200_000_000, 400
                    for maquinas in (1, 4, 16):
                        horas = fotos / (maquinas * fotos_por_s) / 3600
                        horas_gpu = horas * maquinas
                        print("con", maquinas, "→", round(horas, 1), "h,",
                              round(horas_gpu * 1.00), "USD")
                """,
                "params": [("horas_gpu", "horas × máquinas: el trabajo total, siempre el mismo"),
                           ("1.00", "USD por hora de una GPU, precio de ejemplo")],
                "ojo": "Vale hasta que se llena algo compartido: la red, el almacén de fotos o la base donde escribes.",
            },
            {
                "titulo": "Cuántas máquinas para acabar mañana",
                "fn": "horas_limite",
                "py": """
                    import math
                    horas_gpu = 139
                    horas_limite = 24
                    utiles = horas_limite * 0.8
                    maquinas = math.ceil(horas_gpu / utiles)
                    print(maquinas, "máquinas")
                """,
                "params": [("horas_gpu", "el trabajo total, de la tarjeta 3"),
                           ("0.8", "lo que se aprovecha: se pierde tiempo en arranques, reintentos y lotes disparejos")],
                "ojo": "Son máquinas aparte de las 2 que atienden a la gente: un backfill en esas mismas les sube la latencia a todos.",
            },
        ],
    },
    {
        "id": "trampas",
        "titulo": "Trampas que no truenan",
        "corto": "Trampas",
        "que": "Cuentas que dan un número creíble y falso. En cada una: ✖ así sale mal, ✔ así sí.",
        "color": "#C2441D",
        "tarjetas": [
            {
                "titulo": "Contar las máquinas con el promedio",
                "fn": "fotos_por_s",
                "py": """
                    import math
                    fotos_por_s = 35         # promedio del día
                    por_gpu = 125 * 0.6      # batch de 1, al 60 %
                    print(math.ceil(fotos_por_s / por_gpu), "GPU")
                """,
                "bien": """
                    import math
                    fotos_por_s = 150        # pico con margen
                    por_gpu = 125 * 0.6
                    print(math.ceil(fotos_por_s / por_gpu), "GPUs más la de repuesto")
                """,
                "ojo": "En la noche una GPU sobra. En la hora pico (104/s) queda al 83 % y, por la fila, cada foto tarda unas 6 veces lo que tarda sola.",
            },
            {
                "titulo": "Dividir gigabytes entre gigabits",
                "fn": "gigabits_por_s",
                "py": """
                    gigabytes, gigabits_por_s = 600, 1
                    print(gigabytes / gigabits_por_s / 60, "minutos")
                """,
                "bien": """
                    gigabytes, gigabits_por_s = 600, 1
                    print(gigabytes * 8 / gigabits_por_s / 60, "minutos")
                """,
                "ojo": "Copiar las fotos de un día tarda 8 veces más. Y es el mínimo: la red casi nunca se llena por completo.",
            },
            {
                "titulo": "Sacar el promedio de los p99",
                "fn": "p99",
                "py": """
                    def p99(ms):
                        return sorted(ms)[round(len(ms) * 0.99) - 1]
                    servidor_a = [100] * 970 + [200] * 30
                    servidor_b = [100] * 90 + [2000] * 10
                    print((p99(servidor_a) + p99(servidor_b)) / 2, "ms")
                """,
                "bien": """
                    def p99(ms):
                        return sorted(ms)[round(len(ms) * 0.99) - 1]
                    servidor_a = [100] * 970 + [200] * 30
                    servidor_b = [100] * 90 + [2000] * 10
                    print(p99(servidor_a + servidor_b), "ms")
                """,
                "ojo": "A atendió 1,000 peticiones y B solo 100: el promedio los cuenta igual. Junta las peticiones (o los histogramas) y saca un solo p99.",
            },
            {
                "titulo": "Creer que cada réplica atiende de una en una",
                "fn": "a_la_vez",
                "py": """
                    import math
                    llegan_por_s, latencia_s = 150, 0.12
                    en_vuelo = llegan_por_s * latencia_s
                    a_la_vez = 1
                    print(math.ceil(en_vuelo / a_la_vez), "réplicas")
                """,
                "bien": """
                    import math
                    llegan_por_s, latencia_s = 150, 0.12
                    en_vuelo = llegan_por_s * latencia_s
                    a_la_vez = 8
                    print(math.ceil(en_vuelo / a_la_vez), "réplicas")
                """,
                "ojo": "1 ÷ latencia no es la capacidad: mientras una petición espera al modelo, la réplica atiende otras. Mide cuántas lleva a la vez (aquí, 8). Todavía faltan el margen y la de repuesto.",
            },
            {
                "titulo": "Ver si cabe un LLM contando solo los pesos",
                "fn": "gpu_gb",
                "py": """
                    gpu_gb, pesos_gb = 24, 16.1
                    print("cabe:", pesos_gb < gpu_gb)
                """,
                "bien": """
                    gpu_gb, pesos_gb = 24, 16.1
                    conversaciones, tokens = 32, 2_000
                    kv_gb = conversaciones * tokens * 131_072 / 1e9
                    total_gb = pesos_gb + kv_gb
                    print(round(total_gb, 1), "GB, cabe:", total_gb < gpu_gb)
                """,
                "ojo": "Con una persona probándolo, sí cabe. Falla cuando llegan 32 a la vez: el KV cache crece con cada token.",
            },
            {
                "titulo": "Usar el peso del JPEG para la RAM",
                "fn": "mb_por_foto",
                "py": """
                    fotos_en_memoria = 64
                    mb_por_foto = 0.2      # el JPEG
                    print(round(fotos_en_memoria * mb_por_foto), "MB")
                """,
                "bien": """
                    fotos_en_memoria = 64
                    mb_por_foto = 1600 * 1200 * 3 / 1e6    # ya abierta
                    print(round(fotos_en_memoria * mb_por_foto), "MB")
                """,
                "ojo": "Al abrirla, cada pixel ocupa 3 bytes: 29 veces lo que pesa el archivo. Una de 12 megapixeles son 36 MB.",
            },
            {
                "titulo": "Costo por mil con la GPU siempre llena",
                "fn": "fotos_por_mes",
                "py": """
                    usd_por_mes = 1 * 1.00 * 730
                    fotos_por_mes = 400 * 3600 * 730    # al máximo
                    usd_por_mil = usd_por_mes / fotos_por_mes * 1000
                    print(round(usd_por_mil, 4), "USD por mil")
                """,
                "bien": """
                    usd_por_mes = 2 * 1.00 * 730
                    fotos_por_mes = 3_000_000 * 30.4    # las que llegan
                    usd_por_mil = usd_por_mes / fotos_por_mes * 1000
                    print(round(usd_por_mil, 4), "USD por mil")
                """,
                "ojo": "Son 23 veces más: pagas la de repuesto y las horas en que nadie sube fotos. El primer número solo vale para un backfill.",
            },
            {
                "titulo": "Creer que la cadena falla como su peor pieza",
                "fn": "disponible",
                "py": """
                    servicios = [0.999] * 5
                    disponible = min(servicios)
                    caido_min = (1 - disponible) * 30 * 24 * 60
                    print(round(caido_min), "minutos caído al mes")
                """,
                "bien": """
                    import math
                    servicios = [0.999] * 5
                    disponible = math.prod(servicios)
                    caido_min = (1 - disponible) * 30 * 24 * 60
                    print(round(caido_min), "minutos caído al mes")
                """,
                "ojo": "Si una petición necesita a los cinco, se multiplican: cinco que están arriba el 99.9 % del tiempo dan 99.5 %. Supone que no se caen juntos.",
            },
        ],
    },
]


DATOS = [
    ("El tráfico", """\
500,000 vendedores al día × 2 × 3 fotos
3,000,000 de fotos al día
35 por segundo en promedio
104 en la hora pico · 150 para diseñar"""),
    ("La foto", """\
JPEG de 200 KB, 1600 × 1200
al modelo entra de 224 × 224
abrirla y recortarla: 13.25 ms de CPU en promedio"""),
    ("El modelo (tiempos de ejemplo)", """\
ResNet-50, 23.5 M de parámetros
batch de 1: 8 ms · 8: 20 ms · 32: 64 ms
objetivo: p99 de 200 ms, uso de 60 %"""),
    ("Los precios (inventados, en USD)", """\
máquina con GPU: 1.00 por hora
máquina con 4 vCPU: 0.20 por hora
guardar o mover 1 GB: 0.02"""),
]


def versiones() -> list[str]:
    return [
        f"Python {platform.python_version()}, solo la librería estándar.",
        "Los precios son redondos y de ejemplo. Los tiempos del modelo también: se miden con tu modelo y tu GPU.",
        "Revisado el 2026-12-31 en la documentación de AWS: gp3 (125 MiB/s de base) y c6i.xlarge (1.562 Gb/s sostenidos).",
    ]


if __name__ == "__main__":
    Hoja(
        id="estimaciones",
        titulo="Estimaciones para sistemas de ML",
        h1="Estimaciones para sistemas de ML",
        kicker="ML System Design · hoja rápida",
        descripcion="Hoja rápida de estimaciones para sistemas de ML: tráfico, latencia, GPUs, VRAM, red, disco, costo y backfill, con cada cuenta corrida.",
        lead=("%%N%% cuentas en %%S%% pestañas, para la servilleta de un diseño. Cada fórmula está escrita como código y su resultado es "
              "real: cambia los números y córrela. Todas usan <b>el mismo caso</b>, así que el resultado de una es la entrada de otra. "
              "Lo resaltado en amarillo es la pieza clave, «Ojo» es el error común y ← → cambian de pestaña."),
        datos_titulo=("<b>El caso de partida</b> Alba, un marketplace de cosas usadas: un modelo clasifica cada foto en Bicicletas, "
                      "Celulares, Guitarras o Joyería. Se cierra solo al cambiar de pestaña."),
        datos=DATOS,
        secciones=SECCIONES,
        fuentes=AQUI,
        versiones=versiones,
    ).main()
