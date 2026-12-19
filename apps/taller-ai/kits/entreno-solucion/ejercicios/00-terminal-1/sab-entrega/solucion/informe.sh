find entrega/subidas -mindepth 1 -maxdepth 1 -type d | wc -l
find entrega/subidas -mindepth 2 -maxdepth 2 -type d | wc -l
find entrega -type f -iname '*.mp4' ! -name '._*' | wc -l
find entrega -type f -iname '*.mp4' ! -name '._*' -size +500k | wc -l
find entrega -type f -name '.*' | wc -l
find entrega -type d -empty | wc -l
du -sk entrega
