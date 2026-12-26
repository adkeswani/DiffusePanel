"""Simulator-only New Year's fireworks, year transitions, and disco lights."""

import math
import random
from dataclasses import dataclass

from patterns.base import HEIGHT, NUM_LEDS, WIDTH, Pattern, hsv_to_rgb, xy_to_index
from patterns.fall import _blend, _clear, _scale

GOLD = (255, 185, 35)
SILVER = (220, 220, 220)
ORANGE = (255, 85, 8)
RED = (150, 12, 2)
BURST_COLORS = (
    GOLD, (65, 185, 255), (255, 65, 145), (155, 95, 255),
    (45, 255, 65), (255, 30, 15),
)
DIGITS = {
    "0": ("11111", "11011", "11011", "11011", "11011", "11011", "11111"),
    "2": ("11111", "11111", "00011", "11111", "11000", "11111", "11111"),
    "6": ("11111", "11111", "11000", "11111", "11011", "11011", "11111"),
    "7": ("11111", "11111", "00011", "00011", "00110", "00110", "00110"),
}


def _plot(leds: list, x: float, y: float, color: tuple[int, int, int]) -> None:
    """Distribute light across neighboring LEDs for smooth subpixel motion."""
    left, top = math.floor(x), math.floor(y)
    for py in (top, top + 1):
        for px in (left, left + 1):
            if 0 <= px < WIDTH and 0 <= py < HEIGHT:
                weight = (1.0 - abs(x - px)) * (1.0 - abs(y - py))
                idx = xy_to_index(px, py)
                leds[idx] = tuple(
                    min(255, old + int(channel * weight))
                    for old, channel in zip(leds[idx], color)
                )


def _digit_pixels(digit: str, x: int, y: int) -> list[tuple[int, int]]:
    return [
        (x + column, y + row)
        for row, bits in enumerate(DIGITS[digit])
        for column, bit in enumerate(bits)
        if bit == "1"
    ]


def _ember_color(progress: float) -> tuple[int, int, int]:
    if progress < 0.5:
        return _blend(GOLD, ORANGE, progress * 2.0)
    return _blend(ORANGE, RED, (progress - 0.5) * 2.0)


@dataclass
class _Spark:
    vx: float
    vy: float
    life: int
    phase: float
    delay: int = 0


