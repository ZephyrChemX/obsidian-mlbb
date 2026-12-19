"""Turn the cached arena.rone.dev data into an Obsidian build vault.

One note per hero under ``Mobile Legends/Heroes``, plus a map of content,
one note per lane and a tier list. Everything numeric comes from the cache;
the textual advice is written here from the hero's own skills and role.
"""
from __future__ import annotations

import argparse
import glob
import html
import json
import os
import re
import sys

REPO = r"C:\Users\msali\source\repos\api-mobilelegends"
sys.path.insert(0, os.path.join(REPO, "src"))

from app.services.op_score import score_build, score_hero  # noqa: E402

CACHE = r"C:\Users\msali\AppData\Local\Temp\opencode\mlbb-cache"
RAW = os.path.join(CACHE, "raw")
VAULT = r"C:\Users\msali\New folder\Abadi"
FOLDER = "Mobile Legends"
DATA_DATE = "2026-12-19"
GAME_VERSION = "2.1.18"

LANE_NAMES = {"exp": "EXP", "mid": "Mid", "roam": "Roam", "jungle": "Jungle", "gold": "Gold"}
ROLE_TAGS = {
    "Tank": "tank",
    "Fighter": "fighter",
    "Assassin": "assassin",
    "Mage": "mage",
    "Marksman": "marksman",
    "Support": "support",
}

SITUATIONAL = {
    "Tank": [
        "**Antique Cuirass** — menekan burst physical dan mengurangi damage musuh yang menyerangmu.",
        "**Athena's Shield** — bantalan utama melawan burst magic.",
        "**Dominance Ice** — anti-heal area + memperlambat musuh di sekitar.",
        "**Immortality** — kesempatan kedua saat jadi pembuka teamfight.",
        "**Radiant Armor** — melawan damage magic berkelanjutan (DPS mage).",
    ],
    "Fighter": [
        "**War Axe** — tumpukan True Damage untuk duel panjang.",
        "**Bloodlust Axe** — spell vamp, kuat untuk skill AOE.",
        "**Queen's Wings** — bertahan hidup saat HP rendah.",
        "**Malefic Roar** — penetrasi saat musuh menumpuk armor.",
        "**Immortality** — pembuka atau penutup teamfight.",
    ],
    "Assassin": [
        "**Blade of the Heptaseas** — burst dari serangan pertama.",
        "**Malefic Roar** — menembus armor target tebal.",
        "**Hunter Strike** — mobilitas + penetrasi untuk masuk-keluar.",
        "**Rose Gold Meteor** — shield penyelamat saat combo gagal.",
        "**Immortality** — kesempatan kedua setelah dive.",
    ],
    "Mage": [
        "**Holy Crystal** — lonjakan Magic Power terbesar untuk burst.",
        "**Blood Wings** — Magic Power + HP, bagus untuk mage jarak dekat.",
        "**Divine Glaive** — penetrasi magic melawan tank.",
        "**Winter Truncheon** — kebal saat di-dive assassin.",
        "**Necklace of Durance / Glowing Wand** — anti-heal kalau musuh punya healer.",
    ],
    "Marksman": [
        "**Malefic Roar** — wajib saat tank musuh menumpuk armor.",
        "**Berserker's Fury** — crit untuk damage konsisten.",
        "**Haas's Claws** — lifesteal agar tetap hidup di teamfight.",
        "**Wind of Nature** — imun physical saat di-dive.",
        "**Immortality** — jaring pengaman di late game.",
    ],
    "Support": [
        "**Fleeting Time** — mempercepat ultimate, kunci support initiator.",
        "**Oracle** — memperkuat heal dan shield.",
        "**Dominance Ice** — anti-heal + slow untuk melindungi carry.",
        "**Winter Truncheon** — bertahan saat dipaksa fokus.",
        "**Immortality** — tetap bisa membantu setelah di-burst.",
    ],
}

VERDICT = {
    "S": "prioritas ban/pick di patch ini.",
    "A": "kuat dan nyaman dijadikan pilihan utama.",
    "B": "seimbang; hasilnya bergantung komposisi tim.",
    "C": "situasional; butuh komposisi yang mendukung.",
    "D": "lemah di meta ini; pakai kalau memang spesialis.",
}

BUILD_VERDICT = {
    "S": "build paling optimal: win rate dan popularitasnya sama-sama tinggi.",
    "A": "build solid dengan hasil di atas rata-rata.",
    "B": "build layak, tetapi belum menonjol dibanding alternatifnya.",
    "C": "hasil build ini di bawah rata-rata; bandingkan dengan alternatifnya.",
    "D": "win rate dan/atau popularitasnya rendah; bukan pilihan yang menonjol.",
}

# The stats each role actually wants, most important first.
ROLE_NEEDS = {
    "Tank": ["Defense", "Max HP", "Cooldown Reduction", "Movement Speed", "Healing Effect"],
    "Fighter": ["Physical Attack", "Lifesteal", "Max HP", "Cooldown Reduction", "Defense"],
    "Assassin": ["Physical Attack", "Lifesteal", "Movement Speed", "Cooldown Reduction"],
    "Mage": ["Magic Power", "Cooldown Reduction", "Max HP", "Movement Speed", "Mana"],
    "Marksman": ["Physical Attack", "Attack Speed", "Crit", "Lifesteal", "Movement Speed"],
    "Support": ["Healing Effect", "Cooldown Reduction", "Max HP", "Movement Speed", "Mana"],
}

# Atribut emblem role yang paling sering muncul di data build. Dipakai untuk
# menjelaskan "All" (emblem umum) dan memberi alternatif yang lebih spesifik.
ROLE_EMBLEM_ATTRS = {
    "Assassin": ["+14 Adaptive Penetration", "+10 Adaptive Attack", "+3% Movement Speed"],
    "Fighter": ["+10% Spell Vamp", "+22 Adaptive Attack", "+6 Extra Physical Defense", "+6 Extra Magic Defense"],
    "Mage": ["+30 Magic Power", "+5% Cooldown Reduction", "+8 Magic Penetration"],
    "Marksman": ["+15% Extra Attack Speed", "+16 Adaptive Attack", "+5% Lifesteal"],
    "Support": ["+12% Healing Effect", "+10% Cooldown Reduction", "+6% Movement Speed"],
    "Tank": ["+500 Extra Max HP", "+10 Extra Physical Defense", "+10 Extra Magic Defense", "+4 HP Regen"],
}

# Boots are never part of the three items returned by the API, so every full
# build starts by adding the pair that matches the lane and the hero's damage.
BOOTS = {
    "jungle": {
        "physical": 3411,      # Ice Hunter's Warrior Boots
        "magic": 3441,         # Ice Hunter's Arcane Boots
        "cdr": 3431,           # Ice Hunter's Magic Boots
        "tank": 3421,          # Ice Hunter's Tough Boots
        "support": 3431,       # Ice Hunter's Magic Boots
        "attack_speed": 3451,  # Ice Hunter's Swift Boots
    },
    "roam": {
        "physical": 3513,      # Warrior Boots - Favor
        "magic": 3543,         # Arcane Boots - Favor
        "cdr": 3533,           # Magic Boots - Favor
        "tank": 3523,          # Tough Boots - Favor
        "support": 3533,       # Magic Boots - Favor
        "attack_speed": 3553,  # Swift Boots - Favor
    },
    "default": {
        "physical": 2301,      # Warrior Boots
        "magic": 2304,         # Arcane Boots
        "cdr": 2303,           # Magic Boots
        "tank": 2302,          # Tough Boots
        "support": 2303,       # Magic Boots
        "attack_speed": 2305,  # Swift Boots
    },
}

