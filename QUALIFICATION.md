# WM-HRIS-01 · qualification and turnover · 16 December 2026

**PASS_SCOPED — Windows software bench, for controlled Owner UAT. Live HRIS: HOLD.** No field acceptance, calibrated identity performance, liveness, access-control or employment readiness is established. See [STAFF.md](STAFF.md) for the exact PowerShell sequence, expected outcomes, 1/2/4-person scorecard, review, cleanup and exit criteria.

## Deliverables and separation

* `WM-HRIS-01-Staff.zip`: staff-only launcher pair, Python source including shared video and detector dependencies, pinned requirements, notices, tests, UAT and qualification. No weights or enrollment data. `Start-Face.cmd` defaults to private camera **counts only**. Live identity requires `--staff-demo`. Staff options are session-only; no Object preferences are read by the Face run.
* `WM-AR-02-Webcam.zip`: separate AR launchers plus three webcam starters, existing AR source/tests and notices, bundled verified YuNet as before. No staff modules, templates, enrollment, SFace or staff launcher. Original `WM-AR-02.zip` remains separate.
* Development-only: `package_lab.py` builds from explicit allowed names and verifies ZIP membership/CRC. `qualify_webcams.py` runs the four Windows wrappers using a temporary scripted driver. The original three launcher files match the supplied AR archive byte-for-byte. The only changed legacy Python file is `mirror.py`: webcam retries, webcam-specific guidance and rejection of negative device numbers.

## Evidence

**Camera console correction after initial turnover:** Reproduced the missing address prompt in a Windows pseudo-console. The entry point had muted the console's prompt stream along with native errors. Suppression now starts after camera authentication input, and applies separately to photo decoding. The actual launcher displayed the address, username and hidden-password prompts for both a bare private IPv4 and an HTTPS camera page. Invalid input was rejected before credentials. Testing stopped before password submission; the CCTV connection remains an Owner test. All 12 targeted checks passed, including a new subprocess regression for visible prompts and suppressed native diagnostics. The 50-test run below describes the original qualification.

Native Windows x64 build 26300, Python 3.12.10, opencv-python 4.12.0.88, NumPy 2.2.6, CPU. Staff has its own `.staff` venv. Body used its existing separate MediaPipe/Contrib environment. No live camera, staff photos, live HRIS, real enrollment, upload, deployment or publication. Tests used synthetic feature vectors, generated buffers, isolated temporary Windows stores and the two hash-checked public regression fixtures from the existing lab. Fixtures are excluded from packages.

