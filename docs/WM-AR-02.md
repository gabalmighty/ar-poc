# WM-AR-02 | Engineering turnover

**Result: PASS_SCOPED — Windows CPU and local RTSP simulation.** Live Hikvision, webcam, physical display acceptance and commercial licensing are pending. See the [Owner checklist](../README.md#owner-acceptance-checklist) and [notices](NOTICES.md).

## Design

`Start-Object.cmd` isolates dependencies in `.object`. `object_detection.py` owns input validation, display loop and aggregate metrics. `object_models.py` retrieves only missing selected weights and checks the exact bytes loaded by `object_engine.py`. `object_filters.py` implements COCO names, settings and per-frame selection. `object_controls.py` and `object_overlay.py` handle keyboard, mouse and presentation. `object_settings.json` contains only display/detection preferences. `requirements-object.txt` pins the two runtime packages. Tests: `test_object_detection.py` plus the original `test_mirror.py`.

The only changes in `mirror.py` factor out its private IPv4 validation and expose nominal FPS from its existing `Capture` thread. The Object app imports the capture path without constructing the AR engine. The single replaceable slot and per-consumption sequence numbers prevent an inference queue and repeated rendering of stale decoded frames. Capture can still experience upstream network or codec buffering.

## Measured on Windows x64

Intel Core i5-12500H, Python 3.12.10 x64, NumPy 2.2.6, OpenCV 4.12.0.88 CPU DNN, 12 OpenCV threads. No GPU path. MediaMTX 1.22.1, FFmpeg on this host, TCP loopback, 1920 × 1080 H.264, nominal 25 FPS. A four-second synthetic zoom of a public YOLOX still provided changing image content. This is a pipeline workload rather than evidence about shoppers, low light, mall motion or accuracy. No camera frames were used.

| Run | Seconds | Decoded / processed | Decoded / processed FPS | Skipped | Processing p50 / p95 / max ms | Infer p50 ms | Render p50 ms | Ready to composite p95 ms |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Nano, clean, windowed | 60.150 | 1517 / 1396 | 25.220 / 23.209 | 121 | 37.371 / 45.094 / 67.836 | 35.001 | 1.268 | 72.832 |
| Tiny, headless | 10.049 | 252 / 178 | 25.076 / 17.712 | 74 | 56.064 / 57.615 / 60.300 | 55.008 | 0 | 100.487 |
| Nano, portrait, mirrored, fullscreen debug | 5.036 | 126 / 120 | 25.018 / 23.827 | 6 | 37.732 / 45.716 / 59.705 | 34.640 | 2.130 | 75.826 |

No interruptions in these measurements. The publisher and decoder may deliver bursts, so rates over completion windows can vary from nominal. The default run skipped about 8% of decoded frames. It did not sustain every frame at 25 FPS. These unequal runs are not a controlled comparison of model accuracy or a claim of sensor-to-display latency. See [measurement boundaries](../README.md#measurement-and-validation).

Separate memory check: a Python process ran Nano inference, filters and 1152 × 648 composition on the same resized 1080p public sample 301 times. Windows `GetProcessMemoryInfo` reported working set 86.8 MiB at indices 30, 150 and 300; peak 90.4 MiB. This excludes RTSP and GUI and is not a long-duration leak test.

### Reproduce the simulation

Use the public `wm-dog.jpg` described in README in a separate lab folder. Keep generated files out of distribution. With FFmpeg available, generate the test stimulus:

```powershell
ffmpeg -loop 1 -framerate 25 -i wm-dog.jpg -vf "scale=1440:1080,pad=1920:1080:240:0,zoompan=z='1.05-0.05*cos(on*PI/50)':x='iw/2-iw/zoom/2':y='ih/2-ih/zoom/2':s=1920x1080:fps=25:d=1,format=yuv420p" -threads 2 -c:v libx264 -preset ultrafast -tune zerolatency -g 25 -an -t 4 dog25.mp4
```

Start `mediamtx.exe .\loopback.yml` from the project, then from the lab folder run `ffmpeg -re -stream_loop -1 -i dog25.mp4 -an -c:v copy -rtsp_transport tcp -f rtsp rtsp://127.0.0.1:8554/lab`. Run each command from the project. Keep the default settings, copy each aggregate report before starting the next, then stop the publisher and server.

```powershell
.\Start-Object.cmd --source simulation --benchmark 60
.\Start-Object.cmd --source simulation --model tiny --benchmark 10 --headless
.\Start-Object.cmd --source simulation --portrait --mirror --display debug --fullscreen --benchmark 5
```

## Review and qualification

1. **Vision:** both official files passed byte count, digest and real forward checks at 416 square with 3,549 × 85 predictions. Grid, channel order, confidence product, class-specific NMS, clipping and exact size boundaries were tested. Both found a bicycle and dog in the YOLOX sample and a person in the MediaPipe pose sample (Nano 91.7%, Tiny 92.7%). Tiny also produced cat/dog and truck/car conflicts on the first sample. Treat competing labels as a counting limitation. These few examples are not a precision/recall evaluation.
2. **Performance:** reusable letterbox and NCHW buffers; vectorized grid math; limited rendering and numeric samples only. A Windows polling change avoids an extra scheduler wait after processed frames. Throughput and memory measurements above.
3. **Windows:** the launchers ran on Windows x64. The object environment passed `pip check`; `--setup`, class listing, model integrity, normal GUI, fullscreen portrait and headless paths were exercised. No system package or driver change.
4. **Privacy:** reviewed prompt order, percent encoding, log suppression and export fields. Mock decoder failures verified redaction. No live credentials were used. Confirm real login with the Owner.
5. **UI:** inspected landscape and portrait composites with public fixtures. Checked dark/bright frames, controls, transformed zone and reset behaviour in tests. Physical keyboard/mouse feel, screen glare, viewing distance, orientation and installation location require Owner acceptance.
6. **Regression:** 20 Object tests and 5 original AR tests passed together with both fixtures. The original 5 tests also passed independently in `.venv` and `.body`. Both original Windows launchers completed 3-second warmed headless loopback runs with zero interruptions (Mirror 24.89, Body 24.92 processed FPS). The dog fixture did not exercise successful human prop placement. MediaPipe emitted native initialization warnings; no application failure.
7. **Licenses:** packaged notices and separated downloadable models. See [open rights questions](NOTICES.md).

## Recommended next sprint

Qualify real stream 101 and 102 on the intended power profile and TV. Use a live observer for class-specific misses, conflicting labels and false positives; adjust thresholds for the entrance and measure the optical path independently. If CPU throughput is inadequate after thread tuning, conduct a separate provider-verified ONNX Runtime CUDA comparison. Resolve rights and privacy approvals before deployment.