PHYS_POWER = {
    "Marksman": [3001, 3008, 3003, 3014, 3009],
    "Assassin": [3001, 3008, 3007, 3009, 3013],
    "Fighter": [3008, 3001, 3009, 3013, 3004],
    "Support": [3013, 3009],
}
MAGIC_POWER = [3102, 3101, 3111, 3110, 3108, 3105, 3106, 2108]

SUSTAIN = {
    "Marksman": [3002, 2011, 3012, 3004],
    "Assassin": [2011, 3012, 2208, 3004],
    "Fighter": [2013, 2208, 3004, 3012],
    "Mage": [3103, 3104, 2107, 3109],
    "Support": [3112, 3109, 2106, 3204],
    "Tank": [3207, 3204, 2208, 3202],
}

DEFENSE_BY_ROLE = {
    "Marksman": [3207, 3205, 3203],
    "Assassin": [3207, 3210, 3205],
    "Fighter": [3203, 3205, 3206, 3207, 3210],
    "Mage": [3206, 3205, 3210, 3207],
    "Support": [3204, 3206, 3205, 3207, 3210],
    "Tank": [3203, 3205, 3206, 3207, 3210, 3202, 3212, 2207, 3208, 2212, 3201],
}

# Items that scale with both attack types; used when a hero is genuinely hybrid.
HYBRID_POWER = [2014, 2013, 2208, 2212, 3109]

ALL_COMPLETED = sorted(
    {item_id for pool in PHYS_POWER.values() for item_id in pool}
    | set(MAGIC_POWER)
    | {item_id for pool in SUSTAIN.values() for item_id in pool}
    | {item_id for pool in DEFENSE_BY_ROLE.values() for item_id in pool}
    | set(HYBRID_POWER)
)


def fallback_fits(item_id: int, damage: str) -> bool:
    kind = (EQUIPMENT.get(item_id) or {}).get("equiptypename")
    if kind in ("Movement", "Jungle", "Roam"):
        return False
    if damage == "physical" and kind == "Magic":
        return False
    if damage == "magic" and kind == "Attack":
        return False
    return True


# ---------------------------------------------------------------- helpers

def load_json(path: str, default=None):
    if not os.path.exists(path):
        return default
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def load_raw(name: str):
    return load_json(os.path.join(RAW, name + ".json"))


def clean(text: object) -> str:
    if not isinstance(text, str):
        return ""
    text = re.sub(r"<br\s*/?>", " ", text, flags=re.I)
    text = re.sub(r"<[^>]+>", "", text)
    text = html.unescape(text).replace("\u200b", " ")
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def safe_name(name: str) -> str:
    cleaned = re.sub(r'[\\/:*?"<>|#^\[\]]', " ", name or "")
    return re.sub(r"\s+", " ", cleaned).strip() or "Hero"


def link(name: str) -> str:
    target = safe_name(name)
    if target == name:
        return f"[[{target}]]"
    return f"[[{target}|{name}]]"


def bar(score: float, width: int = 10) -> str:
    score = max(0.0, min(100.0, score))
    filled = round(score / 100 * width)
    return "█" * filled + "░" * (width - filled)


def pct(value: float | None) -> str:
    return f"{(value or 0) * 100:.2f}%"


def tier_tag(tier: str) -> str:
    return tier.lower()


def split_lines(text: object) -> list[str]:
    if not isinstance(text, str):
        return []
    parts = re.split(r"<br\s*/?>|\n", text, flags=re.I)
    return [clean(part) for part in parts if clean(part)]


def first_sentence(text: str, limit: int = 150) -> str:
    text = clean(text)
    sentence = re.split(r"(?<=[.!?])\s", text)[0]
    if len(sentence) <= limit:
        return sentence
    cut = sentence[: limit - 1].rstrip()
    if " " in cut:
        cut = cut[: cut.rfind(" ")]
    return cut.rstrip(" ,;:") + "…"


# ---------------------------------------------------------------- catalogs

EQUIPMENT = {}
# The base endpoint lists a few hero-exclusive items (e.g. Floryn's Lantern of
# Hope) that the expanded endpoint omits; merge both, expanded last for stats.
for catalog in ("equipment_base.json", "equipment.json"):
    for record in (load_json(os.path.join(CACHE, catalog), {}) or {}).get("data", {}).get("records", []):
        item = record.get("data") or {}
        if isinstance(item.get("equipid"), int):
            EQUIPMENT[item["equipid"]] = {**EQUIPMENT.get(item["equipid"], {}), **item}

TALENTS = {}
for record in (load_json(os.path.join(CACHE, "emblems.json"), {}) or {}).get("data", {}).get("records", []):
    item = record.get("data") or {}
    skill = item.get("emblemskill") or {}
    if isinstance(item.get("giftid"), int):
        TALENTS[item["giftid"]] = {
            "id": item["giftid"],
            "name": skill.get("skillname") or f"Talent {item['giftid']}",
            "description": clean(skill.get("skilldesc") or skill.get("skilldescemblem")),
            "tier": item.get("gifttiers"),
        }


def item_stats(item_id: int) -> list[str]:
    item = EQUIPMENT.get(item_id) or {}
    return split_lines(item.get("equiptips"))


def item_name(item_id: int) -> str:
    item = EQUIPMENT.get(item_id) or {}
    return item.get("equipname") or f"Item khusus #{item_id}"


def item_effect(item_id: int) -> str:
    item = EQUIPMENT.get(item_id) or {}
    fragments = [clean(item.get(f"equipskill{i}")) for i in range(1, 8)]
    fragments = [fragment for fragment in fragments if len(fragment) >= 20]
    if not fragments:
        return ""
    text = max(fragments, key=len)
    name, sep, rest = text.partition(":")
    if sep and len(name) < 45:
        return f"{name.strip()}: {first_sentence(rest.strip())}"
    return first_sentence(text)


# ---------------------------------------------------------------- needs

NEED_MATCHERS = {
    "Magic Power": ("magic power", "magic penetration"),
    "Physical Attack": ("physical attack", "physical penetration"),
    "Max HP": ("hp",),
    "Cooldown Reduction": ("cooldown reduction",),
    "Healing Effect": ("healing effect", "shield"),
    "Mana": ("mana",),
    "Defense": ("defense",),
    "Attack Speed": ("attack speed",),
    "Movement Speed": ("movement speed",),
    "Crit": ("crit chance", "crit damage"),
    "Lifesteal": ("lifesteal", "spell vamp"),
}


def hero_needs(skills: list[dict], role: str) -> list[str]:
    text = " ".join(clean(skill.get("skilldesc")) for skill in skills).lower()
    tags = {(tag.get("tagname") or "").lower() for skill in skills for tag in skill.get("skilltag") or []}
    needs: list[str] = []
    if "magic power" in text:
        needs.append("Magic Power")
    if "physical attack" in text:
        needs.append("Physical Attack")
    if re.search(r"(max|total) hp|max health", text):
        needs.append("Max HP")
    if "heal" in tags or "shield" in tags or "healing effect" in text:
        needs.append("Healing Effect")
    cds = [int(value) for value in re.findall(r"CD:\s*(\d+)", " ".join(clean(s.get("skillcd&cost")) for s in skills))]
    if "cooldown reduction" in text or (cds and max(cds) >= 30) or role in ("Support", "Tank"):
        needs.append("Cooldown Reduction")
    if "mana" in text:
        needs.append("Mana")
    if role == "Tank" or "damage reduction" in text:
        needs.append("Defense")
    if "attack speed" in text or "attack speed" in tags:
        needs.append("Attack Speed")
    if "movement speed" in text or "speed up" in tags or "blink" in tags:
        needs.append("Movement Speed")
    if "lifesteal" in text or "spell vamp" in text:
        needs.append("Lifesteal")
    if role == "Marksman":
        # Every marksman build wants crit and lifesteal even when the skills do
        # not mention them; without this the item and talent columns read as if
        # Berserker's Fury were irrelevant.
        for role_need in ("Crit", "Lifesteal"):
            if role_need not in needs:
                needs.append(role_need)
    return needs


