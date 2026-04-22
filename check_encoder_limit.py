import subprocess
import tempfile
import os
import signal
import sys
import time

MODE = sys.argv[1] if len(sys.argv) > 1 else None

MAX_SESSIONS = 20
TMPDIR = tempfile.mkdtemp()
PIDS = []
SUCCESSFUL = 0
FAILED_AT = 0

CPU_LIMIT = 85
LOAD_MULTIPLIER = 1.5


def cleanup(signum=None, frame=None):
    print("\n>> Cleaning up...")
    for p in PIDS:
        try:
            p.kill()
        except Exception:
            pass
    try:
        os.rmdir(TMPDIR)
    except Exception:
        pass
    sys.exit(0)


signal.signal(signal.SIGINT, cleanup)
signal.signal(signal.SIGTERM, cleanup)


if not MODE:
    print("Usage: script.py [gpu|cpu]")
    sys.exit(1)


def check_ffmpeg():
    try:
        subprocess.run(["ffmpeg", "-version"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except FileNotFoundError:
        print("[ERROR] ffmpeg not found")
        sys.exit(1)


check_ffmpeg()

NPROC = os.cpu_count()
LOAD_LIMIT = NPROC * LOAD_MULTIPLIER


def get_cpu_percent():
    def read_cpu():
        with open("/proc/stat") as f:
            parts = f.readline().split()
            total = sum(map(int, parts[1:8]))
            idle = int(parts[4])
            return total, idle

    t1, i1 = read_cpu()
    time.sleep(0.5)
    t2, i2 = read_cpu()

    dt = t2 - t1
    di = i2 - i1

    return int(100 * (dt - di) / dt)


def get_load_avg():
    with open("/proc/loadavg") as f:
        return float(f.read().split()[0])


print("============================================")
print(f"  MODE: {MODE}")
print("============================================")

for i in range(1, MAX_SESSIONS + 1):

    if i > 1:
        print(f"Waiting 5s before session {i}...")
        time.sleep(5)

    log_file = os.path.join(TMPDIR, f"session_{i}.log")

    if MODE == "cpu":
        cpu_now = get_cpu_percent()
        load_now = get_load_avg()

        if cpu_now > CPU_LIMIT:
            print(f"[STOP] CPU too high ({cpu_now}%)")
            FAILED_AT = i
            break

        if load_now > LOAD_LIMIT:
            print(f"[STOP] Load too high ({load_now})")
            FAILED_AT = i
            break

        cmd = [
            "ffmpeg", "-hide_banner", "-loglevel", "error",
            "-re", "-stream_loop", "-1",
            "-f", "lavfi", "-i", "color=c=black:s=1280x720:r=25",

            "-c:v", "libx264",
            "-preset", "ultrafast",
            "-tune", "zerolatency",
            "-pix_fmt", "yuv420p",
            "-bf", "0",
            "-g", "30",
            "-keyint_min", "30",
            "-sc_threshold", "0",
            "-b:v", "1500k",
            "-maxrate", "1500k",
            "-bufsize", "3000k",
            "-threads", "0",

            "-f", "null", "-"
        ]

    elif MODE == "gpu":
        cmd = [
            "ffmpeg", "-hide_banner", "-loglevel", "error",
            "-re", "-stream_loop", "-1",
            "-f", "lavfi", "-i", "color=c=black:s=1280x720:r=25",

            "-vf", "format=bgr24",
            "-c:v", "h264_nvenc",
            "-preset", "p1",
            "-tune", "ull",
            "-pix_fmt", "yuv420p",
            "-bf", "0",
            "-g", "30",
            "-keyint_min", "30",
            "-sc_threshold", "0",
            "-b:v", "1500k",
            "-maxrate", "1500k",
            "-bufsize", "3000k",
            "-rc", "cbr",

            "-f", "null", "-"
        ]
    else:
        print("Invalid mode. Use 'cpu' or 'gpu'")
        sys.exit(1)

    log = open(log_file, "w")

    process = subprocess.Popen(cmd, stdout=log, stderr=log)
    PIDS.append(process)

    time.sleep(0.5)

    if process.poll() is None:
        SUCCESSFUL = i
        print(f"[OK] Session {i} started (PID {process.pid})")
    else:
        FAILED_AT = i
        print(f"[FAIL] Session {i} failed")

        log.close()
        with open(log_file) as f:
            print("".join(f.readlines()[-5:]))

        break


print("\n========== RESULT ==========")

if FAILED_AT > 0:
    print(f"Stable sessions: {SUCCESSFUL}")
    print(f"Failed at:       {FAILED_AT}")
else:
    print(f"All {MAX_SESSIONS} sessions running")

print("Running... press Ctrl+C to stop")

while True:
    time.sleep(5)