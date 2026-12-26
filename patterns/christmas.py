"""Christmas-themed simulator patterns with soft fades and gentle motion."""

from dataclasses import dataclass
import math
import random

from patterns.base import HEIGHT, NUM_LEDS, WIDTH, Pattern, hsv_to_rgb, xy_to_index
from patterns.bokeh import Orb
from simulator.fastled_noise import inoise8_fixed


TWINKLE_PALETTE = ((0, 245), (85, 245), (30, 55))


class _ChristmasOrb(Orb):
    def reset(self):
        super().reset()
        self.hue, self.sat = random.choice(
            (TWINKLE_PALETTE[0],) * 5
            + (TWINKLE_PALETTE[1],) * 5
            + (TWINKLE_PALETTE[2],)
        )
        self.sleep_frames = random.randint(240, 900)
        self.fade_in_duration = random.randint(60, 150)
        self.hold_duration = random.randint(20, 70)
        self.fade_out_duration = random.randint(80, 180)
        self.blooms = False
        self.bloom_amount = 0


class ChristmasTwinkles(Pattern):
    name = "Christmas Twinkles"

    def __init__(self):
        super().__init__()
        self.orbs = [_ChristmasOrb() for _ in range(NUM_LEDS)]
        for orb in self.orbs:
            orb.sleep_frames = random.randint(0, 480)

    def update(self, leds: list, frame: int) -> None:
        for index, orb in enumerate(self.orbs):
            leds[index] = orb.update()


@dataclass
class _Spark:
    x: float
    y: float
    speed: float
    lifetime: int
    phase: float
    age: int = 0

    def advance(self):
        self.age += 1
        self.y -= self.speed
        self.x += 0.015 * math.sin(self.age * 0.07 + self.phase)


class Fireplace(Pattern):
    name = "Fireplace"

    def __init__(self):
        super().__init__()
        self.heat = [[0.0 for _ in range(HEIGHT)] for _ in range(WIDTH)]
        self.fuel = [random.uniform(0.15, 1.0) for _ in range(WIDTH)]
        for x, column in enumerate(self.heat):
            column[-1] = self.fuel[x]
        self.shown = [(0.0, 0.0, 0.0)] * NUM_LEDS
        self.sparks: list[_Spark] = []

    def _step(self):
        # Top-to-bottom reads the previous row below, moving heat upward once.
        for y in range(HEIGHT - 1):
            cooling = 0.045 + 0.035 * (HEIGHT - 1 - y) / (HEIGHT - 1)
            for x in range(WIDTH):
                below = (
                    0.9 * self.heat[x][y + 1]
                    + 0.05 * self.heat[max(0, x - 1)][y + 1]
                    + 0.05 * self.heat[min(WIDTH - 1, x + 1)][y + 1]
                )
                self.heat[x][y] = max(0.0, below - cooling)
        for x, column in enumerate(self.heat):
            if random.random() < 0.035:
                self.fuel[x] = random.uniform(0.1, 1.0)
            column[-1] += (self.fuel[x] - column[-1]) * 0.12

    def update(self, leds: list, frame: int) -> None:
        if frame % 3 == 0:
            self._step()

        for x in range(WIDTH):
            for y in range(HEIGHT):
                heat = self.heat[x][y]
                color = hsv_to_rgb(
                    24 * heat * heat, 255, min(255, int(288 * heat))
                )
                index = xy_to_index(x, y)
                shown = tuple(a + (b - a) * 0.25 for a, b in zip(self.shown[index], color))
                self.shown[index] = shown
                leds[index] = tuple(int(channel) for channel in shown)

        for spark in self.sparks:
            spark.advance()
        self.sparks = [
            spark for spark in self.sparks
            if spark.age < spark.lifetime and spark.y >= 0
        ]
        if len(self.sparks) < 3 and random.random() < 0.008:
            self.sparks.append(_Spark(
                random.uniform(1, WIDTH - 2), HEIGHT - 3,
                random.uniform(0.04, 0.08), random.randint(100, 180),
                random.uniform(0, math.tau),
            ))

        for spark in self.sparks:
            fade = 0.6 * math.sin(math.pi * spark.age / spark.lifetime)
            for x in range(WIDTH):
                for y in range(HEIGHT):
                    distance = (x - spark.x) ** 2 + (y - spark.y) ** 2
                    if distance > 4:
                        continue
                    amount = fade * math.exp(-distance / 0.65)
                    index = xy_to_index(x, y)
                    leds[index] = tuple(
                        min(255, channel + int(glow * amount))
                        for channel, glow in zip(leds[index], (255, 155, 35))
                    )


