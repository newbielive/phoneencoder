# PhoneEncoder (prototype)

PhoneEncoder sends desktop frames and Windows system-audio loopback to an Android phone. The phone encodes the final MP4 using Android MediaCodec (H.264 video + AAC audio).

## Important limitations
- This is an experimental starter project, not a tested/release-ready recorder.
- Windows JPEG-compresses individual frames for transport. It does **not** encode an H.264/HEVC video stream. Android decodes the JPEG frames and performs the final H.264 encoding.
- 720p60 depends on the laptop's capture/JPEG performance, USB/Wi-Fi throughput, and the phone's sustained encoder performance. Start at 720p30 if frames drop.
- Android 13 restricts capture of protected content. Some apps/games may show black frames.
- Windows system audio is captured using WASAPI loopback via the `soundcard` Python package. The first prototype sends PCM audio separately; A/V synchronization and muxing require testing on the target device.

## Windows setup
1. Install Python 3.10–3.12 (64-bit).
2. Install ADB (Android platform-tools) and enable Developer options > USB debugging on the phone.
3. Connect USB and accept the debugging prompt, or put phone and laptop on the same trusted Wi-Fi network.
4. In PowerShell:

```powershell
cd windows
py -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

USB mode: `adb devices` must show the phone, then run:

```powershell
adb reverse tcp:5000 tcp:5000
adb reverse tcp:5001 tcp:5001
python sender.py --transport usb --fps 60 --width 1280 --height 720
```

Wi-Fi mode: find the laptop's LAN IPv4 address (`ipconfig`), open inbound TCP ports 5000 and 5001 in Windows Firewall on your private network, then run:

```powershell
python sender.py --transport wifi --phone-ip PHONE_IP --fps 60 --width 1280 --height 720
```

## Android setup
Open the `android` folder in Android Studio, let Gradle sync, install/run the app, and grant notification permission if requested. The app listens on TCP 5000 (JPEG frames) and 5001 (PCM audio). Start the phone app before the Windows sender.

For Wi-Fi, the Android app currently listens on all interfaces. Use the phone's LAN IP as `--phone-ip`.

## Status
The Windows sender and Android receiver are a prototype scaffold. Validate connectivity and frame/audio throughput before relying on it for important recordings. The Android code is intentionally minimal and should be treated as a development starting point.
