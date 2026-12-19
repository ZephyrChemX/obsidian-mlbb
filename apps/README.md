# Demo Pick Advisor (offline + prototipe ADB)

Folder ini berisi dataset, demo browser, dan prototipe pembacaan layar HP untuk rekomendasi **sinergi** dan **counter** hero MLBB.

## Isi

| File | Fungsi |
|---|---|
| `index.html` | Demo browser — input manual, rekomendasi langsung muncul. |
| `picks.js` / `picks.json` | Dataset 133 hero (sinergi, counter, avoid, meta tier). |
| `export_picks.py` | Membuat ulang JSON/JS dari cache data. |
| `download_icons.py` | Mengunduh 133 ikon hero ke `icons/`. |
| `calibrate.py` | Kalibrasi 10 kotak slot pick dari screenshot. |
| `live_advisor.py` | Prototipe ADB + template matching + overlay. |
| `slots.json` | Hasil kalibrasi (awalnya salinan `slots.example.json`). |
| `slots.example.json` | Contoh konfigurasi slot. |
| `test_frame.png` | Screenshot sintetis untuk menguji deteksi tanpa HP. |
| `requirements.txt` | Dependency Python. |

## Cara pakai demo browser

1. Buka `index.html` di browser.
2. Isi **Tim kamu** (mis. `Nana`) dan **Musuh** (mis. `Zilong`).
3. Rekomendasi muncul; lencana **Prioritas** menandai hero yang sekaligus sinergi tim dan counter musuh.

## Cara pakai prototipe ADB

### 1. Siapkan dependency

Sudah terpasang di venv repo:

```powershell
$py = 'C:\Users\msali\source\repos\api-mobilelegends\.venv\Scripts\python.exe'
& $py -m pip install -r 'C:\Users\msali\New folder\Abadi\Mobile Legends\apps\requirements.txt'
```

Butuh juga **USB debugging** aktif di HP dan `adb` di PATH. Kalau tidak ada di PATH, skrip otomatis memakai `adb` dari folder scrcpy/MAA yang sudah terinstall.

### 2. Uji deteksi tanpa HP

```powershell
& $py '...\apps\live_advisor.py' --image '...\apps\test_frame.png' --once --debug --no-overlay
```

Output yang benar:

```text
tim 1: Nana score=0.999
...
🟢 Nana → sinergi: Rafaela, Franco
🔴 Zilong → counter: Nana, Franco ⭐, Aldous, ...
```

### 3. Kalibrasi slot (sekali per resolusi HP)

Ambil screenshot saat phase draft, lalu gambar 5 kotak tim dan 5 kotak musuh:

```powershell
& $py '...\apps\calibrate.py' --adb
# atau pakai screenshot yang sudah ada:
& $py '...\apps\calibrate.py' --image frame.png
```

Klik-drag tiap slot, lalu **Simpan**. Hasilnya `slots.json`.

Kalau resolusi layar berubah, koordinat diskalakan otomatis dari field `screen`.

### 4. Jalankan live

```powershell
& $py '...\apps\live_advisor.py' --adb --interval 1.0
```

Akan muncul jendela **always-on-top** berisi rekomendasi. Tambahkan `--no-overlay` kalau ingin cetak ke terminal saja, `--debug` untuk melihat skor tiap slot.

Perkiraan kecepatan: **~0.45 detik per frame** setelah cache template terbentuk (10 slot, 133 hero).

## Cara regenerasi data

```powershell
& $py '...\apps\export_picks.py'
& $py '...\apps\download_icons.py'
```

Keduanya membaca cache di `%TEMP%\opencode\mlbb-cache` (hasil `crawl.py`).

## Arti field

- `synergy` — hero yang bagus dipick saat tim sudah punya hero ini (`relation.assist`, plus kebalikannya).
- `counters` — hero yang bisa dipick saat musuh memakai hero ini (`relation.weak`, plus kebalikan dari `relation.strong`).
- `avoid` — hero yang justru kuat dilawan hero musuh (`relation.strong`).
- `direct: true` — relasi berasal dari data hero itu sendiri; `false` — ditemukan dari data hero lain.
- `meta` — tier meta hero (S/A/B/C/D) dari skor WR + pick + ban.

## Batasan dan risiko

- Deteksi memakai **template matching ikon**, bukan OCR. Akurasi turun kalau ikon di game berbeda jauh dari ikon API (skin, border, efek), atau kalau slot tidak dikalibrasi.
- `threshold` 0.62 dan `stable_frames` 3 bisa diubah di `slots.json`. Naikkan threshold kalau sering salah deteksi; turunkan kalau banyak hero yang tidak terbaca.
- Prototipe ini **hanya membaca + menampilkan**. Jangan mengotomatisasi input atau injeksi ke game. Tools eksternal berisiko terhadap aturan akun/turnamen — pakai dengan bijak.
- Saat pengujian, HP belum terhubung (`adb devices` kosong), jadi kalibrasi dan uji lapangan masih perlu dilakukan dengan HP-mu.