| Area | Result | Evidence / limit |
|---|---|---|
| Automated suite | PASS | 50/50, no skips: 25 staff, 20 Object, 5 Mirror. Separate Mirror and Body venv runs 5/5 each; Object venv 25/25 including Mirror. Body winter blank-frame CPU render completed with 0 props/0 coats. Ruff 0.17.7 checks passed for new modules, tests and build/bench utilities. |
| Native routing | PASS_SCOPED | Ran all four `.cmd` webcam starters with default 0 and explicit 1 from outside a path with spaces. All eight reached integer synthetic capture and submitted real Win32 GUI frames. Explicit conflicting `--source camera` in device-1 trials was overridden. Missing originals produced actionable errors and status 2 in all four cases. Parser, backend failure/retry and credential-redaction checks used mocks. No physical USB, driver fallback, private RTSP or loopback publisher session was qualified. |
| Models | PASS_SCOPED | Independent size/hash checks; real CPU forwards on Nano, Tiny, YuNet and SFace. Synthetic alignment 112×112×3; finite normalized 128-vector. MediaPipe pose fixture yielded one person and one face; default matching rejected the small face as LOW QUALITY. A separate in-memory feature probe exercised actual alignment and extraction, without enrollment. Existing dog/pose detector expectations passed. No real positive-identity validation. |
| Enrollment and screening | PASS_SCOPED | Mixed extension/case, embedded underscore, missing/duplicate poses, malformed, zero/multiple faces, landmarks, exposure, blur, size, within/across-person conflicts, dry run, failed replacement rollback, revocation and mapping. Controlled vectors tested centroid, one-person cutoff, near tie, unknown, calibration denominators and exact enrollment/session reuse. Positive enrollment used synthetic vectors, not volunteer photos. |
| Counting and association | PASS_SCOPED | Real person detector before UI cap, shared frame and ROI, one-to-one rejection, no face/back-facing synthetic crossing, two simultaneous directions, duplicate identity suppression, repeats, loiter/jitter, IN/OUT/IN, line change, loss, reconnect, mirror and reversal. Synthetic video-loop integration reached exactly one provisional write; no later backfill. Actual multi-person occlusion and pose behavior require UAT. |
| Persistence | PASS_SCOPED | Real Windows current-user DPAPI and user-only ACL in disposable LocalAppData roots. Close/reopen, concurrent-open rejection, no selected plaintext markers in SQLite, fail-closed protection fault, retry across restart and backwards UTC, immutable original plus correction history, duplicate mock replay, TTL and cascade checks. No claim of forensic erasure or resistance to an attacker in the same Windows session. |
| Isolation | PASS_SCOPED | Count-only test fails on any gallery or face-model construction; native anonymous run created no vault. Privacy display test found neither code nor similarity. Management paths do not open capture. Event export is a local allowlist projection; no unknown events or raw biometric data. |
| Owner field tests | HOLD | No real volunteer enrollment, entry/exit accuracy, false match, miss, calibration or latency measurements. No authorized probe gallery: gallery size 0 for native bench, known and unknown probe denominators 0; FPIR, missed and wrong ID rates **undefined**, not 0%. |

### Separate quality review and remediation

Review used an independent expected-outcome calculation, isolated native launcher harness, source and archive comparisons and adversarial tests. This is automated engineering review, not a second person's sign-off or an external biometric assessment.

* **Privacy/reliability:** an early Windows ACL implementation demanded a privilege on reopen. Replaced with a DACL-only operation and verified the directory and existing file rules before use. Restart, exclusive access and error cases passed. Added rejection of redirected paths and automatic removal of expired templates from active matching.
* **Recognition:** checked candidate disclosure, duplicate assignments, stale evidence, missing pair and crossing-time eligibility. Reject reused decoded probe images before quality filtering. Confirmed an identity first stabilized on the second confirmation frame cannot name the earlier transition.
* **Counts:** made the dead-band edges inclusive despite floating-point rounding; added exact-boundary jitter regression. A separate seeded endpoint oracle (seed 442) used 25 trials per 1/2/4-person × horizontal/vertical × normal/reversed configuration. Per trial: shuffled detection order, jitter, random direction per person, separated paths and one faceless track. All 300 trials agreed with independently assigned endpoints: 400 named and 300 anonymous simulated crossings. These are geometry checks, not detector statistics.
* **Loss and overload:** one in-flight analysis with a latest-frame slot; GUI expiry continues while inference is busy. Reject stale completions, reset on loss, ignore repeated buffers and blank the screen while waiting. Upstream replay with changed pixels, camera buffering, hard driver stalls, tracking swaps and short occlusions remain field risks.

### Bench timing (synthetic 640×480 moving block, default threads, actual Windows display)

| Mode | Seconds | Decoded FPS | Person FPS | Match FPS | Submitted FPS | Dropped | Processing median / p95 ms |
|---|---:|---:|---:|---:|---:|---:|---:|
| Counts | 3.009 | 29.583 | 15.955 | 0 | 15.955 | 41 | 51.388 / 63.767 |
| Staff demo, empty gallery | 3.043 | 29.246 | 11.173 | 0 | 11.173 | 55 | 75.656 / 96.767 |

