"""Walter Mart engineering demo. Run in a real terminal, on an isolated bench LAN."""

import os

os.environ["OPENCV_FFMPEG_CAPTURE_OPTIONS"] = (
    "rtsp_transport;tcp|allowed_media_types;video"
)
os.environ["OPENCV_LOG_LEVEL"] = "SILENT"
os.environ["OPENCV_FFMPEG_LOGLEVEL"] = "-8"
import argparse
import getpass
import hashlib
import ipaddress
import sys
import threading
import time
from pathlib import Path
from urllib.parse import quote

import cv2 as cv
import numpy as np
import usb_camera
from effects import coat, face_prop, load_art
from optional_models import verified

ROOT = Path(__file__).resolve().parent
WIN = "Walter Mart | AR lab"
clock = time.perf_counter


def private_host(ip):
    host = ipaddress.IPv4Address(ip)
    if not any(
        host in ipaddress.ip_network(net)
        for net in ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16")
    ):
        raise ValueError("Use the camera private IPv4 address on your isolated LAN.")
    return host


def camera_url(ip, port, channel, user, password):
    host = private_host(ip)
    if (
        not 1 <= port <= 65535
        or not user
        or not password
        or channel not in ("101", "102")
    ):
        raise ValueError("Check port, stream and credentials.")
    return f"rtsp://{quote(user, safe='')}:{quote(password, safe='')}@{host}:{port}/Streaming/Channels/{channel}"


def source(args):
    if args.source == "webcam":
        return getattr(args, "usb_target", args.device)
    if args.source == "simulation":
        return "rtsp://127.0.0.1:8554/lab"
    if not sys.stdin.isatty():
        raise SystemExit("Run from a local terminal for hidden password entry.")
    ip = input("Camera private IPv4 address: ").strip()
    user = input("Live-view-only user: ").strip()
    return camera_url(
        ip, args.port, args.channel, user, getpass.getpass("Camera password (hidden): ")
    )


class Capture(threading.Thread):
    """Only one unconsumed decoded frame. No disk writes or frame history."""

    def __init__(self, src):
        super().__init__(daemon=True)
        self.src = src
        self.lock = threading.Lock()
        self.stop = threading.Event()
        self.item = None
        self.n = 0
        self.lost = 0
        self.nominal_fps = 0.0

    def take(self):
        with self.lock:
            item, self.item = self.item, None
            return item

    def run(self):
        failures = 0
        usb = isinstance(self.src, usb_camera.Target)
        webcam = usb or isinstance(self.src, int)
        backends = (cv.CAP_ANY, cv.CAP_DSHOW, cv.CAP_MSMF) if os.name == "nt" else (cv.CAP_ANY,)
        while not self.stop.is_set() and failures < 3:
            cap = None
            try:
                if usb:
                    cap = self.src.open(failures)
                    if cap is None:
                        raise OSError("USB source unavailable")
                elif webcam:
                    # Retry even when a driver opened but failed on the first read.
                    cap = cv.VideoCapture(self.src, backends[failures % len(backends)])
                else:
                    cap = cv.VideoCapture(
                        self.src,
                        cv.CAP_FFMPEG,
                        [
                            cv.CAP_PROP_OPEN_TIMEOUT_MSEC,
                            5000,
                            cv.CAP_PROP_READ_TIMEOUT_MSEC,
                            3000,
                            cv.CAP_PROP_N_THREADS,
                            2,
                        ],
                    )
                if cap.isOpened():
                    self.nominal_fps = round(cap.get(5), 2)
                    print(
                        "Source size",
                        int(cap.get(3)),
                        "x",
                        int(cap.get(4)),
                        "| nominal FPS",
                        self.nominal_fps,
                        flush=True,
                    )
                while cap.isOpened() and not self.stop.is_set():
                    ok, frame = cap.read()
                    if not ok or (usb and (frame is None or not frame.size)):
                        break
                    t = clock()
                    failures = 0
                    with self.lock:
                        self.n += 1
                        self.item = (self.n, t, frame)
                    del frame
            except usb_camera.SelectionError as exc:
                print(exc, flush=True)
                return
            except (cv.error, OSError, ValueError, OverflowError):
                print("Video decoder error. Camera details withheld.")
            finally:
                if cap is not None:
                    cap.release()
                with self.lock:
                    self.item = None
            if self.stop.is_set():
                break
            failures += 1
            self.lost += 1
            print(
                "USB video unavailable. Close camera apps or try another --usb-backend."
                if usb else "Webcam unavailable. Check --device, close busy apps and allow desktop apps in Windows Camera privacy settings."
                if webcam else "Video unavailable. Check address, live view permission, channel and codec.",
                flush=True,
            )
            if failures < 3:
                self.stop.wait(2)


