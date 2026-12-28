import random
from game.config import (CELL_SIZE, SPAWN_INTERVAL, MAX_CARS,
                         MAX_CARS_LIMIT, LIGHT_PHASE_TIME, ROAD, LANE_OFFSET)
try:
    from game.config import BUILDING_AREA_EXPONENT
except ImportError:
    BUILDING_AREA_EXPONENT = 1.3
try:
    from game.config import MAX_BUSES_ON_ROUTE
except ImportError:
    MAX_BUSES_ON_ROUTE = 20
from traffic.car import Car

TRIP_WEIGHTS = {
    ('residential', 'office'): 9,
    ('residential', 'commercial'): 3,
    ('office', 'residential'): 9,
    ('commercial', 'residential'): 3,
    ('office', 'commercial'): 1,
    ('commercial', 'office'): 1,
}


class TrafficManager:
    def __init__(self, state):
        self.state = state
        self.cars = []
        self.spawn_timer = 0.0
        self.light_phase = 0
        self.light_timer = 0.0
        self.bus_stops = []
        self.max_cars = MAX_CARS
        self.bus_interval = 12.0
        self.bus_spawn_timer = 0.0
        self._clusters_cache = None
        self._clusters_dirty = True
        self._light_cells = None

    def _get_clusters(self):
        if self._clusters_dirty or self._clusters_cache is None:
            self._clusters_cache = self.state.building_clusters()
            self._clusters_dirty = False
        return self._clusters_cache

    def _count_buses(self):
        return sum(1 for c in self.cars if c.is_bus and not c.done)

    def invalidate_lights(self):
        self._light_cells = None

    def _rebuild_light_cells(self):
        lights = []
        for _, _, c in self.state.cells():
            if c.kind == ROAD and c.traffic_light and c.light_mode in (None, 'auto'):
                lights.append(c)
        self._light_cells = lights

    def is_light_green(self, direction, cell=None):
        if cell is not None and getattr(cell, 'traffic_light', False):
            if cell.light_mode == 'ns':
                return direction == 'ns'
            if cell.light_mode == 'ew':
                return direction == 'ew'
            if direction == 'ns':
                return cell.light_phase == 0
            return cell.light_phase == 1
        if direction == 'ns':
            return self.light_phase == 0
        return self.light_phase == 1

    def change_bus_interval(self, delta):
        self.bus_interval = max(2.0, min(120.0, self.bus_interval + delta))

    def set_max_cars(self, value):
        value = max(0, min(MAX_CARS_LIMIT, int(value)))
        self.max_cars = value
        if value == 0:
            self.cars.clear()
        elif len(self.cars) > value:
            excess = len(self.cars) - value
            kept = []
            for car in self.cars:
                if excess > 0 and not car.selected and not car.is_bus:
                    excess -= 1
                    continue
                kept.append(car)
            self.cars = kept[:value]

    def update(self, dt):
        self.light_timer += dt
        if self.light_timer >= LIGHT_PHASE_TIME:
            self.light_timer = 0.0
            self.light_phase = 1 - self.light_phase

        # Обновляем только кэшированные автоматические светофоры
        if self._light_cells is None:
            self._rebuild_light_cells()
        for c in self._light_cells:
            if c.kind == ROAD and c.traffic_light and c.light_mode in (None, 'auto'):
                c.light_timer += dt
                dur = c.light_ns_time if c.light_phase == 0 else c.light_ew_time
                if c.light_timer >= dur:
                    c.light_timer -= dur
                    c.light_phase = 1 - c.light_phase

        # Автобусы: спавним строго по таймеру, независимо от маршрута
        if len(self.bus_stops) >= 2:
            self.bus_spawn_timer += dt
            if self.bus_spawn_timer >= self.bus_interval:
                self.bus_spawn_timer = 0.0
                if self._count_buses() < MAX_BUSES_ON_ROUTE:
                    bus = self._make_bus()
                    if bus:
                        self.cars.append(bus)
        else:
            self.bus_spawn_timer = 0.0

        if self.max_cars > 0 and len(self.cars) < self.max_cars:
            self.spawn_timer += dt
            interval = max(0.15, min(2.0,
                            SPAWN_INTERVAL * (60.0 / max(20, self.max_cars))))
            if self.spawn_timer >= interval:
                self.spawn_timer = 0.0
                self._spawn_random_car()

        for car in self.cars:
            car.update(dt, self)
        self.cars = [c for c in self.cars if not c.done]

    @staticmethod
    def _weighted_choice(items):
        total = sum(w for _, w in items)
        if total <= 0:
            return None
        r = random.uniform(0, total)
        acc = 0.0
        for item, w in items:
            acc += w
            if r <= acc:
                return item
        return items[-1][0]

    @staticmethod
    def _spawn_position(path):
        cx, cy = path[0]
        if len(path) > 1:
            nx, ny = path[1]
            dx, dy = nx - cx, ny - cy
            return ((cx + 0.5) * CELL_SIZE - dy * LANE_OFFSET,
                    (cy + 0.5) * CELL_SIZE + dx * LANE_OFFSET)
        return ((cx + 0.5) * CELL_SIZE, (cy + 0.5) * CELL_SIZE)

    def _spawn_is_free(self, x, y, min_dist=None):
        if min_dist is None:
            min_dist = CELL_SIZE * 1.1
        md2 = min_dist * min_dist
        for car in self.cars:
            if (car.x - x) ** 2 + (car.y - y) ** 2 < md2:
                return False
        return True

    def _path_start_clear(self, path):
        if len(path) < 2:
            return False
        for k in (0, 1):
            idx = min(k, len(path) - 1)
            cx, cy = path[idx]
            if idx == 0 and len(path) > 1:
                nx, ny = path[1]
                dx, dy = nx - cx, ny - cy
                px = (cx + 0.5) * CELL_SIZE - dy * LANE_OFFSET
                py = (cy + 0.5) * CELL_SIZE + dx * LANE_OFFSET
            else:
                px = (cx + 0.5) * CELL_SIZE
                py = (cy + 0.5) * CELL_SIZE
            if not self._spawn_is_free(px, py):
                return False
        return True

    def _nearest_road_for_cluster(self, cluster, radius=4):
        best = None
        best_d = 1e9
        for (cx, cy) in cluster['cells']:
            r = self._nearest_road(cx, cy, radius)
            if r is None:
                continue
            d = abs(r[0] - cx) + abs(r[1] - cy)
            if d < best_d:
                best_d, best = d, r
        return best

    def _spawn_random_car(self):
        clusters = self._get_clusters()
        if len(clusters) < 2:
            return
        trips = []
        for i, origin in enumerate(clusters):
            for j, dest in enumerate(clusters):
                if i == j:
                    continue
                base = TRIP_WEIGHTS.get((origin['type'], dest['type']), 0)
                if base <= 0:
                    continue
                w = (base
                     * (origin['area'] ** BUILDING_AREA_EXPONENT)
                     * (dest['area'] ** BUILDING_AREA_EXPONENT))
                trips.append(((origin, dest), w))
        if not trips:
            for i in range(len(clusters)):
                for j in range(len(clusters)):
                    if i != j:
                        w = ((clusters[i]['area'] ** BUILDING_AREA_EXPONENT)
                             * (clusters[j]['area'] ** BUILDING_AREA_EXPONENT))
                        trips.append(((clusters[i], clusters[j]), w))
        if not trips:
            return

        for _ in range(12):
            pair = self._weighted_choice(trips)
            if pair is None:
                return
            origin, dest = pair
            hroad = self._nearest_road_for_cluster(origin)
            droad = self._nearest_road_for_cluster(dest)
            if not hroad or not droad or hroad == droad:
                continue
            path = self.state.graph.astar(hroad, droad)
            if not path or len(path) < 2:
                continue
            if not self._path_start_clear(path):
                continue
            self.cars.append(Car(path, dest=dest['center'], dest_road=droad))
            return

    def _nearest_road(self, cx, cy, radius=3):
        best, best_d = None, 1e9
        for dx in range(-radius, radius + 1):
            for dy in range(-radius, radius + 1):
                nx, ny = cx + dx, cy + dy
                if not self.state.in_bounds(nx, ny):
                    continue
                if self.state.grid[ny][nx].kind == ROAD:
                    d = abs(dx) + abs(dy)
                    if d < best_d:
                        best_d, best = d, (nx, ny)
        return best

    def _on_bus_stops_changed(self):
        self.bus_spawn_timer = 0.0
        for car in self.cars:
            if car.is_bus:
                car.done = True

    def add_bus_stop(self, cx, cy):
        if (cx, cy) not in self.bus_stops:
            self.bus_stops.append((cx, cy))
            self._on_bus_stops_changed()

    def remove_bus_stop(self, cx, cy):
        if (cx, cy) in self.bus_stops:
            self.bus_stops.remove((cx, cy))
            self._on_bus_stops_changed()

    def _make_bus(self):
        if len(self.bus_stops) < 2:
            return None
        stops = list(self.bus_stops)
        route = []
        for i in range(len(stops) - 1):
            sub = self.state.graph.astar(stops[i], stops[i + 1])
            if not sub:
                return None
            route.extend(sub if not route else sub[1:])
        sub = self.state.graph.astar(stops[-1], stops[0])
        if not sub:
            return None
        route.extend(sub[1:])
        if len(route) < 2:
            return None
        bus = Car(route, is_bus=True)
        bus.bus_stops = stops
        return bus

    def spawn_bus(self):
        if self._count_buses() >= MAX_BUSES_ON_ROUTE:
            return
        bus = self._make_bus()
        if bus:
            self.cars.append(bus)

    def _path_valid(self, path, path_index):
        if not path:
            return False
        start_idx = max(0, path_index - 1)
        for i in range(start_idx, len(path)):
            cx, cy = path[i]
            cell = self.state.get(cx, cy)
            if cell is None or cell.kind != ROAD:
                return False
            if i > start_idx:
                px, py = path[i - 1]
                neighbors = [nb for nb, _, _ in self.state.graph.nodes.get((px, py), [])]
                if (cx, cy) not in neighbors:
                    return False
        return True

    def on_graph_changed(self):
        self._clusters_dirty = True
        self._light_cells = None
        for car in list(self.cars):
            if car.is_bus:
                if not self._path_valid(car.path, car.path_index):
                    car.done = True
                continue
            if not self._path_valid(car.path, car.path_index):
                if not car.try_reroute(self):
                    car.done = True
        self.cars = [c for c in self.cars if not c.done]