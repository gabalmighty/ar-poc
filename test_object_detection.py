"""Offline tests; for fixture checks see WM_TEST_IMAGES in README.md."""

import contextlib
import hashlib
import io
import json
import os
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

import object_detection as app  # isort: skip
import cv2 as cv
import numpy as np

import object_models as models
from object_controls import TOGGLES, Controls
from object_engine import SHAPE, Engine, decode, letterbox
from object_filters import (
    ALL,
    COCO,
    MAX_DRAW,
    PRESETS,
    Detection,
    Settings,
    flip_edges,
    load,
    save,
    select,
    validate,
)
from object_overlay import Overlay, fit


class Network(unittest.TestCase):
    def test_model_integrity_and_offline_reuse(self):
        data = b"fixture"
        with (
            tempfile.TemporaryDirectory() as folder,
            patch.dict(
                models.MODELS, {"nano": (len(data), hashlib.sha256(data).hexdigest())}
            ),
            patch("object_models.urlopen") as fetch,
        ):
            root = Path(folder)
            fetch.return_value = io.BytesIO(data)
            self.assertEqual(models.model_bytes("nano", root), data)
            self.assertEqual(models.model_bytes("nano", root), data)
            fetch.assert_called_once()
            path = root / "yolox_nano.onnx"
            path.write_bytes(b"fixturE")
            with self.assertRaises(ValueError):
                models.model_bytes("nano", root)
            path.unlink()
            fetch.return_value = io.BytesIO(data + b"x")
            with self.assertRaises(ValueError):
                models.model_bytes("nano", root)
            self.assertFalse(path.exists())

    def test_real_installed_models(self):
        cv.setNumThreads(4)
        names = [
            n for n in models.MODELS if (models.DIRECTORY / f"yolox_{n}.onnx").exists()
        ]
        if not names:
            self.skipTest("Run Start-Object.cmd --setup first")
        for name in names:
            with self.subTest(name=name):
                engine = Engine(models.model_bytes(name))
                found, ms = engine.detect(np.zeros((720, 1280, 3), np.uint8), 0.4, 0.45)
                self.assertEqual(found, [])
                self.assertGreater(ms, 0)

    @unittest.skipUnless(os.getenv("WM_TEST_IMAGES"), "Public fixtures not supplied")
    def test_public_images(self):
        folder = Path(os.environ["WM_TEST_IMAGES"])
        for model in models.MODELS:
            if not (models.DIRECTORY / f"yolox_{model}.onnx").is_file():
                self.skipTest("Install both models for the comparison")
            engine = Engine(models.model_bytes(model))
            for filename, digest, required in (
                (
                    "wm-dog.jpg",
                    "5a9522051c3cec2bbd2f6323fccba32e8fbf3ddcc2b3e2fd46b04c720bc6f866",
                    {"bicycle", "dog"},
                ),
                (
                    "wm-pose.jpg",
                    "c8a830ed683c0276d713dd5aeda28f415f10cd6291972084a40d0d8b934ed62b",
                    {"person"},
                ),
            ):
                with self.subTest(model=model, file=filename):
                    data = (folder / filename).read_bytes()
                    self.assertEqual(hashlib.sha256(data).hexdigest(), digest)
                    frame = cv.imdecode(np.frombuffer(data, np.uint8), cv.IMREAD_COLOR)
                    found, _ = engine.detect(frame, 0.4, 0.45)
                    self.assertTrue(required <= {d.name for d in found})
                    if filename == "wm-pose.jpg":
                        person = next(d for d in found if d.name == "person")
                        self.assertGreater(person.score, 0.85)
                        np.testing.assert_allclose(
                            person.box, (250, 235, 760, 650), atol=24
                        )

    def test_letterbox_bgr_and_orientation(self):
        buffer = np.empty((416, 416, 3), np.uint8)
        for h, w in ((200, 400), (400, 200)):
            f = np.full((h, w, 3), (3, 91, 245), np.uint8)
            self.assertEqual(letterbox(f, buffer), 1.04)
            np.testing.assert_array_equal(buffer[0, 0], [3, 91, 245])
            np.testing.assert_array_equal(buffer[207, 207], [3, 91, 245])
            self.assertTrue(
                (buffer[208 if h < w else 0, 208 if w < h else 0] == 114).all()
            )

    def test_grid_confidence_and_inverse_scale(self):
        for index, stride in ((53, 8), (2704 + 27, 16), (3380 + 14, 32)):
            out = np.zeros(SHAPE, np.float32)
            out[0, index, :6] = [0.5, 0.25, np.log(2), 0, 0.8, 0.5]
            (d,) = decode(out, 832, 416, 0.5, 0.4, 0.45)
            self.assertAlmostEqual(d.score, 0.4)
            np.testing.assert_allclose(d.box, np.array([1, 1.5, 5, 3.5]) * stride)
            self.assertFalse(decode(out, 832, 416, 0.5, 0.41, 0.45))

    def test_nms_same_and_different_classes(self):
        out = np.zeros(SHAPE, np.float32)
        for i in range(3):
            out[0, i, :5] = [3 - i, 4, 1, 1, 1]
            out[0, i, 5 + (i == 2)] = 1 - i * 0.1
        result = decode(out, 416, 416, 1, 0.4, 0.45)
        self.assertEqual([d.name for d in result], ["person", "bicycle"])
        self.assertEqual(result[0].score, 1)

    def test_clipping_after_nms(self):
        out = np.zeros(SHAPE, np.float32)
        out[0, 0, :6] = [0, 0, 0, 0, 1, 1]
        out[0, 1, :6] = [0, 1, 0, 0, 1, 1]
        out[0, 2, :6] = [0, 10, 0, 0, 1, 1]
        first, second = decode(out, 10, 10, 1, 0.4, 0.45)
        self.assertEqual(first.box, (0, 0, 4, 4))
        self.assertEqual(first.area(10, 10), 0.16)
        self.assertEqual(second.box, (4, 4, 10, 10))

    def test_invalid_and_empty(self):
        out = np.zeros(SHAPE, np.float32)
        self.assertFalse(decode(out, 416, 416, 1, 0.4, 0.45))
        with self.assertRaises(ValueError):
            decode(out[:, :-1], 416, 416, 1, 0.4, 0.45)
        out[0, :6, :6] = [1, 1, 1, 1, 1, 1]
        for i, val in enumerate((np.nan, np.inf, -np.inf, 120.0, 1.1, np.inf)):
            out[0, i, i] = val
        self.assertFalse(decode(out, 416, 416, 1, 0.4, 0.45))


