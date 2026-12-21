# WM-HRIS-01 | Staff face recognition and entrance counting

Use GPT-6.3 Astra, High reasoning, OpenCode build mode. Implement the working feature, run tests, correct issues and deliver a clean local package. Work from the existing Python project. Inspect AGENTS.md, the actual launchers, webcam/RTSP capture, models and tests before editing. Preserve current user changes. Do not publish, deploy, enroll real people, connect to live HRIS or open a live camera autonomously. Leave live tests to the authorized operator.

## 1. Outcome and boundary

Build a separate Windows staff-only POC, launched by Start-Face.cmd. In a controlled staff test lane, put a box around each face. Show DEV_A or another enrolled staff code when evidence is sufficient. Count people simultaneously, including people facing away. Automatically log a provisional entry/exit for a confidently associated enrolled staff member who crosses the configured line. Merely seeing a face must never clock anyone in.

Walter Mart's public AR TOR §3.5 prohibits a retained facial database. This is a separate internal HRIS experiment with its own launcher, settings, storage, distribution and purpose. Never load the staff gallery or display staff codes in Mirror, Body, Object or a public build. Do not process a mixed public entrance for identity. Use consenting adult volunteers and a staff-only camera or tightly controlled lane. Default to counts only until the operator explicitly enables staff mode via --staff-demo. In count-only mode show people counts and crossings only. Mark face-specific counters as disabled. Make this state conspicuous. No automatic attendance, pay, discipline, access control or absence decisions.

## 2. Launchers and input

- Keep Start-Mirror.cmd, Start-Body.cmd and Start-Object.cmd working. Preserve their features, environments, CCTV defaults and credentials handling.
- Add Start-Face.cmd and Start-Face-Webcam.cmd. Ensure Start-Mirror-Webcam.cmd, Start-Body-Webcam.cmd and Start-Object-Webcam.cmd work. If the supplied wrappers are present, reuse them. Otherwise generate them. Each calls its original launcher with --source webcam and forwards options, respects paths with spaces, sets the working directory relative to the script, returns the exit status and gives an actionable missing-launcher error.
- Webcam mode defaults to device 0 and accepts --device N. Never ask for an IP or credentials or fall back to RTSP in webcam mode. Try a compatible Windows capture backend if the preferred one fails. Explain Windows desktop camera permissions and busy devices.
- Standard Start-Face.cmd supports --source camera, --channel 101 or 102, --port 554 and the existing local simulation. Reuse authenticated private RTSP, hidden password and latest-frame capture. Accept a bare private IPv4 address or safely parse a pasted HTTP(S) camera UI URL. Validate before requesting credentials. Never print credentials, authenticated URLs or raw backend errors.
- Use Python 3.12 x64 and a dedicated environment or a verified compatible existing environment. Keep dependencies small. On first setup download only missing public models from verified sources, validate hashes and install atomically. Keep all subsequent inference offline. Support --help, --enroll, --list-enrolled and --remove without opening any camera. Avoid fetching models for help or for anonymous counting that does not need them.

## 3. Enrollment

Use a private folder outside the project, for example %LOCALAPPDATA%\StaffFaceLab\Enrollment. Accept JPG, JPEG or PNG case-insensitively. Example files for one volunteer:

    DEV_A_FRONT.jpg
    DEV_A_LEFT.jpg
    DEV_A_RIGHT.jpg

Parse the final _FRONT, _LEFT or _RIGHT suffix from the filename stem. Preserve embedded underscores in DEV_A. Normalize case consistently and reject duplicate poses, unsafe identifiers, malformed files, missing angles, zero or multiple faces, unreliable landmarks, blur, underexposure, tiny faces and inconsistent subjects. Provide specific retake instructions. Prefer clear front and modest left/right turns around 20–30 degrees with both eyes visible. Three photos are an initial enrollment set. Do not claim that three suffice for every camera or pose.

