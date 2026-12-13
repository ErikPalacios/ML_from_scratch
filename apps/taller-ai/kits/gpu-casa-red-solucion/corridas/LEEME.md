# Corridas

## Lo de la Mac (real)

`mac-ensayo/` es de una corrida real del 2026-12-12 en una Mac con M4 (Docker Desktop 29.2.0, Compose 5.0.2, llama.cpp 1.1.0 de Homebrew, build 12774). Es el ensayo de `mac/ensayo.sh`: la casa entera (`casa/compose.yaml`: el gateway LiteLLM 1.111.0 con su Postgres, las métricas y un puente en lugar del motor) en Docker Desktop, con `llama-server -np 4` en Metal detrás del puente.

Quedan cuatro archivos:
- `captura.txt`: lo publicado, las llaves sin su secreto, lo que se alcanza por la IP de la Mac y lo que lee Prometheus;
- `sonda.json`;
- `carga.json`: directo y por el gateway (cada uno después de calentar), y la fila;
- `apagon-mac.txt`: el gateway parado 45 s y Prometheus viendo la caída.

Lo que se quitó:
- los secretos (el ensayo crea los suyos y los borra al final);
- el log completo de `llama-server`;
- `casa.env`, que es el que escribe `plan.py`.

La IP de la Mac es la de su red de ese día. Las cifras de la página salen de los logs de `probar.sh`, no de aquí: esto queda como referencia.

Lo que enseñó el ensayo, y en lo que se apoya el diseño:

- **El gateway arranca lento la primera vez.** Baja la imagen (≈ 1 GB) y corre las migraciones de Postgres. Por eso `casa.sh` espera hasta 180 s.
- **El nombre del modelo.** `gateway.yaml` le pide al motor `motor`. Que `llama-server` lo acepte se comprobó: contesta con otro nombre. A vLLM se le dan dos nombres (`--served-model-name <config> motor`); eso sale de su documentación y no se probó.
- **Calentar, y no creerle a una sola corrida.** Sin calentar, la primera tanda salió más lenta que la segunda (el motor en frío). Por eso `carga.sh` calienta los dos caminos. Aun así, la primera ola (las 4 personas llegan juntas) cambia de una tanda a otra:

  | Corrida | Directo (túnel) | Red (gateway) | Calentamiento |
  |---|---|---|---|
  | 1 | ≈ 110 ms | ≈ 375 ms | solo el túnel |
  | 2 (la de aquí) | ≈ 320 ms | ≈ 125 ms | los dos caminos |

  Con 12 preguntas, el p95 es esa ola. Así que en la Mac, «lo que suma la red» es ruido. En la laptop, con 24 por tanda, puede pasar lo mismo: la hoja pide repetir `carga.sh` si la diferencia sale chica o negativa.
- **La caída se ve.** Con el gateway parado 45 s, Prometheus marcó `up == 0` en varias lecturas seguidas (`muestras_en_cero`).

## Lo de la laptop del dueño

Aquí va `laptop.log` cuando el dueño corra la hoja de la fase A8 (`docs/plan-dojo-gpu-casa-y-borde.md`, «Fase A8: lo que quedó»). Lleva una sección por comando, con la salida pegada tal cual:

```
### m8 kit
(lo que imprimió traer.sh kit)

### w8 leer
…
```

Secciones que lee `contenido.py`:

- **En la Mac, contra la laptop:**
  - `m8 kit`: `plan.py` y `traer.sh kit`;
  - `m8 subir`: `casa.sh secretos`, `subir`, `llaves` y `estado`;
  - `m8 red`: `traer.sh red`, `estado` y `llaves`.
- **En Windows de la laptop, PowerShell como administrador:**
  - `w8 leer` y `w8 abrir`: `red.ps1`;
  - `w8 arranque`: `arranque.ps1 instalar` y `leer`;
  - `w8 a-mano`: lo que viste en Autologon, en las horas activas y en el BIOS, en tus palabras, y lo que dijo `wsl --shutdown`.
- **En la Mac:**
  - `m8 sonda`: `traer.sh sonda` y `puertas.py`;
  - `m8 internet`: lo que viste en el router y en el celular, en tus palabras;
  - `m8 carga`: `carga.sh`, completo;
  - `m8 apagon`: `apagon.sh`, completo;
  - `m8 apagon-traer`: `apagon.sh traer` y `arranque.py`;
  - `m8 vigilar`: `traer.sh vigilar` y los objetivos de Prometheus;
  - `m8 verificar`: `informe.py` y `verificar.py`.

La que falte se queda como «Salida pendiente» en la página.

Junto se guardan los archivos mismos, **sin `secretos/`**:
- de `entrada/`: `red-windows.txt`, `red-wsl.txt`, `sonda.json`, `carga.json` y `apagon/{mac,laptop}.txt`;
- `puertas.md`, `arranque.md` e `informe.md`.

Antes de guardar `red-windows.txt` en el repositorio, cambia el nombre de la red Wi-Fi si no quieres que se vea. Los modelos no van al repositorio.

Después:

1. `python3 contenido.py <carpeta de probar.sh>`.
2. Revisar los supuestos contra lo real:
   - los nombres de las propiedades de `Get-NetFirewallHyperVRule` (`Profiles`, `Protocol`, `LocalPorts`, `RemoteAddresses`): si salen otros, se ajusta `reglas()` en `pipeline/puertas.py` y la muestra;
   - que en mirrored lo publicado por Docker en `0.0.0.0` se alcance desde la red;
   - el nivel de arranque (si el BIOS trae la opción, el informe debe decir `sola`; el criterio pide al menos `con-boton`);
   - los tiempos de `CLAUDE.md`, del README y de la página.
3. Si `ARRANQUE_MAX_MIN=5` no alcanza, `arranque.md` dice qué tramo se come el tiempo. O se ataca ese tramo, o se reescribe `CRITERIO.md` con fecha y por qué, y se mide otra vez. La raya no se mueve después de medir.

La hoja de corrida del dueño (los comandos en orden, en qué máquina, cuánto tardan y qué pegar) está en `docs/plan-dojo-gpu-casa-y-borde.md`, sección «Fase A8: lo que quedó».
