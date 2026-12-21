"""Staff-only CPU vision and local enrollment validation. No capture or storage."""

import hashlib
import re
from dataclasses import dataclass
from pathlib import Path
from tempfile import NamedTemporaryFile
from urllib.request import urlopen

import cv2 as cv
import numpy as np

ROOT = Path(__file__).resolve().parent
ZOO = "https://media.githubusercontent.com/media/opencv/opencv_zoo/48b10fa505aeb51fbd127fc60a5c660040e823b7/models/"
YUNET = (
    "face_detection_yunet/face_detection_yunet_2023mar.onnx",
    232589,
    "8f2383e4dd3cfbb4553ea8718107fc0423210dc964f9f4280604804ed2552fa4",
)
SFACE = (
    "face_recognition_sface/face_recognition_sface_2021dec.onnx",
    38696353,
    "0ba9fbfa01b5270c96627c4ef784da859931e02f04419c829e83484087c34e79",
)
POSES = ("FRONT", "LEFT", "RIGHT")


class LabError(Exception):
    """Safe to display. Do not include arbitrary filenames, IDs or backend errors."""


class ReusedProbe(LabError):
    """Session contamination must abort the measurement, even for poor images."""


def weight(path, spec):
    url, size, digest = spec
    missing = not path.exists()
    with urlopen(ZOO + url, timeout=90) if missing else path.open("rb") as source:
        data = source.read(size + 1)
    if len(data) != size or hashlib.sha256(data).hexdigest() != digest:
        raise LabError(
            f"Invalid {path.name}. Quarantine corrupt model and repeat --setup --staff-demo."
        )
    if missing:
        path.parent.mkdir(exist_ok=True)
        with NamedTemporaryFile(dir=path.parent, delete=False) as output:
            tmp = Path(output.name)
            try:
                output.write(data)
                output.close()
                tmp.replace(path)
            finally:
                tmp.unlink(missing_ok=True)
    return np.frombuffer(data, np.uint8)


def code(text):
    if (
        not re.fullmatch(r"[A-Za-z][A-Za-z0-9]*(?:_[A-Za-z0-9]+)*", text)
        or len(text) > 24
        or text.upper()
        in {"UNKNOWN", "UNCERTAIN", "CHECKING", "MATCHED", "LOW_QUALITY"}
    ):
        raise LabError(
            "Use a letter first, then letters, digits and single internal underscores (max 24). Avoid status names."
        )
    return text.upper()


def unit(vector):
    flat = np.asarray(vector, dtype=np.float32).reshape(-1)
    norm = np.linalg.norm(flat)
    if flat.size != 128 or not np.isfinite(norm) or norm < 1e-6:
        raise LabError("Invalid feature. Retake or check SFace.")
    return flat / norm


@dataclass(frozen=True)
class Match:
    state: str
    identity: str = ""
    similarity: float = 0


def means(gallery):
    return {
        name: unit(np.mean(item["poses"], axis=0)) for name, item in gallery.items()
    }


def identify(vector, refs, cfg):
    scores = sorted(
        ((float(vector @ ref), name) for name, ref in refs.items()), reverse=True
    )
    if not scores or scores[0][0] < cfg.threshold:
        return Match("UNKNOWN")
    if len(scores) > 1 and scores[0][0] - scores[1][0] < cfg.margin:
        return Match("UNCERTAIN")
    return Match("CHECKING", scores[0][1], scores[0][0])


