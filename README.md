# PhoneEncoder (development prototype)

PhoneEncoder is intended to record a Windows desktop and Windows system audio on an Android phone. The Windows side captures frames and loopback PCM; the phone is intended to perform H.264/AAC encoding and MP4 muxing.

## Current implementation status

- [x] Windows desktop capture sender (MSS + Pillow JPEG frames)
- [x] Windows WASAPI loopback audio sender (SoundCard PCM16 stereo, 48 kHz)
- [x] USB transport using ADB reverse (TCP 5000 video, TCP 5001 audio)
- [x] Android TCP listeners and basic frame/audio packet reception
- [ ] Android H.264 encoder integration
- [ ] Android AAC encoder integration
- [ ] MP4 muxing and A/V synchronization
- [ ] Background foreground-service recording and recording controls

**Important:** This version is not yet a usable recorder and does not create MP4 files. The Android receiver currently validates/decodes incoming JPEG frames and counts incoming audio bytes; it does not save them. Do not treat a successful connection as a completed recording.

## Design targets

- 1280x720
- 30 FPS default; 40 FPS selectable
- USB via ADB reverse
- Android-side H.264 + AAC encoding and MP4 output (planned)

Windows performs capture and lightweight JPEG compression only. Final video encoding is intended to happen on the phone. JPEG compression still consumes some laptop CPU; lower `--quality` if capture is too demanding.

## Windows setup

1. Install 64-bit Python 3.10–3.12.
2. Install Android Platform Tools and enable USB debugging on the phone.
3. Connect the phone and accept the USB debugging prompt.
4. From PowerShell in the repository's `windows` directory:

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
```

5. Start the Android app and press **Start receiver**.
6. In another PowerShell window, run:

```powershell
adb devices
adb reverse tcp:5000 tcp:5000
adb reverse tcp:5001 tcp:5001
python sender.py --transport usb --fps 30 --width 1280 --height 720
```

For 40 FPS, change `--fps 30` to `--fps 40`. If the laptop struggles, try `--quality 55` (default is 70).

Press Ctrl+C to stop the Windows sender, then **Stop receiver** in the Android app.

## Notes

- The sender captures the primary display. Multi-monitor selection is not implemented yet.
- Audio capture uses the current default Windows playback device loopback. Audio capture may fail on some driver configurations.
- Android protected content may appear black due to platform capture restrictions.
- This is a development prototype. Test connectivity and performance before relying on it.
