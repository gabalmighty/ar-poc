"""Opt-in Windows USB selection. No network or device access at import."""

import importlib
import re
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from time import perf_counter, sleep

import cv2 as cv

BACKENDS = {"dshow": cv.CAP_DSHOW, "msmf": cv.CAP_MSMF}


def add_options(parser):
    parser.add_argument(
        "--usb-id",
        metavar="VID:PID",
        help="Match a Windows video device, e.g. 1B3F:2002",
    )
    parser.add_argument("--usb-backend", choices=("auto", *BACKENDS), default="auto")
    action = parser.add_mutually_exclusive_group()
    action.add_argument(
        "--usb-list",
        action="store_true",
        help="List video sources without opening a stream",
    )
    action.add_argument(
        "--usb-probe",
        action="store_true",
        help="Check actual USB frames without loading models",
    )


def enumeration_api():
    if sys.platform != "win32":
        raise SystemExit(
            "USB ID selection needs Windows x64. For other systems use --source webcam --device N."
        )
    try:
        from cv2_enumerate_cameras import enumerate_cameras
    except ModuleNotFoundError as exc:
        if exc.name != "cv2_enumerate_cameras" or sys.prefix == sys.base_prefix:
            raise SystemExit(
                "Use the Windows launcher in a fresh extracted folder."
            ) from None
        req = Path(__file__).resolve().parent / "USB" / "requirements.txt"
        print(
            "Installing the Windows camera enumerator in this app's virtual environment...",
            flush=True,
        )
        result = subprocess.run(
            [
                sys.executable,
                "-I",
                "-m",
                "pip",
                "--isolated",
                "--require-virtualenv",
                "--disable-pip-version-check",
                "install",
                "--only-binary=:all:",
                "--require-hashes",
                "--no-deps",
                "-r",
                str(req),
            ],
            check=False,
        )
        if result.returncode:
            raise SystemExit(
                "USB setup failed. Check Python 3.12 x64 and PyPI connectivity."
            )
        importlib.invalidate_caches()
        from cv2_enumerate_cameras import enumerate_cameras
    return enumerate_cameras


def camera_id(item):
    if item.vid is None or item.pid is None:
        return "unavailable"
    return f"{item.vid:04X}:{item.pid:04X}"


def devices(api, backend):
    try:
        return api(BACKENDS[backend])
    except (OSError, RuntimeError, ValueError, cv.error):
        print(f"{backend}: unable to enumerate video sources", flush=True)
        return []


class SelectionError(Exception):
    """The operator must resolve an ambiguous or changing device list."""


@dataclass
class Target:
    selector: str
    backend: str
    api: object

    def open(self, attempt):
        # Index ordering can differ on each backend and after unplugging.
        names = tuple(BACKENDS) if self.backend == "auto" else (self.backend,)
        for shift in range(len(names)):
            name = names[(attempt + shift) % len(names)]
            found = [
                x for x in devices(self.api, name) if camera_id(x) == self.selector
            ]
            if len(found) > 1:
                raise SelectionError(
                    "Multiple matching webcams. Disconnect the extra unit and retry."
                )
            if not found:
                continue
            device = found[0]
            print(
                f"USB {self.selector} | {device.name} | {name} index {device.index}",
                flush=True,
            )
            cap = cv.VideoCapture(device.index, BACKENDS[name])
            if not cap.isOpened():
                cap.release()
                return None
            # Do not consume frames if the camera list changed at open time.
            try:
                current = [
                    x for x in devices(self.api, name) if camera_id(x) == self.selector
                ]
                if len(current) == 1 and (current[0].index, current[0].path) == (
                    device.index,
                    device.path,
                ):
                    return cap
            except Exception:
                cap.release()
                raise
            cap.release()
            raise SelectionError(
                "Camera list changed while opening. Reconnect and restart."
            )
        print(
            f"No video device matched {self.selector}. Run USB\\List-Cameras.cmd.",
            flush=True,
        )
        return None


def prepare(args):
    """Called after parsing, before any model, network camera or vault setup."""
    if not (
        args.usb_id is not None
        or args.usb_list
        or args.usb_probe
        or args.usb_backend != "auto"
    ):
        return
    if args.source != "webcam":
        raise SystemExit(
            "Use the Webcam launcher or pass --source webcam with USB options."
        )
    if args.device != 0:
        raise SystemExit("Use either a USB ID or a numeric webcam index.")
    if not args.usb_list and not re.fullmatch(
        r"[0-9a-fA-F]{4}:[0-9a-fA-F]{4}", args.usb_id or ""
    ):
        raise SystemExit("Provide --usb-id VVVV:PPPP, for example 1B3F:2002.")
    api = enumeration_api()
    if args.usb_list:
        for backend in BACKENDS:
            items = devices(api, backend)
            print(f"{backend}: {len(items)} video source(s)")
            for x in items:
                print(f"  [{x.index}] {camera_id(x)}  {x.name}")
        raise SystemExit(0)
    args.usb_target = Target(args.usb_id.upper(), args.usb_backend, api)


def probe(reader, timeout=15):
    """Measure delivered frame intervals. Discard the first few frames on each connection."""
    end = perf_counter() + timeout
    seen = 0
    epoch = None
    reader.start()
    try:
        while perf_counter() < end and reader.is_alive():
            item = reader.take()
            if item is None:
                sleep(0.003)
                continue
            seq, ts, frame = item
            key = (reader.lost, frame.shape[:2])
            if epoch != key:
                epoch, seen = key, 0
            seen += 1
            if seen <= 5:
                initial_seq, initial_time = seq, ts
            elif ts - initial_time >= 2.0:
                h, w = frame.shape[:2]
                print(
                    f"PASS | {w} x {h} | {(seq - initial_seq) / (ts - initial_time):.1f} delivered FPS | "
                    f"{seq - initial_seq} decoded frames | no recording"
                )
                return 0
    finally:
        reader.stop.set()
        reader.join(1)
    print(
        "No stable video. Close other camera apps, check Windows camera access, "
        "then try --usb-backend msmf or --usb-backend dshow."
    )
    return 2
