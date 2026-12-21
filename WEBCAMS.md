# Windows webcam starters for the AR lab

Extract the whole AR ZIP to a writable folder. See README.md for Python 3.12 x64, first-run package/model downloads and controls. Each original launcher still defaults to the private camera prompt. For a local camera, double-click a `-Webcam.cmd` or use PowerShell:

```powershell
.\Start-Mirror-Webcam.cmd
.\Start-Body-Webcam.cmd --device 1 --poses 2
.\Start-Object-Webcam.cmd --device 1 --classes person
```

Device 0 is the default. The wrappers force `--source webcam` last. They require no camera network address or credentials. If capture fails, the shared reader retries DirectShow and Media Foundation on Windows. Check Settings → Privacy & security → Camera → Camera access and Let desktop apps access your camera. Close other video apps, check the physical shutter and try another device index. Press Q in the video window. This ZIP omits saved user preferences; Object starts with built-ins and W creates its settings file.

## Select a USB camera by hardware ID

Use [USB/README.md](USB/README.md) for the dedicated 1B3F:2002 shortcuts, video device listing, capture test, backend choice and other USB IDs. From a clean extraction, run `USB\Check-Camera.cmd` first. Run `python package_lab.py` from source to rebuild WM-USB-AR.zip and WM-USB-Staff.zip. Older archives in the repository predate these shortcuts.
