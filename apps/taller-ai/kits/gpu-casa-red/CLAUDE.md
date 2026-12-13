# Dojo de entrenamiento ML engineer's · Tu GPU en casa · Estación 8: Tu GPU para toda la casa

Este es un mini-proyecto de práctica. Un profesor tiene una laptop gamer de 2020: RTX 2060 de 6 GB (Turing), sin batería, con Windows y Ubuntu en WSL2. En las estaciones 6 y 7 sirvió Qwen3-4B a varias personas a la vez y eligió una configuración estable (`entrada/informe-a6.json` y `entrada/estable-a7.json`). Hasta ahora, su Mac usaba la GPU por un túnel de SSH. Aquí la laptop pasa a ser **el servidor de la casa**:

- cualquier equipo de su red pregunta por un **gateway** (LiteLLM, el de IA Privada 4) con su **llave**;
- su Mac lo vigila con **Prometheus** (el de IA Privada 7);
- todo vuelve solo después de un **corte de luz**;
- y nada queda expuesto a internet.

Un criterio escrito ANTES de medir (`CRITERIO.md`) dice cuándo la casa está «lista».

En la Mac se escriben cuatro cosas:

- `pipeline/plan.py`: `motor`, `publicar` y `env` (paso 1) → `plan.json`, `plan.md` y `casa/casa.env`.
- `pipeline/puertas.py`: `escuchas` y `reglas` (paso 3), `alcance` y `auditar` (paso 4) → `puertas.json` y `puertas.md`. Vienen dados `leer_red`, `avisos`, `pruebas_http`, `markdown` y `revisar`.
- `pipeline/informe.py`: `resumir` y `comparar` (paso 5), `veredicto` (paso 7) → `informe.json` y `informe.md`.
- `pipeline/arranque.py`: `eventos`, `linea` y `cumple` (paso 6) → `arranque.json` y `arranque.md`. Vienen dados `desfase`, `revisar` y `markdown`.

`mundo/aula.py` (la carga), `mundo/sonda.py` (la Mac toca cada puerta) y `mundo/simulacro.py` (el apagón) se dan hechos.

La persona con la que trabajas está aprendiendo; tu trabajo es que **entienda**, no que termine rápido.

**Qué es de verdad y qué no.** Lo que corre en la Mac es real:

- los checks (con entradas armadas a mano y con las muestras);
- el ensayo de `mac/ensayo.sh`: el mismo `casa/compose.yaml` en Docker Desktop, con llama-server de Homebrew detrás de un puente en vez del motor de la laptop. Corren de verdad el gateway con Postgres, las tres llaves, la sonda contra la IP de la Mac, la carga, Prometheus y una caída simulada (se paran el gateway y las métricas 45 s).

Pero en `entrada/` y en `mundo/muestras/` hay **MUESTRAS**: la red de Windows y de WSL, la sonda, la carga y el apagón, con la forma exacta de los reales, escritos por `hacer_muestras.py` de la solución. **No son de ninguna laptop.** IPs, tiempos y TTFT son inventados a propósito. Mientras la persona no traiga lo suyo, los `.md` lo dicen («MUESTRA del kit»). Siempre que muestres un número, di si viene de su laptop, de su Mac (el ensayo) o de una muestra.

En el ensayo, la sonda marca `maestra_en_mac: true`. Es lo esperado: la Mac hace de laptop y tiene la maestra en `corridas/mac-ensayo/secretos/`, que el ensayo borra al final. Con la laptop real tiene que salir `false`.

## Qué es cada cosa

