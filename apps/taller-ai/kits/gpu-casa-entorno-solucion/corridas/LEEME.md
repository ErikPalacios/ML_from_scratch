# Corridas en la laptop del dueño

Aquí va `laptop.log` cuando el dueño corra la hoja de la fase A2 (`docs/plan-dojo-gpu-casa-y-borde.md`, «Fase A2: lo que quedó»). Una sección por comando, con la salida pegada tal cual:

```
### w4 driver
(la salida de nvidia-smi --query-gpu=name,driver_version --format=csv,noheader)

### w4 wsl
…
```

Secciones que lee `contenido.py`:

- En PowerShell de la laptop: `w4 driver`, `w4 wsl`, `w4 preparar` y `w4 reenvio` (este último solo si la red es NAT).
- En la terminal de Ubuntu: `u4 sshd`.
- En la Mac, contra la laptop: `m4 ssh`, `m5 copiar`, `m5 instalar`, `m5 gpu`, `m6 revisar`, `m7 probar-ssh`, `m8 carga`.
- En la Mac, con las capturas de la laptop: `m9 verificar`.

La que falte se queda como «Salida pendiente» en la página.

Las capturas mismas se guardan junto: `equipo.json` (la ficha de la estación 1), `entorno-crudo.txt`, `mac-ssh.txt` y `calor-crudo.txt`.

Después:

1. `python3 contenido.py <carpeta de probar.sh>`.
2. Revisar que los textos con supuestos sigan siendo ciertos con la laptop de verdad: el mapa, los precálculos «carga» y «caida», los tiempos de `CLAUDE.md` y el repaso.
3. Revisar `caso.env`: `CAIDA_MAX_PCT` y `TEMP_OJO` son supuestos.
