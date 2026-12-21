# Engineering notes • 15 December 2026

Linux x86-64 virtual CPU environment reporting Intel Xeon Platinum 8573C. Python 3.12, OpenCV 4.12.0.88 CPU, NumPy 2.2.6, two OpenCV threads. Optional MediaPipe 0.10.35 CPU. No camera, laptop GPU, Windows GUI, real shoppers or TV were available here. Windows x64 Python 3.12 dependency resolution passed for both sets. Direct native Windows execution remains unverified.

## RTSP loopback

MediaMTX v1.22.1 with loopback.yml and FFmpeg H.264/TCP. The fixture repeats four copies of [MediaPipe's test portrait](https://storage.googleapis.com/mediapipe-assets/portrait.jpg) in one row. Each copy is 480 × 600 with 240 px padding above and below. Nominal 1920 × 1080 at 30 FPS, no motion, no audio. This tests four image regions and overlay throughput only. Frames do not represent distinct shoppers. No GUI. The warmer ran for three seconds. Winter and summer cycled every five seconds. The first two runs encoded on the fly on this same virtual host, the last two used a pre-encoded two-second loop with stream copy.

| Publisher | Detection long edge | Time s | Decode FPS | Process FPS | Skips | AR p50 / p95 / max ms | Ready to composite p95 ms |
|---|---:|---:|---:|---:|---:|---:|---:|
| Live encode | 640 | 19.95 | 29.62 | 26.17 | 69 | 30.7 / 52.2 / 197.0 | 71.7 |
| Live encode | 480 | 19.99 | 30.02 | 26.82 | 64 | 21.7 / 57.6 / 149.1 | 71.7 |
| Stream copy | 640 | 29.99 | 29.97 | 26.24 | 112 | 30.3 / 62.1 / 145.6 | 81.4 |
| Stream copy | 480 | 29.97 | 29.99 | 29.36 | 19 | 17.3 / 34.3 / 80.1 | 40.2 |

Every measured processed frame drew four props. No connection interruptions during those four measurements. None demonstrated sustained 30 processed FPS or a hard 50 ms maximum. These are individual short runs on a shared machine. Variance and load matter. No inference about a laptop, crowd accuracy, formal tracking, GPU speed or screen latency follows.

To reproduce the stream-copy fixture in a private test directory, obtain the public portrait above for permitted testing. Its SHA-256 is a6f11efaa834706db23f275b6115058fa87fc7f14362681e6abe14e82749de3e. Run this on that sample only. Then use the loopback setup in README.md.

~~~powershell
ffmpeg -loop 1 -framerate 30 -i portrait.jpg -vf "scale=480:600,split=4[a][b][c][d];[a][b][c][d]hstack=inputs=4,pad=1920:1080:0:240:color=0x20334a,format=yuv420p" -threads 2 -c:v libx264 -preset ultrafast -tune zerolatency -g 30 -an -t 2 lab30.mp4
.\Start-Mirror.cmd --source simulation --seconds 30 --interval 35 --cycle 5 --headless --size 480
~~~

## Still-image tests

640 inference long edge, one uncompressed input per test, three warm-up calls followed by twenty samples. AR time includes drawing the privacy line. These independent microbenchmarks cannot be substituted for the RTSP runs.

| Method | Fixture | Props on last call | Median / p95 ms |
|---|---|---|---:|
| YuNet | Four-up | 4 | 31.4 / 48.7 |
| Face Landmarker | Single portrait | 1 | 23.0 / 36.9 |
| Face Landmarker | Four-up | 0 | 6.7 / 11.2 |
| YuNet then Face Landmarker per region | Four-up | 4 | 152.3 / 215.0 |
| YuNet plus Pose Lite | [Pose test image](https://storage.googleapis.com/mediapipe-assets/pose.jpg) | 1 hat and 1 coat | 145.5 / 273.1 |

The very fast zero-detection result is a failure. Keep the dense and body paths experimental. Re-evaluate with real framing, diverse people, crossings, masks, glasses, moving arms, partial bodies, backlighting, 1 m height and the final display. Only use approved participants. Retain an observer score sheet and engineering counters, never participant images or biometric vectors.
