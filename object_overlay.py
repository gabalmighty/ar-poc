"""Draw in display pixels. Model and filter geometry stay in source pixels."""

from time import perf_counter

import cv2 as cv

from object_controls import PAGE
from object_filters import COCO, PRESETS, flip_edges

INK = (36, 25, 14)
WHITE = (249, 248, 241)
MINT = (173, 239, 91)
GOLD = (82, 219, 255)
COLORS = {
    name: color
    for group, color in zip(
        list(PRESETS.values())[1:],
        (
            MINT,
            (255, 225, 77),
            (84, 160, 255),
            (255, 167, 95),
            GOLD,
            (247, 156, 215),
            (193, 207, 54),
        ),
        strict=True,
    )
    for name in group
}
FONT = cv.FONT_HERSHEY_SIMPLEX
HELP = [
    "1 All   2 Humans   3 Belongings   4 Indoor",
    "5 Tech   6 Food   7 Animals   8 Vehicles",
    "9 Choose classes   /   0 Reset filters",
    "S M L A   Small / Medium / Large / All",
    "+ - Limit    U Unlimited    P Sort",
    "[ ] Confidence  - / + 5 points",
    "B Boxes   C Scores   N Names   Z Size",
    "K Counts   D Diagnostics   V Mirror",
    "Drag: set zone   R Toggle   Right: clear",
    "W Save   X Defaults   F Fullscreen",
    "H Help   Esc Close / exit   Q Quit",
]


def fit(width, height, window):
    ww, wh = window
    scale = min(ww / width, wh / height)
    w, h = max(1, round(width * scale)), max(1, round(height * scale))
    return (ww - w) // 2, (wh - h) // 2, w, h


def intersects(a, b):
    return a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]


