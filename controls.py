"""Live, in-simulation control panel.

Unlike panel.py (the pre-run setup screen), this panel lives inside the running
simulation window and MUTATES ``world.p`` as the user drags sliders — so the
tunable parameters take effect on the very next tick.  It also offers a
Pause/Resume button.

Only non-structural parameters are exposed (config.live_params()); grid size and
starting population only matter at construction and are set on the setup screen.

This is the one component that deliberately mutates the world from the UI side;
the renderer stays strictly read-only.
"""

import pygame

import config
from panel import KNOB_R, Slider

MARGIN = 16
TITLE_H = 30
ROW_PITCH = 48          # vertical space per slider row (label + track)
TRACK_DROP = 26         # track centre sits this far below the row's label
VALUE_W = 46            # room reserved at the right for the value readout
BTN_H = 40


class ControlPanel:
    def __init__(self, world, x, width):
        self.world = world
        self.x = x              # left edge of the panel within the window
        self.width = width
        self.paused = False
        self.reset_requested = False    # set by the Reset button; main consumes it

        track_w = width - 2 * MARGIN - VALUE_W
        self.sliders = []
        y0 = TITLE_H + MARGIN
        for i, spec in enumerate(config.live_params()):
            row_top = y0 + i * ROW_PITCH
            s = Slider(spec, x + MARGIN, row_top + TRACK_DROP, w=track_w)
            s.value = float(world.p[s.key])      # seed from the chosen value
            self.sliders.append(s)

        # Two side-by-side buttons on one row: Pause/Resume and Reset.
        bottom = y0 + len(self.sliders) * ROW_PITCH
        gap = 10
        half = (width - 2 * MARGIN - gap) // 2
        self.pause_rect = pygame.Rect(x + MARGIN, bottom + 6, half, BTN_H)
        self.reset_rect = pygame.Rect(
            x + MARGIN + half + gap, bottom + 6, half, BTN_H)
        self.height = self.pause_rect.bottom + MARGIN

    def bind_world(self, world):
        """Point the panel at a new World (after a reset).  Slider positions
        are left as-is: the new world is built from these same values."""
        self.world = world

    # ------------------------------------------------------------------ #
    # Input — drives world.p directly
    # ------------------------------------------------------------------ #
    def handle_event(self, event):
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if self.pause_rect.collidepoint(event.pos):
                self.paused = not self.paused
                return
            if self.reset_rect.collidepoint(event.pos):
                self.reset_requested = True
                return
            for s in self.sliders:
                if s.hit(*event.pos):
                    s.dragging = True
                    s.set_from_mouse(event.pos[0])
                    self._apply(s)
        elif event.type == pygame.MOUSEBUTTONUP and event.button == 1:
            for s in self.sliders:
                s.dragging = False
        elif event.type == pygame.MOUSEMOTION:
            for s in self.sliders:
                if s.dragging:
                    s.set_from_mouse(event.pos[0])
                    self._apply(s)

    def _apply(self, slider):
        # World.tick() reads world.p every step, so this is picked up next tick.
        self.world.p[slider.key] = slider.out_value()

    # ------------------------------------------------------------------ #
    # Drawing
    # ------------------------------------------------------------------ #
    def draw(self, screen, font, title_font):
        screen.fill(config.COLOR_PANEL_BG,
                    pygame.Rect(self.x, 0, self.width, screen.get_height()))

        title = title_font.render("Live controls", True, config.COLOR_TEXT)
        screen.blit(title, (self.x + MARGIN, MARGIN // 2 + 2))

        for s in self.sliders:
            self._draw_slider(screen, font, s)

        mouse = pygame.mouse.get_pos()
        self._draw_button(
            screen, title_font, self.pause_rect,
            "Resume" if self.paused else "Pause",
            config.COLOR_BUTTON, config.COLOR_BUTTON_HOVER, mouse)
        self._draw_button(
            screen, title_font, self.reset_rect, "Reset",
            config.COLOR_RESET, config.COLOR_RESET_HOVER, mouse)

    @staticmethod
    def _draw_button(screen, font, rect, text, base, hover_color, mouse):
        color = hover_color if rect.collidepoint(mouse) else base
        pygame.draw.rect(screen, color, rect, border_radius=6)
        label = font.render(text, True, config.COLOR_BUTTON_TEXT)
        screen.blit(label, label.get_rect(center=rect.center))

    def _draw_slider(self, screen, font, s):
        # Label on the line above the track; value to the track's right.
        lbl = font.render(s.label, True, config.COLOR_TEXT)
        screen.blit(lbl, (s.x, s.y - TRACK_DROP))
        val = font.render(str(s.out_value()), True, config.COLOR_TEXT)
        screen.blit(val, (s.x + s.w + 8, s.y - val.get_height() // 2))

        pygame.draw.rect(screen, config.COLOR_SLIDER_TRACK, s.track_rect,
                         border_radius=3)
        kx = s.knob_x()
        fill_w = max(0, kx - s.x)
        if fill_w:
            pygame.draw.rect(screen, config.COLOR_SLIDER_FILL,
                             pygame.Rect(s.x, s.y - 3, fill_w, 6), border_radius=3)
        pygame.draw.circle(screen, config.COLOR_SLIDER_KNOB, (kx, s.y), KNOB_R)
