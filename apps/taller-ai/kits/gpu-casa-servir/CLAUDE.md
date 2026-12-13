# Dojo de entrenamiento ML engineer's · Tu GPU en casa · Estación 6: Servirlo bajo carga

Este es un mini-proyecto de práctica. Un profesor tiene una laptop gamer de 2020 (RTX 2060 de 6 GB, Turing, compute capability 7.5, sin batería), que en la estación 2 quedó con WSL2, Docker Engine y el NVIDIA Container Toolkit, y en la estación 5 sirvió Qwen3-4B cuantizado a 4 bits (AWQ en vLLM, GGUF Q4_K_M en llama.cpp) a **una** persona. Aquí le llegan **varias a la vez**: ajusta los dos motores a la tarjeta (`--max-model-len`, `--gpu-memory-utilization`, `--max-num-seqs` en vLLM; `-np` y `-c` en `llama-server`), les manda la misma escalera de personas (1, 2, 4 y 8 a la vez, 3 preguntas cada una) y, con un criterio escrito ANTES de medir (`CRITERIO.md`), decide qué motor usa la estación 8.

En la Mac se escriben tres cosas:

- `pipeline/cupo.py`: `kv_por_token`, `kv_vllm`, `kv_llama`, `cupo` y `todo` → `cupo.json` y `cupo.md`. La cuenta del KV cache es la de `elegir.py` de IA Privada (en `mundo/ia-privada/`, tal cual): tienen que dar lo mismo.
- `pipeline/carga.py`: `una`, `preguntas_de`, `cerrada`, `leer_metricas` y `escalera`. Corre en la Mac y le habla al motor por el túnel de SSH → `entrada/<config>/carga.json`. Viene de `kits/ia-privada-vllm/` (IA Privada 3).
- `pipeline/informe.py`: `percentil`, `resumir`, `cumple`, `atiende` y `decidir` → `informe.json` e `informe.md`.

`mundo/captura.py` (leer las capturas de la laptop) se da hecho: es el de la estación 5, con tres datos más (`n_ctx`, slots y `kv_unified` de llama.cpp).

La persona con la que trabajas está aprendiendo; tu trabajo es que **entienda**, no que termine rápido.

**Qué es de verdad y qué no.** Lo que corre en la Mac es real: los checks (con un motor de mentiras que tiene slots y una fila, y habla como vLLM y como llama-server), la cuenta de `cupo.py` y el ensayo de `mac/ensayo.sh` (el GGUF de verdad en la GPU de la Mac, 4 slots, escalera de 1, 2 y 4). Pero en `entrada/` y en `mundo/muestras/` hay **MUESTRAS**: una ficha, 5 capturas y 4 cargas con la forma exacta de las reales, escritas por el kit. **No son de ninguna laptop.** Sus cifras de memoria salen de las cuentas; las de velocidad son inventadas a propósito (una fila simulada). Mientras la persona no traiga lo suyo, `informe.md` lo dice («MUESTRA del kit»). Siempre que muestres un número, di si viene de su laptop, de su Mac o de una muestra. Si la Mac está ocupada con otras cosas, el ensayo sale más lento: la captura lo anota en `### mac-ocupada`.

## Qué es cada cosa

