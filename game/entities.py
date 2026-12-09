import random


class Player:
    def __init__(self):
        self.max_hp = 80
        self.hp = 80
        self.block = 0
        self.max_energy = 3
        self.energy = 3
        # 永久屬性（跨戰鬥保留，例如事件祭壇獲得的力量）
        self.base_strength = 0
        self.base_dexterity = 0
        # 戰鬥中即時屬性
        self.strength = 0
        self.dexterity = 0
        self.statuses = {}
        self.cards_played_this_turn = 0
        self.damage_taken_this_combat = 0
        self.gold = 95
        self.relics = ["燃燒之血"]
        self.max_potions = 3
        self.potions = ["heal_potion"]

    def heal(self, amount):
        amount = max(0, int(amount))
        healed = min(amount, self.max_hp - self.hp)
        self.hp += healed
        return healed

    def take_damage(self, amount, pierce_block=False):
        amount = max(0, int(amount))
        if pierce_block:
            remaining = amount
        else:
            blocked = min(self.block, amount)
            self.block -= blocked
            remaining = amount - blocked
        self.hp = max(0, self.hp - remaining)
        self.damage_taken_this_combat += remaining
        return remaining

    def add_potion(self, potion_id):
        if len(self.potions) < self.max_potions:
            self.potions.append(potion_id)
            return True
        return False

    def to_dict(self):
        return {
            "max_hp": self.max_hp,
            "hp": self.hp,
            "max_energy": self.max_energy,
            "base_strength": self.base_strength,
            "base_dexterity": self.base_dexterity,
            "gold": self.gold,
            "relics": list(self.relics),
            "potions": list(self.potions),
        }

    @staticmethod
    def from_dict(data):
        p = Player()
        p.max_hp = data.get("max_hp", 80)
        p.hp = min(p.max_hp, data.get("hp", p.max_hp))
        p.max_energy = data.get("max_energy", 3)
        p.base_strength = data.get("base_strength", 0)
        p.base_dexterity = data.get("base_dexterity", 0)
        p.gold = data.get("gold", 95)
        p.relics = list(data.get("relics", ["燃燒之血"]))
        p.potions = list(data.get("potions", []))[: p.max_potions]
        return p


class Enemy:
    name = "敵人"
    color = (120, 130, 150)
    max_hp = 35
    sprite_kind = "slime"
    is_elite = False
    is_boss = False

    def __init__(self, hp_scale=1.0):
        self.max_hp = max(10, int(self.max_hp * hp_scale))
        self.hp = self.max_hp
        self.block = 0
        self.alive = True
        self.attack_bonus = 0
        self.turn_count = 0
        self.statuses = {}
        self.intent = {"type": "attack", "value": 6, "hits": 1, "label": "攻擊"}
        # 視覺動效狀態
        self.hurt_flash = 0.0
        self.lunge_x = 0.0
        self.choose_intent()

    def calc_attack_damage(self, base_val, player=None):
        dmg = max(0, base_val + self.attack_bonus)
        if self.statuses.get("weak", 0) > 0:
            dmg = int(dmg * 0.75)
        if player is not None and player.statuses.get("vulnerable", 0) > 0:
            dmg = int(dmg * 1.5)
        return max(0, dmg)

    def take_damage(self, amount, pierce_block=False):
        amount = max(0, int(amount))
        if pierce_block:
            actual = amount
        else:
            blocked = min(self.block, amount)
            self.block -= blocked
            actual = amount - blocked
        self.hp = max(0, self.hp - actual)
        self.alive = self.hp > 0
        if actual > 0:
            self.hurt_flash = 0.22
        return actual

    def choose_intent(self):
        self.intent = {"type": "attack", "value": 6, "hits": 1, "label": "攻擊"}

    def act(self, player):
        """執行當前意圖，回傳結果字典供戰鬥引擎觸發特效與文字。"""
        act_type = self.intent.get("type", "attack")
        val = self.intent.get("value", 0)
        hits = self.intent.get("hits", 1)
        debuff = self.intent.get("debuff")
        total_actual = 0
        reflected = 0
        healed = 0
        msg = ""

        if act_type in ("attack", "attack_debuff", "attack_drain"):
            self.lunge_x = -26.0
            per_hit = self.calc_attack_damage(val, player)
            for _ in range(hits):
                if player.hp <= 0:
                    break
                actual = player.take_damage(per_hit)
                total_actual += actual
                # 玩家荊棘反傷
                thorns = player.statuses.get("thorns", 0)
                if thorns > 0 and self.alive:
                    self.take_damage(thorns)
                    reflected += thorns
            if act_type == "attack_drain" and total_actual > 0 and self.alive:
                healed = min(total_actual, self.max_hp - self.hp)
                self.hp += healed
            if act_type == "attack_debuff" and debuff:
                for k, v in debuff.items():
                    player.statuses[k] = player.statuses.get(k, 0) + v
            hit_str = f" {hits} 次" if hits > 1 else ""
            msg = f"{self.name}攻擊{hit_str}，造成 {total_actual} 點傷害。"
            if healed > 0:
                msg += f" 並吸取了 {healed} 點生命。"
            if reflected > 0:
                msg += f"（荊棘反彈 {reflected}）"
        elif act_type == "defend":
            self.block += val
            msg = f"{self.name}展開防禦，獲得 {val} 點格擋。"
        elif act_type == "buff":
            self.attack_bonus += val
            if self.intent.get("thorns"):
                self.statuses["thorns"] = self.statuses.get("thorns", 0) + self.intent["thorns"]
            msg = f"{self.name}強化自身，攻擊力 +{val}！"
        elif act_type == "defend_buff":
            self.block += val
            bonus = self.intent.get("buff", 2)
            self.attack_bonus += bonus
            msg = f"{self.name}獲得 {val} 格擋並提升 {bonus} 攻擊力！"
        elif act_type == "debuff":
            if debuff:
                for k, v in debuff.items():
                    player.statuses[k] = player.statuses.get(k, 0) + v
            msg = f"{self.name}施放詛咒，你陷入負面狀態！"

        return {
            "type": act_type,
            "damage_dealt": total_actual,
            "reflected": reflected,
            "healed": healed,
            "message": msg,
        }


