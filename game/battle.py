import math
import random
import pygame
from .audio import SFX
from .entities import create_encounter
from .items import POTION_CATALOG
from .settings import *
from .ui import (
    draw_button,
    draw_card_widget,
    draw_enemy_sprite,
    draw_hero_sprite,
    draw_hp_bar,
    draw_intent_badge,
    draw_panel,
    draw_text,
    draw_tooltip,
)

STATUS_INFO = {
    "poison": ("中毒", POISON_COLOR, "回合開始時受到等於層數的穿透傷害，隨後層數減 1。"),
    "weak": ("虛弱", ORANGE, "造成的攻擊傷害降低 25%，每回合減少 1 層。"),
    "vulnerable": ("易傷", RED, "受到的攻擊傷害提高 50%，每回合減少 1 層。"),
    "metallicize": ("金屬化", BLUE, "每回合結束時自動獲得等量格擋。"),
    "thorns": ("荊棘", PURPLE, "每次受到敵人攻擊時，反彈等量傷害。"),
}


class FloatingText:
    def __init__(self, x, y, text, color, size=24):
        self.x = float(x)
        self.y = float(y)
        self.vy = -52.0
        self.text = str(text)
        self.color = color
        self.size = size
        self.life = 1.05
        self.max_life = 1.05

    def update(self, dt):
        self.y += self.vy * dt
        self.vy *= 0.94
        self.life -= dt

    def draw(self, screen):
        if self.life <= 0:
            return
        draw_text(screen, self.text, int(self.x), int(self.y), self.size, self.color, center=True, bold=True)


class Particle:
    def __init__(self, x, y, vx, vy, color, radius=5, life=0.55):
        self.x = float(x)
        self.y = float(y)
        self.vx = float(vx)
        self.vy = float(vy)
        self.color = color
        self.radius = radius
        self.life = life
        self.max_life = life

    def update(self, dt):
        self.x += self.vx * dt
        self.y += self.vy * dt
        self.vx *= 0.94
        self.vy *= 0.94
        self.life -= dt

    def draw(self, screen):
        if self.life <= 0:
            return
        r = max(1, int(self.radius * (self.life / self.max_life)))
        pygame.draw.circle(screen, self.color, (int(self.x), int(self.y)), r)


