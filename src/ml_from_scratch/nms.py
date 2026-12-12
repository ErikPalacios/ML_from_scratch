"""
Pasos (greedy):

1. Ordena las cajas por score, de mayor a menor. Guarda los índices en ese orden y no reordenes las cajas en sí, porque al final devuelves índices del arreglo original.
2. Mientras queden índices por revisar:
    a. Toma el primero, el de mayor score entre los que quedan. Esa caja sobrevive: agrégala a la lista keep.
    b. Calcula el IoU de esa caja contra todas las restantes de una sola vez, sin loop interno.
    c. Descarta las restantes cuyo IoU con la ganadora pase el umbral. Esas son "la misma detección".
    d. Las que no se descartaron siguen en la fila, en el mismo orden, y regresas al paso 2.1.
3. Devuelve keep. Ya sale ordenado por score descendente, porque así fueron ganando.
"""

import numpy as np

def box_iou(boxes_a: list[float], boxes_b: list[float]) -> list[list[float]]:
    # dy = min(box_b[3], box_a[3])-max(box_b[1], box_a[1])
    # dx = min(box_b[2], box_a[2])-max(box_b[0], box_a[0])
    # A(N, 4) B:,(M, 4) -> A[:, None, n]
    dy = np.maximum(np.minimum(boxes_b[:,3], boxes_a[:, None, 3])-np.maximum(boxes_b[:,1], boxes_a[:, None, 1]), 0)
    dx = np.maximum(np.minimum(boxes_b[:,2], boxes_a[:, None, 2])-np.maximum(boxes_b[:,0], boxes_a[:, None, 0]), 0)

    inter = dx*dy # (N,M) 
    A1 = (boxes_a[:,2]-boxes_a[:,0])*(boxes_a[:,3]-boxes_a[:,1]) # (N,)
    A2 = (boxes_b[:,2]-boxes_b[:,0])*(boxes_b[:,3]-boxes_b[:,1]) # (M,)
    # Union: (A1(N,)-inter(N,M))+A2(M,)
        #    (A1[:, None]-inter)+A2
    union = (A1[:, None]-inter)+A2
    valida = union > 0
    union = np.where(valida, union, 1)
    return np.where(valida, inter/union, 0)

def order_by_score(scores: np.ndarray):
    """scores: (N,) float. Devuelve índices (N,) int, de mayor a menor score."""
    return np.argsort(scores)[::-1], np.argsort(-scores)      # opción A: ordenar y voltear
    # return np.argsort(-scores)         # opción B: negar los scores

def nms(boxes: np.ndarray, scores: np.ndarray, threshold: float) -> np.ndarray:
    """Non-Maximum Suppression greedy.

    boxes: (N, 4) float, formato [x1, y1, x2, y2].
    scores: (N,) float.
    iou_threshold: se suprime una caja si su IoU con una ganadora es > iou_threshold.
    Devuelve: (K,) int64, índices de las cajas que sobreviven, de mayor a menor score.
    """    
    keep = []
    order = np.argsort(-scores)
    while len(order):
        keep.append(order[0])
        order = np.delete(order, 0)
        ious = box_iou(np.array([boxes[keep[-1]]]), boxes[order])
        order = order[ious[0] <= threshold]
    return np.array(keep, dtype = np.int64)





boxes = [[ 0,  0, 10, 10],   # 0
         [ 1,  1, 11, 11],   # 1  casi igual a la 0
         [50, 50, 60, 60]]   # 2  lejos
scores = [0.7, 0.9, 0.8]
scores_tramp = np.array([[0.8, 0.8, 0.5]])
iou_threshold = 0.5

print(order_by_score(scores_tramp))