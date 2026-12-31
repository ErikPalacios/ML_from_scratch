"""Junta en sheets.json la entrada de cada hoja (sheets/<id>/fuentes/entrada.json), en el orden de la portada."""
import json
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
ORDEN = ["docker", "kubernetes", "git", "gateway", "triton", "vllm", "prometheus", "estimaciones", "recorrido", "terminal"]
indice = RAIZ / "sheets.json"
hojas = {h["id"]: h for h in json.loads(indice.read_text(encoding="utf-8"))}
for archivo in RAIZ.glob("sheets/*/fuentes/entrada.json"):
    entrada = json.loads(archivo.read_text(encoding="utf-8"))
    hojas[entrada["id"]] = entrada
orden = [i for i in ORDEN if i in hojas] + sorted(set(hojas) - set(ORDEN))
indice.write_text(json.dumps([hojas[i] for i in orden], ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
print(", ".join(orden))