def quality(frame, row, cfg):
    if not np.isfinite(row).all():
        raise LabError("Unreliable landmarks. Keep the whole face in view.")
    x, y, w, h = row[:4]
    if min(w, h) < cfg.min_face:
        raise LabError("Face too small. Move closer or use higher resolution.")
    if x < 0 or y < 0 or x + w > frame.shape[1] or y + h > frame.shape[0]:
        raise LabError("Keep the whole face in frame.")
    pts = row[4:14].reshape(5, 2)
    a, b, nose, left, right = pts
    gap = b[0] - a[0]
    eyes = (a + b) / 2
    if (
        row[14] < cfg.face_score
        or not 0.21 * w <= gap <= 0.73 * w
        or abs(a[1] - b[1]) > 0.38 * gap
        or not a[0] < nose[0] < b[0]
        or not eyes[1] < nose[1] < min(left[1], right[1])
        or right[0] - left[0] < 0.12 * w
        or min(left[1], right[1]) - eyes[1] < 0.19 * h
        or (pts < (x, y)).any()
        or (pts > (x + w, y + h)).any()
    ):
        raise LabError(
            "Unreliable landmarks. Uncover both eyes and mouth, level head, turn less."
        )
    patch = frame[int(y) : int(y + h), int(x) : int(x + w)]
    gray = cv.cvtColor(cv.resize(patch, (112, 112)), cv.COLOR_BGR2GRAY)
    if gray.mean() < cfg.light:
        raise LabError("Underexposed. Add even front lighting.")
    if cv.Laplacian(gray, cv.CV_64F).var() < cfg.sharpness:
        raise LabError("Blur. Clean lens, hold still and refocus.")
    return float((nose[0] - eyes[0]) / gap)


class Vision:
    def __init__(self, cfg):
        self.cfg = cfg
        empty = np.empty(0, np.uint8)
        self.detector = cv.FaceDetectorYN.create(
            "onnx",
            weight(ROOT / "yunet.onnx", YUNET),
            empty,
            (320, 320),
            0.65,
            0.3,
            500,
        )
        self.sf = cv.FaceRecognizerSF.create(
            "onnx", weight(ROOT / "models/sface.onnx", SFACE), empty
        )
        blank = np.zeros((320, 320, 3), np.uint8)
        self.rows(blank)
        probe = np.array(
            [60, 40, 200, 220, 115, 120, 205, 120, 160, 160, 125, 205, 195, 205, 1],
            np.float32,
        )
        self.feature(blank, probe)

    def rows(self, frame):
        h, w = frame.shape[:2]
        scale = min(1, 960 / max(w, h))
        sw, sh = max(1, round(w * scale)), max(1, round(h * scale))
        self.detector.setInputSize((sw, sh))
        _, rows = self.detector.detect(
            cv.resize(frame, (sw, sh)) if scale < 1 else frame
        )
        if rows is None:
            return []
        # Preserve all five points and xywh in original unmirrored camera pixels.
        rows[:, :14] *= [w / sw, h / sh] * 7
        return rows

    def feature(self, frame, row):
        aligned = self.sf.alignCrop(frame, row)
        if aligned.shape != (112, 112, 3):
            raise LabError(
                "Unexpected SFace alignment. Verify OpenCV and model versions."
            )
        return unit(self.sf.feature(aligned))

    def photo(self, path, excluded=None):
        try:
            with path.open("rb") as source:
                data = source.read(20_000_001)
            if (
                not data
                or len(data) > 20_000_000
                or not data.startswith((b"\xff\xd8\xff", b"\x89PNG\r\n\x1a\n"))
            ):
                raise LabError("Use a valid JPEG or PNG under 20 MB.")
            frame = cv.imdecode(np.frombuffer(data, np.uint8), cv.IMREAD_COLOR)
            if frame is None or min(frame.shape[:2]) < 32:
                raise LabError(
                    "Unreadable or tiny image. Re-export a full resolution JPEG/PNG."
                )
            digest = hashlib.sha256(frame).hexdigest()
            if excluded is not None:
                if digest in excluded:
                    raise ReusedProbe(
                        "Duplicate or enrollment photo. Collect fresh independent sessions."
                    )
                excluded.add(digest)
            rows = self.rows(frame)
            if len(rows) != 1:
                raise LabError(
                    f"Detected {len(rows)} faces. Retake with one unobstructed face only."
                )
            yaw = quality(frame, rows[0], self.cfg)
            return self.feature(frame, rows[0]), yaw, digest
        except (cv.error, OSError):
            raise LabError(
                "Cannot decode or analyze image. Check access and re-export."
            ) from None


def images(folder):
    if folder.is_junction() or folder.is_symlink() or not folder.is_dir():
        raise LabError("Create a private local photo folder first.")
    for item in sorted(folder.iterdir()):
        if item.suffix.lower() in (".jpg", ".jpeg", ".png"):
            if not item.is_file() or item.is_symlink():
                raise LabError("Use regular local image files.")
            yield item


