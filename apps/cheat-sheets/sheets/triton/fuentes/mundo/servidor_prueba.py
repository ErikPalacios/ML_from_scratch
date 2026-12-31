"""Un servidor de prueba, NO es Triton: imita sus rutas para probar clientes en una computadora sin GPU.

Corre clasificador.onnx en CPU con ONNX Runtime, junta peticiones como el dynamic batcher y cuenta lo mismo que /metrics.

    python servidor_prueba.py [--espera-us 2000] [--tarda 0]     HTTP 18100 · gRPC 18101 · métricas 18102
"""
import argparse
import json
import queue
import threading
import time
from concurrent.futures import Future, ThreadPoolExecutor
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import grpc
import numpy as np
import onnxruntime as ort
from tritonclient.grpc import service_pb2, service_pb2_grpc

MODELO, VERSION, MAXIMO = "clasificador", "4", 32
opciones = argparse.ArgumentParser()
opciones.add_argument("--espera-us", type=int, default=2000)
opciones.add_argument("--tarda", type=float, default=0)
opciones = opciones.parse_args()

sesion = ort.InferenceSession("clasificador.onnx", providers=["CPUExecutionProvider"])
cola: queue.Queue = queue.Queue()
cuenta = dict.fromkeys(["request_success", "count", "exec_count", "queue_duration_us", "compute_infer_duration_us"], 0)


def juntar() -> None:
    """Un hilo = una instancia: toma la primera petición, espera un poco a las demás y corre el lote."""
    while True:
        lote = [cola.get()]
        limite = lote[0][2] + opciones.espera_us / 1e6
        while sum(len(p[0]) for p in lote) < MAXIMO:
            try:
                falta = limite - time.perf_counter()
                lote.append(cola.get(timeout=falta) if falta > 0 else cola.get_nowait())
            except queue.Empty:
                break
        inicio = time.perf_counter()
        time.sleep(opciones.tarda)
        y = sesion.run(["logits"], {"imagen": np.concatenate([p[0] for p in lote])})[0]
        fin = time.perf_counter()
        cuenta["exec_count"] += 1
        desde = 0
        for x, futuro, llego in lote:
            cuenta["request_success"] += 1
            cuenta["count"] += len(x)
            cuenta["queue_duration_us"] += round((inicio - llego) * 1e6)
            cuenta["compute_infer_duration_us"] += round((fin - inicio) * 1e6)
            futuro.set_result(y[desde:desde + len(x)])
            desde += len(x)


def inferir(x: np.ndarray) -> np.ndarray:
    futuro: Future = Future()
    cola.put((x, futuro, time.perf_counter()))
    return futuro.result()


class Http(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    log_message = lambda *_: None

    def responder(self, estado: int, cuerpo: bytes = b"", **cabeceras: str) -> None:
        self.send_response(estado)
        for nombre, valor in {"Content_Type": "application/json", **cabeceras}.items():
            self.send_header(nombre.replace("_", "-"), valor)
        self.send_header("Content-Length", str(len(cuerpo)))
        self.end_headers()
        self.wfile.write(cuerpo)

    def do_GET(self) -> None:
        if self.path == "/metrics":
            texto = "".join(f'nv_inference_{k}{{model="{MODELO}",version="{VERSION}"}} {v}\n' for k, v in cuenta.items())
            self.responder(200, texto.encode(), Content_Type="text/plain")
        elif self.path in ("/v2/health/live", "/v2/health/ready", f"/v2/models/{MODELO}/ready"):
            self.responder(200, Content_Type="text/plain")
        elif self.path == f"/v2/models/{MODELO}":
            self.responder(200, json.dumps({
                "name": MODELO, "versions": [VERSION], "platform": "onnxruntime_onnx",
                "inputs": [{"name": "imagen", "datatype": "FP32", "shape": [-1, 3, 64, 64]}],
                "outputs": [{"name": "logits", "datatype": "FP32", "shape": [-1, 4]}]}).encode())
        else:
            self.responder(404)

    def do_POST(self) -> None:
        cuerpo = self.rfile.read(int(self.headers["Content-Length"]))
        largo = int(self.headers.get("Inference-Header-Content-Length", len(cuerpo)))
        pedido = json.loads(cuerpo[:largo])
        entrada = pedido["inputs"][0]
        datos = np.frombuffer(cuerpo[largo:], np.float32) if largo < len(cuerpo) else np.array(entrada["data"], np.float32)
        y = inferir(datos.reshape(entrada["shape"]))
        salida = {"name": "logits", "datatype": "FP32", "shape": list(y.shape)}
        respuesta = {"model_name": MODELO, "model_version": VERSION, "outputs": [salida]}
        binaria = pedido.get("parameters", {}).get("binary_data_output") or any(
            s.get("parameters", {}).get("binary_data") for s in pedido.get("outputs", []))
        if binaria:
            salida["parameters"] = {"binary_data_size": y.nbytes}
            cabecera = json.dumps(respuesta).encode()
            self.responder(200, cabecera + y.tobytes(), Content_Type="application/octet-stream",
                           Inference_Header_Content_Length=str(len(cabecera)))
        else:
            salida["data"] = [round(float(v), 4) for v in y.ravel()]
            self.responder(200, json.dumps(respuesta).encode())


class Grpc(service_pb2_grpc.GRPCInferenceServiceServicer):
    def ModelInfer(self, pedido, contexto):
        x = np.frombuffer(pedido.raw_input_contents[0], np.float32).reshape(pedido.inputs[0].shape)
        y = inferir(x)
        r = service_pb2.ModelInferResponse(model_name=MODELO, model_version=VERSION, raw_output_contents=[y.tobytes()])
        r.outputs.add(name="logits", datatype="FP32", shape=y.shape)
        return r


if __name__ == "__main__":
    ThreadingHTTPServer.request_queue_size = 128
    threading.Thread(target=juntar, daemon=True).start()
    servidor = grpc.server(ThreadPoolExecutor(32))
    service_pb2_grpc.add_GRPCInferenceServiceServicer_to_server(Grpc(), servidor)
    servidor.add_insecure_port("127.0.0.1:18101")
    servidor.start()
    threading.Thread(target=ThreadingHTTPServer(("127.0.0.1", 18102), Http).serve_forever, daemon=True).start()
    ThreadingHTTPServer(("127.0.0.1", 18100), Http).serve_forever()
