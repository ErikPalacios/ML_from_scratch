# Una planta chiquita en un solo contenedor: un PLC de software y la computadora de la línea, que es un Linux con systemd.
# En la planta de verdad son dos equipos unidos por un cable de red; aquí comparten la red interna del contenedor.
FROM ghcr.io/astral-sh/uv:0.13.10@sha256:a3ea1357342c1a4bf9a0c53a3deb1b55379aefa037338d8113d5771efa01774f AS uv

# El PLC: OpenPLC Runtime, la imagen oficial (Debian 13)
FROM ghcr.io/autonomy-logic/openplc-runtime:v4.4.1@sha256:01190a7eb7409c4ac874d9cc91b469c85c7de94f2fa53aadf3ba403111849095

# STruC++: el compilador de texto estructurado que usa el editor de OpenPLC 4.4.1
ARG TARGETARCH
ARG STRUCPP=v1.0.0
RUN set -eu; \
    case "$TARGETARCH" in \
      arm64) paquete=strucpp-linux-arm64.tar.gz; huella=af2649a5a8f8c26606e1fb5ad0bcbcaec12525e8240b6eb1b42adef712e2a2ca ;; \
      amd64) paquete=strucpp-linux-x64.tar.gz;   huella=611bd8bfe1efed094e6daceef19c5473856c2389c29a5e1ea876aa528d70875a ;; \
      *) echo "sin compilador para $TARGETARCH"; exit 1 ;; \
    esac; \
    curl -fsSL -o /tmp/s.tgz "https://github.com/Autonomy-Logic/STruCpp/releases/download/$STRUCPP/$paquete"; \
    echo "$huella  /tmp/s.tgz" | sha256sum -c -; \
    tar -xzf /tmp/s.tgz -C /opt; rm /tmp/s.tgz; /opt/strucpp/strucpp --version

# La computadora de la línea: systemd (el que arranca y revive servicios), uv y el usuario «vision», sin permisos de más
RUN apt-get update -qq && apt-get install -y -qq --no-install-recommends "systemd=257.*" "systemd-sysv=257.*" sudo procps >/dev/null \
    && rm -rf /var/lib/apt/lists/* \
    && systemctl mask --quiet systemd-udevd.service systemd-logind.service getty@tty1.service console-getty.service tmp.mount apt-daily.timer apt-daily-upgrade.timer dpkg-db-backup.timer \
    && useradd --system --home-dir /var/lib/vision-soldadura --shell /usr/sbin/nologin vision \
    && install -d -o vision -g vision /var/lib/vision-soldadura && install -d /opt/vision-soldadura
COPY --from=uv /uv /usr/local/bin/uv

COPY plc/ /opt/planta/plc/
COPY linea/ /opt/planta/linea/
RUN ln -s /opt/planta/plc/plc.service /etc/systemd/system/plc.service && systemctl enable --quiet plc.service
ENV PATH=/opt/strucpp:/opt/planta/plc:/opt/planta/linea:/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin

STOPSIGNAL SIGRTMIN+3
EXPOSE 502
HEALTHCHECK --interval=2s --timeout=3s --start-period=60s --retries=30 \
    CMD curl -kfsS https://127.0.0.1:8443/api/version >/dev/null || exit 1
CMD ["/sbin/init"]
