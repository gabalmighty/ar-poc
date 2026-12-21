"""Single-operator Windows test vault. All payloads are current-user DPAPI blobs."""

import ctypes as ct
import json
import os
import sqlite3
import subprocess
import uuid
from contextlib import contextmanager
from datetime import UTC, datetime, timedelta, timezone
from pathlib import Path

from staff_vision import ROOT, LabError, code

MANILA = timezone(timedelta(hours=8))
RETENTION = timedelta(days=7)
TEMPLATE_RETENTION = timedelta(days=30)
MODEL = "YuNet-202303/SFace-202112/YOLOX-Nano-0.1.1rc0"


def utc():
    return datetime.now(UTC)


def manila(iso):
    return datetime.fromisoformat(iso).astimezone(MANILA).strftime("%Y-%m-%d %H:%M:%S")


class Blob(ct.Structure):
    _fields_ = [("size", ct.c_uint32), ("data", ct.c_void_p)]


def protect(data, decrypt=False):
    memory = ct.create_string_buffer(data)
    source = Blob(len(data), ct.addressof(memory))
    result = Blob()
    dll = ct.windll.crypt32
    crypt = dll.CryptUnprotectData if decrypt else dll.CryptProtectData
    # CRYPTPROTECT_UI_FORBIDDEN only; never use LOCAL_MACHINE scope.
    if not crypt(ct.byref(source), None, None, None, None, 1, ct.byref(result)):
        raise LabError(
            "DPAPI failed. Use the original Windows profile; protected data unavailable."
        )
    try:
        return ct.string_at(result.data, result.size)
    finally:
        ct.windll.kernel32.LocalFree(ct.c_void_p(result.data))


def seal(value):
    return protect(json.dumps(value, allow_nan=False).encode())


def open_blob(blob):
    return json.loads(protect(blob, True))


def private_path(path):
    if (
        os.name != "nt"
        or not path.is_absolute()
        or len(path.drive) != 2
        or ct.windll.kernel32.GetDriveTypeW(path.anchor) != 3
    ):
        raise LabError(
            "Use a private folder on a local fixed Windows drive outside the project."
        )
    if any(p.is_symlink() or p.is_junction() for p in (*reversed(path.parents), path)):
        raise LabError("Use an unredirected local folder, without links or junctions.")
    path = path.resolve()
    if path.is_relative_to(ROOT):
        raise LabError("Use a private folder outside the project.")
    return path


ACL = """
$ErrorActionPreference = 'Stop'
$sid = [Security.Principal.WindowsIdentity]::GetCurrent().User
$acl = [Security.AccessControl.DirectorySecurity]::new()
$acl.SetAccessRuleProtection($true,$false)
$acl.AddAccessRule([Security.AccessControl.FileSystemAccessRule]::new($sid,'FullControl','ContainerInherit,ObjectInherit','None','Allow'))
[IO.Directory]::SetAccessControl($env:STAFF_VAULT, $acl)
$actual = Get-Acl -LiteralPath $env:STAFF_VAULT
$rules = $actual.GetAccessRules($true,$true,[Security.Principal.SecurityIdentifier])
if (!$actual.AreAccessRulesProtected -or $rules.Count -ne 1 -or $rules[0].IdentityReference -ne $sid) { exit 1 }
foreach ($file in [IO.Directory]::GetFiles($env:STAFF_VAULT)) {
    $child = [IO.File]::GetAccessControl($file)
    $rules = $child.GetAccessRules($true,$true,[Security.Principal.SecurityIdentifier])
    if ($rules.Count -ne 1 -or $rules[0].IdentityReference -ne $sid) { exit 1 }
}
"""


@contextmanager
def vault():
    if os.name != "nt" or not os.getenv("LOCALAPPDATA"):
        raise LabError(
            "Staff persistence requires Windows current-user DPAPI and LocalAppData."
        )
    base = Path(os.environ["LOCALAPPDATA"]) / "StaffFaceLab"
    folder = base / "Vault"
    folder = private_path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    ps = (
        Path(os.environ["SystemRoot"])
        / "System32/WindowsPowerShell/v1.0/powershell.exe"
    )
    if any(
        not f.is_file() or f.is_symlink() or f.stat().st_nlink != 1
        for f in folder.iterdir()
    ):
        raise LabError("Unexpected item in Vault. Check for links or directories.")
    acl = subprocess.run(
        [ps, "-NoProfile", "-NonInteractive", "-Command", ACL],
        env=dict(os.environ, STAFF_VAULT=str(folder)),
        capture_output=True,
        check=False,
    )
    if acl.returncode:
        raise LabError(
            "Cannot secure Vault. Check Windows user permissions and remove links."
        )
    if open_blob(seal("check")) != "check":
        raise LabError("Current-user DPAPI unavailable.")
    db = sqlite3.connect(folder / "demo.sqlite", timeout=0.3)
    try:
        db.execute("PRAGMA secure_delete=ON")
        db.execute("PRAGMA foreign_keys=ON")
        db.execute("PRAGMA locking_mode=EXCLUSIVE")
        try:
            db.execute("BEGIN EXCLUSIVE")
        except sqlite3.OperationalError:
            raise LabError(
                "Vault busy. Close the other staff session and retry."
            ) from None
        db.executescript("""
            CREATE TABLE IF NOT EXISTS gallery(id INTEGER PRIMARY KEY, data BLOB NOT NULL);
            CREATE TABLE IF NOT EXISTS events(
                id TEXT PRIMARY KEY, crossing TEXT UNIQUE NOT NULL, data BLOB NOT NULL);
            CREATE TABLE IF NOT EXISTS history(
                seq INTEGER PRIMARY KEY, event TEXT REFERENCES events(id) ON DELETE CASCADE,
                data BLOB NOT NULL);
            CREATE TABLE IF NOT EXISTS mock(
                event TEXT PRIMARY KEY REFERENCES events(id) ON DELETE CASCADE, data BLOB NOT NULL);
        """)
        store = Store(db)
        store.expire()
        yield store
    finally:
        db.close()


