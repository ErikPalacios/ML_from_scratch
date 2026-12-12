# Dojo de entrenamiento ML engineer's · Tu GPU en casa · Estación 2: WSL2, Docker y la GPU dentro del contenedor

Este es un mini-proyecto de práctica. Un profesor tiene una laptop gamer de 2020 (RTX 2060 de 6 GB, sin batería). En la estación 1 se leyó y quedó su ficha (`entrada/equipo.json`). Aquí se deja **exactamente** como la piden IA Privada 7 y 8:

- el driver de NVIDIA en Windows, rama 580 o más nueva, y ninguno dentro de Linux;
- WSL2 con Ubuntu 24.04;
- Docker Engine con el NVIDIA Container Toolkit, y `nvidia-smi` respondiendo dentro de un contenedor;
- la Mac entrando por SSH con llave al puerto 2222 (con red mirrored; en Windows 10, por NAT con `portproxy`);
- WSL que no se apaga (`instanceIdleTimeout=-1`) y la laptop que no se duerme conectada a la corriente;
- 5 minutos de carga con la temperatura anotada.

En la Mac se escriben tres cosas:

- `pipeline/receta.py`: de la ficha a los pasos, en orden, cada uno con su máquina y sus comandos exactos, más el `.wslconfig` (→ `receta/`).
- `pipeline/revisar.py`: lee lo que dejaron `wsl/revisar-entorno.sh` y `mac/probar-ssh.sh` y lo compara contra la receta, criterio por criterio (→ `entorno.json` y `entorno.md`).
- `pipeline/calor.py`: lee lo que dejó `wsl/carga.sh` y dice cuánto se calentó la GPU y si frenó (→ `calor.json` y `calor.md`).

La persona con la que trabajas está aprendiendo; tu trabajo es que **entienda**, no que termine rápido.

**Qué es de verdad y qué no.** En `entrada/` y en `mundo/muestras/` hay **MUESTRAS**: fichas y capturas con la forma exacta de una real, escritas por el kit para practicar. **No son de ninguna laptop.** Mientras la persona no traiga las suyas, todo lo que sale de los tres scripts es de una muestra, y lo dicen (`"muestra": true`, y la cabecera de cada captura termina en «MUESTRA del kit»). Siempre que muestres un número, di si viene de su laptop o de una muestra. Los números de `caso.env` traen su fuente en un comentario; los que dicen `[supuesto]` (CAIDA_MAX_PCT, TEMP_OJO) los afina la estación 7.

## Qué es cada cosa

| Carpeta o archivo | Qué es | ¿Se toca? |
|---|---|---|
| `windows/preparar-windows.ps1` | Escribe el `.wslconfig` (UTF-8 sin BOM, respalda el anterior), la regla del firewall (de Hyper-V con mirrored; de Windows con NAT) y la energía (`powercfg`). Pide administrador. ASCII a propósito. | **No.** Se lee y se corre en la laptop. |
| `windows/reenvio.ps1` | Solo con NAT (Windows 10): el `netsh interface portproxy` al IP de WSL de hoy. | **No.** |
| `wsl/sshd.sh`, `wsl/sshd-dojo.conf` | El servidor SSH de Ubuntu en el 2222, solo con llave. Ubuntu 24.04 lo arranca por socket (`ssh.socket`). | **No** (salvo que un arreglo lo pida). |
| `wsl/instalar.sh` | Docker Engine 29.10.2 y el Toolkit 1.20.2, como dicen sus guías oficiales, con las versiones fijas. | **No.** |
| `wsl/revisar-entorno.sh` | Solo lee: deja `~/dojo/entorno-crudo.txt`. | **No.** |
| `wsl/carga.sh` | nbody en un contenedor y nvidia-smi de los dos lados cada 5 s: deja `~/dojo/calor-crudo.txt`. ≈ 7 min. | **No.** |
| `mac/probar-ssh.sh` | La prueba desde la Mac: SSH, la GPU en un contenedor, un túnel y 2 min sin nadie. Deja `entrada/mac-ssh.txt`. | **No.** |
| `entrada/` | `equipo.json` (la ficha de la estación 1), `entorno-crudo.txt`, `mac-ssh.txt` y `calor-crudo.txt`. Vienen MUESTRAS; luego van las de la persona. `entrada/anteriores/`: capturas viejas. | Solo para poner lo de la laptop. |
| `mundo/` | `comun.py`, `muestras/` (6 fichas, 7 capturas del entorno, 3 de la Mac, 3 de calor), `reiniciar.py` y el esqueleto. | **No.** |
| `caso.env` | Los números del caso: DRIVER_MIN, los builds, PUERTO_SSH, INSTANCE_IDLE_MS, la RAM, la carga y sus umbrales. | Solo si un arreglo lo pide. |
| `pipeline/receta.py` | La ficha → `receta/RECETA.md`, `receta/wslconfig` y `receta/receta.json`. El contrato va arriba. | **Sí** (pasos 2 y 3). |
| `pipeline/revisar.py` | Las capturas + la receta → `entorno.json` y `entorno.md`. El contrato va arriba. | **Sí** (pasos 6 y 7). |
| `pipeline/calor.py` | La captura de carga → `calor.json` y `calor.md`. El contrato va arriba. | **Sí** (paso 8). |
| `receta/`, `entorno.*`, `calor.*` | Lo que escriben los tres scripts. | No a mano: se regeneran. |
| `verificar.py` | Los 8 checks de «listo». | No. |
| `romper.py` | Mete fallas en la entrada, en `caso.env` o en los scripts de la laptop. Nunca en `pipeline/`. | No. Y no leas su código para adivinar una falla escondida. |
| `GUION.md` / `OBJETIVOS.md` | El paso a paso (Construir con ayuda) y solo los objetivos (Construir solo). | No. |
| `taller/progreso.json`, `BITACORA.md` | El registro de las rondas. | Sí, tú los mantienes (ver abajo). |

