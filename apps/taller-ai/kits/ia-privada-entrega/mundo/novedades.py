"""Lo que trae cada versión nueva de la pila (el trabajo del equipo entre una entrega y otra). Viene dado.

    python mundo/novedades.py v2     # la versión 2: tu RAG con un arreglo y una alerta nueva (en pila/ y rag/)
    python mundo/novedades.py rota   # pila-rota/: la v2 con un error que solo se ve al arrancar (para el simulacro)
    python mundo/novedades.py v1     # deja pila/ y rag/ como la versión 1

- v2: el RAG da al LLM 45 s en vez de 30 (en el servidor del despacho, la primera pregunta tras arrancar tardaba más
  de 30 s: los modelos de retrieval se cargan con la primera pregunta), su imagen pasa a dojo-entrega/rag:c11-2, y
  Prometheus estrena la alerta RAGSinRespuesta. Las demás imágenes no cambian: el paquete v2 lleva los mismos tar
  (su digest es el mismo) y en el servidor solo se carga lo nuevo.
- rota: una copia de pila/ en pila-rota/ donde el gateway busca al motor en el puerto 8081. Todo pasa la revisión
  (firma, sha256, digests): el error está en la configuración, y solo la prueba de humo lo ve.
"""
from __future__ import annotations

import re
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from mundo.comun import IMAGENES_YAML, PILA, RAG, RAIZ  # noqa: E402

CONFIG_RAG = RAG / "app" / "config.yaml"
REGLA = """      - alert: RAGSinRespuesta
        expr: absent(up{job="motor"}) or up{job="motor"} == 0
        for: 2m
        labels: {nivel: ahora}
        annotations: {resumen: "El RAG se queda sin motor: los abogados no reciben respuesta"}
"""


def version(v: int) -> None:
    s = IMAGENES_YAML.read_text()
    IMAGENES_YAML.write_text(re.sub(r"etiqueta: dojo-entrega/rag:c11-\d+", f"etiqueta: dojo-entrega/rag:c11-{v}", s))
    c = CONFIG_RAG.read_text()
    CONFIG_RAG.write_text(re.sub(r"limite_s: \d+ ", f"limite_s: {45 if v >= 2 else 30} ", c))
    r = (PILA / "reglas.yml").read_text()
    if v >= 2 and "RAGSinRespuesta" not in r:
        (PILA / "reglas.yml").write_text(r.rstrip("\n") + "\n" + REGLA)
    if v < 2 and "RAGSinRespuesta" in r:
        (PILA / "reglas.yml").write_text(r[: r.index("      - alert: RAGSinRespuesta")])
    print(f"✓ pila/ y rag/ quedaron como la versión {v}: rag c11-{v}, llm.limite_s {45 if v >= 2 else 30}"
          + (", alerta RAGSinRespuesta" if v >= 2 else ""))
    print(f"  siguiente: python pipeline/empacar.py v{v}")


def rota() -> None:
    destino = RAIZ / "pila-rota"
    shutil.rmtree(destino, ignore_errors=True)
    shutil.copytree(PILA, destino)
    g = destino / "gateway.yaml"
    g.write_text(g.read_text().replace("http://motor:8080/v1", "http://motor:8081/v1"))
    print("✓ pila-rota/: la pila de hoy, con el gateway buscando al motor en el 8081 (el motor escucha en el 8080)")
    print("  siguiente: python pipeline/empacar.py v3 --pila pila-rota")


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    if re.fullmatch(r"v\d+", cmd):
        version(int(cmd[1:]))
    elif cmd == "rota":
        rota()
    else:
        sys.exit(__doc__)
