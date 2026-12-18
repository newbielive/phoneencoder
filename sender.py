"""PhoneEncoder Windows capture sender. Sends JPEG frames and PCM16 loopback audio to Android."""
from __future__ import annotations
import argparse
import queue
import socket
import struct
import threading
import time
import sys

import mss
import numpy as np
import soundcard as sc
from PIL import Image

VIDEO_PORT = 5000
AUDIO_PORT = 5001
AUDIO_RATE = 48000
AUDIO_CHANNELS = 2


def connect(host: str, port: int, retry: bool = True) -> socket.socket:
    while True:
        try:
            s = socket.create_connection((host, port), timeout=5)
            s.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
            s.settimeout(None)
            print(f"Connected to {host}:{port}")
            return s
        except OSError as e:
            if not retry:
                raise
            print(f"Waiting for phone on {host}:{port} ({e})")
            time.sleep(2)


def video_worker(host: str, width: int, height: int, fps: int, quality: int, stop: threading.Event):
    interval = 1.0 / fps
    monitor_index = 1
    with mss.mss() as capture:
        monitors = capture.monitors
        if len(monitors) <= monitor_index:
            raise RuntimeError("No desktop monitor was detected")
        monitor = monitors[monitor_index]
        print(f"Capturing display: {monitor['width']}x{monitor['height']} -> {width}x{height} @ {fps} FPS")
        while not stop.is_set():
            start = time.perf_counter()
            shot = capture.grab(monitor)
            image = Image.frombytes("RGB", shot.size, shot.rgb)
            if image.size != (width, height):
                image.thumbnail((width, height), Image.Resampling.BILINEAR)
                # Fit exactly to requested dimensions, preserving aspect ratio by letterboxing.
                canvas = Image.new("RGB", (width, height), (0, 0, 0))
                canvas.paste(image, ((width-image.width)//2, (height-image.height)//2))
                image = canvas
            import io
            buf = io.BytesIO()
            image.save(buf, format="JPEG", quality=quality, optimize=False)
            payload = buf.getvalue()
            timestamp_ns = time.monotonic_ns()
            try:
                s = connect(host, VIDEO_PORT)
                with s:
                    while not stop.is_set():
                        # One frame per connection is deliberately avoided; retain the stream.
                        break
                    s.sendall(struct.pack("!Iq", len(payload), timestamp_ns) + payload)
                    # Keep a persistent socket for subsequent frames.
                    while not stop.is_set():
                        now = time.perf_counter()
                        delay = interval - (now - start)
                        if delay > 0:
                            stop.wait(delay)
                        start = time.perf_counter()
                        shot = capture.grab(monitor)
                        image = Image.frombytes("RGB", shot.size, shot.rgb)
                        if image.size != (width, height):
                            image.thumbnail((width, height), Image.Resampling.BILINEAR)
                            canvas = Image.new("RGB", (width, height), (0, 0, 0))
                            canvas.paste(image, ((width-image.width)//2, (height-image.height)//2))
                            image = canvas
                        buf = io.BytesIO()
                        image.save(buf, format="JPEG", quality=quality, optimize=False)
                        payload = buf.getvalue()
                        s.sendall(struct.pack("!Iq", len(payload), time.monotonic_ns()) + payload)
            except OSError as e:
                if not stop.is_set(): print(f"Video connection lost: {e}; reconnecting")
                stop.wait(1)


def audio_worker(host: str, stop: threading.Event):
    try:
        speaker = sc.default_speaker()
        if speaker is None:
            raise RuntimeError("No default Windows playback device found")
        loopback = sc.get_microphone(id=str(speaker.name), include_loopback=True)
        print(f"Capturing system audio loopback: {speaker.name} ({AUDIO_RATE} Hz stereo)")
        while not stop.is_set():
            try:
                with connect(host, AUDIO_PORT) as s:
                    # SoundCard returns float32 samples in [-1, 1].
                    with loopback.recorder(samplerate=AUDIO_RATE, channels=AUDIO_CHANNELS, blocksize=960) as rec:
                        while not stop.is_set():
                            samples = rec.record(numframes=960)
                            pcm = (np.clip(samples, -1, 1) * 32767).astype("<i2", copy=False).tobytes()
                            s.sendall(struct.pack("!Iq", len(pcm), time.monotonic_ns()) + pcm)
            except OSError as e:
                if not stop.is_set(): print(f"Audio connection lost: {e}; reconnecting")
                stop.wait(1)
    except Exception as e:
        print(f"Audio capture unavailable: {e}", file=sys.stderr)
        print("Video capture can continue, but this recording will have no system audio.", file=sys.stderr)


def main():
    p = argparse.ArgumentParser(description="Send Windows desktop video and system audio to PhoneEncoder")
    p.add_argument("--transport", choices=("usb", "wifi"), default="usb")
    p.add_argument("--phone-ip", help="Android phone IP; required for Wi-Fi")
    p.add_argument("--fps", type=int, choices=(30, 40), default=30)
    p.add_argument("--width", type=int, default=1280)
    p.add_argument("--height", type=int, default=720)
    p.add_argument("--quality", type=int, default=70, help="JPEG quality 1-95 (default 70)")
    args = p.parse_args()
    if args.transport == "wifi" and not args.phone_ip:
        p.error("--phone-ip is required for Wi-Fi transport")
    if not 1 <= args.quality <= 95:
        p.error("--quality must be between 1 and 95")
    host = "127.0.0.1" if args.transport == "usb" else args.phone_ip
    if args.transport == "usb":
        print("USB mode expects: adb reverse tcp:5000 tcp:5000 and adb reverse tcp:5001 tcp:5001")
    stop = threading.Event()
    threads = [
        threading.Thread(target=video_worker, args=(host, args.width, args.height, args.fps, args.quality, stop), daemon=True),
        threading.Thread(target=audio_worker, args=(host, stop), daemon=True),
    ]
    for t in threads: t.start()
    print("Sending. Press Ctrl+C to stop.")
    try:
        while any(t.is_alive() for t in threads): time.sleep(.25)
    except KeyboardInterrupt:
        print("Stopping capture...")
        stop.set()
        for t in threads: t.join(timeout=3)

if __name__ == "__main__":
    main()