class Filters(unittest.TestCase):
    items = (
        Detection("dog", 0.99, (5, 5, 10, 10)),
        Detection("person", 0.8, (0, 0, 10, 20)),
        Detection("person", 0.7, (40, 0, 70, 50)),
        Detection("bottle", 0.9, (80, 0, 90, 10)),
    )

    def test_mapping_presets_aliases(self):
        self.assertEqual(len(set(COCO)), 80)
        self.assertEqual(
            (COCO[0], COCO[26], COCO[39], COCO[67], COCO[79]),
            ("person", "handbag", "bottle", "cell phone", "toothbrush"),
        )
        self.assertEqual(
            set(PRESETS["Belongings"]),
            {"backpack", "umbrella", "handbag", "tie", "suitcase"},
        )
        self.assertEqual(
            set(PRESETS["Electronics"]),
            {"tv", "laptop", "cell phone", "mouse", "keyboard", "remote"},
        )
        _, s = app.options(["--classes", "human, people,cellphone,Mobile,television"])
        self.assertEqual(s.classes, ("person", "cell phone", "tv"))
        for i, group in enumerate(PRESETS.values(), 1):
            c = Controls(Settings())
            c.key(str(i))
            self.assertEqual(c.s.classes, group)

    def test_thresholds(self):
        s = Settings()
        self.assertEqual(
            [s.size_of(a) for a in (0, 0.01999, 0.02, 0.14999, 0.15, 1)],
            ["small", "small", "medium", "medium", "large", "large"],
        )
        result = select(self.items, 100, 100, Settings(size=("medium", "large")))
        self.assertEqual(result.counts, {"person": 2})
        self.assertEqual(result.shown[0][1:], (0.02, "medium"))

    def test_postfilter_priority_and_limit(self):
        s = Settings(
            classes=("person", "bottle"), size=("medium", "large"), max_objects=1
        )
        for sort, score in (("largest", 0.7), ("smallest", 0.8), ("confidence", 0.8)):
            result = select(self.items, 100, 100, replace(s, sort=sort))
            self.assertEqual(
                (result.detected, result.counts, len(result.shown)),
                (4, {"person": 2}, 1),
            )
            self.assertEqual(result.shown[0][0].score, score)
        for limit in (0, 1, 3, 4, 5, 10, 20, 50):
            result = select(self.items * 60, 100, 100, Settings(max_objects=limit))
            self.assertEqual(len(result.shown), limit or MAX_DRAW)
            self.assertEqual(result.counts.total(), 240)
        self.assertEqual(select([], 100, 100, s).counts.total(), 0)

    def test_roi_on_center_preserves_size(self):
        s = Settings(roi=(0.55, 0.25, 0.6, 0.3))
        result = select(self.items, 100, 100, s)
        self.assertEqual(result.counts, {"person": 1})
        self.assertEqual(result.shown[0][1:], (0.15, "large"))
        self.assertEqual(flip_edges(self.items[2].box, 100), (30, 0, 60, 50))

    def test_portrait_and_mouse_in_resized_mirrored_view(self):
        frame = np.zeros((1080, 1920, 3), np.uint8)
        crop = app.active(frame, True)
        self.assertEqual(crop.shape, (1080, 608, 3))
        self.assertTrue(np.shares_memory(frame, crop))
        c = Controls(Settings(mirror=True))
        c.viewport = fit(600, 1000, (1000, 500))
        self.assertEqual(c.viewport, (350, 0, 300, 500))
        c.mouse(cv.EVENT_LBUTTONDOWN, 410, 100, 0, None)
        c.mouse(cv.EVENT_LBUTTONUP, 470, 450, 0, None)
        np.testing.assert_allclose(c.s.roi, (0.6, 0.2, 0.8, 0.9))
        c.key("V")
        roi = c.s.roi
        c.key("R")
        self.assertIsNone(c.s.roi)
        c.key("r")
        self.assertEqual(c.s.roi, roi)
        c.mouse(cv.EVENT_RBUTTONDOWN, 0, 0, 0, None)
        self.assertIsNone(c.previous_roi)

    def test_configuration_and_persistence(self):
        for bad in (
            {"size": ["tiny"]},
            {"classes": ["bag"]},
            {"classes": "person"},
            {"max_objects": True},
            {"max_objects": -1},
            {"nms": 1.01},
            {"confidence": float("nan")},
            {"small_threshold": 0.15},
            {"large_threshold": 1},
            {"show_size": 1},
            {"roi": [0, 0, 1, 0]},
            {"roi": [0, 0, 2, 1]},
            {"model": "other"},
            {"sort": "slow"},
        ):
            with self.assertRaises(ValueError):
                validate(Settings(**bad))
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "prefs.json"
            self.assertEqual(load(path), Settings())
            for raw in ("{", "[]", '{"password":"private"}', '{"size":false}'):
                path.write_text(raw)
                self.assertEqual(load(path), Settings())
            s = Settings(
                classes=("person", "bottle"), roi=(0, 0.1, 0.5, 1), confidence=0.65
            )
            s.password = "private"
            save(s, path)
            self.assertNotIn("private", path.read_text())
            self.assertEqual(load(path), s)
            with patch("object_detection.load", return_value=load(path)):
                _, parsed = app.options(["--confidence", ".7", "--display", "debug"])
                self.assertEqual(
                    parsed, replace(s, confidence=0.7, show_diagnostics=True)
                )