def needs_in_text(text: str, needs: list[str]) -> list[str]:
    text = text.lower()
    return [need for need in needs if any(pattern in text for pattern in NEED_MATCHERS.get(need, ()))]


def matched_needs(item_id: int, needs: list[str]) -> list[str]:
    return needs_in_text(" | ".join(item_stats(item_id)), needs)


# ---------------------------------------------------------------- full build

def damage_type(best: dict, needs: list[str]) -> str:
    """Physical or magic, from the skill needs first and the data items second."""
    has_physical = "Physical Attack" in needs
    has_magic = "Magic Power" in needs
    if has_physical and not has_magic:
        return "physical"
    if has_magic and not has_physical:
        return "magic"
    counts = {"Attack": 0, "Magic": 0}
    for item_id in best["equip_ids"]:
        kind = (EQUIPMENT.get(item_id) or {}).get("equiptypename")
        if kind in counts:
            counts[kind] += 1
    if counts["Attack"] > counts["Magic"]:
        return "physical"
    if counts["Magic"] > counts["Attack"]:
        return "magic"
    return "hybrid"


def boot_key(role: str, damage: str, needs: list[str]) -> str:
    if role == "Support":
        return "support"
    if role == "Tank":
        return "tank"
    if role == "Marksman":
        return "attack_speed"
    if damage == "magic":
        return "cdr" if "Cooldown Reduction" in needs else "magic"
    return "physical"


def extra_pools(role: str, damage: str) -> list[list[int]]:
    """Up to three slots: power spike, sustain, then defense."""
    if role == "Tank":
        return [DEFENSE_BY_ROLE["Tank"], DEFENSE_BY_ROLE["Tank"] + SUSTAIN["Tank"], DEFENSE_BY_ROLE["Tank"]]
    if role == "Support":
        return [SUSTAIN["Support"], DEFENSE_BY_ROLE["Support"], SUSTAIN["Support"]]
    if damage == "magic":
        return [MAGIC_POWER, SUSTAIN["Mage"] + DEFENSE_BY_ROLE["Mage"], DEFENSE_BY_ROLE["Mage"]]
    if damage == "hybrid":
        return [
            HYBRID_POWER,
            SUSTAIN.get(role, SUSTAIN["Fighter"]) + DEFENSE_BY_ROLE.get(role, DEFENSE_BY_ROLE["Fighter"]),
            DEFENSE_BY_ROLE.get(role, DEFENSE_BY_ROLE["Fighter"]),
        ]
    if role == "Marksman":
        return [PHYS_POWER["Marksman"], SUSTAIN["Marksman"] + DEFENSE_BY_ROLE["Marksman"], DEFENSE_BY_ROLE["Marksman"]]
    if role == "Assassin":
        return [PHYS_POWER["Assassin"], SUSTAIN["Assassin"] + DEFENSE_BY_ROLE["Assassin"], DEFENSE_BY_ROLE["Assassin"]]
    return [PHYS_POWER["Fighter"] + SUSTAIN["Fighter"], DEFENSE_BY_ROLE["Fighter"], DEFENSE_BY_ROLE["Fighter"]]


def pick_item(pool: list[int], needs: list[str], used: set[int]) -> int | None:
    """Best item for the hero's needs, keeping the pool order as tie-breaker."""
    best: tuple[float, int] | None = None
    for order, item_id in enumerate(pool):
        if item_id in used or item_id not in EQUIPMENT:
            continue
        hits = matched_needs(item_id, needs)
        weight = sum(len(needs) - index for index, need in enumerate(needs) if need in hits)
        score = weight * 10 - order
        if best is None or score > best[0]:
            best = (score, item_id)
    return best[1] if best else None


def build_entry(item_id: int, source: str, needs: list[str], reason: str) -> dict:
    hits = matched_needs(item_id, needs)
    if hits:
        reason = f"{reason} Mengisi {', '.join(hits)}."
    return {"id": item_id, "source": source, "reason": reason, "hits": hits}


def complete_build(record: dict, best: dict, lane: str) -> list[dict]:
    """The three data items plus boots and two editorial items, in buy order."""
    needs = record["needs"]
    role = record["roles"][0]
    damage = damage_type(best, needs)
    used = set(best["equip_ids"])
    entries: list[dict] = []

    boots_id = BOOTS.get(lane if lane in ("jungle", "roam") else "default", BOOTS["default"]).get(
        boot_key(role, damage, needs)
    )
    if boots_id and boots_id not in used:
        entries.append(build_entry(boots_id, "Saran", needs, f"Boots untuk lane {LANE_NAMES.get(lane, lane)}."))
        used.add(boots_id)

    for item_id in best["equip_ids"]:
        entries.append(build_entry(item_id, "Data", needs, "Item inti dari build OP score tertinggi."))

    if role == "Tank":
        labels = ("Pertahanan tambahan", "Sustain / pertahanan", "Pertahanan tambahan")
    elif role == "Support":
        labels = ("Utility / heal", "Pertahanan", "Utility tambahan")
    else:
        labels = ("Penambah damage", "Sustain / pertahanan", "Pertahanan tambahan")
    slots = max(0, 6 - len(entries))
    for index, pool in enumerate(extra_pools(role, damage)[:slots]):
        item_id = pick_item(pool, needs, used)
        if item_id is None:
            continue
        reason = labels[index] if index < len(labels) else "Pelengkap build"
        entries.append(build_entry(item_id, "Saran", needs, f"{reason} agar build genap 6 item."))
        used.add(item_id)

    if len(entries) < 6:
        fallback = [
            item_id
            for item_id in ALL_COMPLETED
            if item_id not in used and fallback_fits(item_id, damage)
        ]
        for item_id in fallback:
            if len(entries) >= 6:
                break
            entries.append(build_entry(item_id, "Saran", needs, "Pelengkap build agar genap 6 item."))
            used.add(item_id)
    return entries


def render_full_build(record: dict, best: dict, lane: str) -> tuple[list[str], list[dict]]:
    needs = record["needs"]
    entries = complete_build(record, best, lane)
    lines = [
        "### 🛒 Build lengkap 6 item",
        "",
        "| # | Item | Tipe | Stat | Kenapa ada di build | Sumber |",
        "|---|------|------|------|---------------------|--------|",
    ]
    for position, entry in enumerate(entries, start=1):
        item = EQUIPMENT.get(entry["id"]) or {}
        stats = "<br>".join(item_stats(entry["id"])) or "—"
        reason = entry["reason"].replace("|", "/")
        source = "**Data**" if entry["source"] == "Data" else "Saran"
        lines.append(
            f"| {position} | **{item_name(entry['id'])}** | {item.get('equiptypename') or '—'} "
            f"| {stats} | {reason} | {source} |"
        )
    effects = []
    for entry in entries:
        effect = item_effect(entry["id"])
        if effect:
            effects.append(f"- **{item_name(entry['id'])}** — {effect}")
    if effects:
        lines += ["", "**Efek pasif:**", *effects]
    lines += [
        "",
        "> [!info] Sumber tiap item",
        "> Item **Data** berasal dari build dengan OP score tertinggi (win rate + pick rate). "
        "Boots dan item **Saran** adalah pelengkap editor: dipilih dari stat yang dibutuhkan skill hero, "
        "tipe damage, dan lane-nya supaya build-nya utuh 6 item.",
        "",
    ]
    return lines, entries



