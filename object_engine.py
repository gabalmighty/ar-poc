"""YOLOX 0.1.1rc0 (Megvii): BGR 0..255, top-left letterbox, raw grid offsets."""

from time import perf_counter

import cv2 as cv
import numpy as np

from object_filters import COCO, Detection

SIDE = 416
BACKEND = "OpenCV DNN / CPU"
LEVELS = (8, 16, 32)
GRID = np.concatenate(
    [
        np.indices((SIDE // step,) * 2, dtype=np.float32)[::-1].reshape(2, -1).T
        for step in LEVELS
    ]
)
STRIDE = np.concatenate(
    [np.full(((SIDE // step) ** 2, 1), step, np.float32) for step in LEVELS]
)
SHAPE = (1, len(GRID), 5 + len(COCO))


def letterbox(frame, buffer):
    height, width = frame.shape[:2]
    ratio = SIDE / max(height, width)
    w, h = max(1, int(width * ratio)), max(1, int(height * ratio))
    buffer.fill(114)
    cv.resize(frame, (w, h), dst=buffer[:h, :w], interpolation=cv.INTER_LINEAR)
    return ratio


def decode(output, width, height, ratio, confidence, nms):
    if output.shape != SHAPE or output.dtype != np.float32:
        raise ValueError("Expected YOLOX float32 output [1,3549,85].")
    rows = output[0]
    # Class scores are already sigmoid outputs. Objectness alone is an upper
    # bound, so anchors below it can be discarded before expanding 80 classes.
    ids = np.flatnonzero((rows[:, 4] >= confidence) & (rows[:, 4] <= 1))
    if not len(ids):
        return []
    rows = rows[ids]
    with np.errstate(over="ignore", invalid="ignore", under="ignore"):
        centers = (rows[:, :2] + GRID[ids]) * STRIDE[ids]
        sizes = np.exp(rows[:, 2:4]) * STRIDE[ids]
        boxes = np.column_stack((centers - sizes / 2, sizes)) / ratio
        scores = rows[:, 4:5] * rows[:, 5:]
    valid = (
        np.isfinite(boxes).all(axis=1)
        & (sizes > 0).all(axis=1)
        & (np.abs(boxes) <= 100 * max(width, height)).all(axis=1)
    )
    anchors, labels = np.nonzero(
        valid[:, None] & (scores >= confidence) & (rows[:, 5:] <= 1)
    )
    if len(labels) > 8192:
        raise ValueError("Implausible YOLOX candidate count; check the model.")
    result = []
    for label in np.unique(labels):
        group = anchors[labels == label]
        rects = boxes[group].tolist()
        probs = scores[group, label].tolist()
        # Each class has independent NMS on floating-point, unclipped xywh.
        for i in cv.dnn.NMSBoxes(rects, probs, 0.0, nms):
            x, y, w, h = rects[i]
            r, b = min(width, x + w), min(height, y + h)
            x, y = max(0, x), max(0, y)
            if x < r and y < b:
                result.append(Detection(COCO[label], probs[i], (x, y, r, b)))
    return result


class Engine:
    def __init__(self, data):
        self.net = cv.dnn.readNetFromONNX(np.frombuffer(data, np.uint8))
        self.net.setPreferableBackend(cv.dnn.DNN_BACKEND_OPENCV)
        self.net.setPreferableTarget(cv.dnn.DNN_TARGET_CPU)
        self.buffer = np.empty((SIDE, SIDE, 3), np.uint8)
        self.blob = np.empty((1, 3, SIDE, SIDE), np.float32)
        self.detect(np.zeros((SIDE, SIDE, 3), np.uint8), 1, 0.45)

    def detect(self, frame, confidence, nms):
        ratio = letterbox(frame, self.buffer)
        self.blob[0] = self.buffer.transpose(2, 0, 1)
        start = perf_counter()
        self.net.setInput(self.blob)
        output = self.net.forward()
        inference_ms = (perf_counter() - start) * 1000
        height, width = frame.shape[:2]
        return decode(output, width, height, ratio, confidence, nms), inference_ms
