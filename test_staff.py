"""Offline acceptance checks. No video source, real gallery or live HRIS."""

import contextlib
import hashlib
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
import uuid
from datetime import timedelta
from pathlib import Path
from unittest.mock import Mock, patch

import staff_face as app  # isort: skip
import cv2 as cv
import numpy as np

import staff_store as storage
import staff_vision as v
from object_filters import Detection
from staff_display import Display, Meter, arrow
from staff_lane import Lane, associate

A = v.Match("CHECKING", "DEV_A", 0.76)
B = v.Match("CHECKING", "DEV_B", 0.83)
U = v.Match("UNKNOWN")
ONE, TWO, THREE = np.eye(128, dtype=np.float32)[:3]


def photos(vector):
    return [(vector, angle, str(i)) for i, angle in enumerate((0, -0.23, 0.19))]


def gallery():
    return {
        "DEV_A": {
            "poses": [ONE.tolist()] * 3,
            "hashes": ["0", "1", "2"],
            "employee": None,
        }
    }


class Tracking(unittest.TestCase):
    def setUp(self):
        self.cfg = app.options(["--staff-demo"])
        self.lane = Lane(self.cfg)
        self.seq = 0
        self.events = []

    def frame(self, positions, matches, repeat=False):
        bodies = [(x - 0.1, y - 0.21, x + 0.1, y + 0.21) for x, y in positions]
        faces = [
            (x - 0.045, y - 0.19, x + 0.045, y - 0.08)
            for x, y in positions[: len(matches)]
        ]
        self.seq += not repeat
        accepted, named = self.lane.step(
            self.seq, self.seq * 0.1, bodies, faces, matches
        )
        self.events.extend(named)
        return accepted

    def single(self, y, match=A, repeat=False):
        return self.frame([(0.5, y)], [match], repeat)

    def test_loiter_jitter_then_in_out_in(self):
        for y in [0.47] * 5 + [
            0.57,
            0.57,
            0.63,
            0.63,
            0.58,
            0.61,
            0.635,
            0.6,
            0.59,
            0.54,
        ]:
            self.single(y)
        self.assertFalse(self.events or self.lane.counts)
        for y in [0.60, 0.67, 0.69, 0.71, 0.56, 0.54, 0.59, 0.67, 0.69]:
            self.single(y)
        self.assertEqual([e[2] for e in self.events], ["IN", "OUT", "IN"])
        self.assertEqual(len({e[0] for e in self.events}), 3)
        self.assertEqual(self.lane.distinct, {"DEV_A"})

    def test_two_opposite_crossings_and_back_facing(self):
        for y in [0.47, 0.49, 0.53, 0.58, 0.66, 0.70]:
            self.frame([(0.2, y), (0.8, 1.2 - y)], [A])
        self.assertEqual(self.lane.counts, {"IN": 1, "OUT": 1})
        self.assertEqual([e[1:] for e in self.events], [("DEV_A", "IN")])

    def test_no_retroactive_event_even_when_next_frame_agrees(self):
        for y, match in [
            (0.48, U),
            (0.5, U),
            (0.54, A),
            (0.66, A),
            (0.68, A),
            (0.7, A),
        ]:
            self.single(y, match)
        self.assertEqual(self.lane.counts, {"IN": 1})
        self.assertFalse(self.events)

    def test_repeat_conflict_and_missing_evidence(self):
        self.single(0.51)
        for _ in range(6):
            self.assertFalse(self.single(0.51, repeat=True))
        self.assertFalse(self.single(0.51))
        self.assertTrue(self.single(0.51))
        for m in [B, U, A, A, v.Match("LOW QUALITY"), A, v.Match("UNCERTAIN")]:
            self.assertFalse(self.single(0.51, m))
        for _ in range(3):
            self.seq += 5
            self.assertFalse(self.single(0.51))

    def test_lost_reconnect_long_pause_and_ambiguous_track(self):
        for reason in ["missing", "reconnect", "pause", "split"]:
            self.lane.reset()
            for _ in range(4):
                self.single(0.54)
            if reason == "missing":
                self.frame([], [])
            if reason == "reconnect":
                self.lane.disconnect()
            if reason == "pause":
                self.seq += 10
            if reason == "split":
                self.frame([(0.49, 0.6), (0.51, 0.6)], [A, B])
            self.assertFalse(self.single(0.65))
            self.single(0.67)
            self.assertFalse(self.lane.counts)

    def test_one_identity_not_on_two_people(self):
        for y in [0.5, 0.52, 0.54, 0.65, 0.68]:
            self.assertFalse(self.frame([(0.25, y), (0.75, y)], [A, A]))
        self.assertEqual(self.lane.counts, {"IN": 2})
        self.assertFalse(self.events)

    def test_ambiguous_pairs_and_lower_torso(self):
        body = (0, 0, 0.6, 1)
        face = (0.3, 0.1, 0.45, 0.2)
        self.assertFalse(associate([body, (0.2, 0, 0.8, 1)], [face]))
        self.assertFalse(associate([body], [face, (0.1, 0.1, 0.2, 0.2)]))
        self.assertFalse(associate([body], [(0.1, 0.6, 0.3, 0.7)]))

    def test_mirror_vertical_reverse_line_reset(self):
        self.cfg.vertical = True
        ui = Display(self.cfg)
        for x in [0.5, 0.52, 0.55]:
            self.frame([(x, 0.5)], [A])
        ui.key("V", self.lane)
        p, _, a, b = arrow(self.cfg, ui.mirror, 1000, 500)
        self.assertEqual(p[0], 400)
        self.assertLess(b[0], a[0])
        for x in [0.60, 0.66, 0.67]:
            self.frame([(x, 0.5)], [A])
        self.assertEqual(self.lane.counts, {"IN": 1})
        ui.key("I", self.lane)
        self.assertFalse(self.lane.tracks)
        for x in [0.66, 0.65, 0.60, 0.55, 0.54]:
            self.frame([(x, 0.5)], [A])
        self.assertEqual(self.lane.counts, {"IN": 2})
        for k in "L[T]LRx":
            ui.key(k, self.lane)
        self.assertTrue(self.lane.counts)
        self.assertFalse(self.lane.tracks)
        ui.key("R", self.lane)
        ui.key("Y", self.lane)
        self.assertFalse(self.lane.distinct or self.lane.counts)