def scaling_cell(description: str) -> str:
    text = clean(description).lower()
    found = []
    for label, pattern in (
        ("Magic Power", r"magic power"),
        ("Physical Attack", r"physical attack"),
        ("Max HP", r"(?:max|total) hp"),
        ("HP Regen", r"hp regen"),
        ("Mana", r"mana"),
    ):
        count = len(re.findall(pattern, text))
        if count:
            found.append(f"{label} ×{count}")
    return ", ".join(found) or "—"


def order_needs(needs: list[str], role: str) -> list[str]:
    priority = ROLE_NEEDS.get(role, [])
    return sorted(needs, key=lambda need: priority.index(need) if need in priority else len(priority))


SKILL_LABELS = {40: "Passive", 10: "Skill 1", 20: "Skill 2", 30: "Ultimate"}


def skill_label(skill: dict, index: int) -> str:
    """Upstream skill IDs end in 10/20/30/40; transformed kits reuse the pattern."""
    skill_id = skill.get("skillid")
    if isinstance(skill_id, int):
        label = SKILL_LABELS.get(skill_id % 100)
        if label:
            return label
    if index == 0 and not clean(skill.get("skillcd&cost")):
        return "Passive"
    return ""


# ---------------------------------------------------------------- hero data

def hero_ids() -> list[int]:
    heroes = load_json(os.path.join(CACHE, "heroes.json"), {}) or {}
    ids = []
    for record in (heroes.get("data") or {}).get("records") or []:
        hero_id = (record.get("data") or {}).get("hero_id")
        if isinstance(hero_id, int):
            ids.append(hero_id)
    return sorted(ids)


def hero_names() -> dict[int, str]:
    heroes = load_json(os.path.join(CACHE, "heroes.json"), {}) or {}
    names = {}
    for record in (heroes.get("data") or {}).get("records") or []:
        data = record.get("data") or {}
        hero = (data.get("hero") or {}).get("data") or {}
        if isinstance(data.get("hero_id"), int):
            names[data["hero_id"]] = clean(hero.get("name")) or f"Hero {data['hero_id']}"
    return names


NAMES = hero_names()


def build_views(lane: str, hero_id: int) -> list[dict]:
    payload = load_raw(f"hero_{hero_id}_builds_{lane}")
    records = ((payload or {}).get("data") or {}).get("records") or []
    builds = ((records[0].get("data") or {}).get("build") if records else None) or []
    views = []
    for build in builds:
        if not isinstance(build, dict):
            continue
        score = score_build(build.get("build_win_rate"), build.get("build_pick_rate"))
        equip_ids = [value for value in build.get("equipid") or [] if isinstance(value, int)]
        emblem = ((build.get("emblem") or {}).get("data")) or {}
        emblem_attr = emblem.get("emblemattr") or {}
        attributes = split_lines(emblem_attr.get("emblemattr"))
        spell = (((build.get("battleskill") or {}).get("data") or {}).get("__data")) or {}
        talents = [TALENTS[value] for value in build.get("new_rune_skill") or [] if value in TALENTS]
        views.append(
            {
                "score": score,
                "equip_ids": equip_ids,
                "equip_names": [item_name(value) for value in equip_ids],
                "emblem": {
                    "id": emblem.get("emblemid"),
                    "name": clean(emblem.get("emblemname")) or "—",
                    "attributes": attributes,
                },
                "talents": talents,
                "spell": {
                    "name": clean(spell.get("skillname")) or "—",
                    "description": clean(spell.get("skilldesc")),
                    "short": clean(((build.get("battleskill") or {}).get("data") or {}).get("skillshortdesc")),
                },
            }
        )
    views.sort(key=lambda view: (view["score"]["op_score"], view["score"]["pick_rate"]), reverse=True)
    for rank, view in enumerate(views, start=1):
        view["rank"] = rank
    return views


def hero_detail(hero_id: int) -> dict | None:
    payload = load_raw(f"hero_{hero_id}_detail")
    records = ((payload or {}).get("data") or {}).get("records") or []
    if not records:
        return None
    return (records[0].get("data") or {})


def hero_stats(hero_id: int) -> dict:
    payload = load_raw(f"hero_{hero_id}_stats")
    records = ((payload or {}).get("data") or {}).get("records") or []
    if not records:
        return {}
    return (records[0].get("data") or {})


def hero_lanes(hero_id: int) -> list[str]:
    lanes = []
    for path in glob.glob(os.path.join(RAW, f"hero_{hero_id}_builds_*.json")):
        lane = os.path.basename(path).split("_builds_")[1][:-5]
        if lane in LANE_NAMES and os.path.getsize(path) > 0:
            lanes.append(lane)
    order = {lane: index for index, lane in enumerate(LANE_NAMES)}
    return sorted(set(lanes), key=lambda lane: order.get(lane, 99))


def hero_combos(hero_id: int) -> list[dict]:
    payload = load_raw(f"hero_{hero_id}_combos")
    records = ((payload or {}).get("data") or {}).get("records") or []
    combos = []
    for record in records:
        data = record.get("data") or {}
        description = clean(data.get("desc"))
        if description:
            combos.append({"title": clean(data.get("title")) or "Combo", "description": description})
    return combos[:3]


def hero_trends(hero_id: int) -> list[dict]:
    payload = load_raw(f"hero_{hero_id}_trends")
    records = ((payload or {}).get("data") or {}).get("records") or []
    if not records:
        return []
    items = ((records[0].get("data") or {}).get("win_rate") or [])
    items = [item for item in items if isinstance(item, dict) and item.get("date")]
    items.sort(key=lambda item: item["date"])
    return items[-7:]


def hero_relations(detail: dict) -> list[dict]:
    relation = (detail or {}).get("relation") or {}
    result = []
    for key, title in (("assist", "Sinergi"), ("strong", "Hero yang kamu counter"), ("weak", "Hero yang meng-counter kamu")):
        block = relation.get(key) or {}
        ids = [value for value in block.get("target_hero_id") or [] if isinstance(value, int) and value in NAMES]
        if not ids and not clean(block.get("desc")):
            continue
        result.append(
            {
                "key": key,
                "title": title,
                "description": clean(block.get("desc")),
                "heroes": [NAMES[value] for value in ids],
            }
        )
    return result


# ---------------------------------------------------------------- rendering

def render_items(view: dict, needs: list[str]) -> list[str]:
    lines = [
        "| # | Item | Tipe | Stat | Cocok untuk |",
        "|---|------|------|------|-------------|",
    ]
    for position, item_id in enumerate(view["equip_ids"], start=1):
        item = EQUIPMENT.get(item_id) or {}
        stats = "<br>".join(item_stats(item_id)) or "—"
        hits = matched_needs(item_id, needs)
        lines.append(
            f"| {position} | **{item_name(item_id)}** | {item.get('equiptypename') or '—'} "
            f"| {stats} | {', '.join(hits) if hits else '—'} |"
        )
    effects = []
    for item_id in view["equip_ids"]:
        effect = item_effect(item_id)
        if effect:
            effects.append(f"- **{item_name(item_id)}** — {effect}")
    if effects:
        lines += ["", "**Efek pasif:**", *effects]
    return lines


