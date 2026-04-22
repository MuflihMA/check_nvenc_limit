#!/bin/bash

MODE=$1

MAX_SESSIONS=20
TMPDIR=$(mktemp -d)
PIDS=()
SUCCESSFUL=0
FAILED_AT=0

CPU_LIMIT=85
LOAD_MULTIPLIER=1.5

cleanup() {
    echo ""
    echo ">> Cleaning up..."
    for pid in "${PIDS[@]}"; do
        kill "$pid" 2>/dev/null || true
    done
    rm -rf "$TMPDIR"
}
trap cleanup EXIT

if [[ -z "$MODE" ]]; then
    echo "Usage: $0 [gpu|cpu]"
    exit 1
fi

if ! command -v ffmpeg &>/dev/null; then
    echo "[ERROR] ffmpeg not found"
    exit 1
fi

NPROC=$(nproc)
LOAD_LIMIT=$(echo "$NPROC * $LOAD_MULTIPLIER" | bc)

get_cpu_percent() {
    awk '/cpu / {
        idle=$5; total=$2+$3+$4+$5+$6+$7+$8
        print total, idle
    }' /proc/stat > /tmp/_cpu1
    sleep 0.5
    awk '/cpu / {
        idle=$5; total=$2+$3+$4+$5+$6+$7+$8
        print total, idle
    }' /proc/stat > /tmp/_cpu2
    awk 'NR==FNR{t1=$1;i1=$2;next} {
        dt=$1-t1; di=$2-i1
        printf "%d\n", 100*(dt-di)/dt
    }' /tmp/_cpu1 /tmp/_cpu2
}

get_load_avg() {
    awk '{print $1}' /proc/loadavg
}

echo "============================================"
echo "  MODE: $MODE"
echo "============================================"

for i in $(seq 1 $MAX_SESSIONS); do

    if [[ $i -gt 1 ]]; then
        echo "Waiting 5s before session $i..."
        sleep 5
    fi

    LOG="$TMPDIR/session_${i}.log"

    if [[ "$MODE" == "cpu" ]]; then
        CPU_NOW=$(get_cpu_percent)
        LOAD_NOW=$(get_load_avg)

        if (( CPU_NOW > CPU_LIMIT )); then
            echo "[STOP] CPU too high ($CPU_NOW%)"
            FAILED_AT=$i
            break
        fi

        OVER_LOAD=$(awk -v l="$LOAD_NOW" -v lim="$LOAD_LIMIT" 'BEGIN{print (l>lim)?1:0}')
        if [[ "$OVER_LOAD" == "1" ]]; then
            echo "[STOP] Load too high ($LOAD_NOW)"
            FAILED_AT=$i
            break
        fi

        CMD=(
            ffmpeg -hide_banner -loglevel error
            -re -stream_loop -1
            -f lavfi -i "color=c=black:s=1280x720:r=25"

            -c:v libx264
            -preset ultrafast
            -tune zerolatency
            -pix_fmt yuv420p
            -bf 0
            -g 30
            -keyint_min 30
            -sc_threshold 0
            -b:v 1500k
            -maxrate 1500k
            -bufsize 3000k
            -threads 0

            -f null -
        )
    fi

    if [[ "$MODE" == "gpu" ]]; then
        CMD=(
            ffmpeg -hide_banner -loglevel error
            -re -stream_loop -1
            -f lavfi -i "color=c=black:s=1280x720:r=25"

            -vf format=bgr24
            -c:v h264_nvenc
            -preset p1
            -tune ull
            -pix_fmt yuv420p
            -bf 0
            -g 30
            -keyint_min 30
            -sc_threshold 0
            -b:v 1500k
            -maxrate 1500k
            -bufsize 3000k
            -rc cbr

            -f null -
        )
    fi

    "${CMD[@]}" > "$LOG" 2>&1 &
    PID=$!
    PIDS+=("$PID")

    sleep 0.5

    if kill -0 "$PID" 2>/dev/null; then
        SUCCESSFUL=$i
        echo "[OK] Session $i started (PID $PID)"
    else
        FAILED_AT=$i
        echo "[FAIL] Session $i failed"
        tail -5 "$LOG"
        break
    fi

done

echo ""
echo "========== RESULT =========="

if [[ $FAILED_AT -gt 0 ]]; then
    echo "Stable sessions: $SUCCESSFUL"
    echo "Failed at:       $FAILED_AT"
else
    echo "All $MAX_SESSIONS sessions running"
fi

echo "Running... press Ctrl+C to stop"

while true; do
    sleep 5
done