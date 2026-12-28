import pygame
from game.config import WINDOW_W, MAX_CARS_LIMIT, ROAD


class HUD:
    def __init__(self, screen):
        self.screen = screen
        self.font = pygame.font.SysFont("arial", 12)
        self.slider_rect = pygame.Rect(WINDOW_W - 265, 10, 250, 50)
        self.track_rect = pygame.Rect(self.slider_rect.x + 12,
                                      self.slider_rect.y + 32,
                                      self.slider_rect.w - 24, 6)
        self.dragging = False

    def _value_from_x(self, x):
        t = (x - self.track_rect.x) / max(1, self.track_rect.w)
        t = max(0.0, min(1.0, t))
        return int(round(t * MAX_CARS_LIMIT))

    def handle_event(self, event, manager):
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if self.slider_rect.collidepoint(event.pos):
                self.dragging = True
                manager.set_max_cars(self._value_from_x(event.pos[0]))
                return True
        elif event.type == pygame.MOUSEMOTION and self.dragging:
            manager.set_max_cars(self._value_from_x(event.pos[0]))
            return True
        elif event.type == pygame.MOUSEBUTTONUP and event.button == 1 and self.dragging:
            self.dragging = False
            return True
        return False

    def render(self, fps, paused, time_scale, selected_car, n_cars,
               manager, hover_cell=None, state=None, hover_side='N'):
        lines = [
            f"FPS: {int(fps)}",
            f"Машин: {n_cars} / {manager.max_cars}",
            f"Время: {'пауза' if paused else f'x{time_scale:.1f}'}",
            "Space — пауза | 1/2/3 — скорость | Tab — +авто | F5/F9 — сохр/загр",
            "Светофор: ЛКМ — выбрать | Shift+ЛКМ — убрать | Время — в окне",
        ]
        if selected_car:
            lines.append(f"Машина: путь {len(selected_car.path)} кл., скор. {selected_car.speed:.0f}")
        if state is not None and hover_cell is not None:
            cx, cy = hover_cell
            cell = state.get(cx, cy)
            if cell is not None and cell.kind == ROAD:
                if cell.traffic_light:
                    phase = "С-Ю" if cell.light_phase == 0 else "З-В"
                    lines.append(f"Светофор: С-Ю {cell.light_ns_time:.0f}с | З-В {cell.light_ew_time:.0f}с | {phase}")
                else:
                    sp = cell.side_priorities
                    lines.append(f"Стороны: С={sp.get('N',2)} В={sp.get('E',2)} Ю={sp.get('S',2)} З={sp.get('W',2)}")

        y = 6
        for line in lines:
            text = self.font.render(line, True, (230, 230, 230))
            bg = pygame.Surface((text.get_width() + 6, text.get_height() + 2), pygame.SRCALPHA)
            bg.fill((0, 0, 0, 110))
            self.screen.blit(bg, (5, y - 1))
            self.screen.blit(text, (8, y))
            y += text.get_height() + 4

        panel = pygame.Surface((self.slider_rect.w, self.slider_rect.h), pygame.SRCALPHA)
        panel.fill((0, 0, 0, 130))
        self.screen.blit(panel, self.slider_rect.topleft)
        label = self.font.render(f"Лимит машин: {manager.max_cars}", True, (230, 230, 230))
        self.screen.blit(label, (self.slider_rect.x + 12, self.slider_rect.y + 8))

        pygame.draw.rect(self.screen, (60, 60, 70), self.track_rect, border_radius=3)
        frac = manager.max_cars / max(1, MAX_CARS_LIMIT)
        fill_w = int(self.track_rect.w * frac)
        if fill_w > 0:
            pygame.draw.rect(self.screen, (80, 140, 220),
                             (self.track_rect.x, self.track_rect.y, fill_w, self.track_rect.h),
                             border_radius=3)
        knob_x = self.track_rect.x + fill_w
        knob_y = self.track_rect.y + self.track_rect.h // 2
        pygame.draw.circle(self.screen, (240, 240, 240), (knob_x, knob_y), 7)
