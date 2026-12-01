"""Crea el mundo del RAG: el marketplace del 23 de noviembre a las 16:00, con lo que dejaron las estaciones 2 a 9.

    python mundo/crear.py                # desde cero (antes: python mundo/modelos.py, una vez)

Es tu RAG tal cual, el del entrenamiento RAG: lo que cambia en esta estación es dónde y con qué corre, no qué sabe.
Copia mundo/entrada/ a almacen/: el corpus (corpus/vigente.json: 152 chunks de 105 documentos, cada uno con su texto
que empieza con la ruta de títulos y su ACL en grupos), el directorio de la empresa y el golden set (golden/VIGENTE
y sus preguntas: golden-v2, 51 de test y 14 de dev). Después construye el índice c11-e5-2026-11-22 (BM25 y vectores
de multilingual-e5-small, con la ACL de cada chunk) con el código de la estación 5 que viene en pipeline/ y apunta
el alias c11 a él. Y lo del examen de la estación 9: las 68 calificaciones de personas (almacen/calificaciones.jsonl)
y la corrida vigente, corridas/rag9/ (Qwen3 0.6B directo, juzgada por Qwen3 4B directo, con su calibración), con
corridas/VIGENTE = rag9. Siempre crea lo mismo; si ya existía, lo reemplaza (indices/, cache/ y corridas/ se borran;
modelo/ no).
"""
from __future__ import annotations

import contextlib
import hashlib
import io
import json
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from mundo.comun import TOKENS, ALMACEN, CACHE, ENTRADA, INDICES, MUNDO, RELOJ, TALLER, VIGENTE, escribir_json, hora, leer_json  # noqa: E402
from mundo.comun import BASE, CALIFICACIONES, CORRIDAS, leer_jsonl, modelos_faltantes  # noqa: E402


def golden() -> tuple[str, int]:
    shutil.rmtree(ALMACEN / "golden", ignore_errors=True)
    shutil.copytree(ENTRADA / "registro-golden", ALMACEN / "golden")
    v = (ALMACEN / "golden" / "VIGENTE").read_text().strip()
    return v, len(leer_jsonl(ALMACEN / "golden" / v / "preguntas.jsonl"))


if __name__ == "__main__":
    malos = modelos_faltantes()
    if malos:
        sys.exit(f"✗ faltan los modelos (o no son los del catálogo): {', '.join(malos)}\n  python mundo/modelos.py")
    shutil.rmtree(ALMACEN, ignore_errors=True)
    shutil.rmtree(INDICES, ignore_errors=True)
    shutil.rmtree(CACHE, ignore_errors=True)
    shutil.rmtree(TALLER / "ref", ignore_errors=True)
    shutil.rmtree(CORRIDAS, ignore_errors=True)
    (ALMACEN / "corpus").mkdir(parents=True)
    shutil.copy(ENTRADA / "corpus" / "corpus-2026-11-22.json", ALMACEN / "corpus" / "vigente.json")
    shutil.copy(ENTRADA / "directorio.json", ALMACEN / "directorio.json")
    v, n = golden()
    shutil.copy(ENTRADA / "calificaciones.jsonl", CALIFICACIONES)
    # la base vigente: la corrida de la RAG 9, tal cual (su manifiesto dice de dónde viene)
    shutil.copytree(ENTRADA / f"corrida-{BASE}", CORRIDAS / BASE)
    (CORRIDAS / "VIGENTE").write_text(BASE + "\n")
    m = leer_json(CORRIDAS / BASE / "manifiesto.json")
    (CORRIDAS / "historial.jsonl").write_text(json.dumps({"fecha": m["fecha"], "vigente": BASE, "antes": None, "nota": m["origen"]}, ensure_ascii=False) + "\n")
    escribir_json(MUNDO, {"reloj": RELOJ})
    # la llave de cada persona: en C11 la da el SSO de la empresa; aquí sale fija del correo, para que no cambie
    d = leer_json(ALMACEN / "directorio.json")
    escribir_json(TOKENS, {"dojo-" + hashlib.sha256(p.encode()).hexdigest()[:16]: p for p in d["personas"]})
    # lo de la estación 5, con su propio código (pipeline/construir.py y pipeline/alias.py vienen dados)
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pipeline"))
    import alias
    import construir

    with contextlib.redirect_stdout(io.StringIO()):
        nombre = construir.construir("e5")
    assert nombre == VIGENTE, nombre
    alias.apuntar("c11", nombre)
    c = leer_json(ALMACEN / "corpus" / "vigente.json")
    d = leer_json(ALMACEN / "directorio.json")
    docs = {x["doc_id"] for x in c["chunks"].values()}
    print(f"✓ {hora(RELOJ)} (Ciudad de México): {c['version']} con {len(c['chunks'])} chunks de {len(docs)} documentos · "
          f"{len(d['personas'])} personas en el directorio · {v} con {n} preguntas")
    print(f"  la estación 5 dejó indices/{nombre}/ (BM25 y vectores de multilingual-e5-small) y el alias c11 apunta a él")
    cal = leer_jsonl(CALIFICACIONES)
    j = leer_jsonl(CORRIDAS / BASE / "juicio.jsonl")
    print(f"  {len(cal)} respuestas calificadas por personas ({sum(x['etiqueta'] == 'incorrecta' for x in cal)} reprobadas) · "
          f"corridas/VIGENTE = {BASE}: {m['n']} preguntas de {m['split']}, {m['llm']['modelo']}, "
          f"{sum(x['veredicto'] == 'correcta' for x in j)} correctas según {leer_json(CORRIDAS / BASE / 'juicio.json')['juez']['modelo']} directo")
    print("  siguiente: python verificar.py mundo")
