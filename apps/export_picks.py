"""Export hero synergy/counter relations into a JSON lookup + a browser-ready JS file.

Source: cached arena.rone.dev data (the same cache used by generate_vault.py).
Output: Mobile Legends/apps/picks.json and picks.js
"""
from __future__ import annotations

import glob
import importlib.util
import json
import os
import sys
from datetime import date

REPO = r"C:\Users\msali\source\repos\api-mobilelegends"
sys.path.insert(0, os.path.join(REPO, "src"))

GEN_PATH = r"C:\Users\msali\AppData\Local\Temp\opencode\generate_vault.py"
CACHE = r"C:\Users\msali\AppData\Local\Temp\opencode\mlbb-cache"
RAW = os.path.join(CACHE, "raw")
OUT = r"C:\Users\msali\New folder\Abadi\Mobile Legends\apps"
DATA_DATE = "2026-12-19"

spec = importlib.util.spec_from_file_location("gen", GEN_PATH)
gen = importlib.util.module_from_spec(spec)
spec.loader.exec_module(gen)

score_hero = gen.score_hero
clean = gen.clean
first_sentence = gen.first_sentence
NAMES = gen.NAMES

os.makedirs(OUT, exist_ok=True)


def load(path: str):
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def relation_block(detail: dict, key: str) -> dict:
    return ((detail.get("relation") or {}).get(key) or {})


def relation_ids(block: dict) -> list[int]:
    result = []
    for value in block.get("target_hero_id") or []:
        if isinstance(value, int) and value in NAMES and value not in result:
            result.append(value)
    return result


def role_of(detail: dict) -> str:
    hero = ((detail.get("hero") or {}).get("data") or {})
    roles = [clean(value) for value in hero.get("sortlabel") or [] if clean(value)]
    if not roles:
        roles = [clean(value) for value in hero.get("speciality") or [] if clean(value)]
    return " / ".join(roles) or "Unknown"


def lanes_of(hero_id: int) -> list[str]:
    lanes = []
    for path in glob.glob(os.path.join(RAW, f"hero_{hero_id}_builds_*.json")):
        lane = os.path.basename(path).split("_builds_")[1][:-5]
        if lane in gen.LANE_NAMES:
            lanes.append(lane)
    return lanes


def rating(hero_id: int) -> dict:
    stats = gen.hero_stats(hero_id)
    result = score_hero(
        stats.get("main_hero_win_rate"),
        stats.get("main_hero_appearance_rate"),
        stats.get("main_hero_ban_rate"),
    )
    return {
        "tier": result["tier"],
        "score": round(result["meta_score"], 1),
        "win_rate": round(result["win_rate"] * 100, 2),
        "pick_rate": round(result["pick_rate"] * 100, 2),
        "ban_rate": round(result["ban_rate"] * 100, 2),
    }


def pick(hero_id: int, reason: str, direct: bool, rating_map: dict) -> dict:
    return {
        "id": hero_id,
        "name": NAMES[hero_id],
        "reason": first_sentence(clean(reason), 200),
        "direct": direct,
        "meta": rating_map[hero_id]["tier"],
        "meta_score": rating_map[hero_id]["score"],
    }


def rank(items: list[dict]) -> list[dict]:
    seen = set()
    unique = []
    for item in items:
        if item["id"] in seen or item["id"] == 0:
            continue
        seen.add(item["id"])
        unique.append(item)
    unique.sort(key=lambda item: (1 if item["direct"] else 0, item["meta_score"]), reverse=True)
    return unique


def main() -> None:
    ids = gen.hero_ids()
    details, raw_rel, ratings = {}, {}, {}
    for hero_id in ids:
        details[hero_id] = ((load(os.path.join(RAW, f"hero_{hero_id}_detail.json")).get("data") or {}).get("records") or [{}])[0].get("data") or {}
        raw_rel[hero_id] = {
            key: relation_block(details[hero_id], key) for key in ("assist", "strong", "weak")
        }
        ratings[hero_id] = rating(hero_id)

    # Reverse lookups: who lists this hero as synergy / who does this hero counter.
    reverse_assist: dict[int, list[int]] = {hero_id: [] for hero_id in ids}
    reverse_strong: dict[int, list[int]] = {hero_id: [] for hero_id in ids}
    for source, blocks in raw_rel.items():
        for target in relation_ids(blocks["assist"]):
            if target in reverse_assist:
                reverse_assist[target].append(source)
        for target in relation_ids(blocks["strong"]):
            if target in reverse_strong:
                reverse_strong[target].append(source)

    heroes = {}
    for hero_id in ids:
        blocks = raw_rel[hero_id]
        synergy = [
            pick(target, blocks["assist"].get("desc") or "Sinergi dari data komunitas.", True, ratings)
            for target in relation_ids(blocks["assist"])
        ]
        for source in reverse_assist[hero_id]:
            reason = raw_rel[source]["assist"].get("desc") or "Sinergi dari data komunitas."
            synergy.append(pick(source, reason, False, ratings))

        counters = [
            pick(target, blocks["weak"].get("desc") or "Counter dari data komunitas.", True, ratings)
            for target in relation_ids(blocks["weak"])
        ]
        for source in reverse_strong[hero_id]:
            reason = raw_rel[source]["strong"].get("desc") or "Counter dari data komunitas."
            counters.append(pick(source, reason, False, ratings))

        avoided = [
            pick(target, blocks["strong"].get("desc") or "Hero ini kuat melawan mereka.", True, ratings)
            for target in relation_ids(blocks["strong"])
        ]

        heroes[str(hero_id)] = {
            "id": hero_id,
            "name": NAMES[hero_id],
            "role": role_of(details[hero_id]),
            "lanes": lanes_of(hero_id),
            "meta": ratings[hero_id],
            "synergy": rank(synergy),
            "counters": rank(counters),
            "avoid": rank(avoided),
        }

    payload = {
        "meta": {
            "source": "https://arena.rone.dev",
            "data_date": DATA_DATE,
            "exported": date.today().isoformat(),
            "hero_count": len(heroes),
            "meaning": {
                "synergy": "hero yang bagus dipick saat tim sudah punya hero ini",
                "counters": "hero yang bisa dipick saat musuh memakai hero ini",
                "avoid": "hero yang justru lemah saat musuh memakai hero ini",
                "direct": "true jika relasi berasal dari data hero itu sendiri",
            },
        },
        "heroes": heroes,
    }

    with open(os.path.join(OUT, "picks.json"), "w", encoding="utf-8") as fh:
        json.dump(payload, fh, ensure_ascii=False, indent=1)
    with open(os.path.join(OUT, "picks.js"), "w", encoding="utf-8") as fh:
        fh.write("window.MLBB_PICKS = ")
        json.dump(payload, fh, ensure_ascii=False, separators=(",", ":"))
        fh.write(";\n")
    print(f"exported {len(heroes)} heroes -> {OUT}")

    for hero in heroes.values():
        if hero["name"] in ("Nana", "Zilong"):
            print(hero["name"], "synergy:", [h["name"] for h in hero["synergy"][:5]])
            print(hero["name"], "counters:", [h["name"] for h in hero["counters"][:5]])
            print(hero["name"], "avoid:", [h["name"] for h in hero["avoid"][:5]])


if __name__ == "__main__":
    main()