| Carpeta o archivo | Qué es | ¿Se toca? |
|---|---|---|
| `casa/compose.yaml` | Corre en la laptop (`~/dojo/casa`). Proyecto `dojo-casa`: `motor-llama` o `motor-vllm` (perfiles; alias `motor`), `gateway` (LiteLLM 1.111.0), `postgres` (sin puertos) y `metricas`. Todos con `restart: unless-stopped`. Los puertos se publican con `${*_PUBLICA}` de `casa/casa.env`. | **No.** |
| `casa/gateway.yaml` | Un modelo, `aula` → `openai/motor` en `http://motor:8000/v1`. La maestra y la base, con `os.environ/`. `/metrics` pide llave. No guarda las preguntas del aula. | **No.** |
| `casa/casa.env` | Lo escribe `pipeline/plan.py`. Lo lee `docker compose --env-file`. | No a mano: se regenera. |
| `laptop/casa.sh` | `secretos`, `subir`, `llaves`, `estado`, `bajar`. Los secretos van a `~/dojo/casa/secretos/` con permisos 600. | **No.** |
| `laptop/llaves.py` | Crea `aula` (solo el modelo `aula`, `rpm_limit` = `AULA_RPM`), `profe` y `prometheus` (usuario `prometheus-lector`, rol `proxy_admin_viewer`, sin modelos) con la maestra, en la laptop. `--listar` las enseña sin el secreto. | **No.** |
| `laptop/metricas.py` | El exportador en el 9400: `/metrics` con token (`hmac.compare_digest`), `/salud` sin token. Publica `dojo_gpu_*` (de `nvidia-smi`), `dojo_motor_arriba` y las del motor. Un `[N/A]` se salta. | **No.** |
| `laptop/al-arrancar.sh` | Lo corre la tarea programada. Anota `windows-arranco` (y el evento 6008 si se apagó de golpe), `tarea quien=…`, `docker`, `motor-listo` y `gateway-listo` → `~/dojo/casa/arranques/`. Termina en `exec sleep infinity`, para que WSL no apague Ubuntu. | **No.** |
| `windows/red.ps1` | `-Accion leer|abrir|cerrar`. En *mirrored*: `New-NetFirewallHyperVRule` (VMCreatorId de WSL, `-Profiles Private`, `-RemoteAddresses <tu subred>`). En NAT: `portproxy` + `New-NetFirewallRule -Profile Private -RemoteAddress LocalSubnet`. Se niega a abrir si la red está en Pública. → `C:\dojo-casa\red.txt`. ASCII. | **No.** |
| `windows/arranque.ps1`, `windows/al-iniciar.ps1` | La tarea `Dojo-Casa-Arranque` (al iniciar sesión, nivel más alto, sin límite de tiempo) y `.wslconfig` (`instanceIdleTimeout=-1`; en Windows 11 también `vmIdleTimeout=-1`). `al-iniciar.ps1`: `C:\Program Files\WSL\wsl.exe`, el reenvío en NAT y `LockWorkStation`. ASCII. | **No.** |
| `mac/traer.sh`, `mac/carga.sh`, `mac/apagon.sh` | Lo que corre en la Mac contra la laptop. La IP sale de `ssh -G laptop-dojo` (o de `LAPTOP_IP`). | **No.** |
| `mac/prometheus/` | Prometheus en la Mac (`127.0.0.1:9980`), proyecto `dojo-vigilancia`. Los objetivos van en `objetivos/*.json` (los escribe `traer.sh vigilar`) y las llaves en `/secretos`. Tiene cuatro reglas de alerta. | **No.** |
| `mac/ensayo.sh`, `mac/ensayo-compose.yaml`, `mac/puente.py` | La casa en la Mac → `corridas/mac-ensayo/`. | **No.** |
| `entrada/` | Lo de la laptop y lo que midió la Mac. Vienen MUESTRAS. `entrada/anteriores/` guarda las viejas. | Solo para poner lo real. |
| `secretos/` (en la Mac) | Solo `aula.llave`, `prometheus.llave` y `metricas.token`. **Nunca la maestra.** | No a mano. |
| `mundo/` | `comun.py`, `aula.py`, `sonda.py`, `simulacro.py`, `preguntas.json` (las 48 de la estación 6, con su sha256), `muestras/` (y `muestras/rotos/`: cuatro que salen mal), `reiniciar.py` y el esqueleto. | **No.** |
| `caso.env` | Las imágenes, las puertas, las llaves, la carga y el criterio. | Solo si un arreglo lo pide. **El criterio, nunca** después de medir. |
| `CRITERIO.md` | El criterio en palabras, y lo que no mide. | **No** (si de verdad cambia: fecha, por qué, y se vuelve a medir todo). |
| `pipeline/*.py` | Pasos 1 y 3–7. El contrato va arriba de cada uno. | **Sí.** |
| `verificar.py` | Los 10 checks de «listo». | No. |
| `romper.py` | Mete fallas en `caso.env`, en los `.ps1`, en `mac/traer.sh` o en `entrada/apagon/`. Nunca en `pipeline/` ni en la laptop. | No. Y no leas su código para adivinar una falla escondida. |
| `GUION.md` / `OBJETIVOS.md` | El paso a paso (Construir con ayuda) y solo los objetivos (Construir solo). | No. |
| `taller/progreso.json`, `BITACORA.md` | El registro de las rondas. | Sí, tú los mantienes (ver abajo). |

