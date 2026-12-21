"""Build two disjoint launcher distributions from explicit source allowlists."""

import hashlib
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
COMMON = """
usb_camera.py USB/requirements.txt USB/Check-Camera.cmd USB/List-Cameras.cmd USB/README.md
mirror.py effects.py optional_models.py object_engine.py object_detection.py
object_models.py object_filters.py object_controls.py object_overlay.py
requirements-object.txt loopback.yml YuNet-LICENSE.txt
docs/NumPy-LICENSE.txt docs/OpenCV-THIRD-PARTY.txt docs/opencv-python-LICENSE.txt
docs/YOLOX-LICENSE.txt
"""
STAFF = """
staff_face.py staff_lane.py staff_display.py staff_store.py staff_vision.py
USB/Start-Face.cmd Start-Face.cmd Start-Face-Webcam.cmd STAFF.md QUALIFICATION.md
test_staff.py docs/SFace-LICENSE.txt
"""
AR = """
USB/Start-Mirror.cmd USB/Start-Body.cmd USB/Start-Object.cmd
Start-Mirror.cmd Start-Body.cmd Start-Object.cmd
Start-Mirror-Webcam.cmd Start-Body-Webcam.cmd Start-Object-Webcam.cmd
README.md WEBCAMS.md LAB-RESULTS.md docs/WM-AR-02.md docs/NOTICES.md
test_mirror.py test_object_detection.py yunet.onnx requirements.txt optional.txt
"""


def build(name, files):
    archive = ROOT / name
    manifest = sorted((COMMON + files).split())
    with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as output:
        for item in manifest:
            path = ROOT / item
            if path.is_symlink() or not path.resolve().is_relative_to(ROOT):
                raise ValueError("Unexpected link in package input")
            output.write(path, item)
    with zipfile.ZipFile(archive) as check:
        if check.testzip() or check.namelist() != manifest:
            raise ValueError("Archive validation failed")
    print(
        hashlib.sha256(archive.read_bytes()).hexdigest(), name, len(manifest), "files"
    )


if __name__ == "__main__":
    build("WM-USB-Staff.zip", STAFF)
    build("WM-USB-AR.zip", AR)
