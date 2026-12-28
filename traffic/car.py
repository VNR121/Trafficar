import math
import random
import colorsys
from game.config import (CELL_SIZE, CAR_SPEED, BUS_SPEED, CAR_ACCEL,
                         CAR_SPACING, BUS_STOP_TIME, LANE_OFFSET,
                         STOP_LINE_FACTOR, STUCK_REROUTE_TIME,
                         STUCK_REMOVE_TIME, ROAD, DEFAULT_SIDE_PRIORITY,
                         BUS_COLOR)
try:
    from game.config import STOP_SIGN_PAUSE
except ImportError:
    STOP_SIGN_PAUSE = 1.5


class Car:
    _next_id = 1

    def __init__(self, path, is_bus=False, dest=None, dest_road=None):
        if not path:
            raise ValueError("path must not be empty")
        self.id = Car._next_id
        Car._next_id += 1

        self.path = path
        self.path_index = 1 if len(path) > 1 else 0
        self.speed = 0.0
        self.max_speed = BUS_SPEED if is_bus else CAR_SPEED
        self.is_bus = is_bus
        self.dest = dest
        self.dest_road = dest_road
        self.done = False
        self.selected = False
        self.angle = 0.0
        self.bus_stops = None
        self.bus_stop_timer = 0.0
        self.wait_at_stop_index = -1
        self.stuck_timer = 0.0
        self.total_stuck_timer = 0.0
        self.stop_sign_cell = None
        self.stop_pause_timer = 0.0
        self._waiting_check_timer = 0.0
        self._waiting = False
        self.stop_pause_timer = 0.0

        if is_bus:
            self.color = BUS_COLOR
        else:
            h = random.random()
            s = random.uniform(0.25, 0.65)
            v = random.uniform(0.75, 0.95)
            r, g, b = colorsys.hsv_to_rgb(h, s, v)
            self.color = (int(r * 255), int(g * 255), int(b * 255))

        cx, cy = path[0]
        if len(path) > 1:
            nx, ny = path[1]
            dx, dy = nx - cx, ny - cy
            self.x = (cx + 0.5) * CELL_SIZE - dy * LANE_OFFSET + random.uniform(-1.5, 1.5)
            self.y = (cy + 0.5) * CELL_SIZE + dx * LANE_OFFSET + random.uniform(-1.5, 1.5)
        else:
            self.x = (cx + 0.5) * CELL_SIZE
            self.y = (cy + 0.5) * CELL_SIZE

    def current_cell(self):
        return self.path[min(self.path_index, len(self.path) - 1)]

    def previous_cell(self):
        return self.path[max(0, self.path_index - 1)]

    def target_world(self):
        cx, cy = self.current_cell()
        center_x = (cx + 0.5) * CELL_SIZE
        center_y = (cy + 0.5) * CELL_SIZE

        def norm(dx, dy):
            if abs(dx) >= abs(dy):
                return (1 if dx > 0 else -1, 0)
            return (0, 1 if dy > 0 else -1)

        if self.path_index > 0:
            px, py = self.previous_cell()
            ix, iy = norm(cx - px, cy - py)
        elif len(self.path) > 1:
            nx, ny = self.path[1]
            ix, iy = norm(nx - cx, ny - cy)
        else:
            return center_x, center_y

        if self.path_index + 1 < len(self.path):
            nx, ny = self.path[self.path_index + 1]
            ox, oy = norm(nx - cx, ny - cy)
        else:
            ox, oy = ix, iy

        L = LANE_OFFSET
        p_in_x = center_x + (-iy) * L
        p_in_y = center_y + ix * L

        if (ox, oy) == (ix, iy):
            return p_in_x, p_in_y

        p_out_x = center_x + (-oy) * L
        p_out_y = center_y + ox * L

        mx = (p_in_x + p_out_x) * 0.5
        my = (p_in_y + p_out_y) * 0.5
        dx = mx - center_x
        dy = my - center_y
        return center_x + dx * 1.3, center_y + dy * 1.3

    def direction_vector(self):
        if 0 < self.path_index < len(self.path):
            px, py = self.previous_cell()
            cx, cy = self.current_cell()
            dx, dy = cx - px, cy - py
        elif len(self.path) > 1:
            cx, cy = self.path[0]
            nx, ny = self.path[1]
            dx, dy = nx - cx, ny - cy
        else:
            dx, dy = math.cos(self.angle), math.sin(self.angle)
        L = math.hypot(dx, dy) or 1.0
        return dx / L, dy / L

    def movement_dir(self):
        if self.path_index < 1 or self.path_index >= len(self.path):
            return None
        px, py = self.previous_cell()
        cx, cy = self.current_cell()
        if cy != py:
            return 'ns'
        if cx != px:
            return 'ew'
        return None

    @staticmethod
    def entry_side_from(prev, curr):
        dx = curr[0] - prev[0]
        dy = curr[1] - prev[1]
        if dy > 0:
            return 'N'
        if dy < 0:
            return 'S'
        if dx > 0:
            return 'W'
        if dx < 0:
            return 'E'
        return None

    def turn_type(self, cx, cy):
        if self.path_index > 0:
            px, py = self.previous_cell()
            in_dx, in_dy = cx - px, cy - py
        elif len(self.path) > 1:
            nx, ny = self.path[1]
            in_dx, in_dy = nx - cx, ny - cy
        else:
            in_dx, in_dy = 0, 0

        if self.path_index + 1 < len(self.path):
            nx, ny = self.path[self.path_index + 1]
            out_dx, out_dy = nx - cx, ny - cy
        else:
            return 'straight'

        if in_dx == 0 and in_dy == 0:
            return 'straight'

        def norm(dx, dy):
            if abs(dx) >= abs(dy):
                return (1 if dx > 0 else -1, 0)
            return (0, 1 if dy > 0 else -1)

        ix, iy = norm(in_dx, in_dy)
        ox, oy = norm(out_dx, out_dy)

        if (ox, oy) == (ix, iy):
            return 'straight'
        rx, ry = -iy, ix
        if (ox, oy) == (rx, ry):
            return 'right'
        lx, ly = iy, -ix
        if (ox, oy) == (lx, ly):
            return 'left'
        return 'straight'

    def _paths_conflict(self, other, cx, cy):
        dx1, dy1 = self.direction_vector()
        dx2, dy2 = other.direction_vector()
        dot = dx1 * dx2 + dy1 * dy2
        t1 = self.turn_type(cx, cy)
        ocx, ocy = other.current_cell()
        t2 = other.turn_type(ocx, ocy) if (ocx, ocy) == (cx, cy) else 'straight'

        if abs(dot) < 0.65:
            return True
        if dot < -0.65:
            return t1 == 'left' or t2 == 'left'
        return False

    def _right_obstruction(self, other, cx, cy):
        dx, dy = self.direction_vector()
        rx, ry = -dy, dx
        tcx = (cx + 0.5) * CELL_SIZE
        tcy = (cy + 0.5) * CELL_SIZE
        vx = other.x - tcx
        vy = other.y - tcy
        right_proj = vx * rx + vy * ry
        fwd_proj = vx * dx + vy * dy
        return right_proj > 2.0 and fwd_proj > -CELL_SIZE * 0.6

    def _other_has_green(self, manager, other, cell):
        if not cell.traffic_light:
            return True
        d = other.movement_dir()
        if d is None:
            return True
        return manager.is_light_green(d, cell)

    def _is_waiting(self, manager, dist):
        """Машина стоит из-за светофора/уступки/занятой коробки — это не застревание."""
        for lim in (self._light_stop_limit(manager, dist),
                    self._intersection_clear_limit(manager, dist),
                    self._priority_yield_limit(manager, dist),
                    self._stop_sign_limit(manager, dist)):
            if lim is not None and lim <= 0.5:
                return True
        return False

    def update(self, dt, manager):
        if self.done:
            return
        if self.is_bus and self.bus_stop_timer > 0:
            self.bus_stop_timer -= dt
            self.speed = 0.0
            if self.bus_stop_timer <= 0 and self.path_index >= len(self.path):
                self.done = True
            return
        if self.stop_pause_timer > 0:
            self.stop_pause_timer -= dt
            self.speed = 0.0
            return
        if self.path_index >= len(self.path):
            self.done = True
            return

        tx, ty = self.target_world()
        dx, dy = tx - self.x, ty - self.y
        dist = math.hypot(dx, dy)

        # Стресс-таймеры: считаем «застреванием» только реальную остановку не по правилам
        if self.speed < 1.0:
            self._waiting_check_timer -= dt
            if self._waiting_check_timer <= 0.0:
                self._waiting = self._is_waiting(manager, dist)
                self._waiting_check_timer = 0.5
            if self._waiting:
                self.stuck_timer = 0.0
                self.total_stuck_timer = 0.0
            else:
                self.stuck_timer += dt
                self.total_stuck_timer += dt
        else:
            self._waiting = False
            self._waiting_check_timer = 0.0
            self.stuck_timer = 0.0
            self.total_stuck_timer = 0.0

        if self.stuck_timer >= STUCK_REROUTE_TIME:
            self.try_reroute(manager)
            self.stuck_timer = 0.0

        if self.total_stuck_timer >= STUCK_REMOVE_TIME:
            self.done = True
            return

        if dist < 2.0:
            is_final = self.path_index >= len(self.path) - 1
            if not is_final:
                car_lim = self._car_ahead_limit(manager, dist)
                if car_lim is not None and car_lim <= 0.1:
                    self.speed = 0.0
                    return
            arrived = self.current_cell()
            self.path_index += 1
            if self.is_bus and self.bus_stops and arrived in self.bus_stops:
                busy = any(
                    o is not self and o.is_bus and o.bus_stop_timer > 0 and
                    o.current_cell() == arrived
                    for o in manager.cars
                )
                if not busy:
                    self.bus_stop_timer = BUS_STOP_TIME
                    self.wait_at_stop_index = self.bus_stops.index(arrived)
            if self.path_index >= len(self.path):
                if not (self.is_bus and self.bus_stop_timer > 0):
                    self.done = True
            return

        fx, fy = dx / dist, dy / dist

        limits = []
        for lim in (
            self._light_stop_limit(manager, dist),
            self._stop_sign_limit(manager, dist),
            self._intersection_clear_limit(manager, dist),
            self._priority_yield_limit(manager, dist),
            self._car_ahead_limit(manager, dist),
        ):
            if lim is not None:
                limits.append(lim)
        max_travel = max(0.0, min(limits)) if limits else dist

        if max_travel <= 0.01:
            self.speed = 0.0
            return

        if max_travel < dist:
            self.speed = max(0.0, self.speed - CAR_ACCEL * dt)
        else:
            self.speed = min(self.max_speed, self.speed + CAR_ACCEL * dt)

        step = self.speed * dt
        if step > max_travel:
            step = max_travel
        if step > dist:
            step = dist
        self.x += fx * step
        self.y += fy * step
        self.angle = math.atan2(fy, fx)

    def _stop_sign_limit(self, manager, dist):
        cx, cy = self.current_cell()
        cell = manager.state.get(cx, cy)
        if not cell or cell.sign != 'stop':
            return None
        if self.stop_sign_cell == (cx, cy):
            return None
        tcx = (cx + 0.5) * CELL_SIZE
        tcy = (cy + 0.5) * CELL_SIZE
        if math.hypot(self.x - tcx, self.y - tcy) < CELL_SIZE * 0.5:
            return None
        stop_dist = CELL_SIZE * STOP_LINE_FACTOR
        if dist <= stop_dist + 0.8:
            if self.speed < 4.0 or dist <= stop_dist + 0.1:
                self.stop_sign_cell = (cx, cy)
                self.stop_pause_timer = STOP_SIGN_PAUSE
                self.speed = 0.0
                return None
            return 0.0
        return max(0.0, dist - stop_dist)

    def _car_ahead_limit(self, manager, dist):
        # Направление считаем по текущему движению, а не по цели поворота
        fx, fy = self.direction_vector()

        cx, cy = self.current_cell()
        tcx = (cx + 0.5) * CELL_SIZE
        tcy = (cy + 0.5) * CELL_SIZE
        in_box = math.hypot(self.x - tcx, self.y - tcy) < CELL_SIZE * 0.55

        best = None
        for other in manager.cars:
            if other is self or other.done:
                continue
            if not other.is_bus and other.path_index >= len(other.path) - 1:
                continue
            ox, oy = other.x - self.x, other.y - self.y
            fwd = ox * fx + oy * fy
            if fwd <= 0:
                continue
            if fwd > dist + CAR_SPACING:
                continue
            lat = abs(ox * fy - oy * fx)
            odx, ody = other.direction_vector()
            same_dir = (odx * fx + ody * fy) > 0.25

            if same_dir:
                if lat > LANE_OFFSET * 2.0:
                    continue
            else:
                # Встречные/поперечные мешают, только если реально вплотную впереди
                if in_box:
                    continue
                if other.speed > 3.0:
                    continue
                if lat > LANE_OFFSET * 1.1 or fwd > CELL_SIZE * 0.55:
                    continue

            allowed = max(0.0, fwd - CAR_SPACING)
            if best is None or allowed < best:
                best = allowed
        return best

    def _light_stop_limit(self, manager, dist):
        cx, cy = self.current_cell()
        cell = manager.state.get(cx, cy)
        if not cell or not cell.traffic_light:
            return None
        direction = self.movement_dir()
        if direction is None:
            return None
        if manager.is_light_green(direction, cell):
            return None
        tcx = (cx + 0.5) * CELL_SIZE
        tcy = (cy + 0.5) * CELL_SIZE
        if math.hypot(self.x - tcx, self.y - tcy) < CELL_SIZE * 0.5:
            return None
        stop_dist = CELL_SIZE * STOP_LINE_FACTOR
        if dist <= stop_dist:
            return 0.0
        return max(0.0, dist - stop_dist)

    def _intersection_clear_limit(self, manager, dist):
        cx, cy = self.current_cell()
        cell = manager.state.get(cx, cy)
        if not cell:
            return None
        degree = len(manager.state.graph.nodes.get((cx, cy), []))
        is_intersection = (degree >= 3) or cell.traffic_light
        if not is_intersection:
            return None

        tcx = (cx + 0.5) * CELL_SIZE
        tcy = (cy + 0.5) * CELL_SIZE
        my_dc = math.hypot(self.x - tcx, self.y - tcy)
        if my_dc < CELL_SIZE * 0.5:
            return None

        stop_dist = CELL_SIZE * STOP_LINE_FACTOR
        travel_to_stop = 0.0 if dist <= stop_dist else (dist - stop_dist)
        fx, fy = self.direction_vector()

        for other in manager.cars:
            if other is self or other.done:
                continue
            if math.hypot(other.x - tcx, other.y - tcy) >= CELL_SIZE * 0.5:
                continue
            if self._paths_conflict(other, cx, cy):
                return travel_to_stop

        if self.path_index + 1 < len(self.path):
            far_cell = self.path[self.path_index + 1]
            fdx, fdy = far_cell[0] - cx, far_cell[1] - cy
            far_x = (far_cell[0] + 0.5) * CELL_SIZE - fdy * LANE_OFFSET
            far_y = (far_cell[1] + 0.5) * CELL_SIZE + fdx * LANE_OFFSET
            for other in manager.cars:
                if other is self or other.done:
                    continue
                if math.hypot(other.x - far_x, other.y - far_y) > CELL_SIZE * 0.65:
                    continue
                odx, ody = other.direction_vector()
                if odx * fx + ody * fy > 0.4 and other.speed < 15.0:
                    return travel_to_stop
        return None

    def _priority_yield_limit(self, manager, dist):
        cx, cy = self.current_cell()
        cell = manager.state.get(cx, cy)
        if not cell:
            return None
        degree = len(manager.state.graph.nodes.get((cx, cy), []))
        is_intersection = (degree >= 3) or cell.traffic_light
        if not is_intersection:
            return None
        if self.path_index == 0:
            return None

        tcx = (cx + 0.5) * CELL_SIZE
        tcy = (cy + 0.5) * CELL_SIZE
        my_dc = math.hypot(self.x - tcx, self.y - tcy)
        if my_dc < CELL_SIZE * 0.5:
            return None

        if self.is_bus:
            return None

        stop_dist = CELL_SIZE * STOP_LINE_FACTOR
        travel_to_stop = 0.0 if dist <= stop_dist else (dist - stop_dist)

        my_turn = self.turn_type(cx, cy)
        my_side = self.entry_side_from(self.previous_cell(), (cx, cy))
        my_prio = cell.side_priorities.get(my_side, DEFAULT_SIDE_PRIORITY) if my_side else DEFAULT_SIDE_PRIORITY

        others = []
        for other in manager.cars:
            if other is self or other.done:
                continue
            o_dc = math.hypot(other.x - tcx, other.y - tcy)
            if other.current_cell() != (cx, cy) and o_dc > CELL_SIZE * 0.55:
                continue
            if o_dc > CELL_SIZE * 2.2:
                continue
            others.append((other, o_dc))

        for other, o_dc in others:
            if other.is_bus:
                if cell.traffic_light and not self._other_has_green(manager, other, cell):
                    continue
                if self._paths_conflict(other, cx, cy):
                    return travel_to_stop

        for other, o_dc in others:
            if o_dc < CELL_SIZE * 0.5 and self._paths_conflict(other, cx, cy):
                return travel_to_stop

        if not cell.traffic_light:
            near = [(o, d) for o, d in others if d < CELL_SIZE * 2.0]
            if len(near) + 1 >= 4:
                min_y = min([self.y] + [o.y for o, _ in near])
                if self.y > min_y + 0.5:
                    return travel_to_stop

        for other, o_dc in others:
            if other.is_bus:
                continue
            if cell.traffic_light and not self._other_has_green(manager, other, cell):
                continue
            if not self._paths_conflict(other, cx, cy):
                continue

            if o_dc > CELL_SIZE * 1.2 and other.speed < 5.0:
                continue

            if cell.traffic_light:
                rank = {'straight': 0, 'right': 1, 'left': 2}
                my_rank = rank.get(my_turn, 0)
                ocx, ocy = other.current_cell()
                o_turn = other.turn_type(ocx, ocy) if (ocx, ocy) == (cx, cy) else 'straight'
                o_rank = rank.get(o_turn, 0)

                if my_rank > o_rank:
                    return travel_to_stop
                if my_rank < o_rank:
                    continue

                my_obs = self._right_obstruction(other, cx, cy)
                o_obs = other._right_obstruction(self, cx, cy)
                if my_obs and not o_obs:
                    return travel_to_stop
                if o_obs and not my_obs:
                    continue
                if other.id < self.id:
                    return travel_to_stop
            else:
                o_side = self.entry_side_from(other.previous_cell(), other.current_cell())
                o_prio = cell.side_priorities.get(o_side, DEFAULT_SIDE_PRIORITY) if o_side else DEFAULT_SIDE_PRIORITY

                if o_prio < my_prio:
                    return travel_to_stop
                if o_prio > my_prio:
                    continue

                my_obs = self._right_obstruction(other, cx, cy)
                o_obs = other._right_obstruction(self, cx, cy)
                if my_obs and not o_obs:
                    return travel_to_stop
                if o_obs and not my_obs:
                    continue
                if other.id < self.id:
                    return travel_to_stop

        return None

    def try_reroute(self, manager):
        """Пересчёт маршрута БЕЗ перемещения машины (никаких телепортов)."""
        goal = self.dest_road
        state = manager.state
        if goal is None or state.get(*goal) is None or state.get(*goal).kind != ROAD:
            if self.dest is not None:
                goal = manager._nearest_road(int(self.dest[0]), int(self.dest[1]), radius=4)
                self.dest_road = goal
            else:
                goal = None
        if goal is None:
            return False
        graph = state.graph
        if goal not in graph.nodes:
            return False

        cx = int(self.x // CELL_SIZE)
        cy = int(self.y // CELL_SIZE)
        start = None
        if state.in_bounds(cx, cy) and state.get(cx, cy).kind == ROAD and (cx, cy) in graph.nodes:
            start = (cx, cy)
        if start is None:
            start = manager._nearest_road(cx, cy, radius=4)
        if start is None or start not in graph.nodes:
            return False

        new_path = graph.astar(start, goal)
        if not new_path:
            return False

        self.path = new_path
        self.path_index = 1 if len(new_path) > 1 else 0
        # Позицию и скорость НЕ трогаем — иначе очередь «откатывается» назад
        self.stop_sign_cell = None
        return True