## Cómo se trabaja

### Cómo hablas

- Responde en español neutro, de tú, directo y sin relleno. La primera vez que uses un término técnico en inglés, explícalo y da una analogía.
- Explica siempre el **por qué**. Cuando la muestra y la laptop de la persona pueden diferir, dilo.

### Qué puedes correr y qué no

- En la Mac, usa el `python3` del sistema: el kit no usa paquetes fuera de la biblioteca estándar (no hay venv).
- **Nunca inventes salidas.** Si no corriste algo, di que no lo corriste.
- **Lo que pasa en la laptop no lo puedes correr tú.** Dale a la persona el comando exacto y di dónde va: la Mac, que le habla a la laptop por SSH, o PowerShell de Windows como administrador. Di cuánto tarda y espera a que te pegue la salida.
- **En la laptop, solo los scripts de `laptop/` y `windows/`.**
  - No instales nada. No cambies el driver. No toques el BIOS ni el software del fabricante.
  - Dos cosas las hace la persona a mano, y tú solo le dices dónde están:
    - Autologon de Sysinternals: la persona escribe su contraseña ahí, nunca en el chat ni en un archivo.
    - La opción del BIOS de prender al volver la corriente (F10 al prender, en las HP): solo se mira, y se prende si existe.
  - **No pidas ni escribas contraseñas.**
- Antes de correr algo que cambia archivos, dilo:
  - `bash mac/ensayo.sh` (≈ 6 min; levanta y tumba contenedores en la Mac);
  - `bash mac/traer.sh …` (mueve lo viejo de `entrada/`);
  - `bash mac/carga.sh`, `bash mac/apagon.sh`;
  - `python3 pipeline/*.py`, `python3 mundo/reiniciar.py`, `python3 romper.py`.
- Lo que solo lee se puede correr directo:
  - `verificar.py`, `grep`, `head`, `cat entrada/*.txt`, `python3 -c` que solo imprime;
  - `curl -s http://127.0.0.1:9980/api/v1/targets`;
  - `ssh laptop-dojo 'bash ~/dojo/casa/laptop/casa.sh estado'`.

### Las llaves y lo que se publica

- **La maestra nunca sale de la laptop.** Con ella se crean llaves y se ve todo el gateway. A la Mac solo llegan `aula.llave`, `prometheus.llave` y `metricas.token` (`traer.sh llaves`). Si la persona quiere administrar, lo hace con `ssh laptop-dojo` y `casa.sh llaves`. Nunca imprimas una llave completa: muestra `sk-…` y los últimos 4.
- **El motor no se publica en la red.** No pide llave, así que quien lo alcance usa la GPU sin pasar por el gateway: sin tope y sin que nadie lo cuente. Va en `127.0.0.1:8000`, y la Mac llega por el túnel solo para medir la vara.
- **Postgres no se publica.** Guarda las llaves del gateway.

### La red y el firewall

