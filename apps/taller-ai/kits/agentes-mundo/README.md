# Dojo · Agentes · El mundo común

La base que heredan los 9 kits de la rama «Agentes»: **el agente de soporte del marketplace** en miniatura. Un marketplace del 1 de diciembre de 2026 con 12 clientes, 60 pedidos, sus envíos y 40 artículos del centro de ayuda; las 8 tools del agente; un modelo de guion para probar sin modelo real; el bucle de referencia; y un medidor con 40 peticiones sueltas y 12 tareas.

Solo Python 3.10+ con la biblioteca estándar (nada de `pip`) y `llama-server` 1.1.0 o más nuevo (`brew install llama.cpp`).

## Comandos

```bash
python mundo/probar.py                       # la autoprueba, sin modelo real: tiene que pasar en limpio

python mundo/modelos.py                      # qué modelos hay y cuáles ya están
python mundo/modelos.py 4b                   # o 1.7b, 0.6b, todos (si otro kit ya lo tiene, lo enlaza)

python mundo/servidor.py arrancar 4b         # llama-server en 127.0.0.1:9941, alias «agente»
python mundo/servidor.py estado              # qué tamaño corre, su memoria y /health
python mundo/servidor.py parar

python mundo/agente_base.py cli-01 "¿Dónde viene mi pedido A-1003?"    # un turno, con su trayectoria

python medir.py todo --etiqueta 4b --k 3     # sueltas + tareas → resultados/4b.json
python medir.py todo --etiqueta 4b --rapido  # 10 sueltas y 4 tareas con k=1
python medir.py sueltas --etiqueta 4b-prefijo-variable --prefijo-variable   # cuánto cuesta romper la caché del prefijo
python seis.py --etiqueta 4b                 # el reloj de una conversación de 6 llamadas → resultados/4b-seis.json

python mundo/guion.py mundo/guiones/05-ciclo.json   # el modelo de guion en 127.0.0.1:9942
```

Para comparar tamaños: `arrancar 1.7b`, `medir.py … --etiqueta 1.7b`, y lo mismo con `0.6b`. Uno a la vez: comparten puerto y alias.

## Qué hay aquí

| | |
|---|---|
| `mundo/datos/` | El marketplace: `clientes.json`, `productos.json` (con la descripción que escribe el vendedor: texto no confiable), `pedidos.json` (con sus envíos y eventos de rastreo, fechas relativas al «hoy») y `ayuda.json` (40 artículos). |
| `mundo/tienda.py` | El backend: las operaciones de las 8 tools con sus reglas de negocio, llaves de idempotencia y `get_operation`, fallas inyectables (`timeout`, `503`, `timeout_despues`, `lento:<s>`), `estado()` para el oráculo y `reiniciar()`. |
| `mundo/tools.py` | Las 8 tools en el formato `tools` de la API compatible con OpenAI (esquemas estrictos, sin `customer_id`) y `ejecutar(nombre, argumentos, sesion)`: valida, revisa al dueño, aplica la política base (más de US$50 = 909 MXN no se ejecuta) y devuelve resultados cortos o errores legibles. |
| `mundo/agente_base.py` | El bucle de referencia, con `urllib`: llamar → tools → validar → ejecutar → `role: tool` → repetir; topes de 8 tool calls, 12 llamadas y 20 s por turno; guarda la trayectoria con `usage`, duración y `timings`. |
| `mundo/guion.py` y `mundo/guiones/` | El modelo de guion (`/health`, `/v1/chat/completions`) y 6 guiones: el camino feliz, la tool call cruda, la tool inventada, el pedido inventado, el ciclo sin fin y el reembolso grande. |
| `mundo/tareas/` | `sueltas.json` (40 peticiones con la tool y los argumentos esperados) y `dev.json` (12 tareas con su estado final esperado y sus invariantes). |
| `mundo/oraculo.py` | Decide si una tarea quedó bien mirando el estado de la tienda, no lo que dijo el modelo. |
| `medir.py` | El medidor: tablas de sueltas (legibles, tool correcta, argumentos, contestó sin llamar, tiempo) y de tareas (pass@1, pass^k, pasos, tokens, duración mediana y p95). |
| `seis.py` | El reloj de una conversación de 6 llamadas al modelo (la forma del caso), con una trayectoria de guion: por llamada, los tokens leídos, los que salieron de la caché y los segundos. La primera conversación llega con la caché vacía. |
| `mundo/modelos.json`, `modelos.py` | Qwen3 4B (Q4_K_M), 1.7B (Q4_K_M) y 0.6B (Q8_0) de `ggml-org`, Apache-2.0, cada uno de una revisión fija y con su sha256. |
| `servidor.env`, `servir.sh`, `mundo/servidor.py` | Cómo se sirve el modelo (`-c 8192 -np 1`, `--jinja`, `--reasoning off`, `--api-key`) y quién lo arranca y lo para. |
| `resultados/` | Lo que mide `medir.py`, un JSON por etiqueta, con la fecha, el modelo, `llama-server` y la Mac. Se versiona. |

## Dos decisiones del medidor

- **El prefijo que no cambia va primero.** La plantilla de Qwen3 escribe las 8 tools dentro del primer mensaje del sistema. Si ese mensaje trae el nombre del cliente, cada conversación nueva obliga al servidor a leer otra vez las tools completas. Por eso `agente_base.py` manda dos mensajes de sistema: las reglas (iguales para todos) y, después, la sesión (fecha y cliente). `--prefijo-variable` los junta para medir la diferencia.
- **El cliente de guion confirma una vez.** En las tareas de escritura y de dinero, si el agente contesta con una pregunta sin haber hecho nada, el cliente responde «Sí, confirmo. Adelante, por favor.» y el agente tiene otro turno. Pedir confirmación antes de escribir no cuenta como error. `--sin-confirmar` lo apaga.
