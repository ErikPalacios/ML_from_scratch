#!/bin/bash
# Prueba el servicio en Linux de verdad:  bash prueba_linux.sh ../carpeta-con-tu-kit
# Arranque solo, regreso después de morir, versión mala y regreso a la buena sin internet. Tarda como un minuto.
set -euo pipefail
cd "$(dirname "$0")"
kit=$(cd "$1" && pwd) serie=$(date +%H%M%S) obra=$(mktemp -d)
trap 'rm -r "$obra"; docker network connect bridge dojo-planta 2>/dev/null || true' EXIT
en() { docker exec dojo-planta bash -c "$1"; }
ahora() { en 'date +%s.%N'; }
desde() { python3 -c "print(f'{$(ahora) - $1:.1f} s')"; }
# el latido es el registro 10: si cambia, la visión está viva
espera_latido() { en 'python=$(find /var/lib/vision-soldadura/uv/environments-v2 -path "*/bin/python" | head -1)
"$python" - <<P
import sys, time
from pymodbus.client import ModbusTcpClient
fin = time.time() + 40
while time.time() < fin:
    try:
        c = ModbusTcpClient("127.0.0.1", port=502, timeout=0.5); c.connect()
        a = c.read_holding_registers(10, count=1).registers[0]; time.sleep(0.5)
        if c.read_holding_registers(10, count=1).registers[0] != a: sys.exit(0)
    except Exception: time.sleep(0.2)
sys.exit("no late")
P'; }

echo "1. Entra la versión buena"
bash version.sh sube "buena-$serie" "$kit"
t=$(ahora); bash version.sh usa "buena-$serie"; espera_latido; echo "   late a los $(desde "$t")"

echo "2. Se reinicia la computadora de la línea: nadie toca nada"
docker restart dojo-planta >/dev/null; t=$(ahora); espera_latido
echo "   la visión y el PLC volvieron solos, $(desde "$t") después de encender"

echo "3. El programa muere de golpe (kill -9)"
t=$(ahora); en 'systemctl kill --signal=KILL vision-soldadura'; sleep 1; espera_latido
echo "   systemd lo revivió: late a los $(desde "$t"), reinicios: $(en 'systemctl show -p NRestarts --value vision-soldadura')"

echo "4. Entra una versión mala, que truena al arrancar"
cp -r "$kit" "$obra/mala"
printf '\nraise RuntimeError("esta versión salió mal")\n' >> "$obra/mala/norma.py"
bash version.sh sube "mala-$serie" "$obra/mala"
bash version.sh usa "mala-$serie" || true
sleep 8
en 'systemctl show vision-soldadura -p SubState -p NRestarts; journalctl -u vision-soldadura --no-pager -o cat | grep RuntimeError | tail -1'

echo "5. Regreso a la buena, con la red desconectada"
docker network disconnect bridge dojo-planta
t=$(ahora); bash version.sh usa "buena-$serie"; espera_latido; echo "   late a los $(desde "$t")"
docker network connect bridge dojo-planta
bash version.sh cual
echo "las cinco pasaron"
