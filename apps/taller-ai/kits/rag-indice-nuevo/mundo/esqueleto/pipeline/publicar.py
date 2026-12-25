"""Pasos 6 y 7: publicar el índice nuevo, poder regresar y retirar el viejo. Publicar es una lista corta de requisitos, un
cambio de alias y una prueba de humo; si la prueba falla, regresa solo.

    python pipeline/publicar.py requisitos    # qué le falta al candidato (no cambia nada)
    python pipeline/publicar.py publicar      # si cumple todo, mueve el alias, espera a la API y la prueba
    python pipeline/publicar.py volver        # regresa al índice anterior
    python pipeline/publicar.py retirar X     # borra un índice que ya nadie necesita

Contrato (vigente = el índice de config servicio.alias; candidato = el de config candidato.alias):
- requisitos(candidato, corrida=None) → [{"requisito", "pasa", "detalle"}], en este orden y todos evaluados:
    indice   construir.revisar no le encuentra problemas
    carril   carril.atraso(candidato) es 0: tiene aplicado hasta el último aviso
    sombra   sombra.resumen(vigente, candidato)["pasa"]
    gate     hay una corrida cuyo manifiesto dice "indice": [candidato] (solo él contestó) y cuyo gate.json pasa contra
             la base vigente (corridas/VIGENTE). corrida = su nombre; si no se da, la más nueva que sea de ese índice.
- servir(nombre, espera_s) → ms que tardó la API azul (GET /listo) en decir que sirve ese índice; TimeoutError si no llega.
- humo(nombre) → (bien, total): config publicar.humo preguntas directas de dev del golden set, a POST /v1/recuperar de
  la azul sin cache, con la llave de su persona. Una está bien si contestó ese índice y una de sus fuentes viene en el top.
- publicar(candidato=None, corrida=None) → dict. Sin candidato, o si ya es el vigente, ValueError. Si un requisito no
  pasa, ValueError con los que faltan, y nada cambió. Si pasan: alias.apuntar, servir (config publicar.espera_s) y humo.
  Si servir no llega, humo da menos de humo_min o cualquiera de los dos truena, alias.deshacer (el alias queda como
  estaba, y el que falló no queda de anterior), servir el de antes y RuntimeError. Todo queda en
  indices/publicaciones.jsonl: {"cuando", "accion" ("publicar", "volver" o "regreso_automatico"), "de", "a", "ms", "humo"}.
- volver() → dict: alias.volver, servir y anotar. No pide requisitos: es la salida de emergencia, y el índice anterior ya
  estuvo sirviendo. Dos veces seguidas te deja donde empezaste. Pero lo primero es carril.aplicar(anterior): nunca se regresa a permisos viejos.
- retirar(nombre): borra indices/<nombre>/. ValueError si es el "actual" o el "anterior" de algún alias. Primero saca la
  carpeta de indices/ (un solo movimiento) y luego la borra: el carril nunca la ve a medias.
"""

from __future__ import annotations
import json
import os
import shutil
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path
import alias
import carril
import construir
import sombra
from _comun import INDICES, RAIZ, TOKENS, config, golden, leer_json, reloj

CORRIDAS = RAIZ / "corridas"


def requisitos(candidato: str, corrida: str | None = None) -> list[dict]:
    raise NotImplementedError("paso 6: requisitos")


def servir(nombre: str, espera_s: float) -> float:
    raise NotImplementedError("paso 6: servir")


def humo(nombre: str) -> tuple[int, int]:
    raise NotImplementedError("paso 6: humo")


def publicar(candidato: str | None = None, corrida: str | None = None) -> dict:
    raise NotImplementedError("paso 6: publicar")


def volver() -> dict:
    raise NotImplementedError("paso 7: volver")


def retirar(nombre: str) -> None:
    raise NotImplementedError("paso 7: retirar")


if __name__ == "__main__":
    accion = sys.argv[1] if len(sys.argv) > 1 else "requisitos"
    try:
        if accion == "requisitos":
            nombre = alias.resolver(config()["candidato"]["alias"])
            if not nombre:
                sys.exit("✗ no hay candidato: python pipeline/candidato.py")
            r = requisitos(nombre)
            print(nombre + "\n" + "\n".join(f"{'✓' if x['pasa'] else '✗'} {x['requisito']:<7} {x['detalle']}" for x in r))
            sys.exit(0 if all(x["pasa"] for x in r) else 1)
        if accion == "publicar":
            f = publicar()
            print(f"✓ {f['de']} → {f['a']}\n  la API azul contestó con él {f['ms'] / 1000:.1f} s después de mover el alias · humo {f['humo'][0]} de {f['humo'][1]}")
        elif accion == "volver":
            f = volver()
            print(f"✓ de vuelta: {f['de']} → {f['a']}\n  la API azul contestó con él {f['ms'] / 1000:.2f} s después de mover el alias")
        elif accion == "retirar":
            retirar(sys.argv[2])
            print(f"✓ indices/{sys.argv[2]}/ borrado")
        else:
            sys.exit("uso: python pipeline/publicar.py requisitos | publicar | volver | retirar <índice>")
    except (ValueError, RuntimeError, TimeoutError) as e:
        sys.exit(f"✗ {e}")
