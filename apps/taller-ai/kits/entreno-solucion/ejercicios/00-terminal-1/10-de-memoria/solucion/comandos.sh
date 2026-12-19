# 1 · las 3 primeras líneas
head -n 3 publicaciones.csv
# 2 · cuántas líneas
wc -l logs/predicciones-2026-11-02.jsonl
# 3 · todos los meta.json
find subidas -name meta.json
# 4 · las carpetas de día
find subidas -mindepth 1 -maxdepth 1 -type d
# 5 · KB de subidas/
du -sk subidas
# 6 · los .mp4 de más de 500 KB
find subidas -type f -name '*.mp4' -size +500k
