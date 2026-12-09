from dataclasses import dataclass, field
import random
from .settings import CARD_TYPE_COLORS, RARITY_COLORS


@dataclass
class Card:
    card_id: str
    name: str
    cost: int
    card_type: str  # "攻擊", "技能", "能力"
    rarity: str = "普通"
    icon: str = "sword"
    damage: int = 0
    block: int = 0
    draw: int = 0
    energy_gain: int = 0
    hits: int = 1
    aoe: bool = False
    exhaust: bool = False
    self_damage: int = 0
    heal_amount: int = 0
    heal_on_kill: int = 0
    block_as_damage: bool = False
    double_poison: bool = False
    # 施加於敵人或自己的狀態：{status_key: amount}
    enemy_statuses: dict = field(default_factory=dict)
    player_buffs: dict = field(default_factory=dict)
    upgraded: bool = False
    upgrade_spec: dict = field(default_factory=dict)

    @property
    def color(self):
        return CARD_TYPE_COLORS.get(self.card_type, (90, 95, 110))

    def needs_target(self):
        if self.aoe:
            return False
        return self.damage > 0 or self.block_as_damage or bool(self.enemy_statuses) or self.double_poison

    def calc_damage(self, player=None, target=None):
        base = (player.block if (self.block_as_damage and player is not None) else self.damage)
        if player is not None:
            base += player.strength
        dmg = max(0, base)
        if player is not None and player.statuses.get("weak", 0) > 0:
            dmg = int(dmg * 0.75)
        if target is not None and target.statuses.get("vulnerable", 0) > 0:
            dmg = int(dmg * 1.5)
        return max(0, dmg)

    def calc_block(self, player=None):
        if self.block <= 0:
            return 0
        dex = player.dexterity if player is not None else 0
        return max(0, self.block + dex)

    def get_description(self, player=None, target=None):
        parts = []
        if self.self_damage > 0:
            parts.append(f"失去 {self.self_damage} 點生命")

        if self.block_as_damage:
            if player is not None:
                dmg = self.calc_damage(player, target)
                parts.append(f"造成等於目前格擋的傷害（{dmg}）")
            else:
                parts.append("造成等於目前格擋的傷害")
        elif self.damage > 0:
            dmg = self.calc_damage(player, target) if player is not None else self.damage
            scope = "所有敵人" if self.aoe else "敵人"
            if self.hits > 1:
                parts.append(f"對{scope}造成 {dmg} 點傷害 {self.hits} 次")
            else:
                parts.append(f"對{scope}造成 {dmg} 點傷害")

        if self.block > 0:
            blk = self.calc_block(player) if player is not None else self.block
            parts.append(f"獲得 {blk} 點格擋")

        if self.double_poison:
            parts.append("使目標中毒層數翻倍")

        if self.enemy_statuses:
            scope = "所有敵人" if self.aoe else "敵人"
            st_names = {"poison": "中毒", "weak": "虛弱", "vulnerable": "易傷"}
            for k, v in self.enemy_statuses.items():
                unit = "層" if k == "poison" else "回合"
                parts.append(f"使{scope}{st_names.get(k, k)} {v} {unit}")

        if self.player_buffs:
            buff_names = {
                "strength": "力量",
                "dexterity": "敏捷",
                "metallicize": "金屬化（回合結束格擋）",
                "thorns": "荊棘",
            }
            for k, v in self.player_buffs.items():
                parts.append(f"獲得 {v} 點{buff_names.get(k, k)}")

        if self.energy_gain > 0:
            parts.append(f"獲得 {self.energy_gain} 點能量")
        if self.draw > 0:
            parts.append(f"抽取 {self.draw} 張牌")
        if self.heal_amount > 0:
            parts.append(f"恢復 {self.heal_amount} 點生命")
        if self.heal_on_kill > 0:
            parts.append(f"若擊殺目標恢復 {self.heal_on_kill} 點生命")
        if self.exhaust:
            parts.append("消耗")
        return "，".join(parts) + "。"

    def clone(self):
        return Card(
            card_id=self.card_id,
            name=self.name,
            cost=self.cost,
            card_type=self.card_type,
            rarity=self.rarity,
            icon=self.icon,
            damage=self.damage,
            block=self.block,
            draw=self.draw,
            energy_gain=self.energy_gain,
            hits=self.hits,
            aoe=self.aoe,
            exhaust=self.exhaust,
            self_damage=self.self_damage,
            heal_amount=self.heal_amount,
            heal_on_kill=self.heal_on_kill,
            block_as_damage=self.block_as_damage,
            double_poison=self.double_poison,
            enemy_statuses=dict(self.enemy_statuses),
            player_buffs=dict(self.player_buffs),
            upgraded=self.upgraded,
            upgrade_spec=dict(self.upgrade_spec),
        )

    def upgrade(self):
        if self.upgraded:
            return False
        self.upgraded = True
        self.name = self.name + "+"
        spec = self.upgrade_spec
        if "cost" in spec:
            self.cost = max(0, spec["cost"])
        if "damage" in spec:
            self.damage += spec["damage"]
        if "block" in spec:
            self.block += spec["block"]
        if "draw" in spec:
            self.draw += spec["draw"]
        if "energy_gain" in spec:
            self.energy_gain += spec["energy_gain"]
        if "hits" in spec:
            self.hits += spec["hits"]
        if "heal_amount" in spec:
            self.heal_amount += spec["heal_amount"]
        if "heal_on_kill" in spec:
            self.heal_on_kill += spec["heal_on_kill"]
        if "enemy_statuses" in spec:
            for k, delta in spec["enemy_statuses"].items():
                self.enemy_statuses[k] = self.enemy_statuses.get(k, 0) + delta
        if "player_buffs" in spec:
            for k, delta in spec["player_buffs"].items():
                self.player_buffs[k] = self.player_buffs.get(k, 0) + delta
        if "exhaust" in spec:
            self.exhaust = spec["exhaust"]
        return True

    def preview_upgraded(self):
        copy = self.clone()
        copy.upgrade()
        return copy

    def to_dict(self):
        return {"card_id": self.card_id, "upgraded": self.upgraded}

    @staticmethod
    def from_dict(data):
        card = create_card(data["card_id"])
        if data.get("upgraded"):
            card.upgrade()
        return card


