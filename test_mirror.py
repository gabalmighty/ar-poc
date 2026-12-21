"""No camera, model download or image file needed."""

import unittest
from types import SimpleNamespace
from unittest.mock import patch

import mirror as m
import numpy as np


class Tests(unittest.TestCase):
    def test_local_only(self):
        for bad in ("203.0.113.1", "bad/host", "localhost", "127.0.0.1"):
            with self.assertRaises(ValueError):
                m.camera_url(bad, 554, "101", "a", "b")
        self.assertEqual(
            m.camera_url("192.168.1.2", 554, "102", "a", "b@/:%"),
            "rtsp://a:b%40%2F%3A%25@192.168.1.2:554/Streaming/Channels/102",
        )

    def test_detector_and_crop(self):
        with patch("sys.argv", ["mirror", "--portrait"]):
            engine = m.Engine(m.options())
        f, n, b = engine.render(np.zeros((1080, 1920, 3), np.uint8), "winter")
        self.assertEqual(f.shape, (1080, 608, 3))
        self.assertEqual((n, b), (0, 0))
        engine.close()

    def test_prop(self):
        for kind in ("winter", "summer"):
            for art in (None, np.full((25, 42, 4), 255, np.uint8)):
                f = np.zeros((240, 320, 3), np.uint8)
                self.assertTrue(m.face_prop(f, [(135, 120), (178, 125)], 96, kind, art))
                self.assertTrue(f.any())
                self.assertFalse(m.face_prop(f, [(65, 85), (66, 86)], 99, kind))
                m.face_prop(f, [(1, 5), (35, 1)], 79, kind, art)

    def test_coat(self):
        lm = [None] * 33
        for i, x, y in [
            (11, 0.7, 0.3),
            (12, 0.3, 0.3),
            (23, 0.65, 0.78),
            (24, 0.35, 0.78),
        ]:
            lm[i] = SimpleNamespace(x=x, y=y, visibility=0.9, presence=0.9)
        f = np.zeros((360, 320, 3), np.uint8)
        self.assertTrue(m.coat(f, lm))
        self.assertTrue(f.any())
        lm[23].visibility = 0.2
        self.assertFalse(m.coat(f, lm))

    def test_no_reuse(self):
        c = m.Capture(0)
        c.item = (3, 1, None)
        self.assertEqual(c.take()[0], 3)
        self.assertIsNone(c.take())


if __name__ == "__main__":
    unittest.main()
