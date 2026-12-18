import argparse, socket, struct, time, threading, sys
import cv2, mss, numpy as np

VIDEO_PORT = 5000
AUDIO_PORT = 5001


def connect(host, port):
    while True:
        try:
            s = socket.create_connection((host, port), timeout=10)
            s.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
            print(f"Connected to {host}:{port}")
            return s
        except OSError as e:
            print(f"Waiting for receiver {host}:{port}: {e}")
            time.sleep(2)


def send_audio(host, stop):
    try:
        import soundcard as sc
    except Exception as e:
        print("Audio capture unavailable; install soundcard:", e)
        return
    while not stop.is_set():
        try:
            speaker = sc.default_speaker()
            mic = sc.get_microphone(id=str(speaker.name), include_loopback=True)
            sock = connect(host, AUDIO_PORT)
            with mic.recorder(samplerate=48000, channels=2, blocksize=960) as rec:
                print("System-audio loopback active (48 kHz stereo PCM16)")
                while not stop.is_set():
                    data = rec.record(numframes=960)
                    pcm = np.clip(data, -1, 1)
                    pcm = (pcm * 32767).astype('<i2').tobytes()
                    sock.sendall(struct.pack('!I', len(pcm)) + pcm)
        except Exception as e:
            print("Audio reconnect:", e)
            time.sleep(2)
        finally:
            try: sock.close()
            except Exception: pass


def main():
    ap = argparse.ArgumentParser(description='PhoneEncoder Windows frame/audio sender')
    ap.add_argument('--transport', choices=['usb', 'wifi'], default='usb')
    ap.add_argument('--phone-ip', help='Phone LAN IP for Wi-Fi mode')
    ap.add_argument('--fps', type=int, default=60)
    ap.add_argument('--width', type=int, default=1280)
    ap.add_argument('--height', type=int, default=720)
    ap.add_argument('--jpeg-quality', type=int, default=75)
    args = ap.parse_args()
    if args.transport == 'wifi' and not args.phone_ip:
        ap.error('--phone-ip is required for Wi-Fi mode')
    host = '127.0.0.1' if args.transport == 'usb' else args.phone_ip
    stop = threading.Event()
    threading.Thread(target=send_audio, args=(host, stop), daemon=True).start()
    frame_interval = 1.0 / max(1, args.fps)
    sock = None
    frame_no = 0
    try:
        with mss.mss() as sct:
            mon = sct.monitors[1]
            print(f"Capturing monitor {mon['width']}x{mon['height']} -> {args.width}x{args.height}")
            while True:
                start = time.perf_counter()
                try:
                    if sock is None:
                        sock = connect(host, VIDEO_PORT)
                    raw = np.asarray(sct.grab(mon))
                    bgr = cv2.cvtColor(raw, cv2.COLOR_BGRA2BGR)
                    frame = cv2.resize(bgr, (args.width, args.height), interpolation=cv2.INTER_AREA)
                    ok, encoded = cv2.imencode('.jpg', frame, [cv2.IMWRITE_JPEG_QUALITY, args.jpeg_quality])
                    if not ok: continue
                    payload = encoded.tobytes()
                    # Header: 4-byte network-order JPEG length + 8-byte monotonic timestamp (ns)
                    header = struct.pack('!IQ', len(payload), time.monotonic_ns())
                    sock.sendall(header + payload)
                    frame_no += 1
                    if frame_no % 120 == 0:
                        print(f"Sent {frame_no} frames; latest JPEG {len(payload)//1024} KiB")
                except (OSError, ConnectionError) as e:
                    print("Video reconnect:", e)
                    try: sock.close()
                    except Exception: pass
                    sock = None
                    time.sleep(1)
                elapsed = time.perf_counter() - start
                if elapsed < frame_interval:
                    time.sleep(frame_interval - elapsed)
    except KeyboardInterrupt:
        print("Stopping")
    finally:
        stop.set()
        if sock:
            sock.close()

if __name__ == '__main__': main()