class Overlay:
    def __init__(self, raw, window, controls):
        self.c = controls
        self.s = controls.s
        self.window_size = window
        self.rh, self.rw = raw.shape[:2]
        controls.viewport = fit(self.rw, self.rh, window)
        self.dx, self.dy, self.w, self.h = controls.viewport
        self.image = (
            cv.resize(raw, (self.w, self.h))
            if (self.w, self.h) != (self.rw, self.rh)
            else raw
        )
        if self.s.mirror:
            cv.flip(self.image, 1, dst=self.image)
        self.line = max(17, round(min(self.h, self.w) / 34))
        self.pad = max(4, self.line // 3)
        self.scale = self.line / 43
        self.thick = max(1, round(self.line / 19))
        self.occupied = []

    def width(self, text):
        return cv.getTextSize(text, FONT, self.scale, self.thick)[0][0]

    def text(self, text, x, y, color=WHITE, available=None):
        scale = self.scale
        if available:
            scale *= min(1, available / max(1, self.width(text)))
        cv.putText(
            self.image,
            text,
            (x, y + round(0.72 * self.line)),
            FONT,
            scale,
            color,
            self.thick,
            cv.LINE_AA,
        )

    def panel(self, lines, x, y, width):
        p = self.pad
        bottom = y + len(lines) * self.line + p * 2
        patch = self.image[y:bottom, x : x + width]
        if not patch.size:
            return bottom
        cv.addWeighted(patch, 0.2, (INK[0], INK[1], INK[2], 0), 0.8, 0, dst=patch)
        cv.rectangle(self.image, (x, y), (x + 2, bottom - 1), MINT, -1)
        for i, line in enumerate(lines):
            y_text = y + p + i * self.line
            color = MINT if i == 0 else WHITE
            name, separator, value = line.partition("\t")
            if separator:
                value_w = self.width(value)
                self.text(value, x + width - p - value_w, y_text, color)
            self.text(
                name,
                x + p + 2,
                y_text,
                color,
                width - 2 * p - 2 - (value_w + p if separator else 0),
            )

    def region(self):
        roi = self.s.roi
        if roi and self.s.mirror:
            roi = flip_edges(roi, 1)
        if self.c.drag or roi:
            x, y, r, b = self.c.drag or roi
            a = round(x * (self.w - 1)), round(y * (self.h - 1))
            z = round(r * (self.w - 1)), round(b * (self.h - 1))
            cv.rectangle(self.image, a, z, INK, self.thick + 2)
            cv.rectangle(self.image, a, z, GOLD, self.thick)

    def objects(self, result):
        s, p, line = self.s, self.pad, self.line
        labels = []
        for d, area, size in result.shown:
            color = COLORS.get(d.name, WHITE)
            x, y, r, b = flip_edges(d.box, self.rw) if s.mirror else d.box
            x, r = round(x * self.w / self.rw), round(r * self.w / self.rw)
            y, b = round(y * self.h / self.rh), round(b * self.h / self.rh)
            if s.show_boxes:
                end = min(r, self.w - 1), min(b, self.h - 1)
                cv.rectangle(self.image, (x, y), end, INK, self.thick + 2, cv.LINE_AA)
                cv.rectangle(self.image, (x, y), end, color, self.thick, cv.LINE_AA)
            parts = []
            if s.show_labels:
                parts.append(d.name.upper())
            if s.show_confidence:
                parts.append(f"{d.score:.0%}")
            if s.show_size:
                parts.append(("| " if parts else "") + f"{size.upper()} | {area:.1%}")
            if parts:
                labels.append((" ".join(parts), color, x, y, r, b))
        for text, color, x, y, r, b in labels:
            width = min(self.w, self.width(text) + 2 * p)
            # Prefer outside the box. Move to its lower edge before covering a head.
            candidates = [
                (x, y - line - 2),
                (x, b + 2),
                (r - width, y - line - 2),
                (r - width, b + 2),
                (x, b - line),
                (r - width, b - line),
                (x, min(b, self.h - 2 * line - 6 * p) - line),
                (r - width, min(b, self.h - 2 * line - 6 * p) - line),
            ]
            for a, t in candidates:
                a = min(max(0, a), self.w - width)
                rect = (a, t, a + width, t + line)
                if 0 <= t <= self.h - line and not any(
                    intersects(rect, z) for z in self.occupied
                ):
                    cv.rectangle(
                        self.image, (a, t), (a + width - 1, t + line - 1), color, -1
                    )
                    self.text(text, a + p, t, INK, width - 2 * p)
                    self.occupied.append(rect)
                    break

    def render(self, result, diagnostics):
        p, line, w, h = self.pad, self.line, self.w, self.h
        s = self.s
        self.region()
        footer = h - line - 2 * p
        privacy = "Local AI  /  App: no recording  /  Walang rekording sa app"
        panels = [([privacy], 0, footer, w)]
        if self.c.panel:
            if self.c.panel == "help":
                lines = ["OBJECT STUDIO    /    CONTROLS", *HELP]
            else:
                i = self.c.page * PAGE
                lines = [
                    f"CUSTOM   /   Page {self.c.page + 1} of 10   /   {len(self.c.chosen)} selected"
                ]
                for key, name in enumerate(COCO[i : i + PAGE], 1):
                    mark = "[+]" if name in self.c.chosen else "[ ]"
                    lines.append(f"{key}    {mark}    {name.title()}")
                lines += [
                    "[ ] Pages    0 Clear    1-8 Toggle",
                    "Enter Apply     Esc Cancel",
                ]
            width = min(w - 2 * p, line * 19)
            panels.append(
                (
                    lines,
                    (w - width) // 2,
                    max(p, (footer - len(lines) * line) // 2 - p),
                    width,
                )
            )
        else:
            count_w = min(line * 10, w - 2 * p)
            debug_w = min(line * 16, w - 2 * p)
            y = p
            if s.show_diagnostics:
                panels.append((diagnostics, p, p, debug_w))
                if w < count_w + debug_w + 3 * p:
                    y += len(diagnostics) * line + 3 * p
            if s.show_counts:
                lines = [f"LIVE OBJECTS\t{result.counts.total()}"]
                lines.extend(
                    f"{name.title()}\t{count}"
                    for name, count in result.counts.most_common(6)
                )
                if len(result.counts) > 6:
                    lines.append(f"+ {len(result.counts) - 6} other classes")
                lines += [
                    f"Detected: {result.detected}   Matching: {result.counts.total()}",
                    f"Displayed\t{len(result.shown)} / {s.max_objects or 'no limit'}",
                ]
                panels.append((lines, w - count_w - p, y, count_w))
        if perf_counter() < self.c.until:
            width = min(self.width(self.c.message) + 3 * p, w - 2 * p)
            panels.append(
                ([self.c.message], (w - width) // 2, footer - line - 3 * p, width)
            )
        self.occupied.extend(
            (x, y, x + width, y + len(lines) * line + 2 * p)
            for lines, x, y, width in panels
        )
        self.objects(result)
        # Draw the privacy notice last even in a very small window.
        for lines, x, y, width in panels[1:] + panels[:1]:
            self.panel(lines, x, y, width)
        if self.dx or self.dy or self.c.viewport[2:] != self.window_size:
            return cv.copyMakeBorder(
                self.image,
                self.dy,
                self.window_size[1] - h - self.dy,
                self.dx,
                self.window_size[0] - w - self.dx,
                cv.BORDER_CONSTANT,
            )
        return self.image
