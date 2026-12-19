# Obsidian — Mobile Legends

Bagian vault Obsidian berisi build sheet **134 hero Mobile Legends**. Repo ini hanya folder `Mobile Legends/` — catatan pribadi di vault utama **tidak ikut ter-upload**.

## Cara pakai

### Opsi 1 — dibuka langsung sebagai vault

1. Clone repo ini.
2. Di Obsidian: **Open folder as vault** → pilih folder hasil clone.
3. Buka `Mobile Legends.md` sebagai halaman utama.

### Opsi 2 — disalin ke vault yang sudah ada

Salin isi repo ini ke dalam folder `Mobile Legends/` di vault-mu, lalu buka `Mobile Legends.md`.

## Isi

```text
Mobile Legends.md     # halaman utama: Top 20 OP, pergerakan WR 7 hari, tabel semua hero
Tier List.md          # tier meta S–D
Lane - *.md           # 5 halaman indeks per lane
Heroes/               # 134 catatan hero (satu per hero)
apps/                 # demo pick advisor + dataset + prototipe ADB
.generator/           # skrip crawl & generate (disembunyikan Obsidian)
```

Tiap catatan hero berisi:

- statistik WR/pick/ban + meta score,
- **build lengkap 6 item** (3–4 item inti dari data + boots + saran editor),
- emblem, talent dengan penanda kecocokan, dan battle spell,
- **tren WR 7 hari**, scaling skill, combo, sinergi, dan counter,
- build alternatif serta build di lane lain.

File `Heroes/CLAUDE.md` adalah catatan hero **Claude**, bukan file instruksi.

## Sumber data

[arena.rone.dev](https://arena.rone.dev), rank `all`, snapshot **2026-12-19**, versi game `2.1.18`. Relasi sinergi/counter berasal dari data komunitas API. Skor OP dan meta dihitung dengan rumus yang sama seperti di `api-mobilelegends`.

## Regenerasi

Skrip ada di `.generator/` dan README-nya. Singkatnya:

```powershell
$py = 'C:\Users\msali\source\repos\api-mobilelegends\.venv\Scripts\python.exe'
& $py .\.generator\crawl.py --force
& $py .\.generator\generate_vault.py --out 'C:\Users\msali\New folder\Abadi\Mobile Legends'
```

Perlu dicatat: skrip memakai path absolut ke mesin pembuat dan cache di `%TEMP%\opencode\mlbb-cache`; sesuaikan kalau dipakai di komputer lain.