class Battle:
    MAX_HAND = 10

    def __init__(self, run):
        self.run = run
        self.player = run.player
        node_type = run.current_node.node_type
        self.enemies = create_encounter(node_type, act=run.act, floor=run.current_node.floor)
        self.selected_enemy_idx = 0

        self.draw_pile = [c.clone() for c in run.deck]
        random.shuffle(self.draw_pile)
        self.discard_pile = []
        self.exhaust_pile = []
        self.hand = []

        # 初始化戰鬥屬性（保留永久力量／敏捷）
        self.player.block = 0
        self.player.energy = self.player.max_energy
        self.player.strength = self.player.base_strength
        self.player.dexterity = self.player.base_dexterity
        self.player.statuses = {}
        self.player.cards_played_this_turn = 0
        self.player.damage_taken_this_combat = 0

        self.turn = 1
        self.phase = "player_turn"  # "player_turn", "enemy_turn", "won", "lost"
        self.result_timer = 0.0
        self.enemy_queue = []
        self.enemy_timer = 0.0

        # 動畫與特效
        self.elapsed = 0.0
        self.shake_timer = 0.0
        self.shake_intensity = 0
        self.hero_lunge = 0.0
        self.hero_hurt = 0.0
        self.floats = []
        self.particles = []

        # 互動區域
        self.card_rects = []
        self.enemy_rects = []
        self.hovered_card_idx = -1
        self.end_rect = pygame.Rect(WIDTH - 178, HEIGHT - 60, 154, 46)
        self.draw_pile_rect = pygame.Rect(24, HEIGHT - 56, 118, 42)
        self.discard_pile_rect = pygame.Rect(152, HEIGHT - 56, 118, 42)
        self.exhaust_pile_rect = pygame.Rect(280, HEIGHT - 56, 108, 42)
        self.pile_view = None  # None | "draw" | "discard" | "exhaust"

        # 計算場上角色座標
        self.hero_pos = (245, 290)
        self.enemy_positions = self._compute_enemy_positions()

        # 觸發開局遺物
        relic_msgs = []
        if "戰士徽記" in self.player.relics:
            self.player.strength += 1
            relic_msgs.append("戰士徽記(力量+1)")
        if "賢者之石" in self.player.relics:
            self.player.strength += 2
            self.player.dexterity += 2
            relic_msgs.append("賢者之石(力量+2/敏捷+2)")
        if "守護徽章" in self.player.relics:
            self.player.block += 6
            relic_msgs.append("守護徽章(格擋+6)")
        if "荊棘王冠" in self.player.relics:
            self.player.statuses["thorns"] = self.player.statuses.get("thorns", 0) + 3
            relic_msgs.append("荊棘王冠(荊棘+3)")
        if "蛇鱗毒牙" in self.player.relics:
            for e in self.enemies:
                e.statuses["poison"] = e.statuses.get("poison", 0) + 3
            relic_msgs.append("蛇鱗毒牙(全體中毒3)")

        initial_draw = 7 if "旅人行囊" in self.player.relics else 5
        if "旅人行囊" in self.player.relics:
            relic_msgs.append("旅人行囊(多抽2張)")
        self.draw_cards(initial_draw)

        enemy_names = "、".join(e.name for e in self.enemies)
        if relic_msgs:
            self.message = f"遭遇 {enemy_names}！觸發遺物：{'、'.join(relic_msgs)}"
        else:
            self.message = f"遭遇 {enemy_names}！點擊敵人切換目標，點擊卡牌或按 1~9 出牌。"

    def _compute_enemy_positions(self):
        n = len(self.enemies)
        if n == 1:
            return [(865, 275)]
        if n == 2:
            return [(745, 285), (985, 272)]
        return [(665, 290), (855, 268), (1045, 290)]

    def alive_enemies(self):
        return [e for e in self.enemies if e.alive]

    def get_target(self):
        if 0 <= self.selected_enemy_idx < len(self.enemies) and self.enemies[self.selected_enemy_idx].alive:
            return self.enemies[self.selected_enemy_idx]
        for i, e in enumerate(self.enemies):
            if e.alive:
                self.selected_enemy_idx = i
                return e
        return None

    def enemy_pos(self, enemy):
        idx = self.enemies.index(enemy)
        return self.enemy_positions[idx]

    def spawn_particles(self, x, y, color, count=14, speed=170):
        for _ in range(count):
            ang = random.uniform(0, math.tau)
            spd = random.uniform(speed * 0.35, speed)
            self.particles.append(
                Particle(x, y, math.cos(ang) * spd, math.sin(ang) * spd, color, random.randint(3, 6), random.uniform(0.32, 0.65))
            )

    def add_float(self, x, y, text, color, size=24):
        self.floats.append(FloatingText(x + random.randint(-14, 14), y, text, color, size))

    def trigger_shake(self, intensity=7, duration=0.18):
        self.shake_intensity = max(self.shake_intensity, intensity)
        self.shake_timer = max(self.shake_timer, duration)

    def draw_cards(self, amount):
        drawn = 0
        for _ in range(amount):
            if len(self.hand) >= self.MAX_HAND:
                break
            if not self.draw_pile and self.discard_pile:
                self.draw_pile = self.discard_pile[:]
                self.discard_pile.clear()
                random.shuffle(self.draw_pile)
            if self.draw_pile:
                self.hand.append(self.draw_pile.pop())
                drawn += 1
        return drawn

    def _on_enemy_killed(self, enemy):
        self.run.enemies_defeated += 1
        ex, ey = self.enemy_pos(enemy)
        self.spawn_particles(ex, ey, GOLD, count=22, speed=220)
        if "吸血獠牙" in self.player.relics:
            healed = self.player.heal(3)
            if healed > 0:
                self.add_float(self.hero_pos[0], self.hero_pos[1] - 50, f"+{healed}", GREEN, 22)
        self.get_target()

    def _check_battle_end(self):
        if self.phase in ("won", "lost"):
            return True
        if not self.alive_enemies():
            self.phase = "won"
            self.result_timer = 0.65
            if "燃燒之血" in self.player.relics:
                healed = self.player.heal(6)
                if healed > 0:
                    self.add_float(self.hero_pos[0], self.hero_pos[1] - 55, f"+{healed} 燃燒之血", GREEN, 20)
            self.message = "戰鬥勝利！"
            SFX.play("victory")
            return True
        if self.player.hp <= 0:
            self.phase = "lost"
            self.result_timer = 0.75
            self.message = "你倒下了……"
            SFX.play("defeat")
            return True
        return False

    def play_card(self, index):
        if self.phase != "player_turn" or not (0 <= index < len(self.hand)):
            return
        card = self.hand[index]
        if card.cost > self.player.energy:
            self.message = "能量不足，無法打出這張卡牌！"
            SFX.play("click")
            return
        target = self.get_target()
        if card.needs_target() and target is None:
            return

        self.player.energy -= card.cost
        self.hand.pop(index)
        self.player.cards_played_this_turn += 1
        SFX.play("card_play")

        hx, hy = self.hero_pos
        logs = []

        # 自殘效果
        if card.self_damage > 0:
            self.player.take_damage(card.self_damage, pierce_block=True)
            self.hero_hurt = 0.18
            self.add_float(hx, hy - 35, f"-{card.self_damage}", RED, 22)
            self.spawn_particles(hx, hy, RED, 10, 120)
            logs.append(f"自損 {card.self_damage} 生命")

        # 攻擊效果
        if card.damage > 0 or card.block_as_damage:
            self.hero_lunge = 28.0
            targets = self.alive_enemies() if card.aoe else [target]
            total_dealt = 0
            for e in targets:
                if not e.alive:
                    continue
                ex, ey = self.enemy_pos(e)
                was_alive = e.alive
                for _ in range(card.hits):
                    if not e.alive:
                        break
                    dmg = card.calc_damage(self.player, e)
                    actual = e.take_damage(dmg)
                    total_dealt += actual
                    self.add_float(ex, ey - 35, f"-{actual}" if actual > 0 else "格擋", RED if actual > 0 else BLUE, 25)
                    self.spawn_particles(ex, ey, ORANGE if actual > 0 else BLUE, 12, 180)
                    # 敵人荊棘反傷
                    ethorns = e.statuses.get("thorns", 0)
                    if ethorns > 0:
                        ref = self.player.take_damage(ethorns)
                        self.hero_hurt = 0.15
                        self.add_float(hx, hy - 25, f"荊棘 -{ref}", PURPLE, 19)
                if was_alive and not e.alive:
                    self._on_enemy_killed(e)
                    if card.heal_on_kill > 0:
                        healed = self.player.heal(card.heal_on_kill)
                        if healed > 0:
                            self.add_float(hx, hy - 55, f"+{healed}", GREEN, 22)
                            SFX.play("heal")
            SFX.play("heavy_hit" if total_dealt >= 12 else "attack")
            self.trigger_shake(8 if total_dealt >= 12 else 5, 0.16)
            logs.append(f"造成 {total_dealt} 點傷害")

        # 格擋效果
        if card.block > 0:
            blk = card.calc_block(self.player)
            self.player.block += blk
            self.add_float(hx, hy - 40, f"+{blk} 格擋", BLUE, 22)
            self.spawn_particles(hx, hy, BLUE, 12, 140)
            SFX.play("block")
            logs.append(f"獲得 {blk} 格擋")

        # 中毒翻倍
        if card.double_poison and target and target.alive:
            cur = target.statuses.get("poison", 0)
            if cur > 0:
                target.statuses["poison"] = cur * 2
                ex, ey = self.enemy_pos(target)
                self.add_float(ex, ey - 45, f"中毒 ×2 ({cur * 2})", POISON_COLOR, 22)
                self.spawn_particles(ex, ey, POISON_COLOR, 18, 170)
                SFX.play("poison")
                logs.append(f"中毒翻倍至 {cur * 2} 層")
            else:
                logs.append("目標未中毒")

        # 對敵人施加狀態
        if card.enemy_statuses:
            targets = self.alive_enemies() if card.aoe else ([target] if target and target.alive else [])
            for e in targets:
                ex, ey = self.enemy_pos(e)
                for k, v in card.enemy_statuses.items():
                    e.statuses[k] = e.statuses.get(k, 0) + v
                    st_name, st_col, _ = STATUS_INFO[k]
                    self.add_float(ex, ey - 55, f"{st_name} +{v}", st_col, 19)
                    self.spawn_particles(ex, ey, st_col, 10, 140)
            SFX.play("poison" if "poison" in card.enemy_statuses else "debuff")
            logs.append("施加狀態效果")

        # 玩家增益
        if card.player_buffs:
            for k, v in card.player_buffs.items():
                if k == "strength":
                    self.player.strength += v
                    self.add_float(hx, hy - 55, f"力量 +{v}", ORANGE, 21)
                elif k == "dexterity":
                    self.player.dexterity += v
                    self.add_float(hx, hy - 55, f"敏捷 +{v}", CYAN, 21)
                else:
                    self.player.statuses[k] = self.player.statuses.get(k, 0) + v
                    st_name, st_col, _ = STATUS_INFO[k]
                    self.add_float(hx, hy - 55, f"{st_name} +{v}", st_col, 21)
            self.spawn_particles(hx, hy, GOLD, 14, 150)
            SFX.play("buff")
            logs.append("獲得強化")

        # 能量與抽牌與治療
        if card.energy_gain > 0:
            self.player.energy += card.energy_gain
            self.add_float(hx, hy - 65, f"+{card.energy_gain} 能量", GOLD, 22)
            SFX.play("buff")
            logs.append(f"獲得 {card.energy_gain} 能量")

        if card.heal_amount > 0:
            healed = self.player.heal(card.heal_amount)
            self.add_float(hx, hy - 50, f"+{healed} 生命", GREEN, 22)
            SFX.play("heal")
            logs.append(f"恢復 {healed} 生命")

        if card.draw > 0:
            drawn = self.draw_cards(card.draw)
            logs.append(f"抽 {drawn} 張牌")

        # 卡牌歸屬
        if card.card_type == "能力":
            pass  # 能力牌於本場持續生效，不回牌堆
        elif card.exhaust:
            self.exhaust_pile.append(card)
        else:
            self.discard_pile.append(card)

        # 遺物：戰術指南針
        if "戰術指南針" in self.player.relics and self.player.cards_played_this_turn % 3 == 0:
            self.player.block += 4
            self.add_float(hx, hy - 68, "+4 指南針", BLUE, 18)
            logs.append("戰術指南針(+4格擋)")

        self.message = f"打出「{card.name}」：" + "，".join(logs) if logs else f"打出「{card.name}」。"
        self._check_battle_end()

    def use_potion(self, slot_idx):
        if self.phase != "player_turn" or not (0 <= slot_idx < len(self.player.potions)):
            return False
        pid = self.player.potions[slot_idx]
        pinfo = POTION_CATALOG.get(pid)
        if not pinfo:
            return False
        target = self.get_target()
        if pinfo["needs_target"] and target is None:
            return False

        self.player.potions.pop(slot_idx)
        SFX.play("potion")
        hx, hy = self.hero_pos

        if pid == "heal_potion":
            healed = self.player.heal(20)
            self.add_float(hx, hy - 45, f"+{healed}", GREEN, 24)
            self.spawn_particles(hx, hy, GREEN, 16, 150)
            self.message = f"飲用治療藥水，恢復 {healed} 點生命。"
        elif pid == "fire_potion":
            ex, ey = self.enemy_pos(target)
            actual = target.take_damage(20)
            self.add_float(ex, ey - 35, f"-{actual}", ORANGE, 26)
            self.spawn_particles(ex, ey, ORANGE, 20, 200)
            self.trigger_shake(8, 0.18)
            self.message = f"投擲火焰藥水，對 {target.name} 造成 {actual} 點傷害！"
            if not target.alive:
                self._on_enemy_killed(target)
        elif pid == "block_potion":
            self.player.block += 15
            self.add_float(hx, hy - 45, "+15 格擋", BLUE, 24)
            self.spawn_particles(hx, hy, BLUE, 16, 150)
            self.message = "飲用鐵甲藥水，獲得 15 點格擋。"
        elif pid == "energy_potion":
            self.player.energy += 2
            self.add_float(hx, hy - 50, "+2 能量", GOLD, 24)
            self.spawn_particles(hx, hy, GOLD, 16, 150)
            self.message = "飲用能量藥水，本回合獲得 2 點能量。"
        elif pid == "strength_potion":
            self.player.strength += 3
            self.add_float(hx, hy - 50, "力量 +3", ORANGE, 22)
            self.spawn_particles(hx, hy, ORANGE, 16, 150)
            self.message = "飲用力量藥水，本場戰鬥力量 +3！"
        elif pid == "dexterity_potion":
            self.player.dexterity += 3
            self.add_float(hx, hy - 50, "敏捷 +3", CYAN, 22)
            self.spawn_particles(hx, hy, CYAN, 16, 150)
            self.message = "飲用敏捷藥水，本場戰鬥敏捷 +3！"
        elif pid == "poison_potion":
            ex, ey = self.enemy_pos(target)
            target.statuses["poison"] = target.statuses.get("poison", 0) + 6
            self.add_float(ex, ey - 45, "中毒 +6", POISON_COLOR, 22)
            self.spawn_particles(ex, ey, POISON_COLOR, 18, 170)
            self.message = f"投擲劇毒藥水，使 {target.name} 中毒 6 層！"
        elif pid == "bomb_potion":
            for e in self.alive_enemies():
                ex, ey = self.enemy_pos(e)
                actual = e.take_damage(12)
                self.add_float(ex, ey - 35, f"-{actual}", PURPLE, 24)
                self.spawn_particles(ex, ey, PURPLE, 16, 190)
                if not e.alive:
                    self._on_enemy_killed(e)
            self.trigger_shake(9, 0.2)
            self.message = "投擲爆裂藥水，對所有敵人造成 12 點傷害！"
        elif pid == "weak_potion":
            for e in self.alive_enemies():
                ex, ey = self.enemy_pos(e)
                e.statuses["weak"] = e.statuses.get("weak", 0) + 3
                self.add_float(ex, ey - 45, "虛弱 +3", ORANGE, 20)
                self.spawn_particles(ex, ey, ORANGE, 12, 140)
            self.message = "投擲虛弱藥水，所有敵人虛弱 3 回合！"

        if "不朽聖杯" in self.player.relics:
            extra = self.player.heal(8)
            if extra > 0:
                self.add_float(hx, hy - 72, f"+{extra} 聖杯", GREEN, 18)

        self._check_battle_end()
        return True

    def end_turn(self):
        if self.phase != "player_turn":
            return
        SFX.play("turn_end")
        hx, hy = self.hero_pos

        # 金屬化：回合結束自動格擋
        metal = self.player.statuses.get("metallicize", 0)
        if metal > 0:
            self.player.block += metal
            self.add_float(hx, hy - 42, f"+{metal} 金屬化", BLUE, 20)
            self.spawn_particles(hx, hy, BLUE, 10, 120)

        # 棄置手牌
        self.discard_pile.extend(self.hand)
        self.hand.clear()

        # 玩家中毒結算與減益衰減（僅一次！）
        p_poison = self.player.statuses.get("poison", 0)
        if p_poison > 0:
            self.player.take_damage(p_poison, pierce_block=True)
            self.hero_hurt = 0.2
            self.add_float(hx, hy - 30, f"中毒 -{p_poison}", POISON_COLOR, 22)
            self.spawn_particles(hx, hy, POISON_COLOR, 10, 120)
            if p_poison - 1 <= 0:
                self.player.statuses.pop("poison", None)
            else:
                self.player.statuses["poison"] = p_poison - 1

        for key in ("weak", "vulnerable"):
            val = self.player.statuses.get(key, 0)
            if val > 0:
                if val - 1 <= 0:
                    self.player.statuses.pop(key, None)
                else:
                    self.player.statuses[key] = val - 1

        if self._check_battle_end():
            return

        self.phase = "enemy_turn"
        self.enemy_queue = [e for e in self.enemies if e.alive]
        self.enemy_timer = 0.25
        self.message = "敵方回合……"

    def _start_player_turn(self):
        self.player.block = 0
        self.player.energy = self.player.max_energy
        self.player.cards_played_this_turn = 0
        self.turn += 1
        extra_msg = ""
        if "迅捷齒輪" in self.player.relics and self.turn % 2 == 0:
            self.player.energy += 1
            extra_msg = " 迅捷齒輪觸發：能量 +1！"
            self.add_float(self.hero_pos[0], self.hero_pos[1] - 60, "+1 能量", GOLD, 20)
        self.draw_cards(5)
        self.phase = "player_turn"
        self.message = f"第 {self.turn} 回合：輪到你的回合！{extra_msg}"

    def _step_enemy_action(self, enemy):
        if not enemy.alive:
            return
        ex, ey = self.enemy_pos(enemy)
        hx, hy = self.hero_pos

        # 敵人回合開始：清除自身上一回合的格擋
        enemy.block = 0

        # 結算敵人中毒（穿透格擋）
        poison = enemy.statuses.get("poison", 0)
        if poison > 0:
            actual_p = enemy.take_damage(poison, pierce_block=True)
            self.add_float(ex, ey - 45, f"毒 -{actual_p}", POISON_COLOR, 23)
            self.spawn_particles(ex, ey, POISON_COLOR, 12, 150)
            SFX.play("poison")
            if poison - 1 <= 0:
                enemy.statuses.pop("poison", None)
            else:
                enemy.statuses["poison"] = poison - 1
            if not enemy.alive:
                self.message = f"{enemy.name} 因劇毒倒下了！"
                self._on_enemy_killed(enemy)
                self._check_battle_end()
                return

        # 執行行動意圖
        res = enemy.act(self.player)
        self.message = res["message"]
        if res["type"] in ("attack", "attack_debuff", "attack_drain"):
            dmg = res["damage_dealt"]
            if dmg > 0:
                self.hero_hurt = 0.22
                self.trigger_shake(7 if dmg >= 10 else 4, 0.16)
                self.add_float(hx, hy - 35, f"-{dmg}", RED, 25)
                self.spawn_particles(hx, hy, RED, 14, 170)
                SFX.play("heavy_hit" if dmg >= 10 else "attack")
            else:
                self.add_float(hx, hy - 35, "完全格擋", BLUE, 21)
                self.spawn_particles(hx, hy, BLUE, 10, 130)
                SFX.play("block")
            if res["reflected"] > 0:
                self.add_float(ex, ey - 30, f"-{res['reflected']}", PURPLE, 20)
                if not enemy.alive:
                    self._on_enemy_killed(enemy)
            if res["healed"] > 0:
                self.add_float(ex, ey - 60, f"+{res['healed']}", GREEN, 20)
        elif res["type"] in ("defend", "defend_buff"):
            self.add_float(ex, ey - 45, f"+{enemy.block} 格擋", BLUE, 21)
            self.spawn_particles(ex, ey, BLUE, 10, 130)
            SFX.play("block")
        elif res["type"] == "buff":
            self.add_float(ex, ey - 45, "強化！", PURPLE, 21)
            self.spawn_particles(ex, ey, PURPLE, 12, 140)
            SFX.play("buff")
        elif res["type"] == "debuff":
            self.add_float(hx, hy - 45, "受詛咒！", POISON_COLOR, 21)
            self.spawn_particles(hx, hy, POISON_COLOR, 14, 150)
            SFX.play("debuff")

        # 敵人負面狀態回合遞減
        for key in ("weak", "vulnerable"):
            val = enemy.statuses.get(key, 0)
            if val > 0:
                if val - 1 <= 0:
                    enemy.statuses.pop(key, None)
                else:
                    enemy.statuses[key] = val - 1

        # 決定下回合意圖
        if enemy.alive:
            enemy.choose_intent()

        self._check_battle_end()

    def update(self, dt):
        self.elapsed += dt
        if self.shake_timer > 0:
            self.shake_timer = max(0.0, self.shake_timer - dt)
            if self.shake_timer <= 0:
                self.shake_intensity = 0
        if self.hero_lunge > 0:
            self.hero_lunge = max(0.0, self.hero_lunge - 140.0 * dt)
        if self.hero_hurt > 0:
            self.hero_hurt = max(0.0, self.hero_hurt - dt)
        for e in self.enemies:
            if e.hurt_flash > 0:
                e.hurt_flash = max(0.0, e.hurt_flash - dt)
            if e.lunge_x < 0:
                e.lunge_x = min(0.0, e.lunge_x + 130.0 * dt)

        for f in self.floats:
            f.update(dt)
        self.floats = [f for f in self.floats if f.life > 0]
        for p in self.particles:
            p.update(dt)
        self.particles = [p for p in self.particles if p.life > 0]

        if self.phase in ("won", "lost"):
            self.result_timer -= dt
            if self.result_timer <= 0:
                return self.phase
            return None

        if self.phase == "enemy_turn":
            self.enemy_timer -= dt
            if self.enemy_timer <= 0:
                while self.enemy_queue and not self.enemy_queue[0].alive:
                    self.enemy_queue.pop(0)
                if self.enemy_queue:
                    enemy = self.enemy_queue.pop(0)
                    self._step_enemy_action(enemy)
                    self.enemy_timer = 0.42
                else:
                    self._start_player_turn()
        return None

    def handle_event(self, event):
        if self.pile_view is not None:
            if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                self.pile_view = None
                SFX.play("click")
            elif event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
                self.pile_view = None
            return None

        if event.type == pygame.KEYDOWN:
            if self.phase == "player_turn":
                if event.key in (pygame.K_e, pygame.K_SPACE):
                    self.end_turn()
                elif event.key == pygame.K_TAB:
                    alive = [i for i, e in enumerate(self.enemies) if e.alive]
                    if len(alive) > 1:
                        cur = alive.index(self.selected_enemy_idx) if self.selected_enemy_idx in alive else 0
                        self.selected_enemy_idx = alive[(cur + 1) % len(alive)]
                        SFX.play("click")
                elif pygame.K_1 <= event.key <= pygame.K_9:
                    idx = event.key - pygame.K_1
                    if idx < len(self.hand):
                        self.play_card(idx)
            return None

        if event.type != pygame.MOUSEBUTTONDOWN or event.button != 1:
            return None
        pos = event.pos

        # 檢視抽牌／棄牌／消耗堆
        if self.draw_pile_rect.collidepoint(pos):
            self.pile_view = "draw"
            SFX.play("click")
            return None
        if self.discard_pile_rect.collidepoint(pos):
            self.pile_view = "discard"
            SFX.play("click")
            return None
        if self.exhaust_pile_rect.collidepoint(pos):
            self.pile_view = "exhaust"
            SFX.play("click")
            return None

        if self.phase != "player_turn":
            return None

        # 結束回合按鈕
        if self.end_rect.collidepoint(pos):
            self.end_turn()
            return None

        # 點擊敵人切換鎖定目標
        for i, rect in enumerate(self.enemy_rects):
            if rect and rect.collidepoint(pos) and self.enemies[i].alive:
                self.selected_enemy_idx = i
                SFX.play("click")
                self.message = f"鎖定目標：{self.enemies[i].name}"
                return None

        # 點擊手牌（優先判定被懸停的那張牌）
        if 0 <= self.hovered_card_idx < len(self.card_rects):
            if self.card_rects[self.hovered_card_idx].collidepoint(pos):
                self.play_card(self.hovered_card_idx)
                return None
        for i in range(len(self.card_rects) - 1, -1, -1):
            if self.card_rects[i].collidepoint(pos):
                self.play_card(i)
                return None
        return None

    def _draw_status_badges(self, screen, x, y, statuses, strength=0, dexterity=0, mouse_pos=(0, 0), tooltip_out=None):
        items = []
        if strength != 0:
            items.append(("力量", strength, ORANGE, f"所有攻擊造成的傷害 {'+' if strength > 0 else ''}{strength}。"))
        if dexterity != 0:
            items.append(("敏捷", dexterity, CYAN, f"卡牌獲得的格擋 {'+' if dexterity > 0 else ''}{dexterity}。"))
        for k in ("poison", "weak", "vulnerable", "metallicize", "thorns"):
            val = statuses.get(k, 0)
            if val > 0:
                nm, col, desc = STATUS_INFO[k]
                items.append((nm, val, col, desc))

        cx = x
        for nm, val, col, desc in items:
            label = f"{nm} {val}"
            w = len(label) * 11 + 16
            r = pygame.Rect(cx, y, w, 24)
            pygame.draw.rect(screen, (22, 26, 38), r, border_radius=12)
            pygame.draw.rect(screen, col, r, 2, border_radius=12)
            draw_text(screen, label, r.centerx, r.centery, 12, col, center=True, bold=True)
            if tooltip_out is not None and r.collidepoint(mouse_pos):
                tooltip_out[0] = (f"{nm}（{val}）", desc, col)
            cx += w + 6

    def draw(self, screen, mouse_pos):
        sx = random.randint(-self.shake_intensity, self.shake_intensity) if self.shake_timer > 0 else 0
        sy = random.randint(-self.shake_intensity, self.shake_intensity) if self.shake_timer > 0 else 0

        theme = ACT_THEMES.get(self.run.act, ACT_THEMES[1])
        screen.fill(theme["bg"])

        # 競技場地板與背景氣氛光
        pygame.draw.ellipse(screen, (26, 31, 46), (70 + sx, 315 + sy, WIDTH - 140, 125))
        pygame.draw.ellipse(screen, (36, 43, 62), (70 + sx, 315 + sy, WIDTH - 140, 125), 2)

        tooltip = [None]

        # === 繪製冒險者 ===
        hx, hy = self.hero_pos[0] + sx, self.hero_pos[1] + sy
        draw_hero_sprite(screen, hx, hy, self.elapsed, anim_offset_x=self.hero_lunge, hurt_flash=self.hero_hurt)
        draw_text(screen, "冒險者", hx, hy + 80, 17, TEXT, center=True, bold=True)
        draw_hp_bar(screen, hx - 90, hy + 96, 180, 20, self.player.hp, self.player.max_hp, self.player.block)
        self._draw_status_badges(
            screen, hx - 95, hy + 123, self.player.statuses,
            strength=self.player.strength, dexterity=self.player.dexterity,
            mouse_pos=mouse_pos, tooltip_out=tooltip
        )

        # 能量大水晶球（左下角手牌上方）
        orb_x, orb_y = 76, 540
        pygame.draw.circle(screen, (14, 18, 28), (orb_x, orb_y), 40)
        pygame.draw.circle(screen, BLUE_DARK if self.player.energy > 0 else (55, 60, 74), (orb_x, orb_y), 35)
        pygame.draw.circle(screen, GOLD if self.player.energy > 0 else MUTED, (orb_x, orb_y), 35, 3)
        draw_text(screen, f"{self.player.energy}/{self.player.max_energy}", orb_x, orb_y - 4, 22, TEXT, center=True, bold=True)
        draw_text(screen, "能量", orb_x, orb_y + 18, 12, GOLD, center=True)

        # === 繪製所有敵人 ===
        self.enemy_rects = []
        target = self.get_target()
        for i, enemy in enumerate(self.enemies):
            if not enemy.alive:
                self.enemy_rects.append(None)
                continue
            ex, ey = self.enemy_positions[i][0] + sx, self.enemy_positions[i][1] + sy
            is_sel = (enemy is target)
            draw_enemy_sprite(
                screen, enemy, ex, ey, self.elapsed,
                selected=is_sel, hurt_flash=enemy.hurt_flash, lunge_x=enemy.lunge_x
            )
            hit_rect = pygame.Rect(ex - 72, ey - 85, 144, 165)
            self.enemy_rects.append(hit_rect)

            # 頭頂意圖徽章
            intent_y = ey - (102 if enemy.is_boss else 84)
            draw_intent_badge(screen, enemy, self.player, ex, intent_y)

            # 名字與血條（Boss 體型較大，向下多留間距避免壓到選中光環）
            name_offset = 96 if enemy.is_boss else 82
            name_col = GOLD if enemy.is_boss else (ORANGE if enemy.is_elite else TEXT)
            draw_text(screen, enemy.name, ex, ey + name_offset, 17, name_col, center=True, bold=True)
            draw_hp_bar(screen, ex - 82, ey + name_offset + 16, 164, 19, enemy.hp, enemy.max_hp, enemy.block)
            self._draw_status_badges(
                screen, ex - 85, ey + name_offset + 42, enemy.statuses,
                strength=enemy.attack_bonus, mouse_pos=mouse_pos, tooltip_out=tooltip
            )

        # 戰鬥訊息橫條
        msg_rect = pygame.Rect(140, 446, WIDTH - 280, 32)
        draw_panel(screen, msg_rect, fill=(24, 29, 42), border=PANEL_BORDER, border_width=1, radius=8, shadow=False)
        draw_text(screen, self.message, msg_rect.centerx, msg_rect.centery, 15, TEXT, center=True)

        # === 繪製手牌 ===
        count = len(self.hand)
        card_w = 152 if count <= 6 else max(116, (WIDTH - 240) // max(1, count))
        card_h = 198
        gap = 10 if count <= 6 else 6
        total_w = count * card_w + max(0, count - 1) * gap
        start_x = max(125, (WIDTH - total_w) // 2)
        base_y = 492

        self.card_rects = []
        self.hovered_card_idx = -1
        for i in range(count):
            r = pygame.Rect(start_x + i * (card_w + gap), base_y, card_w, card_h)
            self.card_rects.append(r)

        if self.pile_view is None:
            for i in range(count - 1, -1, -1):
                if self.card_rects[i].collidepoint(mouse_pos):
                    self.hovered_card_idx = i
                    break

        for i, card in enumerate(self.hand):
            if i == self.hovered_card_idx:
                continue
            playable = self.phase == "player_turn" and card.cost <= self.player.energy
            desc = card.get_description(self.player, target)
            draw_card_widget(screen, card, self.card_rects[i], playable=playable, hovered=False, dynamic_desc=desc)

        # 最後繪製被懸停的手牌（放大置頂）
        if 0 <= self.hovered_card_idx < count:
            card = self.hand[self.hovered_card_idx]
            playable = self.phase == "player_turn" and card.cost <= self.player.energy
            desc = card.get_description(self.player, target)
            draw_card_widget(
                screen, card, self.card_rects[self.hovered_card_idx],
                playable=playable, hovered=True, dynamic_desc=desc
            )

        # 抽牌／棄牌／消耗堆與結束回合按鈕
        draw_button(
            screen, f"抽牌堆 {len(self.draw_pile)}", self.draw_pile_rect,
            color=PANEL_LIGHT, text_color=CYAN, hovered=self.draw_pile_rect.collidepoint(mouse_pos), size=14
        )
        draw_button(
            screen, f"棄牌堆 {len(self.discard_pile)}", self.discard_pile_rect,
            color=PANEL_LIGHT, text_color=MUTED, hovered=self.discard_pile_rect.collidepoint(mouse_pos), size=14
        )
        draw_button(
            screen, f"消耗 {len(self.exhaust_pile)}", self.exhaust_pile_rect,
            color=PANEL_LIGHT, text_color=PURPLE, hovered=self.exhaust_pile_rect.collidepoint(mouse_pos), size=14
        )
        draw_button(
            screen, "結束回合 (E)", self.end_rect,
            color=GREEN, text_color=DARK_TEXT,
            hovered=self.end_rect.collidepoint(mouse_pos),
            disabled=(self.phase != "player_turn"), size=17
        )

        # 粒子與浮動文字
        for p in self.particles:
            p.draw(screen)
        for f in self.floats:
            f.draw(screen)

        # 檢視牌堆彈窗
        if self.pile_view is not None:
            self._draw_pile_overlay(screen)
        elif tooltip[0] is not None:
            t_title, t_desc, t_col = tooltip[0]
            draw_tooltip(screen, t_title, t_desc, mouse_pos, title_color=t_col)

    def _draw_pile_overlay(self, screen):
        overlay = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        overlay.fill((8, 10, 16, 215))
        screen.blit(overlay, (0, 0))
        if self.pile_view == "draw":
            title = f"抽牌堆（{len(self.draw_pile)} 張，依牌名排序顯示）"
            cards = sorted(self.draw_pile, key=lambda c: (c.cost, c.name))
        elif self.pile_view == "discard":
            title = f"棄牌堆（{len(self.discard_pile)} 張）"
            cards = self.discard_pile
        else:
            title = f"消耗堆（{len(self.exhaust_pile)} 張）"
            cards = self.exhaust_pile

        draw_text(screen, title, WIDTH // 2, 74, 26, GOLD, center=True, bold=True)
        draw_text(screen, "點擊任意處或按 ESC 關閉", WIDTH // 2, 108, 15, MUTED, center=True)
        if not cards:
            draw_text(screen, "目前沒有任何卡牌。", WIDTH // 2, HEIGHT // 2, 22, MUTED, center=True)
            return

        cols = 6
        cw, ch = 152, 200
        gap_x, gap_y = 18, 18
        total_w = cols * cw + (cols - 1) * gap_x
        sx = (WIDTH - total_w) // 2
        for i, card in enumerate(cards[:18]):
            col, row = i % cols, i // cols
            rect = pygame.Rect(sx + col * (cw + gap_x), 135 + row * (ch + gap_y), cw, ch)
            draw_card_widget(screen, card, rect, playable=True, hovered=False)
