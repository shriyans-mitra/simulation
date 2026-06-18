"""Entry point — wires the layers together.

    setup panel  ->  build World  ->  live loop (tick + log + render + live
    controls)  ->  on quit, show matplotlib summary graphs.

The simulation window has the grid on the left and a live control panel on the
right: drag a slider to change a tunable parameter mid-run, or Pause/Resume
(button or Spacebar).

Run with:  python main.py
"""

import pygame

import config
import panel
from controls import ControlPanel
from logger import Logger
from renderer import Renderer
from simulation import World


def main():
    # 1. Setup screen -> initial parameters (None if the window was closed).
    params = panel.run()
    if params is None:
        return

    # 2. Build the world and logger.
    pygame.init()
    world = World(params)
    logger = Logger()

    # 3. Open the live window: grid on the left, control panel strip on the
    #    right (sized so both fit vertically).
    cell_px = config.CELL_PIXELS
    grid_w_px = world.W * cell_px
    grid_h_px = world.H * cell_px
    controls = ControlPanel(world, x=grid_w_px, width=config.PANEL_W)
    renderer = Renderer(world, panel_width=config.PANEL_W,
                        min_height=controls.height)
    font = pygame.font.SysFont("menlo", 14)
    title_font = pygame.font.SysFont("menlo", 16, bold=True)
    clock = pygame.time.Clock()

    # In mouse mode the user paints food by clicking / dragging over the grid.
    mouse_mode = world.p.get("food_mode") == config.FOOD_MODE_MOUSE
    if mouse_mode:
        pygame.display.set_caption(
            "Ecosystem Simulation — click / drag the grid to add food")
    painting = False

    def in_grid(pos):
        return pos[0] < grid_w_px and pos[1] < grid_h_px

    def cell_at(pos):
        return pos[0] // cell_px, pos[1] // cell_px

    # 4. Main loop until the window is closed (or Esc pressed).
    running = True
    while running:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            elif event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
                running = False
            elif event.type == pygame.KEYDOWN and event.key == pygame.K_SPACE:
                controls.paused = not controls.paused
            elif (mouse_mode and event.type == pygame.MOUSEBUTTONDOWN
                  and event.button == 1 and in_grid(event.pos)):
                painting = True                     # start painting food
                world.add_food(*cell_at(event.pos))
            elif mouse_mode and event.type == pygame.MOUSEMOTION and painting:
                if in_grid(event.pos):
                    world.add_food(*cell_at(event.pos))
            elif event.type == pygame.MOUSEBUTTONUP and event.button == 1:
                painting = False
                controls.handle_event(event)        # release any slider drag
            else:
                controls.handle_event(event)        # panel clicks / live drags

        # Reset: start a fresh run from tick 0 using the parameters as they
        # currently stand (grid size unchanged, so the window stays the same).
        if controls.reset_requested:
            controls.reset_requested = False
            world = World(dict(world.p))
            logger = Logger()                       # graphs start over too
            controls.bind_world(world)

        if controls.paused:
            stats = world.stats()                   # frozen: don't advance/log
        else:
            world.tick()
            stats = logger.record(world)

        renderer.draw(world, stats)                 # grid region
        controls.draw(renderer.screen, font, title_font)   # panel region
        pygame.display.flip()
        clock.tick(config.TARGET_FPS)

    # 5. Tear down pygame, then show the summary graphs.
    pygame.quit()
    logger.show_plots()


if __name__ == "__main__":
    main()
