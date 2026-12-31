# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""Hoja rápida de Kubernetes.

Las tarjetas corren contra un clúster kind chico llamado `hoja-k8s` (un control plane y un worker), con su propio
kubeconfig en una carpeta temporal: nunca se lee ni se cambia ~/.kube/config. Los dos servicios de Alba salen de
`imagen/` (Python sin dependencias), y cada tarjeta empieza con un namespace `alba` recién creado (`ayuda.sh`).

    uv run generar.py                    crea el clúster si no existe y corre lo que cambió (Mac con Docker, kind y kubectl)
    uv run generar.py --borrar-cluster   borra el clúster y las imágenes que construyó esta hoja
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI.parents[2] / "tools"))
from hoja_rapida import Hoja  # noqa: E402

CLUSTER = "hoja-k8s"
NODO = f"{CLUSTER}-worker"   # donde caen todos los pods de la hoja
TEMPORAL = Path(tempfile.gettempdir()) / "hoja-k8s"
KUBECONFIG = TEMPORAL / "kubeconfig"
METRICS = "v0.9.2"
AJENAS = ["busybox:1.37", "python:3.12-alpine", "registry.k8s.io/pause:3.10",
          f"registry.k8s.io/metrics-server/metrics-server:{METRICS}"]
PROPIAS = {"clasificador:v3": ("clasificador", "v3"), "clasificador:v4": ("clasificador", "v4"), "gateway:v1": ("gateway", "v3")}


def sh(*orden: str, **opciones) -> str:
    entorno = {**os.environ, "KUBECONFIG": str(KUBECONFIG), "KUBECACHEDIR": str(TEMPORAL / "cache")}
    r = subprocess.run(orden, env=entorno, text=True, capture_output=True, **opciones)
    if r.returncode:
        raise SystemExit(f"falló {' '.join(orden)}\n{r.stdout}{r.stderr}")
    return r.stdout


def crear_cluster() -> None:
    TEMPORAL.mkdir(exist_ok=True)
    if CLUSTER in sh("kind", "get", "clusters").split():
        KUBECONFIG.write_text(sh("kind", "get", "kubeconfig", "--name", CLUSTER), encoding="utf-8")
        return
    config = "kind: Cluster\napiVersion: kind.x-k8s.io/v1alpha4\nnodes: [{role: control-plane}, {role: worker}]\n"
    sh("kind", "create", "cluster", "--name", CLUSTER, "--kubeconfig", str(KUBECONFIG), "--wait", "120s", "--config", "-", input=config)
    for imagen in AJENAS:
        if subprocess.run(["docker", "image", "inspect", imagen], capture_output=True).returncode:
            sh("docker", "pull", "-q", imagen)
    for imagen, (servicio, modelo) in PROPIAS.items():
        sh("docker", "build", "-q", "--build-arg", f"SERVICIO={servicio}", "--build-arg", f"MODELO={modelo}", "-t", f"hoja-k8s-{imagen}", str(AQUI / "imagen"))
    # `kind load docker-image` falla con imágenes de varias arquitecturas en el Docker de hoy: se pasa solo la de esta máquina
    plataforma = "linux/" + sh("docker", "version", "--format", "{{.Server.Arch}}").strip()
    tar = TEMPORAL / "imagenes.tar"
    sh("docker", "save", "--platform", plataforma, "-o", str(tar), *AJENAS, *[f"hoja-k8s-{x}" for x in PROPIAS])
    sh("docker", "cp", str(tar), f"{NODO}:/imagenes.tar")
    sh("docker", "exec", NODO, "ctr", "-n", "k8s.io", "images", "import", "/imagenes.tar")
    sh("docker", "exec", NODO, "rm", "/imagenes.tar")
    tar.unlink()
    for imagen in PROPIAS:   # adentro del clúster se llaman alba/…: no existen en ningún registry
        sh("docker", "exec", NODO, "ctr", "-n", "k8s.io", "images", "tag", "--force", f"docker.io/library/hoja-k8s-{imagen}", f"docker.io/alba/{imagen}")
    sh("kubectl", "apply", "-f", f"https://github.com/kubernetes-sigs/metrics-server/releases/download/{METRICS}/components.yaml")
    sh("kubectl", "patch", "deploy", "metrics-server", "-n", "kube-system", "--type=json",
       "-p", '[{"op":"add","path":"/spec/template/spec/containers/0/args/-","value":"--kubelet-insecure-tls"}]')
    sh("kubectl", "rollout", "status", "deploy/metrics-server", "-n", "kube-system", "--timeout=120s")


def borrar_cluster() -> None:
    subprocess.run(["kind", "delete", "cluster", "--name", CLUSTER])
    subprocess.run(["docker", "image", "rm", *[f"hoja-k8s-{x}" for x in PROPIAS]])


CLASIFICADOR = """\
apiVersion: apps/v1
kind: Deployment
metadata:
  name: clasificador
spec:
  replicas: 2
  selector:
    matchLabels: {app: clasificador}
  template:
    metadata:
      labels: {app: clasificador}
    spec:
      containers:
        - name: clasificador
          image: alba/clasificador:v3
          ports: [{name: http, containerPort: 8080}]
          readinessProbe:
            httpGet: {path: /readyz, port: http}
            periodSeconds: 1
          resources:
            requests: {cpu: 100m, memory: 64Mi}
            limits: {memory: 128Mi}
---
apiVersion: v1
kind: Service
metadata:
  name: clasificador
spec:
  selector: {app: clasificador}
  ports: [{port: 80, targetPort: http}]
"""
GATEWAY = CLASIFICADOR.replace("clasificador:v3", "gateway:v1").replace("clasificador", "gateway").replace("8080", "8000").replace("replicas: 2", "replicas: 1")


def crear_mundo(raiz: Path) -> None:
    crear_cluster()
    (raiz / "k8s").mkdir(parents=True)
    (raiz / "k8s" / "clasificador.yaml").write_text(CLASIFICADOR, encoding="utf-8")
    (raiz / "k8s" / "gateway.yaml").write_text(GATEWAY, encoding="utf-8")
    # el kubeconfig de la tarjeta: dos contextos con nombres de Alba que llegan al mismo clúster de prueba
    kc = json.loads(sh("kubectl", "config", "view", "--raw", "-o", "json"))
    cluster, usuario = kc["clusters"][0]["cluster"], kc["users"][0]["user"]
    nombres = ("alba-pruebas", "alba-prod")
    (raiz / ".kubeconfig").write_text(json.dumps({
        "apiVersion": "v1", "kind": "Config", "current-context": "pruebas",
        "clusters": [{"name": n, "cluster": cluster} for n in nombres],
        "users": [{"name": n, "user": usuario} for n in nombres],
        "contexts": [{"name": n.removeprefix("alba-"), "context": {"cluster": n, "user": n, "namespace": "alba"}} for n in nombres]}), encoding="utf-8")
    (raiz / ".kubeconfig").chmod(0o600)


def versiones() -> list[str]:
    v = json.loads(sh("kubectl", "version", "-o", "json"))
    cliente, servidor = v["clientVersion"]["gitVersion"], v["serverVersion"]["gitVersion"]
    kind = sh("kind", "version").split()[1]
    runtime = sh("kubectl", "get", "nodes", "-o", "jsonpath={.items[0].status.nodeInfo.containerRuntimeVersion}")
    return [f"Clúster kind {kind} de 2 nodos (kindest/node:{servidor}, {runtime.replace('://', ' ')}) en una Mac Apple Silicon · kubectl {cliente} · metrics-server {METRICS}.",
            "Kubernetes solo da soporte a kubectl con una versión menor de diferencia con el clúster (aquí hay más): en tu trabajo, usa el que corresponde.",
            "Lo que depende de la versión se revisó en kubernetes.io."]


def antes(*servicios: str, extra: str = "", copias: int = 2) -> str:
    """Namespace nuevo, con esos servicios de k8s/ ya arriba y, al final, lo que pida la tarjeta."""
    lineas = ['. "$FUENTES/ayuda.sh"', "espacio"]
    if copias == 1:
        lineas.append("uno_solo")
    if servicios:
        lineas.append("subir " + " ".join(servicios))
    return "\n".join([*lineas, extra])


LIMPIA = '. "$FUENTES/ayuda.sh"; limpia'
PATCH = "kubectl patch deploy clasificador --patch-file "

