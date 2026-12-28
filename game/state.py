from game.config import EMPTY, ROAD, BUILDING, GRID_W, GRID_H, DEFAULT_SIDE_PRIORITY
from traffic.graph import RoadGraph


class Cell:
    def __init__(self):
        self.kind = EMPTY
        self.building_type = None
        self.one_way = None
        self.side_priorities = {
            'N': DEFAULT_SIDE_PRIORITY,
            'E': DEFAULT_SIDE_PRIORITY,
            'S': DEFAULT_SIDE_PRIORITY,
            'W': DEFAULT_SIDE_PRIORITY,
        }
        self.traffic_light = False
        self.light_mode = None
        self.light_ns_time = 10.0
        self.light_ew_time = 10.0
        self.light_phase = 0
        self.light_timer = 0.0
        self.sign = None
        self.bus_stop = False


class GameState:
    def __init__(self):
        self.grid_w = GRID_W
        self.grid_h = GRID_H
        self.grid = [[Cell() for _ in range(self.grid_w)] for _ in range(self.grid_h)]
        self.graph = RoadGraph(self)
        self.building_contrast = {
            'residential': 1.0,
            'office': 1.0,
            'commercial': 1.0,
        }

    def in_bounds(self, cx, cy):
        return 0 <= cx < self.grid_w and 0 <= cy < self.grid_h

    def get(self, cx, cy):
        if self.in_bounds(cx, cy):
            return self.grid[cy][cx]
        return None

    def cells(self):
        for y in range(self.grid_h):
            for x in range(self.grid_w):
                yield x, y, self.grid[y][x]

    def buildings(self):
        return [(x, y) for x, y, c in self.cells() if c.kind == BUILDING]

    def building_clusters(self):
        visited = set()
        clusters = []
        for x, y, c in self.cells():
            if c.kind != BUILDING or (x, y) in visited:
                continue
            btype = c.building_type or 'residential'
            stack = [(x, y)]
            visited.add((x, y))
            cells = []
            while stack:
                cx, cy = stack.pop()
                cells.append((cx, cy))
                for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    nx, ny = cx + dx, cy + dy
                    if not self.in_bounds(nx, ny) or (nx, ny) in visited:
                        continue
                    nc = self.grid[ny][nx]
                    if nc.kind == BUILDING and (nc.building_type or 'residential') == btype:
                        visited.add((nx, ny))
                        stack.append((nx, ny))
            if not cells:
                continue
            center = (sum(p[0] for p in cells) / len(cells),
                      sum(p[1] for p in cells) / len(cells))
            clusters.append({
                'cells': cells,
                'type': btype,
                'area': len(cells),
                'center': center,
            })
        return clusters

    def rebuild_graph(self):
        self.graph.build()

    def clear(self):
        self.grid = [[Cell() for _ in range(self.grid_w)] for _ in range(self.grid_h)]
        self.rebuild_graph()