class Store:
    def __init__(self, db):
        self.db = db

    def gallery(self):
        row = self.db.execute("SELECT data FROM gallery WHERE id=1").fetchone()
        return open_blob(row[0]) if row else {}

    def save(self, gallery):
        for item in gallery.values():
            item.setdefault("expires", (utc() + TEMPLATE_RETENTION).isoformat())
        with self.db:
            self.db.execute(
                "INSERT OR REPLACE INTO gallery VALUES(1,?)", (seal(gallery),)
            )

    def remove(self, name):
        gallery = self.gallery()
        if name not in gallery:
            raise LabError("Code not enrolled.")
        del gallery[name]
        self.save(gallery)

    def map_employee(self, name, employee):
        gallery = self.gallery()
        if name not in gallery or (
            employee
            and any(
                key != name and item["employee"] == employee
                for key, item in gallery.items()
            )
        ):
            raise LabError("Unknown code or duplicate employee mapping.")
        gallery[name]["employee"] = employee
        self.save(gallery)

    def expire(self):
        now = utc()
        cutoff = now - RETENTION
        gallery = self.gallery()
        active = {
            name: item
            for name, item in gallery.items()
            if datetime.fromisoformat(item["expires"]) > now
        }
        if len(active) != len(gallery):
            self.save(active)
        with self.db:
            for key, blob in self.db.execute("SELECT id,data FROM events").fetchall():
                if datetime.fromisoformat(open_blob(blob)["event_time_utc"]) <= cutoff:
                    self.db.execute("DELETE FROM events WHERE id=?", (key,))
        return len(active) != len(gallery)

    def record(self, crossing, name, direction, when, alias, profile, employee=None):
        if direction not in ("IN", "OUT") or alias not in (
            "WEBCAM",
            "CAMERA",
            "SIMULATION",
        ):
            raise LabError("Invalid direction or source alias.")
        key = str(uuid.UUID(crossing))
        event_id = str(uuid.uuid4())
        event = {
            "event_id": event_id,
            "staff_code": code(name),
            "direction": direction,
            "event_time_utc": when.astimezone(UTC).isoformat(),
            "source_alias": alias,
            "review_status": "PENDING",
            "scope": "DEMO_ONLY",
            "calibration_version": profile,
            "model_version": MODEL,
        }
        if employee:
            event["test_employee"] = code(employee)
        with self.db:
            self.db.execute(
                "INSERT INTO events VALUES (?,?,?) ON CONFLICT(crossing) DO NOTHING",
                (event_id, key, seal(event)),
            )
            row = self.db.execute(
                "SELECT data FROM events WHERE crossing=?", (key,)
            ).fetchone()
            original = open_blob(row[0])
            if any(
                original[k] != event[k]
                for k in ("staff_code", "direction", "source_alias")
            ):
                raise LabError("Conflicting crossing retry.")
            return original

    def entries(self):
        for key, data in self.db.execute("SELECT id,data FROM events ORDER BY rowid"):
            history = [
                open_blob(row[0])
                for row in self.db.execute(
                    "SELECT data FROM history WHERE event=? ORDER BY seq", (key,)
                )
            ]
            yield open_blob(data), history

    def pending(self):
        return sum(
            (history[-1] if history else event)["review_status"] == "PENDING"
            for event, history in self.entries()
        )

    def review(self, key, action, name=None, direction=None):
        update = {"at": utc().isoformat(), "action": action}
        if action == "correct":
            if name not in self.gallery() or direction not in ("IN", "OUT"):
                raise LabError("Correction requires an enrolled code and IN or OUT.")
            update.update(staff_code=name, direction=direction, review_status="PENDING")
        elif action in ("approve", "reject"):
            update["review_status"] = (
                "SIMULATED_APPROVED" if action == "approve" else "REJECTED"
            )
        else:
            raise LabError("Use approve, reject or correct.")
        with self.db:
            self.db.execute(
                "INSERT INTO history(event,data) VALUES(?,?)", (key, seal(update))
            )

    def replay(self):
        """Local mock inbox: immutable original provisional messages, keyed by event_id."""
        inserted = 0
        with self.db:
            for original, _ in self.entries():
                payload = mock_payload(original)
                inserted += self.db.execute(
                    "INSERT OR IGNORE INTO mock VALUES (?,?)",
                    (payload["event_id"], seal(payload)),
                ).rowcount
        return inserted


def mock_payload(original):
    if original["scope"] != "DEMO_ONLY" or original["review_status"] != "PENDING":
        raise LabError("Mock accepts provisional demo messages only.")
    fields = (
        "event_id",
        "staff_code",
        "test_employee",
        "direction",
        "event_time_utc",
        "source_alias",
        "review_status",
        "scope",
        "calibration_version",
        "model_version",
    )
    return {key: original[key] for key in fields if key in original}
