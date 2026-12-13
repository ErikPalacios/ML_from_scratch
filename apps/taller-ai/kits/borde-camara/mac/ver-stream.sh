#!/usr/bin/env bash
# Mira en tu Mac el stream de video crudo que manda jetson/stream.sh (H.264 en RTP por UDP, puerto RTP_PUERTO de caso.env).
# Primero esto en la Mac, luego stream.sh en la Jetson con la IP que imprime. Cierra la ventana o Ctrl+C para parar.
#   bash mac/ver-stream.sh
# ffplay lee la descripción del stream de mundo/camara.sdp (con la IP de tu Mac). -protocol_whitelist file,udp,rtp: sin eso
# ffplay se niega a abrir un .sdp («Protocol not on whitelist»). Escucha también el puerto siguiente (RTCP).
set -euo pipefail
KIT="$(cd "$(dirname "$0")/.." && pwd)"
leer() { grep -m1 "^$1=" "$KIT/caso.env" | cut -d= -f2 | cut -d'#' -f1 | tr -d ' \r'; }
command -v ffplay > /dev/null || { echo "✗ no encuentro ffplay: brew install ffmpeg"; exit 1; }
IP="$(ipconfig getifaddr en0 2>/dev/null || ipconfig getifaddr en1 2>/dev/null || true)"
[ -n "$IP" ] || { echo "✗ no encuentro la IP de tu Mac (ipconfig getifaddr en0)"; exit 1; }
P="$(leer RTP_PUERTO)"
SDP="$(mktemp -t camara).sdp"
sed -e "s/IP_DE_TU_MAC/$IP/" -e "s/PUERTO/$P/" "$KIT/mundo/camara.sdp" > "$SDP"
echo "· en la Jetson: ssh -t $(leer HOST_SSH) 'bash ~/dojo/camara/stream.sh $IP'"
exec ffplay -loglevel warning -protocol_whitelist file,udp,rtp -fflags nobuffer -flags low_delay -i "$SDP"
