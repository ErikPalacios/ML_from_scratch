import numpy as np 
def iou(box_a: list[int], box_b: list[int]):
    """box_a, box_b: array-like [x1, y1, x2, y2]. Devuelve float."""
    dy = min(box_b[3], box_a[3])-max(box_b[1], box_a[1])
    dx = min(box_b[2], box_a[2])-max(box_b[0], box_a[0])
    A1 = (box_a[2]-box_a[0])*(box_a[3]-box_a[1])
    A2 = (box_b[2]-box_b[0])*(box_b[3]-box_b[1])

    inter = dy*dx  if dx>0 and dy>0 else 0
    union = (A1-inter)+A2
    return inter/union if union != 0 else 0 


# With 300 predictions and 50 ground truth -> 15000 operations            
def box_iou_loops(boxes_a: list[int], boxes_b: list[int]) -> list[list[float]]: # A(N, 4) B(M, 4)
    ious = [] 
    for box_a in boxes_a:
        row_a = []
        for box_b in boxes_b:
            val = iou(box_a, box_b)
            row_a.append(val)
        ious.append(row_a)
    return ious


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

boxes_a = np.array([
    [ 0.0,  0.0,  2.0,  2.0],   # a0
    [ 1.0,  1.0,  3.0,  3.0],   # a1
    [10.0, 10.0, 12.0, 12.0],   # a2  (lejísimos)
])

boxes_b = np.array([
    [0.0, 0.0, 2.0, 2.0],       # b0  (idéntica a a0)
    [1.0, 0.0, 3.0, 2.0],       # b1  (corrida en x)
])

box_iou(boxes_a, boxes_b)