@dataclass
class _Candle:
    x: float
    y: float
    phase: float
    slow_speed: float
    fast_speed: float

    def brightness(self, frame: int) -> float:
        return (
            0.78
            + 0.12 * math.sin(frame * self.slow_speed + self.phase)
            + 0.08 * math.sin(frame * self.fast_speed + self.phase * 1.7)
        )


class Candlelight(Pattern):
    name = "Candlelight"

    def __init__(self):
        super().__init__()
        self.candles = [
            _Candle(x, y, random.uniform(0, math.tau),
                    random.uniform(0.025, 0.045), random.uniform(0.07, 0.11))
            for x, y in ((3.0, 10.0), (7.5, 6.0), (12.0, 11.0))
        ]

    def update(self, leds: list, frame: int) -> None:
        leds[:] = [(0, 0, 0)] * NUM_LEDS
        for candle in self.candles:
            flicker = candle.brightness(frame)
            cx = candle.x + 0.2 * math.sin(frame * candle.slow_speed + candle.phase)
            cy = candle.y + 0.12 * math.sin(frame * candle.fast_speed + candle.phase)
            for x in range(WIDTH):
                for y in range(HEIGHT):
                    dx, dy = x - cx, y - cy
                    halo = math.exp(-((dx / 2.2) ** 2 + (dy / 3.0) ** 2))
                    core = math.exp(-((dx / 0.65) ** 2 + (dy / 1.4) ** 2))
                    color = hsv_to_rgb(27 + 5 * core, 210 - 100 * core,
                                       int(flicker * (85 * halo + 150 * core)))
                    index = xy_to_index(x, y)
                    leds[index] = tuple(
                        min(255, a + b) for a, b in zip(leds[index], color)
                    )


@dataclass
class _Bulb:
    x: float
    y: float
    color: tuple[int, int, int]
    phase: float
    speed: float

    def brightness(self, frame: int) -> float:
        return 0.35 + 0.65 * (0.5 + 0.5 * math.sin(frame * self.speed + self.phase))


class ChristmasLights(Pattern):
    name = "Christmas Lights"

    def __init__(self):
        super().__init__()
        self.strands = (1.5, 6.5, 11.5)
        palette = ((235, 6, 3), (6, 210, 12), (240, 170, 18), (240, 220, 180))
        self.bulbs = [
            _Bulb(x, base + 2 * math.sin(math.pi * x / (WIDTH - 1)),
                  palette[(strand + index) % len(palette)],
                  random.uniform(0, math.tau), random.uniform(0.012, 0.025))
            for strand, base in enumerate(self.strands)
            for index, x in enumerate(range(1, WIDTH - 1, 3))
        ]

    def update(self, leds: list, frame: int) -> None:
        leds[:] = [(0, 0, 0)] * NUM_LEDS
        for base in self.strands:
            for x in range(WIDTH):
                wire_y = base + 2 * math.sin(math.pi * x / (WIDTH - 1))
                for y in range(HEIGHT):
                    amount = max(0.0, 1.0 - abs(y - wire_y))
                    if amount:
                        leds[xy_to_index(x, y)] = (0, int(9 * amount), int(2 * amount))
        for bulb in self.bulbs:
            brightness = bulb.brightness(frame)
            for x in range(WIDTH):
                for y in range(HEIGHT):
                    distance = (x - bulb.x) ** 2 + (y - bulb.y) ** 2
                    if distance > 2.25:
                        continue
                    amount = brightness * math.exp(-distance / 0.6)
                    index = xy_to_index(x, y)
                    leds[index] = tuple(
                        min(255, a + int(b * amount))
                        for a, b in zip(leds[index], bulb.color)
                    )