# ================== 第一幕：小怪 ==================

class ShadowSlime(Enemy):
    name = "黯影史萊姆"
    color = (96, 152, 178)
    max_hp = 42
    sprite_kind = "slime"

    def choose_intent(self):
        self.turn_count += 1
        if self.turn_count % 3 == 0:
            self.intent = {"type": "attack_debuff", "value": 6, "hits": 1, "debuff": {"weak": 1}}
        else:
            self.intent = {"type": "attack", "value": random.choice([7, 9]), "hits": 1}


class MiniSlime(Enemy):
    name = "分裂史萊姆"
    color = (82, 175, 146)
    max_hp = 24
    sprite_kind = "slime"

    def choose_intent(self):
        self.turn_count += 1
        if self.turn_count % 2 == 0:
            self.intent = {"type": "defend", "value": 6}
        else:
            self.intent = {"type": "attack", "value": 5, "hits": 1}


class WildGoblin(Enemy):
    name = "荒野哥布林"
    color = (112, 158, 92)
    max_hp = 46
    sprite_kind = "goblin"

    def choose_intent(self):
        self.turn_count += 1
        if self.turn_count % 3 == 0:
            self.intent = {"type": "buff", "value": 2}
        elif self.turn_count % 3 == 2:
            self.intent = {"type": "attack", "value": 4, "hits": 2}
        else:
            self.intent = {"type": "attack", "value": 8, "hits": 1}


class SkeletonMage(Enemy):
    name = "骷髏法師"
    color = (148, 122, 178)
    max_hp = 38
    sprite_kind = "mage"

    def choose_intent(self):
        self.turn_count += 1
        if self.turn_count % 3 == 2:
            self.intent = {"type": "defend", "value": 9}
        elif self.turn_count % 3 == 0:
            self.intent = {"type": "attack_debuff", "value": 7, "hits": 1, "debuff": {"vulnerable": 1}}
        else:
            self.intent = {"type": "attack", "value": 9, "hits": 1}


class BloodBat(Enemy):
    name = "噬血蝠魔"
    color = (158, 72, 92)
    max_hp = 32
    sprite_kind = "bat"

    def choose_intent(self):
        self.turn_count += 1
        if self.turn_count % 2 == 1:
            self.intent = {"type": "attack_drain", "value": 6, "hits": 1}
        else:
            self.intent = {"type": "attack", "value": 4, "hits": 2}


