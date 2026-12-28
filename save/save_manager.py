import json
from game.config import EMPTY, DEFAULT_SIDE_PRIORITY
from game.state import Cell


class SaveManager:
    def __init__(self, state):
        self.state = state

    def save(self, path, manager=None):
        data = {
            "grid_w": self.state.grid_w,
            "grid_h": self.state.grid_h,
            "cells": [],
            "bus_stops": [list(s) for s in (manager.bus_stops if manager else [])],
        }
        for x, y, c in self.state.cells():
            if c.kind == EMPTY:
                continue
            item = {"x": x, "y": y, "kind": c.kind}
            if c.building_type:
                item["building_type"] = c.building_type
            if c.one_way:
                item["one_way"] = c.one_way
            if c.side_priorities and any(
                c.side_priorities.get(s, DEFAULT_SIDE_PRIORITY) != DEFAULT_SIDE_PRIORITY
                for s in ('N', 'E', 'S', 'W')
            ):
                item["side_priorities"] = dict(c.side_priorities)
            if c.traffic_light:
                item["traffic_light"] = True
                item["light_mode"] = c.light_mode or 'auto'
                item["light_ns_time"] = c.light_ns_time
                item["light_ew_time"] = c.light_ew_time
                item["light_phase"] = c.light_phase
            if c.sign:
                item["sign"] = c.sign
            if c.bus_stop:
                item["bus_stop"] = True
            data["cells"].append(item)
        try:
            with open(path, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=1)
            return True
        except OSError:
            return False

    def load(self, path, manager=None):
        try:
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
        except (OSError, ValueError):
            return False

        self.state.grid = [[Cell() for _ in range(self.state.grid_w)]
                           for _ in range(self.state.grid_h)]
        self.state.building_contrast = {
            'residential': 1.0,
            'office': 1.0,
            'commercial': 1.0,
        }

        for item in data.get("cells", []):
            x, y = item["x"], item["y"]
            if not self.state.in_bounds(x, y):
                continue
            c = self.state.grid[y][x]
            c.kind = item.get("kind", EMPTY)
            c.building_type = item.get("building_type")
            c.one_way = item.get("one_way")
            sp = item.get("side_priorities")
            if isinstance(sp, dict):
                for s in ('N', 'E', 'S', 'W'):
                    c.side_priorities[s] = int(sp.get(s, DEFAULT_SIDE_PRIORITY))
            else:
                c.side_priorities = {'N': DEFAULT_SIDE_PRIORITY,
                                     'E': DEFAULT_SIDE_PRIORITY,
                                     'S': DEFAULT_SIDE_PRIORITY,
                                     'W': DEFAULT_SIDE_PRIORITY}
            c.traffic_light = bool(item.get("traffic_light"))
            c.light_mode = item.get("light_mode") or ('auto' if c.traffic_light else None)
            c.light_ns_time = float(item.get("light_ns_time", 10.0))
            c.light_ew_time = float(item.get("light_ew_time", 10.0))
            c.light_phase = int(item.get("light_phase", 0))
            c.light_timer = 0.0
            c.sign = item.get("sign")
            c.bus_stop = bool(item.get("bus_stop"))

        if manager is not None:
            manager.bus_stops = [tuple(s) for s in data.get("bus_stops", [])]
            manager.cars.clear()
            manager.spawn_timer = 0.0
            manager.bus_spawn_timer = 0.0

        self.state.rebuild_graph()
        if manager is not None:
            # Сбрасывает кэш кластеров и пересчитывает состояние трафика
            manager.on_graph_changed()
        return True
