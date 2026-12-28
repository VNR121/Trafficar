import math
import pygame
from game.config import (WINDOW_W, WINDOW_H, TOOLBAR_HEIGHT, TOOL_SELECT,
                         TOOL_ROAD, TOOL_RESIDENTIAL, TOOL_OFFICE,
                         TOOL_COMMERCIAL, TOOL_TRAFFIC_LIGHT, TOOL_SIGN_NO_ENTRY,
                         TOOL_SIGN_STOP, TOOL_ONE_WAY, TOOL_PRIORITY,
                         TOOL_BUS_STOP, TOOL_DELETE)
try:
    from game.config import CONTRAST_MIN, CONTRAST_MAX, CONTRAST_STEP
except ImportError:
    CONTRAST_MIN, CONTRAST_MAX, CONTRAST_STEP = 0.5, 1.5, 0.05

TOOLS = [
    (TOOL_SELECT, "Выбор"),
    (TOOL_ROAD, "Дорога"),
    (TOOL_RESIDENTIAL, "Жильё"),
    (TOOL_OFFICE, "Офис"),
    (TOOL_COMMERCIAL, "Коммерция"),
    (TOOL_TRAFFIC_LIGHT, "Светофор"),
    (TOOL_SIGN_NO_ENTRY, "Знак X"),
    (TOOL_SIGN_STOP, "STOP"),
    (TOOL_ONE_WAY, "1-стор."),
    (TOOL_PRIORITY, "Приоритет"),
    (TOOL_BUS_STOP, "Остановка"),
    (TOOL_DELETE, "Удалить"),
]

LIGHT_DELTAS = [("-5", -5), ("-2", -2), ("-1", -1), ("+1", 1), ("+2", 2), ("+5", 5)]


