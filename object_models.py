"""Verified setup, before opening any video source."""

from hashlib import sha256
from pathlib import Path
from tempfile import NamedTemporaryFile
from urllib.request import urlopen

DIRECTORY = Path(__file__).resolve().parent / "models"
BASE = "https://github.com/Megvii-BaseDetection/YOLOX/releases/download/0.1.1rc0/"
MODELS = {
    "nano": (
        3659407,
        "c789161ed43c8269fcd4e67c67eeeb4e80c622da2eb296a20bc6007bd18a0b7d",
    ),
    "tiny": (
        20219662,
        "427cc366d34e27ff7a03e2899b5e3671425c262ea2291f88bb942bc1cc70b0f7",
    ),
}


def valid(name, data):
    size, digest = MODELS[name]
    return len(data) == size and sha256(data).hexdigest() == digest


def model_bytes(name, directory=DIRECTORY):
    """Return the exact bytes checked, even if another process replaces the file."""
    size, _ = MODELS[name]
    path = directory / f"yolox_{name}.onnx"
    if path.is_file():
        with path.open("rb") as file:
            data = file.read(size + 1)
        if valid(name, data):
            return data
        raise ValueError(
            f"Invalid {path.name}. Move it out of models and run setup again."
        )
    print("Downloading and verifying", path.name, flush=True)
    directory.mkdir(exist_ok=True)
    with urlopen(BASE + path.name, timeout=60) as response:
        data = response.read(size + 1)
    if not valid(name, data):
        raise ValueError("Model size or SHA-256 mismatch. Check the official release.")
    with NamedTemporaryFile(dir=directory, delete=False) as output:
        temp = Path(output.name)
        try:
            output.write(data)
            output.close()
            temp.replace(path)
        finally:
            temp.unlink(missing_ok=True)
    return data