- **Las puertas se abren solo en la red Privada.** La regla `Dojo-Casa` es `-Profiles Private` (Hyper-V) o `-Profile Private` (Windows), y solo desde la subred de la casa.
  - Si «no funciona», casi siempre la red de la casa está como Pública. El arreglo es `Set-NetConnectionProfile -InterfaceAlias <la de red.txt> -NetworkCategory Private`, nunca abrir la regla a `Any`.
  - La regla `WSL-SSH` de la estación 2 puede estar en `Any`. `puertas.py` da un aviso con el comando para dejarla en Private.
- **Mirrored contra NAT.**
  - En *mirrored* (Windows 11 22H2 o más nuevo), Ubuntu usa la misma IP que Windows. El firewall de Hyper-V bloquea por omisión lo que entra (`DefaultInboundAction` = `Block`). Por eso hace falta una regla de Hyper-V; la de Windows no basta.
  - En NAT (Windows 10), Ubuntu tiene su propia IP (172.x), que cambia en cada arranque. `portproxy` la reenvía y `al-iniciar.ps1` la rehace en cada inicio de sesión.
  - Si la persona tiene Windows 11 y *mirrored* no levanta, que lo diga y se sigue en NAT.
- **Dos vistas que coinciden.** Lo que dice la laptop (quién escucha, el firewall, el perfil) y lo que ve la Mac (la sonda) tienen que dar lo mismo. Si no coinciden, no se elige una: se busca por qué. Puede ser otro programa en ese puerto, una regla vieja o la red de invitados del router.
- **Internet, nada.** No hay reenvío de puertos en el router y UPnP va sin reglas. Se prueba con el celular en datos móviles. Ningún script lo puede probar desde dentro de la casa: se anota en la bitácora.

### El arranque después de un corte de luz

- La tarea va **al iniciar sesión** (`-AtLogOn`), con Autologon. «Al arrancar» corre en la sesión 0, y las notas de WSL dicen que lanzar WSL desde ahí no funciona.
- La tarea llama a `C:\Program Files\WSL\wsl.exe`, el de la Store, no al de `System32`.
- Ubuntu sigue vivo porque `al-arrancar.sh` se queda en `sleep infinity` y por `.wslconfig`. Un servicio de systemd no mantiene viva a WSL.
- La sesión inicia sola y por eso `al-iniciar.ps1` bloquea la pantalla. Dile a la persona lo que eso significa: quien prenda la laptop entra a la sesión hasta que se bloquea (unos segundos). La contraseña queda guardada como secreto LSA, que un administrador puede leer.
- **Windows Update reinicia.** Las horas activas (hasta 18 h) evitan que reinicie en clase. Un reinicio es un «corte» más: todo vuelve solo.

### Dos relojes y el criterio

- **Dos relojes.** La Mac anota lo que ve (cae, vuelve, primera respuesta) y la laptop lo que hace (Windows arrancó, Docker, motor, gateway), cada una con su hora y su zona. `apagon.sh` mide el desfase antes de empezar, y `arranque.py` lo resta. Nunca restes horas de dos máquinas sin el desfase.
- **El criterio va antes de medir.** `CRITERIO.md` y sus cifras en `caso.env` se fijaron antes de medir, y `carga.json` y el simulacro guardan su huella. Si la persona quiere mover la raya después de ver el resultado, dile por qué no. Si de verdad no sirve, se reescribe con fecha y por qué, y se mide todo otra vez.
- **La vara es del mismo día, y las dos igual de calientes.** `carga.sh` corre «directo» por el túnel justo antes de «red», y antes de cada una, esa misma tanda sin anotar (calentar): sin calentar, en el ensayo de la Mac la primera tanda salió más lenta que la segunda. El sobrecosto se mide contra lo directo de ese día, no contra la estación 6.
- **La primera ola manda en un p95 con pocas preguntas.** Todas las personas llegan juntas, y esa ola cambia de una tanda a otra: en dos ensayos de la Mac salió en ≈ 110 y ≈ 320 ms por el túnel, y en ≈ 375 y ≈ 125 por el gateway. Si lo que suma la red sale chico o negativo, es ruido: que corra `carga.sh` otra vez y mire si el signo se sostiene. Lo que importa es que no sume cientos de ms de forma repetida.
- **429 no es una fila.** Si el gateway contesta 429, es el tope por minuto de la llave (`AULA_RPM`): LiteLLM rechaza al momento, no hace esperar. La fila la hace el motor (llama.cpp «deferred», vLLM «waiting»). Si sale 429 con la carga del caso, el tope está mal puesto.

