"""White snowflakes drift down and build a pile that sheds its bottom row."""

import random

from patterns.base import Pattern, WIDTH, HEIGHT, xy_to_index


STEP_FRAMES = 6
SPAWN_CHANCE = 0.35
MAX_SETTLED_FLAKES = 75


class Snowfall(Pattern):
    name = "Snowfall"

    def __init__(self):
        super().__init__()
        self.snow = [[0 for _ in range(HEIGHT)] for _ in range(WIDTH)]
        self.flakes: list[tuple[int, int, int]] = []

    def _step(self):
        occupied = {(x, y) for x, y, _ in self.flakes}
        falling = []
        for x, y, brightness in self.flakes:
            occupied.remove((x, y))
            if y == HEIGHT - 1 or self.snow[x][y + 1]:
                self.snow[x][y] = brightness
                if sum(bool(cell) for column in self.snow for cell in column) >= MAX_SETTLED_FLAKES:
                    for column in self.snow:
                        column[:] = [0] + column[:-1]
                continue

            drift = random.choice((-1, 0, 0, 0, 0, 0, 0, 0, 0, 1))
            next_x = max(0, min(WIDTH - 1, x + drift))
            if self.snow[next_x][y + 1] or (next_x, y + 1) in occupied:
                next_x = x
            if (next_x, y + 1) not in occupied:
                x, y = next_x, y + 1
            occupied.add((x, y))
            falling.append((x, y, brightness))
        self.flakes = falling

        if random.random() < SPAWN_CHANCE:
            x = random.randrange(WIDTH)
            if not self.snow[x][0] and (x, 0) not in occupied:
                self.flakes.append((x, 0, random.randint(200, 255)))

    def update(self, leds: list, frame: int) -> None:
        if frame % STEP_FRAMES == 0:
            self._step()

        for x in range(WIDTH):
            for y in range(HEIGHT):
                brightness = self.snow[x][y]
                leds[xy_to_index(x, y)] = (brightness,) * 3
        for x, y, brightness in self.flakes:
            leds[xy_to_index(x, y)] = (brightness,) * 3