def _build_card_templates():
    templates = [
        # === 基礎牌 ===
        Card("strike", "打擊", 1, "攻擊", "基礎", "sword", damage=6, upgrade_spec={"damage": 3}),
        Card("defend", "防禦", 1, "技能", "基礎", "shield", block=5, upgrade_spec={"block": 3}),
        Card("bash", "痛擊", 2, "攻擊", "基礎", "heavy", damage=8, enemy_statuses={"vulnerable": 2},
             upgrade_spec={"damage": 2, "enemy_statuses": {"vulnerable": 1}}),
        Card("focus", "專注", 1, "技能", "基礎", "draw", draw=2, upgrade_spec={"draw": 1}),

        # === 普通牌 ===
        Card("precise_strike", "精準打擊", 1, "攻擊", "普通", "sword", damage=9, upgrade_spec={"damage": 3}),
        Card("cleave", "順劈斬", 1, "攻擊", "普通", "cleave", damage=8, aoe=True, upgrade_spec={"damage": 3}),
        Card("twin_strike", "雙連斬", 1, "攻擊", "普通", "twin", damage=5, hits=2, upgrade_spec={"damage": 2}),
        Card("weaken_slash", "破勢斬", 1, "攻擊", "普通", "sword", damage=7, enemy_statuses={"weak": 2},
             upgrade_spec={"damage": 2, "enemy_statuses": {"weak": 1}}),
        Card("expose_strike", "破綻洞察", 1, "攻擊", "普通", "debuff", damage=6, enemy_statuses={"vulnerable": 2},
             upgrade_spec={"damage": 3, "enemy_statuses": {"vulnerable": 1}}),
        Card("iron_wave", "攻守兼備", 1, "攻擊", "普通", "shield_bash", damage=5, block=5,
             upgrade_spec={"damage": 2, "block": 2}),
        Card("solid_guard", "堅固防禦", 1, "技能", "普通", "shield", block=8, upgrade_spec={"block": 3}),
        Card("shrug_off", "從容格擋", 1, "技能", "普通", "shield", block=7, draw=1, upgrade_spec={"block": 3}),
        Card("suppress", "震懾壓制", 1, "技能", "普通", "debuff", aoe=True, enemy_statuses={"weak": 2},
             upgrade_spec={"enemy_statuses": {"weak": 1}}),
        Card("poison_dart", "腐蝕飛針", 1, "技能", "普通", "poison", enemy_statuses={"poison": 4},
             upgrade_spec={"enemy_statuses": {"poison": 2}}),
        Card("body_slam", "全身撞擊", 1, "攻擊", "普通", "shield_bash", block_as_damage=True,
             upgrade_spec={"cost": 0}),

        # === 罕見牌 ===
        Card("heavy_blow", "毀滅重擊", 2, "攻擊", "罕見", "heavy", damage=15, upgrade_spec={"damage": 5}),
        Card("whirlwind", "旋風連斬", 2, "攻擊", "罕見", "cleave", damage=7, hits=2, aoe=True,
             upgrade_spec={"damage": 3}),
        Card("blade_dance", "疾風三連", 1, "攻擊", "罕見", "twin", damage=4, hits=3, upgrade_spec={"damage": 1}),
        Card("fortress", "鋼鐵壁壘", 2, "技能", "罕見", "shield", block=15, upgrade_spec={"block": 5}),
        Card("inspiration", "靈光乍現", 1, "技能", "罕見", "draw", draw=3, upgrade_spec={"draw": 1}),
        Card("battle_trance", "戰術調度", 0, "技能", "罕見", "draw", draw=2, exhaust=True,
             upgrade_spec={"draw": 1}),
        Card("venom_mist", "劇毒迷霧", 1, "技能", "罕見", "poison_cloud", aoe=True, enemy_statuses={"poison": 4},
             upgrade_spec={"enemy_statuses": {"poison": 2}}),
        Card("agile_step", "靈巧步伐", 1, "能力", "罕見", "power", player_buffs={"dexterity": 2},
             upgrade_spec={"player_buffs": {"dexterity": 1}}),
        Card("metallic_will", "鋼鐵意志", 1, "能力", "罕見", "shield", player_buffs={"metallicize": 4},
             upgrade_spec={"player_buffs": {"metallicize": 2}}),
        Card("thorn_armor", "荊棘護甲", 1, "能力", "罕見", "thorns", player_buffs={"thorns": 3}, block=4,
             upgrade_spec={"player_buffs": {"thorns": 2}, "block": 2}),
        Card("blood_pact", "血之契約", 0, "技能", "罕見", "blood", self_damage=3, energy_gain=2, draw=2,
             upgrade_spec={"draw": 1}),

        # === 稀有牌 ===
        Card("battle_spirit", "無盡戰意", 1, "能力", "稀有", "power", player_buffs={"strength": 3},
             upgrade_spec={"player_buffs": {"strength": 1}}),
        Card("adrenaline", "腎上腺素", 0, "技能", "稀有", "energy", energy_gain=2, draw=2, exhaust=True,
             upgrade_spec={"energy_gain": 1}),
        Card("catalyst", "劇毒催化", 1, "技能", "稀有", "poison", double_poison=True, exhaust=True,
             upgrade_spec={"cost": 0}),
        Card("soul_reap", "噬魂斬", 2, "攻擊", "稀有", "blood", damage=14, heal_on_kill=8, exhaust=True,
             upgrade_spec={"damage": 4, "heal_on_kill": 4}),
        Card("cataclysm", "星殞天擊", 2, "攻擊", "稀有", "heavy", damage=16, aoe=True,
             enemy_statuses={"vulnerable": 2}, upgrade_spec={"damage": 5}),
    ]
    return {c.card_id: c for c in templates}