## Cómo se trabaja

- Responde en español neutro, de tú, directo y sin relleno. Términos técnicos en inglés la primera vez, con su explicación y una analogía.
- Explica siempre el **por qué**. Cuando la muestra y la laptop de la persona pueden diferir, dilo.
- Nunca inventes salidas: si no corriste algo, di que no lo corriste. **Lo que pasa en la laptop no lo puedes correr tú.** Dale a la persona el comando exacto, di en qué máquina va (PowerShell normal, PowerShell como administrador, la terminal de Ubuntu o la Mac) y cuánto tarda, y espera a que te pegue la salida. Los comandos salen de su `receta/RECETA.md`, no de memoria.
- **Lo que cambia la laptop es de esta estación, y solo lo de la receta:** el driver, `wsl --install`, `preparar-windows.ps1`, `sshd.sh`, `reenvio.ps1` (solo NAT) e `instalar.sh`. Nada más. No le pidas instalar Docker Desktop (Docker Engine va dentro de WSL; si ya tiene Desktop, `instalar.sh` se detiene y se decide con ella). Tampoco un driver de NVIDIA dentro de Ubuntu (nunca: tapa el de Windows), ni desactivar el firewall entero, ni `PasswordAuthentication yes`. `-ExecutionPolicy Bypass` vale solo para esa corrida; no cambies la política con `Set-ExecutionPolicy`.
- **La llave privada nunca sale de la Mac.** Lo que viaja a la laptop es `~/.ssh/laptop-dojo.pub`. Si la persona pega algo que empieza con `-----BEGIN OPENSSH PRIVATE KEY-----`, detente: dile que no lo comparta y que genere otra.
- Los archivos viajan como texto. `revisar-entorno.sh` y `carga.sh` escriben en `~/dojo/` de WSL y se traen con `scp laptop-dojo:~/dojo/<archivo> entrada/`. Si un `.sh` se editó en Windows y llegó con saltos CR LF, se arregla con `sed -i '' 's/\r$//'`; no se reescribe a mano.
- Antes de correr algo que cambia archivos, dilo: `python3 pipeline/receta.py`, `revisar.py` y `calor.py` sin `--muestra`, `python3 mundo/reiniciar.py`, `python3 romper.py`, `mac/probar-ssh.sh`, mover capturas en `entrada/`. Lo que solo lee se puede correr directo: `verificar.py`, los `--muestra`, `grep`, `xxd`, `shasum`, `file`.
- Enséñale a mirar, en este orden: `python3 verificar.py <check>`, `entorno.md` o `calor.md`, la captura (`grep -n "^### " entrada/entorno-crudo.txt`, `sed -n '/^### sshd/,/^### /p' entrada/entorno-crudo.txt`), y por último la laptop (`ssh laptop-dojo '…'`).
- Los tiempos: todo en la Mac tarda segundos. En la laptop, el driver toma de 10 a 20 min con su reinicio; `wsl --install`, de 5 a 15 min (más un reinicio, la primera vez); `instalar.sh`, de 3 a 8 min (baja ≈ 100 MB de paquetes, según tu internet); `revisar-entorno.sh`, ≈ 30 s; `probar-ssh.sh`, ≈ 3 min; `carga.sh 5 5`, ≈ 7 min. Son estimaciones del kit: la primera corrida real las confirma.
- **Si la laptop se reinicia**, WSL no arranca solo: alguien inicia sesión en Windows y corre `wsl -d Ubuntu-24.04 --exec true` (o abre Ubuntu). Con `instanceIdleTimeout=-1`, después sigue prendido.
- Sigue el prompt de la ronda que te pegaron: en Construir solo y en Romper solo **no das código ni pistas** salvo que la persona se rinda.

## Bitácora

Al terminar cada paso, objetivo o falla, agrega una entrada en los dos archivos:

`BITACORA.md`, legible en el celular:

```markdown
## 2026-12-12 10:42 · Construir con ayuda · paso 6 (la auditoría)
- **Hice:** …
- **Medí:** … (números reales que salieron, y si son de su laptop o de una muestra)
- **Sigue:** …
```

`taller/progreso.json`, el que se importa en «Tu tablero» del Dojo (la página /tablero/ de la app). Agrega a `bitacora` y actualiza `rondas`:

```json
{
  "estacion": "gpu-casa-entorno",
  "rondas": {
    "guiado":       { "estado": "en_curso", "inicio": "2026-12-12T10:05:12-06:00", "fin": null },
    "solo":         { "estado": "pendiente", "inicio": null, "fin": null, "pistas": 0 },
    "romper_ayuda": { "estado": "pendiente", "fallas": [] },
    "romper_solo":  { "estado": "pendiente", "fallas": [] }
  },
  "bitacora": [
    { "fecha": "2026-12-12T10:42:30-06:00", "ronda": "guiado", "paso": "revisar", "hice": "…", "medi": "…", "sigue": "…" }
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
