#!/usr/bin/env python3
"""Lee la cabecera de un ONNX sin el paquete onnx: el opset, quién lo escribió, la entrada, la salida y cuántos nodos tiene.

    python3 onnx_info.py ~/dojo/modelo/model.onnx              # en la Jetson (Python 3.6) o en tu Mac
    python3 onnx_info.py --max 13 ~/dojo/modelo/model.onnx     # sale con código 3 si el opset pasa de 13
    python3 onnx_info.py --json model.onnx

Un ONNX es un mensaje de protobuf (ModelProto): campos numerados, cada uno con su tipo. Este script los recorre «a mano»
(solo la biblioteca estándar) y SALTA los pesos (los initializers, casi todo el archivo) con seek: no carga 94 MB en memoria.
Campos que lee (onnx.proto): ModelProto 1 ir_version, 2 producer_name, 3 producer_version, 7 graph, 8 opset_import;
OperatorSetIdProto 1 domain, 2 version; GraphProto 1 node, 11 input, 12 output; ValueInfoProto 1 name, 2 type;
TypeProto 1 tensor_type; Tensor 1 elem_type, 2 shape; Dimension 1 dim_value, 2 dim_param.
Escrito para Python 3.6 (la Jetson Nano, JetPack 4.6): sin dataclasses ni «from __future__ import annotations».
"""
import argparse
import hashlib
import io
import json
import os
import sys

TIPOS = {1: "float32", 2: "uint8", 3: "int8", 6: "int32", 7: "int64", 10: "float16", 11: "float64", 9: "bool"}


def varint(f):
    n, corrimiento = 0, 0
    while True:
        b = f.read(1)
        if not b:
            raise EOFError("el archivo se acabó a la mitad de un número: ¿se copió completo?")
        n |= (b[0] & 0x7F) << corrimiento
        if not b[0] & 0x80:
            return n
        corrimiento += 7


def campos(f, fin):
    """Recorre los campos entre la posición actual y `fin`: (número, tipo, valor o (inicio, largo))."""
    while f.tell() < fin:
        llave = varint(f)
        num, tipo = llave >> 3, llave & 7
        if tipo == 0:
            yield num, tipo, varint(f)
        elif tipo == 1:
            f.seek(8, os.SEEK_CUR)
        elif tipo == 5:
            f.seek(4, os.SEEK_CUR)
        elif tipo == 2:
            largo = varint(f)
            ini = f.tell()
            yield num, tipo, (ini, largo)
            f.seek(ini + largo)
        else:
            raise ValueError("tipo de campo {} en la posición {}: no es un ONNX".format(tipo, f.tell()))


def texto(f, ini_largo):
    ini, largo = ini_largo
    f.seek(ini)
    return f.read(largo).decode("utf-8", "replace")


def valor_info(f, ini_largo):
    """ValueInfoProto → (nombre, [dims], tipo)."""
    ini, largo = ini_largo
    nombre, dims, elem = "", [], None
    f.seek(ini)
    for num, tipo, v in list(campos(f, ini + largo)):
        if num == 1 and tipo == 2:
            nombre = texto(f, v)
        elif num == 2 and tipo == 2:                       # TypeProto
            f.seek(v[0])
            for n2, t2, v2 in list(campos(f, v[0] + v[1])):
                if n2 == 1 and t2 == 2:                    # tensor_type
                    f.seek(v2[0])
                    for n3, t3, v3 in list(campos(f, v2[0] + v2[1])):
                        if n3 == 1 and t3 == 0:
                            elem = TIPOS.get(v3, str(v3))
                        elif n3 == 2 and t3 == 2:          # TensorShapeProto
                            f.seek(v3[0])
                            for n4, t4, v4 in list(campos(f, v3[0] + v3[1])):
                                if n4 == 1 and t4 == 2:    # Dimension
                                    f.seek(v4[0])
                                    d = "?"
                                    for n5, t5, v5 in list(campos(f, v4[0] + v4[1])):
                                        d = v5 if (n5 == 1 and t5 == 0) else (texto(f, v5) if n5 == 2 and t5 == 2 else d)
                                    dims.append(d)
    return nombre, dims, elem