class Recognition(unittest.TestCase):
    def setUp(self):
        self.cfg = app.options([])

    def test_one_gallery_unknown_tie_and_centroid(self):
        refs = v.means(gallery())
        self.assertEqual(v.identify(ONE, refs, self.cfg).identity, "DEV_A")
        self.assertEqual(v.identify(TWO, refs, self.cfg), U)
        self.assertEqual(v.identify(ONE, {}, self.cfg), U)
        refs["DEV_B"] = v.unit(ONE + 0.08 * TWO)
        self.assertEqual(v.identify(ONE, refs, self.cfg), v.Match("UNCERTAIN"))
        with self.assertRaises(v.LabError):
            v.unit(ONE * np.nan)

    def test_filename_sets_and_rejections(self):
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp)
            for name in ("dev_a_FRONT.JPG", "DEV_A_left.Png", "DEV_A_Right.JpEg"):
                (folder / name).touch()
            self.assertEqual(set(v.groups(folder)), {"DEV_A"})
            for bad in [
                "DEV_A_front.png",
                "DEV_B_front.jpg",
                "DEV A_LEFT.jpg",
                "x.jpg",
                "_FRONT.png",
            ]:
                (folder / bad).touch()
                with self.assertRaises(v.LabError):
                    v.groups(folder)
                (folder / bad).unlink()
        for bad in ["a..b", "A__B", "a-b", "123", "ß", "unknown", "a/b", "A" * 25]:
            with self.assertRaises(v.LabError):
                v.code(bad)

    def test_malformed_zero_multiple_and_quality(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "DEV_A_FRONT.jpg"
            path.write_bytes(b"corrupt")
            stub = Mock()
            with self.assertRaises(v.LabError):
                v.Vision.photo(stub, path)
            cv.imwrite(str(path), np.zeros((160, 160, 3), np.uint8))
            for n in [0, 2]:
                stub.rows.return_value = [None] * n
                with self.assertRaisesRegex(v.LabError, f"Detected {n}"):
                    v.Vision.photo(stub, path)
        row = np.array(
            [10, 10, 120, 130, 40, 50, 100, 50, 70, 80, 48, 109, 92, 109, 0.97]
        )
        for shade, reason in [(15, "Underexposed"), (135, "Blur")]:
            with self.assertRaisesRegex(v.LabError, reason):
                v.quality(np.full((160, 160, 3), shade, np.uint8), row, self.cfg)
        frame = np.random.default_rng(3).integers(0, 255, (160, 160, 3), dtype=np.uint8)
        self.assertAlmostEqual(v.quality(frame, row, self.cfg), 0)
        for index, value, reason in [
            (2, 12, "small"),
            (6, 41, "landmarks"),
            (14, 0.67, "landmarks"),
        ]:
            bad = row.copy()
            bad[index] = value
            with self.assertRaisesRegex(v.LabError, reason):
                v.quality(frame, bad, self.cfg)

    def test_conflicting_batch_replacement_and_duplicate_poses(self):
        stub = Mock()
        files = dict.fromkeys(v.POSES)
        stub.photo.side_effect = photos(ONE)
        old = v.prepare({"DEV_A": files}, {}, stub)
        for name, probes in [
            ("DEV_B", photos(ONE)),
            ("DEV_A", photos(TWO)),
            ("DEV_A", photos(ONE)[:2] + photos(TWO)[2:]),
            ("DEV_A", photos(ONE)[:1] * 3),
        ]:
            stub.photo.side_effect = probes
            with self.assertRaises(v.LabError):
                v.prepare({name: files}, old, stub)
        self.assertEqual(list(old), ["DEV_A"])
        np.testing.assert_allclose(v.means(old)["DEV_A"], ONE)

    def test_calibration_denominators_and_leakage(self):
        stub = Mock(cfg=self.cfg)
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            for session in ("calibration", "evaluation"):
                for group in ("DEV_A", "UNKNOWN"):
                    path = root / session / group
                    path.mkdir(parents=True)
                    (path / "probe.jpg").touch()
            stub.photo.side_effect = lambda path, seen: (ONE, 0, str(path))
            stats = v.evaluate(root, gallery(), stub)
            for report in stats.values():
                self.assertEqual(
                    (report["FPIR"], report["enrolled"], report["missed"]), (1, 1, 0)
                )
            frame = np.zeros((160, 160, 3), np.uint8)
            for path in root.rglob("probe.jpg"):
                cv.imwrite(str(path), frame)
            stub.rows.return_value = []
            stub.photo.side_effect = lambda path, seen: v.Vision.photo(stub, path, seen)
            with self.assertRaisesRegex(v.ReusedProbe, "Duplicate"):
                v.evaluate(root, gallery(), stub)
            with self.assertRaises(v.ReusedProbe):
                v.Vision.photo(stub, path, {hashlib.sha256(frame).hexdigest()})

    def test_corrupt_model_atomic_install(self):
        with tempfile.TemporaryDirectory() as temp, patch.object(v, "urlopen") as fetch:
            path = Path(temp) / "model"
            fetch.return_value = io.BytesIO(b"wrong")
            with self.assertRaises(v.LabError):
                v.weight(path, v.SFACE)
            self.assertFalse(path.exists())
            path.write_bytes(b"wrong")
            with self.assertRaises(v.LabError):
                v.weight(path, v.SFACE)
            fetch.assert_called_once()

    def test_real_models(self):
        paths = [
            v.ROOT / name
            for name in ("models/yolox_nano.onnx", "models/sface.onnx", "yunet.onnx")
        ]
        if not all(p.exists() for p in paths):
            self.skipTest("Provision --setup --staff-demo first")
        with patch.object(v, "urlopen", side_effect=AssertionError):
            vision = v.Vision(self.cfg)
            detector = app.Engine(app.model_bytes("nano"))
            frame = np.zeros((480, 640, 3), np.uint8)
            self.assertEqual(
                app.analyze(frame, detector, vision, {}, self.cfg),
                ([], [], [], [], False),
            )

    @unittest.skipUnless(
        os.getenv("WM_TEST_IMAGES"), "Optional approved MediaPipe pose fixture"
    )
    def test_public_pose_inference_no_enrollment(self):
        data = (Path(os.environ["WM_TEST_IMAGES"]) / "wm-pose.jpg").read_bytes()
        self.assertEqual(
            hashlib.sha256(data).hexdigest(),
            "c8a830ed683c0276d713dd5aeda28f415f10cd6291972084a40d0d8b934ed62b",
        )
        frame = cv.imdecode(np.frombuffer(data, np.uint8), cv.IMREAD_COLOR)
        vision = v.Vision(self.cfg)
        (row,) = vision.rows(frame)
        feature = vision.feature(frame, row)
        self.assertAlmostEqual(np.linalg.norm(feature), 1, places=5)
        result = app.analyze(
            frame, app.Engine(app.model_bytes("nano")), vision, {}, self.cfg
        )
        self.assertEqual(
            (len(result[0]), len(result[1]), result[2][0].state), (1, 1, "LOW QUALITY")
        )


@unittest.skipUnless(os.name == "nt", "Windows DPAPI")
class Protection(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.enterContext(patch.dict(os.environ, LOCALAPPDATA=self.temp.name))

    def test_replace_dry_run_cancel_revoke_and_dpapi(self):
        with storage.vault() as store, patch.object(app, "Vision") as vision:
            folder = Path(self.temp.name)
            for pose in v.POSES:
                (folder / f"DEV_A_{pose}.jpg").touch()
            args = ["--enroll", str(folder)]
            vision.return_value.photo.side_effect = photos(ONE)
            app.manage(app.options(args + ["--dry-run"]), store)
            self.assertFalse(store.gallery())
            vision.return_value.photo.side_effect = photos(ONE)
            app.manage(app.options(args), store)
            before = store.gallery()
            with (
                patch("sys.stdin.isatty", return_value=True),
                patch("builtins.input", return_value="no"),
            ):
                vision.return_value.photo.side_effect = photos(ONE)
                with self.assertRaisesRegex(v.LabError, "Cancelled"):
                    app.manage(app.options(args), store)
            vision.return_value.photo.side_effect = photos(TWO)
            with self.assertRaises(v.LabError):
                app.manage(app.options(args), store)
            self.assertEqual(store.gallery(), before)
            store.map_employee("DEV_A", "TEST_X")
            self.assertEqual(store.gallery()["DEV_A"]["employee"], "TEST_X")
            with (
                patch.object(storage, "protect", side_effect=v.LabError("DPAPI")),
                self.assertRaises(v.LabError),
            ):
                store.save({})
            self.assertTrue(store.gallery())
            app.manage(app.options(["--remove", "dev_a"]), store)
            self.assertFalse(store.gallery())
            self.assertEqual(len(list(folder.glob("*.jpg"))), 3)

    def test_restart_clock_retry_history_replay_and_expiry(self):
        key = str(uuid.uuid4())
        now = storage.utc()
        with storage.vault() as store:
            store.save(gallery())
            first = store.record(key, "DEV_A", "OUT", now, "WEBCAM", "demo")
            self.assertEqual(store.pending(), 1)
        db = next(Path(self.temp.name).rglob("*.sqlite"))
        for term in [b"DEV_A", b"WEBCAM", b"poses", b"PENDING"]:
            self.assertNotIn(term, db.read_bytes())
        with storage.vault() as store:
            earlier = now - timedelta(hours=1)
            self.assertEqual(
                store.record(key, "DEV_A", "OUT", earlier, "WEBCAM", "demo"), first
            )
            store.record(str(uuid.uuid4()), "DEV_A", "IN", earlier, "WEBCAM", "demo")
            self.assertEqual(store.pending(), 2)
            for action in ("approve", "reject", "correct"):
                store.review(first["event_id"], action, "DEV_A", "IN")
            original, history = next(store.entries())
            self.assertEqual((original, len(history), store.pending()), (first, 3, 2))
            self.assertEqual(history[-1]["direction"], "IN")
            self.assertEqual(store.replay(), 2)
            self.assertEqual(store.replay(), 0)
            payload = storage.mock_payload(
                dict(first, vector=[1], score=1, address="secret")
            )
            self.assertEqual(payload, first)
            with patch.object(storage, "utc", return_value=now + timedelta(days=8)):
                store.expire()
            for table in ["events", "mock", "history"]:
                self.assertFalse(store.db.execute(f"SELECT * FROM {table}").fetchall())
            self.assertTrue(store.gallery())
            with patch.object(storage, "utc", return_value=now + timedelta(days=31)):
                self.assertTrue(store.expire())
            self.assertFalse(store.gallery())


class Operation(unittest.TestCase):
    def test_cli_camera_prompts_visible_before_decoder_suppression(self):
        # Exercise __main__ in a separate process: the Windows console may
        # deliver input() prompts on the same descriptor as native errors.
        probe = """
import builtins, getpass, os, runpy, sys
import object_detection as video
import object_engine, object_models
from unittest.mock import Mock

def prompt(message):
    os.write(2, message.encode())
    return next(answers)

def capture(source):
    print("synthetic capture reached")
    os.write(2, b"discard backend details")
    raise RuntimeError("simulated decoder failure")

answers = iter(["192.168.1.10", "operator", "dummy-password"])
sys.stdin.isatty = lambda: True
builtins.input = getpass.getpass = prompt
video.mirror.Capture = capture
object_engine.Engine = object_models.model_bytes = Mock()
sys.argv = ["staff_face.py", "--source", "camera"]
runpy.run_path("staff_face.py", run_name="__main__")
"""
        result = subprocess.run(
            [sys.executable, "-c", probe],
            cwd=v.ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(result.returncode, 1)
        self.assertIn("synthetic capture reached", result.stdout)
        self.assertIn("Camera private IPv4", result.stderr)
        self.assertIn("username:", result.stderr)
        self.assertIn("password (hidden):", result.stderr)
        self.assertNotIn("discard backend details", result.stderr)
        self.assertNotIn("dummy-password", result.stdout + result.stderr)

    def test_pipeline_freshness_and_crossing_to_vault_boundary(self):
        """Black-box video loop with manufactured sensors and a known crossing."""
        cfg = app.options(["--source", "webcam", "--staff-demo"])
        store = Mock()
        store.gallery.return_value = gallery()
        store.pending.return_value = 0
        camera = Mock(lost=0)
        camera.is_alive.return_value = True
        raw = np.random.default_rng(9).integers(0, 255, (420, 400, 3), dtype=np.uint8)
        ys = iter([0.48, 0.51, 0.54, 0.6, 0.66, 0.68])
        detector, vision = Mock(), Mock()

        def detect(frame, confidence, nms):
            y = next(ys)
            top = int(y * 420) - 127
            vision.rows.return_value = [
                np.array(
                    [
                        110,
                        top + 5,
                        120,
                        130,
                        140,
                        top + 45,
                        200,
                        top + 45,
                        170,
                        top + 75,
                        148,
                        top + 100,
                        192,
                        top + 100,
                        0.97,
                    ]
                )
            ]
            return [Detection("person", 0.97, (50, top, 350, top + 254))], 1

        detector.detect.side_effect = detect
        vision.feature.return_value = ONE
        frames = [np.roll(raw, i, axis=1) for i in (0, 1, 1, 1, 2, 3, 4, 5)]

        def take():
            return 9 - len(frames), app.perf_counter(), frames.pop(0)

        camera.take.side_effect = take
        for attr in ("namedWindow", "resizeWindow", "imshow", "destroyAllWindows"):
            self.enterContext(patch.object(cv, attr))
        self.enterContext(
            patch.object(app.video.mirror, "Capture", return_value=camera)
        )
        self.enterContext(patch.object(cv, "getWindowProperty", return_value=1))
        self.enterContext(
            patch.object(
                cv,
                "pollKey",
                side_effect=lambda: (
                    -1 if frames or not store.record.called else ord("q")
                ),
            )
        )
        app.run(cfg, detector, store, vision)
        self.assertEqual(detector.detect.call_count, 6)
        store.record.assert_called_once()
        self.assertEqual(store.record.call_args.args[1:3], ("DEV_A", "IN"))

    def test_no_camera_or_models_for_management(self):
        with (
            patch.object(app, "vault"),
            patch.object(app, "Vision", side_effect=AssertionError),
            patch.object(app, "model_bytes", side_effect=AssertionError),
            patch.object(app.video, "source", side_effect=AssertionError),
        ):
            for argv in [
                ["--list-enrolled"],
                ["--remove", "DEV_A"],
                ["--review"],
                ["--replay"],
            ]:
                self.assertEqual(app.main(argv), 0)

    def test_counts_only_no_staff_files_or_processing(self):
        with (
            patch.object(app, "vault", side_effect=AssertionError),
            patch.object(app, "Vision", side_effect=AssertionError),
            patch.object(app, "model_bytes"),
            patch.object(app, "Engine"),
            patch.object(app, "run", return_value=0) as run,
        ):
            app.main(["--source", "webcam"])
            self.assertEqual(run.call_args.args[-2:], (None, None))
        cfg = app.options([])
        ui = Display(cfg)
        lane = Lane(cfg)
        for k in "NCFBDHKV":
            ui.key(k, lane)
        self.assertFalse(ui.codes or ui.scores or cfg.staff_demo)
        detector = Mock()
        detector.detect.return_value = (
            [Detection("person", 0.8, (0, 0, 100, 160))] * 21
            + [Detection("dog", 0.9, (0, 0, 20, 20))],
            1,
        )
        result = app.analyze(np.zeros((180, 320, 3), np.uint8), detector, None, {}, cfg)
        self.assertEqual(len(result[0]), 21)
        self.assertEqual(result[1:], ([], [], [], False))

    def test_privacy_no_name_or_similarity(self):
        cfg = app.options(["--staff-demo", "--privacy"])
        ui = Display(cfg)
        lane = Lane(cfg)
        with patch("staff_display.label") as write:
            ui.render(
                np.zeros((480, 640, 3), np.uint8),
                lane,
                [(0, 0, 1, 1)],
                [(0.3, 0.1, 0.6, 0.45)],
                [A],
                [0.97],
                {0: "DEV_A"},
                Meter(None),
            )
            lines = [call.args[1] for call in write.call_args_list]
        self.assertIn("MATCHED", lines)
        self.assertNotIn("DEV_A", str(lines))
        self.assertNotIn("SIM ", str(lines))

    def test_webcam_sources_and_backend_retry(self):
        with patch("builtins.input", side_effect=AssertionError):
            for i in [0, 1]:
                argv = ["--source", "webcam", "--device", str(i)]
                self.assertEqual(app.video.source(app.options(argv)), i)
                self.assertEqual(app.video.source(app.video.options(argv)[0]), i)
                for coat in [[], ["--coat", "--theme", "winter"]]:
                    with patch("sys.argv", ["mirror", *coat, *argv]):
                        self.assertEqual(
                            app.video.mirror.source(app.video.mirror.options()), i
                        )
        capture = app.video.mirror.Capture(1)
        with (
            patch.object(
                cv, "VideoCapture", side_effect=cv.error("sensitive")
            ) as open_cam,
            patch.object(capture.stop, "wait"),
            contextlib.redirect_stdout(io.StringIO()) as out,
        ):
            capture.run()
        self.assertNotIn("sensitive", out.getvalue())
        self.assertTrue(all(c.args[0] == 1 for c in open_cam.call_args_list))
        if os.name == "nt":
            self.assertEqual(
                [c.args[1] for c in open_cam.call_args_list],
                [cv.CAP_ANY, cv.CAP_DSHOW, cv.CAP_MSMF],
            )

    def test_argument_redaction_and_source_defaults(self):
        with (
            self.assertRaises(SystemExit),
            contextlib.redirect_stdout(io.StringIO()) as out,
        ):
            app.options(["--source", "rtsp://secret@10.0.0.1"])
        self.assertNotIn("secret", out.getvalue())
        a = app.options([])
        self.assertEqual(
            (a.source, a.device, a.port, a.channel), ("camera", 0, 554, "101")
        )
        self.assertEqual(
            app.video.source(app.options(["--source", "simulation"])),
            "rtsp://127.0.0.1:8554/lab",
        )

    def test_same_frame_roi_and_benchmark(self):
        cfg = app.options(["--staff-demo", "--roi", ".25,0,.75,.8"])
        raw = np.random.default_rng(7).integers(0, 255, (400, 400, 3), dtype=np.uint8)
        vision, detector = Mock(), Mock()
        detector.detect.return_value = (
            [Detection("person", 0.95, (50, 0, 350, 390))],
            2,
        )
        vision.rows.return_value = [
            np.array(
                [10, 10, 120, 130, 40, 50, 100, 50, 70, 80, 48, 109, 92, 109, 0.97]
            )
        ]
        vision.feature.return_value = ONE
        _, faces, matches, _, compared = app.analyze(
            raw, detector, vision, {"DEV_A": ONE}, cfg
        )
        self.assertTrue(compared)
        self.assertEqual(matches[0].identity, "DEV_A")
        self.assertAlmostEqual(faces[0][0], 110 / 400)
        self.assertIs(detector.detect.call_args.args[0], raw)
        roi = vision.feature.call_args.args[0]
        self.assertTrue(np.shares_memory(roi, raw))
        self.assertEqual(roi.shape, (320, 200, 3))
        meter = Meter(2)
        for i in range(3):
            meter.add(i, 10 * i, i == 1, True, i * 10)
        data = json.loads(json.dumps(meter.report(meter.samples)))
        self.assertEqual(
            (
                data["decoded_fps"],
                data["person_detection_fps"],
                data["face_matching_fps"],
                data["displayed_fps"],
                data["dropped_frames"],
                data["processing_median_ms"],
            ),
            (10, 1, 0.5, 1, 18, 15),
        )


if __name__ == "__main__":
    unittest.main()
