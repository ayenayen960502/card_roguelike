from dataclasses import dataclass, field
import random
from .settings import WIDTH


NODE_WEIGHTS_EARLY = [
    ("戰鬥", 45),
    ("事件", 25),
    ("商店", 15),
    ("休息", 15),
]

NODE_WEIGHTS_MID = [
    ("戰鬥", 35),
    ("精英", 20),
    ("事件", 20),
    ("商店", 12),
    ("休息", 13),
]


def _weighted_choice(pairs):
    total = sum(w for _, w in pairs)
    r = random.uniform(0, total)
    upto = 0
    for item, w in pairs:
        upto += w
        if r <= upto:
            return item
    return pairs[0][0]


@dataclass
class MapNode:
    node_id: int
    floor: int
    lane: int
    node_type: str
    next_nodes: list = field(default_factory=list)
    x: int = 0
    y: int = 0

    def to_dict(self):
        return {
            "node_id": self.node_id,
            "floor": self.floor,
            "lane": self.lane,
            "node_type": self.node_type,
            "next_nodes": list(self.next_nodes),
            "x": self.x,
            "y": self.y,
        }

    @staticmethod
    def from_dict(d):
        return MapNode(
            node_id=d["node_id"],
            floor=d["floor"],
            lane=d["lane"],
            node_type=d["node_type"],
            next_nodes=list(d["next_nodes"]),
            x=d["x"],
            y=d["y"],
        )


class AdventureMap:
    """10 層分支地圖：0~8 層為 4 道分支，第 9 層收斂為單一 Boss 節點。"""

    def __init__(self, floors=10, lanes=4, generate=True):
        self.floors = floors
        self.lanes = lanes
        self.nodes = []
        self.by_id = {}
        if generate:
            self._generate()

    def _generate(self):
        node_id = 0
        grid = {}  # (floor, lane) -> node_id

        for floor in range(self.floors - 1):
            for lane in range(self.lanes):
                if floor == 0:
                    node_type = "戰鬥"
                elif floor == 4:
                    # 中段寶藏／休整層
                    node_type = "寶箱" if lane in (1, 2) else random.choice(["商店", "事件"])
                elif floor == self.floors - 2:
                    # Boss 前一層全部是休息營火
                    node_type = "休息"
                elif floor <= 2:
                    node_type = _weighted_choice(NODE_WEIGHTS_EARLY)
                else:
                    node_type = _weighted_choice(NODE_WEIGHTS_MID)

                node = MapNode(node_id, floor, lane, node_type, [])
                self.nodes.append(node)
                self.by_id[node_id] = node
                grid[(floor, lane)] = node_id
                node_id += 1

        # 頂層單一 Boss 節點
        boss_id = node_id
        boss_node = MapNode(boss_id, self.floors - 1, self.lanes // 2, "Boss", [])
        self.nodes.append(boss_node)
        self.by_id[boss_id] = boss_node

        # 連接 0 ~ floors-3 到下一層（避免連線大幅交叉）
        for floor in range(self.floors - 2):
            for lane in range(self.lanes):
                src = self.by_id[grid[(floor, lane)]]
                options = [lane]
                if lane > 0:
                    options.append(lane - 1)
                if lane < self.lanes - 1:
                    options.append(lane + 1)
                k = random.randint(1, min(2, len(options)))
                chosen_lanes = sorted(random.sample(options, k=k))
                src.next_nodes = [grid[(floor + 1, nl)] for nl in chosen_lanes]

            # 確保下一層每個節點至少有一條入邊（不會出現孤立節點）
            for lane in range(self.lanes):
                target_id = grid[(floor + 1, lane)]
                has_incoming = any(
                    target_id in self.by_id[grid[(floor, sl)]].next_nodes
                    for sl in range(self.lanes)
                )
                if not has_incoming:
                    self.by_id[grid[(floor, lane)]].next_nodes.append(target_id)

        # 倒數第二層（營火層）全部收斂至頂層 Boss
        for lane in range(self.lanes):
            self.by_id[grid[(self.floors - 2, lane)]].next_nodes = [boss_id]

        # 計算畫面座標（左右微幅偏移讓路徑更自然）
        lane_span = 220
        start_x = (WIDTH - (self.lanes - 1) * lane_span) // 2
        top_y = 172
        bottom_y = 672
        step_y = (bottom_y - top_y) / (self.floors - 1)

        for node in self.nodes:
            if node.node_type == "Boss":
                node.x = WIDTH // 2
                node.y = int(top_y)
            else:
                jitter = random.randint(-16, 16) if 0 < node.floor < self.floors - 2 else 0
                node.x = int(start_x + node.lane * lane_span + jitter)
                node.y = int(bottom_y - node.floor * step_y)

    def available_from(self, current_id):
        if current_id is None:
            return [n for n in self.nodes if n.floor == 0]
        current = self.by_id[current_id]
        return [self.by_id[nid] for nid in current.next_nodes]

    def get(self, node_id):
        return self.by_id[node_id]

    def to_dict(self):
        return {
            "floors": self.floors,
            "lanes": self.lanes,
            "nodes": [n.to_dict() for n in self.nodes],
        }

    @staticmethod
    def from_dict(d):
        m = AdventureMap(floors=d["floors"], lanes=d["lanes"], generate=False)
        for nd in d["nodes"]:
            node = MapNode.from_dict(nd)
            m.nodes.append(node)
            m.by_id[node.node_id] = node
        return m
