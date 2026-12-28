import heapq
from game.config import ROAD, DEFAULT_SIDE_PRIORITY

OPPOSITE = {'ew': 'we', 'we': 'ew', 'ns': 'sn', 'sn': 'ns'}
ENTRY_SIDE = {'ew': 'W', 'we': 'E', 'ns': 'N', 'sn': 'S'}
PRIORITY_COST = {1: 0.6, 2: 1.0, 3: 1.7, 4: 3.0}
MIN_COST = min(PRIORITY_COST.values())


class RoadGraph:
    def __init__(self, state):
        self.state = state
        self.nodes = {}

    def build(self):
        self.nodes = {}
        st = self.state
        for x, y, c in st.cells():
            if c.kind != ROAD:
                continue
            neighbors = []
            for dx, dy, dir_name in ((1, 0, 'ew'), (-1, 0, 'we'),
                                     (0, 1, 'ns'), (0, -1, 'sn')):
                nx, ny = x + dx, y + dy
                if not st.in_bounds(nx, ny):
                    continue
                nc = st.grid[ny][nx]
                if nc.kind != ROAD:
                    continue
                if c.one_way and c.one_way != dir_name:
                    continue
                if nc.one_way and dir_name == OPPOSITE[nc.one_way]:
                    continue
                if nc.sign == 'no_entry':
                    continue
                side = ENTRY_SIDE[dir_name]
                p = nc.side_priorities.get(side, DEFAULT_SIDE_PRIORITY)
                cost = PRIORITY_COST.get(p, 1.0)
                neighbors.append(((nx, ny), cost, dir_name))
            self.nodes[(x, y)] = neighbors

    def astar(self, start, goal):
        if start not in self.nodes or goal not in self.nodes:
            return None
        open_set = [(0.0, start)]
        came_from = {}
        g_score = {start: 0.0}
        closed = set()
        while open_set:
            _, cur = heapq.heappop(open_set)
            if cur == goal:
                return self._reconstruct(came_from, cur)
            if cur in closed:
                continue
            closed.add(cur)
            for nb, cost, _ in self.nodes.get(cur, []):
                tent = g_score[cur] + cost
                if tent < g_score.get(nb, 1e18):
                    came_from[nb] = cur
                    g_score[nb] = tent
                    f = tent + self._h(nb, goal)
                    heapq.heappush(open_set, (f, nb))
        return None

    @staticmethod
    def _h(a, b):
        return MIN_COST * (abs(a[0] - b[0]) + abs(a[1] - b[1]))

    @staticmethod
    def _reconstruct(came_from, cur):
        path = [cur]
        while cur in came_from:
            cur = came_from[cur]
            path.append(cur)
        path.reverse()
        return path