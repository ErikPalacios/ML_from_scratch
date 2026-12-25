#!/bin/bash
# Dentro del contenedor:  compila.sh celda.st principal.st   → deja /tmp/programa.zip, listo para cargarse en el PLC
set -euo pipefail
obra=$(mktemp -d)
strucpp "$@" -o "$obra/generated.cpp"
cp /opt/planta/plc/tablas.cpp "$obra/generated_debug.cpp"
mkdir -p "$obra/strucpp_runtime" "$obra/conf"
cp -r /opt/strucpp/runtime/include "$obra/strucpp_runtime/include"
cp /opt/planta/plc/modbus_slave.json "$obra/conf/modbus_slave.json"
echo '// sin bloques en C' > "$obra/c_blocks.h"
printf '#pragma once\n#define PROGRAM_MD5 "%s"\n' "$(cat "$@" | md5sum | cut -d' ' -f1)" > "$obra/defines.h"
rm -f /tmp/programa.zip
python3 -m zipfile -c /tmp/programa.zip "$obra"/*
rm -r "$obra"
echo "listo: /tmp/programa.zip"