SECCIONES = [
    {
        "id": "kubectl",
        "titulo": "Mirar qué corre",
        "corto": "Mirar",
        "que": "Kubernetes corre tus contenedores en un grupo de máquinas (el clúster; cada máquina es un nodo) y los mantiene vivos. kubectl es el comando con el que le preguntas y le pides cosas.",
        "color": "#1F5FAE",
        "tarjetas": [
            {
                "titulo": "¿A qué clúster y namespace le hablo?",
                "fn": "config",
                "antes": antes(extra="kubectl config set-context --current --namespace=default"),
                "cmd": "kubectl config set-context --current --namespace=alba\nkubectl config get-contexts",
                "params": [("contexto", "clúster + usuario + namespace, guardados con un nombre en ~/.kube/config; el * es el actual"),
                           ("namespace", "una carpeta dentro del clúster: separa equipos o ambientes"),
                           ("--namespace=alba", "queda fijo; para un solo comando, -n alba"),
                           ("use-context pruebas", "cambia de contexto, y con él de clúster"), ("get ns", "qué namespaces hay")],
                "ojo": "Sin namespace en el contexto, todo va a default. Mira el contexto antes de un apply o un delete: lo que borras en prod no se recupera.",
            },
            {
                "titulo": "Qué hay corriendo",
                "fn": "get",
                "antes": antes("clasificador", "gateway"),
                "cmd": "kubectl get deploy\nkubectl get pods",
                "params": [("deploy", "Deployment: el que mantiene las copias (pestaña 2)"), ("pod", "la unidad mínima: uno o varios contenedores que comparten IP y pueden compartir disco"),
                           ("READY 1/1", "contenedores listos / contenedores del pod"),
                           ("RESTARTS", "cuántas veces se reinició un contenedor: si sube, algo se cae"),
                           ("-o wide · -A · -w", "con IP y nodo · todos los namespaces · se queda mirando")],
                "ojo": "Running solo dice que el proceso corre. Si READY dice 0/1, ese pod todavía no recibe tráfico.",
            },
            {
                "titulo": "Por qué está así un pod",
                "fn": "describe",
                "antes": antes("clasificador", copias=1),
                "despues": LIMPIA,
                "cmd": "kubectl describe pod -l app=clasificador | sed -n '/^Events:/,$p'",
                "params": [("describe", "todo lo del pod en texto: imagen, límites, último estado y, al final, sus eventos"),
                           ("-l app=clasificador", "los pods con esa etiqueta (label), sin copiar el nombre"),
                           ("Unhealthy", "una probe (la pregunta de «¿ya estás listo?», pestaña 5) todavía no pasa"),
                           ("sed …", "aquí, para ver solo los eventos")],
                "ojo": "Casi todo lo que falla antes de que arranque tu código está en Events, no en los logs. Unos cuantos Unhealthy mientras arranca son normales.",
            },
            {
                "titulo": "Leer los logs",
                "fn": "logs",
                "antes": antes("clasificador", copias=1, extra="for i in 1 2 3; do kubectl exec deploy/clasificador -- wget -qO- localhost:8080/predecir; done"),
                "cmd": "kubectl logs deploy/clasificador --tail=3",
                "params": [("deploy/clasificador", "un pod cualquiera de ese Deployment"), ("--tail=3", "las últimas 3 líneas"),
                           ("-f", "sigue en vivo"), ("--previous", "los del contenedor anterior, el que se murió"),
                           ("-l app=clasificador --prefix", "los de todos los pods, con el nombre adelante; con -l salen 10 líneas de cada uno si no pones --tail")],
                "ojo": "Con deploy/ ves un solo pod: el error puede estar en otro. Y al borrar el pod se van sus logs.",
            },
            {
                "titulo": "Correr algo adentro del contenedor",
                "fn": "exec",
                "antes": antes("clasificador", copias=1),
                "cmd": "kubectl exec deploy/clasificador -- ls /modelos",
                "params": [("--", "de aquí en adelante, el comando es del contenedor y no de kubectl"),
                           ("-it … -- sh", "una terminal adentro; sales con exit"), ("-c nombre", "qué contenedor, si el pod tiene varios")],
                "ojo": "Lo que cambies adentro se pierde cuando el pod se reemplaza. Sirve para mirar, no para arreglar.",
            },
            {
                "titulo": "Sacar un solo dato, para un script",
                "fn": "-o jsonpath",
                "antes": antes("clasificador", "gateway", copias=1),
                "cmd": "kubectl get deploy clasificador -o jsonpath='{.spec.template.spec.containers[0].image}{\"\\n\"}'\nkubectl get deploy -o custom-columns=NOMBRE:.metadata.name,LISTAS:.status.readyReplicas",
                "params": [("-o jsonpath='{…}'", "la ruta del campo dentro del objeto"), ("-o custom-columns=", "una tabla con las columnas que tú eliges"),
                           ("-o yaml", "el objeto completo: úsalo para encontrar la ruta"), ("-o name", "solo pod/nombre, para pasarlo a otro comando")],
                "ojo": "Un campo mal escrito en jsonpath no da error: imprime vacío.",
            },
            {
                "titulo": "Buscar un campo sin salir de la terminal",
                "fn": "explain",
                "antes": antes(),
                "cmd": "kubectl explain deployment.spec.replicas",
                "params": [("deployment.spec.replicas", "tipo.campo.campo, como en el YAML"), ("--recursive", "todos los campos que cuelgan de ahí"),
                           ("kubectl api-resources", "qué tipos de objeto conoce este clúster")],
                "ojo": "La respuesta es de la versión de tu clúster: más confiable que un ejemplo viejo de internet.",
            },
        ],
    },
    {
        "id": "deployments",
        "titulo": "Escribir un manifest y mantener copias",
        "corto": "Deployment",
        "que": "Un manifest es un YAML con lo que quieres que exista. Un Deployment pide N copias de un pod, y Kubernetes corrige solo hasta que las haya.",
        "color": "#3D5AFE",
        "tarjetas": [
            {
                "titulo": "Dos copias de un servicio",
                "fn": "apply",
                "archivo": "clasificador.yaml",
                "antes": antes(),
                "yaml": """
                    apiVersion: apps/v1
                    kind: Deployment
                    metadata:
                      name: clasificador
                    spec:
                      replicas: 2
                      selector:
                        matchLabels: {app: clasificador}
                      template:
                        metadata:
                          labels: {app: clasificador}
                        spec:
                          containers:
                            - name: clasificador
                              image: alba/clasificador:v3
                              ports: [{containerPort: 8080}]
                    """,
                "correr": "kubectl apply -f clasificador.yaml\nkubectl rollout status deploy/clasificador\nkubectl get deploy",
                "params": [("kind", "qué tipo de objeto es; apiVersion dice en qué versión de la API"), ("template", "el molde de cada pod"),
                           ("selector", "qué pods son suyos: tiene que coincidir con las labels del template"),
                           ("apply -f", "crea el objeto, o lo cambia si ya existe"), ("rollout status", "espera a que las copias estén listas")],
                "ojo": "apply solo guarda lo que pediste y sale bien aunque la imagen no exista. Quien te dice si arrancó es rollout status.",
            },
            {
                "titulo": "Que kubectl te escriba el YAML",
                "fn": "--dry-run=client",
                "antes": antes(),
                "cmd": "kubectl create deployment gateway --image=alba/gateway:v1 --port=8000 \\\n  --dry-run=client -o yaml > gateway.yaml\ntail -n 8 gateway.yaml",
                "params": [("--dry-run=client", "arma el objeto sin mandarlo al clúster"), ("-o yaml", "lo imprime como manifest"),
                           ("create job, create configmap, expose …", "también aceptan --dry-run=client -o yaml"),
                           ("tail -n 8", "aquí, para ver solo el final del archivo")],
                "ojo": "Es el esqueleto (los {} vacíos se pueden borrar): le faltan las probes (cómo saber si está listo) y los recursos (cuánta CPU y memoria): pestañas 5 y 6.",
            },
            {
                "titulo": "Ver qué cambiaría antes de aplicar",
                "fn": "diff",
                "antes": antes("clasificador"),
                "cmd": "sed -i '' 's/:v3/:v4/' k8s/clasificador.yaml\nkubectl diff -f k8s/clasificador.yaml | grep '^[-+] '",
                "params": [("diff -f", "compara tu archivo con lo que está en el clúster"), ("-", "lo que hay ahora"), ("+", "lo que quedaría"),
                           ("generation", "un contador que sube con cada cambio del spec"), ("grep", "aquí, para ver solo las líneas que cambian")],
                "ojo": "diff solo, sin el grep, sale con código 1 cuando hay diferencias: en un script no es un error. (sed -i '' es de la Mac; en Linux va sin las comillas.)",
            },
            {
                "titulo": "Borras un pod y nace otro",
                "fn": "delete pod",
                "antes": antes("clasificador"),
                "cmd": "kubectl get pods -o name\nkubectl delete $(kubectl get pods -o name | head -n 1)\nkubectl get rs\nkubectl get pods",
                "params": [("rs", "ReplicaSet: lo crea el Deployment, uno por versión, y cuenta las copias"),
                           ("clasificador-65f7867d8f-…", "Deployment + versión del template + sufijo del pod"),
                           ("DESIRED · CURRENT", "las copias que pediste y las que hay")],
                "ojo": "Para quitar un servicio borra el Deployment: si borras sus pods, vuelven. Y si algo está roto, el nuevo sale igual de roto.",
            },
            {
                "titulo": "Filtrar por etiquetas",
                "fn": "-l",
                "antes": antes("clasificador", "gateway"),
                "cmd": "kubectl get pods -l app=gateway\nkubectl get pods -L app",
                "params": [("label", "un par clave: valor que le pones a un objeto; así se encuentran entre sí"), ("-l app=gateway", "solo los que la tienen"),
                           ("-l 'app in (gateway, clasificador)'", "cualquiera de esos valores"), ("-L app", "no filtra: agrega la label como columna"),
                           ("--show-labels", "todas las labels")],
                "ojo": "Si nadie coincide dice «No resources found» y sale con código 0: un script no lo nota.",
            },
            {
                "titulo": "Borrar lo que creó un archivo",
                "fn": "delete -f",
                "antes": antes("clasificador"),
                "cmd": "kubectl delete -f k8s/clasificador.yaml\nkubectl get deploy,svc",
                "params": [("delete -f", "borra todos los objetos que están en ese archivo"), ("delete deploy nombre", "uno solo, por su nombre"),
                           ("delete ns alba", "el namespace con todo lo que tiene adentro")],
                "ojo": "No pide confirmación. Y quitar un objeto del YAML no lo borra del clúster: apply solo crea y cambia.",
            },
        ],
    },
    {
        "id": "servicios",
        "titulo": "Que los servicios se encuentren",
        "corto": "Service",
        "que": "Los pods nacen, mueren y cambian de IP. Un Service da un nombre y una IP fijos, y reparte las conexiones entre los pods que están listos.",
        "color": "#8E5BE6",
        "tarjetas": [
            {
                "titulo": "Un nombre fijo delante de los pods",
                "fn": "targetPort",
                "archivo": "servicio.yaml",
                "antes": antes("clasificador", extra="kubectl delete svc clasificador"),
                "yaml": """
                    apiVersion: v1
                    kind: Service
                    metadata:
                      name: clasificador
                    spec:
                      selector: {app: clasificador}
                      ports:
                        - port: 80
                          targetPort: 8080
                    """,
                "correr": "kubectl apply -f servicio.yaml\nkubectl get svc clasificador",
                "params": [("selector", "a qué pods les manda: los que tengan esa label"), ("port", "al que llamas"),
                           ("targetPort", "en el que escucha el contenedor; si falta, vale lo mismo que port"),
                           ("ClusterIP", "el tipo por defecto: solo se ve desde adentro del clúster")],
                "ojo": "Reparte por conexión, no por request: un cliente que reusa la conexión le habla siempre al mismo pod (pasa con gRPC).",
            },
            {
                "titulo": "Llamarlo por su nombre desde otro pod",
                "fn": "http://clasificador",
                "antes": antes("clasificador", "gateway"),
                "cmd": "kubectl exec deploy/gateway -- wget -qO- http://clasificador/predecir\nkubectl exec deploy/gateway -- wget -qO- http://clasificador.alba.svc.cluster.local/predecir",
                "params": [("http://clasificador", "vale dentro del mismo namespace"), ("clasificador.alba", "servicio.namespace: desde cualquier otro"),
                           ("….svc.cluster.local", "el nombre completo; lo resuelve el DNS del clúster (CoreDNS)")],
                "ojo": "Ese nombre no existe en tu computadora, solo en los pods. Y localhost, dentro de un pod, es ese mismo pod.",
            },
            {
                "titulo": "A qué pods les está mandando",
                "fn": "endpointslices",
                "antes": antes("clasificador"),
                "cmd": "kubectl get endpointslices -l kubernetes.io/service-name=clasificador\nkubectl get pods -o custom-columns=POD:.metadata.name,IP:.status.podIP",
                "params": [("endpointslices", "la lista de IP y puerto (cada uno es un endpoint) de los pods que cumplen el selector"),
                           ("kubernetes.io/service-name=", "la label que dice de qué Service son")],
                "ojo": "Si dice <unset>, nadie cumple el selector. Un pod que no está listo sí aparece aquí, pero no recibe tráfico: revísalo con get pods.",
            },
            {
                "titulo": "Probarlo desde tu computadora",
                "fn": "port-forward",
                "antes": antes("clasificador"),
                "cmd": "kubectl port-forward svc/clasificador 18060:80 &\nsleep 2\ncurl -s localhost:18060/predecir\nkill %1",
                "params": [("18060:80", "puerto de tu compu : puerto del Service"), ("&", "lo deja en segundo plano; sin él, sales con Ctrl-C"),
                           ("kill %1", "cierra el túnel")],
                "ojo": "Es un túnel a un solo pod, aunque digas svc/. Si ese pod muere, hay que abrirlo otra vez. No sirve para probar el reparto.",
            },
            {
                "titulo": "Abrirlo al mundo por HTTP",
                "fn": "Ingress",
                "archivo": "ingress.yaml",
                "antes": antes("gateway"),
                "yaml": """
                    apiVersion: networking.k8s.io/v1
                    kind: Ingress
                    metadata:
                      name: gateway
                      annotations:
                        alb.ingress.kubernetes.io/scheme: internet-facing
                        alb.ingress.kubernetes.io/target-type: ip
                    spec:
                      ingressClassName: alb
                      rules:
                        - host: api.alba.test
                          http:
                            paths:
                              - path: /
                                pathType: Prefix
                                backend: {service: {name: gateway, port: {number: 80}}}
                    """,
                "correr": "kubectl apply -f ingress.yaml\nkubectl get ingress",
                "params": [("host + path", "qué URL va a qué Service"), ("ingressClassName", "qué controller lo atiende: el programa que crea el balanceador (alb es el de AWS)"),
                           ("annotations", "opciones de ese controller: con salida a internet (si no, queda privado) y directo a la IP de los pods"),
                           ("type: LoadBalancer", "en un Service: la nube te da un balanceador sin reglas HTTP"),
                           ("Gateway API", "el reemplazo que recomienda Kubernetes para lo nuevo; Ingress sigue, pero ya no cambia")],
                "ojo": "Se acepta aunque nadie lo atienda: aquí no hay controller y por eso ADDRESS sale vacío.",
            },
        ],
    },
    {
        "id": "config",
        "titulo": "Configuración y secretos",
        "corto": "Config",
        "que": "La imagen es la misma en pruebas y en producción; lo que cambia vive aparte, en un ConfigMap (lo normal) o un Secret (lo delicado).",
        "color": "#0C7A5B",
        "tarjetas": [
            {
                "titulo": "Guardar la configuración fuera de la imagen",
                "fn": "ConfigMap",
                "archivo": "config.yaml",
                "antes": antes(),
                "yaml": """
                    apiVersion: v1
                    kind: ConfigMap
                    metadata:
                      name: clasificador
                    data:
                      MODELO: v4
                      UMBRAL: "0.70"
                    """,
                "correr": "kubectl apply -f config.yaml\nkubectl get configmap clasificador -o jsonpath='{.data}'",
                "params": [("data", "pares clave: valor, hasta 1 MiB en total"), ("create configmap nombre --from-file=archivo", "lo crea desde un archivo que ya tienes")],
                "ojo": "Todos los valores son texto: un número o un true van entre comillas, o apply lo rechaza.",
            },
            {
                "titulo": "Guardar un token",
                "fn": "secret",
                "antes": antes(),
                "cmd": "kubectl create secret generic hf-token --from-literal=token=hf_de_mentira\nkubectl get secret hf-token\nkubectl get secret hf-token -o jsonpath='{.data.token}'\necho; kubectl get secret hf-token -o jsonpath='{.data.token}' | base64 --decode",
                "params": [("generic", "claves y valores tuyos (tipo Opaque)"), ("--from-literal=clave=valor", "el valor en la línea: queda en el historial de tu terminal"), ("--from-file=token=archivo", "lo lee de un archivo; si termina en salto de línea, también lo guarda"),
                           ("base64 --decode", "lo regresa a texto")],
                "ojo": "base64 no es cifrado: quien puede leer el Secret tiene el token. No subas a git el YAML de un Secret.",
            },
            {
                "titulo": "Pasarlos al pod como variables",
                "fn": "envFrom",
                "archivo": "variables.yaml",
                "antes": antes("clasificador", copias=1, extra="kubectl create configmap clasificador --from-literal=MODELO=v4 --from-literal=UMBRAL=0.70\nkubectl create secret generic hf-token --from-literal=token=hf_de_mentira"),
                "yaml": """
                    spec:
                      template:
                        spec:
                          containers:
                            - name: clasificador
                              envFrom:
                                - configMapRef: {name: clasificador}
                              env:
                                - name: HF_TOKEN
                                  valueFrom:
                                    secretKeyRef: {name: hf-token, key: token}
                    """,
                "correr": PATCH + "variables.yaml\nkubectl rollout status deploy/clasificador | tail -n 1\nkubectl exec deploy/clasificador -- env | grep -E 'MODELO|UMBRAL|HF_TOKEN'",
                "params": [("envFrom", "todas las claves del ConfigMap, cada una como variable"), ("secretKeyRef", "una sola clave del Secret, con el nombre que tú quieras"),
                           ("patch --patch-file", "cambia solo esas líneas del Deployment; en tu trabajo van en el manifest")],
                "ojo": "Si el ConfigMap, el Secret o la clave no existen, el pod se queda en CreateContainerConfigError. Tienen que estar en el mismo namespace.",
            },
            {
                "titulo": "Pasarlos como archivo",
                "fn": "volumeMounts",
                "archivo": "archivo.yaml",
                "antes": antes("clasificador", copias=1, extra="kubectl create configmap clasificador --from-literal=MODELO=v4 --from-literal=UMBRAL=0.70"),
                "yaml": """
                    spec:
                      template:
                        spec:
                          volumes:
                            - name: config
                              configMap: {name: clasificador}
                          containers:
                            - name: clasificador
                              volumeMounts:
                                - {name: config, mountPath: /config, readOnly: true}
                    """,
                "correr": PATCH + "archivo.yaml\nkubectl rollout status deploy/clasificador | tail -n 1\nkubectl exec deploy/clasificador -- head /config/MODELO /config/UMBRAL",
                "params": [("volumes", "de dónde sale: un configMap, un secret, un disco (persistentVolumeClaim)"), ("volumeMounts", "en qué carpeta del contenedor aparece"),
                           ("/config/UMBRAL", "cada clave es un archivo")],
                "ojo": "El archivo se actualiza solo en 1 o 2 minutos, pero tu app tiene que volver a leerlo; las variables, nunca. Montar encima de una carpeta de la imagen tapa lo que tenía.",
            },
        ],
    },
    {
        "id": "probes",
        "titulo": "Probes: ¿ya arrancó, atiende, sigue vivo?",
        "corto": "Probes",
        "que": "Una probe es una pregunta que Kubernetes le hace a tu contenedor cada pocos segundos. Cada una tiene su consecuencia: esperar, quitarle el tráfico o reiniciarlo.",
        "color": "#B4237A",
        "tarjetas": [
            {
                "titulo": "Que no reciba tráfico hasta estar listo",
                "fn": "readinessProbe",
                "archivo": "readiness.yaml",
                "antes": antes("clasificador", copias=1),
                "yaml": """
                    spec:
                      template:
                        spec:
                          containers:
                            - name: clasificador
                              env: [{name: CARGA_S, value: "8"}]
                              readinessProbe:
                                httpGet: {path: /readyz, port: 8080}
                                periodSeconds: 2
                                failureThreshold: 3
                    """,
                "correr": PATCH + "readiness.yaml\nsleep 4; kubectl get pods\nkubectl rollout status deploy/clasificador | tail -n 1\nkubectl get pods",
                "params": [("httpGet", "pregunta por HTTP: 200 a 399 es sí; también hay tcpSocket, grpc y exec"), ("periodSeconds", "cada cuántos segundos, toda la vida del pod (10 si no lo pones)"),
                           ("failureThreshold", "cuántos fallos seguidos para sacarlo del Service (3)"), ("CARGA_S", "aquí, los 8 segundos que tarda en cargar el modelo")],
                "ojo": "Si falla, el pod no se reinicia: solo deja de recibir tráfico hasta que vuelva a pasar. Si aquí revisas la base de datos, el día que se caiga saldrán todos los pods a la vez.",
            },
            {
                "titulo": "Darle tiempo a un modelo que tarda en cargar",
                "fn": "startupProbe",
                "archivo": "startup.yaml",
                "antes": antes("clasificador", copias=1),
                "yaml": """
                    spec:
                      template:
                        spec:
                          containers:
                            - name: clasificador
                              env: [{name: CARGA_S, value: "12"}]
                              startupProbe:
                                httpGet: {path: /readyz, port: 8080}
                                periodSeconds: 2
                                failureThreshold: 30
                              livenessProbe:
                                httpGet: {path: /healthz, port: 8080}
                    """,
                "correr": PATCH + "startup.yaml\nkubectl rollout status deploy/clasificador | tail -n 1\nkubectl events | grep 'Startup probe'\nkubectl get pods",
                "params": [("startupProbe", "mientras no pasa, las otras dos ni preguntan"), ("30 × 2 s", "failureThreshold × periodSeconds, el plazo: hasta 60 s para arrancar; después, lo reinicia"),
                           ("livenessProbe", "la que reinicia si se cuelga: tarjeta 3"), ("Completed", "el pod viejo, que ya se apagó")],
                "ojo": "Mide la carga en el nodo real, con el modelo real, y deja margen: si el plazo no alcanza, se reinicia sin fin.",
            },
            {
                "titulo": "Reiniciarlo si se cuelga",
                "fn": "livenessProbe",
                "archivo": "liveness.yaml",
                "antes": antes("clasificador", copias=1),
                "yaml": """
                    spec:
                      template:
                        spec:
                          containers:
                            - name: clasificador
                              livenessProbe:
                                httpGet: {path: /healthz, port: 8080}
                                periodSeconds: 2
                                timeoutSeconds: 1
                                failureThreshold: 3
                    """,
                "correr": PATCH + "liveness.yaml\nkubectl rollout status deploy/clasificador | tail -n 1\nkubectl exec deploy/clasificador -- wget -qO- localhost:8080/colgar\nsleep 10; kubectl get pods\nkubectl events | grep liveness",
                "params": [("livenessProbe", "si falla, el kubelet (el agente de cada nodo) mata el contenedor y arranca otro"), ("3 × 2 s", "a los 6 s sin respuesta, reinicia; es corto para verlo aquí: si no pones nada, son 3 × 10 s"),
                           ("timeoutSeconds", "cuántos segundos espera la respuesta (1 si no lo pones)"),
                           ("/healthz", "solo contesta «sigo vivo»: no revisa la base ni el modelo"), ("/colgar", "aquí, deja el servicio sin responder para ver qué pasa")],
                "ojo": "No le metas dependencias: si se cae la base de datos, reiniciaría todos tus pods sanos y no arreglaría nada.",
            },
            {
                "titulo": "Apagarse sin cortar a nadie",
                "fn": "preStop",
                "archivo": "apagado.yaml",
                "antes": antes("clasificador", copias=1),
                "yaml": """
                    spec:
                      template:
                        spec:
                          terminationGracePeriodSeconds: 30
                          containers:
                            - name: clasificador
                              lifecycle:
                                preStop:
                                  sleep: {seconds: 5}
                    """,
                "correr": PATCH + "apagado.yaml\nkubectl rollout status deploy/clasificador | tail -n 1\nsleep 2; time kubectl delete pod -l app=clasificador",
                "params": [("preStop", "corre primero: 5 s atendiendo mientras los demás se enteran de que se va (sleep funciona desde la versión 1.30)"), ("SIGTERM", "después llega la señal de «termina»: tu app acaba lo pendiente y sale"),
                           ("terminationGracePeriodSeconds", "el plazo de todo junto (30 si no lo pones); al vencer, SIGKILL y código 137")],
                "ojo": "El preStop gasta del mismo plazo. Si tu request más lenta tarda 40 s, sube el plazo a más de 45.",
            },
        ],
    },
    {
        "id": "recursos",
        "titulo": "Recursos y en qué nodo cae",
        "corto": "Recursos",
        "que": "Cada contenedor dice cuánto aparta (request) y cuánto es lo máximo (limit). Con el request, el scheduler (el que reparte los pods) elige en qué nodo cae cada uno.",
        "color": "#8F6210",
        "tarjetas": [
            {
                "titulo": "Apartar CPU y memoria, y poner un tope",
                "fn": "resources",
                "archivo": "recursos.yaml",
                "antes": antes("clasificador", copias=1),
                "yaml": """
                    spec:
                      template:
                        spec:
                          containers:
                            - name: clasificador
                              resources:
                                requests: {cpu: 500m, memory: 512Mi}
                                limits: {memory: 1Gi}
                    """,
                "correr": PATCH + "recursos.yaml\nkubectl rollout status deploy/clasificador | tail -n 1\nsleep 2; kubectl describe pod -l app=clasificador | grep -A 4 'Limits:'",
                "params": [("requests", "lo que se aparta: con esto elige nodo, aunque no lo uses"), ("limits", "el tope: de memoria, lo mata; de CPU, lo frena"),
                           ("500m", "medio core (1000m = 1 core)"), ("512Mi · 1Gi", "memoria en base 2; con M y G es base 10")],
                "ojo": "Si solo pones limits, el request vale lo mismo. Mucha gente no pone límite de CPU: mira la pestaña Trampas.",
            },
            {
                "titulo": "Se pasó de memoria",
                "fn": "OOMKilled",
                "archivo": "goloso.yaml",
                "antes": antes(),
                "yaml": """
                    apiVersion: v1
                    kind: Pod
                    metadata:
                      name: goloso
                    spec:
                      restartPolicy: Never
                      containers:
                        - name: goloso
                          image: python:3.12-alpine
                          command: ["python", "-c", "x = bytearray(200_000_000)"]
                          resources:
                            limits: {memory: 64Mi}
                    """,
                "correr": "kubectl apply -f goloso.yaml\nkubectl wait pod/goloso --for=jsonpath='{.status.phase}'=Failed >/dev/null\nkubectl get pod goloso\nkubectl logs goloso\nkubectl describe pod goloso | grep -A 2 'State:'",
                "params": [("OOMKilled", "out of memory: el kernel lo mató por pasar limits.memory"), ("137", "128 + 9: murió por SIGKILL, una señal que no se puede atrapar"),
                           ("restartPolicy: Never", "aquí, para verlo quieto; en un Deployment se reinicia una y otra vez")],
                "ojo": "El programa no alcanza a escribir por qué murió: los logs no lo dicen, describe sí. Y no es «CUDA out of memory»: ese es de la memoria de la GPU y sí sale en el log.",
            },
            {
                "titulo": "Quién sale primero si al nodo le falta memoria",
                "fn": "qosClass",
                "antes": antes(extra="""
for caso in 'sin-nada {}' 'solo-request {"requests":{"memory":"32Mi"}}' 'todo-igual {"limits":{"cpu":"100m","memory":"32Mi"}}'; do
  kubectl run "${caso%% *}" --image=registry.k8s.io/pause:3.10 --overrides='{"spec":{"containers":[{"name":"c","image":"registry.k8s.io/pause:3.10","resources":'"${caso#* }"'}]}}'
done
kubectl wait pod --all --for=condition=Ready"""),
                "cmd": "kubectl get pods -o custom-columns='POD:.metadata.name,QOS:.status.qosClass'",
                "params": [("BestEffort", "no pide nada: el primero en salir"), ("Burstable", "pide algo; sale antes si usa más de lo que pidió"),
                           ("Guaranteed", "CPU y memoria con limit igual al request en todos sus contenedores: de los últimos")],
                "ojo": "La clase la calcula Kubernetes, no la escribes. Pedir solo una GPU te deja en BestEffort: pide también CPU y memoria.",
            },
            {
                "titulo": "Cuánto usas y cuánto apartaste",
                "fn": "top",
                "antes": antes("clasificador", "gateway", extra="until [ $(kubectl top pods --no-headers 2>/dev/null | wc -l) -eq 3 ]; do sleep 2; done"),
                "cmd": "kubectl top pods\nkubectl describe node hoja-k8s-worker | grep -A 5 '^Allocated'",
                "params": [("top", "el uso de ahora; necesita metrics-server instalado en el clúster"), ("Allocated resources", "la suma de lo que apartaron los pods de ese nodo"),
                           ("top nodes", "lo mismo por nodo"), ("hoja-k8s-worker", "el nodo de aquí; los tuyos salen con kubectl get nodes")],
                "ojo": "El scheduler suma requests, no uso: un nodo casi sin trabajo puede estar «lleno» y no aceptar tu pod.",
            },
            {
                "titulo": "Pedir una GPU",
                "fn": "nvidia.com/gpu",
                "archivo": "gpu.yaml",
                "antes": antes(),
                "yaml": """
                    apiVersion: v1
                    kind: Pod
                    metadata:
                      name: clasificador-gpu
                    spec:
                      containers:
                        - name: clasificador
                          image: alba/clasificador:v3
                          resources:
                            requests: {cpu: "1", memory: 4Gi}
                            limits: {nvidia.com/gpu: 1, memory: 8Gi}
                    """,
                "correr": "kubectl apply -f gpu.yaml\nsleep 1; kubectl get pod clasificador-gpu\nkubectl events --for pod/clasificador-gpu",
                "params": [("nvidia.com/gpu: 1", "GPUs enteras, en limits; no se piden a medias ni se comparten (salvo que el clúster las reparta con time-slicing o MIG)"),
                           ("device plugin", "el programa de NVIDIA que anuncia las GPUs de cada nodo"), ("Insufficient", "ningún nodo tiene una libre: aquí no hay ninguna"),
                           ("untolerated taint(s)", "el otro nodo es el control plane (el que manda): rechaza pods con una marca, el taint (tarjeta 7)")],
                "ojo": "¿El nodo sí tiene GPU y sale el mismo mensaje? Mira Allocatable en describe node: si no aparece nvidia.com/gpu, falta el device plugin; si aparece, están ocupadas.",
            },
            {
                "titulo": "Mandarlo a cierto tipo de nodo",
                "fn": "nodeSelector",
                "archivo": "nodo.yaml",
                "antes": antes("clasificador", copias=1),
                "despues": LIMPIA,
                "yaml": """
                    spec:
                      template:
                        spec:
                          nodeSelector:
                            workload: gpu-t4
                    """,
                "correr": PATCH + "nodo.yaml\nsleep 2; kubectl get pods\nkubectl label node hoja-k8s-worker workload=gpu-t4\nkubectl rollout status deploy/clasificador | tail -n 1",
                "params": [("nodeSelector", "solo nodos que tengan todas esas labels"), ("label node", "le pone la label al nodo; en la nube la pone el grupo de nodos"),
                           ("get nodes --show-labels", "qué labels hay")],
                "ojo": "Un typo en la label no da error: el pod se queda en Pending para siempre, y el autoscaler de nodos (el que agrega máquinas) tampoco le va a crear uno.",
            },
            {
                "titulo": "Reservar los nodos caros",
                "fn": "tolerations",
                "archivo": "con-permiso.yaml",
                "antes": antes(),
                "despues": LIMPIA,
                "yaml": """
                    apiVersion: v1
                    kind: Pod
                    metadata:
                      name: con-permiso
                    spec:
                      tolerations:
                        - key: nvidia.com/gpu
                          operator: Exists
                          effect: NoSchedule
                      containers:
                        - {name: c, image: registry.k8s.io/pause:3.10}
                    """,
                "correr": "kubectl taint node hoja-k8s-worker nvidia.com/gpu=present:NoSchedule\nkubectl run sin-permiso --image=registry.k8s.io/pause:3.10\nkubectl apply -f con-permiso.yaml\nkubectl wait pod/con-permiso --for=condition=Ready\nkubectl get pods\nkubectl events --for pod/sin-permiso",
                "params": [("taint", "una marca en el nodo que rechaza pods: clave=valor:efecto; se quita con nvidia.com/gpu- (con el guion al final)"), ("tolerations", "el permiso del pod para entrar"),
                           ("NoSchedule", "no entran nuevos; NoExecute además saca a los que ya corren")],
                "ojo": "La toleration deja entrar, no obliga a ir: para que caiga en el nodo de GPU, agrega nodeSelector. Desde la versión 1.35 (y en los últimos parches de la 1.34) el mensaje ya no dice qué taint fue: búscalo en describe node.",
            },
        ],
    },
    {
        "id": "rollouts",
        "titulo": "Sacar una versión y volver atrás",
        "corto": "Rollout",
        "que": "Un rollout cambia los pods viejos por nuevos poco a poco. Empieza cuando cambias el molde del pod: la imagen, una variable, los recursos.",
        "color": "#0E7490",
        "tarjetas": [
            {
                "titulo": "Cambiar de versión",
                "fn": "rollout status",
                "antes": antes("clasificador"),
                "cmd": "kubectl set image deploy/clasificador clasificador=alba/clasificador:v4\nkubectl rollout status deploy/clasificador\nkubectl exec deploy/clasificador -- wget -qO- localhost:8080/predecir",
                "params": [("set image", "deploy/nombre contenedor=imagen:tag"), ("rollout status", "espera al final; sale con error si no termina: úsalo en tu CI"),
                           ("--timeout=5m", "cuánto esperar")],
                "ojo": "set image cambia el clúster y no tu archivo: el siguiente apply regresa la versión del YAML. En equipo, cambia el YAML.",
            },
            {
                "titulo": "Que nunca haya menos copias durante el cambio",
                "fn": "maxUnavailable",
                "archivo": "estrategia.yaml",
                "antes": antes("clasificador"),
                "yaml": """
                    spec:
                      strategy:
                        type: RollingUpdate
                        rollingUpdate:
                          maxSurge: 1
                          maxUnavailable: 0
                    """,
                "correr": PATCH + "estrategia.yaml\nkubectl set image deploy/clasificador clasificador=alba/clasificador:v4\nkubectl get deploy -w & sleep 8; kill %1",
                "params": [("maxSurge", "cuántos pods de más puede crear"), ("maxUnavailable", "cuántos listos de menos acepta"),
                           ("READY 3/2", "3 listos de 2 que pediste: el de más es el nuevo"), ("25% y 25%", "los valores si no pones nada; con 2 copias da lo mismo que esto, con 4 ya puede faltar una"),
                           ("type: Recreate", "borra todos y luego crea: hay corte, pero no necesita lugar de más")],
                "ojo": "maxSurge: 1 en un servicio con GPU pide una GPU libre extra. Si no la hay, el pod nuevo se queda en Pending y el rollout no avanza.",
            },
            {
                "titulo": "Volver a la versión anterior",
                "fn": "rollout undo",
                "antes": antes("clasificador", extra="kubectl annotate deploy/clasificador kubernetes.io/change-cause='modelo v3'\nkubectl set image deploy/clasificador clasificador=alba/clasificador:v4\nkubectl annotate deploy/clasificador kubernetes.io/change-cause='modelo v4'\nkubectl rollout status deploy/clasificador"),
                "cmd": "kubectl rollout history deploy/clasificador\nkubectl rollout undo deploy/clasificador\nkubectl rollout status deploy/clasificador | tail -n 1\nkubectl rollout history deploy/clasificador",
                "params": [("history", "las versiones guardadas (10 si no cambias revisionHistoryLimit)"), ("undo", "vuelve a la anterior: la 1 reaparece como 3; --to-revision=N, a una en especial"),
                           ("CHANGE-CAUSE", "sale de la anotación kubernetes.io/change-cause; aquí se puso antes con kubectl annotate")],
                "ojo": "undo regresa el molde del pod, no el ConfigMap ni la base de datos. Si una herramienta como Argo CD copia al clúster lo que hay en git (GitOps), dura poco: ahí se revierte en git.",
            },
            {
                "titulo": "Un tag roto no tira el servicio",
                "fn": "--timeout",
                "antes": antes("clasificador"),
                "cmd": "kubectl set image deploy/clasificador clasificador=alba/clasificador:v9\nkubectl rollout status deploy/clasificador --timeout=8s\nkubectl get deploy\nkubectl get pods",
                "params": [("--timeout=8s", "deja de esperar y sale con error; el rollout sigue como estaba"), ("UP-TO-DATE 1", "un pod con la versión nueva, que no arranca"),
                           ("AVAILABLE 2", "los viejos siguen atendiendo"), ("progressDeadlineSeconds", "a los 600 s marca el rollout como fallido")],
                "ojo": "Kubernetes no vuelve atrás solo: se queda a medias hasta que corres rollout undo o arreglas el tag.",
            },
            {
                "titulo": "Que un mantenimiento no te deje en cero",
                "fn": "PodDisruptionBudget",
                "archivo": "pdb.yaml",
                "antes": antes("clasificador"),
                "despues": LIMPIA,
                "yaml": """
                    apiVersion: policy/v1
                    kind: PodDisruptionBudget
                    metadata:
                      name: clasificador
                    spec:
                      minAvailable: 1
                      selector:
                        matchLabels: {app: clasificador}
                    """,
                "correr": "kubectl apply -f pdb.yaml\nsleep 1; kubectl get pdb\nkubectl drain hoja-k8s-worker --ignore-daemonsets --delete-emptydir-data --pod-selector=app=clasificador --timeout=8s 2>&1 | grep -E 'evicted|Cannot'",
                "params": [("minAvailable", "cuántos listos deben quedar (o maxUnavailable: cuántos pueden faltar)"), ("drain", "vacía un nodo para apagarlo o actualizarlo: saca sus pods respetando el PDB"),
                           ("--ignore-daemonsets · --delete-emptydir-data", "sin ellos drain se niega si hay pods de sistema (uno por nodo) o con disco temporal, que se pierde"),
                           ("--pod-selector", "aquí, para sacar solo los del clasificador; para apagar el nodo, sin él"), ("uncordon nodo", "lo vuelve a abrir cuando terminas")],
                "ojo": "Aquí el segundo pod no sale porque el reemplazo del primero no tiene otro nodo donde arrancar. Con una sola copia y minAvailable: 1, el nodo no se vacía nunca. Y el PDB no protege de una caída: solo de lo que se hace a propósito.",
            },
        ],
    },
    {
        "id": "autoscaling",
        "titulo": "Escalar y correr trabajos",
        "corto": "Escala",
        "que": "Más copias cuando hay más carga, y tareas que corren una vez y terminan: evaluar un modelo, procesar un lote, limpiar cada noche.",
        "color": "#6150D9",
        "tarjetas": [
            {
                "titulo": "Más copias, a mano",
                "fn": "scale",
                "antes": antes("clasificador"),
                "cmd": "kubectl scale deploy/clasificador --replicas=4\nkubectl rollout status deploy/clasificador | tail -n 1\nkubectl get deploy clasificador",
                "params": [("--replicas=4", "cuántas quieres ahora"), ("--replicas=0", "lo apaga sin borrarlo")],
                "ojo": "No crea una revisión nueva ni cambia tu archivo: el siguiente apply regresa al replicas: del YAML.",
            },
            {
                "titulo": "Más copias cuando sube la CPU",
                "fn": "HorizontalPodAutoscaler",
                "archivo": "hpa.yaml",
                "antes": antes("clasificador", copias=1, extra="""
kubectl run carga --image=busybox:1.37 --command -- sh -c 'while true; do wget -qO- http://clasificador/quemar; done'
until [ "$(kubectl top pods -l app=clasificador --no-headers 2>/dev/null | awk '{print int($2)}')" -gt 300 ] 2>/dev/null; do sleep 2; done"""),
                "yaml": """
                    apiVersion: autoscaling/v2
                    kind: HorizontalPodAutoscaler
                    metadata:
                      name: clasificador
                    spec:
                      scaleTargetRef: {apiVersion: apps/v1, kind: Deployment, name: clasificador}
                      minReplicas: 1
                      maxReplicas: 4
                      metrics:
                        - type: Resource
                          resource:
                            name: cpu
                            target: {type: Utilization, averageUtilization: 60}
                    """,
                "correr": "kubectl apply -f hpa.yaml\nkubectl wait hpa/clasificador --for=jsonpath='{.status.currentReplicas}'=4 --timeout=90s\nkubectl get hpa",
                "params": [("averageUtilization: 60", "60 % de lo que pidió cada pod en requests.cpu, en promedio"), ("TARGETS", "uso de ahora / objetivo; aquí, otro pod le manda trabajo sin parar para que suba"), ("copias", "techo(copias actuales × uso ÷ objetivo), entre el mínimo y el máximo"),
                           ("al bajar", "usa la recomendación más alta de los últimos 5 minutos, para no oscilar"), ("KEDA", "un complemento para escalar por otra señal: una cola, la latencia o la GPU")],
                "ojo": "Necesita metrics-server y requests.cpu; sin eso, TARGETS dice <unknown> y no escala. En un servicio con GPU la CPU casi no se mueve: escala por la cola.",
            },
            {
                "titulo": "Una tarea que corre y termina",
                "fn": "Job",
                "archivo": "evaluar.yaml",
                "antes": antes(),
                "yaml": """
                    apiVersion: batch/v1
                    kind: Job
                    metadata:
                      name: evaluar-v4
                    spec:
                      backoffLimit: 2
                      ttlSecondsAfterFinished: 3600
                      template:
                        spec:
                          restartPolicy: Never
                          containers:
                            - name: evaluar
                              image: python:3.12-alpine
                              command: ["python", "-c", "print('exactitud v4:', 46 / 50)"]
                    """,
                "correr": "kubectl apply -f evaluar.yaml\nkubectl wait job/evaluar-v4 --for=condition=Complete --timeout=60s\nkubectl logs job/evaluar-v4\nkubectl get job evaluar-v4",
                "params": [("backoffLimit", "cuántos reintentos antes de darlo por fallido (6 si no lo pones)"), ("ttlSecondsAfterFinished", "se borra solo, con sus logs, una hora después"),
                           ("restartPolicy", "Never u OnFailure: un Job no acepta Always"), ("activeDeadlineSeconds", "tiempo máximo de todo el Job")],
                "ojo": "El molde de un Job no se puede cambiar: para correr otra versión, bórralo o usa otro nombre. Puede correr dos veces: que repetirlo no haga daño.",
            },
            {
                "titulo": "Lo mismo cada noche",
                "fn": "CronJob",
                "archivo": "limpieza.yaml",
                "antes": antes(),
                "yaml": """
                    apiVersion: batch/v1
                    kind: CronJob
                    metadata: {name: limpieza}
                    spec:
                      schedule: "0 3 * * *"
                      timeZone: America/Mexico_City
                      concurrencyPolicy: Forbid
                      jobTemplate:
                        spec:
                          template:
                            spec:
                              restartPolicy: Never
                              containers:
                                - name: limpieza
                                  image: busybox:1.37
                                  command: ["echo", "borré 12 fotos vencidas"]
                    """,
                "correr": "kubectl apply -f limpieza.yaml\nkubectl get cronjob\nkubectl create job prueba --from=cronjob/limpieza\nkubectl wait job/prueba --for=condition=Complete --timeout=60s\nkubectl logs job/prueba",
                "params": [("schedule", "minuto, hora, día, mes y día de la semana: aquí, 3:00 cada día"), ("timeZone", "sin esto es la hora del clúster, casi siempre UTC"),
                           ("concurrencyPolicy: Forbid", "si la anterior no acabó, se salta esta"), ("create job --from=", "lo corre ahora, sin esperar a las 3")],
                "ojo": "Pruébalo con create job el mismo día: si no, el primer error lo ves mañana. Nadie avisa cuando falla: pon una alerta.",
            },
        ],
    },
    {
        "id": "diagnostico",
        "titulo": "Encontrar por qué no arranca",
        "corto": "Diagnóstico",
        "que": "Siempre en el mismo orden: estado (get), eventos (events o describe), logs y, al final, entrar (exec o debug).",
        "color": "#C9461C",
        "tarjetas": [
            {
                "titulo": "Empezar por los avisos",
                "fn": "events",
                "antes": antes(extra="""
kubectl create deployment gateway --image=alba/gateway:v1
kubectl set env deploy/gateway --from=configmap/no-existe 2>/dev/null || true
kubectl patch deploy gateway -p '{"spec":{"template":{"spec":{"containers":[{"name":"gateway","envFrom":[{"configMapRef":{"name":"gateway"}}]}]}}}}'
kubectl run lote --image=alba/clasificador:v3 --overrides='{"spec":{"containers":[{"name":"lote","image":"alba/clasificador:v3","resources":{"requests":{"memory":"900Gi"}}}]}}'
until kubectl events --types=Warning | grep -q 'not found' && kubectl events --types=Warning | grep -q FailedScheduling; do sleep 1; done"""),
                "cmd": "kubectl get pods\nkubectl events --types=Warning",
                "params": [("--types=Warning", "solo lo que salió mal, lo más nuevo abajo"), ("--for pod/nombre", "los de un solo objeto"), ("-A", "todo el clúster"),
                           ("(x2 over 1s)", "el mismo aviso, repetido")],
                "ojo": "Se guardan más o menos 1 hora. Si el problema fue anoche, aquí ya no está: para eso son los logs guardados aparte.",
            },
            {
                "titulo": "Pending: ningún nodo lo acepta",
                "fn": "Pending",
                "antes": antes(extra="""kubectl run lote --image=alba/clasificador:v3 --overrides='{"spec":{"containers":[{"name":"lote","image":"alba/clasificador:v3","resources":{"requests":{"memory":"900Gi"}}}]}}'
until kubectl events | grep -q FailedScheduling; do sleep 0.5; done"""),
                "cmd": "kubectl get pods --field-selector=status.phase=Pending\nkubectl get pod lote -o jsonpath='{.status.conditions[0].message}'",
                "params": [("Insufficient memory (o cpu)", "pide más de lo que queda sin apartar"), ("didn't match … selector", "ningún nodo tiene la label que pide"),
                           ("untolerated taint(s)", "el nodo está reservado y al pod le falta la toleration"), ("unbound … PersistentVolumeClaims", "espera un disco")],
                "ojo": "El filtro también trae pods que ya tienen nodo y están bajando su imagen. Lee el conteo por motivo: «0/2» son todos los nodos y cada uno tiene su razón. Lo que sigue a preemption: no es la causa.",
            },
            {
                "titulo": "ImagePullBackOff: no pudo bajar la imagen",
                "fn": "ImagePullBackOff",
                "antes": antes(),
                "cmd": "kubectl run gateway --image=nginx:v99\nkubectl wait pod/gateway --for=jsonpath='{.status.containerStatuses[0].state.waiting.reason}'=ImagePullBackOff --timeout=60s\nkubectl get pod gateway\nkubectl events --for pod/gateway --types=Warning | grep Failed | head -n 1",
                "params": [("not found", "el nombre o el tag están mal escritos, o nadie subió la imagen"), ("unauthorized · denied", "registry privado: falta imagePullSecrets o el permiso del nodo"),
                           ("no match for platform", "la hiciste en tu Mac (arm64) y el nodo es amd64: docker build --platform linux/amd64"),
                           ("ErrImagePull", "lo mismo, recién fallado; BackOff es que espera para reintentar")],
                "ojo": "No es tu código: el contenedor nunca arrancó, así que no hay logs.",
            },
            {
                "titulo": "CrashLoopBackOff: arranca y se muere",
                "fn": "--previous",
                "antes": antes(extra="""
kubectl create deployment clasificador --image=alba/clasificador:v3
kubectl set env deploy/clasificador MODELO=v5
until kubectl get pods | grep -q 'CrashLoopBackOff *[2-9]'; do   # la anotación hace que el kubelet revise el pod ya, y no en su siguiente vuelta
  sleep 3; kubectl annotate pods --all revisar=$RANDOM --overwrite; sleep 1
done"""),
                "cmd": "kubectl get pods\nkubectl logs deploy/clasificador --previous | tail -n 1\nkubectl describe pod -l app=clasificador | grep -A 2 'Last State:'",
                "params": [("--previous", "el log del intento que murió, no del que apenas arranca"), ("Exit Code", "1: error de tu programa · 137: lo mataron (memoria o liveness) · 143: SIGTERM"),
                           ("StartError, 128", "el comando no existe en la imagen"), ("BackOff", "espera 10, 20, 40 s… hasta 5 minutos entre intentos")],
                "ojo": "Es el síntoma; la causa casi siempre está en las últimas líneas del log. Si no hay log, mira Exit Code. Entre un intento y otro, STATUS también puede decir Error. No borres el pod para «arreglarlo»: se lleva ese log.",
            },
            {
                "titulo": "Entrar a una imagen que no trae shell",
                "fn": "debug",
                "antes": antes(extra="kubectl run gateway --image=registry.k8s.io/pause:3.10\nkubectl wait pod/gateway --for=condition=Ready"),
                "cmd": "kubectl exec gateway -- sh 2>&1 | grep -o 'exec: \"sh\".*'\nkubectl debug gateway --image=busybox:1.37 --target=gateway \\\n  --profile=general --container=lupa -- ps\nsleep 3; kubectl logs gateway -c lupa",
                "params": [("debug", "mete un contenedor temporal al pod, sin reiniciarlo"), ("--image=busybox:1.37", "la imagen que sí trae herramientas"),
                           ("--target=gateway", "para ver los procesos de ese contenedor"),
                           ("--profile=general · --container=lupa", "permisos para inspeccionar procesos · el nombre que le pones al temporal"), ("-it … -- sh", "lo normal: entrar con una terminal")],
                "ojo": "El contenedor temporal no se puede quitar: queda en el pod hasta que el pod se borra.",
            },
        ],
    },
    {
        "id": "trampas",
        "titulo": "Trampas que no truenan",
        "corto": "Trampas",
        "que": "Lo que Kubernetes acepta sin error y da un resultado malo. En cada una: ✖ así se ve el error, ✔ así sí se arregla.",
        "color": "#C2441D",
        "tarjetas": [
            {
                "titulo": "Un Service que no encuentra a nadie",
                "fn": "selector",
                "archivo": "servicio.yaml",
                "antes": antes("clasificador", extra="kubectl delete svc clasificador"),
                "yaml": """
                    apiVersion: v1
                    kind: Service
                    metadata: {name: clasificador}
                    spec:
                      selector: {app: clasificadro}
                      ports: [{port: 80, targetPort: 8080}]
                    """,
                "correr": "kubectl apply -f servicio.yaml\nkubectl get endpointslices",
                "bien": """
                    apiVersion: v1
                    kind: Service
                    metadata: {name: clasificador}
                    spec:
                      selector: {app: clasificador}
                      ports: [{port: 80, targetPort: 8080}]
                    """,
                "bien_correr": "kubectl apply -f servicio.yaml\nsleep 1; kubectl get endpointslices",
                "ojo": "Una letra cambiada: el Service se crea, tiene IP y nombre, y toda llamada falla. ENDPOINTS vacío es la pista.",
            },
            {
                "titulo": "Cambiar el ConfigMap no cambia nada",
                "fn": "rollout restart",
                "antes": antes("clasificador", copias=1, extra="kubectl create configmap clasificador --from-literal=MODELO=v3\nkubectl set env deploy/clasificador --from=configmap/clasificador\nkubectl rollout status deploy/clasificador"),
                "cmd": "kubectl patch configmap clasificador -p '{\"data\":{\"MODELO\":\"v4\"}}'\nkubectl exec deploy/clasificador -- wget -qO- localhost:8080/predecir",
                "bien": "kubectl patch configmap clasificador -p '{\"data\":{\"MODELO\":\"v4\"}}'\nkubectl rollout restart deploy/clasificador\nkubectl rollout status deploy/clasificador | tail -n 1\nkubectl exec deploy/clasificador -- wget -qO- localhost:8080/predecir",
                "ojo": "Las variables se leen al arrancar: el pod sigue con v3 hasta que se reemplaza. rollout restart los cambia poco a poco.",
            },
            {
                "titulo": "La liveness reinicia un pod que solo está ocupado",
                "fn": "livenessProbe",
                "archivo": "liveness.yaml",
                "antes": antes("clasificador", copias=1, extra="""
kubectl set env deploy/clasificador INFERENCIA_MS=400
kubectl rollout status deploy/clasificador
kubectl run carga --image=busybox:1.37 --command -- sh -c 'for i in 1 2 3 4 5 6 7 8; do while true; do wget -qO- http://clasificador/predecir; done & done; wait'
kubectl wait pod/carga --for=condition=Ready"""),
                "yaml": """
                    spec:
                      template:
                        spec:
                          containers:
                            - name: clasificador
                              livenessProbe:
                                httpGet: {path: /predecir, port: 8080}
                                periodSeconds: 3
                    """,
                "correr": PATCH + "liveness.yaml\nkubectl rollout status deploy/clasificador | tail -n 1\nsleep 25; kubectl get pods -l app=clasificador",
                "bien": """
                    spec:
                      template:
                        spec:
                          containers:
                            - name: clasificador
                              livenessProbe:
                                httpGet: {path: /healthz, port: 8080}
                                periodSeconds: 3
                                timeoutSeconds: 3
                    """,
                "bien_correr": PATCH + "liveness.yaml\nkubectl rollout status deploy/clasificador | tail -n 1\nsleep 25; kubectl get pods -l app=clasificador",
                "ojo": "Con 8 clientes en fila, la predicción tarda más de 1 s (el timeout si no pones otro). La probe falla y reinicia justo cuando más falta hace.",
            },
            {
                "titulo": "El mismo tag con otra imagen",
                "fn": ":latest",
                "antes": antes(extra="""
retag() { docker exec $NODO ctr -n k8s.io images tag --force docker.io/alba/clasificador:$1 docker.io/alba/clasificador:latest; }
retag v3
sed -i '' 's/image: .*/image: alba\\/clasificador:latest\\n          imagePullPolicy: IfNotPresent/' k8s/clasificador.yaml
subir clasificador
retag v4"""),
                "cmd": "# alguien subió el modelo v4 con el mismo tag :latest\nkubectl apply -f k8s/clasificador.yaml\nkubectl exec deploy/clasificador -- wget -qO- localhost:8080/predecir",
                "bien": "sed -i '' 's/:latest/:v4/' k8s/clasificador.yaml\nkubectl apply -f k8s/clasificador.yaml\nkubectl rollout status deploy/clasificador | tail -n 1\nkubectl exec deploy/clasificador -- wget -qO- localhost:8080/predecir",
                "ojo": "El YAML es igual, así que no hay rollout (unchanged) y sigue v3. Peor: un pod que nazca mañana sí puede traer v4. Un tag por versión, y nunca se reusa.",
            },
            {
                "titulo": "El límite de CPU que hace lento al servicio",
                "fn": "limits",
                "archivo": "cpu.yaml",
                "antes": antes("clasificador", copias=1),
                "yaml": """
                    spec:
                      template:
                        spec:
                          containers:
                            - name: clasificador
                              resources:
                                requests: {cpu: 100m}
                                limits: {cpu: 200m}
                    """,
                "correr": PATCH + "cpu.yaml\nkubectl rollout status deploy/clasificador | tail -n 1\nkubectl exec deploy/clasificador -- wget -qO- localhost:8080/quemar\nkubectl exec deploy/clasificador -- grep nr_ /sys/fs/cgroup/cpu.stat",
                "bien": """
                    spec:
                      template:
                        spec:
                          containers:
                            - name: clasificador
                              resources:
                                requests: {cpu: 200m}
                    """,
                "bien_correr": PATCH + "cpu.yaml\nkubectl rollout status deploy/clasificador | tail -n 1\nkubectl exec deploy/clasificador -- wget -qO- localhost:8080/quemar\nkubectl exec deploy/clasificador -- grep nr_ /sys/fs/cgroup/cpu.stat",
                "ojo": "El mismo trabajo tarda varias veces más, aunque al nodo le sobre CPU. Al gastar su cuota de cada 100 ms, el kernel lo congela hasta la siguiente (nr_throttled). Nada lo dice en los logs. Si ya tenías el límite, bórralo del manifest: un patch que no lo menciona lo deja.",
            },
            {
                "titulo": "Sin readiness, un rollout «exitoso» que da errores",
                "fn": "readinessProbe",
                "archivo": "carga.yaml",
                "antes": antes("clasificador", copias=1, extra="kubectl patch deploy clasificador --type=json -p '[{\"op\":\"remove\",\"path\":\"/spec/template/spec/containers/0/readinessProbe\"}]'\nkubectl rollout status deploy/clasificador\nkubectl run cliente --image=busybox:1.37 --command -- sleep 600\nkubectl wait pod/cliente --for=condition=Ready"),
                "yaml": """
                    spec:
                      template:
                        spec:
                          containers:
                            - name: clasificador
                              env: [{name: CARGA_S, value: "10"}]
                    """,
                "correr": PATCH + "carga.yaml\nkubectl rollout status deploy/clasificador | tail -n 1\nsleep 1; kubectl exec cliente -- wget -qO- http://clasificador/predecir",
                "bien": """
                    spec:
                      template:
                        spec:
                          containers:
                            - name: clasificador
                              env: [{name: CARGA_S, value: "10"}]
                              readinessProbe:
                                httpGet: {path: /readyz, port: 8080}
                    """,
                "bien_correr": PATCH + "carga.yaml\nkubectl rollout status deploy/clasificador | tail -n 1\nsleep 1; kubectl exec cliente -- wget -qO- http://clasificador/predecir",
                "ojo": "Sin readiness, «listo» es que el proceso arrancó: quitó el pod viejo mientras el nuevo todavía cargaba el modelo (10 s).",
            },
            {
                "titulo": "replicas: en el YAML pelea con el autoscaler",
                "fn": "replicas",
                "antes": antes("clasificador", extra="kubectl autoscale deploy clasificador --min=4 --max=8 --cpu=60%\nuntil [ \"$(kubectl get deploy clasificador -o jsonpath='{.status.readyReplicas}')\" = 4 ]; do sleep 1; done"),
                "cmd": "kubectl get deploy clasificador -o jsonpath='{.spec.replicas}{\"\\n\"}'\nkubectl apply -f k8s/clasificador.yaml     # el archivo dice replicas: 2\nkubectl get deploy clasificador -o jsonpath='{.spec.replicas}{\"\\n\"}'",
                "bien": "sed -i '' '/replicas:/d' k8s/clasificador.yaml\nkubectl apply set-last-applied -f k8s/clasificador.yaml   # una sola vez\nkubectl apply -f k8s/clasificador.yaml\nkubectl get deploy clasificador -o jsonpath='{.spec.replicas}{\"\\n\"}'",
                "ojo": "Cada apply (cada deploy de tu CI) te baja las copias hasta que el autoscaler (HPA) las vuelve a subir, en plena carga. Y si solo borras la línea, el primer apply las baja a 1: set-last-applied lo evita.",
            },
            {
                "titulo": "El proceso nunca se entera de que lo apagan",
                "fn": "exec",
                "antes": antes(),
                "cmd": "kubectl run gateway --image=alba/gateway:v1 --command -- sh -c 'python app.py; echo listo'\nkubectl wait pod/gateway --for=condition=Ready\ntime kubectl delete pod gateway",
                "bien": "kubectl run gateway --image=alba/gateway:v1 --command -- sh -c 'exec python app.py'\nkubectl wait pod/gateway --for=condition=Ready\ntime kubectl delete pod gateway",
                "ojo": "El SIGTERM le llega a sh, que no lo pasa: a los 30 s muere a la fuerza con requests a medias, y cada deploy tarda más. exec deja a python en su lugar.",
            },
        ],
    },
]