# ================== 第一幕：專屬精英 ==================

class SpikeGuardian(Enemy):
    name = "尖刺守護者"
    color = (142, 128, 108)
    max_hp = 92
    sprite_kind = "golem"
    is_elite = True

    def __init__(self, hp_scale=1.0):
        super().__init__(hp_scale)
        self.statuses["thorns"] = 2

    def choose_intent(self):
        self.turn_count += 1
        phase = (self.turn_count - 1) % 3
        if phase == 0:
            self.intent = {"type": "defend_buff", "value": 12, "buff": 2}
        elif phase == 1:
            self.intent = {"type": "attack", "value": 13, "hits": 1}
        else:
            self.intent = {"type": "attack", "value": 6, "hits": 2}


class ShadowAssassin(Enemy):
    name = "暗影刺客"
    color = (86, 78, 126)
    max_hp = 48
    sprite_kind = "goblin"
    is_elite = True

    def choose_intent(self):
        self.turn_count += 1
        if self.turn_count % 2 == 1:
            self.intent = {"type": "attack_debuff", "value": 7, "hits": 1, "debuff": {"weak": 1}}
        else:
            self.intent = {"type": "attack", "value": 5, "hits": 2}


class BerserkKnight(Enemy):
    name = "狂暴重鎧衛"
    color = (168, 84, 72)
    max_hp = 96
    sprite_kind = "knight"
    is_elite = True

    def choose_intent(self):
        self.turn_count += 1
        phase = (self.turn_count - 1) % 3
        if phase == 0:
            self.intent = {"type": "buff", "value": 3}
        elif phase == 1:
            self.intent = {"type": "attack_debuff", "value": 11, "hits": 1, "debuff": {"vulnerable": 2}}
        else:
            self.intent = {"type": "attack", "value": 15, "hits": 1}


# ================== 第一幕：Boss ==================

class AbyssGatekeeper(Enemy):
    name = "深淵守門者"
    color = (162, 64, 78)
    max_hp = 155
    sprite_kind = "boss_gatekeeper"
    is_boss = True

    def choose_intent(self):
        self.turn_count += 1
        phase = (self.turn_count - 1) % 4
        if phase == 0:
            self.intent = {"type": "attack", "value": 13, "hits": 1}
        elif phase == 1:
            self.intent = {"type": "defend_buff", "value": 14, "buff": 2}
        elif phase == 2:
            self.intent = {"type": "attack_debuff", "value": 9, "hits": 2, "debuff": {"vulnerable": 1}}
        else:
            self.intent = {"type": "buff", "value": 3}


# ================== 第二幕：小怪 ==================

class VoidKnight(Enemy):
    name = "虛空騎士"
    color = (118, 92, 168)
    max_hp = 68
    sprite_kind = "knight"

    def choose_intent(self):
        self.turn_count += 1
        if self.turn_count % 3 == 0:
            self.intent = {"type": "defend_buff", "value": 12, "buff": 2}
        elif self.turn_count % 3 == 1:
            self.intent = {"type": "attack", "value": 13, "hits": 1}
        else:
            self.intent = {"type": "attack", "value": 7, "hits": 2}


class PlagueMage(Enemy):
    name = "瘟疫術士"
    color = (96, 156, 108)
    max_hp = 54
    sprite_kind = "mage"

    def choose_intent(self):
        self.turn_count += 1
        if self.turn_count % 2 == 1:
            self.intent = {"type": "attack_debuff", "value": 9, "hits": 1, "debuff": {"poison": 3}}
        else:
            self.intent = {"type": "defend", "value": 12}


class StoneGargoyle(Enemy):
    name = "石像鬼衛士"
    color = (128, 134, 148)
    max_hp = 52
    sprite_kind = "golem"

    def choose_intent(self):
        self.turn_count += 1
        if self.turn_count % 2 == 1:
            self.intent = {"type": "defend", "value": 10}
        else:
            self.intent = {"type": "attack", "value": 11, "hits": 1}


