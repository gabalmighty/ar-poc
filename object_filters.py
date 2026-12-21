"""COCO indices, validated preferences and per-frame selection. No capture or DNN."""

import json
from collections import Counter
from dataclasses import asdict, dataclass, replace
from pathlib import Path

from object_models import MODELS

COCO = tuple(
    (  # noqa: SIM905 - keep related classes together in model order
        "person,bicycle,car,motorcycle,airplane,bus,train,truck,boat,traffic light,"
        "fire hydrant,stop sign,parking meter,bench,bird,cat,dog,horse,sheep,cow,"
        "elephant,bear,zebra,giraffe,backpack,umbrella,handbag,tie,suitcase,frisbee,"
        "skis,snowboard,sports ball,kite,baseball bat,baseball glove,skateboard,surfboard,"
        "tennis racket,bottle,wine glass,cup,fork,knife,spoon,bowl,banana,apple,sandwich,"
        "orange,broccoli,carrot,hot dog,pizza,donut,cake,chair,couch,potted plant,bed,"
        "dining table,toilet,tv,laptop,mouse,remote,keyboard,cell phone,microwave,oven,"
        "toaster,sink,refrigerator,book,clock,vase,scissors,teddy bear,hair drier,toothbrush"
    ).split(",")
)
ALL = ("all",)
PRESETS = {
    "All objects": ALL,
    "Humans": ("person",),
    "Belongings": COCO[24:29],
    "Furniture & indoor": ("bench",) + COCO[56:62] + COCO[68:],
    "Electronics": COCO[62:68],
    "Food & beverages": COCO[39:56],
    "Animals": COCO[14:24],
    "Vehicles": COCO[1:9],
}
ALIASES = {
    "human": "person",
    "people": "person",
    "cellphone": "cell phone",
    "mobile": "cell phone",
    "television": "tv",
}
SIZES = ("small", "medium", "large")
SORTS = ("confidence", "largest", "smallest")
MAX_DRAW = 200
PREFS = Path(__file__).resolve().with_name("object_settings.json")


@dataclass
class Settings:
    model: str = "nano"
    confidence: float = 0.40
    nms: float = 0.45
    max_objects: int = 20
    classes: tuple = ALL
    size: tuple = ALL
    small_threshold: float = 0.02
    large_threshold: float = 0.15
    sort: str = "confidence"
    show_boxes: bool = True
    show_labels: bool = True
    show_confidence: bool = True
    show_size: bool = False
    show_counts: bool = True
    show_diagnostics: bool = False
    mirror: bool = False
    roi: tuple | None = None

    @property
    def category(self):
        for name, classes in PRESETS.items():
            if self.classes == classes:
                return name
        return f"Custom ({len(self.classes)})"

    def size_of(self, area):
        if area < self.small_threshold:
            return "small"
        return "medium" if area < self.large_threshold else "large"


def selection(values, choices, aliases=None):
    if not isinstance(values, (tuple, list)) or not all(
        isinstance(s, str) for s in values
    ):
        raise ValueError("Classes and size need lists of names.")
    names = [s.strip().lower() for s in values]
    names = tuple(dict.fromkeys((aliases or {}).get(s, s) for s in names))
    if names != ALL and (not names or any(s not in choices for s in names)):
        raise ValueError("Unknown class or size. Use --list-classes or 'all' alone.")
    return names


def validate(s):
    def number(v):
        return type(v) in (float, int)

    for name, default in vars(Settings()).items():
        if isinstance(default, bool) and type(getattr(s, name)) is not bool:
            raise ValueError(f"Expected true or false for {name}.")
        if isinstance(default, float) and not number(getattr(s, name)):
            raise ValueError(f"Expected a number for {name}.")
    if not isinstance(s.model, str) or s.model not in MODELS or s.sort not in SORTS:
        raise ValueError("Invalid model or sorting priority.")
    if not 0.01 <= s.confidence <= 1 or not 0 <= s.nms <= 1:
        raise ValueError("Use confidence 0.01 to 1 and NMS 0 to 1.")
    if not 0 < s.small_threshold < s.large_threshold < 1:
        raise ValueError("Expected 0 < small threshold < large threshold < 1.")
    if type(s.max_objects) is not int or not 0 <= s.max_objects <= MAX_DRAW:
        raise ValueError(f"Maximum must be 0 through {MAX_DRAW}.")
    if s.roi is not None:
        if (
            not isinstance(s.roi, (tuple, list))
            or len(s.roi) != 4
            or not all(map(number, s.roi))
        ):
            raise ValueError("ROI needs four numbers.")
        lft, top, right, bottom = s.roi
        if not (0 <= lft < right <= 1 and 0 <= top < bottom <= 1):
            raise ValueError("Expected normalized ROI: left,top,right,bottom in order.")
    return replace(
        s,
        classes=selection(s.classes, COCO, ALIASES),
        size=selection(s.size, SIZES),
        roi=tuple(s.roi) if s.roi else None,
    )


def load(path=PREFS):
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
        return validate(Settings(**data))
    except FileNotFoundError:
        pass
    except (ValueError, TypeError, OSError, RecursionError):
        print("Unreadable or invalid object preferences. Using defaults.")
    return Settings()


def save(s, path=PREFS):
    data = json.dumps(asdict(validate(s)), indent=2, allow_nan=False)
    temp = path.with_suffix(".json.tmp")
    temp.write_text(data + "\n", encoding="utf-8")
    temp.replace(path)


@dataclass(frozen=True, slots=True)
class Detection:
    name: str
    score: float
    box: tuple  # clipped pixel edges, active unmirrored image

    def area(self, width, height):
        x, y, r, b = self.box
        return (r - x) * (b - y) / (width * height)


def flip_edges(box, width):
    x, y, r, b = box
    return width - r, y, width - x, b


@dataclass
class Result:
    detected: int
    counts: Counter
    shown: list


def select(detections, width, height, s):
    matches = []
    for d in detections:
        if s.classes != ALL and d.name not in s.classes:
            continue
        area = d.area(width, height)
        size = s.size_of(area)
        if s.size != ALL and size not in s.size:
            continue
        if s.roi:
            x, y, r, b = d.box
            left, top, right, bottom = s.roi
            if not (
                left <= (x + r) / (2 * width) <= right
                and top <= (y + b) / (2 * height) <= bottom
            ):
                continue
        matches.append((d, area, size))
    counts = Counter(d.name for d, _, _ in matches)
    key = {
        "confidence": lambda m: -m[0].score,
        "largest": lambda m: -m[1],
        "smallest": lambda m: m[1],
    }[s.sort]
    matches.sort(key=key)
    return Result(len(detections), counts, matches[: s.max_objects or MAX_DRAW])
