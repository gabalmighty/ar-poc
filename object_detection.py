"""Walter Mart | Local real-time COCO detection. Run Start-Object.cmd --help."""

import argparse
import getpass
import json
import math
import os
import re
import sys
import time
import warnings
from collections import deque
from dataclasses import replace
from urllib.parse import urlsplit

# Sets the quiet FFmpeg / RTSP environment before importing OpenCV.
import mirror  # isort: skip
import cv2 as cv
import numpy as np

import usb_camera

from object_controls import Controls
from object_engine import BACKEND, Engine
from object_filters import COCO, load, select, validate
from object_models import model_bytes
from object_overlay import Overlay

WIN = "Walter Mart  |  Live Objects"
BENCH = mirror.ROOT / "object_benchmark.json"
clock = time.perf_counter


def address(text):
    text = text.strip()
    if re.fullmatch(r"[0-9.]+", text):
        return str(mirror.private_host(text))
    if not re.fullmatch(
        r"https?://[0-9.]+(?::[0-9]{1,5})?(?:/[\w./~-]*)?",
        text,
        re.IGNORECASE | re.ASCII,
    ):
        raise ValueError("Invalid camera address.")
    url = urlsplit(text)
    if url.port == 0 or "//" in url.path:
        raise ValueError("Invalid camera web address.")
    return str(mirror.private_host(url.hostname))


def source(a):
    if a.source != "camera":
        return mirror.source(a)
    if not sys.stdin.isatty():
        raise SystemExit("Use a local terminal for hidden password entry.")
    try:
        ip = address(input("Camera private IPv4 or web address (no credentials): "))
    except ValueError:
        raise SystemExit(
            "Use a private IPv4 or HTTP(S) camera page, without credentials or query."
        ) from None
    user = input("Live-view-only username: ").strip()
    if not user:
        raise SystemExit("A username is required.")
    with warnings.catch_warnings():
        warnings.simplefilter("error", getpass.GetPassWarning)
        password = getpass.getpass("Camera password (hidden): ")
    return mirror.camera_url(ip, a.port, a.channel, user, password)


def options(argv=None):
    p = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    p.add_argument(
        "--source", choices=["camera", "webcam", "simulation"], default="camera"
    )
    p.add_argument("--port", type=int, default=554)
    p.add_argument("--channel", choices=["101", "102"], default="101")
    p.add_argument("--device", type=int, default=0)
    usb_camera.add_options(p)
    p.add_argument("--threads", type=int, default=min(12, os.cpu_count() or 2))
    p.add_argument("--portrait", action="store_true")
    p.add_argument("--fullscreen", action="store_true")
    p.add_argument("--headless", action="store_true")
    p.add_argument("--benchmark", type=int, metavar="SECONDS")
    p.add_argument("--list-classes", action="store_true")
    p.add_argument(
        "--setup",
        action="store_true",
        help="Verify selected model and run CPU warm-up, then exit",
    )
    p.add_argument("--model", choices=["nano", "tiny"])
    p.add_argument("--confidence", type=float)
    p.add_argument("--nms", type=float)
    p.add_argument("--max-objects", type=int)
    p.add_argument("--sort", choices=["confidence", "largest", "smallest"])
    p.add_argument("--small-threshold", type=float)
    p.add_argument("--large-threshold", type=float)
    p.add_argument("--classes", type=lambda value: value.split(","), metavar="NAME,...")
    p.add_argument("--size", type=lambda value: value.split(","), metavar="SIZE,...")
    p.add_argument(
        "--roi",
        type=lambda value: tuple(map(float, value.split(","))),
        metavar="L,T,R,B",
    )
    p.add_argument("--mirror", action=argparse.BooleanOptionalAction, default=None)
    p.add_argument("--display", choices=["clean", "debug"])
    a = p.parse_args(argv)
    if not 1 <= a.threads <= 64 or not 1 <= a.port <= 65535 or a.device < 0:
        p.error("Use 1-64 threads, port 1-65535 and a non-negative device number.")
    if a.benchmark is not None and not 1 <= a.benchmark <= 3600:
        p.error("Benchmark duration must be 1-3600 seconds.")
    prefs = load()
    overrides = {k: v for k, v in vars(a).items() if k in vars(prefs) and v is not None}
    if a.display:
        overrides["show_diagnostics"] = a.display == "debug"
    try:
        return a, validate(replace(prefs, **overrides))
    except ValueError as exc:
        p.error(str(exc))