Create a local enrollment command with dry-run validation and explicit confirmation before replacing an existing identity. Check cross-person duplicates and conflicting templates. Reject an ambiguous set and preserve the last valid gallery. Do not merge people automatically. Use immutable staff IDs with an optional separately configured HR employee mapping. Never infer a payroll ID from a filename. Support listing codes, revocation, re-enrollment, and removal of templates and any application-owned cached copies. Explain that original source photos remain under the operator's control. Never delete the operator's originals automatically.

## 4. Detection and matching

Reuse YuNet's original five landmark coordinates and boxes at camera resolution before rendering. Use OpenCV FaceRecognizerSF with SFace alignment, feature extraction, L2-normalized embeddings and cosine similarity. Start with CPU OpenCV DNN. Do not require CUDA or a training pipeline.

SFace model: https://media.githubusercontent.com/media/opencv/opencv_zoo/main/models/face_recognition_sface/face_recognition_sface_2021dec.onnx
Observed SHA-256: 0ba9fbfa01b5270c96627c4ef784da859931e02f04419c829e83484087c34e79
Observed size: 38,696,353 bytes. A synthetic OpenCV 4.12 probe returned a 112 × 112 aligned crop and a 128-component vector. Verify independently. Pin the license and model provenance, and flag unresolved commercial rights.

- Retain protected per-pose templates. Start with a normalized mean per employee for matching. Keep comparisons identity-level. If evaluating a best-template alternative, separately calibrate and report its false matches.
- Provide configurable minimum face size, quality limits, match threshold, separation from the second-best distinct identity, and temporal agreement. No forced nearest match. With a single enrolled identity enforce the absolute threshold and temporal checks without inventing a runner-up.
- A reasonable starting stability rule is agreement on 3 of the last 5 fresh, good-quality observations of the same unambiguous track within 1 second. Tune and document. Reject stale, conflicting and low-quality evidence. Never carry a name across a track switch, reconnect, long occlusion or ambiguous crossing. Do not assign one identity to two people simultaneously.
- Distinguish detector confidence from recognition similarity. Example on a private operator screen: DEV_A | SIM 0.72 | FACE 98%. Never present raw cosine similarity as probability of correct identity. Do not reveal the leading candidate when rejected. Use UNKNOWN, UNCERTAIN, CHECKING and LOW QUALITY. Allow a privacy display that hides codes and scores.
- Support a clearly marked, uncalibrated demo profile for immediate controlled testing. Label its events DEMO_ONLY. Do not allow uncalibrated matches to enter an approved attendance store. Include a calibration command or utility using separate volunteer probes and non-enrolled examples. Report false positive identification rate on unenrolled probes, missed and wrong identifications on enrolled probes, denominators and gallery size. Split calibration and evaluation by session. Never use enrollment pictures as evidence of live accuracy. Report insufficient evidence honestly.

## 5. Count people independently

Use the actual working object detector restricted to person. Face detection alone misses people turned away. Do not run two competing capture loops. Both paths must use the same timestamped frames or explicitly synchronized results. Reuse the detector before any UI display cap. Use short-lived local motion/overlap tracks without cross-camera re-identification. Associate faces with the upper portion of a person box using one-to-one assignments. Reject ambiguous pairs. Anonymous counting must work without a gallery, face matching or SFace.

Show separately:

- People visible now and faces visible now.
- Enrolled people matched now and unresolved people now.
- Session IN and OUT crossings for everyone.
- Distinct enrolled staff with accepted provisional crossings this session.
- Pending review count and active mode.

Use a configurable horizontal or vertical counting line with a direction arrow. Start with a horizontal line at 60% of frame height and downward motion as IN. Use a stable body anchor, a dead band, confirmed opposite-side transition and re-arming after leaving the band. Reset motion history on source/line changes and reconnect. Never count first appearance on one side, standing still, jitter, a stale frame or a lost track as a crossing. Handle genuine return trips without double counting. A person with an obscured face still contributes to counts. An unresolved crossing creates no named HR event. Do not claim unique anonymous visitors or current building occupancy.

## 6. Automatic event log and future HRIS integration

