"""Live pygame view of the world.

Reads World state only — it must NEVER mutate the simulation.  Each frame
draws food, agents (coloured by sex) and a text readout into the grid region.

The window can reserve a strip on the right for the live control panel
(controls.py); the renderer only paints the grid region and leaves compositing
the panel and flipping the display to the caller (main.py).
"""

import numpy as np
import pygame

import config


class Renderer:
    def __init__(self, world, panel_width=0, min_height=0):
        self.cell = config.CELL_PIXELS
        self.grid_w_px = world.W * self.cell
        self.grid_h_px = world.H * self.cell
        self.width = self.grid_w_px + panel_width
        self.height = max(self.grid_h_px, min_height)
        self.screen = pygame.display.set_mode((self.width, self.height))
        pygame.display.set_caption("Ecosystem Simulation")
        self.font = pygame.font.SysFont("menlo", 14)

    def draw(self, world, stats):
        # Paint the whole grid column (including any area below the grid, when
        # the panel is taller) with the background; the panel owns its strip.
        self.screen.fill(config.COLOR_BG,
                         pygame.Rect(0, 0, self.grid_w_px, self.height))

        # Compose the grid one pixel per cell in a numpy buffer, then scale it
        # up in a single blit.  This is O(cells + agents) in vectorised numpy
        # instead of a Python `screen.fill` per food cell and per agent, which
        # is what lets the view keep up at the 10k-agent target.
        grid = np.empty((world.H, world.W, 3), dtype=np.uint8)
        grid[:] = config.COLOR_BG
        grid[world.food] = config.COLOR_FOOD

        # Agents painted over food, coloured by sex (0 male = blue, 1 female =
        # pink).  Assigning the whole index array at once means that, where
        # agents share a cell, the highest-index agent wins — matching the old
        # per-agent loop in which the last draw covered the earlier ones.
        if world.x.size:
            colors = np.empty((world.x.size, 3), dtype=np.uint8)
            male = world.sex == 0
            colors[male] = config.COLOR_MALE
            colors[~male] = config.COLOR_FEMALE
            grid[world.y, world.x] = colors

        # surfarray wants (width, height, 3); the buffer is [row=y, col=x].
        surf = pygame.surfarray.make_surface(grid.transpose(1, 0, 2))
        scaled = pygame.transform.scale(surf, (self.grid_w_px, self.grid_h_px))
        self.screen.blit(scaled, (0, 0))

        self._draw_readout(stats)
        # Note: no display.flip() here — main.py composes the control panel on
        # top of the same surface, then flips once per frame.

    def _draw_readout(self, stats):
        lines = [
            f"tick: {stats['tick']}",
            f"pop:  {stats['population']}",
            f"food: {stats['food_count']}",
            f"avg health: {stats['avg_health']:.1f}",
        ]
        x, y = 6, 6
        for line in lines:
            # Draw a 1px black shadow first so text stays legible over agents.
            shadow = self.font.render(line, True, (0, 0, 0))
            surf = self.font.render(line, True, config.COLOR_TEXT)
            self.screen.blit(shadow, (x + 1, y + 1))
            self.screen.blit(surf, (x, y))
            y += 18
