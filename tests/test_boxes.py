from numpy import dtype
import numpy as np
import pytest
import torch
import time
from torchvision.ops import box_iou as torch_box_iou
from torchvision.ops import nms as nms_torch

from ml_from_scratch.boxes import iou, box_iou, box_iou_loops
from ml_from_scratch.nms import nms

def test_iou_solape_parcial():
    """ Dos cajas 2x2 corridas en ßdiagonal: inter=1, union=7, IoU=1/7."""
    a = [0.0, 0.0, 2.0, 2.0]
    b = [1.0, 1.0, 3.0, 3.0]
    assert iou(a, b) == pytest.approx(1/7)

def test_iou_edge_cases():
    """Check for equal boxes, no touching boxes and just edge touching boxes"""
    a = np.array([0.0, 0.0, 2.0, 2.0])
    equal = np.array([0.0, 0.0, 2.0, 2.0])
    no_touch = np.array([3.0, 3.0, 5.0, 5.0])
    edge_touching = np.array([2.0, 0.0, 4.0, 2.0])
    boxes_a = np.array([a]) # (N, 4)
    boxes_b = np.array([equal, no_touch, edge_touching]) # (M, 4)
    expected = np.array([[1.0, 0.0, 0.0]])
    assert box_iou(boxes_a, boxes_b) == pytest.approx(expected) # (N,M)

def create_random_boxes(N, seed):
    rng = np.random.default_rng(seed=seed)
    rand_boxes = rng.integers(1,256, size=(N,2)) # (N,4)
    sum = rng.integers(1,256, size =(N,2))
    x2 = np.minimum(rand_boxes[:,0] + sum[:,0], 256)
    y2 = np.minimum(rand_boxes[:,1] + sum[:,1], 256)
    boxes = np.column_stack((rand_boxes, x2, y2)).astype(np.float64)
    return boxes


def test_box_iou_vs_torchvision():
    """ Compare a N,M example with torchvision """
    boxes_a = create_random_boxes(5, 1)
    boxes_b = create_random_boxes(3, 2)
    iou_torch = torch_box_iou(torch.from_numpy(boxes_a), torch.from_numpy(boxes_b))
    iou_own =  box_iou(boxes_a, boxes_b)
    np.testing.assert_allclose(iou_own, iou_torch.numpy(), atol=1e-12)


#------------------ NMS -----------------------

def test_nms_caso_papel():
    """ Check correct logic for nms """
    boxes = np.array([[0.0, 0.0, 10.0, 10.0],
             [1.0, 1.0, 11.0, 11.0],
             [50.0, 50.0, 60.0, 60.0]])
    scores = np.array([0.7, 0.9, 0.8])
    threshold = 0.5
    np.testing.assert_array_equal(nms(boxes, scores, threshold), [1,2])

