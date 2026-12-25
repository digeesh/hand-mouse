# GestureMouse

## Live web app

**[Open GestureMouse](https://gesturemouse-mcrm.onrender.com/)**

## Native Android app

**[Download GestureMouse for Android (APK)](https://github.com/digeesh/hand-mouse/releases/download/android-1/GestureMouse-Android.apk)**

Install the APK on Android 8.0 or newer. Open GestureMouse, enable its accessibility service in Android settings, then start hand tracking and grant camera access. Android may require you to allow restricted settings for a sideloaded app. Use the floating Stop button to end tracking.

Open palm moves the pointer, a pinch taps, two fingers held performs a long press, a fist moved then opened drags, and three fingers moving vertically scrolls. Camera processing stays on the device. The APK is a debug-signed build for direct installation.

Use the link on a phone, tablet, or computer. Tap **Start camera**, allow camera access, and enable the virtual pointer to practice gestures.

## Web version and Render deployment

The browser version lives in `web/src`. It uses MediaPipe hand landmarks locally and provides a virtual pointer in the practice workspace. A website cannot control the operating system cursor. Use the Windows application below for system-wide pointer control.

Run the web tests and build with Node.js 20 or newer

```sh
npm ci
npm test
npm run build
```

The build downloads the pinned hand model and verifies its SHA-256 checksum. Serve `dist` over HTTPS or localhost to enable camera access. Camera frames remain on the visitor's device.

For Render, create a Blueprint from this repository using `render.yaml`. The static site builds with `npm ci && npm run build` and publishes `dist`. Render provides HTTPS on its site URL.

## Windows desktop application

**[Download GestureMouse for Windows (ZIP)](https://github.com/digeesh/hand-mouse/releases/download/windows-1/GestureMouse-Windows.zip)**

Extract the ZIP, open the GestureMouse folder, and run `GestureMouse.exe`. This download targets 64-bit Windows laptops and PCs. Allow camera access if Windows asks. Press F8 to enable control and Esc to pause.

A local Windows camera pointer with adaptive motion filtering, guided reach calibration, optional dwell clicking and live tracking diagnostics.

## Start

1. Install **64-bit Python 3.11** from https://www.python.org/downloads/ with the Python launcher enabled.
2. Extract the entire ZIP to a writable folder.
3. Double-click **Run.cmd**. The first launch installs dependencies into a local .venv folder and requires internet access.
4. Allow desktop camera access in Windows Settings if prompted. If the preview is blank, select another camera number and press Restart.
5. Hold one hand in view. Press **F8** or click **Enable mouse** to activate control. Show a relaxed hand to arm it.

## Gestures

| Gesture | Action |
| --- | --- |
| Open palm | Move the pointer |
| Touch thumb to index | Left click |
| Two fingers up | Right click |
| Fist | Hold the left button to drag. Open your hand to release |
| Three fingers up, move vertically | Scroll |
| F8 | Toggle pointer control |
| Esc | Pause control or cancel calibration |

## Studio features

- **Adaptive response** adjusts filtering as the hand moves. Smoothing controls the baseline response.
- **Gesture profile** defaults to palm gestures. Classic mode uses index-finger movement, thumb-index pinch for click or drag, thumb-middle pinch for right click, and two fingers for scrolling.
- **Reach calibration** pauses control. Move your hand to each comfortable corner in the requested order and press F9 or click Capture. Keep the hand visible. The four samples define the screen mapping.
- **Dwell click** is optional and off by default. Hold the pointer still for 1.2 seconds to click once. Move away to rearm.
- **Diagnostics** show frame rate, detected gesture and the thumb-to-index distance relative to palm size.
- **Safety** releases the left button when tracking is lost and requires a relaxed hand to rearm. Moving the physical mouse to the top-left corner also pauses control.

Preferences and calibration are saved locally under %LOCALAPPDATA%\HandMouse\settings.json. The camera feed is processed locally. Close the window to stop the camera. The primary monitor is mapped.

## Development

Run Setup.cmd to reinstall dependencies. To run the camera-independent tests from PowerShell in the project folder

```powershell
.\.venv\Scripts\python.exe -m unittest discover -v
```

The main application is in app.py, gesture logic is in gestures.py, and preferences are in settings.py.