TALENT_MATCHERS = {
    "Cooldown Reduction": ("cooldown reduction",),
    "Healing Effect": ("healing effect", "healing", "shield"),
    "Max HP": ("max hp", "extra hp"),
    "Movement Speed": ("movement speed",),
    "Mana": ("mana",),
    "Physical Attack": ("physical attack", "adaptive attack"),
    "Magic Power": ("magic power", "adaptive attack"),
    "Attack Speed": ("attack speed",),
    "Defense": ("defense",),
    "Crit": ("crit chance", "crit damage"),
    "Lifesteal": ("lifesteal", "spell vamp"),
    "Damage": ("damage", "penetration"),
}


def talent_fit(description: str, needs: list[str]) -> str:
    """What a talent gives, marked when it matches what the hero actually needs."""
    text = description.lower()
    given = [label for label, words in TALENT_MATCHERS.items() if any(word in text for word in words)]
    relevant = [label for label in given if label in needs]
    if relevant:
        return "✅ " + ", ".join(relevant)
    if given:
        return ", ".join(given) + " (bukan prioritas hero)"
    return "—"


def render_emblem(view: dict, needs: list[str], roles: list[str]) -> list[str]:
    emblem = view["emblem"]
    lines = [f"### 🔮 Emblem — {emblem['name']}", ""]
    if emblem["attributes"]:
        lines += [f"- {attribute}" for attribute in emblem["attributes"]]
        covered = needs_in_text(" ".join(emblem["attributes"]), needs)
        if covered:
            lines += [
                "",
                f"**Cocok untuk hero:** {', '.join(covered)} "
                f"({len(covered)}/{len(needs)} kebutuhan stat skill-nya).",
            ]
        else:
            lines += ["", "**Cocok untuk hero:** atribut umum; tidak ada stat skill yang spesifik terpenuhi."]
        if emblem["name"] == "All":
            lines += [
                "",
                "> [!note] Arti emblem `All`",
                "> `All` adalah **emblem umum (common)** yang bisa dipakai semua hero. Bonusnya generik "
                "(HP/mana regen, Max HP, Adaptive Attack), bukan bonus khusus role. Data build memilihnya, "
                "jadi tetap saya tampilkan — tapi emblem role biasanya lebih spesifik.",
            ]
            role = roles[0] if roles else "Mage"
            attributes = ROLE_EMBLEM_ATTRS.get(role)
            if attributes:
                covered_alt = needs_in_text(" ".join(attributes), needs)
                lines += [
                    "",
                    f"**Alternatif lebih spesifik — Emblem {role}:** {', '.join(attributes)}.",
                ]
                if covered_alt:
                    lines.append(
                        f"→ Mengisi {', '.join(covered_alt)} "
                        f"({len(covered_alt)}/{len(needs)} kebutuhan stat skill hero)."
                    )
    else:
        lines.append("- Data atribut emblem tidak tersedia.")
    lines.append("")
    if view["talents"]:
        lines += [
            "| Tier | Talent | Efek | Untuk hero ini |",
            "|------|--------|------|----------------|",
        ]
        for talent in view["talents"]:
            lines.append(
                f"| {talent.get('tier') or '—'} | **{talent['name']}** "
                f"| {first_sentence(talent['description'], 120) or '—'} "
                f"| {talent_fit(talent['description'], needs)} |"
            )
        lines += [
            "",
            "> Talent mengikuti build dengan OP score tertinggi. Tanda ✅ berarti efek talent mengisi stat "
            "yang dibutuhkan skill hero; tanpa tanda berarti efeknya umum.",
        ]
    else:
        lines.append("- Data talent tidak tersedia.")
    lines.append("")
    spell = view["spell"]
    lines.append(f"### ✨ Battle Spell — {spell['name']}")
    lines.append("")
    if spell["short"] or spell["description"]:
        lines.append(f"- **{spell['name']}** ({spell['short'] or '—'}) — {first_sentence(spell['description'], 160)}")
    else:
        lines.append("- Data battle spell tidak tersedia.")
    return lines


def render_other_builds(views: list[dict], needs: list[str]) -> list[str]:
    if len(views) < 2:
        return []
    lines = [
        "## 🔀 Build alternatif (lane yang sama)",
        "",
        "| # | OP Score | Tier | WR | Pick | Item | Emblem | Spell |",
        "|---|----------|------|----|------|------|--------|-------|",
    ]
    for view in views[1:]:
        score = view["score"]
        items = ", ".join(view["equip_names"])
        lines.append(
            f"| {view['rank']} | {score['op_score']:.1f} | {score['tier']} | {pct(score['win_rate'])} "
            f"| {pct(score['pick_rate'])} | {items} | {view['emblem']['name']} | {view['spell']['name']} |"
        )
    return lines


def render_lane_table(records: list[dict]) -> list[str]:
    lines = [
        "| Lane | OP Score | Tier | WR | Pick | Item inti | Emblem | Spell |",
        "|------|----------|------|----|------|-----------|--------|-------|",
    ]
    for record in records:
        best = record["lane_builds"][0]
        score = best["score"]
        lines.append(
            f"| {LANE_NAMES.get(record['lane'], record['lane'])} | {score['op_score']:.1f} | {score['tier']} "
            f"| {pct(score['win_rate'])} | {pct(score['pick_rate'])} | {', '.join(best['equip_names'])} "
            f"| {best['emblem']['name']} | {best['spell']['name']} |"
        )
    return lines


def build_hero_record(hero_id: int) -> dict:
    detail = hero_detail(hero_id)
    hero = ((detail or {}).get("hero") or {}).get("data") or {}
    name = clean(hero.get("name")) or NAMES.get(hero_id) or f"Hero {hero_id}"
    roles = [clean(value) for value in hero.get("sortlabel") or [] if clean(value) in ROLE_TAGS]
    if not roles:
        roles = [clean(value) for value in hero.get("speciality") or [] if clean(value) in ROLE_TAGS]
    if not roles:
        roles = ["Unknown"]
    role = roles[0]
    lanes = hero_lanes(hero_id)
    lane_builds = {lane: build_views(lane, hero_id) for lane in lanes}
    lane_builds = {lane: views for lane, views in lane_builds.items() if views}

    stats = hero_stats(hero_id)
    meta = score_hero(
        stats.get("main_hero_win_rate"),
        stats.get("main_hero_appearance_rate"),
        stats.get("main_hero_ban_rate"),
    )

    skills = []
    seen_skills = set()
    for group in hero.get("heroskilllist") or []:
        for skill in group.get("skilllist") or []:
            key = (skill.get("skillid"), clean(skill.get("skillname")))
            if key in seen_skills:
                continue
            seen_skills.add(key)
            skills.append(skill)

    needs = order_needs(hero_needs(skills, role), role)
    primary_lane = None
    if lane_builds:
        primary_lane = max(
            lane_builds,
            key=lambda lane: (
                lane_builds[lane][0]["score"]["op_score"] * (0.4 + 0.6 * lane_builds[lane][0]["score"]["confidence"]),
                lane_builds[lane][0]["score"]["op_score"],
            ),
        )

    return {
        "id": hero_id,
        "name": name,
        "role": " / ".join(roles),
        "roles": roles,
        "speciality": [clean(value) for value in hero.get("speciality") or [] if clean(value)],
        "difficulty": hero.get("difficulty"),
        "image": hero.get("painting") or hero.get("head") or "",
        "story": clean(hero.get("story")),
        "lanes": list(lane_builds),
        "lane_builds": lane_builds,
        "primary_lane": primary_lane,
        "stats": stats,
        "meta": meta,
        "skills": skills,
        "needs": needs,
        "combos": hero_combos(hero_id),
        "trends": hero_trends(hero_id),
        "relations": hero_relations(detail or {}),
    }