class Engine:
    def __init__(self, args):
        self.args = args
        self.art = load_art(ROOT)
        self.mesh = self.pose = None
        if args.engine != "mesh":
            path = ROOT / "yunet.onnx"
            if (
                hashlib.sha256(path.read_bytes()).hexdigest()
                != "8f2383e4dd3cfbb4553ea8718107fc0423210dc964f9f4280604804ed2552fa4"
            ):
                raise SystemExit("Restore the bundled YuNet model.")
            self.det = cv.FaceDetectorYN.create(
                str(path), "", (320, 320), args.score, 0.3, 500
            )
        if args.engine != "yunet" or args.coat:
            import mediapipe as mp

            self.mp = mp
            v = mp.tasks.vision

            def base(name):
                if not verified(name):
                    raise SystemExit(
                        "Run optional_models.py in the optional environment first."
                    )
                return mp.tasks.BaseOptions(
                    model_asset_path=str(ROOT / name),
                    delegate=mp.tasks.BaseOptions.Delegate.CPU,
                )

            if args.engine != "yunet":
                self.mesh = v.FaceLandmarker.create_from_options(
                    v.FaceLandmarkerOptions(
                        base_options=base("face.task"),
                        num_faces=1 if args.engine == "crop" else 4,
                        running_mode=v.RunningMode.IMAGE,
                    )
                )
            if args.coat:
                self.pose = v.PoseLandmarker.create_from_options(
                    v.PoseLandmarkerOptions(
                        base_options=base("pose.task"),
                        num_poses=args.poses,
                        running_mode=v.RunningMode.IMAGE,
                    )
                )

    def close(self):
        for task in (self.mesh, self.pose):
            if task is not None:
                task.close()

    def render(self, frame, theme):
        a = self.args
        h, w = frame.shape[:2]
        if a.portrait:
            crop = min(w, round(h * 9 / 16))
            left = round((w - crop) * a.center)
            frame = frame[:, left : left + crop]
        if not a.no_mirror:
            frame = cv.flip(frame, 1)
        h, w = frame.shape[:2]
        scale = min(1, a.size / max(h, w))
        sx, sy = round(w * scale), round(h * scale)
        small = cv.resize(frame, (sx, sy)) if scale < 1 else frame
        use_body = self.pose is not None and theme == "winter"
        if a.engine == "mesh" or use_body:
            image = self.mp.Image(
                image_format=self.mp.ImageFormat.SRGB,
                data=cv.cvtColor(small, cv.COLOR_BGR2RGB),
            )
        faces = []
        if a.engine == "mesh":
            for lm in self.mesh.detect(image).face_landmarks:
                eyes = [(lm[i].x * w, lm[i].y * h) for i in (468, 473)]
                faces.append((eyes, (max(p.x for p in lm) - min(p.x for p in lm)) * w))
        else:
            self.det.setInputSize((sx, sy))
            _, rows = self.det.detect(small)
            if rows is not None:
                for r in sorted(rows, key=lambda r: r[2] * r[3], reverse=True)[:4]:
                    if a.engine == "crop":
                        x, y, bw, bh = r[:4] * [w / sx, h / sy, w / sx, h / sy]
                        cx, cy = x + bw / 2, y + bh / 2
                        gap = 0.91 * max(bw, bh)
                        left, right = max(0, round(cx - gap)), min(w, round(cx + gap))
                        top, bottom = max(0, round(cy - gap)), min(h, round(cy + gap))
                        if min(right - left, bottom - top) < 32:
                            continue
                        patch = frame[top:bottom, left:right]
                        face_image = self.mp.Image(
                            image_format=self.mp.ImageFormat.SRGB,
                            data=cv.cvtColor(patch, cv.COLOR_BGR2RGB),
                        )
                        found = self.mesh.detect(face_image).face_landmarks
                        if found:
                            lm = found[0]
                            eyes = [
                                (
                                    left + lm[i].x * (right - left),
                                    top + lm[i].y * (bottom - top),
                                )
                                for i in (468, 473)
                            ]
                            faces.append((eyes, bw))
                    else:
                        faces.append(
                            (r[4:8].reshape(2, 2) * [w / sx, h / sy], r[2] * w / sx)
                        )
        coats = 0
        if use_body:
            for lm in self.pose.detect(image).pose_landmarks:
                coats += int(coat(frame, lm))
        count = sum(
            face_prop(frame, eyes, width, theme, self.art.get(theme))
            for eyes, width in faces
        )
        return frame, count, coats