Synthetic source cadence was measured at capture, not a codec or camera throughput test. Both runs had zero processed frames withheld. Zero matching FPS means no gallery comparisons, not SFace throughput. No extrapolation to four people, a webcam or panel delay. Use the 60/120 s commands in STAFF.md for representative measurements.

## Reproduction

From the development root after provisioning all environments and models:

```powershell
.\Start-Face.cmd --setup --staff-demo
.\Start-Object.cmd --model tiny --setup
.\.staff\Scripts\python.exe -m unittest -v test_staff test_mirror test_object_detection
.\.venv\Scripts\python.exe -m unittest test_mirror
.\.body\Scripts\python.exe -m unittest test_mirror
.\.object\Scripts\python.exe -m unittest test_object_detection test_mirror
py -3.12 qualify_webcams.py
py -3.12 package_lab.py
Get-FileHash .\WM-HRIS-01-Staff.zip, .\WM-AR-02-Webcam.zip
```

For the full fixture suite set `$env:WM_TEST_IMAGES` to a separate approved folder with [wm-pose.jpg](https://storage.googleapis.com/mediapipe-assets/pose.jpg) and [wm-dog.jpg](https://raw.githubusercontent.com/Megvii-BaseDetection/YOLOX/main/assets/dog.jpg) before testing. Digests are checked in the tests. Unset it to skip optional image tests. From the standalone staff ZIP, use `.\Start-Face.cmd --setup --staff-demo` then `.\.staff\Scripts\python.exe -m unittest -v test_staff`. For fresh extraction check archive CRC, allowed contents and folder isolation; run help, both setups, an offline repeat and tests in a new directory with spaces. Provision AR separately. Use a disposable test profile for management checks.

## Model provenance and rights

OpenCV Zoo revision `48b10fa505aeb51fbd127fc60a5c660040e823b7` is pinned for both face downloads. Model bytes are checked before loading from memory.

| Asset | Bytes | SHA-256 |
|---|---:|---|
| [SFace December 2021](https://github.com/opencv/opencv_zoo/tree/48b10fa505aeb51fbd127fc60a5c660040e823b7/models/face_recognition_sface) | 38,696,353 | `0ba9fbfa01b5270c96627c4ef784da859931e02f04419c829e83484087c34e79` |
| [YuNet March 2023](https://github.com/opencv/opencv_zoo/tree/48b10fa505aeb51fbd127fc60a5c660040e823b7/models/face_detection_yunet) | 232,589 | `8f2383e4dd3cfbb4553ea8718107fc0423210dc964f9f4280604804ed2552fa4` |
| [YOLOX Nano release 0.1.1rc0](https://github.com/Megvii-BaseDetection/YOLOX/releases/tag/0.1.1rc0) | 3,659,407 | `c789161ed43c8269fcd4e67c67eeeb4e80c622da2eb296a20bc6007bd18a0b7d` |

SFace contributed by Yaoyao Zhong; ONNX conversion credited to Chengrui Wang. The pinned directory declares Apache-2.0; [license copy](docs/SFace-LICENSE.txt) SHA-256 `cfc7749b96f63bd31c3c42b5c471bf756814053e847c10f3eb003417bc523d30`. [YuNet MIT](YuNet-LICENSE.txt), [YOLOX source Apache-2.0](docs/YOLOX-LICENSE.txt), [OpenCV wheel packaging](docs/opencv-python-LICENSE.txt), [third-party terms](docs/OpenCV-THIRD-PARTY.txt), [NumPy](docs/NumPy-LICENSE.txt). Libraries installed separately. Model integrity and repository licenses do not settle commercial biometric use, weight transfer, training data, codec, trademark or project ownership rights. Commercial clearance remains outstanding.

**Release boundary:** authorized private evaluation only. DPO, HR, security, legal/rights, independent anti-spoof or badge/PIN assurance, a non-biometric route, worker correction and representative field evaluation remain open. No production credentials or connection path exist.