Use a local, protected, transactional test event store with an explicit retention policy. Exactly one provisional event per confirmed direction crossing with a stable unambiguous staff association. Require a fresh match near the crossing. No retroactive assignment from unrelated later frames. Deduplicate retries with a persistent unique event ID and an idempotency key tied to the crossing. Preserve legitimate OUT followed by IN. Handle process restart and clock changes.

Event fields should include event_id, staff_code or mapped test employee ID, event_time_utc, source alias, IN/OUT, review status, calibration version and model version. Show Asia/Manila time to the operator. No biometric vectors, images, unknown-person records or camera addresses in exports. Avoid retaining scores unless justified by an approved test policy.

Provide a local mock HRIS adapter, example payload with fictitious data and replay/idempotency tests. Implement local review, approve/reject and correction history without overwriting the original record. Demo approval is simulated. No live writes, payroll changes, production credentials, network integration or automatic clocking. A basic RGB face match is vulnerable to printed photos and phone replay. Multi-frame agreement is not liveness proof. Document the need for independently evaluated presentation-attack detection or an independent badge/PIN confirmation, an alternative attendance mechanism and human correction before any real employment use.

## 7. Privacy and reliability

Keep staff data outside source control, backups of the project and distribution ZIPs. On Windows use per-user access restrictions and OS-backed protection such as current-user DPAPI for persisted templates and sensitive event fields. No hardcoded key or silent plaintext fallback. If unavailable, allow an explicitly volatile demo or disable enrollment persistence with a clear explanation. Never record live video, unknown faces, face crops or debug screenshots. Do not upload biometrics or credentials. Limit all matching to the configured staff interaction area. Provide a visible staff-test notice, a documented deletion procedure, and automatic expiry for test records. Record unresolved DPO, HR and security reviews before live use. Operate offline, with a bounded queue and no stale identity overlay after loss of video.

## 8. Controls and commands

Document an on-screen H help panel. Provide F fullscreen, B boxes, N show/hide staff codes on the private operator display, C scores, K counts, D diagnostics, L edit line, I reverse direction, V mirror, R reset session counters with confirmation, Q exit. Reset must never erase saved events. Do not toggle staff processing on from anonymous mode through an accidental keypress.

These commands should work from PowerShell:

    .\Start-Face.cmd --help
    .\Start-Face.cmd --enroll "$env:LOCALAPPDATA\StaffFaceLab\Enrollment" --dry-run
    .\Start-Face.cmd --enroll "$env:LOCALAPPDATA\StaffFaceLab\Enrollment"
    .\Start-Face.cmd --list-enrolled
    .\Start-Face-Webcam.cmd
    .\Start-Face-Webcam.cmd --device 1 --staff-demo
    .\Start-Face.cmd --source webcam --device 0 --staff-demo
    .\Start-Face.cmd --source camera --channel 101 --staff-demo
    .\Start-Face.cmd --review
    .\Start-Face.cmd --remove DEV_A

## 9. Evidence and delivery

Exercise the real models using approved non-private fixtures and unit-test event logic with synthetic sequences. Include filenames containing underscores, rejected photos, failed replacement, revocation, corrupt model, one-person gallery, near ties, repeated frames, unknowns, ambiguous face/body association, two people crossing, back-facing person, loitering, entry then exit, reconnect, mirror inversion, count-only isolation, retry deduplication and no secrets in logs. Check regression tests for Mirror, Body and Object. Test all four webcam routes without network prompts, including device index 1. Verify Windows launchers on Windows when available. Distinguish native execution from static inspection.

Provide a 1/2/4-person field test plan and benchmark mode reporting actual decoded, person-detection, face-matching and displayed frame rates, dropped frames, and median/p95 processing time. Do not equate camera FPS with inference rate or application processing with glass-to-glass delay.

Review the result for privacy, recognition errors, count accuracy and reliability. Fix findings in scope. Deliver source, launcher scripts, setup and enrollment guide, test results, sanitized fixture-free ZIP, exact commands and limitations. Verify the ZIP in a fresh folder. Report PASS, PASS_SCOPED, PARTIAL or HOLD and separately classify live HRIS readiness. Never claim field accuracy, spoof resistance or attendance readiness from a webcam self-test.
