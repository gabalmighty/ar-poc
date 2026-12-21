"""Run once from the optional environment while online. No camera access."""

from hashlib import sha256
from pathlib import Path
from urllib.request import urlopen

HERE = Path(__file__).resolve().parent
MODELS = {
    "face.task": (
        "face_landmarker/face_landmarker/float16/1/face_landmarker.task",
        "64184e229b263107bc2b804c6625db1341ff2bb731874b0bcc2fe6544e0bc9ff",
    ),
    "pose.task": (
        "pose_landmarker/pose_landmarker_lite/float16/1/pose_landmarker_lite.task",
        "59929e1d1ee95287735ddd833b19cf4ac46d29bc7afddbbf6753c459690d574a",
    ),
}


def verified(name):
    p = HERE / name
    return p.is_file() and sha256(p.read_bytes()).hexdigest() == MODELS[name][1]


if __name__ == "__main__":
    for name, (suffix, digest) in MODELS.items():
        if not verified(name):
            with urlopen(
                "https://storage.googleapis.com/mediapipe-models/" + suffix, timeout=45
            ) as response:
                data = response.read(12000000)
            if sha256(data).hexdigest() != digest:
                raise SystemExit(
                    "Model hash mismatch. Check the upstream release before use."
                )
            (HERE / name).write_bytes(data)
        print(name, "verified")
