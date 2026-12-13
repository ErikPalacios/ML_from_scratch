"""Los tensores exactos que vio PyTorch en la paridad de la estación 4, para que la Jetson pruebe SOLO el engine.

    ~/dojo-a4/.venv/bin/python mac/tensores.py ~/dojo-a4 <carpeta de salida>     # lo llama llevar.sh; ≈ 5 s

Corre con el venv de la estación 4 (numpy, Pillow y onnxruntime): NO es parte de tu pipeline, que solo usa la biblioteca
estándar. Por qué hace falta: el mismo preprocess.py, byte por byte, no da el mismo tensor en la Jetson que en tu Mac. La
rueda de Pillow 8.4.0 para ARM trae libjpeg 9 y la de tu Mac trae libjpeg-turbo: el JPEG se decodifica un poco distinto
(medido por el kit con mac/sesgo.py en el contenedor: dmax ≈ 0.75 en el tensor normalizado, unos 44 niveles de 255 en
algún píxel). Si la Jetson comparara sus logits contra paridad.json con SUS tensores, no sabrías si la diferencia es del
engine o de la foto. Con estos, es solo del engine.

Deja en la carpeta de salida:
  tensores-paridad.npy    float32 [32, 3, 224, 224] (≈ 19 MB), en el orden de paridad.json
  tensores-paridad.json   las rutas, el sha256 del .npy, las versiones, y la prueba: ONNX Runtime con estos tensores contra
                          los logits de paridad.json (si no salen iguales, estos no son los tensores que vio PyTorch).
"""
import hashlib
import importlib.util
import json
import sys
from pathlib import Path

import numpy as np


def main():
    if len(sys.argv) != 3:
        print("uso: <venv de la estación 4>/bin/python mac/tensores.py <carpeta de la estación 4> <carpeta de salida>")
        sys.exit(2)
    a4, sal = Path(sys.argv[1]).expanduser(), Path(sys.argv[2])
    spec = importlib.util.spec_from_file_location("preprocess_a4", a4 / "mundo" / "preprocess.py")
    pre = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(pre)
    paridad = json.loads((a4 / "modelo" / "paridad.json").read_text(encoding="utf-8"))
    gsd = next((d / "dataset" for d in sorted((a4 / "datos").glob("GroceryStoreDataset-*")) if (d / "dataset").is_dir()), None)
    if gsd is None:
        sys.exit(f"✗ no están las fotos en {a4 / 'datos'}: bash datos/bajar.sh en la estación 4")
    rutas = [f["ruta"] for f in paridad["fotos"]]
    x = np.stack([pre.preprocess((gsd / r).read_bytes()) for r in rutas]).astype(np.float32)
    sal.mkdir(parents=True, exist_ok=True)
    np.save(sal / "tensores-paridad.npy", x)

    import onnxruntime as ort
    import PIL
    from PIL import features
    s = ort.InferenceSession(str(a4 / "modelo" / "model.onnx"), providers=["CPUExecutionProvider"])
    nombre = s.get_inputs()[0].name
    z = np.concatenate([s.run(None, {nombre: x[i:i + 1]})[0] for i in range(len(x))])
    ref = np.array([f["logits"] for f in paridad["fotos"]], dtype=np.float64)
    dmax = float(np.abs(z - ref).max())
    info = {
        "nota": "Los tensores que vio PyTorch en la paridad (mundo/preprocess.py de la estación 4 en esta Mac). La Jetson los "
                "pasa por su engine para medir solo el engine. Hecho con el venv de la estación 4.",
        "fotos": rutas,
        "forma": list(x.shape),
        "npy_sha256": hashlib.sha256((sal / "tensores-paridad.npy").read_bytes()).hexdigest(),
        "pillow": PIL.__version__,
        "libjpeg": features.version("jpg") if hasattr(features, "version") else None,
        "libjpeg_turbo": bool(features.check_feature("libjpeg_turbo")),
        "numpy": np.__version__,
        "onnxruntime": ort.__version__,
        "ort_vs_paridad_dmax": round(dmax, 8),
        "ort_vs_paridad_top1_iguales": int((z.argmax(1) == ref.argmax(1)).sum()),
    }
    (sal / "tensores-paridad.json").write_text(json.dumps(info, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"   {len(rutas)} tensores · Pillow {info['pillow']} (libjpeg {info['libjpeg']}, turbo {info['libjpeg_turbo']}) · "
          f"ONNX Runtime contra paridad.json: dmax {dmax:.2e}, top-1 igual {info['ort_vs_paridad_top1_iguales']}/{len(rutas)}")
    if dmax > 1e-3:
        sys.exit("✗ con estos tensores ONNX Runtime no da los logits de paridad.json: ¿paridad.json se hizo en otra máquina o con "
                 "otro Pillow? Corre otra vez pipeline/exportar.py en la estación 4, en esta Mac")


if __name__ == "__main__":
    main()
