# Cuántos videos hay en subidas/. El patrón va entre comillas (para que le llegue a find y no lo expanda la shell)
# y con -iname (para que cuente también los .MP4).
find subidas -type f -iname '*.mp4' | wc -l