def groups(folder):
    result = {}
    for item in images(folder):
        stem, _, suffix = item.stem.rpartition("_")
        pose = suffix.upper()
        if not stem or pose not in POSES:
            raise LabError("Name each image CODE_FRONT, CODE_LEFT or CODE_RIGHT.")
        name = code(stem)
        poses = result.setdefault(name, {})
        if pose in poses:
            raise LabError(f"{name}: duplicate {pose}. Supply one image per angle.")
        poses[pose] = item
    if not result:
        raise LabError("No JPG, JPEG or PNG files found.")
    for name, poses in result.items():
        if len(poses) != 3:
            raise LabError(
                f"{name}: missing {', '.join(sorted(set(POSES) - poses.keys()))}."
            )
    return result


def prepare(files, gallery, vision):
    """Validate the entire batch against both original and proposed identities."""
    updates = {}
    for name, paths in files.items():
        photos = []
        for pose in POSES:
            try:
                photos.append(vision.photo(paths[pose]))
            except LabError as exc:
                raise LabError(f"{name} {pose}: {exc}") from None
        vectors, (front, left, right), hashes = zip(*photos)
        if (
            len(set(hashes)) != 3
            or abs(front) > 0.14
            or left * right >= 0
            or min(abs(left - front), abs(right - front)) < 0.09
        ):
            raise LabError(
                f"{name}: take distinct front and opposite modest 20-30 degree turns, both eyes visible."
            )
        matrix = np.stack(vectors)
        mean = unit(matrix.mean(axis=0))
        if np.min(matrix @ matrix.T) < 0.32 or min(matrix @ mean) < 0.60:
            raise LabError(
                f"{name}: inconsistent subjects. Retake all angles with one volunteer."
            )
        for key, other in [*gallery.items(), *updates.items()]:
            previous = np.asarray(other["poses"], np.float32)
            similarity = mean @ unit(previous.mean(axis=0))
            if key == name:
                if similarity < 0.50:
                    raise LabError(
                        f"{name}: conflicting replacement; verify volunteer and retake."
                    )
            elif (
                similarity >= 0.42
                or np.max(matrix @ previous.T) >= 0.52
                or set(hashes).intersection(other["hashes"])
            ):
                raise LabError(
                    f"{name}: possible duplicate or conflicting identity. Verify separately; no merge."
                )
        updates[name] = {
            "poses": matrix.tolist(),
            "hashes": hashes,
            "employee": gallery.get(name, {}).get("employee"),
        }
    return gallery | updates


def evaluate(folder, gallery, vision):
    refs = means(gallery)
    seen = {digest for item in gallery.values() for digest in item["hashes"]}
    reports = {}
    for session in ("calibration", "evaluation"):
        base = folder / session
        if base.is_symlink() or base.is_junction() or not base.is_dir():
            raise LabError("Use separate calibration and evaluation session folders.")
        known = unknown = missed = wrong = false = failed = 0
        for group in base.iterdir():
            if not group.is_dir():
                continue
            name = group.name.upper()
            if name != "UNKNOWN" and name not in refs:
                raise LabError(
                    "Use an enrolled code or UNKNOWN as each session subfolder."
                )
            for path in images(group):
                try:
                    vector, _, _ = vision.photo(path, seen)
                except ReusedProbe:
                    raise
                except LabError:
                    failed += 1
                    candidate = ""
                else:
                    candidate = identify(vector, refs, vision.cfg).identity
                if name == "UNKNOWN":
                    unknown += 1
                    false += bool(candidate)
                else:
                    known += 1
                    missed += not candidate
                    wrong += bool(candidate and candidate != name)
        reports[session] = {
            "gallery_size": len(refs),
            "unenrolled": unknown,
            "false_identifications": false,
            "FPIR": false / unknown if unknown else None,
            "enrolled": known,
            "missed": missed,
            "wrong": wrong,
            "missed_rate": missed / known if known else None,
            "wrong_rate": wrong / known if known else None,
            "failed_quality_or_read": failed,
            "evidence": "INSUFFICIENT for live accuracy; single-image demo only",
        }
    return reports
