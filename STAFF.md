# WM-HRIS-01 · private staff laboratory / Owner UAT

For the Generalplus USB test (1B3F:2002), open [USB/README.md](USB/README.md) and double-click `USB\Check-Camera.cmd`. Use a clean extraction of the new package. Existing Hikvision and numeric webcam commands are unchanged.

**Internal test only.** Display a notice before the lane: **Staff-only volunteer test · face matching and provisional crossing records · no attendance decisions · ask the operator for the alternative route or deletion.** Keep the monitor private. Use only informed, consenting adults, a dedicated view and an observer able to stop the test. Stop if anyone else could enter the view. Never use a mixed entrance. This package is separate from the public AR purpose and its §3.5 prohibition on a retained facial database. Do not include it in a public build.

## 1. Setup and offline check

Use Windows x64, a dedicated standard Windows account, a writable local folder and Python 3.12 x64 with `py`. Start PowerShell in the folder containing both ZIPs. Extract once to **new** directories. All subsequent commands through section 7 run in the staff directory.

```powershell
py -3.12 -V
Expand-Archive .\WM-USB-Staff.zip -DestinationPath "$env:USERPROFILE\Staff Lab"
Set-Location "$env:USERPROFILE\Staff Lab"
.\Start-Face.cmd --help
.\Start-Face.cmd --setup
.\Start-Face.cmd --setup --staff-demo
.\Start-Face.cmd --list-enrolled
```

The first invocation builds `.staff` using NumPy 2.2.6 and opencv-python 4.12.0.88. Allow PyPI and the GitHub release/media download hosts for setup. Help needs no weights; plain setup verifies Nano only. Staff setup verifies all three models, including an SFace synthetic alignment/feature check. Neither setup opens video. Models are size- and SHA-256-checked before atomic installation; existing bad files stop setup. Quarantine only the corrupt weight and repeat the corresponding setup. For a broken venv close the app, rename `.staff` and rerun setup. Keep the directory in place after installation.

Disconnect internet, keeping only the isolated camera LAN if required. Repeat both setup commands offline. Expect `Verified YOLOX Nano / CPU` and a second report including `YuNet + SFace 112x112 / 128`. The first list should be empty on a fresh profile. A nonempty list means a **shared Windows profile vault across extractions**; confirm ownership before proceeding. Only one staff command at a time. Exit video with Q before management. Plain counting never opens this vault.

## 2. Anonymous baseline — before enrollment

Run individually, Q between runs:

```powershell
.\Start-Face-Webcam.cmd
.\Start-Face-Webcam.cmd --device 1
.\Start-Face.cmd --source webcam --device 0 --benchmark 60
```

Device 1 requires a second camera. There must be no IP or password prompt. Check Windows Settings → Privacy & security → Camera → Camera access and Let desktop apps access your camera. Close busy video apps, check physical shutters and Windows N Media Feature Pack. The shared reader tries the default backend, DirectShow and Media Foundation on failure.

Expect **COUNTS ONLY** and disabled face, match, unresolved, distinct staff and pending counters. N and C cannot enable identity. Start with an empty lane. Frame whole bodies with enough room for the **box center** to move from above 57% to below 63% of image height. Stay clearly on each side for at least two processed frames. Check one IN moving downward, one OUT returning, no increment on first appearance, standing, jitter inside the band, stopping short, disappearing or reappearing on the other side. Repeat with the volunteer facing away. These are instantaneous detections and session transitions, not unique visitors or occupancy.

## 3. Enrollment, failure recovery and mapping

```powershell
$lab = "$env:LOCALAPPDATA\StaffFaceLab"
$photos = "$lab\Enrollment"
New-Item -ItemType Directory -Force $photos
```

Use a private, non-synced fixed-drive folder outside every project, without links. Keep originals accessible only to the operator. Place one clear, distinct JPEG/JPG/PNG per pose (≤20,000,000 bytes each) directly in it. First use `DEV_A_FRONT.jpg`, `DEV_A_LEFT.jpg`, `DEV_A_RIGHT.jpg`. Upper/lowercase extensions and code letters are accepted. Face the camera, then turn about 20–30° each way; keep both eyes and mouth visible, head level, evenly lit and sharp. Use one large unobstructed face. A three-picture set is a starting point only. The pose check uses nose displacement relative to the eyes, not measured degrees.

