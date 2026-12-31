# Guía de las hojas rápidas

Todas las hojas de `sheets/` tienen el formato de «La terminal para ML» (`sheets/terminal/`): pestañas en una fila,
tarjetas numeradas, la salida real de cada comando y, al final, «Trampas que no truenan». Las hojas largas de antes están
en `archivo/` y se siguen abriendo en `/archivo/<id>/`.

## Qué es una hoja rápida
La abres mientras trabajas, encuentras la tarjeta en 5 segundos, copias la línea y cierras. No es un curso: la explicación
larga está en Sensei y en la hoja archivada. Quien la lee sabe programar, pero es nuevo en herramientas de producción.

## Reglas que no se rompen
1. **Entre 40 y 55 tarjetas en 8 a 10 pestañas**, en el orden en que se usa la herramienta. La última pestaña es
   `trampas` («Trampas que no truenan», color `#C2441D`): de 6 a 9 cosas que corren sin error y dan un resultado malo.
2. **Cada tarjeta enseña una cosa.** Título de lo que quieres lograr («Volver al commit anterior sin perder cambios»), no
   el nombre del comando. Código de 1 a 8 líneas (un YAML o un Dockerfile, hasta 16). Salida de hasta 12 líneas.
3. **Salidas reales.** `generar.py` corre cada código y pega lo que salió, con sus errores. Nada se escribe a mano ni se
   retoca. Si algo no se puede correr en esta Mac (pide GPU NVIDIA, AWS o un clúster), la tarjeta lleva `sin_correr` con el
   motivo corto y ninguna salida. Menos de un tercio de las tarjetas puede ir así, salvo Triton y vLLM.
   Un `ojo` no promete un número que cambia en cada máquina.
4. **Lenguaje simple, con el término en inglés que se usa en el trabajo.** Frases cortas, en español de México y de tú. La
   primera vez que sale un término, di en pocas palabras qué es. Sin adornos, sin códigos inventados (nada de «C01», «M05»,
   «App 2») y sin mencionar el curso Ronda.
5. **Mundo Alba:** un marketplace ficticio donde la gente publica cosas usadas y un modelo clasifica las fotos en
   Bicicletas, Celulares, Guitarras y Joyería. Servicios: `gateway` (FastAPI, puerto 8000) y `clasificador` (el modelo).
   Publicaciones `P-1001`…, vendedores `V-201`…, modelos `v3` y `v4`. Todo chico, para que quepa en una tarjeta. Nada de
   fábricas, máquinas, paros, turnos ni cámaras fijas. Nunca el nombre ni el usuario del dueño.
6. **Datos verificados.** La hoja archivada ya pasó una revisión de hechos: es la primera fuente. Lo que no esté ahí, o lo que
   dependa de la versión, se revisa en la documentación oficial. Di la versión cuando importe.
7. **Los números de las tarjetas no se mueven** una vez publicada la hoja: otras páginas enlazan a `#run-3`. Una tarjeta
   nueva va al final de su pestaña.

## Forma (`sheets/<id>/fuentes/generar.py`)
Usa el motor `tools/hoja_rapida.py`: `Hoja(...).main()`. Las opciones (`--todo`, `--solo`, `--render`, `--mostrar`) están en su
cabecera. Las salidas quedan en `fuentes/salidas.json`: solo se vuelve a correr lo que cambió.

- **Pestaña:** `id` (letras minúsculas sin guion: el hash `#run-3` lleva a la tarjeta 3 de `run`), `titulo`, `corto` (1 palabra,
  máximo 12 letras), `que` (una frase), `color` y `tarjetas`. Colores que ya se usan, en orden: `#1F5FAE #3D5AFE #8E5BE6
  #0C7A5B #B4237A #8F6210 #0E7490 #6150D9 #C9461C`.
- **Tarjeta:** `titulo`, `fn` (lo que enseña, corto y tal como aparece en el código: sale en el chip y en amarillo) y
  exactamente uno de `cmd`, `py`, `yaml`, `dockerfile`, `promql`, `proto`, `json`, `toml`, `http`, `texto`.
  - `cmd` y `py` corren solos. En `py` se muestra lo que imprime y el valor de la última expresión.
  - Los demás llevan `archivo` (el nombre con el que quedan escritos antes de correr) y `correr` (el comando que lo prueba, y
    que se ve arriba de la salida), o `sin_correr`. Un `py` con `archivo` y `correr` también vale (un `app.py` que se prueba con
    `pytest` o `curl`).
  - `antes` y `despues`: preparación y limpieza que no se ven. Lo que `antes` deja listo y no es obvio, se dice en el título o
    en `params`.
  - `lineas`: cuántas líneas de la salida se muestran; el resto se cuenta («… 8 líneas más»).
  - `params`: `[(pieza, qué hace)]`, de 2 a 5. `ojo`: una línea, lo que falla sin avisar o lo que se confunde.
  - En `trampas`: el código es «✖ así» y `bien` es «✔ así sí» (con `bien_correr`, `bien_antes` o `bien_sin_correr`).
- Cada tarjeta corre con bash en una copia nueva de `crear_mundo`. La carpeta se ve como `/alba` en las salidas.
- `normalizar` solo quita rutas, usuarios o avisos ajenos de esta máquina. Nunca cambia un resultado.
- `versiones()` devuelve las líneas de los créditos: las versiones reales con las que corrió.

## Limpieza
Todo contenedor, red, volumen o imagen que cree una hoja lleva el prefijo `hoja-` y se borra al terminar. Nunca `docker
system prune` ni borrar algo que la hoja no creó: esta Mac tiene otros proyectos.

## Revisar
1. `uv run generar.py --mostrar` y leer **cada** salida junto a su `ojo` y sus `params`: tienen que decir lo mismo.
2. Sin avisos del motor.
3. `npm run check` (ancho en celular, tablet y oscuro, y sin conexión).
