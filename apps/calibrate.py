"""Click-drag calibration for the 10 pick slots.

Usage:
    python calibrate.py --image frame.png
    python calibrate.py --adb            # capture a frame from the connected phone
    python calibrate.py --adb --adb-path <path\\to\\adb.exe>

Draw 5 rectangles for your team's picks, then 5 for the enemy's picks.
The result is written to slots.json next to this script.
"""
from __future__ import annotations

import argparse
import os
import subprocess
import tkinter as tk
from io import BytesIO
from tkinter import messagebox

import numpy as np
from PIL import Image, ImageTk

HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_OUT = os.path.join(HERE, "slots.json")
SCRCPY_ADB = r"C:\Users\msali\Downloads\Compressed\scrcpy-win64-v2.6.1\scrcpy-win64-v2.6.1\adb.exe"
MAA_ADB = r"C:\Users\msali\Downloads\Compressed\MAA-v5.10.2-win-x64\platform-tools-latest-windows\platform-tools\adb.exe"


def find_adb(explicit: str | None) -> str:
    if explicit:
        return explicit
    for candidate in (SCRCPY_ADB, MAA_ADB, "adb"):
        if os.path.exists(candidate) or candidate == "adb":
            return candidate
    return "adb"


def adb_frame(adb_path: str) -> Image.Image:
    raw = subprocess.check_output([adb_path, "exec-out", "screencap", "-p"])
    array = np.frombuffer(raw, dtype=np.uint8)
    import cv2

    frame = cv2.imdecode(array, cv2.IMREAD_COLOR)
    if frame is None:
        raise RuntimeError("Gagal mendekode screenshot ADB.")
    return Image.fromarray(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))


class Calibrator:
    def __init__(self, root: tk.Tk, image: Image.Image, out_path: str, adb_path: str):
        self.root = root
        self.original = image.convert("RGB")
        self.out_path = out_path
        self.adb_path = adb_path
        self.scale = min(1.0, 1000 / self.original.width, 1300 / self.original.height)
        self.view = self.original.resize(
            (int(self.original.width * self.scale), int(self.original.height * self.scale))
        )
        self.photo = ImageTk.PhotoImage(self.view)
        self.rects: list[tuple[int, int, int, int]] = []
        self.start: tuple[int, int] | None = None
        self.temp: int | None = None

        root.title("Kalibrasi slot pick MLBB")
        toolbar = tk.Frame(root)
        toolbar.pack(side="top", fill="x")
        self.status = tk.Label(toolbar, text="")
        self.status.pack(side="left", padx=8, pady=6)
        tk.Button(toolbar, text="Reset", command=self.reset).pack(side="right", padx=4, pady=6)
        tk.Button(toolbar, text="Simpan", command=self.save).pack(side="right", padx=4, pady=6)
        tk.Button(toolbar, text="Ambil ulang", command=self.recapture).pack(side="right", padx=4, pady=6)

        self.canvas = tk.Canvas(root, width=self.view.width, height=self.view.height, cursor="crosshair")
        self.canvas.pack()
        self.canvas.create_image(0, 0, anchor="nw", image=self.photo)
        self.canvas.bind("<ButtonPress-1>", self.on_press)
        self.canvas.bind("<B1-Motion>", self.on_drag)
        self.canvas.bind("<ButtonRelease-1>", self.on_release)
        self.update_status()

    def label(self, index: int) -> str:
        if index < 5:
            return f"TIM slot {index + 1}/5"
        return f"MUSUH slot {index - 4}/5"

    def update_status(self) -> None:
        if len(self.rects) < 10:
            self.status.config(text=f"Klik-drag {self.label(len(self.rects))} — {self.original.size[0]}x{self.original.size[1]}")
        else:
            self.status.config(text="10 slot sudah terisi. Klik Simpan.")

    def on_press(self, event) -> None:
        if len(self.rects) >= 10:
            return
        self.start = (event.x, event.y)
        if self.temp:
            self.canvas.delete(self.temp)
        self.temp = self.canvas.create_rectangle(event.x, event.y, event.x, event.y, outline="#59d0a6", width=2)

    def on_drag(self, event) -> None:
        if self.start is None or self.temp is None:
            return
        self.canvas.coords(self.temp, self.start[0], self.start[1], event.x, event.y)

    def on_release(self, event) -> None:
        if self.start is None:
            return
        x1, y1 = self.start
        x2, y2 = event.x, event.y
        self.start = None
        if self.temp:
            self.canvas.delete(self.temp)
            self.temp = None
        left, right = sorted((x1, x2))
        top, bottom = sorted((y1, y2))
        if right - left < 20 or bottom - top < 20:
            return
        self.rects.append((left, top, right, bottom))
        color = "#59d0a6" if len(self.rects) <= 5 else "#f0a35e"
        index = len(self.rects)
        self.canvas.create_rectangle(left, top, right, bottom, outline=color, width=2)
        self.canvas.create_text(left + 6, top + 12, text=str(index), fill=color, anchor="nw")
        self.update_status()

    def reset(self) -> None:
        self.rects.clear()
        for item in self.canvas.find_all():
            if item != 1:
                self.canvas.delete(item)
        self.update_status()

    def recapture(self) -> None:
        try:
            image = adb_frame(self.adb_path)
        except Exception as exc:
            messagebox.showerror("ADB", str(exc))
            return
        self.original = image.convert("RGB")
        self.scale = min(1.0, 1000 / self.original.width, 1300 / self.original.height)
        self.view = self.original.resize(
            (int(self.original.width * self.scale), int(self.original.height * self.scale))
        )
        self.photo = ImageTk.PhotoImage(self.view)
        self.canvas.config(width=self.view.width, height=self.view.height)
        self.canvas.delete("all")
        self.canvas.create_image(0, 0, anchor="nw", image=self.photo)
        self.reset()

    def save(self) -> None:
        if len(self.rects) != 10:
            messagebox.showwarning("Belum lengkap", "Gambar 5 slot tim dan 5 slot musuh dulu.")
            return
        import json

        def box(item):
            left, top, right, bottom = item
            return {
                "x": int(round(left / self.scale)),
                "y": int(round(top / self.scale)),
                "w": int(round((right - left) / self.scale)),
                "h": int(round((bottom - top) / self.scale)),
            }

        payload = {
            "screen": {"width": self.original.width, "height": self.original.height},
            "match": {"threshold": 0.62, "stable_frames": 3},
            "slots": {
                "team": [box(item) for item in self.rects[:5]],
                "enemy": [box(item) for item in self.rects[5:]],
            },
        }
        with open(self.out_path, "w", encoding="utf-8") as fh:
            json.dump(payload, fh, ensure_ascii=False, indent=2)
        messagebox.showinfo("Tersimpan", f"Slot disimpan ke {self.out_path}")
        self.root.destroy()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--image", help="Screenshot untuk dikalibrasi")
    parser.add_argument("--adb", action="store_true", help="Ambil screenshot dari HP via ADB")
    parser.add_argument("--adb-path", default=None)
    parser.add_argument("--out", default=DEFAULT_OUT)
    args = parser.parse_args()

    adb_path = find_adb(args.adb_path)
    if args.adb:
        image = adb_frame(adb_path)
    elif args.image and os.path.exists(args.image):
        image = Image.open(args.image)
    else:
        raise SystemExit("Berikan --image frame.png atau --adb.")

    root = tk.Tk()
    Calibrator(root, image, args.out, adb_path)
    root.mainloop()


if __name__ == "__main__":
    main()