def label(frame, msg, top=False):
    h, w = frame.shape[:2]
    scale = min(1.05, w / (len(msg) * 20 + 30))
    size = max(1, round(1.7 * scale))
    span = cv.getTextSize(msg, cv.FONT_HERSHEY_SIMPLEX, scale, size)[0]
    bar = span[1] + max(10, round(20 * scale))
    y = 0 if top else h - bar
    cv.rectangle(frame, (0, y), (w, y + bar), (35, 24, 14), -1)
    cv.putText(
        frame,
        msg,
        ((w - span[0]) // 2, y + (bar + span[1]) // 2),
        cv.FONT_HERSHEY_SIMPLEX,
        scale,
        (236, 251, 255),
        size,
        cv.LINE_AA,
    )


def report(rows):
    # First completion is a boundary, not a second frame at time zero.
    n = len(rows) - 1
    if n < 1:
        return
    dt = rows[-1][0] - rows[0][0]
    decoded = rows[-1][1] - rows[0][1]
    ar = np.array([r[2] for r in rows[1:]])
    queue = np.array([r[3] for r in rows[1:]])
    faces = np.array([r[4] for r in rows[1:]])
    print(
        f"{dt:.2f}s | decoded {decoded / dt:.2f} fps | processed {n / dt:.2f} fps | skipped {decoded - n} | "
        f"AR ms p50 {np.median(ar):.1f} p95 {np.percentile(ar, 95):.1f} max {max(ar):.1f} | "
        f"frame ready to composite p95 {np.percentile(queue, 95):.1f} ms | "
        f"3+ props {np.mean(faces >= 3):.1%} | 4 props {np.mean(faces == 4):.1%} | "
        f"coat frames {sum(r[5] > 0 for r in rows[1:])}/{n}",
        flush=True,
    )


def main(a):
    cv.setNumThreads(a.threads)
    cv.ocl.setUseOpenCL(False)
    usb_camera.prepare(a)
    if a.usb_probe:
        return usb_camera.probe(Capture(source(a)))
    engine = Engine(a)
    src = source(a)
    cap = Capture(src)
    if not a.headless:
        cv.namedWindow(WIN, cv.WINDOW_NORMAL | cv.WINDOW_KEEPRATIO)
        cv.resizeWindow(WIN, 450 if a.portrait else 960, 800 if a.portrait else 540)
    # Avoid third-party diagnostic lines containing authenticated URLs.
    if a.source == "camera":
        with open(os.devnull, "w") as sink:
            os.dup2(sink.fileno(), 2)
    fullscreen = False
    show = not a.clean
    started = last = clock()
    first = None
    rows = []
    blank = False
    cap.start()
    try:
        while True:
            item = cap.take()
            if item is None:
                if not cap.is_alive():
                    return 2
                if clock() - last > 0.6 and not blank and not a.headless:
                    panel = np.zeros((360, 640, 3), np.uint8)
                    label(panel, "Waiting for live video / Hinihintay ang video")
                    cv.imshow(WIN, panel)
                    blank = True
                if a.headless:
                    time.sleep(0.001)
            else:
                seq, ready, raw = item
                item = None
                last = clock()
                blank = False
                if first is None:
                    first = last
                kind = (
                    a.theme
                    if a.theme != "auto"
                    else ("winter", "summer")[int((last - first) / a.cycle) % 2]
                )
                frame, count, coats = engine.render(raw, kind)
                label(frame, "AR only: no recording / Walang rekording sa AR")
                end = clock()
                ms = (end - last) * 1000
                if last - first >= a.warmup:
                    rows.append((end, seq, ms, (end - ready) * 1000, count, coats))
                    if len(rows) > 1 and rows[-1][0] - rows[0][0] >= a.interval:
                        report(rows)
                        rows = rows[-1:]
                if not a.headless:
                    if show:
                        label(
                            frame,
                            f"{kind}   |   {count} props   {coats} coats   |   AR {ms:.1f} ms",
                            True,
                        )
                    cv.imshow(WIN, frame)
                del frame, raw
            if (
                a.seconds
                and first is not None
                and clock() - first >= a.seconds + a.warmup
            ):
                break
            if clock() - started > 35 and first is None:
                return 2
            if not a.headless:
                k = cv.waitKey(1) & 255
                if (
                    k in (27, ord("q"))
                    or cv.getWindowProperty(WIN, cv.WND_PROP_VISIBLE) < 1
                ):
                    break
                if k in (49, 50, 51):
                    a.theme = ("winter", "summer", "auto")[k - 49]
                if k == ord("d"):
                    show = not show
                if k == ord("f"):
                    fullscreen = not fullscreen
                    cv.setWindowProperty(WIN, cv.WND_PROP_FULLSCREEN, int(fullscreen))
    finally:
        cap.stop.set()
        cap.join(6)
        if not a.headless:
            cv.destroyAllWindows()
        report(rows)
        print("End of demo | connection interruptions:", cap.lost)
        engine.close()
    return 0


def options():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument(
        "--source", choices=["camera", "webcam", "simulation"], default="camera"
    )
    p.add_argument("--port", type=int, default=554)
    p.add_argument("--channel", choices=["101", "102"], default="101")
    p.add_argument("--device", type=int, default=0)
    usb_camera.add_options(p)
    p.add_argument("--engine", choices=["yunet", "mesh", "crop"], default="yunet")
    p.add_argument("--theme", choices=["winter", "summer", "auto"], default="auto")
    p.add_argument("--cycle", type=int, default=12)
    p.add_argument("--coat", action="store_true")
    p.add_argument("--poses", type=int, choices=range(1, 5), default=1)
    p.add_argument("--portrait", action="store_true")
    p.add_argument(
        "--center",
        type=float,
        default=0.5,
        help="crop offset before mirror, 0 left to 1 right",
    )
    p.add_argument("--no-mirror", action="store_true")
    p.add_argument("--size", type=int, default=640, help="inference long edge")
    p.add_argument("--score", type=float, default=0.72)
    p.add_argument("--threads", type=int, default=2)
    p.add_argument("--headless", action="store_true")
    p.add_argument("--clean", action="store_true", help="hide debug bar")
    p.add_argument(
        "--seconds", type=int, default=0, help="run duration after warmup, 0 until Q"
    )
    p.add_argument("--warmup", type=int, default=3)
    p.add_argument("--interval", type=int, default=10, help="report window in seconds")
    a = p.parse_args()
    if not (
        0 <= a.center <= 1
        and 0 < a.score < 1
        and 256 <= a.size <= 2048
        and 1 <= a.threads <= 16
        and 1 <= a.interval <= 3600
        and a.cycle > 0
        and min(a.seconds, a.warmup) >= 0
        and a.device >= 0
    ):
        p.error("Check crop, score, size, threads, timing options.")
    return a


if __name__ == "__main__":
    try:
        sys.exit(main(options()))
    except KeyboardInterrupt:
        print("Stopped.")
    except Exception as exc:  # noqa: BLE001 - never print backend URLs
        print(
            "Stopped:",
            type(exc).__name__,
            ". Check local setup, private IP, models and README. No URL logged.",
        )
        sys.exit(1)
