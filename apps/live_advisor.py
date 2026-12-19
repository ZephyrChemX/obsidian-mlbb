"""ADB + template matching prototype for MLBB pick recommendations.

Offline test (no phone needed):
    python live_advisor.py --image frame.png --once --debug

Live from phone:
    python live_advisor.py --adb
    python live_advisor.py --adb --adb-path <path\\to\\adb.exe>

First run the calibration once:
    python calibrate.py --adb
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import time

import cv2
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_SLOTS = os.path.join(HERE, "slots.json")
PICKS_PATH = os.path.join(HERE, "picks.json")
ICON_DIR = os.path.join(HERE, "icons")
SCRCPY_ADB = r"C:\Users\msali\Downloads\Compressed\scrcpy-win64-v2.6.1\scrcpy-win64-v2.6.1\adb.exe"
MAA_ADB = r"C:\Users\msali\Downloads\Compressed\MAA-v5.10.2-win-x64\platform-tools-latest-windows\platform-tools\adb.exe"


def find_adb(explicit: str | None) -> str:
    if explicit:
        return explicit
    found = shutil.which("adb")
    if found:
        return found
    for candidate in (SCRCPY_ADB, MAA_ADB):
        if os.path.exists(candidate):
            return candidate
    raise SystemExit("adb tidak ditemukan. Berikan --adb-path.")


def capture_frame(args, adb_path: str | None) -> np.ndarray:
    if args.image:
        frame = cv2.imread(args.image)
        if frame is None:
            raise SystemExit(f"Gagal membaca gambar: {args.image}")
        return frame
    raw = subprocess.check_output([adb_path, "exec-out", "screencap", "-p"])
    frame = cv2.imdecode(np.frombuffer(raw, dtype=np.uint8), cv2.IMREAD_COLOR)
    if frame is None:
        raise RuntimeError("Gagal mendekode screenshot dari ADB.")
    return frame


def load_picks() -> dict:
    with open(PICKS_PATH, encoding="utf-8") as fh:
        return json.load(fh)


def load_slots(path: str, frame: np.ndarray) -> tuple[dict, dict]:
    if not os.path.exists(path):
        raise SystemExit(f"File {path} belum ada. Jalankan calibrate.py dulu.")
    with open(path, encoding="utf-8") as fh:
        config = json.load(fh)
    height, width = frame.shape[:2]
    cfg_width = config.get("screen", {}).get("width", width)
    cfg_height = config.get("screen", {}).get("height", height)
    sx, sy = width / cfg_width, height / cfg_height
    scaled = {}
    for side in ("team", "enemy"):
        scaled[side] = [
            {
                "x": int(round(item["x"] * sx)),
                "y": int(round(item["y"] * sy)),
                "w": max(20, int(round(item["w"] * sx))),
                "h": max(20, int(round(item["h"] * sy))),
            }
            for item in config.get("slots", {}).get(side, [])
        ]
    match = config.get("match", {})
    return scaled, {
        "threshold": float(match.get("threshold", 0.62)),
        "stable_frames": max(1, int(match.get("stable_frames", 3))),
    }


def load_templates(picks: dict) -> dict[int, np.ndarray]:
    templates = {}
    for key in picks["heroes"]:
        hero_id = int(key)
        path = os.path.join(ICON_DIR, f"{hero_id}.png")
        if not os.path.exists(path):
            continue
        image = cv2.imread(path)
        if image is not None:
            templates[hero_id] = image
    return templates


def detect_slot(crop: np.ndarray, templates: dict, cache: dict, threshold: float) -> tuple[float, int | None]:
    """Return (confidence, hero_id or None). Tries a few inner crops for UI borders."""
    height, width = crop.shape[:2]
    best_score, best_id = 0.0, None
    for inset in (0.0, 0.08, 0.16):
        top, left = int(height * inset), int(width * inset)
        sub = crop[top : height - top, left : width - left]
        if sub.size == 0 or sub.shape[0] < 20 or sub.shape[1] < 20:
            continue
        sub_height, sub_width = sub.shape[:2]
        gray_sub = cv2.cvtColor(sub, cv2.COLOR_BGR2GRAY)
        hist_sub = cv2.calcHist([sub], [0, 1], None, [16, 16], [0, 256, 0, 256])
        cv2.normalize(hist_sub, hist_sub)

        # Cheap histogram filter first, then expensive template matching on a
        # short list. This keeps a full 10-slot frame near real time.
        prepared = []
        for hero_id, template in templates.items():
            key = (hero_id, sub_width, sub_height)
            if key not in cache:
                resized = cv2.resize(template, (sub_width, sub_height), interpolation=cv2.INTER_AREA)
                gray_tpl = cv2.cvtColor(resized, cv2.COLOR_BGR2GRAY)
                hist_tpl = cv2.calcHist([resized], [0, 1], None, [16, 16], [0, 256, 0, 256])
                cv2.normalize(hist_tpl, hist_tpl)
                cache[key] = (gray_tpl, hist_tpl)
            gray_tpl, hist_tpl = cache[key]
            histogram = max(0.0, cv2.compareHist(hist_sub, hist_tpl, cv2.HISTCMP_CORREL))
            prepared.append((histogram, hero_id, gray_tpl))
        prepared.sort(key=lambda item: item[0], reverse=True)

        for histogram, hero_id, gray_tpl in prepared[:30]:
            correlation = cv2.matchTemplate(gray_sub, gray_tpl, cv2.TM_CCOEFF_NORMED)[0][0]
            score = 0.75 * correlation + 0.25 * histogram
            if score > best_score:
                best_score, best_id = score, hero_id
        if best_score > 0.96 or best_score < 0.25:
            break
    return (best_score, best_id if best_score >= threshold else None)


def format_lines(team_ids: list[int | None], enemy_ids: list[int | None], picks: dict) -> list[str]:
    def names(entries: list[dict], limit: int = 6) -> str:
        return ", ".join(item["name"] for item in entries[:limit]) or "—"

    team_ids = [hero_id for hero_id in team_ids if hero_id]
    enemy_ids = [hero_id for hero_id in enemy_ids if hero_id]
    if not team_ids and not enemy_ids:
        return ["Belum ada hero terdeteksi."]

    synergy_ids = set()
    for hero_id in team_ids:
        for entry in picks["heroes"][str(hero_id)]["synergy"][:8]:
            synergy_ids.add(entry["id"])

    lines = []
    for hero_id in team_ids:
        hero = picks["heroes"][str(hero_id)]
        lines.append(f"🟢 {hero['name']} → sinergi: {names(hero['synergy'])}")
    for hero_id in enemy_ids:
        hero = picks["heroes"][str(hero_id)]
        counters = []
        for entry in hero["counters"][:6]:
            mark = " ⭐" if entry["id"] in synergy_ids else ""
            counters.append(entry["name"] + mark)
        lines.append(f"🔴 {hero['name']} → counter: {', '.join(counters) or '—'}")
        if hero["avoid"]:
            lines.append(f"   Hindari: {names(hero['avoid'], 3)}")
    lines.append("⭐ = hero itu juga sinergi dengan tim kamu")
    return lines


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--image", help="Pakai screenshot lokal sebagai sumber")
    parser.add_argument("--adb", action="store_true", help="Ambil screenshot dari HP via ADB")
    parser.add_argument("--adb-path", default=None)
    parser.add_argument("--slots", default=DEFAULT_SLOTS)
    parser.add_argument("--interval", type=float, default=1.0)
    parser.add_argument("--once", action="store_true", help="Deteksi satu frame lalu keluar")
    parser.add_argument("--frames", type=int, default=0, help="Hentikan setelah N frame (mode terminal)")
    parser.add_argument("--no-overlay", action="store_true", help="Cetak ke terminal saja")
    parser.add_argument("--debug", action="store_true", help="Tampilkan skor tiap slot")
    args = parser.parse_args()

    picks = load_picks()
    templates = load_templates(picks)
    if not templates:
        raise SystemExit("Folder icons kosong. Jalankan download_icons.py dulu.")
    adb_path = find_adb(args.adb_path) if args.adb and not args.image else None

    frame = capture_frame(args, adb_path)
    slots, matcher = load_slots(args.slots, frame)
    if args.once:
        matcher["stable_frames"] = 1
    if sum(len(value) for value in slots.values()) != 10:
        raise SystemExit("Konfigurasi slot harus berisi 5 slot tim + 5 slot musuh.")

    cache: dict = {}
    state = [{"candidate": None, "count": 0, "id": None} for _ in range(10)]

    def detect(frame: np.ndarray):
        detections = []
        for side in ("team", "enemy"):
            for item in slots[side]:
                x, y, width, height = item["x"], item["y"], item["w"], item["h"]
                crop = frame[y : y + height, x : x + width]
                detections.append(detect_slot(crop, templates, cache, matcher["threshold"]))
        return detections

    def update_state(detections):
        team, enemy = [], []
        for index, (_, hero_id) in enumerate(detections):
            slot_state = state[index]
            if hero_id == slot_state["candidate"]:
                slot_state["count"] += 1
            else:
                slot_state["candidate"] = hero_id
                slot_state["count"] = 1
            if slot_state["count"] >= matcher["stable_frames"]:
                slot_state["id"] = hero_id
            (team if index < 5 else enemy).append(slot_state["id"])
        return team, enemy

    def run_once():
        current = capture_frame(args, adb_path)
        detections = detect(current)
        team, enemy = update_state(detections)
        if args.debug:
            for index, (score, hero_id) in enumerate(detections):
                side = "tim" if index < 5 else "musuh"
                name = picks["heroes"][str(hero_id)]["name"] if hero_id else "—"
                print(f"  {side} {index % 5 + 1}: {name:<12} score={score:.3f} stable={state[index]['id']}")
        return format_lines(team, enemy, picks)

    if args.once or args.no_overlay:
        count = 0
        while True:
            lines = run_once()
            print("\n".join(lines), flush=True)
            count += 1
            if args.once or (args.frames and count >= args.frames):
                break
            time.sleep(args.interval)
        return

    import tkinter as tk

    class Overlay:
        def __init__(self):
            self.root = tk.Tk()
            self.root.title("MLBB Pick Advisor")
            self.root.attributes("-topmost", True)
            self.root.configure(bg="#0e1117")
            width, height = 760, 420
            left = self.root.winfo_screenwidth() - width - 20
            self.root.geometry(f"{width}x{height}+{max(0, left)}+20")
            self.text = tk.Text(
                self.root,
                wrap="word",
                bg="#0e1117",
                fg="#e7edf7",
                insertbackground="#e7edf7",
                font=("Consolas", 11),
                padx=12,
                pady=12,
            )
            self.text.pack(fill="both", expand=True)
            self.text.tag_config("title", foreground="#59d0a6")

        def show(self, lines: list[str]):
            self.text.delete("1.0", "end")
            self.text.insert("1.0", "MLBB Pick Advisor — live\n\n" + "\n".join(lines))
            self.root.update_idletasks()

    overlay = Overlay()

    def tick():
        lines = run_once()
        overlay.show(lines)
        overlay.root.after(int(args.interval * 1000), tick)

    overlay.root.after(0, tick)
    overlay.root.mainloop()


if __name__ == "__main__":
    main()