CARD_TEMPLATES = _build_card_templates()


def create_card(card_id, upgraded=False):
    tpl = CARD_TEMPLATES.get(card_id)
    if tpl is None:
        tpl = CARD_TEMPLATES["strike"]
    card = tpl.clone()
    if upgraded:
        card.upgrade()
    return card


def starter_deck():
    deck = []
    for _ in range(4):
        deck.append(create_card("strike"))
    for _ in range(4):
        deck.append(create_card("defend"))
    deck.append(create_card("bash"))
    deck.append(create_card("focus"))
    return deck


def sample_reward_cards(count=3, guarantee_rare=False, act=1):
    """根據稀有度權重抽取不重複的卡牌獎勵。"""
    commons = [c for c in CARD_TEMPLATES.values() if c.rarity == "普通"]
    uncommons = [c for c in CARD_TEMPLATES.values() if c.rarity == "罕見"]
    rares = [c for c in CARD_TEMPLATES.values() if c.rarity == "稀有"]

    picked_ids = set()
    result = []
    for i in range(count):
        if guarantee_rare and i == 0:
            pool = rares
        else:
            roll = random.random()
            rare_rate = 0.14 if act == 1 else 0.24
            uncommon_rate = 0.38 if act == 1 else 0.44
            if roll < rare_rate:
                pool = rares
            elif roll < rare_rate + uncommon_rate:
                pool = uncommons
            else:
                pool = commons
        candidates = [c for c in pool if c.card_id not in picked_ids]
        if not candidates:
            candidates = [c for c in CARD_TEMPLATES.values() if c.rarity != "基礎" and c.card_id not in picked_ids]
        chosen = random.choice(candidates)
        picked_ids.add(chosen.card_id)
        card = chosen.clone()
        # 第二幕有小機率直接出現已升級卡牌
        if act >= 2 and random.random() < 0.25:
            card.upgrade()
        result.append(card)
    return result
