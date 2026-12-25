# La planta en tu Mac

Un contenedor de Docker que hace de dos equipos: el **PLC**, la computadora que manda en la máquina, y la **computadora de la línea**, un Linux donde tu programa corre como servicio. El PLC es de software (OpenPLC Runtime), pero compila y corre tu `celda.st` de verdad y habla Modbus TCP de verdad. La banda, los sensores y la cámara son simulados.

## Antes de empezar: el espacio

Mide esto en tu Mac con `docker images` y `docker ps -s`.

| | Se baja | Ocupa |
|---|---|---|
| La imagen (PLC, compilador, Linux) | ≈ 230 MB | 959 MB |
| Las librerías de tu programa, la primera vez | ≈ 52 MB | ≈ 230 MB |

Necesitas Docker (probado con Docker 29.2 en una Mac M4) y `uv`. El contenedor usa entre 180 MB de memoria, con el PLC solo, y 680 MB con el servicio, porque la cámara de mentiras guarda sus dibujos en memoria.

## Prender y apagar

```bash
bash arranca.sh                    # con tu ../pipeline/plc/celda.st; también sirve para cambiarlo sin apagar
bash arranca.sh ../otra-celda.st   # con otro. Siempre dice en pantalla cuál cargó
bash limpia.sh                     # borra el contenedor y todo lo de adentro
bash limpia.sh --imagen            # y además la imagen
```

## Conectar: el PLC

```bash
bash prueba_st.sh                  # la lógica sola, en 5 segundos, con el reloj adelantado a mano
uv run prueba_plc.py               # los ocho casos en el PLC y en tiempo real (≈ 3 min); prueba_plc.py 3 corre solo el tercero
uv run maquina.py                  # la banda, para que del otro lado conteste tu servicio
docker exec dojo-planta carga.py estado    # tiempos de ciclo, en microsegundos
```

Tu programa de visión se conecta a `127.0.0.1`, puerto `5502`. Los registros son los de `enlace_plc.py`: del 0 al 2 los escribe el PLC y del 10 al 18, la visión. `maquina.py` usa del 30 al 36 para la fotocelda, el encoder y los botones, que en la planta serían cables.

Tu `celda.st` empieza con `PROGRAM Celda`. Los guiones la meten al contenedor como `FUNCTION_BLOCK Celda`, sin tocar tu archivo: un bloque se puede conectar desde otro programa y probar solo. Quien lo conecta es `plc/principal.st`.

## A la planta: el servicio

```bash
bash version.sh sube v1 ../mi-kit  # copia tu carpeta como versión v1
bash version.sh usa v1             # mueve el enlace «actual» y reinicia. Regresar es usar la anterior
bash version.sh cual
bash version.sh bitacora
bash prueba_linux.sh ../mi-kit     # arranque solo, muerte, versión mala y regreso sin red (≈ 40 s)
```

Tu carpeta necesita `planta.py`, `planta.py.lock` y `despliegue/vision-soldadura.service`. Al instalarla se cambia un solo archivo: `camara_real.py`, por la cámara de mentiras. Lo demás es tu código.

## Lo que esto no prueba

- **El tiempo real.** Docker vive en una máquina virtual que tu Mac pausa cuando está ocupada. El PLC corre cada 20 ms en promedio, pero medimos vueltas de hasta 72 ms. Si una vuelta se atora 200 ms, el runtime apaga el PLC solo: se ve en `carga.py estado` y se arregla con `docker exec dojo-planta carga.py reinicia`.
- **La marca de tu PLC.** Siemens, Rockwell y las demás tienen su propio editor y sus diferencias. Ahí hay que volver a compilar y probar.
- **La cámara y los cables.** Ni disparo, ni óptica, ni ruido eléctrico.
- **La seguridad.** `SeguridadOk` es solo un aviso. La protege un relé aparte, nunca este programa.

El puerto solo se abre dentro de tu Mac, porque Modbus no tiene contraseña. El contenedor lleva permisos extra (`SYS_ADMIN`) para que systemd pueda encerrar tu servicio; sin ellos, `ProtectSystem` no hace nada y no avisa.

## Si algo falla

| Qué ves | Qué hacer |
|---|---|
| `no contesta el PLC` o `No response received` | `docker exec dojo-planta carga.py estado`. Si dice `ERROR` o `STOPPED`: `docker exec dojo-planta carga.py reinicia` |
| `el PLC contestó con un error: leer el registro …` | Tu `principal.st` no declara un registro tan alto. El PLC solo publica hasta el más grande que usa el programa |
| El servicio dice `active` pero no mide | Que systemd lo haya arrancado no quiere decir que funcione. Lee `version.sh bitacora` |
| La luz sigue roja | Espera unos 10 segundos después de `version.sh usa`: el servicio tarda en abrir. Luego alguien tiene que oprimir «reponer»: `maquina.py` lo hace en el segundo que le digas con `--repone` |

Versiones: OpenPLC Runtime 4.4.1, STruC++ 1.0.0, uv 0.13.10, Debian 13 con systemd 257, pymodbus 3.17.0. Las tres primeras van fijas con su huella.
