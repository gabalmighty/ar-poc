"""Original procedural 2-D props. No frame cache or face identity."""

from pathlib import Path

import cv2 as cv
import numpy as np


# Local coordinates use the midpoint between eyes as (0,0), eye distance as 1.
def face_prop(frame, eyes, width, kind, custom=None):
    a, b = sorted(eyes, key=lambda pt: pt[0])
    u = np.array(b, float) - a
    d = np.linalg.norm(u)
    if d < 5 or d < 0.21 * width or abs(u[1]) > 1.3 * u[0]:
        return False
    u *= np.clip(d, 0.39 * width, 0.55 * width) / d
    v = np.array([-u[1], u[0]])
    center = (np.asarray(a) + b) / 2

    def pt(x, y):
        return tuple(np.rint(center + x * u + y * v).astype(int))

    def poly(color, pts):
        cv.fillPoly(
            frame, [np.array([pt(x, y) for x, y in pts], np.int32)], color, cv.LINE_AA
        )

    def dot(color, x, y, r):
        cv.circle(
            frame, pt(x, y), max(1, round(r * np.linalg.norm(u))), color, -1, cv.LINE_AA
        )

    if custom is not None:
        x, y, w, h = (
            (-1.45, -2.35, 2.90, 1.95)
            if kind == "winter"
            else (-1.14, -0.34, 2.28, 0.75)
        )
        stamp(frame, custom, [pt(x, y), pt(x + w, y), pt(x, y + h)])
        return True
    if kind == "winter":
        poly(
            (42, 32, 152),
            [
                (-1.15, -0.62),
                (-0.84, -1.6),
                (-0.26, -2.02),
                (0.35, -2.18),
                (0.83, -2.02),
                (1.39, -1.25),
                (0.73, -1.47),
                (1.08, -0.62),
            ],
        )
        poly(
            (53, 49, 231),
            [
                (-1.12, -0.65),
                (-0.82, -1.56),
                (-0.26, -1.99),
                (0.35, -2.15),
                (0.82, -1.98),
                (1.32, -1.32),
                (0.64, -1.63),
                (0.25, -1.54),
                (0.63, -0.75),
            ],
        )
        poly(
            (96, 101, 255),
            [(-0.78, -1.31), (-0.59, -1.62), (-0.1, -1.92), (-0.46, -1.54)],
        )
        for x in np.linspace(-1, 1, 10):
            dot((212, 208, 212), x, -0.66 + 0.09 * x * x, 0.265)
            dot((246, 251, 255), x, -0.72 + 0.09 * x * x, 0.245)
        dot((219, 215, 217), 1.29, -1.2, 0.30)
        dot((248, 252, 255), 1.26, -1.27, 0.275)
    else:
        gold = (46, 201, 255)
        poly(gold, [(-0.20, -0.15), (0.20, -0.15), (0.20, 0.00), (-0.20, 0.00)])
        for s in (-1, 1):
            poly(
                gold,
                [
                    (s * x, y)
                    for x, y in [
                        (0.04, -0.21),
                        (0.52, -0.32),
                        (1.1, -0.28),
                        (1.07, -0.08),
                        (0.95, 0.23),
                        (0.81, 0.35),
                        (0.42, 0.37),
                        (0.22, 0.27),
                    ]
                ],
            )
            poly(
                (58, 32, 22),
                [
                    (s * x, y)
                    for x, y in [
                        (0.16, -0.14),
                        (0.56, -0.24),
                        (0.99, -0.21),
                        (0.89, 0.16),
                        (0.76, 0.27),
                        (0.45, 0.29),
                        (0.30, 0.20),
                    ]
                ],
            )
            for x in (0.46, 0.66):
                x *= s
                poly(
                    (206, 160, 69),
                    [(x, -0.13), (x + 0.09, -0.13), (x - 0.08, 0.13), (x - 0.17, 0.13)],
                )
    return True


def stamp(frame, img, dst):
    # Clip the warp to the visible ROI. Input is a trusted local BGRA PNG.
    h, w = img.shape[:2]
    p, q, r = np.float32(dst)
    x, y, bw, bh = cv.boundingRect(np.float32([p, q, r, q + r - p]))
    x2, y2 = min(frame.shape[1], x + bw), min(frame.shape[0], y + bh)
    x, y = max(x, 0), max(y, 0)
    if x >= x2 or y >= y2:
        return
    mat = cv.getAffineTransform(
        np.float32([[0, 0], [w - 1, 0], [0, h - 1]]),
        np.float32(dst) - np.float32([x, y]),
    )
    layer = cv.warpAffine(img, mat, (x2 - x, y2 - y))
    alpha = layer[:, :, 3:4].astype(np.float32) / 255
    roi = frame[y:y2, x:x2]
    roi[:] = roi * (1 - alpha) + layer[:, :, :3] * alpha


def load_art(root):
    art = {}
    for name in ("winter", "summer"):
        path = Path(root) / (name + ".png")
        if path.exists():
            img = cv.imread(str(path), cv.IMREAD_UNCHANGED)
            if (
                img is None
                or img.ndim != 3
                or img.shape[2] != 4
                or img.dtype != np.uint8
                or min(img.shape[:2]) < 2
            ):
                raise ValueError("Use an 8-bit RGBA PNG for " + name)
            art[name] = img
    return art


def coat(frame, landmarks):
    pts = [landmarks[i] for i in (11, 12, 23, 24)]
    if any(min(p.visibility, p.presence) < 0.55 for p in pts):
        return False
    ls, rs, lh, rh = [
        np.array([p.x * frame.shape[1], p.y * frame.shape[0]]) for p in pts
    ]
    s, h = (ls + rs) / 2, (lh + rh) / 2
    d = np.linalg.norm(ls - rs)
    if d < 18 or h[1] - s[1] < 0.45 * d or np.dot(ls - rs, lh - rh) <= 0:
        return False

    def xy(x, y):
        return tuple(
            np.rint(
                s * (1 - y) + h * y + x * ((ls - rs) * (1 - y) + 1.28 * (lh - rh) * y)
            ).astype(int)
        )

    def poly(col, coords):
        cv.fillPoly(frame, [np.int32([xy(*p) for p in coords])], col, cv.LINE_AA)

    white = (240, 246, 255)
    poly(
        (48, 40, 194),
        [
            (-0.56, 0.02),
            (-0.22, -0.03),
            (0, 0.12),
            (0.22, -0.03),
            (0.56, 0.02),
            (0.48, 0.43),
            (0.57, 1),
            (-0.57, 1),
            (-0.48, 0.43),
        ],
    )
    poly(white, [(-0.55, 0.91), (0.55, 0.91), (0.58, 1.04), (-0.58, 1.04)])
    poly(white, [(-0.055, 0.09), (0.055, 0.09), (0.055, 1), (-0.055, 1)])
    poly(
        white,
        [
            (-0.43, 0.01),
            (-0.24, -0.04),
            (0, 0.1),
            (0.24, -0.04),
            (0.43, 0.01),
            (0, 0.25),
        ],
    )
    poly((29, 24, 37), [(-0.52, 0.64), (0.52, 0.64), (0.53, 0.78), (-0.53, 0.78)])
    poly((55, 200, 255), [(-0.13, 0.61), (0.13, 0.61), (0.13, 0.81), (-0.13, 0.81)])
    poly((29, 24, 37), [(-0.075, 0.66), (0.075, 0.66), (0.075, 0.76), (-0.075, 0.76)])
    for y in (0.29, 0.44, 0.55):
        cv.circle(frame, xy(0, y), max(2, int(0.03 * d)), (45, 49, 66), -1, cv.LINE_AA)
    return True
