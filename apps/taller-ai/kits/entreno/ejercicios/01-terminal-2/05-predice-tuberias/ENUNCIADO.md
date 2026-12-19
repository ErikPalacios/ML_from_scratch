---
titulo: Adivina antes de correr
tipo: predice
area: Terminal
tema: "Pipes y comandos básicos"
semana: 1
minutos: 10
---

# 05 · Adivina antes de correr

**Tipo:** Predice · **≈ 10 min** · se pasa con `uv run entreno predecir 05-predice-tuberias`

Siete comandos cortos de la terminal. Para cada uno, la CLI te enseña el comando, **tapa la salida** y la destapa
cuando escribes la tuya. Acertar no es requisito para pasar: lo que entrena es pensar qué va a pasar antes de verlo.
Lo que falles es justo lo que más vale la pena anotar en la bitácora.

Términos nuevos (los demás salen en los ejercicios anteriores):

- **`printf`**: imprime un texto tal cual; `\n` es un salto de línea.
- **`sort`** ordena líneas; **`uniq`** junta las repetidas que están pegadas y con `-c` dice cuántas eran.
- **`seq`**: imprime una secuencia de números.
- **Código de salida** (*exit code*): el número con que termina cada programa. 0 = bien; otro = algo falló. `$?` es el
  del último comando.
- **stdout** / **stderr**: las dos salidas de un programa: la normal y la de errores. Las tuberías solo pasan stdout.

Si una salida tiene varias líneas, la CLI te dice cuántas y las escribes una por una. Los espacios de sobra no
cuentan (`wc` alinea distinto en la Mac y en Linux).

## En la hoja

Pestaña «Tuberías»: [conectar con `|`](https://hojas.trueml.app/terminal/#tuberias-3), [ordenar](https://hojas.trueml.app/terminal/#tuberias-4) y [contar repetidos](https://hojas.trueml.app/terminal/#tuberias-5). En «Salida»:
[el código de salida](https://hojas.trueml.app/terminal/#salida-1).

## Para leer después

«La terminal y la shell»: «Tres flujos y cómo desviarlos» y «Tuberías». https://sensei.trueml.app/terminal/