def active(frame, portrait):
    if portrait:
        h, w = frame.shape[:2]
        width = min(w, max(1, round(h * 9 / 16)))
        start = (w - width) // 2
        return frame[:, start : start + width]
    return frame


class Metrics:
    """A rolling HUD and a separate warmed, bounded-duration numeric measurement."""

    def __init__(self, seconds):
        self.seconds = seconds
        self.live = deque(maxlen=121)
        self.samples = []
        self.start = None
        self.status = "Measuring FPS..."
        self.tails = ""
        self.last_refresh = 0

    def add(self, end, seq, infer, render, total, ready, matching):
        row = (end, seq, infer, render, total, ready, matching)
        self.live.append(row)
        if self.start is None:
            self.start = end
        if len(self.live) > 1 and end - self.last_refresh >= 0.4:
            self.last_refresh = end
            dt = end - self.live[0][0]
            decoded = seq - self.live[0][1]
            n = len(self.live) - 1
            self.status = f"Decoded {decoded / dt:.1f}   Processed {n / dt:.1f} fps"
            p50, p95, peak = np.percentile([r[4] for r in self.live], [50, 95, 100])
            self.tails = f"P50 {p50:.1f}   P95 {p95:.1f}   Max {peak:.1f} ms"
        if self.seconds and end - self.start >= 3:
            self.samples.append(row)
            return end - self.samples[0][0] >= self.seconds
        return False

    def debug(self, model, cap, raw, s, result):
        h, w = raw.shape[:2]
        last = self.live[-1][2:5] if self.live else (0, 0, 0)
        skipped = (
            self.live[-1][1] - self.live[0][1] - len(self.live) + 1 if self.live else 0
        )
        return [
            f"YOLOX-{model.upper()}   /   {BACKEND}",
            f"{w} x {h}   Nominal {cap.nominal_fps:g} fps",
            self.status,
            f"Skipped {skipped}   /   rolling window",
            f"Infer {last[0]:.1f}   Draw {last[1]:.1f}   Total {last[2]:.1f} ms",
            self.tails,
            f"Detected {result.detected}   Matching {result.counts.total()}",
            f"Displayed {len(result.shown)} / {s.max_objects or 'unlimited'}    Score >= {s.confidence:.0%}",
            f"{s.category}   /   {','.join(s.size)}   /   {s.sort}",
        ]

    def aggregate(self):
        rows = self.samples
        dt = rows[-1][0] - rows[0][0]
        n = len(rows) - 1
        decoded = rows[-1][1] - rows[0][1]
        data = np.asarray(rows[1:])
        report = {
            "seconds": dt,
            "processed_frames": n,
            "decoded_frames": decoded,
            "decoded_fps": decoded / dt,
            "processed_fps": n / dt,
            "skipped": decoded - n,
            "mean_matching": float(data[:, 6].mean()),
        }
        for column, label in enumerate(
            ("inference", "render", "processing", "ready_to_composite"), 2
        ):
            values = np.percentile(data[:, column], (50, 95, 100))
            for key, value in zip(("p50", "p95", "max"), values, strict=True):
                report[f"{label}_{key}_ms"] = float(value)
        return {k: round(v, 3) for k, v in report.items()}