class CrimsonBat(Enemy):
    name = "緋紅妖蝠"
    color = (186, 68, 96)
    max_hp = 46
    sprite_kind = "bat"

    def choose_intent(self):
        self.turn_count += 1
        if self.turn_count % 2 == 1:
            self.intent = {"type": "attack_drain", "value": 9, "hits": 1}
        else:
            self.intent = {"type": "attack", "value": 6, "hits": 2}


# ================== 第二幕：專屬精英 ==================

class AbyssExecutor(Enemy):
    name = "深淵執行官"
    color = (165, 58, 98)
    max_hp = 138
    sprite_kind = "knight"
    is_elite = True

    def choose_intent(self):
        self.turn_count += 1
        phase = (self.turn_count - 1) % 3
        if phase == 0:
            self.intent = {"type": "attack_debuff", "value": 12, "hits": 1, "debuff": {"vulnerable": 2}}
        elif phase == 1:
            self.intent = {"type": "attack", "value": 8, "hits": 3}
        else:
            self.intent = {"type": "defend_buff", "value": 16, "buff": 3}


class PlagueLord(Enemy):
    name = "腐化領主"
    color = (82, 168, 108)
    max_hp = 128
    sprite_kind = "mage"
    is_elite = True

    def choose_intent(self):
        self.turn_count += 1
        phase = (self.turn_count - 1) % 3
        if phase == 0:
            self.intent = {"type": "debuff", "value": 0, "debuff": {"poison": 4, "weak": 2}}
        elif phase == 1:
            self.intent = {"type": "attack", "value": 15, "hits": 1}
        else:
            self.intent = {"type": "defend_buff", "value": 14, "buff": 2}


# ================== 第二幕：最終 Boss ==================

class VoidDragonEmperor(Enemy):
    name = "虛空龍皇"
    color = (138, 68, 198)
    max_hp = 235
    sprite_kind = "boss_dragon"
    is_boss = True

    def choose_intent(self):
        self.turn_count += 1
        phase = (self.turn_count - 1) % 4
        if phase == 0:
            self.intent = {"type": "attack", "value": 9, "hits": 2}
        elif phase == 1:
            self.intent = {"type": "debuff", "value": 0, "debuff": {"weak": 2, "vulnerable": 2}}
        elif phase == 2:
            self.intent = {"type": "defend_buff", "value": 20, "buff": 3}
        else:
            self.intent = {"type": "attack", "value": 24, "hits": 1}


def create_encounter(node_type, act=1, floor=0):
    """根據幕數、樓層與節點類型生成敵人編隊（1~3 隻）。"""
    scale = 1.0 + floor * 0.03
    if node_type == "Boss":
        if act == 1:
            return [AbyssGatekeeper()]
        return [VoidDragonEmperor()]

    if node_type == "精英":
        if act == 1:
            choice = random.choice(["spike", "twin_shadow", "berserk"])
            if choice == "spike":
                return [SpikeGuardian(scale)]
            if choice == "twin_shadow":
                return [ShadowAssassin(scale), ShadowAssassin(scale)]
            return [BerserkKnight(scale)]
        else:
            choice = random.choice(["executor", "plague"])
            if choice == "executor":
                return [AbyssExecutor(scale)]
            return [PlagueLord(scale)]

    # 普通戰鬥
    if act == 1:
        if floor == 0:
            # 第一層稍微友善，單隻起步
            return [random.choice([ShadowSlime, WildGoblin, SkeletonMage])(0.92)]
        encounters = [
            lambda: [ShadowSlime(scale)],
            lambda: [WildGoblin(scale)],
            lambda: [SkeletonMage(scale)],
            lambda: [MiniSlime(scale), MiniSlime(scale)],
            lambda: [WildGoblin(0.85 * scale), BloodBat(0.85 * scale)],
            lambda: [BloodBat(scale), BloodBat(scale)],
            lambda: [SkeletonMage(0.85 * scale), MiniSlime(scale)],
        ]
        return random.choice(encounters)()
    else:
        encounters = [
            lambda: [VoidKnight(scale)],
            lambda: [PlagueMage(scale), CrimsonBat(0.9 * scale)],
            lambda: [StoneGargoyle(scale), StoneGargoyle(scale)],
            lambda: [CrimsonBat(scale), CrimsonBat(scale)],
            lambda: [VoidKnight(0.85 * scale), PlagueMage(0.85 * scale)],
        ]
        return random.choice(encounters)()
