"""Non-blocking keyboard and normalized mouse interaction."""

from time import perf_counter

import cv2 as cv

from object_filters import (
    ALL,
    COCO,
    MAX_DRAW,
    PRESETS,
    SORTS,
    Settings,
    flip_edges,
    save,
)

TOGGLES = {
    "b": ("show_boxes", "Boxes"),
    "c": ("show_confidence", "Scores"),
    "n": ("show_labels", "Names"),
    "z": ("show_size", "Size labels"),
    "k": ("show_counts", "Counts"),
    "d": ("show_diagnostics", "Diagnostics"),
    "v": ("mirror", "Mirror"),
}
PAGE = 8


class Controls:
    def __init__(self, settings, fullscreen=False):
        self.s = settings
        self.fullscreen = fullscreen
        self.previous_limit = settings.max_objects or 20
        self.previous_roi = settings.roi
        self.panel = None
        self.drag = None
        self.viewport = None
        self.page = 0
        self.chosen = set()
        self.notify("H  Help    /    Drag to set zone")

    def notify(self, text):
        self.message = text
        self.until = perf_counter() + 2.3

    def custom(self, key):
        if key in ("[", "]"):
            self.page = (self.page + (1 if key == "]" else -1)) % (len(COCO) // PAGE)
        elif key == "0":
            self.chosen.clear()
        elif key in "12345678":
            self.chosen.symmetric_difference_update(
                [COCO[self.page * PAGE + int(key) - 1]]
            )
        elif key in ("\r", "\n") and self.chosen:
            self.s.classes = tuple(n for n in COCO if n in self.chosen)
            self.panel = None
            self.notify(self.s.category)
        else:
            self.notify("Pick classes, then Enter")

    def key(self, key):
        """False requests exit; the caller owns the actual HighGUI window."""
        key = key.lower()
        s = self.s
        if key == "q":
            return False
        if key == "\x1b":
            if self.panel or self.drag:
                self.panel = self.drag = None
                self.notify("Closed")
                return True
            return False
        if self.panel == "custom":
            self.custom(key)
            return True
        if key == "h":
            self.panel = None if self.panel else "help"
            self.drag = None
            self.notify("Help" if self.panel else "Help closed")
        elif key == "9":
            self.panel, self.page, self.drag = "custom", 0, None
            self.chosen = set() if s.classes == ALL else set(s.classes)
            self.notify("Select one or more classes")
        elif key in "12345678":
            s.classes = list(PRESETS.values())[int(key) - 1]
            self.notify(s.category)
        elif key in "smla":
            s.size = ({"s": "small", "m": "medium", "l": "large", "a": "all"}[key],)
            self.notify("Size: " + s.size[0])
        elif key in "+=-u":
            if key == "u":
                s.max_objects = 0 if s.max_objects else self.previous_limit
            else:
                limit = s.max_objects or self.previous_limit
                s.max_objects = max(1, min(MAX_DRAW, limit + (-1 if key == "-" else 1)))
            self.previous_limit = s.max_objects or self.previous_limit
            self.notify(f"Display limit: {s.max_objects or 'unlimited'}")
        elif key in "[]":
            s.confidence = min(
                1, max(0.01, round(s.confidence + (0.05 if key == "]" else -0.05), 6))
            )
            self.notify(f"Confidence: {s.confidence:.0%}")
        elif key in TOGGLES:
            attr, title = TOGGLES[key]
            setattr(s, attr, not getattr(s, attr))
            self.drag = None
            self.notify(title + (" on" if getattr(s, attr) else " off"))
        elif key == "r":
            self.drag = self.panel = None
            if s.roi:
                self.previous_roi, s.roi = s.roi, None
                self.notify("Zone off   /   R restore")
            else:
                s.roi = self.previous_roi
                self.notify("Zone on" if s.roi else "Drag a rectangle to set zone")
        elif key == "p":
            s.sort = SORTS[(SORTS.index(s.sort) + 1) % len(SORTS)]
            self.notify("Priority: " + s.sort)
        elif key == "f":
            self.fullscreen = not self.fullscreen
            self.notify("Fullscreen" if self.fullscreen else "Windowed")
        elif key == "w":
            try:
                save(s)
                self.notify("Preferences saved")
            except OSError:
                self.notify("Save failed: check folder access")
        elif key in "0x":
            self.panel = self.drag = self.previous_roi = None
            self.previous_limit = 20
            defaults = Settings()
            if key == "x":
                self.s = defaults
                self.notify("Defaults restored   /   W to save")
            else:
                for attr in (
                    "classes",
                    "size",
                    "confidence",
                    "nms",
                    "max_objects",
                    "small_threshold",
                    "large_threshold",
                    "sort",
                    "roi",
                ):
                    setattr(s, attr, getattr(defaults, attr))
                self.notify("Filters reset")
        return True

    def mouse(self, event, x, y, flags, param):
        if not self.viewport or self.panel:
            return
        left, top, w, h = self.viewport
        x, y = (x - left) / w, (y - top) / h
        if event == cv.EVENT_RBUTTONDOWN:
            self.drag = self.s.roi = self.previous_roi = None
            self.notify("Zone cleared")
        elif event == cv.EVENT_LBUTTONDOWN and 0 <= x <= 1 and 0 <= y <= 1:
            self.drag = (x, y, x, y)
        elif self.drag and event in (cv.EVENT_MOUSEMOVE, cv.EVENT_LBUTTONUP):
            x0, y0 = self.drag[:2]
            x, y = max(0, min(1, x)), max(0, min(1, y))
            self.drag = (x0, y0, x, y)
            if event == cv.EVENT_LBUTTONUP:
                self.drag = None
                if abs(x - x0) * w >= 5 and abs(y - y0) * h >= 5:
                    roi = min(x, x0), min(y, y0), max(x, x0), max(y, y0)
                    self.s.roi = self.previous_roi = (
                        flip_edges(roi, 1) if self.s.mirror else roi
                    )
                    self.notify("Zone set   /   R toggle")
