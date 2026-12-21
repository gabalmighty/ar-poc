"""Private operator overlay. Mirroring affects display only."""

from collections import deque

import cv2 as cv
import numpy as np

from staff_store import MANILA, utc

WIN = "Staff-only lab | No attendance"
CYAN = (244, 222, 75)
GOLD = (60, 200, 255)
WHITE = (244, 246, 246)
INK = (36, 26, 18)


class Meter:
    def __init__(self, seconds):
        self.seconds = seconds
        self.samples = []
        self.recent = deque(maxlen=60)

    def add(self, end, seq, comparisons, shown, ms):
        row = (end, seq, int(comparisons), int(shown), ms)
        self.recent.append(row)
        if self.seconds:
            self.samples.append(row)
            return end - self.samples[0][0] >= self.seconds

    @staticmethod
    def report(rows):
        duration = rows[-1][0] - rows[0][0]
        decoded = rows[-1][1] - rows[0][1]
        n = len(rows) - 1
        data = np.asarray(list(rows)[1:])
        shown = int(sum(data[:, 3]))
        stats = {
            "seconds": duration,
            "decoded_fps": decoded / duration,
            "person_detection_fps": n / duration,
            "face_matching_fps": sum(data[:, 2]) / duration,
            "displayed_fps": shown / duration,
            "dropped_frames": decoded - n,
            "processed_not_displayed": n - shown,
            "processing_median_ms": np.median(data[:, 4]),
            "processing_p95_ms": np.percentile(data[:, 4], 95),
        }
        return {
            key: round(float(value), 3)
            if key.endswith(("fps", "ms", "seconds"))
            else value
            for key, value in stats.items()
        }


def label(image, text, x, y, color=WHITE, scale=0.57):
    width = cv.getTextSize(text, cv.FONT_HERSHEY_SIMPLEX, scale, 1)[0][0]
    x = min(max(3, x), image.shape[1] - width - 6)
    y = max(18, min(y, image.shape[0] - 6))
    cv.rectangle(image, (x - 3, y - 17), (x + width + 4, y + 5), INK, -1)
    cv.putText(
        image, text, (x, y), cv.FONT_HERSHEY_SIMPLEX, scale, color, 1, cv.LINE_AA
    )