def render_hero(record: dict) -> str:
    name = record["name"]
    role = record["role"]
    meta = record["meta"]
    lanes = record["lanes"]
    primary = record["primary_lane"]
    best = record["lane_builds"][primary][0] if primary else None
    score = best["score"] if best else None
    needs = record["needs"]
    build_tier = score["tier"] if score else "—"

    tags = ["mlbb", "mlbb/hero"]
    for role_name in record["roles"]:
        role_tag = ROLE_TAGS.get(role_name)
        if role_tag and f"mlbb/role/{role_tag}" not in tags:
            tags.append(f"mlbb/role/{role_tag}")
    for lane in lanes:
        tags.append(f"mlbb/lane/{lane}")
    if score:
        tags.append(f"mlbb/build/{tier_tag(build_tier)}")
    tags.append(f"mlbb/meta/{tier_tag(meta['tier'])}")

    lines = [
        "---",
        f'title: "{name}"',
        f"hero_id: {record['id']}",
        f'role: "{role}"',
        f"lanes: [{', '.join(lanes) if lanes else ''}]",
        f"speciality: [{', '.join(json.dumps(value) for value in record['speciality'])}]",
        f'build_tier: "{build_tier}"',
        f"op_score: {score['op_score'] if score else 0}",
        f'meta_tier: "{meta["tier"]}"',
        f"meta_score: {meta['meta_score']}",
        f"win_rate: {meta['win_rate'] * 100:.2f}",
        f"pick_rate: {meta['pick_rate'] * 100:.2f}",
        f"ban_rate: {meta['ban_rate'] * 100:.2f}",
        f"data_date: {DATA_DATE}",
        "source: https://arena.rone.dev",
        "tags:",
        *[f"  - {tag}" for tag in tags],
        "---",
        "",
        f"# {name}",
        "",
        f"**{role}** · {', '.join(LANE_NAMES.get(lane, lane) for lane in lanes) if lanes else 'Lane tidak diketahui'} "
        f"· {' '.join('`#' + tag + '`' for tag in tags if tag.startswith('mlbb/'))}",
        "",
    ]
    if record["image"]:
        lines += [f"![{name}|240]({record['image']})", ""]

    if record["speciality"]:
        lines += [f"**Spesialisasi:** {' · '.join(record['speciality'])}", ""]
    if record["story"]:
        lines += [f"> {record['story']}", ""]

    if best:
        full = complete_build(record, best, primary)
        full_names = [item_name(entry["id"]) for entry in full]
        lines += [
            "> [!info] Ringkasan",
            f"> **Build terbaik:** **{build_tier}** ({score['op_score']:.1f}/100, confidence {score['confidence_label']}) "
            f"— {', '.join(best['equip_names'])}",
            f"> **Build lengkap 6 item:** {' → '.join(full_names)}",
            f"> **Meta hero:** **{meta['tier']}** ({meta['meta_score']:.1f}/100) · WR {pct(meta['win_rate'])} · "
            f"pick {pct(meta['pick_rate'])} · ban {pct(meta['ban_rate'])}",
            "",
        ]
    else:
        lines += [
            "> [!warning] Data build belum tersedia",
            "> Arena API belum punya data build untuk hero ini. Bagian build di bawah memakai saran role, "
            "bukan data win rate.",
            "",
        ]

    lines += [
        "## 📈 Statistik hero (semua rank)",
        "",
        "| Metrik | Nilai | Skala |",
        "|--------|-------|-------|",
        f"| Win rate | **{pct(meta['win_rate'])}** | {bar(meta['win_rate'] * 100)} |",
        f"| Pick rate | **{pct(meta['pick_rate'])}** | {bar(min(1.0, meta['pick_rate'] / 0.10) * 100)} |",
        f"| Ban rate | **{pct(meta['ban_rate'])}** | {bar(min(1.0, meta['ban_rate'] / 0.30) * 100)} |",
        f"| Meta score | **{meta['meta_score']:.1f}** | {bar(meta['meta_score'])} |",
        "",
        f"**Tier meta: {meta['tier']}** — hero ini {VERDICT.get(meta['tier'], '')}",
        "",
        "> [!note] Cara membaca",
        "> Meta score menggabungkan win rate, pick rate, dan ban rate. Skor build (OP score) hanya menilai "
        "satu build dari win rate dan pick rate-nya. Angka kecil artinya sampelnya sedikit — lihat label confidence. "
        "Bar pick diskalakan ke 10%, bar ban ke 30% (batas atas yang dipakai meta score).",
        "",
    ]

    if record["trends"]:
        lines += [
            "## 📉 Tren 7 hari terakhir",
            "",
            "| Tanggal | Win rate | Pick rate | Ban rate |",
            "|----------|----------|-----------|----------|",
        ]
        for item in record["trends"]:
            lines.append(
                f"| {item['date']} | {pct(item.get('win_rate'))} "
                f"| {pct(item.get('app_rate'))} | {pct(item.get('ban_rate'))} |"
            )
        first, last = record["trends"][0], record["trends"][-1]
        delta = (last.get("win_rate") or 0) * 100 - (first.get("win_rate") or 0) * 100
        arrow = "▲" if delta > 0.01 else ("▼" if delta < -0.01 else "—")
        lines += [
            "",
            f"**Perubahan WR 7 hari:** {arrow} {delta:+.2f} poin "
            f"(dari {pct(first.get('win_rate'))} ke {pct(last.get('win_rate'))}).",
            "",
        ]

    if best:
        lines += [
            "## ⚔️ Build terbaik",
            "",
            f"### {LANE_NAMES.get(primary, primary)} · OP Score {score['op_score']:.1f} ({build_tier})",
            "",
            f"{bar(score['op_score'], 20)}",
            "",
            f"- **Win rate build:** {pct(score['win_rate'])}",
            f"- **Pick rate build:** {pct(score['pick_rate'])}",
            f"- **Confidence:** {score['confidence_label']} ({score['confidence']:.2f})",
            f"- **Cocok dengan kebutuhan hero:** {', '.join(needs) if needs else 'stat umum'}",
            "",
            f"> [!tip] {build_tier} — {BUILD_VERDICT.get(build_tier, '')}",
            "",
        ]
        if score["win_rate"] < 0.50:
            lines += [
                "> [!warning] Win rate build di bawah 50%",
                "> Build terbaik hero ini pun kalah lebih sering daripada menang di data saat ini. Tidak ada build "
                "yang benar-benar unggul; pakai catatan ini sebagai titik awal, bukan patokan.",
                "",
            ]
        full_lines, full_entries = render_full_build(record, best, primary)
        lines += [
            *full_lines,
            *render_emblem(best, needs, record["roles"]),
            "",
            "### 🔁 Alternatif situasional",
            "",
        ]
        situational_role = best["emblem"]["name"] if best["emblem"]["name"] in SITUATIONAL else record["roles"][0]
        situational = [
            line
            for line in SITUATIONAL.get(situational_role, SITUATIONAL["Mage"])
            if not any(item_name.lower() in line.lower() for item_name in best["equip_names"])
        ]
        lines += [f"- {line}" for line in situational[:4] or SITUATIONAL["Mage"][:4]]
        lines += [
            "",
            "> Alternatif di atas dipakai hanya kalau komposisi lawan menuntutnya (mis. butuh anti-heal, "
            "penetrasi armor, atau bantalan burst). Build utama tetap 6 item di atas.",
            "",
        ]

        lines += ["## 🧠 Kenapa build ini cocok dengan skill-nya", ""]
        needs_text = ", ".join(needs) if needs else "stat dasar"
        lines.append(
            f"- **Kebutuhan stat (dari skill + role):** {needs_text}. "
            + (
                "Diambil dari rasio di deskripsi skill (Magic Power / Physical Attack / HP), tag skill, "
                "dan kebutuhan umum role seperti crit untuk marksman."
                if needs
                else ""
            )
        )
        covered = sorted({need for entry in full_entries for need in entry["hits"]})
        lines.append(
            f"- **Yang dipenuhi build 6 item:** {', '.join(covered) if covered else 'belum banyak'} "
            f"({len(covered)}/{len(needs) if needs else 0} kebutuhan)."
        )
        if needs and len(covered) / len(needs) < 0.5:
            lines.append(
                "- ⚠️ **Build 6 item ini masih kurang mengisi stat utama hero.** Win rate build data bisa datang "
                "dari situasi tertentu; bandingkan dengan build alternatif di bawah."
            )
        if best["emblem"]["attributes"]:
            lines.append(
                f"- **Emblem {best['emblem']['name']}:** {', '.join(best['emblem']['attributes'])}."
            )
        if best["talents"]:
            lines.append(
                "- **Talent:** " + ", ".join(f"{talent['name']} (tier {talent.get('tier') or '—'})" for talent in best["talents"]) + "."
            )
        lines.append(
            f"- **Battle spell {best['spell']['name']}:** {first_sentence(best['spell']['description'], 120) or '—'}"
        )
        if score["confidence_label"] == "low":
            lines.append(
                "- ⚠️ **Pick rate build ini di bawah 1%.** Sampelnya tipis; win rate tinggi bisa saja kebetulan. "
                "Pakai sebagai eksperimen, bukan patokan."
            )
        elif score["confidence_label"] == "medium":
            lines.append(
                "- Pick rate build ini 1–3%: datanya cukup, tetapi tetap cek build alternatif."
            )
        lines.append("")

        if len(record["lane_builds"][primary]) > 1:
            lines += render_other_builds(record["lane_builds"][primary], needs) + [""]

    if len(record["lanes"]) > 1:
        lines += ["## 🗺️ Build di lane lain", ""]
        lines += render_lane_table(
            [
                {"lane": lane, "lane_builds": record["lane_builds"][lane]}
                for lane in record["lanes"]
                if lane != primary
            ]
        )
        lines.append("")

    if record["skills"]:
        lines += [
            "## 🎯 Skill dan scaling",
            "",
            "| Skill | Tag | Scaling | Cooldown / Mana |",
            "|-------|-----|---------|-----------------|",
        ]
        for index, skill in enumerate(record["skills"]):
            label = skill_label(skill, index)
            tags_text = ", ".join(clean(tag.get("tagname")) for tag in skill.get("skilltag") or [] if clean(tag.get("tagname"))) or "—"
            cooldown = re.sub(r"\s+", " ", clean(skill.get("skillcd&cost"))) or "—"
            prefix = f"**{label}:** " if label else ""
            lines.append(
                f"| {prefix}{clean(skill.get('skillname')) or '—'} | {tags_text} "
                f"| {scaling_cell(skill.get('skilldesc'))} | {cooldown} |"
            )
        lines.append("")

    if record["combos"]:
        lines += ["## 🕹️ Combo dan cara main", ""]
        for combo in record["combos"]:
            lines += [f"> [!example] {combo['title']}", f"> {combo['description']}", ""]

    if record["relations"]:
        lines += ["## 🤝 Sinergi dan counter", ""]
        for relation in record["relations"]:
            lines.append(f"### {relation['title']}")
            if relation["description"]:
                lines.append(f"> {relation['description']}")
            if relation["heroes"]:
                lines.append("")
                lines.append("**Hero:** " + " · ".join(link(hero) for hero in relation["heroes"]))
            lines.append("")

    lines += [
        "---",
        "",
        f"**Sumber:** data [Rone Arena API](https://arena.rone.dev) rank `all`, diambil {DATA_DATE}. "
        "Build data berisi 3–4 item inti; boots dan item saran adalah rekomendasi editor, bukan hasil win rate.",
        "",
        "**Skor:** `OP = 100 × (0.70 × win_component + 0.30 × popularity_component)`, "
        "`win_component = (WR − 50%) / 10%`, `popularity = pick / 10%`. "
        "Meta hero: `100 × (0.60 × win + 0.25 × pick + 0.15 × ban)`.",
        "",
        "**Kembali ke:** [[Mobile Legends]] · [[Tier List]]"
        + (f" · [[Lane - {LANE_NAMES.get(primary, primary)}]]" if primary else ""),
        "",
    ]
    return "\n".join(lines)


