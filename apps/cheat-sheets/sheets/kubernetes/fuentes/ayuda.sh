# Preparación de las tarjetas (no se ve en la hoja). Cada tarjeta empieza con un namespace `alba` recién creado.
NODO=hoja-k8s-worker

espacio() {   # borra lo que dejó la tarjeta anterior y crea el namespace vacío
  kubectl delete ns alba --ignore-not-found --timeout=90s >/dev/null
  kubectl uncordon $NODO >/dev/null
  kubectl taint node $NODO nvidia.com/gpu- >/dev/null 2>&1 || true
  kubectl label node $NODO workload- >/dev/null
  kubectl create ns alba >/dev/null
  until kubectl get serviceaccount default >/dev/null 2>&1; do sleep 0.2; done
}

subir() {   # aplica los archivos de k8s/ que se piden y espera a que estén listos
  for nombre in "$@"; do kubectl apply -f k8s/$nombre.yaml; done
  for nombre in "$@"; do kubectl rollout status deploy/$nombre --timeout=100s; done
}

uno_solo() {   # el clasificador con una réplica y sin esperar a los que se apagan
  sed -i '' 's/replicas: 2/replicas: 1/' k8s/clasificador.yaml
}

limpia() {   # suelta todo sin esperar
  kubectl delete pods --all -n alba --force --grace-period=0 >/dev/null 2>&1
  kubectl delete ns alba --wait=false >/dev/null 2>&1
  kubectl uncordon $NODO; kubectl taint node $NODO nvidia.com/gpu-; kubectl label node $NODO workload-
}