class Toolbar:
    def __init__(self, screen, input_handler):
        self.screen = screen
        self.input_handler = input_handler
        self.rect = pygame.Rect(0, WINDOW_H - TOOLBAR_HEIGHT, WINDOW_W, TOOLBAR_HEIGHT)
        self.buttons = []
        self.tool_rects = {}
        self.font = pygame.font.SysFont("arial", 14)
        self._layout()
        self.contrast_open = False
        self.contrast_dragging = False

    def _layout(self):
        n = len(TOOLS)
        pad = 4
        w = (WINDOW_W - pad * (n + 1)) // n
        for i, (tool, label) in enumerate(TOOLS):
            x = pad + i * (w + pad)
            rect = pygame.Rect(x, self.rect.y + pad, w, TOOLBAR_HEIGHT - pad * 2)
            self.buttons.append((tool, rect, label))
            self.tool_rects[tool] = rect

    def _active_building_type(self):
        t = self.input_handler.tool
        if t == TOOL_RESIDENTIAL:
            return 'residential'
        if t == TOOL_OFFICE:
            return 'office'
        if t == TOOL_COMMERCIAL:
            return 'commercial'
        return None

    # --- Геометрия полуовала у левого края ---
    def _contrast_center_y(self):
        return (WINDOW_H - TOOLBAR_HEIGHT) // 2

    def _contrast_shape_params(self):
        cy = self._contrast_center_y()
        if self.contrast_open:
            return 50, 100, cy      # полуширина, полувысота, центр Y
        return 16, 54, cy

    def _in_contrast_shape(self, pos):
        w, h, cy = self._contrast_shape_params()
        x, y = pos
        if x < 0 or x > w:
            return False
        nx = x / max(1, w)
        ny = (y - cy) / max(1, h)
        return nx * nx + ny * ny <= 1.0

    def _contrast_track_rect(self):
        w, h, cy = self._contrast_shape_params()
        track_h = int(h * 1.15)
        track_w = 8
        track_x = 14
        return pygame.Rect(track_x, cy - track_h // 2, track_w, track_h)

    def _contrast_knob_pos(self):
        w, h, cy = self._contrast_shape_params()
        if self.contrast_open:
            return (w - 14, cy)     # правее трека, с запасом от дуги
        return (max(7, w - 10), cy)

    def _in_contrast_knob(self, pos):
        kx, ky = self._contrast_knob_pos()
        return math.hypot(pos[0] - kx, pos[1] - ky) <= 10

    def _set_contrast_from_y(self, y):
        btype = self._active_building_type()
        if not btype:
            return
        track = self._contrast_track_rect()
        t = (y - track.y) / max(1, track.h)
        t = max(0.0, min(1.0, t))
        val = CONTRAST_MAX - t * (CONTRAST_MAX - CONTRAST_MIN)
        steps = round((val - CONTRAST_MIN) / CONTRAST_STEP)
        val = CONTRAST_MIN + steps * CONTRAST_STEP
        self.input_handler.state.building_contrast[btype] = round(val, 3)

    def _bus_popup_geometry(self):
        btn = self.tool_rects.get(TOOL_BUS_STOP)
        if btn is None:
            return None, {}
        w, h = 240, 74
        x = max(4, min(WINDOW_W - w - 4, btn.centerx - w // 2))
        y = btn.top - h - 6
        popup = pygame.Rect(x, y, w, h)
        labels = [("-5", -5), ("-1", -1), ("+1", 1), ("+5", 5)]
        bw, bh, gap = 42, 24, 6
        total_w = len(labels) * bw + (len(labels) - 1) * gap
        start_x = x + (w - total_w) // 2
        row_y = y + 40
        buttons = {}
        for i, (label, delta) in enumerate(labels):
            buttons[delta] = pygame.Rect(start_x + i * (bw + gap), row_y, bw, bh)
        return popup, buttons

    def _light_popup_geometry(self):
        btn = self.tool_rects.get(TOOL_TRAFFIC_LIGHT)
        if btn is None:
            return None, {}, {}
        w, h = 302, 78
        x = max(4, min(WINDOW_W - w - 4, btn.centerx - w // 2))
        y = btn.top - h - 6
        popup = pygame.Rect(x, y, w, h)
        bw, bh, gap = 30, 22, 4
        start_x = x + 82
        ns_buttons = {}
        ew_buttons = {}
        for i, (label, delta) in enumerate(LIGHT_DELTAS):
            bx = start_x + i * (bw + gap)
            ns_buttons[delta] = pygame.Rect(bx, y + 6, bw, bh)
            ew_buttons[delta] = pygame.Rect(bx, y + 40, bw, bh)
        return popup, ns_buttons, ew_buttons

    def _selected_light_cell(self):
        cell_pos = self.input_handler.selected_light_cell
        if cell_pos is None:
            return None
        cell = self.input_handler.state.get(*cell_pos)
        if cell is None or not cell.traffic_light:
            return None
        return cell

    def handle_event(self, event, manager):
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            btype = self._active_building_type()
            if btype is not None:
                # В открытом состоянии клик по кружку закрывает панель
                if self.contrast_open and self._in_contrast_knob(event.pos):
                    self.contrast_open = False
                    self.contrast_dragging = False
                    return True

                if self._in_contrast_shape(event.pos):
                    if self.contrast_open:
                        track = self._contrast_track_rect()
                        # Трек (и окрестность) — тащим ползунок
                        if event.pos[0] <= track.right + 8:
                            self._set_contrast_from_y(event.pos[1])
                            self.contrast_dragging = True
                            return True
                        # Клик в правой части овала — закрыть
                        self.contrast_open = False
                        return True
                    else:
                        self.contrast_open = True
                        return True
                elif self.contrast_open:
                    self.contrast_open = False

            if self.input_handler.tool == TOOL_BUS_STOP:
                popup, buttons = self._bus_popup_geometry()
                if popup and popup.collidepoint(event.pos):
                    for delta, rect in buttons.items():
                        if rect.collidepoint(event.pos):
                            manager.change_bus_interval(delta)
                            break
                    return True

            if self.input_handler.tool == TOOL_TRAFFIC_LIGHT:
                cell = self._selected_light_cell()
                if cell is not None:
                    popup, ns_buttons, ew_buttons = self._light_popup_geometry()
                    if popup and popup.collidepoint(event.pos):
                        for delta, rect in ns_buttons.items():
                            if rect.collidepoint(event.pos):
                                cell.light_ns_time = max(2.0, min(120.0, cell.light_ns_time + delta))
                                return True
                        for delta, rect in ew_buttons.items():
                            if rect.collidepoint(event.pos):
                                cell.light_ew_time = max(2.0, min(120.0, cell.light_ew_time + delta))
                                return True
                        return True

            if self.rect.collidepoint(event.pos):
                for tool, rect, _ in self.buttons:
                    if rect.collidepoint(event.pos):
                        self.input_handler.tool = tool
                        if tool not in (TOOL_RESIDENTIAL, TOOL_OFFICE, TOOL_COMMERCIAL):
                            self.contrast_open = False
                        if tool != TOOL_TRAFFIC_LIGHT:
                            self.input_handler.selected_light_cell = None
                        return True
                return True
        elif event.type == pygame.MOUSEMOTION and self.contrast_dragging:
            self._set_contrast_from_y(event.pos[1])
            return True
        elif event.type == pygame.MOUSEBUTTONUP and event.button == 1:
            self.contrast_dragging = False
        return False

    def _draw_delta_buttons(self, buttons):
        for delta, rect in buttons.items():
            pygame.draw.rect(self.screen, (70, 70, 90), rect)
            pygame.draw.rect(self.screen, (120, 120, 140), rect, 1)
            txt_label = {5: "+5", 2: "+2", 1: "+1", -1: "-1", -2: "-2", -5: "-5"}[delta]
            txt = self.font.render(txt_label, True, (230, 230, 230))
            self.screen.blit(txt, (rect.x + (rect.w - txt.get_width()) // 2,
                                   rect.y + (rect.h - txt.get_height()) // 2))

    def _draw_contrast_shape(self):
        w, h, cy = self._contrast_shape_params()
        btype = self._active_building_type()
        val = self.input_handler.state.building_contrast.get(btype, 1.0)

        # Заливка полуовала
        points = [(0, cy - h)]
        steps = 28
        for i in range(steps + 1):
            ang = -math.pi / 2 + math.pi * i / steps
            points.append((w * math.cos(ang), cy + h * math.sin(ang)))
        points.append((0, cy + h))
        pygame.draw.polygon(self.screen, (25, 25, 34), points)

        # Контур полуовала и вертикальный край
        outline_col = (230, 230, 230) if not self.contrast_open else (245, 245, 245)
        rect = pygame.Rect(-w, cy - h, w * 2, h * 2)
        pygame.draw.arc(self.screen, outline_col, rect, -math.pi / 2, math.pi / 2, 3)
        pygame.draw.line(self.screen, outline_col, (0, cy - h), (0, cy + h), 2)

        kx, ky = self._contrast_knob_pos()
        if not self.contrast_open:
            pygame.draw.circle(self.screen, outline_col, (int(kx), int(ky)), 4, 2)
            return

        # Открытое состояние
        track = self._contrast_track_rect()

        # Цифра: левее трека и чуть ниже верхнего края, где дуга шире
        font_val = pygame.font.SysFont("arial", 14)
        txt_val = font_val.render(f"{val:.2f}", True, (90, 140, 255))
        val_x = 5
        val_y = cy - h + 26
        self.screen.blit(txt_val, (val_x, val_y))

        # Трек
        pygame.draw.rect(self.screen, (130, 130, 135), track)
        frac = (val - CONTRAST_MIN) / max(1e-6, (CONTRAST_MAX - CONTRAST_MIN))
        frac = max(0.0, min(1.0, frac))
        knob_y = int(track.y + (1.0 - frac) * track.h)

        # Синее заполнение ниже бегунка
        if knob_y < track.bottom:
            pygame.draw.rect(self.screen, (70, 110, 235),
                             (track.x, knob_y, track.w, track.bottom - knob_y))
        # Синий бегунок
        pygame.draw.circle(self.screen, (70, 110, 235),
                           (track.centerx, knob_y), 6)

        # Кружок-закрывашка справа
        pygame.draw.circle(self.screen, outline_col, (int(kx), int(ky)), 5, 2)

    def render(self, manager=None):
        pygame.draw.rect(self.screen, (20, 20, 25), self.rect)
        for tool, rect, label in self.buttons:
            selected = self.input_handler.tool == tool
            col = (14, 206, 200) if selected else (50, 50, 60)
            pygame.draw.rect(self.screen, col, rect)
            pygame.draw.rect(self.screen, (100, 100, 110), rect, 1)
            text = self.font.render(label, True, (230, 230, 230))
            self.screen.blit(text, (rect.x + (rect.w - text.get_width()) // 2,
                                    rect.y + (rect.h - text.get_height()) // 2))

        btype = self._active_building_type()
        if btype is not None:
            self._draw_contrast_shape()

        if manager is not None and self.input_handler.tool == TOOL_BUS_STOP:
            popup, buttons = self._bus_popup_geometry()
            if popup:
                pygame.draw.rect(self.screen, (35, 35, 45), popup)
                pygame.draw.rect(self.screen, (110, 110, 130), popup, 1)
                label = self.font.render(
                    f"Интервал автобуса: {manager.bus_interval:.0f} с", True, (230, 230, 230)
                )
                self.screen.blit(label, (popup.x + 10, popup.y + 8))
                self._draw_delta_buttons(buttons)

        if self.input_handler.tool == TOOL_TRAFFIC_LIGHT:
            cell = self._selected_light_cell()
            if cell is not None:
                popup, ns_buttons, ew_buttons = self._light_popup_geometry()
                if popup:
                    pygame.draw.rect(self.screen, (35, 35, 45), popup)
                    pygame.draw.rect(self.screen, (110, 110, 130), popup, 1)
                    ns_label = self.font.render(f"С-Ю: {cell.light_ns_time:.0f}с", True, (230, 230, 230))
                    ew_label = self.font.render(f"З-В: {cell.light_ew_time:.0f}с", True, (230, 230, 230))
                    self.screen.blit(ns_label, (popup.x + 10, popup.y + 9))
                    self.screen.blit(ew_label, (popup.x + 10, popup.y + 43))
                    self._draw_delta_buttons(ns_buttons)
                    self._draw_delta_buttons(ew_buttons)