```powershell
.\Start-Face.cmd --enroll "$photos" --dry-run
.\Start-Face.cmd --list-enrolled
.\Start-Face.cmd --enroll "$photos"
.\Start-Face.cmd --list-enrolled
.\Start-Face.cmd --map-employee DEV_A TEST_001
```

Expect no change after dry run; after commit expect `DEV_A`. Mapping is optional, for future mock events only. Clear with `--map-employee DEV_A -`. Use immutable fictitious codes, never names or payroll IDs. Start with an ASCII letter; max 24 letters, digits and single internal underscores. Do not reassign retired codes. There is no inferred mapping or automatic merging.

Test negatives in a separate operator-controlled batch: missing angle, duplicate suffix with another extension, obscured/blurred photo and the same subject under another code. Each must fail with the gallery intact. Repeating a valid existing batch requires typing `REPLACE`; cancel once, list again, then confirm a valid retake if desired. A failing set aborts the entire batch. For additional volunteers use only their three files in a fresh batch. A suspected conflict requires inspection and retake. No application photo copies are created.

## 4. Private operator display and sources

```powershell
.\Start-Face.cmd --source webcam --device 0 --staff-demo
.\Start-Face-Webcam.cmd --device 1 --staff-demo
.\Start-Face-Webcam.cmd --staff-demo --privacy --roi 0.15,0.05,0.85,0.95
.\Start-Face.cmd --source camera --channel 101 --port 554 --staff-demo
.\Start-Face.cmd --source camera --channel 102 --staff-demo
.\Start-Face.cmd --source camera --staff-demo --vertical --line 0.50 --reverse
```

Start with a webcam. For authorized camera testing use the private camera LAN only. Default is camera, 101, port 554. Test a public IP first: it must stop before credentials. Relaunch with a bare RFC1918 IPv4 such as `192.168.0.200`, or `https://192.168.0.200:8443/doc/index.html`. Only the host is extracted locally. No credentials, query, fragment or RTSP URL in the address. Type a live-view-only username and hidden password only at the console prompts. Do not put them in commands, logs or tickets. RTSP/TCP is unencrypted. Test authorized connection loss: expect blank waiting screen, retries, no carried name or phantom crossing after recovery; persistent failures stop the app. Restart if needed.

For counts-only CCTV run `.\Start-Face.cmd --source camera`. After the mode banner, expect `Camera private IPv4 or web address (no credentials):`, then `Live-view-only username:`, then `Camera password (hidden):`. Enter each value and press Enter. The password shows no characters or asterisks while typing.

Optional simulation: use three separate terminals in the staff folder, with separately provisioned MediaMTX v1.22.1, FFmpeg and an approved local H.264 motion clip. Do not create footage from a mall feed.

```powershell
mediamtx.exe .\loopback.yml
ffmpeg.exe -re -stream_loop -1 -i .\lab30.mp4 -map 0:v:0 -an -c:v copy -rtsp_transport tcp -f rtsp rtsp://127.0.0.1:8554/lab
.\Start-Face.cmd --source simulation --benchmark 60
```

Stop client first, then Ctrl+C publisher and server. Use staff mode on simulation only with separately authorized staff-only material.

| Key | Expected behavior |
|---|---|
| H / F / Q | Help panel / fullscreen / quit |
| B / K / D | Boxes and labels / counters / rolling rates and processing p95 |
| N / C | Toggle codes / scores independently on the private display; `--privacy` starts with both off |
| L, then `[`, `]`, T, then L | Enter line editing, move −/+2% in unmirrored coordinates, rotate, finish |
| I / V | Reverse IN / reflect display including arrow, preserving physical directions |
| R then Y | Clear session counts, distinct set and tracks; another key cancels. Saved events remain. |

Expect **DEMO_ONLY / UNCALIBRATED**. `FACE` is YuNet detector confidence; `SIM` is cosine similarity to a gallery centroid, **not** correctness probability. Rejected faces never show a candidate. Check `CHECKING`, `UNKNOWN`, `LOW QUALITY` and `UNCERTAIN`. Faces outside the gold interaction rectangle are excluded. Person counting uses the entire frame. `--roi left,top,right,bottom` is normalized to the unmirrored frame (default whole dedicated lane). A smaller ROI cannot make a mixed public entrance suitable.

