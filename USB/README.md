# USB camera test on Windows x64

The shortcuts here select video hardware ID **1B3F:2002**. A camera may call itself GENERAL - AUDIO. Windows can assign different indices to the same camera in DirectShow and Media Foundation. The selector looks up the hardware ID on each backend separately. It never guesses a different ID if the target is missing. This ID can be shared by different products. Disconnect extra units with the same ID before starting.

## Quick start

1. Keep your current installation. Extract the entire new AR archive to a separate writable directory such as C:\WM-USB\AR. Put the private staff archive in a different directory such as C:\WM-USB\Staff. Each archive stands alone. Avoid copying virtual environments between PCs. The original root launchers still support the existing RTSP or numeric webcam routes.
2. Connect the USB webcam, select webcam mode on the hardware if necessary and close Teams, browsers and Windows Camera. Install Python 3.12 x64 with the Windows py launcher. Internet is needed for initial Python packages and model setup per application. There is no camera password for USB video.
3. Open the USB subfolder. Double-click List-Cameras.cmd to see the available Windows video sources. Two entries on different backends can represent the same camera. Then run Check-Camera.cmd. It checks for nonempty frames without saving images or running AI. It ignores five startup frames, then measures the delivered rate over at least two seconds. A pass proves frame delivery only. Inspect motion, focus, brightness, field of view and delay in the live preview.
4. Run one of the following commands at a time from PowerShell at the top of the extracted AR folder. Press Q before switching. MediaPipe and object weights are provisioned on first use.

~~~powershell
.\USB\List-Cameras.cmd
.\USB\Check-Camera.cmd
.\USB\Start-Mirror.cmd
.\USB\Start-Body.cmd --poses 2
.\USB\Start-Object.cmd --classes person --max-objects 4
.\USB\Start-Object.cmd --benchmark 60 --display debug
~~~

In the separate staff folder, run the count-only test first. Only use the second command in the controlled staff test area described in STAFF.md with authorized volunteers. The local Windows account may already have an enrollment vault shared across installations. No enrollment or live HRIS upload is part of the USB setup.

~~~powershell
.\USB\Start-Face.cmd
.\USB\Start-Face.cmd --staff-demo
~~~

## Troubleshooting

- If the camera is absent from both lists, check the shutter, USB data cable, port, webcam mode and Windows Settings > Privacy & security > Camera > Let desktop apps access your camera. Test in Windows Camera and then close it. A working audio interface or a PnP status alone cannot confirm video.
- If one backend fails or stalls, exit and force the other one for the check and app. The default tries DirectShow first, then Media Foundation on failure. A driver that blocks inside open/read may need the window closed and a fresh start. Camera ordering is rechecked when the device is opened. Stop before physically switching cameras.
- For another USB camera, copy its ID from List-Cameras and override the preset. Some virtual cameras do not report USB IDs. For these use the original numeric webcam launcher after visually confirming the device. Use only one selector.
- The check reports frames delivered by the driver. Drivers may repeat identical frames. AI processing FPS can be lower. No particular resolution, illumination, frame rate or recognition accuracy is implied by a USB ID.

~~~powershell
.\USB\Check-Camera.cmd --usb-backend msmf
.\USB\Start-Mirror.cmd --usb-backend msmf
.\USB\Start-Mirror.cmd --usb-backend dshow
.\USB\Start-Mirror.cmd --usb-id 1234:5678
.\Start-Mirror-Webcam.cmd --device 0
~~~

Replace 1234:5678 with the listed ID. The shared selector uses [cv2-enumerate-cameras 1.4.0](https://pypi.org/project/cv2-enumerate-cameras/1.4.0/) (MIT, Yu He). The Windows x64 wheel hash is pinned in requirements.txt here. The USB route installs it in the active application venv if missing. Standard webcam and RTSP starts skip this installation. No microphone capture, driver updates, registry changes, camera configuration changes or scan of LAN devices are required.