class _TreeOrb(_ChristmasOrb):
    def reset(self):
        super().reset()
        self.hue, self.sat = random.choice(((0, 245), (0, 0)))
        self.sleep_frames = random.randint(90, 360)


def _christmas_tree_pixels():
    center = WIDTH // 2
    base_half_width = (round(WIDTH * 2 / 3) - 1) / 2
    return [
        (x, y) for x in range(WIDTH) for y in range(HEIGHT)
        if abs(x - center) <= base_half_width * y / (HEIGHT - 1)
    ]


class ChristmasTree(Pattern):
    name = "Christmas Tree"

    def __init__(self):
        super().__init__()
        self.tree_pixels = _christmas_tree_pixels()
        positions = random.sample(
            [(x, y) for x, y in self.tree_pixels if y >= 2], 18
        )
        self.lights = [(x, y, _TreeOrb()) for x, y in positions]
        for _, _, orb in self.lights:
            orb.sleep_frames = random.randint(0, 240)

    def update(self, leds: list, frame: int) -> None:
        leds[:] = [(0, 0, 0)] * NUM_LEDS
        green = (0, 48, 5)
        for x, y in self.tree_pixels:
            leds[xy_to_index(x, y)] = green
        for x, y, orb in self.lights:
            color = orb.update()
            amount = max(color) / 255
            leds[xy_to_index(x, y)] = tuple(
                min(255, int(a * (1 - amount)) + b)
                for a, b in zip(green, color)
            )