class _Firework:
    LAUNCH_FRAMES = 48
    BURST_FRAMES = 270
    WILLOW_SPEED = 1.6

    def __init__(self):
        self.x = random.randint(4, 11)
        self.y = random.uniform(1.0, HEIGHT - 5.0)
        self.color = random.choice(BURST_COLORS)
        self.style = random.choice(("willow", "double"))
        self.secondary_color = self.color
        if self.style == "double":
            self.secondary_color = random.choice(
                tuple(color for color in BURST_COLORS if color != self.color)
            )
        willow = self.style == "willow"
        self.drag = 90.0 if willow else 35.0
        self.gravity = 1.8 * (HEIGHT - 2.0 - self.y) / self.BURST_FRAMES ** 2 if willow else 0.00016
        self.tail_weights = (1.0, 0.8, 0.6, 0.44, 0.3, 0.2, 0.1) if willow else (1.0, 0.2)
        self.sparks = []
        count = 30 if self.style == "double" else 5
        for index in range(count):
            secondary = index >= 18
            rays = 12 if secondary else 18
            angle = math.tau * (index - 18 if secondary else index) / rays
            angle += random.uniform(-0.12, 0.12)
            speed = random.uniform(0.10, 0.17)
            if secondary:
                speed *= 0.7
            vx, vy = math.cos(angle) * speed, math.sin(angle) * speed
            if willow:
                spread = index / (count - 1)
                vx = (spread - 0.5) * 0.16
                vy = 0.004 + 0.008 * abs(2.0 * spread - 1.0)
            self.sparks.append(_Spark(
                vx,
                vy,
                random.randint(240, self.BURST_FRAMES) if willow else random.randint(100, 150),
                random.uniform(0.0, math.tau),
                42 if secondary else 0,
            ))

    def draw(self, leds: list, age: int) -> None:
        if age < 0 or age >= self.LAUNCH_FRAMES + self.BURST_FRAMES:
            return
        if age < self.LAUNCH_FRAMES:
            progress = age / self.LAUNCH_FRAMES
            y = HEIGHT - 1 - (HEIGHT - 1 - self.y) * progress
            for tail in range(5):
                _plot(leds, self.x, y + tail * 0.65,
                      _scale(SILVER, (1.0 - tail / 5) ** 2))
            return

        for spark in self.sparks:
            burst_age = age - self.LAUNCH_FRAMES - spark.delay
            if self.style == "willow":
                burst_age *= self.WILLOW_SPEED
            if burst_age < 0:
                continue
            progress = burst_age / spark.life
            if progress >= 1.0:
                continue
            base_color = GOLD if self.style == "willow" else (
                self.secondary_color if spark.delay else self.color
            )
            color = _blend(base_color, _ember_color(progress),
                           max(0.0, (progress - 0.3) / 0.7))
            twinkle = (0.5 + 0.5 * math.sin(burst_age * 0.16 + spark.phase)) ** 8
            brightness = (1.0 - progress) ** (0.65 if self.style == "willow" else 1.3)
            brightness *= 0.65 + 0.35 * twinkle
            if spark.delay:
                brightness *= min(1.0, burst_age / 6.0)
            head_travel = self.drag * (1.0 - math.exp(-burst_age / self.drag))
            for tail, weight in enumerate(self.tail_weights):
                tail_age = max(0, burst_age - tail * (10 if self.style == "willow" else 4))
                tail_travel = self.drag * (1.0 - math.exp(-tail_age / self.drag))
                lift = (
                    2.0 * math.sin(math.pi * min(tail_age / 64.0, 1.0))
                    if self.style == "willow" else 0.0
                )
                _plot(
                    leds,
                    # Keep willow trails in separate columns instead of smearing sideways.
                    round(self.x + spark.vx * head_travel) if self.style == "willow"
                    else self.x + spark.vx * tail_travel,
                    self.y + spark.vy * tail_travel + self.gravity * tail_age ** 2 - lift,
                    _scale(color, brightness * weight),
                )