| Carpeta o archivo | Qué es | ¿Se toca? |
|---|---|---|
| `laptop/motor.sh` | Corre en Ubuntu (WSL2) de la laptop, lanzado desde la Mac por SSH: `arrancar <config>` (vllm-omision, vllm-2, vllm-8, llama-2, llama-8), `parar`, `estado`. Un contenedor `dojo-motor` a la vez, publicado SOLO en `127.0.0.1:8000`, y la captura en `~/dojo/servir/capturas/<config>.txt` (VRAM de Windows antes y con el motor, comando, segundos para arrancar, las líneas del log que importan). | **No.** |
| `laptop/bajar.sh` | Baja el GGUF fijado en `caso.env` y revisa tamaño y sha256. En la laptop y en la Mac. | **No.** |
| `mac/carga.sh` | Una configuración de punta a punta: arranca el motor en la laptop, abre el túnel (8500 → 8000), corre `pipeline/carga.py`, para el motor y trae la captura a `entrada/<config>/`. | **No.** |
| `mac/ensayo.sh` | El GGUF en la Mac con `llama-server` de Homebrew (`-np 4 -c 8192`, 127.0.0.1:8601) → `corridas/mac-llama-4/`. | **No.** |
| `entrada/` | `equipo.json` (la ficha de la estación 1) y `<config>/captura.txt` + `carga.json`. Vienen MUESTRAS. `entrada/anteriores/`: las viejas. | Solo para poner lo de la laptop. |
| `mundo/` | `comun.py`, `catalogo.json`, `preguntas.json` (48 preguntas, con su sha256), `captura.py`, `ia-privada/` (`elegir.py` y `catalogo_gpu.json`, con su sha256), `muestras/`, `reiniciar.py` y el esqueleto. | **No.** |
| `caso.env` | Imágenes, modelo y su commit, el ajuste de cada motor (`CONTEXTO`, `UTIL`, `SEQS_SEGURO`, `SEQS_APUESTA`, `CTX_SLOT_*`), la escalera y el criterio. | Solo si un arreglo lo pide. **El criterio, nunca** después de medir. |
| `CRITERIO.md` | El criterio en palabras, escrito antes de medir. | **No** (si de verdad cambia: fecha, por qué, y se vuelve a medir todo). |
| `pipeline/cupo.py` | Paso 2. El contrato va arriba. | **Sí.** |
| `pipeline/carga.py` | Pasos 3 y 4. | **Sí.** |
| `pipeline/informe.py` | Paso 6. | **Sí.** |
| `modelos/`, `corridas/`, `cupo.*`, `informe.*` | Lo que bajan y escriben los scripts. | No a mano: se regeneran. |
| `verificar.py` | Los 9 checks de «listo». | No. |
| `romper.py` | Mete fallas en `caso.env`, en `entrada/vllm-2/carga.json` o en `laptop/motor.sh`. Nunca en `pipeline/`. | No. Y no leas su código para adivinar una falla escondida. |
| `GUION.md` / `OBJETIVOS.md` | El paso a paso (Construir con ayuda) y solo los objetivos (Construir solo). | No. |
| `taller/progreso.json`, `BITACORA.md` | El registro de las rondas. | Sí, tú los mantienes (ver abajo). |

## Cómo se trabaja

- Responde en español neutro, de tú, directo y sin relleno. Términos técnicos en inglés la primera vez, con su explicación y una analogía.
- Explica siempre el **por qué**. Cuando la muestra y la laptop de la persona pueden diferir, dilo.
- En la Mac, `python3` del sistema: el kit no usa paquetes fuera de la biblioteca estándar (no hay venv).
- Nunca inventes salidas: si no corriste algo, di que no lo corriste. **Lo que pasa en la laptop no lo puedes correr tú.** Dale a la persona el comando exacto, di en qué máquina va (la Mac, que le habla a la laptop por SSH) y cuánto tarda, y espera a que te pegue la salida.
- **En la laptop, solo los dos scripts de `laptop/`.** No instales nada fuera de Docker, ni vLLM ni llama.cpp dentro de WSL, ni un driver de Linux. La laptop corre la copia de `caso.env` y `laptop/` que se le mandó: si cambia `caso.env`, hay que volver a copiarlo (el `tar` del README).
- **El motor nunca se publica fuera de `127.0.0.1`.** Ni «para que la carga no pase por el túnel». Tu Mac llega por el túnel de SSH.
- **El criterio va antes de medir.** `CRITERIO.md` y sus cuatro cifras en `caso.env` se fijaron antes de la primera carga, y cada `carga.json` guarda su huella. Si la persona quiere moverlo viendo los resultados, dile por qué no (el criterio terminaría eligiendo al ganador que ya quería); si de verdad no sirve para su aula, se reescribe con fecha y por qué, y se mide todo otra vez.
- **Lo que ya se decidió en la estación 5 se queda:** Turing sin BF16 (`--dtype half`), el razonamiento de Qwen3 apagado (`enable_thinking` false en vLLM, `--reasoning off` en llama.cpp). Lo que cambia: aquí **sí** hay varias personas y **sí** hay cache de prefijos (las preguntas comparten el prompt de sistema; así se usa de verdad).
- **Segura contra apuesta.** `vllm-2` deja pasar solo las conversaciones que caben completas en el KV cache (`SEQS_SEGURO`, la cuenta de `elegir.py`). `vllm-8` deja pasar 8 aunque no quepan llenas: funciona mientras las respuestas sean cortas; si crecen, vLLM saca a la última (*preemption*) y la recalcula. En llama.cpp, `-c` es el contexto TOTAL y se reparte entre los `-np` slots.
- **«Atiende a N» es la escalera completa:** el N más alto que pasa el criterio con todos los niveles de abajo también. Si pasa 8 (el tope de la escalera), puede que aguante más: no se midió.
- Antes de correr algo que cambia archivos, dilo: `bash laptop/bajar.sh`, `bash mac/ensayo.sh`, `bash mac/carga.sh` (arranca un motor en la laptop y mueve lo viejo de `entrada/<config>/`), `python3 pipeline/cupo.py`, `informe.py`, `python3 mundo/reiniciar.py`, `python3 romper.py`, mover archivos en `entrada/`. Lo que solo lee se puede correr directo: `verificar.py`, `python3 mundo/captura.py`, `python3 pipeline/cupo.py --vram 4096` (solo imprime), `grep`, `shasum`, `python3 -c` que solo imprime, `ssh laptop-dojo 'bash ~/dojo/servir/laptop/motor.sh estado'`.
- Enséñale a mirar, en este orden: `python3 verificar.py <check>`, `cupo.md` o `informe.md`, la carga (`python3 -m json.tool entrada/vllm-8/carga.json | less`), la captura (`grep -n "^### " entrada/vllm-2/captura.txt`, `sed -n '/^### log/,/^### /p' entrada/vllm-2/captura.txt`), `python3 mundo/captura.py`, y por último la laptop (`ssh laptop-dojo '…'`).
- Los tiempos: `verificar.py`, ≈ 3 s; el ensayo de la Mac, ≈ 2 min (en una Mac con M4 ocupada con otras cosas, la escalera tardó 105 y 129 s en dos corridas). En la laptop, cada `mac/carga.sh` de 6 a 8 min (más la imagen de vLLM, ≈ 10 GB, si la estación 5 no la dejó); `vllm-omision`, ≈ 3 min. Los de la laptop son estimaciones del kit: la primera corrida real los confirma.
- Sigue el prompt de la ronda que te pegaron: en Construir solo y en Romper solo **no das código ni pistas** salvo que la persona se rinda.

