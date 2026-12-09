import random
from .settings import RED, BLUE, GOLD, GREEN, PURPLE, POISON_COLOR, ORANGE, CYAN

RELIC_CATALOG = {
    "燃燒之血": {
        "desc": "每場戰鬥勝利後恢復 6 點生命。",
        "tier": "初始",
        "color": RED,
    },
    "戰士徽記": {
        "desc": "每場戰鬥開始時獲得 1 點力量。",
        "tier": "普通",
        "color": ORANGE,
    },
    "守護徽章": {
        "desc": "每場戰鬥開始時獲得 6 點格擋。",
        "tier": "普通",
        "color": BLUE,
    },
    "戰術指南針": {
        "desc": "每回合每打出 3 張牌時，獲得 4 點格擋。",
        "tier": "普通",
        "color": CYAN,
    },
    "迅捷齒輪": {
        "desc": "每個偶數回合開始時額外獲得 1 點能量。",
        "tier": "罕見",
        "color": GOLD,
    },
    "生命符印": {
        "desc": "取得時最大生命 +10，並恢復 10 點生命。",
        "tier": "普通",
        "color": GREEN,
    },
    "貪婪金袋": {
        "desc": "每場戰鬥勝利時額外獲得 15 金幣。",
        "tier": "普通",
        "color": GOLD,
    },
    "蛇鱗毒牙": {
        "desc": "每場戰鬥開始時，對所有敵人施加 3 層中毒。",
        "tier": "罕見",
        "color": POISON_COLOR,
    },
    "旅人行囊": {
        "desc": "每場戰鬥第一回合額外抽取 2 張牌。",
        "tier": "罕見",
        "color": CYAN,
    },
    "荊棘王冠": {
        "desc": "每場戰鬥開始時獲得 3 層荊棘（反彈攻擊傷害）。",
        "tier": "罕見",
        "color": ORANGE,
    },
    "吸血獠牙": {
        "desc": "戰鬥中每擊倒一名敵人，恢復 3 點生命。",
        "tier": "罕見",
        "color": RED,
    },
    "能量水晶": {
        "desc": "【Boss 遺物】每回合最大能量永久 +1。",
        "tier": "Boss",
        "color": PURPLE,
    },
    "賢者之石": {
        "desc": "【Boss 遺物】每場戰鬥開始時力量 +2、敏捷 +2。",
        "tier": "Boss",
        "color": GOLD,
    },
    "不朽聖杯": {
        "desc": "【Boss 遺物】最大生命 +20 並立即回滿生命，每次使用藥水額外恢復 8 生命。",
        "tier": "Boss",
        "color": GREEN,
    },
}


def random_relic(owned, boss_only=False):
    if boss_only:
        pool = [k for k, v in RELIC_CATALOG.items() if v["tier"] == "Boss" and k not in owned]
    else:
        pool = [k for k, v in RELIC_CATALOG.items() if v["tier"] in ("普通", "罕見") and k not in owned]
    if not pool:
        pool = [k for k in RELIC_CATALOG if k not in owned]
    return random.choice(pool) if pool else None


POTION_CATALOG = {
    "heal_potion": {
        "name": "治療藥水",
        "desc": "立即恢復 20 點生命（戰鬥外亦可使用）。",
        "color": RED,
        "combat_only": False,
        "needs_target": False,
        "price": 45,
    },
    "fire_potion": {
        "name": "火焰藥水",
        "desc": "對鎖定敵人造成 20 點傷害。",
        "color": ORANGE,
        "combat_only": True,
        "needs_target": True,
        "price": 45,
    },
    "block_potion": {
        "name": "鐵甲藥水",
        "desc": "立即獲得 15 點格擋。",
        "color": BLUE,
        "combat_only": True,
        "needs_target": False,
        "price": 40,
    },
    "energy_potion": {
        "name": "能量藥水",
        "desc": "本回合獲得 2 點能量。",
        "color": GOLD,
        "combat_only": True,
        "needs_target": False,
        "price": 50,
    },
    "strength_potion": {
        "name": "力量藥水",
        "desc": "本場戰鬥獲得 3 點力量。",
        "color": (225, 95, 72),
        "combat_only": True,
        "needs_target": False,
        "price": 55,
    },
    "dexterity_potion": {
        "name": "敏捷藥水",
        "desc": "本場戰鬥獲得 3 點敏捷。",
        "color": CYAN,
        "combat_only": True,
        "needs_target": False,
        "price": 55,
    },
    "poison_potion": {
        "name": "劇毒藥水",
        "desc": "對鎖定敵人施加 6 層中毒。",
        "color": POISON_COLOR,
        "combat_only": True,
        "needs_target": True,
        "price": 45,
    },
    "bomb_potion": {
        "name": "爆裂藥水",
        "desc": "對所有敵人造成 12 點傷害。",
        "color": PURPLE,
        "combat_only": True,
        "needs_target": False,
        "price": 50,
    },
    "weak_potion": {
        "name": "虛弱藥水",
        "desc": "使所有敵人虛弱 3 回合。",
        "color": (145, 168, 122),
        "combat_only": True,
        "needs_target": False,
        "price": 40,
    },
}


def random_potion_id():
    return random.choice(list(POTION_CATALOG.keys()))
