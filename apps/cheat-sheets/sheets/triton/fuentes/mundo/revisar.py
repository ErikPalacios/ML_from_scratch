"""Lee un config.pbtxt con el esquema oficial de Triton (viene en tritonclient) y lo compara con el ONNX.

    python revisar.py modelos/clasificador
"""
import sys
from pathlib import Path

import onnxruntime as ort
from google.protobuf import text_format
from tritonclient.grpc.model_config_pb2 import DataType, ModelConfig, ModelInstanceGroup

TIPOS = {"tensor(float)": "TYPE_FP32", "tensor(float16)": "TYPE_FP16", "tensor(uint8)": "TYPE_UINT8"}


def main() -> int:
    carpeta = Path(sys.argv[1])
    try:
        c = text_format.Parse((carpeta / "config.pbtxt").read_text(encoding="utf-8"), ModelConfig())
    except text_format.ParseError as error:
        print("no se puede leer:", error)
        return 1
    copias = sorted(carpeta.glob("*/model.onnx"))
    sesion = ort.InferenceSession(copias[-1] if copias else "clasificador.onnx", providers=["CPUExecutionProvider"])
    print(f"modelo     {c.name or carpeta.name} · {c.platform or c.backend} · batch máximo {c.max_batch_size}")
    mal = 0
    for nombre, del_config, del_onnx in (("entrada", c.input, sesion.get_inputs()), ("salida", c.output, sesion.get_outputs())):
        onnx = {t.name: t for t in del_onnx}
        for t in del_config:
            forma = ([-1] if c.max_batch_size > 0 else []) + list(t.dims)   # así arma Triton la forma completa
            real = onnx.get(t.name)
            if real is None:
                nota = f"✖ el ONNX no la tiene; tiene {', '.join(onnx)}"
            else:
                espera = [d if isinstance(d, int) else -1 for d in real.shape]
                nota = "✔ igual que el ONNX" if espera == forma and TIPOS.get(real.type) == DataType.Name(t.data_type) \
                    else f"✖ el ONNX pide {TIPOS.get(real.type)} {espera}"
            mal += nota.startswith("✖")
            print(f"{nombre:<10} {t.name} {DataType.Name(t.data_type)} {forma} {nota}")
    if c.HasField("dynamic_batching"):
        d = c.dynamic_batching
        extra = f", prefiere {list(d.preferred_batch_size)}" if d.preferred_batch_size else ""
        print(f"juntar     sí: espera hasta {d.max_queue_delay_microseconds} µs{extra}")
        cola = d.default_queue_policy
        if d.HasField("default_queue_policy"):
            print(f"cola       tope {cola.max_queue_size}, vence a los {cola.default_timeout_microseconds // 1000} ms")
    else:
        print("juntar     no lo dice: falta dynamic_batching")
    for g in c.instance_group:
        print(f"instancias {g.count} · {ModelInstanceGroup.Kind.Name(g.kind)}")
    for w in c.model_warmup:
        print(f"warmup     {w.name}: pasadas {w.count or 1}, con batch {w.batch_size}")
    if c.version_policy.HasField("specific"):
        print(f"versiones  {list(c.version_policy.specific.versions)}")
    return 1 if mal else 0


if __name__ == "__main__":
    sys.exit(main())
