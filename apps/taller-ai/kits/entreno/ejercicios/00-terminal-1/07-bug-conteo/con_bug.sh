# Cuántos videos hay en subidas/ (para saber cuántas vistas previas hay que generar).
# No edites este archivo: cópialo a solucion/comando.sh y arréglalo ahí.
find subidas -type f -name *.mp4 | wc -l
