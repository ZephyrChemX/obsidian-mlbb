"""Download every hero's academy data into a local cache (resumable).

Sequential on purpose: the upstream WAF answers bursts with an HTML 405 and
blocks the address for minutes, so one request at a time with a small pause.
"""
import argparse
import json
import os
import sys
import time

import httpx

BASE = "https://arena.rone.dev"
CACHE = r"C:\Users\msali\AppData\Local\Temp\opencode\mlbb-cache"
RAW = os.path.join(CACHE, "raw")
os.makedirs(RAW, exist_ok=True)

LANE_IDS = {1: "exp", 2: "mid", 3: "roam", 4: "jungle", 5: "gold"}

client = httpx.Client(base_url=BASE, timeout=60, headers={"User-Agent": "personal-build-sheet/1.0"})
errors = []
FORCE = False


def load_heroes():
    with open(os.path.join(CACHE, "heroes.json"), encoding="utf-8") as fh:
        data = json.load(fh)
    out = []
    for record in data["data"]["records"]:
        d = record["data"]
        hero = (d.get("hero") or {}).get("data") or {}
        out.append({"id": d["hero_id"], "name": hero.get("name")})
    return sorted(out, key=lambda h: h["id"])


def ensure_catalogs():
    """The generator needs these files even on a fresh cache."""
    catalogs = {
        "heroes.json": ("/api/heroes", {"size": 250, "index": 1}),
        "equipment_base.json": ("/api/academy/equipment", {"size": 300, "index": 1}),
        "equipment.json": ("/api/academy/equipment/expanded", {"size": 250, "index": 1}),
        "emblems.json": ("/api/academy/emblems", {"size": 60, "index": 1}),
        "spells.json": ("/api/academy/spells", {"size": 60, "index": 1}),
    }
    for filename, (path, params) in catalogs.items():
        target = os.path.join(CACHE, filename)
        if os.path.exists(target) and not FORCE:
            continue
        for attempt in range(7):
            try:
                response = client.get(path, params=params)
                if response.status_code == 200:
                    with open(target, "w", encoding="utf-8") as fh:
                        json.dump(response.json(), fh, ensure_ascii=False, indent=1)
                    print("saved catalog", filename, flush=True)
                    time.sleep(0.45)
                    break
                print(f"  HTTP {response.status_code} {path}", flush=True)
                time.sleep(20 + attempt * 20)
            except Exception as exc:
                print(f"  ERR {type(exc).__name__}: {exc}", flush=True)
                time.sleep(5 + attempt * 5)


def fetch(name, path, **params):
    target = os.path.join(RAW, name + ".json")
    if os.path.exists(target) and not FORCE:
        return json.load(open(target, encoding="utf-8"))
    for attempt in range(7):
        try:
            r = client.get(path, params=params)
            if r.status_code == 200:
                body = r.json()
                with open(target, "w", encoding="utf-8") as fh:
                    json.dump(body, fh, ensure_ascii=False)
                time.sleep(0.45)
                return body
            print(f"  HTTP {r.status_code} {path}", flush=True)
            if r.status_code in (405, 429, 403, 502, 503, 504):
                time.sleep(20 + attempt * 20)
                continue
            break
        except Exception as exc:
            print(f"  ERR {type(exc).__name__}: {exc}", flush=True)
            time.sleep(5 + attempt * 5)
    errors.append({"name": name, "path": path, "params": params})
    time.sleep(2)
    return None


def main():
    global FORCE
    parser = argparse.ArgumentParser()
    parser.add_argument("--force", action="store_true", help="Unduh ulang semua file, termasuk yang sudah ada")
    args = parser.parse_args()
    FORCE = args.force
    ensure_catalogs()
    heroes = load_heroes()
    print(f"{len(heroes)} heroes", flush=True)
    for index, hero in enumerate(heroes, start=1):
        hero_id, hero_name = hero["id"], hero["name"]
        print(f"[{index}/{len(heroes)}] {hero_id} {hero_name}", flush=True)
        fetch(f"hero_{hero_id}_detail", f"/api/heroes/{hero_id}")
        lanes = fetch(f"hero_{hero_id}_lanes", f"/api/academy/heroes/{hero_id}/lane")
        fetch(f"hero_{hero_id}_stats", f"/api/academy/heroes/{hero_id}/stats", rank="all")
        fetch(f"hero_{hero_id}_trends", f"/api/academy/heroes/{hero_id}/trends", rank="all", size=20)
        fetch(f"hero_{hero_id}_combos", f"/api/heroes/{hero_id}/skill-combos")

        lane_ids = []
        if lanes:
            records = (lanes.get("data") or {}).get("records") or []
            for record in records:
                road = (((record.get("data") or {}).get("hero") or {}).get("data") or {}).get("roadsort") or []
                for entry in road:
                    if not isinstance(entry, dict):
                        continue
                    road_data = entry.get("data") or {}
                    try:
                        lane_id = int(road_data.get("road_sort_id"))
                    except (TypeError, ValueError):
                        continue
                    if lane_id in LANE_IDS:
                        lane_ids.append(LANE_IDS[lane_id])
        lane_ids = sorted(set(lane_ids)) or ["exp", "mid", "roam", "jungle", "gold"]
        for lane in lane_ids:
            fetch(f"hero_{hero_id}_builds_{lane}", f"/api/academy/heroes/{hero_id}/builds", lane=lane, rank="all", size=20)
        with open(os.path.join(CACHE, "crawl_errors.json"), "w", encoding="utf-8") as fh:
            json.dump(errors, fh, ensure_ascii=False, indent=1)
    print(f"done, {len(errors)} errors", flush=True)


if __name__ == "__main__":
    main()