def leer(ruta):
    info = {"archivo": os.path.basename(ruta), "bytes": os.path.getsize(ruta), "opsets": {}, "entradas": [], "salidas": [], "nodos": 0}
    with open(ruta, "rb") as f:
        fin = info["bytes"]
        for num, tipo, v in list(campos(f, fin)):
            if num == 1 and tipo == 0:
                info["ir_version"] = v
            elif num == 2 and tipo == 2:
                info["productor"] = texto(f, v)
            elif num == 3 and tipo == 2:
                info["productor_version"] = texto(f, v)
            elif num == 8 and tipo == 2:
                f.seek(v[0])
                dominio, version = "", None
                for n2, t2, v2 in list(campos(f, v[0] + v[1])):
                    if n2 == 1 and t2 == 2:
                        dominio = texto(f, v2)
                    elif n2 == 2 and t2 == 0:
                        version = v2
                info["opsets"][dominio or "ai.onnx"] = version
            elif num == 7 and tipo == 2:
                f.seek(v[0])
                for n2, t2, v2 in list(campos(f, v[0] + v[1])):
                    if n2 == 1 and t2 == 2:
                        info["nodos"] += 1
                    elif n2 in (11, 12) and t2 == 2:
                        info["entradas" if n2 == 11 else "salidas"].append(valor_info(f, v2))
                        f.seek(v2[0] + v2[1])
            f.seek(v[0] + v[1]) if tipo == 2 else None
    if "ai.onnx" not in info["opsets"]:
        raise ValueError("{} no dice su opset (opset_import vacío): no es un ONNX completo".format(ruta))
    info["opset"] = info["opsets"]["ai.onnx"]
    h = hashlib.sha256()
    with open(ruta, "rb") as f:
        for bloque in iter(lambda: f.read(1 << 20), b""):
            h.update(bloque)
    info["sha256"] = h.hexdigest()
    return info


def forma(vi):
    nombre, dims, elem = vi
    return "{} [{}] {}".format(nombre, ", ".join(str(d) for d in dims), elem)


def main():
    if (sys.stdout.encoding or "").lower().replace("-", "") != "utf8":   # Python 3.6 con locale C: stdout en ASCII
        sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", line_buffering=True)
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("onnx")
    ap.add_argument("--max", type=int, help="el opset más nuevo que se acepta (TensorRT 8.2: 13)")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    try:
        info = leer(a.onnx)
    except (OSError, ValueError, EOFError) as e:
        print("✗ {}".format(e))
        sys.exit(2)
    if a.json:
        print(json.dumps(info, ensure_ascii=False))
    else:
        print("archivo {}".format(info["archivo"]))
        print("bytes {}".format(info["bytes"]))
        print("sha256 {}".format(info["sha256"]))
        print("ir_version {}".format(info.get("ir_version")))
        print("productor {} {}".format(info.get("productor", "?"), info.get("productor_version", "")).rstrip())
        print("opset {}".format(info["opset"]))
        print("opsets {}".format(" ".join("{}={}".format(k, v) for k, v in sorted(info["opsets"].items()))))
        for vi in info["entradas"]:
            print("entrada {}".format(forma(vi)))
        for vi in info["salidas"]:
            print("salida {}".format(forma(vi)))
        print("nodos {}".format(info["nodos"]))
    if a.max is not None and info["opset"] > a.max:
        print("✗ el ONNX dice opset {} y aquí se acepta hasta el {} (TensorRT 8.2 entiende hasta el 13): exporta otra vez con "
              "opset_version=13 y el exportador clásico (estación 4 de «Tu GPU en casa»)".format(info["opset"], a.max))
        sys.exit(3)


if __name__ == "__main__":
    main()