for _s in SECCIONES:   # toda tarjeta suelta lo suyo al terminar
    for _t in _s["tarjetas"]:
        _t.setdefault("despues", LIMPIA)

DATOS = [
    ("k8s/clasificador.yaml", CLASIFICADOR),
    ("k8s/gateway.yaml", "igual, con 1 réplica, la imagen\nalba/gateway:v1 y el puerto 8000"),
    ("el clúster", "kind (Kubernetes adentro de Docker)\n· hoja-k8s-control-plane: el que manda\n· hoja-k8s-worker: donde caen los pods\nnamespace: alba\ncontextos: pruebas y prod\n(en esta hoja, el mismo clúster)"),
    ("clasificador:v3 y :v4 responden", "GET /predecir   la predicción (fija)\nGET /readyz     200 si ya cargó el modelo\nGET /healthz    200 si sigue vivo\nGET /quemar     un trabajo fijo de CPU"),
]

if __name__ == "__main__":
    if "--borrar-cluster" in sys.argv:
        borrar_cluster()
        raise SystemExit
    Hoja(
        id="kubernetes",
        titulo="Kubernetes: manifests, kubectl y pods rotos",
        h1="Kubernetes",
        kicker="Hoja rápida · Orquestación",
        descripcion="Hoja rápida de Kubernetes: kubectl, Deployment, Service, probes, recursos, rollouts, HPA y diagnóstico de pods rotos, con la salida real de cada comando y las trampas que no truenan.",
        lead="%%N%% tarjetas en %%S%% pestañas. Cada salida es real: el comando corrió en un clúster de prueba (kind) con los servicios de abajo. Lo resaltado en amarillo es lo que enseña la tarjeta, «Ojo» es lo que falla sin avisar y ← → cambian de pestaña.",
        datos_titulo="<b>De dónde parte cada tarjeta</b> Un namespace <b>alba</b> nuevo, casi siempre con estos dos servicios ya corriendo. Se cierra solo al cambiar de pestaña.",
        datos=DATOS,
        secciones=SECCIONES,
        fuentes=AQUI,
        crear_mundo=crear_mundo,
        versiones=versiones,
        tope=300,
        entorno={"KUBECONFIG": ".kubeconfig", "KUBECACHEDIR": str(TEMPORAL / "cache")},
    ).main()