The CPU path uses one latest-frame slot and one analysis in flight. Nano person detections before display limits drive short overlap tracks (IoU ≥0.24, no competing links). Face centers must pair uniquely in the upper 45% of a body. YuNet's five landmarks are mapped back to camera pixels for alignment, before display transforms. Each 128-vector is L2-normalized; one normalized mean per staff code is compared. No maximum-over-templates mode. Enrollment rejects within-person pair scores below .32, pose-to-mean below .60, replacement centroid below .50, other-person means ≥.42 or cross-pose similarities ≥.52. These are conservative experimental gates, not validated operating points.

Session-only defaults: `--confidence .40 --min-face 64 --face-score .80 --light 50 --sharpness 45 --threshold .55 --margin .08 --agreement 3 --line .60 --band .03`. Light is mean grayscale; sharpness is Laplacian variance on a 112² patch. A single identity still requires absolute similarity and temporal agreement. With multiple identities the lead must also beat the runner-up by the margin. Require 3 consecutive fresh agreeing observations within 1 s (configurable 2–5); reject gaps over 600 ms, exact repeated buffers in the one-second window, poor quality, conflicts and duplicate identity claims. A named crossing needs the same accepted identity on both consecutive opposite-side confirmation frames. No later assignment, no persistence for anonymous crossings. Direction/line changes discard tracks. Motion ambiguity deliberately loses continuity and may undercount. A camera facing exits may see only backs on entry.

## 5. Owner field scorecard

Use an observer with an aggregate tally, no video, screenshots, codes or scores in field notes. Fix camera, line, lighting and thresholds for each run. Repeat each workload at least five times per source/profile. Record expected versus displayed visible people/faces at predetermined stops, each direction, named correct/wrong/missed, anonymous false names, duplicates, unresolved, pending, distinct, interruptions and processing measurements. Check against the observer after each run.

| Participants | Procedure and expected result per clean pass |
|---|---|
| 1 | Enrolled volunteer stands still until matched: zero events. Walk IN, OUT, IN with stable visible face: 2 IN / 1 OUT, 3 pending, 1 distinct. Turn away for a return: OUT increments, no name. Repeat with non-enrolled volunteer: zero named events. |
| 2 | Separate lanes, one enrolled and one unknown walking opposite directions: 1 IN / 1 OUT, only the confidently identified crossing eligible. Repeat side-by-side and then overlapping; no swapped or simultaneous duplicate code. |
| 4 | Two enrolled, two unregistered including one back-facing. In separated paths, two IN and two OUT, up to two correctly associated named events. Repeat with occlusion, turns, loitering and varied lights; count misses separately. |

Test all keys, line reversal, partial view, confirmed reset and recovery. Count a missed crossing or wrong face as a failure for that trial. Stop on any false attribution, privacy leak or stale identity. Preserve only aggregate observations; do not infer operational rates from these small runs.

```powershell
.\Start-Face-Webcam.cmd --benchmark 60
.\Start-Face-Webcam.cmd --staff-demo --benchmark 60
.\Start-Face.cmd --source camera --channel 101 --staff-demo --benchmark 120
```

Visible benchmark runs end automatically and print numeric summaries only. First inference completion establishes the boundary. Decoded FPS = consumed decoder sequence delta / elapsed. Person FPS counts processed frames; matching FPS counts frames with an actual gallery comparison, not faces, so may be zero. Displayed FPS counts fresh `imshow` submissions. Dropped = decoded minus processed (includes repeats and overwritten buffers); processed-but-not-shown is separate. Median/p95 ms span dequeue through analysis, event writes, drawing and GUI submission when applicable. These exclude upstream queues, panel scanout and exposure; neither camera metadata nor these numbers measure glass-to-glass delay.

## 6. Calibration and review

