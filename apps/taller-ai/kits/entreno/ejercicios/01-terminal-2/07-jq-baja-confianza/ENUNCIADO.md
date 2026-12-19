---
titulo: Dónde duda el modelo
tipo: escribe
area: Terminal
tema: "Leer JSON desde la terminal (jq)"
semana: 1
minutos: 20
archivos: [comando.sh]
---

# 07 · Dónde duda el modelo

**Tipo:** Escribe (terminal) · **≈ 20 min** · tu archivo: `solucion/comando.sh`

Cuando el modelo de Alba no está seguro (su probabilidad más alta es menor que **0.3**), no le sugiere nada a quien
vende: es el **umbral de baja confianza**. Esta semana el equipo de catálogo quiere saber en qué categorías duda más,
para pedir más fotos etiquetadas de esas.

Términos nuevos:

- **`jq`**: la herramienta de la terminal para leer JSON. `jq '.top1'` saca un campo de cada línea;
  `jq 'select(.status == 200)'` deja pasar solo las líneas que cumplen algo; `-r` imprime los textos sin comillas.
- **`top1`** / **`prob`**: en cada línea del log, la categoría que el modelo cree más probable y su probabilidad.
- **`null`**: «no hay valor». Las requests que fallaron (504, 429) no traen categoría ni probabilidad.
- **Umbral de baja confianza** (*confidence threshold*): debajo de 0.3, Alba no sugiere categoría.

## Qué tiene que hacer

`solucion/comando.sh` corre con `bash` parado en la carpeta de datos, con `logs/` adentro (4 o 5 días). Imprime las
**3 categorías con más predicciones de baja confianza** (`prob` menor que 0.3) de **toda la semana**, de más a menos,
con su conteo antes:

```
117 Lámparas
88 Ropa de bebé
66 Bicicletas
```

Los espacios al principio no importan (`uniq -c` los pone distintos en la Mac y en Linux). Una categoría puede tener
espacios en el nombre. No hay empates en los primeros lugares.

## Cómo pruebas

`uv run entreno datos 07-jq-baja-confianza`; mira una línea con `head -n 1 logs/… | jq .` y arma la tubería por partes, viendo qué sale
en cada paso. `uv run entreno revisar 07-jq-baja-confianza` con 3 semillas.

## En la hoja

Pestaña «jq»: [un campo, sin comillas](https://hojas.trueml.app/terminal/#jq-2), [quedarse con los que cumplen](https://hojas.trueml.app/terminal/#jq-4) y
[un valor de repuesto si viene null](https://hojas.trueml.app/terminal/#jq-6). Para contar: [repetidos, el más común arriba](https://hojas.trueml.app/terminal/#tuberias-5).

## Para leer después

«La terminal y la shell», sección «Tuberías» (`sort | uniq -c | sort -rn`): https://sensei.trueml.app/terminal/