class FireworksEmbers(Pattern):
    """Staggered launches with overlapping bursts and cooling sparks."""

    name = "New Year Fireworks & Embers"
    LAUNCH_INTERVAL = 150

    def __init__(self):
        super().__init__()
        self.shells = [_Firework() for _ in range(6)]

    def update(self, leds: list, frame: int) -> None:
        _clear(leds)
        latest_launch = frame // self.LAUNCH_INTERVAL
        lifetime = _Firework.LAUNCH_FRAMES + _Firework.BURST_FRAMES
        first_launch = max(0, (frame - lifetime) // self.LAUNCH_INTERVAL + 1)
        for launch in range(first_launch, latest_launch + 1):
            shell = self.shells[launch % len(self.shells)]
            shell.draw(leds, frame - launch * self.LAUNCH_INTERVAL)


class YearTransition(Pattern):
    """Turn 2026 into 2027, then crumble and reverse-reassemble 2026."""

    name = "New Year 2026 -> 2027"
    CYCLE_FRAMES = 960
    CRUMBLES = ("Falling", "Wind", "Outward", "Cascade")
    LOOKS = ("Gold", "Rainbow", "Sparkles")

    def __init__(self):
        super().__init__()
        self.prefix = (
            _digit_pixels("2", 2, 0)
            + _digit_pixels("0", 9, 0)
            + _digit_pixels("2", 2, 9)
        )
        self.six = _digit_pixels("6", 9, 9)
        self.seven = _digit_pixels("7", 9, 9)
        self.departures = {
            pixel: (random.uniform(-2.0, 2.0), random.uniform(3.0, 6.0),
                    random.uniform(0.0, 0.25))
            for pixel in dict.fromkeys(self.prefix + self.six + self.seven)
        }

    @staticmethod
    def _look_color(look: str, x: int, y: int, frame: int) -> tuple[int, int, int]:
        if look == "Rainbow":
            return hsv_to_rgb(x * 9 + y * 5 + frame * 0.25, 235, 255)
        if look == "Sparkles":
            twinkle = (0.5 + 0.5 * math.sin(frame * 0.035 + x * 2.39 + y * 1.17)) ** 24
            return _blend(GOLD, SILVER, twinkle)
        return GOLD

    def _look_for_frame(self, frame: int) -> str:
        cycle, age = divmod(frame, self.CYCLE_FRAMES)
        if age >= 720:
            cycle += 1
        return self.LOOKS[cycle % len(self.LOOKS)]

    def _number_color(self, x: int, y: int, frame: int) -> tuple[int, int, int]:
        return self._look_color(self._look_for_frame(frame), x, y, frame)

    def _scatter(self, leds: list, pixels: list, progress: float, frame: int) -> None:
        cycle = frame // self.CYCLE_FRAMES
        crumble = self.CRUMBLES[cycle % len(self.CRUMBLES)]
        top = min(y for _, y in pixels)
        span = max(1, max(y for _, y in pixels) - top)
        for x, y in pixels:
            dx, dy, delay = self.departures[(x, y)]
            if crumble == "Cascade":
                delay = (y - top) / span * 0.65 + delay * 0.2
            amount = max(0.0, min(1.0, (progress - delay) / (1.0 - delay)))
            px = x + dx * amount
            py = y + dy * amount ** 2
            if crumble == "Wind":
                px = x + abs(dx) * amount + WIDTH * amount ** 2
            elif crumble == "Outward":
                px = x + ((x - (WIDTH - 1) / 2.0) * 1.5 + dx * 0.25) * amount
                py = y + (y - (HEIGHT - 1) / 2.0) * 1.5 * amount
            elif crumble == "Cascade":
                py = y + dy * 2.0 * amount ** 2
            color = _blend(self._number_color(x, y, frame), _ember_color(amount), amount)
            _plot(leds, px, py,
                  _scale(color, (1.0 - amount) ** 1.5))

    def update(self, leds: list, frame: int) -> None:
        _clear(leds)
        cycle, age = divmod(frame, self.CYCLE_FRAMES)
        look = self._look_for_frame(frame)
        crumble = self.CRUMBLES[cycle % len(self.CRUMBLES)]
        self.name = f"New Year 2026 -> 2027 | {look} / {crumble}"
        if age < 600:
            for x, y in self.prefix:
                _plot(leds, x, y, self._number_color(x, y, frame))
            if age < 180:
                for x, y in self.six:
                    _plot(leds, x, y, self._number_color(x, y, frame))
            elif age < 300:
                self._scatter(leds, self.six, (age - 180) / 120.0,
                              frame)
            elif age < 420:
                self._scatter(leds, self.seven, (420 - age) / 120.0, frame)
            else:
                for x, y in self.seven:
                    _plot(leds, x, y, self._number_color(x, y, frame))
        elif age < 720:
            self._scatter(leds, self.prefix + self.seven,
                          (age - 600) / 120.0, frame)
        elif age < 840:
            self._scatter(leds, self.prefix + self.six,
                          (840 - age) / 120.0, frame)
        else:
            for x, y in self.prefix + self.six:
                _plot(leds, x, y, self._number_color(x, y, frame))

        glow = 0.86 + 0.14 * math.cos(math.tau * age / 240.0)
        for idx in range(NUM_LEDS):
            leds[idx] = _scale(leds[idx], glow)


class DiscoBall(Pattern):
    """Rotating silver mirror facets surrounded by orbiting colored reflections."""

    name = "New Year Disco Ball"

    def __init__(self):
        super().__init__()
        self.cx = (WIDTH - 1) / 2.0
        self.cy = (HEIGHT - 1) / 2.0
        self.radius = 4.8
        self.surface = []
        for y in range(HEIGHT):
            for x in range(WIDTH):
                nx = (x - self.cx) / self.radius
                ny = (y - self.cy) / self.radius
                distance = nx * nx + ny * ny
                if distance < 1.0:
                    nz = math.sqrt(1.0 - distance)
                    self.surface.append((
                        xy_to_index(x, y), math.atan2(nx, nz), math.asin(ny), nz,
                    ))

    def update(self, leds: list, frame: int) -> None:
        _clear(leds)
        spin = frame * 0.012
        for index in range(8):
            angle = spin * 1.6 + index * math.tau / 8.0
            x = self.cx + math.cos(angle) * 8.0
            y = self.cy + math.sin(angle + 0.3) * 7.0
            shimmer = (0.5 + 0.5 * math.sin(frame * 0.04 + index * 2.7)) ** 2
            color = _blend(hsv_to_rgb(index * 32 + frame * 0.12, 210, 230), SILVER, 0.65)
            for dx, dy in ((0.0, 0.0), (0.5, 0.0), (0.0, 0.5)):
                _plot(leds, x + dx, y + dy, _scale(color, 0.2 + 0.45 * shimmer))

        facet_width = math.pi / 5.0
        facet_height = math.pi / 6.0
        for idx, longitude, latitude, nz in self.surface:
            column = (longitude + spin) / facet_width
            row = (latitude + math.pi / 2.0) / facet_height
            facet_lon = (math.floor(column) + 0.5) * facet_width - spin
            facet_lat = (math.floor(row) + 0.5) * facet_height - math.pi / 2.0
            fx = math.sin(facet_lon) * math.cos(facet_lat)
            fy = math.sin(facet_lat)
            fz = math.cos(facet_lon) * math.cos(facet_lat)
            silver_glint = max(0.0, -0.35 * fx - 0.45 * fy + 0.82 * fz) ** 18
            color_glint = max(0.0, 0.6 * fx + 0.2 * fy + 0.77 * fz) ** 24
            color = _blend((25, 38, 55), SILVER, silver_glint)
            color = _blend(color, hsv_to_rgb(frame * 0.15 + row * 22, 160, 240),
                           color_glint * 0.8)
            edge = min(column % 1.0, 1.0 - column % 1.0, row % 1.0, 1.0 - row % 1.0)
            seam = 0.45 + 0.55 * min(1.0, edge / 0.12)
            leds[idx] = _scale(color, seam * (0.75 + 0.25 * nz))


class ChampagneBubbles(Pattern):
    """Gold and ivory bubbles drift upward and sparkle at the surface."""

    name = "New Year Champagne Bubbles"

    def __init__(self):
        super().__init__()
        self.bubbles = [
            (1.0 + index * 1.8, random.randint(220, 360), random.randint(0, 360),
             random.uniform(0.0, math.tau), random.choice((GOLD, (255, 242, 205))))
            for index in range(8)
        ]

    def update(self, leds: list, frame: int) -> None:
        _clear(leds)
        for base_x, period, offset, phase, color in self.bubbles:
            progress = ((frame + offset) % period) / period
            x = base_x + math.sin(frame * 0.035 + phase) * 0.45
            y = HEIGHT + 0.5 - (HEIGHT + 2.0) * progress
            fade = min(1.0, progress * 12.0, (1.0 - progress) * 8.0)
            shimmer = (0.5 + 0.5 * math.sin(frame * 0.08 + phase)) ** 10
            _plot(leds, x, y, _scale(color, fade * (0.85 + 0.15 * shimmer)))
            _plot(leds, x, y + 0.5, _scale(color, fade * 0.15))
            if progress > 0.87:
                pop = (progress - 0.87) / 0.13
                for direction in (-1, 1):
                    _plot(leds, x + direction * pop * 1.6, 0.5,
                          _scale((255, 242, 205), (1.0 - pop) * 0.55))


class Confetti(Pattern):
    """Sparse colorful chips tumble downward with sideways flutter."""

    name = "New Year Confetti"

    def __init__(self):
        super().__init__()
        self.pieces = [
            (1.0 + index * 2.5, random.randint(180, 300), random.randint(0, 300),
             random.uniform(0.0, math.tau), BURST_COLORS[index])
            for index in range(6)
        ]

    def update(self, leds: list, frame: int) -> None:
        _clear(leds)
        for base_x, period, offset, phase, color in self.pieces:
            progress = ((frame + offset) % period) / period
            x = base_x + math.sin(frame * 0.04 + phase) * 1.1
            y = -1.0 + (HEIGHT + 2.0) * progress
            spin = frame * 0.065 + phase
            fade = min(1.0, progress * 10.0, (1.0 - progress) * 10.0)
            color = _scale(color, fade * (0.6 + 0.4 * abs(math.cos(spin))))
            _plot(leds, x, y, color)
            _plot(leds, x + math.cos(spin) * 0.8, y + math.sin(spin) * 0.8,
                  _scale(color, 0.7))


class CelebrationRibbons(Pattern):
    """Broad jewel-colored ribbons weave past one another."""

    name = "New Year Celebration Ribbons"
    COLORS = ((15, 205, 140), (155, 35, 235), (235, 25, 100))

    def update(self, leds: list, frame: int) -> None:
        for y in range(HEIGHT):
            for x in range(WIDTH):
                color = (0, 0, 0)
                for index, ribbon in enumerate(self.COLORS):
                    center = (
                        index * HEIGHT / 3.0
                        + math.sin(x * 0.38 + frame * 0.018 + index * 1.9) * 2.1
                        + frame * 0.028
                    ) % HEIGHT
                    distance = abs((y - center + HEIGHT / 2.0) % HEIGHT - HEIGHT / 2.0)
                    intensity = max(0.0, 1.0 - distance / 2.3) ** 1.4
                    sheen = _blend(ribbon, SILVER, intensity ** 6 * 0.18)
                    light = _scale(sheen, intensity)
                    color = tuple(min(255, a + b) for a, b in zip(color, light))
                leds[xy_to_index(x, y)] = color


class MidnightBloom(Pattern):
    """Slow expanding golden ripple pairs over a deep midnight-blue field."""

    name = "New Year Midnight Bloom"
    BLOOM_INTERVAL = 210
    BLOOM_FRAMES = 360
    BACKGROUND = (1, 3, 18)

    def __init__(self):
        super().__init__()
        self.centers = [(random.uniform(4.0, 11.0), random.uniform(4.0, 11.0))
                        for _ in range(6)]
        self.distances = [
            [math.hypot(x - cx, y - cy)
             for y in range(HEIGHT) for x in range(WIDTH)]
            for cx, cy in self.centers
        ]

    def update(self, leds: list, frame: int) -> None:
        _clear(leds, self.BACKGROUND)
        first = max(0, (frame - self.BLOOM_FRAMES) // self.BLOOM_INTERVAL + 1)
        rings = []
        for launch in range(first, frame // self.BLOOM_INTERVAL + 1):
            age = frame - launch * self.BLOOM_INTERVAL
            fade = (1.0 - age / self.BLOOM_FRAMES) ** 1.4
            for delay in (0, 55):
                ring_age = age - delay
                if ring_age >= 0:
                    rings.append((
                        self.distances[launch % len(self.centers)],
                        ring_age * 0.045,
                        fade * min(1.0, ring_age / 24.0),
                    ))
        for y in range(HEIGHT):
            for x in range(WIDTH):
                light = sum(
                    max(0.0, 1.0 - abs(distances[y * WIDTH + x] - radius) / 1.15) ** 2 * fade
                    for distances, radius, fade in rings
                )
                gold = _scale(GOLD, min(1.0, light))
                leds[xy_to_index(x, y)] = tuple(
                    min(255, a + b) for a, b in zip(self.BACKGROUND, gold)
                )