Use two independent later sessions; never enrollment shots, transformations of them, or neighboring frames from the same session. Under `$lab\Probes` create `calibration\DEV_A`, `calibration\UNKNOWN`, `evaluation\DEV_A` and `evaluation\UNKNOWN` (add each other enrolled code). Use volunteer probes in the appropriate group. **Leave evaluation empty while tuning**; select and lock settings using calibration first. Then populate evaluation with held-out images and run once. The tool rejects exact decoded image reuse, not all transformed duplicates.

```powershell
.\Start-Face.cmd --calibrate "$lab\Probes" --threshold 0.55 --margin 0.08
.\Start-Face.cmd --review
.\Start-Face.cmd --replay
.\Start-Face.cmd --replay
```

Each session reports gallery size, denominators, unenrolled false identifications and FPIR, enrolled misses and wrong identifications separately, including their rates. Unreadable/quality failures count as no identification and are tallied; zero denominators give `null`. This is single-image screening, not end-to-end tracking accuracy. No setting promotes the profile beyond DEMO_ONLY.

Review shows Manila time, immutable original and ordered history. Use the row number, e.g. `approve 1`, `reject 1`, `correct 1 DEV_A OUT`, `approve 1`, then Enter on an empty line. Correction adds a new pending revision. Approval is simulated. R/Y in video must not erase this history. `--replay` copies original provisional messages only into an encrypted local mock inbox by event ID; the second replay must add zero. No production connector exists. Example fictitious payload:

```json
{"event_id":"5f14da89-c686-4f60-8f80-f4c33fc90166","staff_code":"DEV_A","test_employee":"TEST_001","event_time_utc":"2026-12-16T01:15:00+00:00","source_alias":"WEBCAM","direction":"IN","review_status":"PENDING","scope":"DEMO_ONLY","calibration_version":"uncalibrated-v1-000000000000","model_version":"YuNet-202303/SFace-202112/YOLOX-Nano-0.1.1rc0"}
```

## 7. Revoke and close out

```powershell
.\Start-Face.cmd --remove DEV_A
.\Start-Face.cmd --list-enrolled
```

Repeat for each test code. Confirm revoked volunteers are no longer matched. Re-enrollment uses section 3. Removal clears the stored templates, photo digests and mapping; historical events remain subject to expiry. Vault is `%LOCALAPPDATA%\StaffFaceLab\Vault\demo.sqlite`, restricted to the current Windows user with current-user DPAPI on payloads. No plaintext fallback. IDs, row counts and SQLite structure are not encrypted. Session timing uses a monotonic clock; UTC controls record dates and expiry. Use a correctly synchronized clock. Test events, history and mock copies expire after **7 days**, templates and mappings after **30 days** from enrollment/replacement. Cleanup runs on the next vault open and every minute in staff video; no background service runs while closed.

For immediate **complete** erasure, close staff commands, confirm no other authorized test requires this profile's data, then remove just `"$lab\Vault"` including any SQLite side files. This destroys all test records for the account. The operator separately controls/deletes originals, probes and backups per consent. The program never deletes those files. Do not sync, back up or redistribute biometric data. DPAPI does not protect against compromise of the logged-in account. Review camera/NVR retention, OS dumps, paging, screen capture and endpoint controls separately.

## 8. AR regression (separate package)

From the directory containing the ZIPs:

```powershell
Expand-Archive .\WM-USB-AR.zip -DestinationPath "$env:USERPROFILE\AR Lab"
Set-Location "$env:USERPROFILE\AR Lab"
.\Start-Mirror-Webcam.cmd --device 0
.\Start-Body-Webcam.cmd --device 1
.\Start-Object-Webcam.cmd --device 1 --classes person
```

Check winter/summer props, coat and Object controls; repeat indices 0 and 1 where available. Verify original CCTV defaults with the three original launchers on the authorized LAN. Expect no staff identity UI or staff vault access. See the AR README for separate provisioning.

**Live HRIS: HOLD.** No clocking, pay, discipline, absence or access decisions. RGB recognition can accept a printed photo or phone replay. Temporal agreement is not liveness. Require independent presentation-attack evaluation or independent badge/PIN confirmation, a non-biometric alternative, human review/correction and appeal, representative evaluation, plus DPO/privacy impact, HR, security, retention and commercial rights sign-off before any employment use.