class Operation(unittest.TestCase):
    def test_camera_address(self):
        for text in (
            "192.168.0.200",
            "http://192.168.0.200",
            "https://192.168.0.200",
            "http://192.168.0.200/doc/index.html",
            "https://192.168.0.200:8443/",
        ):
            self.assertEqual(app.address(text), "192.168.0.200")
        for text in (
            "8.8.8.8",
            "127.0.0.1",
            "10.0.0.256",
            "172.32.1.1",
            "10.0.0.01",
            "http://user:pass@192.168.1.1",
            "https://1.1.1.1@10.0.0.1",
            "http://localhost",
            "10.0.0.2:554",
            "http://10.0.0.2:65536",
            "rtsp://10.0.0.1",
            "http://10.0.0.1//other",
            "https://10.0.0.1/?a=b",
            "http://10.0.0.1\\@other",
        ):
            with self.assertRaises(ValueError, msg=text):
                app.address(text)

    def test_hidden_credentials_and_validation_order(self):
        a, _ = app.options(["--channel", "102"])
        with (
            patch("sys.stdin.isatty", return_value=True),
            patch("getpass.getpass", return_value="a@:/ %?#") as pwd,
        ):
            with (
                patch("builtins.input", return_value="example.com") as prompt,
                self.assertRaises(SystemExit),
            ):
                app.source(a)
            prompt.assert_called_once()
            pwd.assert_not_called()
            with patch("builtins.input", side_effect=["http://10.1.2.3:80/doc", "a@b"]):
                self.assertEqual(
                    app.source(a),
                    "rtsp://a%40b:a%40%3A%2F%20%25%3F%23@10.1.2.3:554/Streaming/Channels/102",
                )

    def test_decoder_redaction(self):
        src = "rtsp://secret:neverprint@10.1.1.1"
        cap = app.mirror.Capture(src)
        out = io.StringIO()
        with (
            patch.object(cv, "VideoCapture", side_effect=cv.error(src)),
            patch.object(cap.stop, "wait"),
            contextlib.redirect_stdout(out),
        ):
            cap.run()
        self.assertEqual(cap.lost, 3)
        for token in ("secret", "neverprint", "rtsp", "10.1.1.1"):
            self.assertNotIn(token, out.getvalue())

    def test_controls(self):
        c = Controls(Settings())
        for key, (attr, _) in TOGGLES.items():
            before = getattr(c.s, attr)
            c.key(key.upper())
            self.assertNotEqual(getattr(c.s, attr), before)
            c.key(key)
            self.assertEqual(getattr(c.s, attr), before)
        for key in "91]]]13\r":
            c.key(key)
        self.assertEqual(c.s.classes, ("person", "backpack", "handbag"))
        for key, size in zip("sMLA", ("small", "medium", "large", "all"), strict=True):
            c.key(key)
            self.assertEqual(c.s.size, (size,))
        for key in "+=-u":
            c.key(key)
        self.assertEqual(c.s.max_objects, 0)
        c.key("U")
        self.assertEqual(c.s.max_objects, 21)
        c.key("P")
        self.assertEqual(c.s.sort, "largest")
        c.key("]")
        self.assertEqual(c.s.confidence, 0.45)
        for key in "[" * 30:
            c.key(key)
        self.assertEqual(c.s.confidence, 0.01)
        c.key("0")
        self.assertEqual(c.s.classes, ALL)
        c.key("f")
        self.assertTrue(c.fullscreen)
        c.key("H")
        self.assertTrue(c.key("\x1b"))
        self.assertFalse(c.key("\x1b"))
        self.assertFalse(c.key("Q"))
        c.key("B")
        c.key("X")
        with patch("object_controls.save") as save_mock:
            c.key("W")
            save_mock.assert_called_once_with(Settings())

    def test_render_on_bright_dark_and_portrait(self):
        c = Controls(Settings(show_size=True, mirror=True))
        for w, h in ((1280, 720), (1920, 1080), (450, 800)):
            for bg in (0, 255):
                f = np.full((h, w, 3), bg, np.uint8)
                result = select([Detection("person", 0.9, (0, 0, w / 2, h))], w, h, c.s)
                image = Overlay(f, (w, h), c).render(result, [])
                self.assertEqual(image.shape, (h, w, 3))
                self.assertGreater(np.ptp(image[-24:]), 90)
                self.assertNotEqual(int(image[h // 2, w // 2, 0]), bg)

    def test_benchmark_boundaries_and_numeric_only_export(self):
        m = app.Metrics(2)
        for t, seq in ((0, 0), (3, 50), (4, 55)):
            self.assertFalse(m.add(t, seq, 12, 3, 20, 21, 2))
        self.assertTrue(m.add(5, 60, 12, 3, 30, 31, 4))
        data = m.aggregate()
        self.assertEqual(
            (data["skipped"], data["decoded_fps"], data["processed_fps"]), (8, 5, 1)
        )
        self.assertEqual(data["processing_p50_ms"], 25)
        self.assertEqual(data["mean_matching"], 3)
        self.assertTrue(
            all(type(v) in (int, float) for v in json.loads(json.dumps(data)).values())
        )


if __name__ == "__main__":
    unittest.main()
