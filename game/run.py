import math
import random
import pygame
from .audio import SFX
from .battle import Battle
from .cards import Card, create_card, sample_reward_cards, starter_deck
from .entities import Player
from .items import POTION_CATALOG, RELIC_CATALOG, random_potion_id, random_relic
from .map_system import AdventureMap
from .save_system import (
    clear_active_run,
    has_active_save,
    load_active_run,
    load_stats,
    record_run_end,
    save_active_run,
)
from .settings import *
from .ui import (
    draw_button,
    draw_card_widget,
    draw_panel,
    draw_potion_icon,
    draw_relic_icon,
    draw_text,
    draw_tooltip,
    draw_wrapped_text,
)


class GameRun:
    def __init__(self):
        self.should_quit = False
        self.elapsed = 0.0
        self.mouse_pos = (0, 0)
        self.screen_state = "menu"
        self.prev_state = "map"
        self.stats = load_stats()

        # 主選單背景星塵
        self.stars = [
            [random.uniform(0, WIDTH), random.uniform(0, HEIGHT), random.uniform(8, 26), random.randint(1, 3)]
            for _ in range(55)
        ]

        # 執行局資料（開局或讀檔時初始化）
        self.player = Player()
        self.deck = starter_deck()
        self.act = 1
        self.map = AdventureMap()
        self.current_node = None
        self.completed_nodes = set()
        self.path_edges = []  # [(from_id, to_id)]
        self.available_nodes = set()
        self.enemies_defeated = 0
        self.remove_price = 75
        self.remove_used_in_shop = False
        self.battle = None
        self.message = ""

        # 獎勵、商店、事件、寶箱、第一幕 Boss 遺物
        self.reward_gold = 0
        self.reward_cards = []
        self.reward_card_claimed = False
        self.reward_relic = None
        self.reward_relic_claimed = False
        self.reward_potion = None
        self.reward_potion_claimed = False

        self.shop_cards = []   # [(Card, price, sold)]
        self.shop_relics = []  # [(relic_name, price, sold)]
        self.shop_potions = [] # [(potion_id, price, sold)]

        self.event_title = ""
        self.event_desc = ""
        self.event_options = []

        self.treasure_relic = None
        self.treasure_gold = 0
        self.treasure_opened = False

        self.boss_relic_choices = []

        # 牌組檢視／選牌模式（overlay）
        self.deck_mode = None  # None | "view" | "upgrade" | "remove" | "duplicate"
        self.deck_return_callback = None
        self.deck_page = 0

        # UI 命中框快取
        self.top_deck_rect = pygame.Rect(WIDTH - 348, 12, 96, 36)
        self.top_relics_rect = pygame.Rect(WIDTH - 244, 12, 78, 36)
        self.top_sfx_rect = pygame.Rect(WIDTH - 158, 12, 74, 36)
        self.top_menu_rect = pygame.Rect(WIDTH - 76, 12, 64, 36)
        self.potion_rects = []
        self.relic_bar_rects = []
        self.map_node_rects = {}
        self.ui_rects = {}

    # ================= 存檔與開局 =================

    def new_run(self):
        self.player = Player()
        self.deck = starter_deck()
        self.act = 1
        self.map = AdventureMap()
        self.current_node = None
        self.completed_nodes = set()
        self.path_edges = []
        self.available_nodes = {n.node_id for n in self.map.available_from(None)}
        self.enemies_defeated = 0
        self.remove_price = 75
        self.battle = None
        self.deck_mode = None
        self.screen_state = "map"
        self.message = "歡迎來到第一幕「幽暗地城」：點擊底部亮起的節點展開冒險！"
        self.save_progress()

    def save_progress(self):
        if self.screen_state in ("menu", "victory", "game_over"):
            return
        data = {
            "act": self.act,
            "player": self.player.to_dict(),
            "deck": [c.to_dict() for c in self.deck],
            "map": self.map.to_dict(),
            "current_node_id": self.current_node.node_id if self.current_node else None,
            "completed_nodes": list(self.completed_nodes),
            "path_edges": [list(e) for e in self.path_edges],
            "available_nodes": list(self.available_nodes),
            "enemies_defeated": self.enemies_defeated,
            "remove_price": self.remove_price,
        }
        save_active_run(data)

    def load_saved_run(self):
        data = load_active_run()
        if not data:
            return False
        try:
            self.act = data.get("act", 1)
            self.player = Player.from_dict(data["player"])
            self.deck = [Card.from_dict(cd) for cd in data["deck"]]
            self.map = AdventureMap.from_dict(data["map"])
            cid = data.get("current_node_id")
            self.current_node = self.map.get(cid) if cid is not None else None
            self.completed_nodes = set(data.get("completed_nodes", []))
            self.path_edges = [tuple(e) for e in data.get("path_edges", [])]
            self.available_nodes = set(data.get("available_nodes", []))
            if not self.available_nodes:
                self.available_nodes = {n.node_id for n in self.map.available_from(cid)}
            self.enemies_defeated = data.get("enemies_defeated", 0)
            self.remove_price = data.get("remove_price", 75)
            self.battle = None
            self.deck_mode = None
            self.screen_state = "map"
            self.message = f"已載入存檔：繼續第 {self.act} 幕冒險！"
            return True
        except Exception:
            clear_active_run()
            return False

    def grant_relic(self, relic_name):
        if not relic_name or relic_name in self.player.relics:
            return False
        self.player.relics.append(relic_name)
        if relic_name == "生命符印":
            self.player.max_hp += 10
            self.player.heal(10)
        elif relic_name == "能量水晶":
            self.player.max_energy += 1
        elif relic_name == "不朽聖杯":
            self.player.max_hp += 20
            self.player.hp = self.player.max_hp
        SFX.play("upgrade")
        return True

    # ================= 節點與進程控制 =================

    def enter_node(self, node):
        if self.current_node is not None:
            self.path_edges.append((self.current_node.node_id, node.node_id))
        self.current_node = node
        self.completed_nodes.add(node.node_id)
        SFX.play("click")

        if node.node_type in ("戰鬥", "精英", "Boss"):
            self.battle = Battle(self)
            self.screen_state = "battle"
        elif node.node_type == "休息":
            self.screen_state = "rest"
            self.message = "你在溫暖的營火旁歇息，選擇要做的事。"
        elif node.node_type == "商店":
            self.prepare_shop()
            self.screen_state = "shop"
        elif node.node_type == "寶箱":
            self.prepare_treasure()
            self.screen_state = "treasure"
        else:
            self.prepare_event()
            self.screen_state = "event"

    def return_to_map(self):
        self.deck_mode = None
        if self.current_node and self.current_node.floor == self.map.floors - 1:
            if self.act == 1:
                self.prepare_act_clear()
                self.screen_state = "act_clear"
                return
            else:
                self.finish_run(won=True)
                return
        self.available_nodes = set(self.current_node.next_nodes) if self.current_node else {n.node_id for n in self.map.available_from(None)}
        self.screen_state = "map"
        self.save_progress()

    def finish_run(self, won):
        floor = (self.current_node.floor + 1) if self.current_node else 1
        record_run_end(won, self.act, floor, self.enemies_defeated)
        self.stats = load_stats()
        self.screen_state = "victory" if won else "game_over"
        SFX.play("victory" if won else "defeat")

    def on_battle_won(self):
        ntype = self.current_node.node_type
        if ntype == "Boss":
            gold = random.randint(85, 105)
        elif ntype == "精英":
            gold = random.randint(38, 52)
        else:
            gold = random.randint(18, 28)
        if "貪婪金袋" in self.player.relics:
            gold += 15

        self.reward_gold = gold
        self.player.gold += gold
        SFX.play("coin")

        self.reward_cards = sample_reward_cards(3, guarantee_rare=(ntype in ("精英", "Boss")), act=self.act)
        self.reward_card_claimed = False

        self.reward_relic = random_relic(self.player.relics, boss_only=False) if ntype == "精英" else None
        self.reward_relic_claimed = False

        potion_chance = 1.0 if ntype in ("精英", "Boss") else 0.42
        self.reward_potion = random_potion_id() if random.random() < potion_chance else None
        self.reward_potion_claimed = False

        self.screen_state = "reward"
        self.message = f"獲得 {gold} 金幣！領取戰利品後點擊「繼續前進」。"

    def prepare_act_clear(self):
        boss_pool = [k for k, v in RELIC_CATALOG.items() if v["tier"] == "Boss" and k not in self.player.relics]
        if len(boss_pool) < 3:
            extra = [k for k in RELIC_CATALOG if k not in self.player.relics and k not in boss_pool]
            boss_pool.extend(extra[: 3 - len(boss_pool)])
        self.boss_relic_choices = boss_pool[:3]
        self.message = "擊敗深淵守門者！選擇一件 Boss 遺物，恢復生命並踏入第二幕。"

    def advance_to_act2(self, relic_name=None):
        if relic_name:
            self.grant_relic(relic_name)
        healed = self.player.heal(int(self.player.max_hp * 0.65))
        self.act = 2
        self.map = AdventureMap()
        self.current_node = None
        self.completed_nodes = set()
        self.path_edges = []
        self.available_nodes = {n.node_id for n in self.map.available_from(None)}
        self.screen_state = "map"
        self.message = f"進入第二幕「虛空聖殿」！恢復了 {healed} 點生命，準備迎戰虛空龍皇！"
        self.save_progress()

    # ================= 寶箱／商店／事件 =================

    def prepare_treasure(self):
        self.treasure_relic = random_relic(self.player.relics, boss_only=False)
        self.treasure_gold = random.randint(30, 48)
        self.treasure_opened = False
        self.message = "你發現了一座鑲金的古代寶箱！"

    def open_treasure(self):
        if self.treasure_opened:
            return
        self.treasure_opened = True
        self.player.gold += self.treasure_gold
        SFX.play("coin")
        if self.treasure_relic:
            self.grant_relic(self.treasure_relic)
            self.message = f"打開寶箱！獲得 {self.treasure_gold} 金幣與遺物「{self.treasure_relic}」！"
        else:
            self.player.gold += 35
            self.message = f"打開寶箱！獲得 {self.treasure_gold + 35} 金幣！"

    def prepare_shop(self):
        cards = sample_reward_cards(4, guarantee_rare=False, act=self.act)
        price_map = {"普通": 50, "罕見": 75, "稀有": 115}
        self.shop_cards = [[c, price_map.get(c.rarity, 60) + random.randint(-5, 8), False] for c in cards]

        owned_or_listed = list(self.player.relics)
        self.shop_relics = []
        for _ in range(2):
            r = random_relic(owned_or_listed, boss_only=False)
            if r:
                owned_or_listed.append(r)
                p = 115 if RELIC_CATALOG[r]["tier"] == "普通" else 150
                self.shop_relics.append([r, p, False])

        self.shop_potions = []
        for pid in random.sample(list(POTION_CATALOG.keys()), 2):
            self.shop_potions.append([pid, POTION_CATALOG[pid]["price"], False])

        self.remove_used_in_shop = False
        self.message = "歡迎光臨秘境商人！購買卡牌、遺物、藥水或移除不需要的卡牌。"

    def prepare_event(self):
        events = [
            (
                "旅行商人的遺失錢袋",
                "你在地城石階旁發現一只沉甸甸的皮袋，裡面裝滿金幣，遠處似乎傳來急促的腳步聲。",
                [
                    ("收下錢袋", "獲得 42 金幣", "gold", 42),
                    ("歸還並接受謝禮", "恢復 18 點生命", "heal", 18),
                    ("悄悄離開", "無事發生", "none", 0),
                ],
            ),
            (
                "古老戰神祭壇",
                "燃燒著幽藍火焰的祭壇散發著強大氣息，銘文寫著「以金獻祭，賜予永恆之力」。",
                [
                    ("獻祭力量（28 金幣）", "永久獲得 +1 力量（整場冒險有效）", "perm_str", 28),
                    ("獻祭靈巧（28 金幣）", "永久獲得 +1 敏捷（整場冒險有效）", "perm_dex", 28),
                    ("虔誠祈禱", "恢復 12 點生命", "heal", 12),
                ],
            ),
            (
                "遺忘鐵匠舖",
                "爐火仍微微發亮的古老鍛造室，鐵砧上留著一把完好的鍛造錘。",
                [
                    ("鍛造一張卡牌", "免費升級牌組中任選 1 張卡牌", "upgrade_pick", 0),
                    ("變賣廢鐵", "獲得 38 金幣", "gold", 38),
                    ("離開", "無事發生", "none", 0),
                ],
            ),
            (
                "猩紅血之契約",
                "牆上的暗紅符文向你低語：只要付出鮮血，就能換取深淵中的秘寶。",
                [
                    ("簽訂秘寶契約（失去 12 生命）", "獲得 1 件隨機遺物", "blood_relic", 12),
                    ("簽訂力量契約（失去 8 生命）", "獲得 1 張隨機稀有卡牌", "blood_rare", 8),
                    ("拒絕誘惑", "安全離開", "none", 0),
                ],
            ),
            (
                "虛空魔鏡",
                "一面懸浮在半空的銀色鏡面映照著你的牌組，彷彿能重塑命運。",
                [
                    ("映照複製", "選擇牌組中 1 張卡牌並複製一份", "duplicate_pick", 0),
                    ("鏡面淨化", "選擇牌組中 1 張卡牌並永久移除", "remove_pick", 0),
                    ("轉身離去", "無事發生", "none", 0),
                ],
            ),
            (
                "秘境煉金攤",
                "戴著鳥嘴面具的鍊金術師推著冒煙的推車，熱情地向你推銷魔藥。",
                [
                    ("試飲神秘精華（25 金幣）", "最大生命 +10 並恢復 10 生命", "buy_maxhp", 25),
                    ("索取免費樣品", "獲得 1 瓶隨機藥水", "free_potion", 0),
                    ("禮貌婉拒", "無事發生", "none", 0),
                ],
            ),
            (
                "黃金泉水",
                "幽暗洞穴深處湧出閃耀金光的泉水，泉底閃爍著無數金幣。",
                [
                    ("暢飲泉水", "恢復 26 點生命", "heal", 26),
                    ("撈取泉底金幣", "獲得 50 金幣", "gold", 50),
                ],
            ),
            (
                "古代武道碑",
                "石碑上刻著失傳的劍術與防禦要訣，觸碰後知識湧入腦海。",
                [
                    ("研讀武學", "隨機升級牌組中 2 張尚未升級的卡牌", "upgrade_random2", 0),
                    ("靜心冥想", "恢復 15 點生命", "heal", 15),
                ],
            ),
        ]
        self.event_title, self.event_desc, self.event_options = random.choice(events)

    def execute_event_option(self, idx):
        if not (0 <= idx < len(self.event_options)):
            return
        _, _, effect, val = self.event_options[idx]

        if effect == "gold":
            self.player.gold += val
            SFX.play("coin")
            self.message = f"獲得 {val} 金幣！"
            self.return_to_map()
        elif effect == "heal":
            healed = self.player.heal(val)
            SFX.play("heal")
            self.message = f"恢復了 {healed} 點生命。"
            self.return_to_map()
        elif effect == "perm_str":
            if self.player.gold < val:
                self.message = "金幣不足，無法獻祭！"
                SFX.play("click")
                return
            self.player.gold -= val
            self.player.base_strength += 1
            SFX.play("upgrade")
            self.message = "獲得永久力量 +1！之後每場戰鬥都會生效。"
            self.return_to_map()
        elif effect == "perm_dex":
            if self.player.gold < val:
                self.message = "金幣不足，無法獻祭！"
                SFX.play("click")
                return
            self.player.gold -= val
            self.player.base_dexterity += 1
            SFX.play("upgrade")
            self.message = "獲得永久敏捷 +1！之後每場戰鬥都會生效。"
            self.return_to_map()
        elif effect == "upgrade_pick":
            if not any(not c.upgraded for c in self.deck):
                self.message = "你的牌組已全部升級！"
                self.return_to_map()
                return
            self.open_deck_overlay("upgrade", callback=self.return_to_map)
        elif effect == "duplicate_pick":
            self.open_deck_overlay("duplicate", callback=self.return_to_map)
        elif effect == "remove_pick":
            if len(self.deck) <= 5:
                self.message = "牌組太少（至少保留 5 張），無法移除。"
                return
            self.open_deck_overlay("remove", callback=self.return_to_map)
        elif effect == "blood_relic":
            if self.player.hp <= val:
                self.message = "生命值太低，承受不了這項契約！"
                SFX.play("click")
                return
            self.player.hp -= val
            relic = random_relic(self.player.relics, boss_only=False)
            if relic:
                self.grant_relic(relic)
                self.message = f"付出 {val} 生命，獲得遺物「{relic}」！"
            else:
                self.player.gold += 80
                self.message = f"付出 {val} 生命，獲得 80 金幣！"
            self.return_to_map()
        elif effect == "blood_rare":
            if self.player.hp <= val:
                self.message = "生命值太低，承受不了這項契約！"
                SFX.play("click")
                return
            self.player.hp -= val
            card = sample_reward_cards(1, guarantee_rare=True, act=self.act)[0]
            self.deck.append(card)
            SFX.play("upgrade")
            self.message = f"付出 {val} 生命，獲得稀有卡牌「{card.name}」！"
            self.return_to_map()
        elif effect == "buy_maxhp":
            if self.player.gold < val:
                self.message = "金幣不足！"
                SFX.play("click")
                return
            self.player.gold -= val
            self.player.max_hp += 10
            self.player.heal(10)
            SFX.play("heal")
            self.message = "最大生命 +10 並恢復 10 點生命！"
            self.return_to_map()
        elif effect == "free_potion":
            pid = random_potion_id()
            if self.player.add_potion(pid):
                SFX.play("potion")
                self.message = f"獲得藥水「{POTION_CATALOG[pid]['name']}」！"
            else:
                self.message = "藥水欄已滿（可在頂部右鍵丟棄舊藥水）。"
                return
            self.return_to_map()
        elif effect == "upgrade_random2":
            cands = [c for c in self.deck if not c.upgraded]
            picked = random.sample(cands, min(2, len(cands)))
            for c in picked:
                c.upgrade()
            SFX.play("upgrade")
            names = "、".join(c.name for c in picked) if picked else "無可升級卡牌"
            self.message = f"研讀完成！升級了：{names}。"
            self.return_to_map()
        else:
            self.message = "你離開了此處。"
            self.return_to_map()

    # ================= 牌組浮層（檢視／升級／移除／複製） =================

    def open_deck_overlay(self, mode, callback=None):
        self.deck_mode = mode
        self.deck_return_callback = callback
        self.deck_page = 0
        SFX.play("click")

    def close_deck_overlay(self):
        self.deck_mode = None
        self.deck_return_callback = None

    def _deck_filtered_items(self):
        if self.deck_mode == "upgrade":
            return [(i, c) for i, c in enumerate(self.deck) if not c.upgraded]
        return list(enumerate(self.deck))

    # ================= 事件處理 =================

    def handle_event(self, event):
        if event.type == pygame.MOUSEMOTION:
            self.mouse_pos = event.pos
            return

        # 牌組浮層優先攔截事件
        if self.deck_mode is not None:
            self._handle_deck_overlay_event(event)
            return

        # 主選單
        if self.screen_state == "menu":
            self._handle_menu_event(event)
            return

        # 結算畫面
        if self.screen_state in ("victory", "game_over"):
            if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                if self.ui_rects.get("restart") and self.ui_rects["restart"].collidepoint(event.pos):
                    SFX.play("click")
                    self.new_run()
                elif self.ui_rects.get("to_menu") and self.ui_rects["to_menu"].collidepoint(event.pos):
                    SFX.play("click")
                    self.screen_state = "menu"
            return

        # 頂部狀態列點擊（跨畫面通用）
        if event.type == pygame.MOUSEBUTTONDOWN and event.pos[1] <= 60:
            if self._handle_top_bar_click(event):
                return

        if self.screen_state == "relics":
            if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                if self.ui_rects.get("relic_back") and self.ui_rects["relic_back"].collidepoint(event.pos):
                    SFX.play("click")
                    self.screen_state = self.prev_state
            elif event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
                self.screen_state = self.prev_state
            return

        if self.screen_state == "battle" and self.battle:
            self.battle.handle_event(event)
            return

        if event.type != pygame.MOUSEBUTTONDOWN or event.button != 1:
            return
        pos = event.pos

        if self.screen_state == "map":
            for node_id, rect in self.map_node_rects.items():
                if rect.collidepoint(pos) and node_id in self.available_nodes:
                    self.enter_node(self.map.get(node_id))
                    return

        elif self.screen_state == "reward":
            # 領取遺物
            if self.reward_relic and not self.reward_relic_claimed:
                rrect = self.ui_rects.get("reward_relic")
                if rrect and rrect.collidepoint(pos):
                    self.grant_relic(self.reward_relic)
                    self.reward_relic_claimed = True
                    self.message = f"獲得遺物「{self.reward_relic}」！"
                    return
            # 領取藥水
            if self.reward_potion and not self.reward_potion_claimed:
                prect = self.ui_rects.get("reward_potion")
                if prect and prect.collidepoint(pos):
                    if self.player.add_potion(self.reward_potion):
                        self.reward_potion_claimed = True
                        SFX.play("potion")
                        self.message = f"收入藥水「{POTION_CATALOG[self.reward_potion]['name']}」！"
                    else:
                        self.message = "藥水欄已滿！可在頂部對舊藥水按右鍵丟棄。"
                        SFX.play("click")
                    return
            # 選擇卡牌
            if not self.reward_card_claimed:
                for i, rect in enumerate(self.ui_rects.get("reward_cards", [])):
                    if rect.collidepoint(pos):
                        card = self.reward_cards[i]
                        self.deck.append(card)
                        self.reward_card_claimed = True
                        SFX.play("card_play")
                        self.message = f"已將「{card.name}」加入牌組！"
                        return
            # 繼續前進（也可當跳過卡牌）
            cont = self.ui_rects.get("reward_continue")
            if cont and cont.collidepoint(pos):
                SFX.play("click")
                self.return_to_map()
                return

        elif self.screen_state == "rest":
            if self.ui_rects.get("rest_heal") and self.ui_rects["rest_heal"].collidepoint(pos):
                heal_amt = max(20, int(self.player.max_hp * 0.3))
                healed = self.player.heal(heal_amt)
                SFX.play("heal")
                self.message = f"在營火旁充分休息，恢復了 {healed} 點生命。"
                self.return_to_map()
            elif self.ui_rects.get("rest_upgrade") and self.ui_rects["rest_upgrade"].collidepoint(pos):
                if not any(not c.upgraded for c in self.deck):
                    self.message = "你的所有卡牌都已經升級過了！"
                    SFX.play("click")
                    return
                self.open_deck_overlay("upgrade", callback=self.return_to_map)
            elif self.ui_rects.get("rest_leave") and self.ui_rects["rest_leave"].collidepoint(pos):
                SFX.play("click")
                self.return_to_map()

        elif self.screen_state == "treasure":
            if not self.treasure_opened:
                if self.ui_rects.get("open_chest") and self.ui_rects["open_chest"].collidepoint(pos):
                    self.open_treasure()
            else:
                if self.ui_rects.get("chest_continue") and self.ui_rects["chest_continue"].collidepoint(pos):
                    SFX.play("click")
                    self.return_to_map()

        elif self.screen_state == "shop":
            self._handle_shop_click(pos)

        elif self.screen_state == "event":
            for i, rect in enumerate(self.ui_rects.get("event_opts", [])):
                if rect.collidepoint(pos):
                    self.execute_event_option(i)
                    return

        elif self.screen_state == "act_clear":
            for i, rect in enumerate(self.ui_rects.get("boss_relics", [])):
                if rect.collidepoint(pos) and i < len(self.boss_relic_choices):
                    self.advance_to_act2(self.boss_relic_choices[i])
                    return

    def _handle_menu_event(self, event):
        if event.type != pygame.MOUSEBUTTONDOWN or event.button != 1:
            return
        pos = event.pos
        if self.ui_rects.get("menu_new") and self.ui_rects["menu_new"].collidepoint(pos):
            SFX.play("click")
            self.new_run()
        elif self.ui_rects.get("menu_continue") and self.ui_rects["menu_continue"].collidepoint(pos):
            if has_active_save():
                SFX.play("click")
                self.load_saved_run()
        elif self.ui_rects.get("menu_quit") and self.ui_rects["menu_quit"].collidepoint(pos):
            self.should_quit = True

    def _handle_top_bar_click(self, event):
        pos = event.pos
        if event.button == 3:
            # 右鍵丟棄藥水
            for i, rect in enumerate(self.potion_rects):
                if rect.collidepoint(pos) and i < len(self.player.potions):
                    dropped = POTION_CATALOG[self.player.potions.pop(i)]["name"]
                    self.message = f"已丟棄「{dropped}」。"
                    SFX.play("click")
                    return True
            return False

        if event.button != 1:
            return False

        # 點擊藥水使用
        for i, rect in enumerate(self.potion_rects):
            if rect.collidepoint(pos) and i < len(self.player.potions):
                pid = self.player.potions[i]
                pinfo = POTION_CATALOG[pid]
                if self.screen_state == "battle" and self.battle:
                    self.battle.use_potion(i)
                elif not pinfo["combat_only"]:
                    self.player.potions.pop(i)
                    healed = self.player.heal(20 + (8 if "不朽聖杯" in self.player.relics else 0))
                    SFX.play("potion")
                    self.message = f"飲用{pinfo['name']}，恢復了 {healed} 點生命。"
                else:
                    self.message = f"「{pinfo['name']}」只能在戰鬥中使用。"
                    SFX.play("click")
                return True

        if self.top_deck_rect.collidepoint(pos):
            self.open_deck_overlay("view")
            return True
        if self.top_relics_rect.collidepoint(pos):
            if self.screen_state != "relics":
                self.prev_state = self.screen_state
                self.screen_state = "relics"
            else:
                self.screen_state = self.prev_state
            SFX.play("click")
            return True
        if self.top_sfx_rect.collidepoint(pos):
            SFX.toggle()
            return True
        if self.top_menu_rect.collidepoint(pos):
            SFX.play("click")
            if self.screen_state == "map":
                self.save_progress()
            self.screen_state = "menu"
            return True
        return False

    def _handle_shop_click(self, pos):
        # 買卡牌
        for i, rect in enumerate(self.ui_rects.get("shop_cards", [])):
            if rect.collidepoint(pos):
                card, price, sold = self.shop_cards[i]
                if sold:
                    return
                if self.player.gold < price:
                    self.message = "金幣不足，無法購買這張卡牌。"
                    SFX.play("click")
                    return
                self.player.gold -= price
                self.deck.append(card)
                self.shop_cards[i][2] = True
                SFX.play("coin")
                self.message = f"購買成功：「{card.name}」已加入牌組！"
                return

        # 買遺物
        for i, rect in enumerate(self.ui_rects.get("shop_relics", [])):
            if rect.collidepoint(pos):
                rname, price, sold = self.shop_relics[i]
                if sold:
                    return
                if self.player.gold < price:
                    self.message = "金幣不足，無法購買這件遺物。"
                    SFX.play("click")
                    return
                self.player.gold -= price
                self.grant_relic(rname)
                self.shop_relics[i][2] = True
                self.message = f"獲得遺物「{rname}」：{RELIC_CATALOG[rname]['desc']}"
                return

        # 買藥水
        for i, rect in enumerate(self.ui_rects.get("shop_potions", [])):
            if rect.collidepoint(pos):
                pid, price, sold = self.shop_potions[i]
                if sold:
                    return
                if self.player.gold < price:
                    self.message = "金幣不足，無法購買藥水。"
                    SFX.play("click")
                    return
                if not self.player.add_potion(pid):
                    self.message = "藥水欄已滿（可在頂部右鍵丟棄舊藥水）。"
                    SFX.play("click")
                    return
                self.player.gold -= price
                self.shop_potions[i][2] = True
                SFX.play("potion")
                self.message = f"購買了「{POTION_CATALOG[pid]['name']}」！"
                return

        # 移除卡牌服務
        rem = self.ui_rects.get("shop_remove")
        if rem and rem.collidepoint(pos):
            if self.remove_used_in_shop:
                self.message = "本商店的移除卡牌服務已經使用過了。"
                return
            if len(self.deck) <= 5:
                self.message = "牌組至少需保留 5 張卡牌。"
                return
            if self.player.gold < self.remove_price:
                self.message = f"需要 {self.remove_price} 金幣才能移除卡牌。"
                SFX.play("click")
                return

            def _after_shop_remove():
                self.player.gold -= self.remove_price
                self.remove_price += 25
                self.remove_used_in_shop = True
                SFX.play("coin")

            self.open_deck_overlay("remove", callback=_after_shop_remove)
            return

        # 離開商店
        leave = self.ui_rects.get("shop_leave")
        if leave and leave.collidepoint(pos):
            SFX.play("click")
            self.return_to_map()

    def _handle_deck_overlay_event(self, event):
        items = self._deck_filtered_items()
        per_page = 12
        max_page = max(0, (len(items) - 1) // per_page)

        if event.type == pygame.MOUSEWHEEL:
            if event.y < 0 and self.deck_page < max_page:
                self.deck_page += 1
            elif event.y > 0 and self.deck_page > 0:
                self.deck_page -= 1
            return

        if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
            self.close_deck_overlay()
            return

        if event.type != pygame.MOUSEBUTTONDOWN or event.button != 1:
            return
        pos = event.pos

        if self.ui_rects.get("deck_close") and self.ui_rects["deck_close"].collidepoint(pos):
            SFX.play("click")
            self.close_deck_overlay()
            return
        if self.ui_rects.get("deck_prev") and self.ui_rects["deck_prev"].collidepoint(pos) and self.deck_page > 0:
            self.deck_page -= 1
            SFX.play("click")
            return
        if self.ui_rects.get("deck_next") and self.ui_rects["deck_next"].collidepoint(pos) and self.deck_page < max_page:
            self.deck_page += 1
            SFX.play("click")
            return

        if self.deck_mode == "view":
            return

        for deck_idx, rect in self.ui_rects.get("deck_cards", []):
            if rect.collidepoint(pos):
                cb = self.deck_return_callback
                if self.deck_mode == "upgrade":
                    card = self.deck[deck_idx]
                    if card.upgrade():
                        SFX.play("upgrade")
                        self.message = f"鍛造完成！「{card.name}」已強化！"
                        self.close_deck_overlay()
                        if cb:
                            cb()
                elif self.deck_mode == "remove":
                    removed = self.deck.pop(deck_idx)
                    SFX.play("debuff")
                    self.message = f"已從牌組移除「{removed.name}」。"
                    self.close_deck_overlay()
                    if cb:
                        cb()
                elif self.deck_mode == "duplicate":
                    copy_card = self.deck[deck_idx].clone()
                    self.deck.append(copy_card)
                    SFX.play("upgrade")
                    self.message = f"已複製「{copy_card.name}」並加入牌組！"
                    self.close_deck_overlay()
                    if cb:
                        cb()
                return

    # ================= 更新 =================

    def update(self, dt):
        self.elapsed += dt
        for s in self.stars:
            s[1] -= s[2] * dt
            if s[1] < -5:
                s[1] = HEIGHT + 5
                s[0] = random.uniform(0, WIDTH)

        if self.screen_state == "battle" and self.battle:
            res = self.battle.update(dt)
            if res == "won":
                self.on_battle_won()
            elif res == "lost":
                self.finish_run(won=False)

    # ================= 繪製 =================

    def draw(self, screen):
        self.ui_rects = {}
        if self.screen_state == "menu":
            self.draw_menu(screen)
            return

        if self.screen_state in ("victory", "game_over"):
            self.draw_end_screen(screen)
            return

        if self.screen_state == "battle" and self.battle:
            self.battle.draw(screen, self.mouse_pos)
        elif self.screen_state == "map":
            self.draw_map(screen)
        elif self.screen_state == "reward":
            self.draw_reward(screen)
        elif self.screen_state == "rest":
            self.draw_rest(screen)
        elif self.screen_state == "treasure":
            self.draw_treasure(screen)
        elif self.screen_state == "shop":
            self.draw_shop(screen)
        elif self.screen_state == "event":
            self.draw_event(screen)
        elif self.screen_state == "relics":
            self.draw_relics_page(screen)
        elif self.screen_state == "act_clear":
            self.draw_act_clear(screen)

        # 頂部通用狀態列（在所有遊戲畫面頂部繪製）
        top_tooltip = self.draw_top_bar(screen)

        # 牌組檢視／操作浮層
        if self.deck_mode is not None:
            self.draw_deck_overlay(screen)
        elif top_tooltip is not None:
            t_title, t_body, t_col = top_tooltip
            draw_tooltip(screen, t_title, t_body, self.mouse_pos, title_color=t_col)

    def draw_top_bar(self, screen):
        pygame.draw.rect(screen, (20, 24, 36), (0, 0, WIDTH, 60))
        pygame.draw.line(screen, PANEL_BORDER, (0, 60), (WIDTH, 60), 2)

        floor_num = (self.current_node.floor + 1) if self.current_node else 0
        act_label = f"第 {self.act} 幕 · {floor_num}F"
        draw_text(screen, act_label, 18, 18, 18, GOLD, bold=True)

        # 生命與金幣（以向量圖示搭配數字，避免字型缺字）
        pygame.draw.circle(screen, RED, (152, 27), 5)
        pygame.draw.circle(screen, RED, (160, 27), 5)
        pygame.draw.polygon(screen, RED, [(147, 29), (165, 29), (156, 39)])
        draw_text(screen, f"{self.player.hp}/{self.player.max_hp}", 172, 19, 17, RED, bold=True)

        pygame.draw.circle(screen, GOLD, (278, 30), 8)
        pygame.draw.circle(screen, GOLD_DARK, (278, 30), 5)
        draw_text(screen, f"{self.player.gold}", 293, 19, 17, GOLD, bold=True)

        # 藥水欄（3 格）
        self.potion_rects = []
        tooltip = None
        for i in range(self.player.max_potions):
            r = pygame.Rect(365 + i * 40, 12, 34, 36)
            self.potion_rects.append(r)
            pid = self.player.potions[i] if i < len(self.player.potions) else None
            hov = r.collidepoint(self.mouse_pos)
            col = POTION_CATALOG[pid]["color"] if pid else MUTED
            draw_potion_icon(screen, pid, r, col, hovered=hov)
            if hov:
                if pid:
                    pinfo = POTION_CATALOG[pid]
                    hint = "\n（左鍵使用｜右鍵丟棄）"
                    tooltip = (pinfo["name"], pinfo["desc"] + hint, pinfo["color"])
                else:
                    tooltip = ("空藥水格", "戰鬥勝利、商店或事件可取得藥水。", MUTED)

        # 遺物縮圖列
        self.relic_bar_rects = []
        max_show = 8
        for i, rname in enumerate(self.player.relics[:max_show]):
            r = pygame.Rect(505 + i * 38, 13, 32, 34)
            self.relic_bar_rects.append((rname, r))
            hov = r.collidepoint(self.mouse_pos)
            rinfo = RELIC_CATALOG.get(rname, {"desc": "", "color": GOLD})
            draw_relic_icon(screen, rname, r, color=rinfo["color"], hovered=hov)
            if hov:
                tooltip = (rname, rinfo["desc"], rinfo["color"])
        if len(self.player.relics) > max_show:
            draw_text(screen, f"+{len(self.player.relics) - max_show}", 505 + max_show * 38, 22, 14, GOLD, bold=True)

        # 右側功能按鈕
        draw_button(screen, f"牌組 {len(self.deck)}", self.top_deck_rect, color=PANEL_LIGHT, text_color=TEXT,
                    hovered=self.top_deck_rect.collidepoint(self.mouse_pos), size=14, radius=8)
        draw_button(screen, f"遺物 {len(self.player.relics)}", self.top_relics_rect, color=GOLD_DARK, text_color=TEXT,
                    hovered=self.top_relics_rect.collidepoint(self.mouse_pos), size=14, radius=8)
        sfx_txt = "音效:開" if SFX.enabled else "音效:關"
        draw_button(screen, sfx_txt, self.top_sfx_rect, color=PANEL_LIGHT, text_color=GREEN if SFX.enabled else MUTED,
                    hovered=self.top_sfx_rect.collidepoint(self.mouse_pos), size=13, radius=8)
        draw_button(screen, "選單", self.top_menu_rect, color=PANEL_LIGHT, text_color=MUTED,
                    hovered=self.top_menu_rect.collidepoint(self.mouse_pos), size=13, radius=8)
        return tooltip

    def draw_menu(self, screen):
        screen.fill(BG_DEEP)
        for sx, sy, _, sr in self.stars:
            pygame.draw.circle(screen, (72, 82, 112), (int(sx), int(sy)), sr)

        # 尖塔剪影裝飾
        pts = [(WIDTH // 2, 62), (WIDTH // 2 + 120, 420), (WIDTH // 2 + 190, HEIGHT),
               (WIDTH // 2 - 190, HEIGHT), (WIDTH // 2 - 120, 420)]
        pygame.draw.polygon(screen, (22, 26, 40), pts)
        pygame.draw.polygon(screen, (48, 56, 82), pts, 2)

        glow_y = 195 + int(math.sin(self.elapsed * 2.2) * 5)
        draw_text(screen, "尖 塔 旅 途", WIDTH // 2, glow_y, 64, GOLD, center=True, bold=True)
        draw_text(screen, "SPIRE DESCENT  ·  DECKBUILDING ROGUELIKE", WIDTH // 2, glow_y + 52, 17, MUTED, center=True, bold=True)

        can_cont = has_active_save()
        btn_new = pygame.Rect(WIDTH // 2 - 140, 330, 280, 56)
        btn_cont = pygame.Rect(WIDTH // 2 - 140, 404, 280, 56)
        btn_quit = pygame.Rect(WIDTH // 2 - 140, 478, 280, 52)
        self.ui_rects["menu_new"] = btn_new
        self.ui_rects["menu_continue"] = btn_cont
        self.ui_rects["menu_quit"] = btn_quit

        draw_button(screen, "開始新冒險", btn_new, color=GOLD, text_color=DARK_TEXT, hovered=btn_new.collidepoint(self.mouse_pos), size=21)
        draw_button(screen, "繼續上次冒險" if can_cont else "尚無進行中的存檔", btn_cont, color=GREEN, text_color=DARK_TEXT,
                    hovered=btn_cont.collidepoint(self.mouse_pos), disabled=not can_cont, size=19)
        draw_button(screen, "離開遊戲", btn_quit, color=PANEL_LIGHT, text_color=TEXT, hovered=btn_quit.collidepoint(self.mouse_pos), size=18)

        # 歷史戰績卡片
        st_rect = pygame.Rect(WIDTH // 2 - 270, 578, 540, 108)
        draw_panel(screen, st_rect, fill=PANEL, border=PANEL_BORDER)
        draw_text(screen, "冒險者紀錄", st_rect.centerx, st_rect.y + 22, 16, GOLD, center=True, bold=True)
        s = self.stats
        info = f"總場次：{s.get('runs', 0)}    通關：{s.get('wins', 0)}    最高進度：第 {s.get('best_act', 1)} 幕 {s.get('best_floor', 0)}F    累計擊敗：{s.get('enemies_defeated', 0)} 敵人"
        draw_text(screen, info, st_rect.centerx, st_rect.y + 62, 15, TEXT, center=True)
        draw_text(screen, "操作提示：戰鬥支援 1~9 出牌、Tab 換目標、E 結束回合、右鍵丟藥水", WIDTH // 2, 718, 14, MUTED, center=True)

    def draw_map(self, screen):
        theme = ACT_THEMES.get(self.act, ACT_THEMES[1])
        screen.fill(theme["bg"])

        draw_text(screen, theme["name"], WIDTH // 2, 86, 26, GOLD, center=True, bold=True)
        draw_text(screen, self.message, WIDTH // 2, 114, 15, MUTED, center=True)

        # 連線
        for node in self.map.nodes:
            for nid in node.next_nodes:
                target = self.map.get(nid)
                is_taken = (node.node_id, nid) in self.path_edges
                is_next = (self.current_node and node.node_id == self.current_node.node_id and nid in self.available_nodes)
                col = GOLD if is_taken else ((140, 165, 210) if is_next else (54, 62, 82))
                w = 4 if (is_taken or is_next) else 2
                pygame.draw.line(screen, col, (node.x, node.y), (target.x, target.y), w)

        symbols = {"戰鬥": "戰", "精英": "精", "事件": "?", "休息": "休", "商店": "商", "寶箱": "寶", "Boss": "王"}
        colors = {
            "戰鬥": (118, 134, 168),
            "精英": (198, 86, 82),
            "事件": (92, 156, 186),
            "休息": (88, 172, 118),
            "商店": (208, 166, 72),
            "寶箱": (196, 132, 68),
            "Boss": (168, 62, 92),
        }
        node_desc = {
            "戰鬥": "普通戰鬥：擊敗敵人獲得金幣與卡牌獎勵。",
            "精英": "精英戰鬥：強大敵人，勝利必得稀有遺物與豐厚獎勵！",
            "事件": "未知事件：遭遇隨機奇遇與抉擇。",
            "休息": "休息營火：恢復大量生命或鍛造升級卡牌。",
            "商店": "秘境商店：購買卡牌、遺物、藥水或移除卡牌。",
            "寶箱": "秘境寶箱：免費開啟獲得遺物與金幣！",
            "Boss": f"章節 Boss：{theme['boss_name']}，擊敗即可推進至下一階段！",
        }

        self.map_node_rects = {}
        hovered_node = None
        for node in self.map.nodes:
            rad = 32 if node.node_type == "Boss" else 22
            rect = pygame.Rect(node.x - rad, node.y - rad, rad * 2, rad * 2)
            self.map_node_rects[node.node_id] = rect

            unlocked = node.node_id in self.available_nodes
            visited = node.node_id in self.completed_nodes
            is_cur = self.current_node and node.node_id == self.current_node.node_id

            if unlocked:
                pulse = int(math.sin(self.elapsed * 5.2) * 3)
                pygame.draw.circle(screen, GOLD, (node.x, node.y), rad + 6 + pulse, 2)

            fill = colors[node.node_type] if (unlocked or visited or node.node_type == "Boss") else (48, 54, 70)
            border = GOLD if (unlocked or is_cur) else ((120, 128, 148) if visited else (28, 32, 44))
            pygame.draw.circle(screen, fill, (node.x, node.y), rad)
            pygame.draw.circle(screen, border, (node.x, node.y), rad, 3)
            draw_text(screen, symbols[node.node_type], node.x, node.y, 26 if node.node_type == "Boss" else 19, TEXT, center=True, bold=True)

            if visited and not is_cur:
                draw_text(screen, "完", node.x + rad - 2, node.y - rad + 2, 12, GREEN, center=True, bold=True)
            if node.lane == 0 or node.node_type == "Boss":
                draw_text(screen, f"{node.floor + 1}F", 125, node.y, 13, MUTED, center=True)

            if rect.collidepoint(self.mouse_pos):
                hovered_node = node

        # 圖例
        legend = "[戰] 戰鬥   [精] 精英   [?] 事件   [休] 營火   [商] 商店   [寶] 寶箱   [王] Boss"
        draw_text(screen, legend, WIDTH // 2, 725, 14, MUTED, center=True)

        if hovered_node is not None:
            status = "（可前往）" if hovered_node.node_id in self.available_nodes else ("（已探索）" if hovered_node.node_id in self.completed_nodes else "")
            draw_tooltip(
                screen,
                f"第 {hovered_node.floor + 1} 層 · {hovered_node.node_type} {status}",
                node_desc[hovered_node.node_type],
                self.mouse_pos,
                title_color=colors[hovered_node.node_type],
            )

    def draw_reward(self, screen):
        screen.fill(BG)
        draw_text(screen, "戰鬥勝利！", WIDTH // 2, 102, 38, GOLD, center=True, bold=True)
        draw_text(screen, self.message, WIDTH // 2, 144, 16, MUTED, center=True)

        # 上方戰利品按鈕列（金幣 + 遺物 + 藥水）
        loot_y = 175
        loot_items = [("gold", f"已獲得 {self.reward_gold} 金幣")]
        if self.reward_relic:
            loot_items.append(("relic", self.reward_relic))
        if self.reward_potion:
            loot_items.append(("potion", self.reward_potion))

        total_w = len(loot_items) * 280 + (len(loot_items) - 1) * 20
        sx = (WIDTH - total_w) // 2
        for i, (kind, val) in enumerate(loot_items):
            r = pygame.Rect(sx + i * 300, loot_y, 280, 62)
            if kind == "gold":
                draw_panel(screen, r, fill=(44, 40, 26), border=GOLD_DARK)
                draw_text(screen, val, r.centerx, r.centery, 18, GOLD, center=True, bold=True)
            elif kind == "relic":
                self.ui_rects["reward_relic"] = r
                hov = r.collidepoint(self.mouse_pos)
                if self.reward_relic_claimed:
                    draw_panel(screen, r, fill=PANEL, border=PANEL_BORDER)
                    draw_text(screen, f"已領取：{val}", r.centerx, r.centery, 16, MUTED, center=True)
                else:
                    draw_button(screen, f"領取遺物：{val}", r, color=GOLD, text_color=DARK_TEXT, hovered=hov, size=16)
                    if hov:
                        draw_tooltip(screen, val, RELIC_CATALOG[val]["desc"], self.mouse_pos)
            elif kind == "potion":
                self.ui_rects["reward_potion"] = r
                pinfo = POTION_CATALOG[val]
                hov = r.collidepoint(self.mouse_pos)
                if self.reward_potion_claimed:
                    draw_panel(screen, r, fill=PANEL, border=PANEL_BORDER)
                    draw_text(screen, f"已領取：{pinfo['name']}", r.centerx, r.centery, 16, MUTED, center=True)
                else:
                    draw_button(screen, f"領取藥水：{pinfo['name']}", r, color=pinfo["color"], text_color=DARK_TEXT, hovered=hov, size=16)
                    if hov:
                        draw_tooltip(screen, pinfo["name"], pinfo["desc"], self.mouse_pos, title_color=pinfo["color"])

        # 卡牌三選一
        draw_text(screen, "選擇一張卡牌加入牌組（可跳過）" if not self.reward_card_claimed else "卡牌獎勵已領取",
                  WIDTH // 2, 276, 20, TEXT if not self.reward_card_claimed else GREEN, center=True, bold=True)

        card_rects = []
        cw, ch, gap = 210, 285, 36
        start_x = (WIDTH - (len(self.reward_cards) * cw + (len(self.reward_cards) - 1) * gap)) // 2
        for i, card in enumerate(self.reward_cards):
            r = pygame.Rect(start_x + i * (cw + gap), 312, cw, ch)
            card_rects.append(r)
            hov = (not self.reward_card_claimed) and r.collidepoint(self.mouse_pos)
            draw_card_widget(screen, card, r, playable=not self.reward_card_claimed, hovered=hov)
        self.ui_rects["reward_cards"] = card_rects

        cont = pygame.Rect(WIDTH // 2 - 135, 646, 270, 54)
        self.ui_rects["reward_continue"] = cont
        label = "繼續前進" if self.reward_card_claimed else "跳過卡牌並繼續"
        draw_button(screen, label, cont, color=GREEN if self.reward_card_claimed else PANEL_LIGHT,
                    text_color=DARK_TEXT if self.reward_card_claimed else TEXT,
                    hovered=cont.collidepoint(self.mouse_pos), size=19)

    def draw_rest(self, screen):
        screen.fill(BG)
        # 營火火焰視覺
        fx, fy = WIDTH // 2, 205
        flicker = int(math.sin(self.elapsed * 11) * 6)
        pygame.draw.circle(screen, (62, 34, 24), (fx, fy + 10), 75)
        pygame.draw.polygon(screen, ORANGE, [(fx, fy - 48 - flicker), (fx + 34, fy + 20), (fx - 34, fy + 20)])
        pygame.draw.polygon(screen, GOLD, [(fx, fy - 24 + flicker // 2), (fx + 18, fy + 18), (fx - 18, fy + 18)])
        pygame.draw.rect(screen, (112, 72, 46), (fx - 45, fy + 18, 90, 14), border_radius=5)

        draw_text(screen, "休息營火", WIDTH // 2, 108, 36, GOLD, center=True, bold=True)
        draw_text(screen, self.message, WIDTH // 2, 275, 16, MUTED, center=True)

        heal_amt = max(20, int(self.player.max_hp * 0.3))
        r_heal = pygame.Rect(WIDTH // 2 - 260, 325, 520, 74)
        r_upg = pygame.Rect(WIDTH // 2 - 260, 422, 520, 74)
        r_leave = pygame.Rect(WIDTH // 2 - 140, 535, 280, 54)
        self.ui_rects["rest_heal"] = r_heal
        self.ui_rects["rest_upgrade"] = r_upg
        self.ui_rects["rest_leave"] = r_leave

        draw_button(screen, f"營火休息：恢復 {heal_amt} 點生命", r_heal, color=GREEN, hovered=r_heal.collidepoint(self.mouse_pos), size=20)
        draw_button(screen, "鍛造強化：升級牌組中 1 張卡牌", r_upg, color=GOLD, hovered=r_upg.collidepoint(self.mouse_pos), size=20)
        draw_button(screen, "直接離開", r_leave, color=PANEL_LIGHT, text_color=TEXT, hovered=r_leave.collidepoint(self.mouse_pos), size=18)

    def draw_treasure(self, screen):
        screen.fill(BG)
        draw_text(screen, "秘境寶箱", WIDTH // 2, 118, 38, GOLD, center=True, bold=True)
        draw_text(screen, self.message, WIDTH // 2, 168, 17, TEXT if self.treasure_opened else MUTED, center=True)

        # 繪製寶箱
        cx, cy = WIDTH // 2, 340
        chest = pygame.Rect(cx - 105, cy - 60, 210, 125)
        draw_panel(screen, chest, fill=(138, 86, 42) if not self.treasure_opened else (92, 62, 34), border=GOLD, border_width=4, radius=14)
        pygame.draw.line(screen, GOLD, (chest.left, cy - 8), (chest.right, cy - 8), 4)
        pygame.draw.rect(screen, GOLD, (cx - 16, cy - 22, 32, 30), border_radius=5)

        if self.treasure_opened and self.treasure_relic:
            info_rect = pygame.Rect(WIDTH // 2 - 240, 440, 480, 88)
            draw_panel(screen, info_rect, fill=PANEL, border=GOLD)
            draw_text(screen, f"遺物：{self.treasure_relic}", info_rect.centerx, info_rect.y + 26, 20, GOLD, center=True, bold=True)
            draw_text(screen, RELIC_CATALOG[self.treasure_relic]["desc"], info_rect.centerx, info_rect.y + 58, 15, TEXT, center=True)

        btn = pygame.Rect(WIDTH // 2 - 130, 565, 260, 56)
        if not self.treasure_opened:
            self.ui_rects["open_chest"] = btn
            draw_button(screen, "開啟寶箱", btn, color=GOLD, hovered=btn.collidepoint(self.mouse_pos), size=21)
        else:
            self.ui_rects["chest_continue"] = btn
            draw_button(screen, "繼續前進", btn, color=GREEN, hovered=btn.collidepoint(self.mouse_pos), size=20)

    def draw_shop(self, screen):
        screen.fill(BG)
        draw_text(screen, "秘境商店", WIDTH // 2, 92, 34, GOLD, center=True, bold=True)
        draw_text(screen, self.message, WIDTH // 2, 126, 15, MUTED, center=True)

        # 卡牌區（4 張）
        card_rects = []
        cw, ch, gap = 192, 262, 24
        sx = (WIDTH - (len(self.shop_cards) * cw + (len(self.shop_cards) - 1) * gap)) // 2
        for i, (card, price, sold) in enumerate(self.shop_cards):
            r = pygame.Rect(sx + i * (cw + gap), 156, cw, ch)
            card_rects.append(r)
            if sold:
                draw_panel(screen, r, fill=(24, 28, 38), border=PANEL_BORDER)
                draw_text(screen, "已售出", r.centerx, r.centery, 20, MUTED, center=True, bold=True)
            else:
                afford = self.player.gold >= price
                hov = r.collidepoint(self.mouse_pos)
                draw_card_widget(screen, card, r, playable=afford, hovered=hov, price=price)
        self.ui_rects["shop_cards"] = card_rects

        # 下排：遺物（2） + 藥水（2） + 刪牌服務（1）
        relic_rects = []
        potion_rects = []
        y2 = 456
        # 遺物
        for i, (rname, price, sold) in enumerate(self.shop_relics):
            r = pygame.Rect(52 + i * 235, y2, 220, 128)
            relic_rects.append(r)
            hov = r.collidepoint(self.mouse_pos)
            draw_panel(screen, r, fill=PANEL_LIGHT if (hov and not sold) else PANEL,
                       border=GOLD if (not sold and self.player.gold >= price) else PANEL_BORDER)
            if sold:
                draw_text(screen, "已售出", r.centerx, r.centery, 18, MUTED, center=True)
            else:
                draw_text(screen, f"遺物：{rname}", r.centerx, r.y + 22, 16, GOLD, center=True, bold=True)
                draw_wrapped_text(screen, RELIC_CATALOG[rname]["desc"], pygame.Rect(r.x + 12, r.y + 42, r.width - 24, 52), size=13, color=TEXT)
                col = GOLD if self.player.gold >= price else RED
                draw_text(screen, f"{price} 金幣", r.centerx, r.bottom - 18, 15, col, center=True, bold=True)
        self.ui_rects["shop_relics"] = relic_rects

        # 藥水
        for i, (pid, price, sold) in enumerate(self.shop_potions):
            pinfo = POTION_CATALOG[pid]
            r = pygame.Rect(525 + i * 205, y2, 190, 128)
            potion_rects.append(r)
            hov = r.collidepoint(self.mouse_pos)
            draw_panel(screen, r, fill=PANEL_LIGHT if (hov and not sold) else PANEL,
                       border=pinfo["color"] if (not sold and self.player.gold >= price) else PANEL_BORDER)
            if sold:
                draw_text(screen, "已售出", r.centerx, r.centery, 18, MUTED, center=True)
            else:
                draw_text(screen, pinfo["name"], r.centerx, r.y + 22, 16, pinfo["color"], center=True, bold=True)
                draw_wrapped_text(screen, pinfo["desc"], pygame.Rect(r.x + 10, r.y + 42, r.width - 20, 52), size=13, color=TEXT)
                col = GOLD if self.player.gold >= price else RED
                draw_text(screen, f"{price} 金幣", r.centerx, r.bottom - 18, 15, col, center=True, bold=True)
        self.ui_rects["shop_potions"] = potion_rects

        # 移除卡牌服務
        rem = pygame.Rect(940, y2, 210, 128)
        self.ui_rects["shop_remove"] = rem
        hov = rem.collidepoint(self.mouse_pos)
        can_rem = (not self.remove_used_in_shop) and self.player.gold >= self.remove_price and len(self.deck) > 5
        draw_panel(screen, rem, fill=PANEL_LIGHT if (hov and can_rem) else PANEL, border=RED if can_rem else PANEL_BORDER)
        draw_text(screen, "淨化刪牌服務", rem.centerx, rem.y + 24, 17, RED if not self.remove_used_in_shop else MUTED, center=True, bold=True)
        if self.remove_used_in_shop:
            draw_text(screen, "本次已使用", rem.centerx, rem.centery + 12, 15, MUTED, center=True)
        else:
            draw_wrapped_text(screen, "從牌組永久移除 1 張卡牌，精簡牌庫。", pygame.Rect(rem.x + 12, rem.y + 44, rem.width - 24, 46), size=13, color=TEXT)
            draw_text(screen, f"{self.remove_price} 金幣", rem.centerx, rem.bottom - 18, 15, GOLD if can_rem else RED, center=True, bold=True)

        leave = pygame.Rect(WIDTH // 2 - 125, 636, 250, 52)
        self.ui_rects["shop_leave"] = leave
        draw_button(screen, "離開商店", leave, color=GOLD, hovered=leave.collidepoint(self.mouse_pos), size=19)

    def draw_event(self, screen):
        screen.fill(BG)
        card_box = pygame.Rect(160, 108, WIDTH - 320, 165)
        draw_panel(screen, card_box, fill=PANEL, border=GOLD_DARK, radius=16)
        draw_text(screen, self.event_title, card_box.centerx, card_box.y + 38, 32, GOLD, center=True, bold=True)
        draw_wrapped_text(screen, self.event_desc, pygame.Rect(card_box.x + 36, card_box.y + 74, card_box.width - 72, 76), size=17, color=TEXT)

        opt_rects = []
        for i, (label, desc, _, _) in enumerate(self.event_options):
            r = pygame.Rect(240, 315 + i * 108, WIDTH - 480, 86)
            opt_rects.append(r)
            hov = r.collidepoint(self.mouse_pos)
            draw_panel(screen, r, fill=PANEL_LIGHT if hov else PANEL, border=GOLD if hov else PANEL_BORDER, radius=12)
            draw_text(screen, label, r.centerx, r.y + 28, 20, GOLD if hov else TEXT, center=True, bold=True)
            draw_text(screen, desc, r.centerx, r.y + 58, 15, MUTED, center=True)
        self.ui_rects["event_opts"] = opt_rects
        draw_text(screen, self.message, WIDTH // 2, 668, 15, ORANGE, center=True)

    def draw_act_clear(self, screen):
        screen.fill(BG_DEEP)
        draw_text(screen, "第一幕通關！", WIDTH // 2, 128, 44, GOLD, center=True, bold=True)
        draw_text(screen, "選擇一件強大的 Boss 遺物，恢復 65% 生命並進入第二幕「虛空聖殿」",
                  WIDTH // 2, 182, 18, TEXT, center=True)

        rects = []
        w, h, gap = 290, 260, 34
        sx = (WIDTH - (len(self.boss_relic_choices) * w + max(0, len(self.boss_relic_choices) - 1) * gap)) // 2
        for i, rname in enumerate(self.boss_relic_choices):
            r = pygame.Rect(sx + i * (w + gap), 255, w, h)
            rects.append(r)
            hov = r.collidepoint(self.mouse_pos)
            rinfo = RELIC_CATALOG[rname]
            draw_panel(screen, r, fill=PANEL_LIGHT if hov else PANEL, border=GOLD if hov else rinfo["color"], border_width=3, radius=14)
            draw_relic_icon(screen, rname, pygame.Rect(r.centerx - 32, r.y + 28, 64, 64), color=rinfo["color"], hovered=hov)
            draw_text(screen, rname, r.centerx, r.y + 122, 22, GOLD, center=True, bold=True)
            draw_wrapped_text(screen, rinfo["desc"], pygame.Rect(r.x + 22, r.y + 152, r.width - 44, 84), size=15, color=TEXT)
        self.ui_rects["boss_relics"] = rects

    def draw_relics_page(self, screen):
        screen.fill(BG)
        draw_text(screen, "遺物收藏", WIDTH // 2, 102, 34, GOLD, center=True, bold=True)
        draw_text(screen, f"目前共持有 {len(self.player.relics)} 件遺物", WIDTH // 2, 140, 16, MUTED, center=True)

        if not self.player.relics:
            draw_text(screen, "尚未持有任何遺物。", WIDTH // 2, 330, 20, MUTED, center=True)
        else:
            cols = 2
            w, h, gx, gy = 480, 96, 36, 18
            sx = (WIDTH - (cols * w + gx)) // 2
            for i, rname in enumerate(self.player.relics[:10]):
                col, row = i % cols, i // cols
                r = pygame.Rect(sx + col * (w + gx), 174 + row * (h + gy), w, h)
                rinfo = RELIC_CATALOG.get(rname, {"desc": "", "color": GOLD, "tier": ""})
                draw_panel(screen, r, fill=PANEL, border=rinfo["color"], radius=12)
                draw_relic_icon(screen, rname, pygame.Rect(r.x + 16, r.y + 20, 54, 54), color=rinfo["color"])
                draw_text(screen, f"{rname}（{rinfo.get('tier', '')}）", r.x + 86, r.y + 18, 19, GOLD, bold=True)
                draw_wrapped_text(screen, rinfo["desc"], pygame.Rect(r.x + 86, r.y + 46, r.width - 102, 42), size=14, color=TEXT, center=False)

        back = pygame.Rect(WIDTH // 2 - 120, 668, 240, 52)
        self.ui_rects["relic_back"] = back
        draw_button(screen, "返回", back, color=GOLD, hovered=back.collidepoint(self.mouse_pos), size=19)

    def draw_deck_overlay(self, screen):
        overlay = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        overlay.fill((8, 10, 18, 228))
        screen.blit(overlay, (0, 0))

        titles = {
            "view": f"我的牌組（共 {len(self.deck)} 張）",
            "upgrade": "鍛造強化：選擇要升級的卡牌（懸停可預覽強化效果）",
            "remove": "淨化牌組：選擇要永久移除的卡牌",
            "duplicate": "虛空魔鏡：選擇要複製的卡牌",
        }
        draw_text(screen, titles.get(self.deck_mode, "牌組"), WIDTH // 2, 48, 26, GOLD, center=True, bold=True)

        items = self._deck_filtered_items()
        per_page = 12
        max_page = max(0, (len(items) - 1) // per_page)
        self.deck_page = min(self.deck_page, max_page)
        page_items = items[self.deck_page * per_page : (self.deck_page + 1) * per_page]

        cols = 6
        cw, ch, gx, gy = 162, 232, 20, 22
        sx = (WIDTH - (cols * cw + (cols - 1) * gx)) // 2
        card_hits = []
        hovered_card = None

        for idx_on_page, (deck_idx, card) in enumerate(page_items):
            col, row = idx_on_page % cols, idx_on_page // cols
            r = pygame.Rect(sx + col * (cw + gx), 92 + row * (ch + gy), cw, ch)
            hov = r.collidepoint(self.mouse_pos)
            draw_card_widget(screen, card, r, playable=True, hovered=hov)
            card_hits.append((deck_idx, r))
            if hov:
                hovered_card = card
        self.ui_rects["deck_cards"] = card_hits

        # 翻頁與關閉按鈕
        btn_y = 672
        if max_page > 0:
            p_prev = pygame.Rect(WIDTH // 2 - 260, btn_y, 110, 44)
            p_next = pygame.Rect(WIDTH // 2 + 150, btn_y, 110, 44)
            self.ui_rects["deck_prev"] = p_prev
            self.ui_rects["deck_next"] = p_next
            draw_button(screen, "上一頁", p_prev, color=PANEL_LIGHT, text_color=TEXT,
                        hovered=p_prev.collidepoint(self.mouse_pos), disabled=(self.deck_page == 0), size=15)
            draw_button(screen, "下一頁", p_next, color=PANEL_LIGHT, text_color=TEXT,
                        hovered=p_next.collidepoint(self.mouse_pos), disabled=(self.deck_page >= max_page), size=15)
            draw_text(screen, f"第 {self.deck_page + 1} / {max_page + 1} 頁（支援滾輪）", WIDTH // 2, btn_y - 22, 14, MUTED, center=True)

        close_btn = pygame.Rect(WIDTH // 2 - 110, btn_y, 220, 46)
        self.ui_rects["deck_close"] = close_btn
        draw_button(screen, "關閉 (ESC)" if self.deck_mode == "view" else "取消", close_btn,
                    color=GOLD, hovered=close_btn.collidepoint(self.mouse_pos), size=17)

        # 升級模式：懸停預覽強化後數值
        if self.deck_mode == "upgrade" and hovered_card is not None:
            upgraded = hovered_card.preview_upgraded()
            draw_tooltip(
                screen,
                f"升級預覽：{upgraded.name}（費用 {upgraded.cost}）",
                upgraded.get_description(),
                self.mouse_pos,
                title_color=GREEN,
            )

    def draw_end_screen(self, screen):
        screen.fill(BG_DEEP)
        won = self.screen_state == "victory"
        title = "征服尖塔！冒險勝利！" if won else "冒險失敗"
        sub = "你擊敗了虛空龍皇，成為真正的尖塔征服者！" if won else "你在黑暗中倒下了，但每一次嘗試都會更強大。"

        draw_text(screen, title, WIDTH // 2, 155, 52, GOLD if won else RED, center=True, bold=True)
        draw_text(screen, sub, WIDTH // 2, 222, 20, TEXT, center=True)

        report = pygame.Rect(WIDTH // 2 - 280, 280, 560, 210)
        draw_panel(screen, report, fill=PANEL, border=GOLD if won else RED_DARK, radius=16)
        draw_text(screen, "本次冒險戰報", report.centerx, report.y + 30, 22, GOLD, center=True, bold=True)
        floor_num = (self.current_node.floor + 1) if self.current_node else 1
        rows = [
            f"抵達進度：第 {self.act} 幕 · 第 {floor_num} 層",
            f"擊敗敵人數：{self.enemies_defeated} 名",
            f"最終牌組：{len(self.deck)} 張（其中 {sum(1 for c in self.deck if c.upgraded)} 張已升級）",
            f"收集遺物：{len(self.player.relics)} 件　｜　剩餘金幣：{self.player.gold}",
        ]
        for i, line in enumerate(rows):
            draw_text(screen, line, report.centerx, report.y + 76 + i * 32, 17, TEXT, center=True)

        b1 = pygame.Rect(WIDTH // 2 - 245, 540, 225, 58)
        b2 = pygame.Rect(WIDTH // 2 + 20, 540, 225, 58)
        self.ui_rects["restart"] = b1
        self.ui_rects["to_menu"] = b2
        draw_button(screen, "再來一局", b1, color=GOLD, hovered=b1.collidepoint(self.mouse_pos), size=20)
        draw_button(screen, "返回主選單", b2, color=PANEL_LIGHT, text_color=TEXT, hovered=b2.collidepoint(self.mouse_pos), size=19)
