import pygame
from game.config import (WINDOW_H, TOOLBAR_HEIGHT, CELL_SIZE, ROAD, BUILDING,
                         EMPTY, TOOL_SELECT, TOOL_ROAD, TOOL_RESIDENTIAL,
                         TOOL_OFFICE, TOOL_COMMERCIAL, TOOL_TRAFFIC_LIGHT,
                         TOOL_SIGN_NO_ENTRY, TOOL_SIGN_STOP, TOOL_ONE_WAY,
                         TOOL_PRIORITY, TOOL_BUS_STOP, TOOL_DELETE)


def bresenham(c0, c1):
    x0, y0 = c0
    x1, y1 = c1
    cells = []
    dx = abs(x1 - x0)
    dy = abs(y1 - y0)
    sx = 1 if x0 < x1 else -1
    sy = 1 if y0 < y1 else -1
    err = dx - dy
    while True:
        cells.append((x0, y0))
        if x0 == x1 and y0 == y1:
            break
        e2 = 2 * err
        if e2 > -dy:
            err -= dy
            x0 += sx
        if e2 < dx:
            err += dx
            y0 += sy
    return cells


class InputHandler:
    def __init__(self, state, camera, manager):
        self.state = state
        self.camera = camera
        self.manager = manager
        self.tool = TOOL_ROAD
        self.hover_cell = None
        self.hover_side = 'N'
        self.selected_car = None
        self.selected_light_cell = None
        self.panning = False
        self._pan_last = (0, 0)
        self.lmb_down = False
        self._last_paint_cell = None
        self.dirty = False

    def flush(self):
        if self.dirty:
            self.dirty = False
            self.state.rebuild_graph()
            self.manager.on_graph_changed()

    def handle_event(self, event):
        if event.type == pygame.MOUSEBUTTONDOWN:
            if event.button == 3:          # ПКМ — панорамирование
                self.panning = True
                self._pan_last = event.pos
            elif event.button == 1:        # ЛКМ — инструмент
                self.lmb_down = True
                self._last_paint_cell = None
                self._apply_at(event.pos, from_drag=False)
        elif event.type == pygame.MOUSEBUTTONUP:
            if event.button == 3:
                self.panning = False
            elif event.button == 1:
                self.lmb_down = False
                self._last_paint_cell = None
        elif event.type == pygame.MOUSEMOTION:
            if self.panning:
                dx = event.pos[0] - self._pan_last[0]
                dy = event.pos[1] - self._pan_last[1]
                self.camera.pan(dx, dy)
                self._pan_last = event.pos
            self._update_hover(event.pos)

            if (not self.panning and self.lmb_down
                    and self.tool != TOOL_SELECT):
                if event.pos[1] <= WINDOW_H - TOOLBAR_HEIGHT:
                    cx, cy = self.camera.screen_to_cell(*event.pos)
                    if self.state.in_bounds(cx, cy):
                        if self._last_paint_cell is None:
                            self._last_paint_cell = (cx, cy)
                            self._apply_at(event.pos, from_drag=True)
                        elif (cx, cy) != self._last_paint_cell:
                            line = bresenham(self._last_paint_cell, (cx, cy))
                            for i, cell in enumerate(line):
                                if i == 0:
                                    continue
                                side = None
                                if i < len(line) - 1:
                                    px, py = line[i - 1]
                                    side = self._side_from_delta(cell[0] - px, cell[1] - py)
                                else:
                                    side = self.hover_side
                                self._apply_cell(cell[0], cell[1],
                                                 side=side, from_drag=True)
                            self._last_paint_cell = (cx, cy)

    @staticmethod
    def _side_from_delta(dx, dy):
        if abs(dx) >= abs(dy):
            return 'E' if dx > 0 else 'W'
        return 'S' if dy > 0 else 'N'

    def _update_hover(self, pos):
        if pos[1] > WINDOW_H - TOOLBAR_HEIGHT:
            self.hover_cell = None
            return
        wx, wy = self.camera.screen_to_world(*pos)
        cx = int(wx // CELL_SIZE)
        cy = int(wy // CELL_SIZE)
        self.hover_cell = (cx, cy)
        if self.state.in_bounds(cx, cy):
            rx = (wx - cx * CELL_SIZE) / CELL_SIZE
            ry = (wy - cy * CELL_SIZE) / CELL_SIZE
            dists = {'N': ry, 'S': 1.0 - ry, 'W': rx, 'E': 1.0 - rx}
            self.hover_side = min(dists, key=dists.get)

    def _apply_at(self, pos, from_drag=False):
        if pos[1] > WINDOW_H - TOOLBAR_HEIGHT:
            return
        wx, wy = self.camera.screen_to_world(*pos)
        cx = int(wx // CELL_SIZE)
        cy = int(wy // CELL_SIZE)
        if not self.state.in_bounds(cx, cy):
            return
        rx = (wx - cx * CELL_SIZE) / CELL_SIZE
        ry = (wy - cy * CELL_SIZE) / CELL_SIZE
        dists = {'N': ry, 'S': 1.0 - ry, 'W': rx, 'E': 1.0 - rx}
        side = min(dists, key=dists.get)
        self._last_paint_cell = (cx, cy)
        self._apply_cell(cx, cy, side=side, from_drag=from_drag)

    def _apply_cell(self, cx, cy, side=None, from_drag=False):
        if not self.state.in_bounds(cx, cy):
            return
        cell = self.state.get(cx, cy)

        if self.tool == TOOL_DELETE:
            self._delete_cell(cx, cy)
            return

        if self.tool == TOOL_SELECT:
            if not from_drag:
                self._select_car_at(pygame.mouse.get_pos())
            return

        if self.tool == TOOL_ROAD:
            if cell.kind == EMPTY:
                cell.kind = ROAD
                self._after_change()

        elif self.tool in (TOOL_RESIDENTIAL, TOOL_OFFICE, TOOL_COMMERCIAL):
            if cell.kind == EMPTY:
                cell.kind = BUILDING
                cell.building_type = {TOOL_RESIDENTIAL: 'residential',
                                      TOOL_OFFICE: 'office',
                                      TOOL_COMMERCIAL: 'commercial'}[self.tool]
                self._after_change()

        elif self.tool == TOOL_TRAFFIC_LIGHT:
            if cell.kind == ROAD:
                shift = bool(pygame.key.get_mods() & pygame.KMOD_SHIFT)
                if shift and cell.traffic_light:
                    cell.traffic_light = False
                    cell.light_mode = None
                    self.manager.invalidate_lights()
                    if self.selected_light_cell == (cx, cy):
                        self.selected_light_cell = None
                elif not cell.traffic_light:
                    cell.traffic_light = True
                    cell.light_mode = 'auto'
                    cell.light_phase = 0
                    cell.light_timer = 0.0
                    cell.light_ns_time = 10.0
                    cell.light_ew_time = 10.0
                    if not from_drag:
                        self.selected_light_cell = (cx, cy)
                else:
                    if not from_drag:
                        self.selected_light_cell = (cx, cy)

        elif self.tool == TOOL_SIGN_NO_ENTRY:
            if cell.kind == ROAD:
                cell.sign = None if cell.sign == 'no_entry' else 'no_entry'
                self._after_change()

        elif self.tool == TOOL_SIGN_STOP:
            if cell.kind == ROAD:
                cell.sign = None if cell.sign == 'stop' else 'stop'

        elif self.tool == TOOL_ONE_WAY:
            if cell.kind == ROAD:
                order = [None, 'ew', 'we', 'ns', 'sn']
                idx = order.index(cell.one_way)
                cell.one_way = order[(idx + 1) % len(order)]
                self._after_change()

        elif self.tool == TOOL_PRIORITY:
            if cell.kind == ROAD and side and not cell.traffic_light:
                cur = cell.side_priorities.get(side, 2)
                cell.side_priorities[side] = cur % 4 + 1
                self._after_change()

        elif self.tool == TOOL_BUS_STOP:
            if cell.kind == ROAD:
                if cell.bus_stop:
                    cell.bus_stop = False
                    self.manager.remove_bus_stop(cx, cy)
                else:
                    cell.bus_stop = True
                    self.manager.add_bus_stop(cx, cy)

    def _delete_cell(self, cx, cy):
        cell = self.state.get(cx, cy)
        if cell is None:
            return
        if self.selected_light_cell == (cx, cy):
            self.selected_light_cell = None
        if cell.kind == ROAD:
            cell.kind = EMPTY
            cell.one_way = None
            cell.traffic_light = False
            cell.light_mode = None
            cell.light_ns_time = 10.0
            cell.light_ew_time = 10.0
            cell.light_phase = 0
            cell.light_timer = 0.0
            cell.sign = None
            cell.side_priorities = {'N': 2, 'E': 2, 'S': 2, 'W': 2}
            if cell.bus_stop:
                cell.bus_stop = False
                self.manager.remove_bus_stop(cx, cy)
            self._after_change()
        elif cell.kind == BUILDING:
            cell.kind = EMPTY
            cell.building_type = None
            self._after_change()

    def _after_change(self):
        self.dirty = True

    def _select_car_at(self, pos):
        wx, wy = self.camera.screen_to_world(*pos)
        best, best_d = None, 18.0
        for car in self.manager.cars:
            d = ((car.x - wx) ** 2 + (car.y - wy) ** 2) ** 0.5
            if d < best_d:
                best_d, best = d, car
        if self.selected_car and self.selected_car is not best:
            self.selected_car.selected = False
        self.selected_car = best
        if best:
            best.selected = True
