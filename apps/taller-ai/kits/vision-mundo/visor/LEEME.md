# El visor: tu programa mueve la escena 3D

El visor es una página que se abre en tu propia compu. Muestra la celda de inspección del cordón de soldadura: la banda,
el láser, la cámara y el empujador. Lo que ves ahí **lo dice tu programa**. Si mides bien, se ve bien. Si mides mal, se
ve mal.

El visor y su demostración no necesitan internet ni instalar nada aparte de Python. Tu programa sí usa numpy y scipy:
`uv run` los baja la primera vez, y después ya puedes trabajar sin internet.

## Cómo se usa

1. En una terminal, prende el visor y deja esa terminal abierta:

       python3 visor/servidor.py --abrir

2. En otra terminal, mira una pieza buena y una mala. Es una grabación del programa ya resuelto:

       python3 visor/demos/demo.py

3. Cuando ya tengas algo escrito, corre lo tuyo. Por ejemplo, `uv run correr.py ver` dibuja con las funciones que ya
   terminaste, y lo que falta no sale.

Si no prendes el visor, tu programa corre igual y da los mismos resultados. Solo no se dibuja.

## Qué le mandas

```python
from visor import Visor

v = Visor(paso=0.1)              # paso: cuántos mm avanza la banda entre foto y foto
v.pieza("placa 1")               # opcional: empieza una pieza y le pone nombre
for foto in fotos:
    v.imagen(foto)               # lo que vio la cámara
    v.linea(filas)               # en qué fila está el láser, en cada columna
    v.perfil(y_mm, z_mm)         # lo mismo en milímetros: posición a lo ancho y altura
v.veredicto("NG", ["socavado 0.74 > 0.45"])
```

- **Perfil**: el corte de la pieza justo donde pega el láser. Muchos perfiles seguidos forman la **nube de puntos**, que
  es la pieza dibujada con puntos.
- **Veredicto**: «OK» o «BUENA» dejan pasar la pieza. Con cualquier otra palabra, se aparta.
- Usa solo lo que ya tengas. Con puro `v.imagen(foto)` ya ves los paneles 1 y 2.
- Si mandas algo mal (por ejemplo, dos listas de distinto largo), el visor te avisa una vez y tu programa sigue.

En las prácticas hay una línea más, `cam = mirar(camara(), v)`, de `visor/mundo_laser.py`. La trae el kit: le cuenta al visor
cómo es la pieza real, para que puedas comparar. En una planta nadie te da eso.

## Cómo se ve cada error

| Corre `python3 visor/demos/…` | Qué pasó | Qué ves |
|---|---|---|
| `demo.py calibracion` | La pieza con la que calibraste quedó chueca | La nube sale inclinada: un lado amarillo, el otro morado |
| `demo.py escala` | Se te olvidó el ángulo de la cámara | El cordón sale aplastado: 0.90 mm en vez de 1.56 |
| `demo.py pixel` | Usaste el píxel más brillante, sin fracciones | En «La lupa», tu línea brinca de píxel en píxel; la nube sale rasposa |
| `demo.py escalera` | Lo mismo, sin el grano de la luz láser | Escalones limpios. Con un láser de verdad el grano no se apaga |
| `demo.py disparo` | La cámara perdió la mitad de las fotos | La nube mide 150 mm y la pieza real 300 |
| `demo.py silencio` | Mediste bien, pero no contestaste | «Nadie contestó», lámpara ámbar, y la pieza se aparta |

Ojo con `calibracion`: la nube sale inclinada, pero el alto y el socavado casi no cambian, porque `mide.py` endereza la
placa antes de medir. La escena te enseña un error que los números no gritan.

## Lo que debes saber

- La altura se dibuja exagerada (×4) para que se note. Cámbiala con el control «Altura».
- La nube lleva un perfil cada 0.4 mm y 240 puntos por perfil. Tus cálculos usan todo; el dibujo, una parte.
- La banda de la escena va al ritmo de tu programa, no a la velocidad de la banda real.
- El visor es para aprender y depurar. No es parte del sistema que se instala en la planta.
- Si el puerto está ocupado: `python3 visor/servidor.py --puerto 9000`, y corre tu programa con
  `VISOR=http://127.0.0.1:9000`.

## Para quien mantiene el kit

Estos programas no viajan en tu .zip: si solo resuelves la estación, aquí acaba tu lectura.

La escena no se edita aquí: `pagina/escena/` es una copia exacta de la de Arma tu servidor.

    node herramientas/sincroniza.mjs             # la vuelve a copiar
    node herramientas/sincroniza.mjs --revisar   # falla si ya no es igual
    node herramientas/captura.mjs --prog "python3 demos/demo.py pixel" --fotos mitad,fin
    uv run herramientas/graba_demos.py           # vuelve a grabar demos/*.jsonl.gz con la solución de hoy

`herramientas/errores.py` y `herramientas/kit_publicado.py` corren la solución en vivo contra el visor.
