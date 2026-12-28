import sys
import pygame
from game.config import WINDOW_W, WINDOW_H, BG_COLOR, FPS
from game.state import GameState
from game.camera import Camera
from game.renderer import Renderer
from game.input_handler import InputHandler
from traffic.manager import TrafficManager
from ui.toolbar import Toolbar
from ui.hud import HUD
from save.save_manager import SaveManager


def main():
    pygame.init()
    screen = pygame.display.set_mode((WINDOW_W, WINDOW_H))
    pygame.display.set_caption("Trafficar")
    clock = pygame.time.Clock()

    state = GameState()
    camera = Camera()
    manager = TrafficManager(state)
    input_handler = InputHandler(state, camera, manager)
    renderer = Renderer(screen, camera)
    toolbar = Toolbar(screen, input_handler)
    hud = HUD(screen)
    save_manager = SaveManager(state)

    paused = False
    time_scale = 1.0
    running = True

    while running:
        real_dt = clock.tick(FPS) / 1000.0

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            elif toolbar.handle_event(event, manager):
                continue
            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    running = False
                elif event.key == pygame.K_SPACE:
                    paused = not paused
                elif event.key == pygame.K_1:
                    time_scale = 1.0
                elif event.key == pygame.K_2:
                    time_scale = 2.0
                elif event.key == pygame.K_3:
                    time_scale = 4.0
                elif event.key == pygame.K_TAB:
                    manager.spawn_bus()
                elif event.key == pygame.K_F5:
                    save_manager.save("city.json", manager)
                elif event.key == pygame.K_F9:
                    save_manager.load("city.json", manager)
                elif event.key == pygame.K_c:
                    manager.cars.clear()
            elif hud.handle_event(event, manager):
                continue
            elif event.type == pygame.MOUSEWHEEL:
                camera.zoom_at(pygame.mouse.get_pos(), event.y)
            else:
                input_handler.handle_event(event)
                if event.type == pygame.MOUSEBUTTONUP and event.button == 1:
                    input_handler.flush()

        if not paused:
            manager.update(real_dt * time_scale)

        if (input_handler.selected_car is not None
                and input_handler.selected_car not in manager.cars):
            input_handler.selected_car.selected = False
            input_handler.selected_car = None

        screen.fill(BG_COLOR)
        renderer.render(state, manager, input_handler)
        toolbar.render(manager)
        hud.render(clock.get_fps(), paused, time_scale,
                   input_handler.selected_car, len(manager.cars),
                   manager, input_handler.hover_cell, state,
                   input_handler.hover_side)
        pygame.display.flip()

    pygame.quit()
    sys.exit()


if __name__ == "__main__":
    main()