class CandyCane(Pattern):
    name = "Candy Cane"

    def update(self, leds: list, frame: int) -> None:
        red, white, green = (210, 4, 6), (220, 220, 210), (4, 190, 12)
        palette = (white, red, white, green)
        for x in range(WIDTH):
            for y in range(HEIGHT):
                position = (x + y - frame * 0.025) % 16
                stripe = int(position // 4)
                amount = max(0.0, (position % 4 - 2) / 2)
                amount = amount * amount * (3 - 2 * amount)
                leds[xy_to_index(x, y)] = tuple(
                    int(a + (b - a) * amount)
                    for a, b in zip(palette[stripe], palette[(stripe + 1) % 4])
                )


class ChristmasPlaid(Pattern):
    name = "Christmas Plaid"

    def update(self, leds: list, frame: int) -> None:
        red, green, gold = (150, 8, 4), (2, 100, 10), (150, 95, 15)
        for x in range(WIDTH):
            for y in range(HEIGHT):
                px, py = (x - frame * 0.008) % 12, (y - frame * 0.006) % 12
                vertical = max(0.0, min(1.0, 0.5 + 1.5 * math.sin(math.tau * px / 12)))
                horizontal = max(0.0, min(1.0, 0.5 + 1.5 * math.sin(math.tau * py / 12)))
                amount = (vertical + horizontal) / 2
                seam = min(px % 6, 6 - px % 6, py % 6, 6 - py % 6)
                shade = 0.4 + 0.6 * min(1.0, seam / 0.5)
                accent = 0.45 * max(
                    math.exp(-((px - 3) / 0.35) ** 2),
                    math.exp(-((py - 3) / 0.35) ** 2),
                )
                color = tuple(
                    (a + (b - a) * amount) * shade for a, b in zip(green, red)
                )
                leds[xy_to_index(x, y)] = tuple(
                    int(a + (b - a) * accent) for a, b in zip(color, gold)
                )


class ChristmasBauble(Pattern):
    name = "Christmas Bauble"

    def __init__(self):
        super().__init__()
        self.cx = (WIDTH - 1) / 2
        self.cy = 9.0
        self.radius = 5.8

    def update(self, leds: list, frame: int) -> None:
        leds[:] = [(0, 0, 0)] * NUM_LEDS
        time = frame / 60
        lx = -0.5 + 0.12 * math.sin(time * 0.27)
        ly = -0.55 + 0.1 * math.sin(time * 0.21)
        length = math.sqrt(lx * lx + ly * ly + 1)
        lx, ly, lz = lx / length, ly / length, 1 / length
        # Blinn-Phong highlight: halfway between the light and front-facing view.
        half_length = math.sqrt(lx * lx + ly * ly + (lz + 1) ** 2)
        hx, hy, hz = lx / half_length, ly / half_length, (lz + 1) / half_length

        for x in range(WIDTH):
            for y in range(HEIGHT):
                dx, dy = x - self.cx, y - self.cy
                distance = math.hypot(dx, dy)
                coverage = max(0.0, min(1.0, self.radius + 0.5 - distance))
                if not coverage:
                    continue
                normal_radius = max(self.radius, distance)
                nx, ny = dx / normal_radius, dy / normal_radius
                nz = math.sqrt(max(0.0, 1 - nx * nx - ny * ny))
                diffuse = max(0.0, nx * lx + ny * ly + nz * lz)
                body = hsv_to_rgb(0, 245, int(185 * (0.2 + 0.8 * diffuse)))
                highlight = 0.9 * max(0.0, nx * hx + ny * hy + nz * hz) ** 24
                leds[xy_to_index(x, y)] = tuple(
                    int((a + (b - a) * highlight) * coverage)
                    for a, b in zip(body, (255, 245, 220))
                )

        for x in (7, 8):
            for y in (0, 1):
                leds[xy_to_index(x, y)] = (55, 35, 8)
            leds[xy_to_index(x, 2)] = (155, 105, 20)
        for x in range(6, 10):
            leds[xy_to_index(x, 3)] = (185, 125, 25)


class GoldenShimmer(Pattern):
    name = "Golden Shimmer"

    def __init__(self):
        super().__init__()
        self.origin_x = random.randrange(65536)
        self.origin_y = random.randrange(65536)
        self.shown = [(0.0, 0.0, 0.0)] * NUM_LEDS

    def update(self, leds: list, frame: int) -> None:
        gold, white = (195, 125, 12), (255, 245, 215)
        for x in range(WIDTH):
            for y in range(HEIGHT):
                intensity = inoise8_fixed(
                    self.origin_x + x * 40 + frame,
                    self.origin_y + y * 40 - frame,
                ) / 255
                reflection = inoise8_fixed(
                    self.origin_x + 5000 + x * 70 - frame * 2,
                    self.origin_y + 3000 + y * 70 + frame,
                )
                highlight = max(0.0, min(1.0, (reflection - 128) / 64)) ** 2
                body = tuple(channel * (0.4 + 0.6 * intensity) for channel in gold)
                target = tuple(a + (b - a) * highlight for a, b in zip(body, white))
                index = xy_to_index(x, y)
                shown = tuple(a + (b - a) * 0.12 for a, b in zip(self.shown[index], target))
                self.shown[index] = shown
                leds[index] = tuple(int(channel) for channel in shown)


FLASH_OFF_FRAMES = (360, 1080)
FLASH_PALETTE = (
    (255, 240, 190), (255, 255, 255),
)


def _flash_envelope(age: int, duration: int) -> float:
    strength = max(0.0, min(1.0, (age + 1) / 4, (duration - 1 - age) / 6))
    return Orb._ease_in_out(strength)


class _FlashLight:
    def __init__(self, x: int, y: int, color: tuple[int, int, int]):
        self.x, self.y = x, y
        self.color = color
        self.dim_color = tuple(channel // 3 for channel in color)
        self.lit = False
        self.level = 0.0
        self.echo_pending = False
        self.flash_duration = 0
        self.frames_remaining = random.randint(0, FLASH_OFF_FRAMES[1])

    def update(self) -> tuple[int, int, int]:
        if self.frames_remaining <= 0:
            self.lit = not self.lit
            if self.lit:
                self.flash_duration = random.randint(12, 24)
                self.frames_remaining = self.flash_duration
                if self.echo_pending:
                    self.echo_pending = False
                else:
                    self.echo_pending = random.random() < 0.08
            else:
                self.frames_remaining = (
                    random.randint(6, 12) if self.echo_pending
                    else random.randint(*FLASH_OFF_FRAMES)
                )
        self.level = _flash_envelope(
            self.flash_duration - self.frames_remaining, self.flash_duration
        ) if self.lit else 0.0
        self.frames_remaining -= 1
        return tuple(
            int(a + (b - a) * self.level) for a, b in zip(self.dim_color, self.color)
        ) if self.lit else self.dim_color


class ChristmasLightsMix(Pattern):
    name = "Christmas Lights Mix"
    glow_gain = 0.45

    def __init__(self):
        super().__init__()
        self.background = (0, 65, 8)
        positions = []
        section_width = WIDTH // 2
        row_bases = (1, 6, 11)
        for base in row_bases:
            for x in range(WIDTH):
                section_x = x % section_width
                y = round(base + 2 * math.sin(math.pi * section_x / (section_width - 1)))
                positions.append((x, y))
        self.lights = [
            _FlashLight(x, y, FLASH_PALETTE[index % len(FLASH_PALETTE)])
            for index, (x, y) in enumerate(positions)
        ]

    def _light_strength(self, light: _FlashLight, frame: int) -> float:
        return light.level

    def update(self, leds: list, frame: int) -> None:
        levels = []
        for light in self.lights:
            light.update()
            levels.append(self._light_strength(light, frame))

        leds[:] = [self.background] * NUM_LEDS
        for light, strength in zip(self.lights, levels):
            if strength <= 0:
                continue
            for x in range(max(0, light.x - 2), min(WIDTH, light.x + 3)):
                for y in range(max(0, light.y - 2), min(HEIGHT, light.y + 3)):
                    distance = (x - light.x) ** 2 + (y - light.y) ** 2
                    if distance == 0 or distance > 4:
                        continue
                    amount = strength * self.glow_gain * math.exp(-distance / 1.6)
                    index = xy_to_index(x, y)
                    leds[index] = tuple(
                        min(255, a + int(b * amount))
                        for a, b in zip(leds[index], light.color)
                    )
        # Draw bulbs last so neighboring spill cannot change their off colors.
        for light, strength in zip(self.lights, levels):
            leds[xy_to_index(light.x, light.y)] = tuple(
                int(a + (b - a) * strength) for a, b in zip(light.dim_color, light.color)
            )


class ChristmasTreeLights(ChristmasLightsMix):
    name = "Christmas Tree Lights"
    glow_gain = 0.22
    mode_frames = 720
    mode_names = ("Individual Flash", "All Flash", "All Fade")

    def __init__(self):
        super().__init__()
        self.background = (0, 220, 27)
        self.tree_pixels = set(_christmas_tree_pixels())
        self.outside_indices = [
            xy_to_index(x, y) for x in range(WIDTH) for y in range(HEIGHT)
            if (x, y) not in self.tree_pixels
        ]
        self.lights = []
        for base_y in (4, 8, 12):
            columns = [x for x in range(WIDTH) if (x, base_y) in self.tree_pixels]
            for index, x in enumerate(columns):
                sag = round(math.sin(math.pi * index / (len(columns) - 1)))
                color = ((255, 8, 3), (255, 255, 255))[index % 2]
                self.lights.append(_FlashLight(
                    x, base_y + sag, color
                ))

    @staticmethod
    def _mode_strength(mode: int, mode_frame: int, individual: float) -> float:
        if mode == 0:
            return individual
        if mode == 1:
            return _flash_envelope(mode_frame % 90, 30)
        return 0.5 - 0.5 * math.cos(math.tau * mode_frame / 240)

    def _light_strength(self, light: _FlashLight, frame: int) -> float:
        mode = (frame // self.mode_frames) % len(self.mode_names)
        mode_frame = frame % self.mode_frames
        strength = self._mode_strength(mode, mode_frame, light.level)
        if frame >= self.mode_frames and mode_frame < 60:
            previous = self._mode_strength(
                (mode - 1) % len(self.mode_names),
                self.mode_frames + mode_frame, light.level,
            )
            amount = Orb._ease_in_out(mode_frame / 60)
            strength = previous + (strength - previous) * amount
        return strength

    def update(self, leds: list, frame: int) -> None:
        mode = (frame // self.mode_frames) % len(self.mode_names)
        self.name = f"Christmas Tree Lights - {self.mode_names[mode]}"
        super().update(leds, frame)
        for index in self.outside_indices:
            leds[index] = (0, 0, 0)
        leds[xy_to_index(WIDTH // 2, 0)] = (255, 230, 0)