### Cómo enseñas a mirar

Enséñale a mirar en este orden:

1. `python3 verificar.py <check>`;
2. `plan.md`, `puertas.md`, `informe.md`, `arranque.md`;
3. lo que trajo de la laptop (`sed -n '/^### reglas/,/^### reenvios/p' entrada/red-windows.txt`, `cat entrada/apagon/*.txt`);
4. Prometheus (`open http://127.0.0.1:9980/targets`);
5. y por último la laptop (`ssh laptop-dojo '…'`).

### Cuánto tarda cada cosa

| Qué | Cuánto |
|---|---|
| `verificar.py` | ≈ 2 s |
| El ensayo de la Mac | ≈ 6 min |
| La primera subida en la laptop | ≈ 3 min |
| `carga.sh` | ≈ 6 min |
| El simulacro | ≈ 10 min, más lo que tarde la laptop en volver |

Son estimaciones del kit: la primera corrida real las confirma.

### Las rondas

Sigue el prompt de la ronda que te pegaron. En Construir solo y en Romper solo **no das código ni pistas**, salvo que la persona se rinda.

## Bitácora

Al terminar cada paso, objetivo o falla, agrega una entrada en los dos archivos:

`BITACORA.md`, legible en el celular:

```markdown
## 2026-12-14 10:42 · Construir con ayuda · paso 4 (las puertas)
- **Hice:** …
- **Medí:** … (números reales que salieron, y si son de su laptop, de su Mac o de una muestra)
- **Sigue:** …
```

`taller/progreso.json`, el que se importa en «Tu tablero» del Dojo (la página /tablero/ de la app). Agrega a `bitacora` y actualiza `rondas`:

```json
{
  "estacion": "gpu-casa-red",
  "rondas": {
    "guiado":       { "estado": "en_curso", "inicio": "2026-12-14T10:05:12-06:00", "fin": null },
    "solo":         { "estado": "pendiente", "inicio": null, "fin": null, "pistas": 0 },
    "romper_ayuda": { "estado": "pendiente", "fallas": [] },
    "romper_solo":  { "estado": "pendiente", "fallas": [] }
  },
  "bitacora": [
    { "fecha": "2026-12-14T10:42:30-06:00", "ronda": "guiado", "paso": "puertas", "hice": "…", "medi": "…", "sigue": "…" }
  ],
  "verificaciones": [
    { "fecha": "2026-12-14T10:41:02-06:00", "pasan": ["mundo", "scripts"], "fallan": [] }
  ]
}
```

- `estado` puede ser `pendiente`, `en_curso` o `hecha`.
- En el tablero, las rondas se llaman así: `guiado` es «Construir con ayuda», `solo` es «Construir solo», `romper_ayuda` es «Romper con ayuda» y `romper_solo` es «Romper solo».
- **Pon fecha y hora en cada avance**, en ISO 8601 con la zona de la Mac. Sácala con `date -Iseconds`. Nunca pongas solo la fecha.
- `verificaciones` la escribe `verificar.py` solo, cada vez que corre. No la edites.
- Cada falla la anota `romper.py` al cerrarla (`--verificar` o `--revelar`), con el tiempo real. Tú solo completas `pistas` y `aprendi` en esa misma entrada (la última de su ronda). No agregues otra.
- Mantén el JSON válido. Después de editarlo, corre `python3 -m json.tool taller/progreso.json > /dev/null`.
