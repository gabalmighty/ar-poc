"""Windows bench oracle for all native webcam launchers. Requires provisioned environments.

Run only from the development tree. Copies executables into disposable test venvs
and inserts an in-memory video driver before executing any application code.
Never put this instrumentation in the installed environments.
"""

import os
import shutil
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DRIVER = """
import builtins, os, sys, time
import cv2 as cv
import numpy as np
def fail(*args):
    raise AssertionError("Unexpected prompt")
builtins.input = fail
class Fake:
    def __init__(self, src, *args):
        assert type(src) is int and src == int(os.environ["EXPECT_INDEX"])
        print("SYNTHETIC-DEVICE", src, flush=True)
        self.n = 0
    def isOpened(self):
        return True
    def get(self,k):
        return {3:640,4:480,5:30}[k]
    def read(self):
        time.sleep(1/30)
        self.n += 1
        frame = np.zeros((480,640,3),np.uint8)
        frame[20:70,self.n%500:self.n%500+50] = 200
        return True,frame
    def release(self):
        pass
cv.VideoCapture = Fake
submitted = 0
show, wait, poll = cv.imshow, cv.waitKey, cv.pollKey
def display(*args):
    global submitted
    submitted += 1
    if submitted == 3:
        print("GUI-SUBMITTED",flush=True)
    return show(*args)
def stop():
    return submitted >= 5 and "--benchmark" not in sys.argv
cv.imshow = display
cv.waitKey = lambda n: ord("q") if stop() else wait(n)
cv.pollKey = lambda: ord("q") if stop() else poll()
"""


def invoke(root, name, args, device):
    cmd = root / f"Start-{name}-Webcam.cmd"
    return subprocess.run(
        ["cmd.exe", "/d", "/c", "call", str(cmd), *args],
        cwd=root.parent,
        input="",
        text=True,
        capture_output=True,
        timeout=60,
        check=False,
        env=dict(
            os.environ,
            LOCALAPPDATA=str(root.parent / "Mock profile"),
            EXPECT_INDEX=str(device),
        ),
    )


def exercise(root):
    root.mkdir()
    for path in ROOT.glob("Start-*-Webcam.cmd"):
        shutil.copy(path, root)
    for name in ("Mirror", "Body", "Object", "Face"):
        failure = invoke(root, name, [], 0)
        assert failure.returncode == 2 and "Missing Start-" in failure.stdout, failure
        print(name, "missing original: actionable / exit 2")
    for pattern in ("*.py", "Start-*.cmd", "requirements*.txt", "*.task", "yunet.onnx"):
        for path in ROOT.glob(pattern):
            shutil.copy(path, root)
    (root / "models").mkdir()
    for name in ("yolox_nano.onnx", "sface.onnx"):
        shutil.copy(ROOT / "models" / name, root / "models")
    for env in (".venv", ".body", ".object", ".staff"):
        site = root / env / "Lib/site-packages"
        site.mkdir(parents=True)
        (root / env / "Scripts").mkdir()
        for file in ("Scripts/python.exe", "pyvenv.cfg"):
            shutil.copy(ROOT / env / file, root / env / file)
        (site / "import.pth").write_text(str(ROOT / env / "Lib/site-packages") + "\n")
        (root / env / "ready.txt").touch()
    # Install the stub as the first statement, not via an optional startup hook.
    # All four apps import mirror before they can construct any capture.
    (root / "fake_driver.py").write_text(DRIVER)
    mirror = root / "mirror.py"
    original = mirror.read_text(encoding="utf-8")
    mirror.write_text("import fake_driver\n" + original, encoding="utf-8")
    for name in ("Mirror", "Body", "Object", "Face"):
        for index in (0, 1):
            args = ["--device", "1", "--source", "camera"] if index else []
            if name == "Face":
                args += ["--benchmark", "3"]
                if index:
                    args += ["--staff-demo"]
            result = invoke(root, name, args, index)
            assert (
                result.returncode == 0 and f"SYNTHETIC-DEVICE {index}" in result.stdout
            ), result
            assert (
                "GUI-SUBMITTED" in result.stdout
                and "password" not in result.stdout.lower()
            ), result
            if name != "Face":
                assert "staff_store" not in result.stdout
            if name == "Face":
                assert ("DEMO_ONLY" if index else "COUNTS ONLY") in result.stdout
                assert "processing_p95_ms" in result.stdout
                print(result.stdout)
            if name != "Face" or not index:
                assert not (root.parent / "Mock profile/StaffFaceLab").exists()
            print(name, index, "PASS", flush=True)


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as folder:
        exercise(Path(folder) / "Native launcher challenge")
