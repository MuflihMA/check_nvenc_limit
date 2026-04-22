# NVENC & CPU Limit Probe

Script sederhana untuk mengukur batas kemampuan sistem dalam menangani video pipeline berbasis FFmpeg, baik menggunakan GPU Nvidia (NVENC) maupun CPU.

* Limit **NVENC (GPU encode)**
* Limit **CPU (decode / processing)**

---

## Tujuan

Di banyak kasus (CCTV analytics, RTSP, DeepStream, dll) kegagalan pipeline sering disebabkan oleh limit hardware, bukan bug.

Contoh:

* 12 stream jalan normal
* 13 stream gagal / error

Biasanya penyebabnya:

* Limit NVENC (GPU)
* CPU overload

Script ini dibuat untuk verifikasi langsung, bukan asumsi.

---

## Mode

### 1. GPU (NVENC)

* Spawn beberapa proses ffmpeg
* Menggunakan encoder `h264_nvenc`
* Jalan paralel
* Berhenti saat NVENC tidak bisa handle session baru

Tujuan:

> Mengetahui jumlah maksimal concurrent NVENC session

---

### 2. CPU
Menjalankan ffmpeg dengan software encoding `(libx264)`
Memantau: 
* CPU usage (%)
* Load average
* Akan berhenti otomatis jika melewati threshold

Default limit:
* CPU: 85%
* Load: jumlah_core × 1.5


Tujuan:

> Menentukan batas aman jumlah proses berbasis CPU sebelum overload

---

## Cara Pakai

### Bash

```bash
chmod +x check_encoder_limit.sh
```

GPU:

```bash
./check_encoder_limit.sh gpu
```

CPU:

```bash
./check_encoder_limit.sh cpu
```

---

### Python

```bash
python3 check_encoder_limit.py gpu
python3 check_encoder_limit.py cpu
```

---

## Requirement

* Linux
* ffmpeg

Untuk GPU mode:

* GPU NVIDIA
* ffmpeg support NVENC

Cek:

```bash
ffmpeg -encoders | grep nvenc
```

---

## Interpretasi Hasil

Contoh output:

```
[OK] Session 1 started
[OK] Session 2 started
[OK] Session 3 started
[FAIL] Session 4 failed
```

Artinya:

```
Max NVENC session = 3
```

---

## Referensi & Penjelasan

### 1. NVIDIA Video Codec SDK

https://docs.nvidia.com/video-technologies/video-codec-sdk/13.0/read-me/index.html

Isi penting:

* NVENC adalah **hardware encoder terpisah dari CUDA core**
* Jumlah encoder terbatas oleh hardware
* Ada batas jumlah sesi encode yang bisa berjalan bersamaan

Implikasi:

> GPU usage rendah tidak berarti masih bisa nambah encode session

---

### 2. NVENC Support Matrix

https://developer.nvidia.com/video-encode-decode-support-matrix

Isi penting:

* Setiap GPU punya:

  * jumlah NVENC engine
  * capability encode/decode berbeda
* Tidak semua GPU bisa handle jumlah stream yang sama

Implikasi:

> Limit tiap device memang berbeda, bukan bug di aplikasi

---

### 3. Diskusi komunitas (Reddit)

https://www.reddit.com/r/PleX/comments/1afeno2/nvidia_quietly_increased_nvenc_limit_again_from_5/

Isi penting:

* NVIDIA pernah menaikkan limit NVENC di consumer GPU (misalnya dari 3 → 5)
* Perubahan ini tidak selalu jelas di dokumentasi
* Banyak user mengalami perbedaan behavior antar driver/GPU

Implikasi:

> Limit NVENC bisa berubah tergantung driver / GPU → perlu dites langsung

---

## Kesimpulan dari Referensi

* NVENC punya **limit session nyata**
* Limit tersebut:

  * tergantung GPU
  * bisa berubah antar driver
* CPU tidak punya hard limit, tapi akan degrade performanya

---

## Catatan

* Jangan dijalankan bersamaan dengan pipeline production
* Gunakan hanya untuk testing
* Stop dengan `Ctrl + C` (akan auto cleanup)

---

## Ringkas

Kalau multi-stream gagal:

* kemungkinan besar bukan bug
* tapi limit hardware (NVENC / CPU)

Script ini membantu memastikan batas tersebut secara objektif.
