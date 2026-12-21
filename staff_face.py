"""Controlled staff lane. Default counts only. No attendance or live HRIS."""

import argparse
import hashlib
import json
import os
import sys
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager, nullcontext
from datetime import timedelta
from pathlib import Path
from time import perf_counter

# Initialize quiet native video settings before OpenCV.
import object_detection as video  # isort: skip
import cv2 as cv
import numpy as np

import usb_camera

from object_engine import Engine
from object_models import model_bytes
from staff_display import WIN, Display, Meter
from staff_lane import MAX_GAP, Lane, associate
from staff_store import manila, private_path, utc, vault
from staff_vision import (
    LabError,
    Match,
    Vision,
    code,
    evaluate,
    groups,
    identify,
    means,
    prepare,
    quality,
)


class Parser(argparse.ArgumentParser):
    def error(self, message):
        # Never echo unexpected command line values (e.g. a pasted URL).
        print(
            "Invalid options. See --help and STAFF.md. Enter camera details at prompts only."
        )
        self.exit(2)


def options(argv=None):
    p = Parser(
        description=__doc__,
        allow_abbrev=False,
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    ops = p.add_mutually_exclusive_group()
    ops.add_argument(
        "--setup",
        action="store_true",
        help="Verify models without video. Add --staff-demo for face models",
    )
    ops.add_argument(
        "--enroll",
        type=Path,
        metavar="FOLDER",
        help="Validate a local batch and enroll",
    )
    ops.add_argument("--list-enrolled", action="store_true")
    ops.add_argument("--remove", metavar="CODE")
    ops.add_argument(
        "--map-employee",
        nargs=2,
        metavar=("CODE", "TEST_ID"),
        help="Use - to clear mapping",
    )
    ops.add_argument(
        "--calibrate",
        type=Path,
        metavar="FOLDER",
        help="Report two separate sessions of probes",
    )
    ops.add_argument(
        "--review", action="store_true", help="Local simulated review and corrections"
    )
    ops.add_argument(
        "--replay",
        action="store_true",
        help="Replay provisional messages into local mock only",
    )
    p.add_argument(
        "--dry-run", action="store_true", help="Validate enrollment without saving"
    )
    p.add_argument(
        "--staff-demo",
        action="store_true",
        help="Explicit uncalibrated staff-only recognition",
    )
    p.add_argument(
        "--source", choices=("camera", "webcam", "simulation"), default="camera"
    )
    p.add_argument("--channel", choices=("101", "102"), default="101")
    p.add_argument("--port", type=int, default=554)
    p.add_argument("--device", type=int, default=0)
    usb_camera.add_options(p)
    p.add_argument("--benchmark", type=int, metavar="SECONDS")
    p.add_argument("--threads", type=int, default=min(os.cpu_count() or 2, 8))
    p.add_argument(
        "--privacy", action="store_true", help="Start with codes and scores hidden"
    )
    p.add_argument("--mirror", action="store_true")
    p.add_argument("--vertical", action="store_true", help="Use X instead of Y")
    p.add_argument(
        "--reverse", action="store_true", help="IN toward decreasing coordinates"
    )
    p.add_argument(
        "--line", type=float, default=0.60, help="Normalized counting position"
    )
    p.add_argument("--band", type=float, default=0.03, help="Dead band half-width")
    p.add_argument(
        "--roi",
        type=lambda s: tuple(map(float, s.split(","))),
        default=(0.0, 0.0, 1.0, 1.0),
        help="Staff-only face area: left,top,right,bottom; normalized before mirror",
    )
    p.add_argument(
        "--confidence", type=float, default=0.4, help="Person detector cutoff"
    )
    p.add_argument(
        "--min-face",
        type=int,
        default=64,
        help="Minimum face dimension in camera pixels",
    )
    p.add_argument(
        "--face-score",
        type=float,
        default=0.80,
        help="Minimum YuNet score for features",
    )
    p.add_argument("--light", type=float, default=50, help="Minimum mean brightness")
    p.add_argument(
        "--sharpness",
        type=float,
        default=45,
        help="Minimum normalized Laplacian variance",
    )
    p.add_argument(
        "--threshold",
        type=float,
        default=0.55,
        help="Minimum cosine to identity centroid",
    )
    p.add_argument(
        "--margin",
        type=float,
        default=0.08,
        help="Minimum separation from next identity",
    )
    p.add_argument(
        "--agreement",
        type=int,
        default=3,
        help="Consecutive fresh agreements within one second (2-5)",
    )
    a = p.parse_args(argv)
    if (
        a.dry_run
        and not a.enroll
        or not 0 <= a.device < 100
        or not 1 <= a.port <= 65535
        or not 1 <= a.threads <= 64
        or a.benchmark is not None
        and not 1 <= a.benchmark <= 3600
        or not 0.1 <= a.line <= 0.9
        or not 0 < a.band < 0.1
        or not 0 < a.confidence <= 1
        or not 32 <= a.min_face <= 2048
        or not 0.65 <= a.face_score <= 1
        or not 0 < a.light < 255
        or not 0 < a.sharpness <= 1e5
        or not 0 < a.threshold <= 1
        or not 0 < a.margin <= 1
        or not 2 <= a.agreement <= 5
        or len(a.roi) != 4
        or not 0 <= a.roi[0] < a.roi[2] <= 1
        or not 0 <= a.roi[1] < a.roi[3] <= 1
        or a.remove == ""
    ):
        p.error("range")
    return a


def version(a):
    fields = (
        "threshold",
        "margin",
        "agreement",
        "face_score",
        "light",
        "sharpness",
        "min_face",
    )
    signature = json.dumps([getattr(a, k) for k in fields]).encode()
    return "uncalibrated-v1-" + hashlib.sha256(signature).hexdigest()[:12]


def review(store):
    print("DEMO_ONLY | immutable originals, Manila time | simulated decisions")
    while True:
        entries = list(store.entries())
        for n, (event, history) in enumerate(entries, 1):
            print(
                n,
                manila(event["event_time_utc"]),
                event["source_alias"],
                event["staff_code"],
                event["direction"],
                "PENDING",
                event["event_id"],
                event["calibration_version"],
            )
            for h in history:
                print(
                    "  ",
                    manila(h["at"]),
                    h["action"],
                    h.get("staff_code", ""),
                    h.get("direction", ""),
                    h["review_status"],
                )
        print(store.pending(), "pending")
        if not entries or not sys.stdin.isatty():
            return
        fields = input(
            "approve N | reject N | correct N CODE IN/OUT | Enter to exit: "
        ).split()
        if not fields:
            return
        if (
            len(fields) < 2
            or not fields[1].isdecimal()
            or not 1 <= int(fields[1]) <= len(entries)
        ):
            continue
        action, index, *args = fields
        key = entries[int(index) - 1][0]["event_id"]
        if action == "correct" and len(args) == 2:
            store.review(key, action, code(args[0]), args[1].upper())
        elif action in ("approve", "reject") and not args:
            store.review(key, action)


@contextmanager
def quiet_decoder():
    # Windows console input() can write prompts to fd 2. Silence native
    # diagnostics only while decoding, never during interactive prompts.
    original = os.dup(2)
    try:
        with open(os.devnull, "w") as sink:
            os.dup2(sink.fileno(), 2)
            yield
    finally:
        try:
            os.dup2(original, 2)
        finally:
            os.close(original)


def manage(a, store):
    if a.review:
        review(store)
    elif a.replay:
        print("DEMO_ONLY local mock | newly inserted:", store.replay())
    elif a.remove:
        store.remove(code(a.remove))
        print("Revoked. Operator originals and prior provisional events are separate.")
    elif a.map_employee:
        name, employee = a.map_employee
        store.map_employee(code(name), None if employee == "-" else code(employee))
        print("Updated test mapping for future events.")
    elif a.list_enrolled:
        print("Enrolled:", ", ".join(sorted(store.gallery())) or "(empty)")
    elif a.enroll:
        files = groups(private_path(a.enroll))
        old = store.gallery()
        with quiet_decoder():
            gallery = prepare(files, old, Vision(a))
        print("Validated:", ", ".join(files))
        existing = sorted(old.keys() & files.keys())
        if existing:
            print("Would replace:", ", ".join(existing))
        if a.dry_run:
            print("Dry run. Gallery unchanged.")
            return
        if existing and (
            not sys.stdin.isatty()
            or input("Type REPLACE to commit this entire batch: ") != "REPLACE"
        ):
            raise LabError("Cancelled. Gallery unchanged.")
        store.save(gallery)
        print("Committed. Source photos remain under operator control.")
    elif a.calibrate:
        gallery = store.gallery()
        if not gallery:
            raise LabError("Enroll test codes first.")
        with quiet_decoder():
            report = evaluate(private_path(a.calibrate), gallery, Vision(a))
        print(version(a), json.dumps(report, indent=2))


def analyze(raw, engine, vision, refs, cfg):
    h, w = raw.shape[:2]
    detections, _ = engine.detect(raw, cfg.confidence, 0.45)
    bodies = [
        tuple(k / size for k, size in zip(d.box, (w, h, w, h)))
        for d in detections
        if d.name == "person"
    ]
    faces, matches, scores = [], [], []
    compared = False
    if vision is not None:
        l, t, r, b = (round(k * size) for k, size in zip(cfg.roi, (w, h, w, h)))
        if min(r - l, b - t) < 32:
            raise LabError("Staff ROI too small. Enlarge it to fit a face.")
        area = raw[t:b, l:r]
        rows = vision.rows(area)
        for x, y, fw, fh, *_ in rows:
            faces.append(((l + x) / w, (t + y) / h, (l + x + fw) / w, (t + y + fh) / h))
        paired = set(associate(bodies, faces).values())
        for j, row in enumerate(rows):
            scores.append(float(row[14]))
            try:
                quality(area, row, cfg)
            except LabError:
                match = Match("LOW QUALITY")
            else:
                if j not in paired:
                    match = Match("UNCERTAIN")
                elif not refs:
                    match = Match("UNKNOWN")
                else:
                    match = identify(vision.feature(area, row), refs, cfg)
                    compared = True
            matches.append(match)
    return bodies, faces, matches, scores, compared


def interact(ui, lane, wait):
    key = cv.waitKey(1) if wait else cv.pollKey()
    if cv.getWindowProperty(WIN, cv.WND_PROP_VISIBLE) < 1:
        return False
    if key >= 0:
        full = ui.full
        if not ui.key(chr(key & 255), lane):
            return False
        if full != ui.full:
            cv.setWindowProperty(WIN, cv.WND_PROP_FULLSCREEN, int(ui.full))
    return True


def run(cfg, engine, store, vision):
    gallery = store.gallery() if store else {}
    refs = means(gallery)
    print(
        "DEMO_ONLY | UNCALIBRATED | controlled staff lane only"
        if store
        else "COUNTS ONLY | faces, matching and events disabled",
        flush=True,
    )
    if store and not gallery:
        print("Gallery empty. No named events possible.")
    src = video.source(cfg)
    with quiet_decoder():
        return stream(cfg, engine, store, vision, gallery, refs, src)


def stream(cfg, engine, store, vision, gallery, refs, src):
    lane, ui, meter = Lane(cfg), Display(cfg), Meter(cfg.benchmark)
    if store:
        ui.pending = store.pending()
    cap = video.mirror.Capture(src)
    cv.namedWindow(WIN, cv.WINDOW_NORMAL | cv.WINDOW_KEEPRATIO)
    cv.resizeWindow(WIN, 1152, 774)
    waiting = np.full((360, 640, 3), 20, np.uint8)
    video.mirror.label(waiting, "Waiting for fresh video | No attendance")
    cv.imshow(WIN, waiting)
    last = last_signal = expiry = perf_counter()
    lost, shape, blank = 0, None, True
    seen = {}
    completed = False
    # Exactly one in-flight analysis, never a backlog. Keep GUI expiry responsive
    # even if the CPU is overloaded or inference stalls.
    worker = ThreadPoolExecutor(max_workers=1)
    cap.start()
    try:
        while cap.is_alive():
            start = perf_counter()
            if start - last_signal > 35:
                break
            if store and start - expiry >= 60:
                if store.expire():
                    gallery = store.gallery()
                    refs = means(gallery)
                    lane.disconnect()
                ui.pending = store.pending()
                expiry = start
            if lost != cap.lost or start - last > MAX_GAP:
                if not blank:
                    cv.imshow(WIN, waiting)
                    blank = True
                if lost != cap.lost:
                    seen.clear()
                lost = cap.lost
                lane.disconnect()
            item = cap.take()
            if item is not None:
                seq, ready, raw = item
                last_signal = start
                if shape != raw.shape:
                    lane.disconnect()
                    shape = raw.shape
                # Exact repeats are not new observations, even with new decoder sequence IDs.
                fingerprint = hashlib.blake2b(raw, digest_size=16).digest()
                seen = {k: t for k, t in seen.items() if ready - t <= 1}
                repeated = fingerprint in seen
                seen[fingerprint] = ready
                if not repeated and start - ready <= MAX_GAP:
                    when = utc() - timedelta(seconds=start - ready)
                    task = worker.submit(analyze, raw, engine, vision, refs, cfg)
                    while not task.done():
                        try:
                            task.result(timeout=0.05)
                        except TimeoutError:
                            if not blank and (
                                lost != cap.lost or perf_counter() - last > MAX_GAP
                            ):
                                cv.imshow(WIN, waiting)
                                blank = True
                                lane.disconnect()
                            if not interact(ui, lane, False):
                                return 0
                    bodies, faces, matches, scores, compared = task.result()
                    shown = False
                    if perf_counter() - ready <= MAX_GAP and lost == cap.lost:
                        accepted, crossings = lane.step(
                            seq, ready, bodies, faces, matches
                        )
                        for crossing, name, direction in crossings:
                            store.record(
                                crossing,
                                name,
                                direction,
                                when,
                                cfg.source.upper(),
                                version(cfg),
                                gallery[name]["employee"],
                            )
                            ui.pending += 1
                        image = ui.render(
                            raw, lane, bodies, faces, matches, scores, accepted, meter
                        )
                        if perf_counter() - ready <= MAX_GAP and lost == cap.lost:
                            cv.imshow(WIN, image)
                            last, blank, shown = ready, False, True
                    if not shown:
                        lane.disconnect()
                    end = perf_counter()
                    if meter.add(end, seq, compared, shown, (end - start) * 1000):
                        print(json.dumps(meter.report(meter.samples), indent=2))
                        completed = True
                        break
                elif repeated and start - last > 35:
                    raise LabError(
                        "Frozen video. Check source, lighting and connection."
                    )
            if not interact(ui, lane, item is None):
                return 0
        if not completed:
            raise LabError(
                "Video stopped. Check the selected source, permissions and device availability."
            )
    finally:
        cap.stop.set()
        cv.destroyAllWindows()
        cap.join(6)
        worker.shutdown(wait=True)
    return 0


def main(argv=None):
    a = options(argv)
    usb_camera.prepare(a)
    if a.usb_probe:
        return usb_camera.probe(video.mirror.Capture(video.mirror.source(a)))
    cv.ocl.setUseOpenCL(False)
    cv.setNumThreads(a.threads)
    if any(
        (
            a.enroll,
            a.remove,
            a.list_enrolled,
            a.map_employee,
            a.review,
            a.replay,
            a.calibrate,
        )
    ):
        with vault() as store:
            manage(a, store)
        return 0
    try:
        data = model_bytes("nano")
    except ValueError:
        raise LabError(
            "Invalid Nano. Quarantine corrupt models/yolox_nano.onnx and repeat --setup."
        ) from None
    engine = Engine(data)
    vision = Vision(a) if a.staff_demo else None
    if a.setup:
        print(
            "Verified YOLOX Nano / CPU",
            "+ YuNet + SFace 112x112 / 128" if vision else "| counts only",
        )
        return 0
    with vault() if a.staff_demo else nullcontext() as store:
        return run(a, engine, store, vision)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        print("Stopped.")
        sys.exit(130)
    except SystemExit as exc:
        if isinstance(exc.code, str):
            print(exc.code)
            sys.exit(1)
        raise
    except LabError as exc:
        print("Stopped:", exc)
        sys.exit(1)
    except Exception:  # noqa: BLE001 - withhold all third-party diagnostics
        print(
            "Stopped. Check setup connectivity, folder permissions, DPAPI, source and display. See STAFF.md."
        )
        sys.exit(1)