def run(a, settings, engine):
    controls = Controls(settings, a.fullscreen)
    metrics = Metrics(a.benchmark)
    cap = mirror.Capture(source(a))
    if a.source == "camera":
        # Do not let native backend diagnostics print an authenticated URL.
        with open(os.devnull, "w") as sink:
            os.dup2(sink.fileno(), 2)
    fullscreen = False
    if not a.headless:
        cv.namedWindow(WIN, cv.WINDOW_NORMAL | cv.WINDOW_FREERATIO)
        cv.resizeWindow(WIN, *((450, 800) if a.portrait else (1152, 648)))
        cv.setMouseCallback(WIN, controls.mouse)
    blank = False
    last = clock()
    cap.start()
    try:
        while True:
            item = cap.take()
            processed = item is not None
            if item is None:
                if not cap.is_alive() or clock() - last > 35:
                    print(
                        "No live video. Check LAN, RTSP port, channel, account or webcam availability."
                    )
                    return 2
                if a.headless:
                    time.sleep(0.001)
                elif not blank and clock() - last > 0.6:
                    controls.viewport = controls.drag = None
                    waiting = np.zeros((360, 640, 3), np.uint8)
                    mirror.label(waiting, "Waiting for video  /  No recording")
                    cv.imshow(WIN, waiting)
                    blank = True
            else:
                seq, ready, raw = item
                last = clock()
                blank = False
                s = controls.s
                frame = active(raw, a.portrait)
                h, w = frame.shape[:2]
                detections, infer = engine.detect(frame, s.confidence, s.nms)
                result = select(detections, w, h, s)
                start_draw = clock()
                if not a.headless:
                    ww, wh = cv.getWindowImageRect(WIN)[2:]
                    window = max(320, ww), max(240, wh)
                    diagnostics = (
                        metrics.debug(settings.model, cap, raw, s, result)
                        if s.show_diagnostics
                        else []
                    )
                    image = Overlay(frame, window, controls).render(result, diagnostics)
                end = clock()
                done = metrics.add(
                    end,
                    seq,
                    infer,
                    0 if a.headless else (end - start_draw) * 1000,
                    (end - last) * 1000,
                    (end - ready) * 1000,
                    result.counts.total(),
                )
                if not a.headless:
                    cv.imshow(WIN, image)
                    del image
                del raw, frame, item, detections, result
                if done:
                    report = metrics.aggregate()
                    report.update(
                        threads=cv.getNumThreads(),
                        headless=int(a.headless),
                        interruptions=cap.lost,
                    )
                    if math.isfinite(cap.nominal_fps):
                        report["nominal_fps"] = cap.nominal_fps
                    data = json.dumps(report, indent=2, allow_nan=False)
                    print(data)
                    BENCH.write_text(data + "\n", encoding="utf-8")
                    print("Saved", BENCH.name)
                    break
            if not a.headless:
                # Win32 waitKey(1) can incur a full scheduler tick per frame.
                key = cv.pollKey() if processed else cv.waitKey(1)
                if cv.getWindowProperty(WIN, cv.WND_PROP_VISIBLE) < 1:
                    break
                if key >= 0 and not controls.key(chr(key & 255)):
                    break
                if fullscreen != controls.fullscreen:
                    fullscreen = controls.fullscreen
                    cv.setWindowProperty(WIN, cv.WND_PROP_FULLSCREEN, int(fullscreen))
    finally:
        cap.stop.set()
        cap.join(6)
        if not a.headless:
            cv.destroyAllWindows()
    return 0


def main():
    a, settings = options()
    usb_camera.prepare(a)
    if a.usb_probe:
        return usb_camera.probe(mirror.Capture(mirror.source(a)))
    if a.list_classes:
        for i, name in enumerate(COCO):
            print(f"{i:2}  {name}")
        return 0
    cv.setNumThreads(a.threads)
    cv.ocl.setUseOpenCL(False)
    try:
        engine = Engine(model_bytes(settings.model))
    except ValueError as exc:
        print("Setup:", exc)
        return 1
    except (OSError, cv.error):
        print(
            "Cannot install or load model. Check folder access, GitHub connectivity and OpenCV."
        )
        return 1
    print(
        f"YOLOX-{settings.model} verified | {BACKEND} | {cv.getNumThreads()} threads | no fallback"
    )
    return 0 if a.setup else run(a, settings, engine)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        print("Stopped.")
    except Exception as exc:  # noqa: BLE001 - never echo backend exceptions or URLs
        print(
            f"Stopped ({type(exc).__name__}). Check terminal, source, display and write access. Details withheld."
        )
        sys.exit(1)
