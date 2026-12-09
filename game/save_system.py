import json
import os

SAVE_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "save_data.json")


def _load_root():
    if not os.path.exists(SAVE_PATH):
        return {"stats": {"runs": 0, "wins": 0, "best_act": 1, "best_floor": 0, "enemies_defeated": 0}, "active_run": None}
    try:
        with open(SAVE_PATH, "r", encoding="utf-8") as f:
            data = json.load(f)
        if not isinstance(data, dict):
            raise ValueError("Invalid save format")
        data.setdefault("stats", {"runs": 0, "wins": 0, "best_act": 1, "best_floor": 0, "enemies_defeated": 0})
        data.setdefault("active_run", None)
        return data
    except Exception:
        return {"stats": {"runs": 0, "wins": 0, "best_act": 1, "best_floor": 0, "enemies_defeated": 0}, "active_run": None}


def _save_root(data):
    try:
        with open(SAVE_PATH, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
    except Exception:
        pass


def load_stats():
    return _load_root()["stats"]


def has_active_save():
    return _load_root().get("active_run") is not None


def load_active_run():
    return _load_root().get("active_run")


def save_active_run(run_dict):
    root = _load_root()
    root["active_run"] = run_dict
    _save_root(root)


def clear_active_run():
    root = _load_root()
    root["active_run"] = None
    _save_root(root)


def record_run_end(won, act, floor, enemies_defeated):
    root = _load_root()
    stats = root["stats"]
    stats["runs"] = stats.get("runs", 0) + 1
    if won:
        stats["wins"] = stats.get("wins", 0) + 1
    if act > stats.get("best_act", 1) or (act == stats.get("best_act", 1) and floor > stats.get("best_floor", 0)):
        stats["best_act"] = act
        stats["best_floor"] = floor
    stats["enemies_defeated"] = stats.get("enemies_defeated", 0) + enemies_defeated
    root["active_run"] = None
    _save_root(root)
