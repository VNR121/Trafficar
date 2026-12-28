from game.config import (CELL_SIZE, GRID_W, GRID_H, WINDOW_W, WINDOW_H,
                         TOOLBAR_HEIGHT, MIN_ZOOM, MAX_ZOOM, ZOOM_STEP)


class Camera:
    """Камера: мировые координаты (пиксели) ↔ экранные."""
    def __init__(self):
        self.zoom = 1.0
        # Центрируем камеру на игровом поле при запуске
        world_w = GRID_W * CELL_SIZE
        world_h = GRID_H * CELL_SIZE
        view_h = WINDOW_H - TOOLBAR_HEIGHT
        self.x = (world_w - WINDOW_W / self.zoom) / 2.0
        self.y = (world_h - view_h / self.zoom) / 2.0

    def world_to_screen(self, wx, wy):
        return int((wx - self.x) * self.zoom), int((wy - self.y) * self.zoom)

    def screen_to_world(self, sx, sy):
        return sx / self.zoom + self.x, sy / self.zoom + self.y

    def screen_to_cell(self, sx, sy):
        wx, wy = self.screen_to_world(sx, sy)
        return int(wx // CELL_SIZE), int(wy // CELL_SIZE)

    def pan(self, dx, dy):
        self.x -= dx / self.zoom
        self.y -= dy / self.zoom

    def zoom_at(self, screen_pos, delta):
        wx, wy = self.screen_to_world(*screen_pos)
        self.zoom = max(MIN_ZOOM, min(MAX_ZOOM, self.zoom + delta * ZOOM_STEP))
        self.x = wx - screen_pos[0] / self.zoom
        self.y = wy - screen_pos[1] / self.zoom