def arrow(cfg, mirrored, w, h):
    sign = -1 if cfg.reverse else 1
    if cfg.vertical:
        x = round((1 - cfg.line if mirrored else cfg.line) * w)
        return (
            (x, 0),
            (x, h),
            (x, h // 2),
            (x + (-1 if mirrored else 1) * sign * 42, h // 2),
        )
    y = round(cfg.line * h)
    return (0, y), (w, y), (w // 2, y), (w // 2, y + sign * 42)


class Display:
    def __init__(self, cfg):
        self.cfg = cfg
        self.boxes = self.counts = True
        self.codes = self.scores = cfg.staff_demo and not cfg.privacy
        self.mirror = cfg.mirror
        self.diagnostics = self.help = self.confirm = self.edit = self.full = False
        self.pending = 0

    def key(self, key, lane):
        key = key.lower()
        if key == "q":
            return False
        if self.confirm:
            self.confirm = False
            if key == "y":
                lane.reset()
            return True
        toggle = {
            "f": "full",
            "b": "boxes",
            "k": "counts",
            "d": "diagnostics",
            "h": "help",
            "v": "mirror",
            "r": "confirm",
            "l": "edit",
        }
        if self.cfg.staff_demo:
            toggle.update(n="codes", c="scores")
        if key in toggle:
            attr = toggle[key]
            setattr(self, attr, not getattr(self, attr))
        elif key == "i":
            self.cfg.reverse = not self.cfg.reverse
            lane.disconnect()
        elif self.edit and key in ("[", "]", "t"):
            if key == "t":
                self.cfg.vertical = not self.cfg.vertical
            else:
                self.cfg.line = round(
                    max(0.1, min(0.9, self.cfg.line + (0.02 if key == "]" else -0.02))),
                    2,
                )
            lane.disconnect()
        return True

    def render(self, raw, lane, bodies, faces, matches, scores, accepted, meter):
        cfg = self.cfg
        height, width = raw.shape[:2]
        scale = min(1152 / width, 720 / height)
        w, h = max(1, round(width * scale)), max(1, round(height * scale))
        image = cv.resize(raw, (w, h))
        if self.mirror:
            image = cv.flip(image, 1)

        def box(rect, color):
            l, t, r, b = rect
            if self.mirror:
                l, r = 1 - r, 1 - l
            start = round(l * w), round(t * h)
            cv.rectangle(image, start, (round(r * w), round(b * h)), color, 2)
            return start

        if cfg.staff_demo:
            box(cfg.roi, GOLD)
        p, q, a, b = arrow(cfg, self.mirror, w, h)
        cv.line(image, p, q, GOLD, 2)
        cv.arrowedLine(image, a, b, GOLD, 3, tipLength=0.3)
        label(image, "IN", b[0] + 4, b[1], GOLD)
        if self.boxes:
            for body in bodies:
                box(body, CYAN)
            for j, face in enumerate(faces):
                name = accepted.get(j)
                color = (90, 250, 151) if name else WHITE
                x, y = box(face, color)
                text = (name if self.codes else "MATCHED") if name else matches[j].state
                if (
                    not name
                    and matches[j].identity
                    and sum(m.identity == matches[j].identity for m in matches) > 1
                ):
                    text = "UNCERTAIN"
                if self.scores:
                    if name:
                        text += f" | SIM {matches[j].similarity:.2f}"
                    text += f" | FACE {scores[j]:.0%}"
                label(image, text, x, y - 4, color, 0.48)

        screen = np.full((h + 126, 1152, 3), INK, np.uint8)
        screen[76 : 76 + h, (1152 - w) // 2 : (1152 - w) // 2 + w] = image
        mode = (
            "STAFF TEST / DEMO_ONLY / UNCALIBRATED / NO ATTENDANCE"
            if cfg.staff_demo
            else "COUNTS ONLY | Face detection, identity and review DISABLED"
        )
        label(screen, mode, 14, 25, GOLD, 0.65)
        label(
            screen,
            utc().astimezone(MANILA).strftime("%Y-%m-%d %H:%M:%S Manila"),
            847,
            25,
        )
        if self.counts:
            text = f"People {len(bodies)}     IN {lane.counts['IN']}    OUT {lane.counts['OUT']}"
            if cfg.staff_demo:
                text += (
                    f"     Faces {len(faces)}    Matched {len(accepted)}    Unresolved {len(bodies) - len(accepted)}"
                    f"    Distinct crossed {len(lane.distinct)}    Pending {self.pending}"
                )
            else:
                text += (
                    "     Faces / matched / unresolved / distinct staff / pending: OFF"
                )
            label(screen, text, 14, 58, CYAN)
        bottom = "H help    Q exit    |    Controlled staff lane only    |    No video recording by this app"
        if self.edit:
            bottom = f"Line {cfg.line:.0%}    [ / ] move in sensor coordinates    T rotate    I reverse    L done"
        if self.confirm:
            bottom = "Reset session counters? Y confirms, other key cancels. Saved events stay."
        label(screen, bottom, 14, h + 108, GOLD if self.confirm else WHITE)
        if self.diagnostics and len(meter.recent) > 1:
            s = Meter.report(meter.recent)
            label(
                screen,
                f"FPS decoded {s['decoded_fps']:.1f}   person {s['person_detection_fps']:.1f}   "
                f"match {s['face_matching_fps']:.1f}   display {s['displayed_fps']:.1f}   "
                f"drops {s['dropped_frames']}   p95 {s['processing_p95_ms']:.1f} ms",
                14,
                100,
            )
        if self.help:
            for i, text in enumerate(
                (
                    "H help   F fullscreen   B boxes   K counts   D diagnostics",
                    "N names   C scores (staff only)   V mirror   Q quit",
                    "L edit line   [ / ] move   T rotate   I reverse direction",
                    "R reset then Y confirm   |   SIM cosine, FACE detector",
                )
            ):
                label(screen, text, 210, 134 + i * 28, CYAN, 0.67)
        return screen