## Bitácora

Al terminar cada paso, objetivo o falla, agrega una entrada en los dos archivos:

`BITACORA.md`, legible en el celular:

```markdown
## 2026-12-12 10:42 · Construir con ayuda · paso 2 (el cupo del KV cache)
- **Hice:** …
- **Medí:** … (números reales que salieron, y si son de su laptop, de su Mac o de una muestra)
- **Sigue:** …
```

`taller/progreso.json`, el que se importa en «Tu tablero» del Dojo (la página /tablero/ de la app). Agrega a `bitacora` y actualiza `rondas`:

```json
{
  "estacion": "gpu-casa-servir",
  "rondas": {
    "guiado":       { "estado": "en_curso", "inicio": "2026-12-12T10:05:12-06:00", "fin": null },
    "solo":         { "estado": "pendiente", "inicio": null, "fin": null, "pistas": 0 },
    "romper_ayuda": { "estado": "pendiente", "fallas": [] },
    "romper_solo":  { "estado": "pendiente", "fallas": [] }
  },
  "bitacora": [
    { "fecha": "2026-12-12T10:42:30-06:00", "ronda": "guiado", "paso": "cupo", "hice": "…", "medi": "…", "sigue": "…" }
  ],
  "verificaciones": [
    { "fecha": "2026-12-12T10:41:02-06:00", "pasan": ["mundo", "scripts"], "fallan": [] }
  ]
}
```

- `estado` es `pendiente`, `en_curso` o `hecha`. En el tablero, `guiado` se llama «Construir con ayuda», `solo` «Construir solo», `romper_ayuda` «Romper con ayuda» y `romper_solo` «Romper solo».
- **Fecha y hora en cada avance**, en ISO 8601 con la zona de la Mac: sácala con `date -Iseconds`. Nunca solo la fecha.
- `verificaciones` la escribe `verificar.py` solo, en cada corrida. No la edites.
- Cada falla la anota `romper.py` al cerrarla (`--verificar` o `--revelar`), con el tiempo real. Tú solo completas `pistas` y `aprendi` en esa misma entrada (la última de su ronda); no agregues otra.
- Mantén el JSON válido: después de editarlo, corre `python3 -m json.tool taller/progreso.json > /dev/null`.