def render_index(records: list[dict]) -> str:
    def rank_key(record: dict):
        lane = record["primary_lane"]
        if not lane:
            return (-1.0, -1.0, -1.0)
        best = record["lane_builds"][lane][0]["score"]
        return (best["op_score"], best["win_rate"], best["pick_rate"])

    ranked = sorted(records, key=rank_key, reverse=True)
    lines = [
        "---",
        'title: "Mobile Legends"',
        "tags:",
        "  - mlbb",
        "  - mlbb/index",
        f"data_date: {DATA_DATE}",
        "---",
        "",
        "# 🏆 Mobile Legends — Build Sheet",
        "",
        "> [!info] Tentang vault ini",
        f"> {len(records)} hero, satu catatan per hero. Semua angka diambil dari Arena API (rank `all`) pada {DATA_DATE} "
        f"(versi game `{GAME_VERSION}`).",
        "> Setiap catatan berisi **build lengkap 6 item** (3–4 item inti dari data + boots + item saran), emblem, "
        "talent, battle spell, tren WR 7 hari, alasan kecocokan dengan skill, combo, serta sinergi dan counter.",
        "",
        "## Cara pakai",
        "",
        "- Buka catatan hero dari tabel di bawah, lalu contek **Build terbaik** dan **Emblem**.",
        "- Emblem bertanda `All` = emblem umum; di catatan hero yang bersangkutan ada saran emblem role yang lebih spesifik.",
        "- Demo rekomendasi sinergi/counter (offline): buka `Mobile Legends/apps/index.html` di browser.",
        "- Filter dengan tag: `#mlbb/role/mage`, `#mlbb/lane/roam`, `#mlbb/build/s`, `#mlbb/meta/a`.",
        "- `#mlbb/build/*` menilai build, `#mlbb/meta/*` menilai hero secara keseluruhan.",
        "- Halaman bantu: [[Tier List]] dan catatan per lane: "
        + " · ".join(f"[[Lane - {name}]]" for name in LANE_NAMES.values()),
        "",
        "> [!warning] Batasan data",
        "> Build dari API berisi **3–4 item inti**. Setiap catatan menambahkan **boots + item saran** agar "
        "build-nya lengkap 6 item; bagian saran itu bukan hasil win rate. Win rate build dengan pick rate di "
        "bawah 1% bisa menyesatkan — cek label confidence.",
        "",
        "## Skor yang dipakai",
        "",
        "| Skor | Rumus | Arti |",
        "|------|-------|------|",
        "| OP Score build | `100 × (0.70 × win + 0.30 × pick)` | Kekuatan satu build |",
        "| Meta score hero | `100 × (0.60 × win + 0.25 × pick + 0.15 × ban)` | Posisi hero di meta |",
        "",
        "Tier: **S** ≥ 80 · **A** ≥ 65 · **B** ≥ 50 · **C** ≥ 35 · **D** < 35.",
        "",
    ]

    movers = []
    for record in records:
        trends = record["trends"]
        if len(trends) >= 2:
            delta = ((trends[-1].get("win_rate") or 0) - (trends[0].get("win_rate") or 0)) * 100
            movers.append((delta, record))
    lines += ["## 🔺🔻 Pergerakan WR 7 hari", ""]
    for title, items in (("Naik", sorted(movers, key=lambda item: item[0], reverse=True)[:5]),
                         ("Turun", sorted(movers, key=lambda item: item[0])[:5])):
        lines += [f"**{title}:**", "", "| Hero | Δ WR | WR terbaru |", "|------|------|-----------|"]
        for delta, record in items:
            latest = record["trends"][-1].get("win_rate")
            lines.append(f"| {link(record['name'])} | {delta:+.2f} poin | {pct(latest)} |")
        lines.append("")

    lines += [
        "## Top 20 build (OP score)",
        "",
        "| # | Hero | Role | Lane | Build | OP | WR | Pick |",
        "|---|------|------|------|-------|----|----|------|",
    ]
    for position, record in enumerate(ranked[:20], start=1):
        lane = record["primary_lane"]
        if not lane:
            continue
        best = record["lane_builds"][lane][0]
        score = best["score"]
        lines.append(
            f"| {position} | {link(record['name'])} | {record['role']} | {LANE_NAMES.get(lane, lane)} "
            f"| {score['tier']} | {score['op_score']:.1f} | {pct(score['win_rate'])} | {pct(score['pick_rate'])} |"
        )
    lines += ["", "## Semua hero", "", "| Hero | Role | Lane | Build | OP | Meta | WR |", "|------|------|------|-------|----|------|----|"]
    for record in sorted(records, key=lambda item: (item["role"], item["name"])):
        lane = record["primary_lane"]
        if not lane:
            lines.append(f"| {link(record['name'])} | {record['role']} | — | — | — | {record['meta']['tier']} | {pct(record['meta']['win_rate'])} |")
            continue
        best = record["lane_builds"][lane][0]
        lines.append(
            f"| {link(record['name'])} | {record['role']} | {LANE_NAMES.get(lane, lane)} | {best['score']['tier']} "
            f"| {best['score']['op_score']:.1f} | {record['meta']['tier']} ({record['meta']['meta_score']:.1f}) | {pct(record['meta']['win_rate'])} |"
        )
    lines += [
        "",
        "---",
        "",
        f"**Sumber:** [arena.rone.dev](https://arena.rone.dev) · diambil {DATA_DATE} · rank `all`.",
        "**Generator:** `Mobile Legends/.generator/generate_vault.py` (cache data di `%TEMP%\\opencode\\mlbb-cache`).",
        "",
    ]
    return "\n".join(lines)


