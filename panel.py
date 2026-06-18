"""Setup screen.

Builds one horizontal slider per entry in config.PARAMS (labelled, value
shown, min/max respected, snapping to integers where is_integer), plus a
radio-style selector for the food-spawning mode (config.FOOD_MODES).  ``run()``
blocks until the user clicks Start — returning the chosen {key: value} dict
(including "food_mode") — or closes the window, returning None.
"""

import pygame

import config

ROW_H = 46
PAD = 20
LABEL_W = 210
SLIDER_W = 240
VALUE_W = 70
KNOB_R = 9


class Slider:
    def __init__(self, spec, x, y, w=SLIDER_W):
        self.key, self.label, self.lo, self.hi, self.default, self.is_int = spec
        self.x = x          # left edge of the track
        self.y = y          # vertical centre of the track
        self.w = w
        self.value = float(self.default)
        self.dragging = False

    @property
    def track_rect(self):
        return pygame.Rect(self.x, self.y - 3, self.w, 6)

    def knob_x(self):
        span = self.hi - self.lo
        frac = (self.value - self.lo) / span if span else 0.0
        return int(self.x + frac * self.w)

    def set_from_mouse(self, mx):
        span = self.hi - self.lo
        frac = max(0.0, min(1.0, (mx - self.x) / self.w))
        val = self.lo + frac * span
        if self.is_int:
            val = round(val)
        self.value = max(self.lo, min(self.hi, val))

    def hit(self, mx, my):
        # Generous hit box around both knob and track.
        if self.track_rect.inflate(KNOB_R * 2, 18).collidepoint(mx, my):
            return True
        kx = self.knob_x()
        return (mx - kx) ** 2 + (my - self.y) ** 2 <= (KNOB_R + 5) ** 2

    def out_value(self):
        return int(round(self.value)) if self.is_int else float(self.value)


def run():
    pygame.init()

    sliders = []
    x = PAD + LABEL_W
    y = PAD + 18
    for spec in config.PARAMS:
        sliders.append(Slider(spec, x, y))
        y += ROW_H

    width = PAD + LABEL_W + SLIDER_W + VALUE_W + PAD

    # Food-spawning mode selector (radio buttons) beneath the sliders.
    selected_mode = config.FOOD_MODE_DEFAULT
    mode_label_y = y + 6
    y += 30
    mode_buttons = []                         # list of (mode_key, label, rect)
    for mode_key, mode_label in config.FOOD_MODES:
        mode_buttons.append(
            (mode_key, mode_label, pygame.Rect(PAD, y, width - 2 * PAD, 32)))
        y += 38

    button_rect = pygame.Rect(width // 2 - 70, y + 10, 140, 42)
    height = button_rect.bottom + PAD

    screen = pygame.display.set_mode((width, height))
    pygame.display.set_caption("Ecosystem Simulation — setup")
    font = pygame.font.SysFont("menlo", 15)
    big = pygame.font.SysFont("menlo", 18, bold=True)
    clock = pygame.time.Clock()

    while True:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                pygame.quit()
                return None
            elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                if button_rect.collidepoint(event.pos):
                    result = {s.key: s.out_value() for s in sliders}
                    result["food_mode"] = selected_mode
                    return result
                for mode_key, _label, rect in mode_buttons:
                    if rect.collidepoint(event.pos):
                        selected_mode = mode_key
                        break
                for s in sliders:
                    if s.hit(*event.pos):
                        s.dragging = True
                        s.set_from_mouse(event.pos[0])
            elif event.type == pygame.MOUSEBUTTONUP and event.button == 1:
                for s in sliders:
                    s.dragging = False
            elif event.type == pygame.MOUSEMOTION:
                for s in sliders:
                    if s.dragging:
                        s.set_from_mouse(event.pos[0])

        mouse = pygame.mouse.get_pos()
        screen.fill(config.COLOR_PANEL_BG)
        for s in sliders:
            _draw_slider(screen, font, s)

        # Food-spawning mode: the selected option is filled, others outlined.
        mlabel = font.render("Food spawning:", True, config.COLOR_TEXT)
        screen.blit(mlabel, (PAD, mode_label_y))
        for mode_key, mode_label, rect in mode_buttons:
            chosen = (mode_key == selected_mode)
            if chosen:
                pygame.draw.rect(screen, config.COLOR_SLIDER_FILL, rect, border_radius=6)
            else:
                pygame.draw.rect(screen, config.COLOR_SLIDER_TRACK, rect, border_radius=6)
                pygame.draw.rect(screen, config.COLOR_SLIDER_FILL, rect, width=2, border_radius=6)
            txt_color = config.COLOR_BUTTON_TEXT if chosen else config.COLOR_TEXT
            mtxt = font.render(mode_label, True, txt_color)
            screen.blit(mtxt, mtxt.get_rect(center=rect.center))

        hover = button_rect.collidepoint(mouse)
        pygame.draw.rect(
            screen,
            config.COLOR_BUTTON_HOVER if hover else config.COLOR_BUTTON,
            button_rect,
            border_radius=6,
        )
        label = big.render("Start", True, config.COLOR_BUTTON_TEXT)
        screen.blit(label, label.get_rect(center=button_rect.center))

        pygame.display.flip()
        clock.tick(60)


def _draw_slider(screen, font, s):
    # Label (left).
    lbl = font.render(s.label, True, config.COLOR_TEXT)
    screen.blit(lbl, (PAD, s.y - lbl.get_height() // 2))

    # Track + filled portion up to the knob.
    pygame.draw.rect(screen, config.COLOR_SLIDER_TRACK, s.track_rect, border_radius=3)
    kx = s.knob_x()
    fill_w = max(0, kx - s.x)
    if fill_w:
        pygame.draw.rect(
            screen, config.COLOR_SLIDER_FILL,
            pygame.Rect(s.x, s.y - 3, fill_w, 6), border_radius=3)

    # Knob.
    pygame.draw.circle(screen, config.COLOR_SLIDER_KNOB, (kx, s.y), KNOB_R)

    # Current value (right).
    vtxt = font.render(str(s.out_value()), True, config.COLOR_TEXT)
    screen.blit(vtxt, (s.x + s.w + 14, s.y - vtxt.get_height() // 2))
