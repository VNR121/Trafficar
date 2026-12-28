import math
import pygame
from game.config import (CELL_SIZE, BG_COLOR, GRID_COLOR, ROAD_COLOR,
                         RESIDENTIAL_COLOR, OFFICE_COLOR, COMMERCIAL_COLOR,
                         BUILDING_BORDER, CAR_COLOR, CAR_SELECTED, CAR_LENGTH,
                         BUS_COLOR, ROUTE_COLOR, BUS_STOP_COLOR, SIGN_NO_ENTRY,
                         SIGN_STOP, TRAFFIC_LIGHT_GREEN, TRAFFIC_LIGHT_RED,
                         PRIORITY_COLORS, DEFAULT_SIDE_PRIORITY,
                         ROAD, BUILDING, EMPTY, TOOL_PRIORITY)


class Renderer:
    def __init__(self, screen, camera):
        self._frame_vis = None
        self.screen = screen
        self.camera = camera
        self.prio_font = pygame.font.SysFont("arial", 11, bold=True)
        self._building_colors = {
            'residential': RESIDENTIAL_COLOR,
            'office': OFFICE_COLOR,
            'commercial': COMMERCIAL_COLOR,
        }

    def render(self, state, manager, input_handler):
        self._frame_vis = None
        self._draw_cells(state)
        self._draw_side_priorities(state, input_handler)
        self._draw_overlays(state, manager)
        self._draw_bus_stops(manager)
        for car in manager.cars:
            self._draw_car(car)
        if input_handler.selected_car and not input_handler.selected_car.done:
            self._draw_car_route(input_handler.selected_car)
        self._draw_hover(input_handler)

    def _visible_cells(self, state):
        if self._frame_vis is not None:
            return self._frame_vis
        w, h = self.screen.get_size()
        wx0, wy0 = self.camera.screen_to_world(0, 0)
        wx1, wy1 = self.camera.screen_to_world(w, h)
        cx0 = max(0, int(wx0 // CELL_SIZE))
        cy0 = max(0, int(wy0 // CELL_SIZE))
        cx1 = min(state.grid_w, int(wx1 // CELL_SIZE) + 1)
        cy1 = min(state.grid_h, int(wy1 // CELL_SIZE) + 1)
        self._frame_vis = (cx0, cy0, cx1, cy1)
        return self._frame_vis

    def _cell_rect(self, cx, cy):
        cam = self.camera
        sx = int(round((cx * CELL_SIZE - cam.x) * cam.zoom))
        sy = int(round((cy * CELL_SIZE - cam.y) * cam.zoom))
        sx2 = int(round(((cx + 1) * CELL_SIZE - cam.x) * cam.zoom))
        sy2 = int(round(((cy + 1) * CELL_SIZE - cam.y) * cam.zoom))
        return sx, sy, max(1, sx2 - sx), max(1, sy2 - sy)

    @staticmethod
    def _same_building(state, cx, cy, btype):
        if not state.in_bounds(cx, cy):
            return False
        c = state.grid[cy][cx]
        return c.kind == BUILDING and c.building_type == btype

    def _draw_building_edges(self, state, cx, cy, btype, sx, sy, w, h):
        t = 2
        if not self._same_building(state, cx, cy - 1, btype):
            pygame.draw.line(self.screen, BUILDING_BORDER, (sx, sy), (sx + w, sy), t)
        if not self._same_building(state, cx, cy + 1, btype):
            pygame.draw.line(self.screen, BUILDING_BORDER, (sx, sy + h), (sx + w, sy + h), t)
        if not self._same_building(state, cx - 1, cy, btype):
            pygame.draw.line(self.screen, BUILDING_BORDER, (sx, sy), (sx, sy + h), t)
        if not self._same_building(state, cx + 1, cy, btype):
            pygame.draw.line(self.screen, BUILDING_BORDER, (sx + w, sy), (sx + w, sy + h), t)

    def _draw_cells(self, state):
        cx0, cy0, cx1, cy1 = self._visible_cells(state)
        cam = self.camera
        cs = CELL_SIZE * cam.zoom
        draw_grid = cs >= 6
        draw_edges = cs >= 12

        for cy in range(cy0, cy1):
            for cx in range(cx0, cx1):
                cell = state.grid[cy][cx]
                sx, sy, w, h = self._cell_rect(cx, cy)

                if cell.kind == EMPTY:
                    if draw_grid:
                        pygame.draw.rect(self.screen, GRID_COLOR, (sx, sy, w, h), 1)
                    continue

                if cell.kind == ROAD:
                    col = ROAD_COLOR
                elif cell.kind == BUILDING:
                    base = self._building_colors.get(cell.building_type, (150, 150, 150))
                    factor = state.building_contrast.get(cell.building_type, 1.0)
                    col = tuple(min(255, max(0, int(c * factor))) for c in base)
                else:
                    col = BG_COLOR

                pygame.draw.rect(self.screen, col, (sx, sy, w, h))

                if cell.kind == BUILDING and draw_edges:
                    self._draw_building_edges(state, cx, cy, cell.building_type, sx, sy, w, h)

    def _connected_sides(self, state, cx, cy):
        sides = []
        if cy > 0 and state.grid[cy - 1][cx].kind == ROAD:
            sides.append('N')
        if cy + 1 < state.grid_h and state.grid[cy + 1][cx].kind == ROAD:
            sides.append('S')
        if cx > 0 and state.grid[cy][cx - 1].kind == ROAD:
            sides.append('W')
        if cx + 1 < state.grid_w and state.grid[cy][cx + 1].kind == ROAD:
            sides.append('E')
        return sides

    def _draw_side_priorities(self, state, input_handler):
        cam = self.camera
        cs = CELL_SIZE * cam.zoom
        if cs < 14:
            return
        cx0, cy0, cx1, cy1 = self._visible_cells(state)

        for cy in range(cy0, cy1):
            for cx in range(cx0, cx1):
                cell = state.grid[cy][cx]
                if cell.kind != ROAD:
                    continue
                if cell.traffic_light:
                    continue

                connected = self._connected_sides(state, cx, cy)
                is_intersection = len(connected) >= 3
                any_changed = any(
                    cell.side_priorities.get(s, DEFAULT_SIDE_PRIORITY) != DEFAULT_SIDE_PRIORITY
                    for s in connected
                )
                is_priority_hover = (
                    input_handler.tool == TOOL_PRIORITY and
                    input_handler.hover_cell == (cx, cy)
                )
                if not (is_intersection or any_changed or is_priority_hover):
                    continue

                sx, sy, w, h = self._cell_rect(cx, cy)

                if is_priority_hover and input_handler.hover_side in connected:
                    hs = input_handler.hover_side
                    overlay = pygame.Surface((w, h), pygame.SRCALPHA)
                    if hs == 'N':
                        rect = (0, 0, w, h // 2)
                    elif hs == 'S':
                        rect = (0, h // 2, w, h - h // 2)
                    elif hs == 'W':
                        rect = (0, 0, w // 2, h)
                    else:
                        rect = (w // 2, 0, w - w // 2, h)
                    overlay.fill((255, 255, 0, 90), rect)
                    self.screen.blit(overlay, (sx, sy))

                show_sides = connected if connected else ['N', 'E', 'S', 'W']
                for side in show_sides:
                    p = cell.side_priorities.get(side, DEFAULT_SIDE_PRIORITY)
                    col = PRIORITY_COLORS.get(p, (240, 220, 80))
                    if side == 'N':
                        px, py = sx + w / 2, sy + h * 0.16
                    elif side == 'S':
                        px, py = sx + w / 2, sy + h * 0.84
                    elif side == 'W':
                        px, py = sx + w * 0.16, sy + h / 2
                    else:
                        px, py = sx + w * 0.84, sy + h / 2

                    r = max(5, int(min(w, h) * 0.16))
                    pygame.draw.circle(self.screen, (25, 25, 30), (int(px), int(py)), r)
                    pygame.draw.circle(self.screen, col, (int(px), int(py)), r, 1)
                    txt = self.prio_font.render(str(p), True, col)
                    self.screen.blit(txt, (int(px - txt.get_width() / 2),
                                           int(py - txt.get_height() / 2)))

    def _draw_traffic_light(self, state, manager, cx, cy, sx, sy, w, h):
        cell = state.grid[cy][cx]
        ns_green = manager.is_light_green('ns', cell)
        ew_green = manager.is_light_green('ew', cell)

        connected = self._connected_sides(state, cx, cy)
        if not connected:
            connected = ['N', 'E', 'S', 'W']

        r = max(2, int(min(w, h) * 0.12))
        for side in connected:
            green = ns_green if side in ('N', 'S') else ew_green
            col = TRAFFIC_LIGHT_GREEN if green else TRAFFIC_LIGHT_RED
            if side == 'N':
                px, py = sx + w / 2, sy + h * 0.25
            elif side == 'S':
                px, py = sx + w / 2, sy + h * 0.75
            elif side == 'W':
                px, py = sx + w * 0.25, sy + h / 2
            else:
                px, py = sx + w * 0.75, sy + h / 2
            pygame.draw.circle(self.screen, (20, 20, 20), (int(px), int(py)), r + 1)
            pygame.draw.circle(self.screen, col, (int(px), int(py)), r)

        cr = max(2, int(min(w, h) * 0.09))
        pygame.draw.circle(self.screen, (240, 240, 240),
                           (int(sx + w / 2), int(sy + h / 2)), cr)

    def _draw_overlays(self, state, manager):
        cam = self.camera
        cs = CELL_SIZE * cam.zoom
        if cs < 8:
            return
        cx0, cy0, cx1, cy1 = self._visible_cells(state)
        for cy in range(cy0, cy1):
            for cx in range(cx0, cx1):
                cell = state.grid[cy][cx]
                if cell.kind != ROAD:
                    continue
                sx, sy, w, h = self._cell_rect(cx, cy)

                if cell.traffic_light:
                    self._draw_traffic_light(state, manager, cx, cy, sx, sy, w, h)

                if cell.sign == 'no_entry':
                    r = max(2, int(min(w, h) * 0.2))
                    pygame.draw.line(self.screen, SIGN_NO_ENTRY,
                                     (sx + w * 0.3, sy + h * 0.3),
                                     (sx + w * 0.7, sy + h * 0.7), max(2, int(r)))
                    pygame.draw.line(self.screen, SIGN_NO_ENTRY,
                                     (sx + w * 0.7, sy + h * 0.3),
                                     (sx + w * 0.3, sy + h * 0.7), max(2, int(r)))

                if cell.sign == 'stop':
                    r = max(2, int(min(w, h) * 0.15))
                    pygame.draw.rect(self.screen, SIGN_STOP,
                                     (sx + w * 0.35, sy + h * 0.35, r * 2, r * 2))

                if cell.one_way:
                    self._draw_arrow(sx, sy, w, h, cell.one_way)

    def _draw_arrow(self, sx, sy, w, h, direction):
        cx, cy = sx + w / 2, sy + h / 2
        L = min(w, h) * 0.3
        if direction == 'ew':
            pts = [(cx - L, cy), (cx + L, cy)]
            head = [(cx + L, cy), (cx + L - 5, cy - 5), (cx + L - 5, cy + 5)]
        elif direction == 'we':
            pts = [(cx + L, cy), (cx - L, cy)]
            head = [(cx - L, cy), (cx - L + 5, cy - 5), (cx - L + 5, cy + 5)]
        elif direction == 'ns':
            pts = [(cx, cy - L), (cx, cy + L)]
            head = [(cx, cy + L), (cx - 5, cy + L - 5), (cx + 5, cy + L - 5)]
        else:
            pts = [(cx, cy + L), (cx, cy - L)]
            head = [(cx, cy - L), (cx - 5, cy - L + 5), (cx + 5, cy - L + 5)]
        pygame.draw.line(self.screen, (200, 200, 200), *pts, 2)
        pygame.draw.polygon(self.screen, (200, 200, 200), head)

    def _draw_bus_stops(self, manager):
        cam = self.camera
        cs = CELL_SIZE * cam.zoom
        if cs < 8:
            return
        for (cx, cy) in manager.bus_stops:
            sx, sy, w, h = self._cell_rect(cx, cy)
            pygame.draw.circle(self.screen, BUS_STOP_COLOR,
                               (int(sx + w / 2), int(sy + h / 2)),
                               max(3, int(min(w, h) * 0.28)))

    def _draw_car(self, car):
        cam = self.camera
        sx, sy = cam.world_to_screen(car.x, car.y)
        base_col = getattr(car, 'color', CAR_COLOR)
        small = cam.zoom < 0.55

        if car.is_bus:
            if small:
                r = max(2, int(CAR_LENGTH * cam.zoom))
                pygame.draw.circle(self.screen, base_col, (sx, sy), r)
                return
            length = max(8, int(CAR_LENGTH * 2.2 * cam.zoom))
            width = max(5, int(CAR_LENGTH * 1.1 * cam.zoom))
            surf = pygame.Surface((length, width), pygame.SRCALPHA)
            dark = tuple(int(c * 0.65) for c in base_col)
            light = tuple(min(255, int(c * 1.2) + 20) for c in base_col)
            pygame.draw.rect(surf, base_col, (0, 0, length, width),
                             border_radius=max(2, width // 3))
            pygame.draw.rect(surf, dark, (0, 0, length, width),
                             max(1, width // 8), border_radius=max(2, width // 3))
            pygame.draw.rect(surf, light,
                             (int(length * 0.15), int(width * 0.25),
                              int(length * 0.55), max(1, int(width * 0.35))))
            angle = -math.degrees(car.angle)
            rot = pygame.transform.rotate(surf, angle)
            rect = rot.get_rect(center=(sx, sy))
            self.screen.blit(rot, rect.topleft)
            if car.selected:
                pygame.draw.rect(self.screen, CAR_SELECTED,
                                 rect.inflate(4, 4), 2, border_radius=4)
        else:
            r = max(2, int((CAR_LENGTH / 2) * cam.zoom))
            if small:
                pygame.draw.circle(self.screen, base_col, (sx, sy), r)
                return
            dark = tuple(int(c * 0.65) for c in base_col)
            light = tuple(min(255, int(c * 1.25) + 15) for c in base_col)
            pygame.draw.circle(self.screen, dark, (int(sx), int(sy)), r + 1)
            pygame.draw.circle(self.screen, base_col, (int(sx), int(sy)), r)
            hr = max(1, int(r * 0.55))
            hx = int(sx - r * 0.28)
            hy = int(sy - r * 0.28)
            pygame.draw.circle(self.screen, light, (hx, hy), hr)
            if car.selected:
                pygame.draw.circle(self.screen, CAR_SELECTED,
                                   (int(sx), int(sy)), r + 2, 2)

    def _draw_car_route(self, car):
        cam = self.camera
        for i in range(car.path_index, len(car.path)):
            cx, cy = car.path[i]
            sx, sy = cam.world_to_screen((cx + 0.5) * CELL_SIZE, (cy + 0.5) * CELL_SIZE)
            pygame.draw.circle(self.screen, ROUTE_COLOR, (int(sx), int(sy)),
                               max(2, int(3 * cam.zoom)))

    def _draw_hover(self, input_handler):
        if input_handler.hover_cell is None:
            return
        cam = self.camera
        cs = CELL_SIZE * cam.zoom
        if cs < 6:
            return
        cx, cy = input_handler.hover_cell
        sx, sy, w, h = self._cell_rect(cx, cy)
        surf = pygame.Surface((w, h), pygame.SRCALPHA)
        surf.fill((255, 255, 0, 50))
        self.screen.blit(surf, (sx, sy))
        pygame.draw.rect(self.screen, (255, 255, 0), (sx, sy, w, h), 2)
