# Walter Mart • entrance AR lab

For the Generalplus USB test (1B3F:2002), open [USB/README.md](USB/README.md) and double-click `USB\Check-Camera.cmd`. Use a clean extraction of the new package. Existing Hikvision and numeric webcam commands are unchanged.

Internal feasibility demo | 15 December 2026 | Windows x64 first

## WM-AR-02 • Live Objects

**Double-click `Start-Object.cmd`** in a fully extracted, writable folder on Windows x64. Install [Python 3.12 x64](https://www.python.org/downloads/windows/) with the `py` launcher first. Use a controlled bench, an isolated camera LAN, a live-view-only account and consenting participants. The original [Mirror](#first-run--mirror) and Body launchers are separate.

The first Object run creates `.object`, installs NumPy 2.2.6 and opencv-python 4.12.0.88 and verifies the selected model under `models/`. Allow access to PyPI, GitHub and their download hosts during setup. The ZIP excludes downloadable weights. **To provision before connecting the isolated camera LAN**, run the first line below in PowerShell; use the second only if you want Tiny. Each performs a real CPU forward pass without opening a camera. Keep the folder in place after setup. Installed models are checked by size and SHA-256 on every start. No internet is needed afterward for those models.

```powershell
.\Start-Object.cmd --setup
.\Start-Object.cmd --model tiny --setup
.\Start-Object.cmd --list-classes
```

Enter the camera address first, then the username and hidden password in the console. Type credentials literally, including special characters. Do not put them in a command, address, JSON or ticket. Accepted examples:

```text
192.168.0.200
http://192.168.0.200
https://192.168.0.200
http://192.168.0.200/doc/index.html
```

Only RFC1918 IPv4 is accepted (10/8, 172.16/12, 192.168/16). HTTP(S) input is parsed locally; the page is never visited. A valid web port is ignored. Use `--port 554` for RTSP over TCP; streams are `/Streaming/Channels/101` or `102`. Hostnames, public addresses, bare host:port, embedded credentials, queries, fragments, RTSP URLs and ambiguous input are rejected before the credential prompts.

### Owner commands

```powershell
.\Start-Object.cmd
.\Start-Object.cmd --classes person
.\Start-Object.cmd --classes person --max-objects 4
.\Start-Object.cmd --classes person --size large
.\Start-Object.cmd --size small
.\Start-Object.cmd --classes "backpack,handbag,suitcase,umbrella"
.\Start-Object.cmd --classes "person,backpack,handbag"
.\Start-Object.cmd --classes "cell phone,laptop,bottle" --size small,medium
.\Start-Object.cmd --confidence 0.70
.\Start-Object.cmd --classes all --max-objects 0
.\Start-Object.cmd --source webcam --device 0
.\Start-Object.cmd --channel 102
.\Start-Object.cmd --portrait
.\Start-Object.cmd --model tiny
.\Start-Object.cmd --roi 0.20,0.15,0.80,0.95 --sort largest --display debug
.\Start-Object.cmd --mirror --fullscreen --display clean
.\Start-Object.cmd --benchmark 60
.\Start-Object.cmd --benchmark 120 --headless --threads 8
.\Start-Object.cmd --source simulation --benchmark 60
```

`camera` is the default. Simulation expects the existing [loopback publisher](#optional-simulated-rtsp) at `rtsp://127.0.0.1:8554/lab`. `--help` lists switches. `--list-classes` needs neither a model nor a video source.

### While Live Objects has focus

Letters work in either case. Video keeps updating during selection.

| Keys | Action |
|---|---|
| 1 / 2 / 3 / 4 | All / humans / personal belongings / furniture and indoor objects |
| 5 / 6 / 7 / 8 | Electronics / food, beverages and tableware / animals / vehicles |
| 9 | Custom panel: `[` `]` change pages, 1–8 toggle rows, 0 clears the draft, Enter applies a nonempty selection, Esc cancels. The draft starts empty for All. |
| 0 | Reset class, size, thresholds, sorting, limit and zone |
| S / M / L / A | Small / medium / large / all sizes |
| + or = / - / U | Add or remove one slot / toggle no user limit and restore previous limit |
| [ / ] | Lower / raise score threshold by 0.05, clamped to 0.01–1 |
| B / C / N / Z | Toggle boxes / scores / class names / size and frame-area percentage |
| K / D / P | Count panel / diagnostics / cycle confidence, largest, smallest |
| Left drag / R / right click | Define or replace zone / disable or restore it / clear it |
| V / F / H | Mirror / fullscreen / help |
| W / X | Save preferences / restore built-ins in memory. Press W after X to persist. The loaded model runs until exit; model preference takes effect at next launch. |
| Q / Esc | Quit / dismiss open panel or drag first, otherwise quit. Ctrl+C stops headless runs. |

### Configuration and interpretation

`object_settings.json` uses the keys below. CLI overrides saved values, which override built-ins. Missing fields take defaults; malformed files, invalid types, unknown keys or invalid combinations fall back to defaults. W writes only the validated preference fields. Source, credentials, device, port, stream, portrait, fullscreen, thread count and measurement switches are session-only.

| Settings | Allowed values and defaults |
|---|---|
| `model`, `sort` | `nano` (default) or `tiny`; `confidence` (descending, default), `largest`, `smallest` |
| `confidence`, `nms` | 0.40 (0.01–1), 0.45 (IoU 0–1); `--confidence`, `--nms` |
| `classes`, `size` | JSON arrays of names, both default `["all"]`. CLI uses commas. `human`, `people` → `person`; `mobile`, `cellphone` → `cell phone`; `television` → `tv`. |
| `small_threshold`, `large_threshold` | 0.02 and 0.15; `--small-threshold` and `--large-threshold`, strictly ordered inside (0,1) |
| `max_objects` | 20; any integer 0–200. Zero removes the user limit; a hard 200 render ceiling remains. |
| `show_boxes`, `show_labels`, `show_confidence`, `show_counts` | true |
| `show_size`, `show_diagnostics`, `mirror` | false. Clean hides diagnostics, debug enables them. `--mirror` / `--no-mirror`. |
| `roi` | `null` or `[left, top, right, bottom]` from 0 to 1, positive width and height |

The active video is the full frame or the centered 9:16 `--portrait` crop (608 × 1080 from 1920 × 1080). Set Windows portrait orientation on a rotated TV. Draw the zone **after** selecting framing. Coordinates are relative to the unmirrored active image, excluding window margins. Mirroring reflects both zone and detections; resizing preserves aspect ratio. A clipped box center on or inside the zone qualifies. Changing framing can change what the same normalized zone represents.

Size = clipped box area / active frame area, measured before zone filtering. **Small** <2%, **medium** 2% to <15%, **large** ≥15%. `PERSON 98% | LARGE | 24.6%` means a detection score and image occupancy, not a guarantee or a physical height. Distance, crop and occlusion affect size.

**Detected** is valid boxes after confidence and independent per-class NMS. **Matching** applies class, size and center-in-zone filters, then counts the current processed frame. **Displayed** sorts and limits those matches. The count panel shows up to six leading classes and the number of other classes. Labels without room may be omitted to reduce overlap. These are instantaneous detections, not unique visitors, traffic or accumulated occupancy. Overlapping classes can survive, including conflicting predictions on one object. Reducing the limit, narrowing classes or enabling ROI reduces display work, not the fixed network input.

### Supported classes (contiguous YOLOX indices)

| IDs | Names in order |
|---|---|
| 0–9 | person, bicycle, car, motorcycle, airplane, bus, train, truck, boat, traffic light |
| 10–19 | fire hydrant, stop sign, parking meter, bench, bird, cat, dog, horse, sheep, cow |
| 20–29 | elephant, bear, zebra, giraffe, backpack, umbrella, handbag, tie, suitcase, frisbee |
| 30–39 | skis, snowboard, sports ball, kite, baseball bat, baseball glove, skateboard, surfboard, tennis racket, bottle |
| 40–49 | wine glass, cup, fork, knife, spoon, bowl, banana, apple, sandwich, orange, broccoli |
| 50–59 | carrot, hot dog, pizza, donut, cake, chair, couch, potted plant, bed |
| 60–69 | dining table, toilet, tv, laptop, mouse, remote, keyboard, cell phone, microwave, oven |
| 70–79 | toaster, sink, refrigerator, book, clock, vase, scissors, teddy bear, hair drier, toothbrush |

Belongings = 24–28; electronics = 62–67; indoor = 13, 56–61 and 68–79; food and beverage group = 39–55. A shopping bag is not a supported label. These weights cannot reliably distinguish brands, mall products or custom merchandise. Expect flicker, confusion, missed small objects and errors under occlusion or backlighting. Tiny is a comparison option, not a guarantee of superior field accuracy.

### Models, privacy and licenses

| Official YOLOX release 0.1.1rc0 | Bytes | SHA-256 |
|---|---:|---|
| [Nano](https://github.com/Megvii-BaseDetection/YOLOX/releases/download/0.1.1rc0/yolox_nano.onnx) | 3659407 | `c789161ed43c8269fcd4e67c67eeeb4e80c622da2eb296a20bc6007bd18a0b7d` |
| [Tiny](https://github.com/Megvii-BaseDetection/YOLOX/releases/download/0.1.1rc0/yolox_tiny.onnx) | 20219662 | `427cc366d34e27ff7a03e2899b5e3671425c262ea2291f88bb942bc1cc70b0f7` |

`object_models.py` handles setup separately before prompting. The CPU engine uses OpenCV DNN with OpenCL disabled, no CUDA, GPU provider or fallback. Following the [YOLOX ONNX demo](https://github.com/Megvii-BaseDetection/YOLOX/tree/main/demo/ONNXRuntime), both releases take `1×3×416×416` BGR float32 in 0–255, aspect-fit top left with 114 right/bottom padding. Output `1×3549×85`: strides 8/16/32, grid offsets for centers, exponential dimensions, objectness × class score with no second sigmoid. The implementation runs floating-point NMS per class, clips after NMS, rejects nonfinite geometry and guards against more than 8,192 expanded candidates.

Object runs locally in transient memory. No image export, recording, upload, telemetry, IDs, face or biometric analysis, profiling or movement histories. The only application outputs after setup are opt-in preferences and numeric benchmark summaries. The app never reconfigures CCTV. The camera connection uses the existing single latest-frame slot and quiet native diagnostics; passwords and authenticated URLs stay out of files and messages. RTSP/TCP is unencrypted. The bilingual notice describes the app only; camera/NVR retention, system capture, crash dumps and entrance privacy notices require separate operator review.

See [license inventory](docs/NOTICES.md) for YOLOX Apache-2.0 source, the open weight-rights question, MIT OpenCV packaging, OpenCV Apache-2.0, NumPy BSD and third-party binary terms, YuNet MIT and optional MediaPipe. This is an internal POC; commercial redistribution is not cleared.

### Measurement and validation

`--threads` accepts 1–64, default logical CPUs capped at 12. D shows a rolling window of up to 121 completions; timing is from the preceding frame. `--benchmark 60` or `120` runs after a network warm-up and three seconds of video warm-up. The first eligible completion sets the boundary; a completed run overwrites `object_benchmark.json` with aggregate numbers only. Keep settings fixed. Copy the report under a descriptive name before the next run. `--headless` skips drawing and GUI entirely (render = 0). A closed or interrupted run does not produce a new complete report.

Nominal FPS is decoder metadata. Decoded FPS is the consumed sequence delta / elapsed seconds; processed FPS counts distinct completed frames over the same interval. Skips = sequence delta minus completed frames. Inference = setInput + forward. Rendering includes scaling, mirror, overlays and compositing. Processing spans dequeue through composition, including preprocessing, decoding predictions, filters and drawing. Ready-to-composite adds time since the capture thread returned the decoded frame. P50/P95/max exclude GUI submission, scanout, transport, upstream camera buffers and sensor exposure. FPS includes waits between completions. No camera-to-panel latency claim follows. Compare under the same power, display, model and stream settings. See [Windows bench results](docs/WM-AR-02.md).

```powershell
.\.object\Scripts\python.exe -m unittest -v test_object_detection test_mirror
```

Run after Nano setup. Installed weights are tested offline. For the optional real-image comparison, provision Tiny too, download [YOLOX dog](https://raw.githubusercontent.com/Megvii-BaseDetection/YOLOX/main/assets/dog.jpg) as `wm-dog.jpg` and [MediaPipe pose](https://storage.googleapis.com/mediapipe-assets/pose.jpg) as `wm-pose.jpg` in an approved separate test directory, then set `$env:WM_TEST_IMAGES` to that folder before running tests. Tests check fixture hashes and never fetch images. No test pictures are in the ZIP.

### Troubleshooting Live Objects

- Check `py -3.12 -V`, 64-bit Python, available disk space and write permissions. For a moved/broken environment close Object and rename **only** `.object`, then rerun setup online. On Windows N check Media Feature Pack. For hash errors quarantine the named file in `models/` and repeat `--setup` for that model. Do not disable verification.
- For video failure, check IP, RTSP port, live-view rights, channel, session limit and codec. Try `--channel 102` or `--source webcam`. The app blanks stale video and retries before stopping. Avoid verbose logging with real credentials. No host discovery or camera changes are needed.
- For missing detections press 0, then A, and check the zone, framing and confidence. To discard a saved setup press X then W. If the keyboard seems inactive click the video and press Esc to close a panel first. Check operating-system camera permissions for USB devices.

### Owner acceptance checklist

1. Run both setup commands while online, then disconnect internet while keeping the private camera LAN. Double-click `Start-Object.cmd`, try a web page address, enter a live-view account and check for the privacy line. Verify the invalid-address path rejects input before credentials.
2. With consenting staff only, compare channel 101 and 102. Check one person, several people, crossings, backpacks, a bottle and a phone. Compare counts to a live observer; include an empty scene. Use 2, 3, 9 and 0. Try a four-person limit; check Matching vs Displayed.
3. Press Z, move nearer/further, test S/M/L/A, `[ ]`, U, +/− and P. Toggle B/C/N/K/D. Drag a zone, cross its center boundary, press R twice, V, resize and right-click. Verify a stationary box's size stays constant across zone changes.
4. Run `--portrait` on the intended monitor. Test F, H, Esc and Q. Test W, relaunch, check restored filters, then X and W. Inspect preferences for non-sensitive fields only.
5. Run visible 60 s and 120 s benchmarks, save each summary, then compare Tiny and headless under identical conditions. Check for stale frames, lag, readable labels, missed and false detections. Test loss/recovery on a controlled bench. Verify webcam separately.
6. Run `Start-Mirror.cmd` and `Start-Body.cmd` with consenting staff and check the original effects. Record aggregate observations only. Review licensing and privacy before public use.

## First run • Mirror

1. Use a controlled bench with consenting staff, a private camera LAN and no public viewers. Use an account that can view live video only. Keep the camera off the public internet. Do not change a shared CCTV recording profile without the operator's approval.
2. Extract the entire ZIP to a writable folder such as C:\WM-AR. Install [64-bit Python 3.12](https://www.python.org/downloads/windows/) with the Windows py launcher. From PowerShell in that folder, run the following. The first run needs internet for Python packages. Subsequent runs need only the camera LAN. The YuNet model ships in this folder.

~~~powershell
.\Start-Mirror.cmd
~~~

3. Enter the camera's private IPv4 address, live-view username and hidden password in the local console. The default is RTSP over TCP, port 554, /Streaming/Channels/101. The script accepts only RFC1918 camera IPs. It does not discover devices, enable ONVIF, modify settings or contact an NVR. Never paste credentials into chat, commands, source files or tickets.
4. Stand near the center, facing the camera. Allow space over the head. Move sideways, then try three and four people. Start in landscape to see the original framing. Test the portrait crop early. Turn the Windows display to Portrait in display settings for a rotated TV, then move the app to that display before fullscreen.
5. Keys while the video window is active — **1** winter, **2** summer, **3** cycle every 12 seconds, **D** diagnostics, **F** fullscreen, **Q** or **Esc** exit. The console prints aggregate measurements. Each detection is independent. No identity tracking or face recognition is implemented.

~~~powershell
# USB / laptop webcam as a quick control
.\Start-Mirror.cmd --source webcam
# Lower-resolution substream, useful for debugging
.\Start-Mirror.cmd --channel 102 --port 554
# Portrait crop centered on the physical play area
.\Start-Mirror.cmd --portrait --center 0.5 --clean
# Lower detection cost, then compare to 640 and 960 for smaller faces
.\Start-Mirror.cmd --size 480 --theme summer
# Fixed winter theme, 3 s warm-up, one 60 s report, with visible output
.\Start-Mirror.cmd --theme winter --seconds 60 --interval 65
~~~

The crop offset is relative to the available horizontal travel before mirroring. 0 is the leftmost crop and 1 is the rightmost. At 1920 × 1080 a full-height portrait crop keeps only 608 columns. A native portrait camera view or a wider video window in a designed portrait layout can preserve a group. Never stretch faces. Use --no-mirror if the upstream image already mirrors.

## Optional body and dense-face experiments

The second launcher creates its own environment because OpenCV and OpenCV Contrib both provide cv2. It downloads two Google .task files once and checks their SHA-256 hashes before use. The base demo needs neither file. Both environments use the CPU.

~~~powershell
# Winter hat and one torso coat. Include shoulders and hips.
.\Start-Body.cmd
# Two independent pose estimates
.\Start-Body.cmd --poses 2
# Compare face models only, after the optional setup
.\.body\Scripts\python.exe mirror.py --engine mesh --theme summer
.\.body\Scripts\python.exe mirror.py --engine crop --theme summer
~~~

The default YuNet path places a prop using eye angle, separation and box width. It considers the four largest detections, with confidence threshold 0.72. It skips unreliable eye geometry. Mesh uses MediaPipe on the frame. Crop runs MediaPipe separately on YuNet face regions. Both dense modes use iris centers for the same props, which makes comparison possible. The optional coat draws a torso polygon from visible shoulders and hips. Faces and bodies are independent. A hat can appear without a coat or vice versa. No pose is run in summer. Expect flicker, crossing errors and incorrect arm layering. There is no occlusion model, fabric simulation, 3D rig, expression trigger, campaign scheduler, persistent identity, power watchdog or kiosk service in this demo.

## Creative handoff

Drop an approved 8-bit RGBA **winter.png** or **summer.png** beside mirror.py and restart. Missing files use the original drawn props. Keep unused areas transparent. The midpoint between eyes is the origin, one eye separation is one unit and positive Y points down.

| Asset | Suggested canvas | Placement |
|---|---|---|
| winter.png | 1160 × 780 | x from −1.45 to +1.45, y from −2.35 to −0.40. Put the brim near the bottom. |
| summer.png | 912 × 300 | x from −1.14 to +1.14, y from −0.34 to +0.41. Center lenses at x ±0.50 and y 0. |

Try a small original festive design and a summer design first. Reserve licensed characters for cleared campaigns. For 3D, export a rigged GLB with documented origin, scale, material budget, expression names and attachment points. Re-test with final art.

## Interpreting measurements

- Source FPS is backend metadata. Decoded FPS uses increments of a locally assigned sequence number. It cannot detect duplicates created upstream. Processed FPS counts distinct consumed buffers through compositing, including time lost to waits and display calls between composites. This is not measured panel FPS.
- One latest-frame slot replaces pending frames. Skips count overwritten or otherwise unconsumed decoded buffers in the report window. Upstream codec or camera queues can still add latency. A stale window switches to a waiting screen during normal polling. After three consecutive failed openings or reads without a successful frame, the process exits. Do not rely on this for unattended operation.
- AR time begins after dequeuing a decoded frame. It includes crop, flip, resize, inference, props and privacy line. Frame-ready time additionally includes waiting in the latest-frame slot. Both stop before debug text, GUI submission, scanout and panel response. Neither measures the full optical path. The first completion after warm-up sets the window boundary.
- 3+ and 4 props are fractions of processed frames. They say nothing about correct placement, unique people or true presence. Use an observer to score misses, false positives, slipping and expression/pose alignment. Coat frames counts frames with at least one coat.
- Use the live display for acceptance rehearsals. Add --headless only for pipeline diagnosis. Keep one theme fixed per measurement. Use --warmup 10 --seconds 120 --interval 125 for a single two-minute sample. Record maximum as well as p95. The TOR does not authorize silently replacing a hard ceiling with p95.

## Optional simulated RTSP

For a controlled test on a single PC, use [MediaMTX v1.22.1](https://github.com/bluenviron/mediamtx/releases/tag/v1.22.1) and [FFmpeg](https://ffmpeg.org/download.html) separately. Put the executables on PATH. Use the included loopback-only configuration. Use a rights-cleared H.264 1080p file with genuine 30 fps motion and three to four consenting performers. Never create this clip by recording the mall feed. Open three PowerShell windows in this folder and run one line in each, in order.

~~~powershell
mediamtx.exe .\loopback.yml
ffmpeg.exe -re -stream_loop -1 -i .\lab30.mp4 -map 0:v:0 -an -c:v copy -rtsp_transport tcp -f rtsp rtsp://127.0.0.1:8554/lab
.\Start-Mirror.cmd --source simulation --seconds 120 --interval 125 --warmup 10 --theme winter
~~~

Stop the client first, then Ctrl+C the publisher and server. Keep the test computer private. The Windows launcher is independent of MediaMTX when using a camera. For a formal test, use a separate authorized generator on an isolated bench if generator overhead affects results. Adapt the test input under IT control. A repeated portrait is only a functional check.

## Troubleshooting and manual install

Check the private address, camera RTSP port, live-view permissions, enabled channel, simultaneous session limits and H.264 decoding first. A working web login alone does not confirm RTSP. Test ordinary H.264 before H.265 or smart codecs. Avoid changing shared CCTV settings. Try --source webcam to separate rendering from network issues. Leave the terminal open. Do not enable verbose network logs with real credentials. For a failed install, use a fresh extracted directory. A Windows N edition may need its Media Feature Pack.

~~~powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --only-binary=:all: -r requirements.txt
.\.venv\Scripts\python.exe test_mirror.py
.\.venv\Scripts\python.exe mirror.py --help
.\.venv\Scripts\python.exe mirror.py
~~~

On Linux x64 use Python 3.12 with a desktop and the equivalent venv/bin/python commands. For the optional environment install optional.txt instead of requirements.txt and run optional_models.py once.

## Privacy and licensing

This lab has no video writer, frame export, biometric database or cloud inference. Passwords are held in memory during the run. RTSP over TCP is unencrypted. Use an isolated lab network. Runtime buffers, graphics drivers, swap, crash dumps, endpoint monitoring, existing security recordings and screen capture require separate review. The overlay disclaimer describes the AR application alone. It does not replace an approved entrance notice, DPIA, DPA or a verified production privacy configuration. Never show unrelated bystanders on a public screen during testing.

The bundled [YuNet March 2023 model](https://github.com/opencv/opencv_zoo/tree/main/models/face_detection_yunet) is covered by YuNet-LICENSE.txt. Its SHA-256 is checked at startup. OpenCV, NumPy and optional MediaPipe are obtained separately from PyPI. Review all included binaries, codec obligations, model terms and content rights for client delivery and license transfer. MediaPipe framework licensing alone does not establish redistribution rights for each weight. Optional model URLs and digests are in optional_models.py. No sample portraits, proprietary characters or camera credentials are bundled.
