# Cuántos bytes suman todos los .mp4 de subidas/.
# No edites este archivo: cópialo a solucion/comando.sh y arréglalo ahí.
find subidas -name '*.mp4' | xargs wc -c | tail -n 1
