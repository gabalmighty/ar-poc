"""Windows camera selection contract. No hardware, model downloads or vault."""

import io
import sys
import unittest
from contextlib import redirect_stdout
from types import SimpleNamespace
from unittest.mock import Mock, patch

import cv2 as cv
import numpy as np

import mirror
import object_detection
import staff_face
import usb_camera as usb


def item(index, vid=0x1B3F, path="device-a"):
    return SimpleNamespace(
        name="GENERAL - AUDIO", vid=vid, pid=0x2002, path=path, index=index
    )


def cameras(backend):
    if backend == cv.CAP_DSHOW:
        return [item(0, 0x2222, "internal"), item(1)]
    return [item(0)]


def settings(*extra):
    return staff_face.options(["--source", "webcam", "--usb-id", "1b3f:2002", *extra])


class Selection(unittest.TestCase):
    def setUp(self):
        self.output = self.enterContext(redirect_stdout(io.StringIO()))
        self.enterContext(patch("builtins.input", side_effect=AssertionError))
        self.api = self.enterContext(
            patch.object(usb, "enumeration_api", return_value=cameras)
        )
        self.video = self.enterContext(patch.object(cv, "VideoCapture"))

    def test_four_modes(self):
        argv = ["--source", "webcam", "--usb-id", "1b3f:2002"]
        for extra in ([], ["--coat", "--theme", "winter"]):
            with patch.object(sys, "argv", ["mirror.py", *extra, *argv]):
                cfg = mirror.options()
                usb.prepare(cfg)
                self.assertEqual(mirror.source(cfg).selector, "1B3F:2002")
        for cfg in [object_detection.options(argv)[0], staff_face.options(argv)]:
            usb.prepare(cfg)
            self.assertEqual(object_detection.source(cfg).selector, "1B3F:2002")
        self.assertFalse(cfg.staff_demo)
        self.video.assert_not_called()

    def test_unchanged_sources(self):
        for argv, expected in [
            (["--source", "webcam", "--device", "1"], 1),
            (["--source", "simulation"], "rtsp://127.0.0.1:8554/lab"),
        ]:
            cfg = staff_face.options(argv)
            usb.prepare(cfg)
            self.assertEqual(object_detection.source(cfg), expected)
        self.assertEqual(staff_face.options([]).source, "camera")
        self.api.assert_not_called()

    def test_invalid_args_before_capture(self):
        for cfg in (
            staff_face.options(["--usb-id", "1B3F:2002"]),
            settings("--usb-id", "bad"),
            settings("--device", "1"),
        ):
            with self.assertRaises(SystemExit):
                usb.prepare(cfg)
        self.api.assert_not_called()
        self.video.assert_not_called()

    def test_list_no_vision_or_staff_access(self):
        with (
            patch.object(staff_face, "vault", side_effect=AssertionError),
            patch.object(staff_face, "model_bytes", side_effect=AssertionError),
            self.assertRaises(SystemExit) as ex,
        ):
            staff_face.main(["--source", "webcam", "--usb-list"])
        self.assertEqual(ex.exception.code, 0)
        self.assertIn("1B3F:2002  GENERAL - AUDIO", self.output.getvalue())
        self.video.assert_not_called()

    def test_backend_specific_indices(self):
        target = usb.Target("1B3F:2002", "auto", cameras)
        target.open(0)
        self.video.assert_called_with(1, cv.CAP_DSHOW)
        target.open(1)
        self.video.assert_called_with(0, cv.CAP_MSMF)

    def test_force_msmf(self):
        cfg = settings("--usb-backend", "msmf")
        usb.prepare(cfg)
        mirror.source(cfg).open(0)
        self.video.assert_called_once_with(0, cv.CAP_MSMF)

    def test_missing_device_never_opens_builtin(self):
        self.assertIsNone(usb.Target("ABCD:0000", "auto", cameras).open(0))
        self.video.assert_not_called()

    def test_duplicate_device_stops(self):
        reader = mirror.Capture(
            usb.Target("1B3F:2002", "auto", lambda _: [item(0), item(1)])
        )
        reader.run()
        self.assertIn("Multiple matching", self.output.getvalue())
        self.video.assert_not_called()

    def test_hotplug_during_open(self):
        target = usb.Target(
            "1B3F:2002",
            "auto",
            Mock(side_effect=[[item(0)], [item(0, path="device-b")]]),
        )
        with self.assertRaises(usb.SelectionError):
            target.open(0)
        self.video.return_value.release.assert_called_once()
        self.video.return_value.read.assert_not_called()

    def test_first_read_empty_switches_backends(self):
        reader = mirror.Capture(usb.Target("1B3F:2002", "auto", cameras))
        a, b = Mock(), Mock()
        a.read.return_value = (True, None)

        def successful_frame():
            reader.stop.set()
            return True, np.zeros((8, 8, 3), np.uint8)

        b.read.side_effect = successful_frame
        for opened in (a, b):
            opened.get.return_value = 30
        self.video.side_effect = [a, b]
        with patch.object(reader.stop, "wait"):
            reader.run()
        self.assertEqual(
            [c.args for c in self.video.call_args_list],
            [(1, cv.CAP_DSHOW), (0, cv.CAP_MSMF)],
        )
        self.assertEqual(reader.n, 1)
        for opened in (a, b):
            opened.release.assert_called_once()

    def test_probe_uses_real_frame_intervals_and_releases(self):
        reader = Mock(lost=0)
        reader.take.side_effect = [
            (i, i / 20, np.zeros((48, 64, 3), np.uint8)) for i in range(50)
        ]
        self.assertEqual(usb.probe(reader), 0)
        self.assertIn("64 x 48 | 20.0 delivered FPS", self.output.getvalue())
        reader.stop.set.assert_called_once()
        reader.join.assert_called_once()

    def test_probe_empty_source_fails(self):
        reader = Mock()
        reader.is_alive.return_value = False
        self.assertEqual(usb.probe(reader), 2)
        reader.stop.set.assert_called_once()
