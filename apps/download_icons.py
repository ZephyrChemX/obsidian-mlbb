"""Download hero portraits used by the ADB template matcher."""
from __future__ import annotations

import json
import os
import time
from io import BytesIO

import httpx
from PIL import Image

CACHE = r"C:\Users\msali\AppData\Local\Temp\opencode\mlbb-cache"
RAW = os.path.join(CACHE, "raw")
OUT = r"C:\Users\msali\New folder\Abadi\Mobile Legends\apps\icons"
os.makedirs(OUT, exist_ok=True)

heroes = json.load(open(os.path.join(CACHE, "heroes.json"), encoding="utf-8"))
ids = sorted(
    record["data"]["hero_id"]
    for record in heroes["data"]["records"]
    if isinstance((record.get("data") or {}).get("hero_id"), int)
)

client = httpx.Client(timeout=30, headers={"User-Agent": "personal-pick-advisor/1.0"})
errors = []
for hero_id in ids:
    target = os.path.join(OUT, f"{hero_id}.png")
    if os.path.exists(target) and os.path.getsize(target) > 1000:
        continue
    detail = json.load(open(os.path.join(RAW, f"hero_{hero_id}_detail.json"), encoding="utf-8"))
    hero = ((detail["data"]["records"][0].get("data") or {}).get("hero") or {}).get("data") or {}
    url = hero.get("squareheadbig") or hero.get("head")
    if not url:
        errors.append((hero_id, "no url"))
        continue
    try:
        response = client.get(url)
        response.raise_for_status()
        image = Image.open(BytesIO(response.content)).convert("RGB")
        image.save(target)
        time.sleep(0.12)
    except Exception as exc:
        errors.append((hero_id, f"{type(exc).__name__}: {exc}"))
        time.sleep(1)

print(f"icons: {len(os.listdir(OUT))} files, errors: {len(errors)}")
for error in errors[:10]:
    print(" ", error)