def render_lane(lane: str, records: list[dict]) -> str:
    heroes = [record for record in records if lane in record["lane_builds"]]
    heroes.sort(key=lambda record: record["lane_builds"][lane][0]["score"]["op_score"], reverse=True)
    lines = [
        "---",
        f'title: "Lane - {LANE_NAMES[lane]}"',
        "tags:",
        "  - mlbb",
        "  - mlbb/lane-index",
        f"  - mlbb/lane/{lane}",
        f"data_date: {DATA_DATE}",
        "---",
        "",
        f"# 🗺️ Lane — {LANE_NAMES[lane]}",
        "",
        f"{len(heroes)} hero punya data build di lane ini, diurutkan dari OP score tertinggi.",
        "",
        "| Hero | Role | Build | OP | WR | Pick | Item inti | Emblem |",
        "|------|------|-------|----|----|------|-----------|--------|",
    ]
    for record in heroes:
        best = record["lane_builds"][lane][0]
        score = best["score"]
        lines.append(
            f"| {link(record['name'])} | {record['role']} | {score['tier']} | {score['op_score']:.1f} "
            f"| {pct(score['win_rate'])} | {pct(score['pick_rate'])} | {', '.join(best['equip_names'])} | {best['emblem']['name']} |"
        )
    lines += ["", "**Kembali ke:** [[Mobile Legends]]", ""]
    return "\n".join(lines)


def render_tier_list(records: list[dict]) -> str:
    by_tier = {tier: [] for tier in ("S", "A", "B", "C", "D")}
    for record in records:
        by_tier.setdefault(record["meta"]["tier"], []).append(record)
    lines = [
        "---",
        'title: "Tier List"',
        "tags:",
        "  - mlbb",
        "  - mlbb/tier-list",
        f"data_date: {DATA_DATE}",
        "---",
        "",
        "# 🥇 Tier List",
        "",
        "Dua penilaian: **Meta** (kekuatan hero secara keseluruhan) dan **Build** (kekuatan build terbaiknya).",
        "",
    ]
    for tier in ("S", "A", "B", "C", "D"):
        heroes = sorted(by_tier.get(tier, []), key=lambda record: record["meta"]["meta_score"], reverse=True)
        if not heroes:
            continue
        lines += [f"## Tier {tier} — Meta", "", "| Hero | Role | Meta | WR | Pick | Ban | Build |", "|------|------|------|----|------|-----|-------|"]
        for record in heroes:
            lane = record["primary_lane"]
            build_tier = record["lane_builds"][lane][0]["score"]["tier"] if lane else "—"
            lines.append(
                f"| {link(record['name'])} | {record['role']} | {record['meta']['meta_score']:.1f} "
                f"| {pct(record['meta']['win_rate'])} | {pct(record['meta']['pick_rate'])} | {pct(record['meta']['ban_rate'])} | {build_tier} |"
            )
        lines.append("")
    lines += ["**Kembali ke:** [[Mobile Legends]]", ""]
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", default=os.path.join(VAULT, FOLDER))
    parser.add_argument("--limit", type=int, default=0)
    args = parser.parse_args()

    heroes_folder = os.path.join(args.out, "Heroes")
    os.makedirs(heroes_folder, exist_ok=True)

    ids = hero_ids()
    if args.limit:
        ids = ids[: args.limit]
    records = []
    for index, hero_id in enumerate(ids, start=1):
        record = build_hero_record(hero_id)
        records.append(record)
        filename = safe_name(record["name"]) + ".md"
        with open(os.path.join(heroes_folder, filename), "w", encoding="utf-8", newline="\n") as fh:
            fh.write(render_hero(record))
        print(f"[{index}/{len(ids)}] {record['name']}", flush=True)

    if args.limit:
        return

    with open(os.path.join(args.out, "Mobile Legends.md"), "w", encoding="utf-8", newline="\n") as fh:
        fh.write(render_index(records))
    with open(os.path.join(args.out, "Tier List.md"), "w", encoding="utf-8", newline="\n") as fh:
        fh.write(render_tier_list(records))
    for lane in LANE_NAMES:
        with open(os.path.join(args.out, f"Lane - {LANE_NAMES[lane]}.md"), "w", encoding="utf-8", newline="\n") as fh:
            fh.write(render_lane(lane, records))
    print(f"done: {len(records)} heroes -> {args.out}", flush=True)


if __name__ == "__main__":
    main()
