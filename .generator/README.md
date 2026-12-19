# Generator catatan build

Folder ini disembunyikan dari Obsidian (diawali titik). Isinya skrip yang membuat ulang seluruh catatan di `Mobile Legends/`.

## Cara update data

Butuh Python 3.12 dan `httpx`. Contoh memakai venv repo API:

```powershell
$py = 'C:\Users\msali\source\repos\api-mobilelegends\.venv\Scripts\python.exe'

# 1. Unduh ulang data (resume otomatis; cache di %TEMP%\opencode\mlbb-cache)
& $py .\crawl.py

# 2. Tulis ulang catatan (134 hero + index + lane + tier list)
& $py .\generate_vault.py --out 'C:\Users\msali\New folder\Abadi\Mobile Legends'
```

`crawl.py` memakai jeda satu request agar tidak diblokir WAF arena.rone.dev. Untuk menyegarkan **semua** file yang sudah ada (misal patch baru), pakai:

```powershell
& $py .\crawl.py --force
```

`--force` juga mengunduh ulang katalog, termasuk `heroes.json` — penting saat ada hero baru. Skrip ini juga mengambil `/trends` tiap hero untuk grafik WR 7 hari.

## Build 6 item

Data build dari API hanya berisi 3–4 item inti. Generator melengkapinya menjadi 6 item:

- **Data** — item inti dari build dengan OP score tertinggi (win rate + pick rate).
- **Saran** — boots + 1–3 item pelengkap. Boots dipilih dari lane (jungle/roam/movement) dan role; item pelengkap dipilih dari stat yang dibutuhkan skill hero, tipe damage (physical/magic/hybrid), lalu role.
- Untuk role Tank, dua slot saran diisi pertahanan; Support diisi utility/heal + pertahanan; damage dealer diisi power spike + sustain/pertahanan.
- Hero dengan 4 item inti hanya mendapat 1 item saran tambahan supaya totalnya tetap 6.

Item `Lantern of Hope` (milik Floryn) hanya ada di endpoint katalog dasar, bukan `expanded`; karena itu `equipment_base.json` ikut dibaca.

## Rumus

- OP score build: `100 × (0.70 × win + 0.30 × pick)`, dengan `win = (WR − 50%) / 10%` dan `pick = pick_rate / 10%`, masing-masing dibatasi 0–1.
- Meta score hero: `100 × (0.60 × win + 0.25 × pick + 0.15 × ban)` dengan batas 45% WR, 5% pick, 30% ban.
- Tier: S ≥ 80, A ≥ 65, B ≥ 50, C ≥ 35, sisanya D.
- Confidence build: pick rate / 3% → low / medium / high.
- Tren 7 hari: selisih WR antara entri tertua dan terbaru dari endpoint `/trends`.

Sumber: [arena.rone.dev](https://arena.rone.dev), rank `all`.
