import itertools
import random
import unittest
from unittest.mock import patch

from patterns import ALL_PATTERNS
from patterns.base import HEIGHT, NUM_LEDS, WIDTH, xy_to_index
from patterns.christmas import (
    Candlelight, CandyCane, ChristmasBauble, ChristmasLights, ChristmasPlaid, ChristmasTree,
    ChristmasTwinkles, ChristmasLightsMix, ChristmasTreeLights, Fireplace, GoldenShimmer, TWINKLE_PALETTE,
    _FlashLight, _Spark,
)
from simulator.fastled_noise import inoise8_fixed


class ChristmasPatternTests(unittest.TestCase):
    def test_twinkles_use_independent_christmas_colors_without_white_bloom(self):
        with patch("patterns.christmas.random.choice",
                   side_effect=itertools.cycle(TWINKLE_PALETTE)):
            pattern = ChristmasTwinkles()
        for orb in pattern.orbs:
            orb.state = "holding"
            orb.frame_in_state = 0
            orb.max_brightness = 220
        leds = [(0, 0, 0)] * NUM_LEDS
        pattern.update(leds, 0)
        red, green, warm_white = leds[:3]
        self.assertGreater(red[0], 10 * red[1])
        self.assertGreater(green[1], 10 * green[0])
        self.assertGreater(warm_white[2], 100)
        self.assertTrue(all(orb.bloom_amount == 0 for orb in pattern.orbs))

    def test_twinkle_lifecycle_fades_smoothly_before_recoloring(self):
        with patch("patterns.christmas.random.choice", return_value=(0, 245)):
            orb = ChristmasTwinkles().orbs[0]
        orb.sleep_frames = 1
        orb.fade_in_duration = 60
        orb.hold_duration = 30
        orb.fade_out_duration = 80
        orb.max_brightness = 240
        colors = [orb.update() for _ in range(171)]
        self.assertEqual(colors[0], (0, 0, 0))
        self.assertEqual(colors[-1], (0, 0, 0))
        self.assertGreater(max(color[0] for color in colors), 200)
        self.assertLessEqual(
            max(abs(a[0] - b[0]) for a, b in zip(colors, colors[1:])), 7
        )

    def test_fireplace_heat_rises_from_the_ember_bed(self):
        pattern = Fireplace()
        pattern.heat = [[0.0] * (HEIGHT - 1) + [0.8] for _ in range(WIDTH)]
        pattern._step()
        self.assertTrue(all(column[-2] > 0 for column in pattern.heat))
        self.assertTrue(all(column[-3] == 0 for column in pattern.heat))
        for _ in range(5):
            pattern._step()
        self.assertTrue(any(column[-5] > 0 for column in pattern.heat))
        self.assertTrue(all(column[0] == 0 for column in pattern.heat))

    def test_sparks_rise_and_expire(self):
        pattern = Fireplace()
        spark = _Spark(8, 10, 0.05, 4, 0)
        pattern.sparks = [spark]
        leds = [(0, 0, 0)] * NUM_LEDS
        with patch("patterns.christmas.random.random", return_value=1.0):
            pattern.update(leds, 0)
            self.assertAlmostEqual(spark.y, 9.95)
            for frame in range(1, 4):
                pattern.update(leds, frame)
        self.assertEqual(pattern.sparks, [])

    def test_fireplace_preserves_distinct_flame_sources(self):
        pattern = Fireplace()
        pattern.fuel = [0.15] * WIDTH
        pattern.fuel[WIDTH // 2] = 1.0
        for x, column in enumerate(pattern.heat):
            column[-1] = pattern.fuel[x]
        with patch("patterns.christmas.random.random", return_value=1.0):
            for _ in range(20):
                pattern._step()
        self.assertGreater(pattern.heat[WIDTH // 2][-5], pattern.heat[0][-5] + 0.2)

    def test_fireplace_midtones_are_red_with_orange_hotspots(self):
        pattern = Fireplace()
        pattern.heat = [[0.0] * HEIGHT for _ in range(WIDTH)]
        pattern.heat[0][-1] = 0.5
        pattern.heat[1][-1] = 1.0
        leds = [(0, 0, 0)] * NUM_LEDS
        with patch("patterns.christmas.random.random", return_value=1.0):
            pattern.update(leds, 1)
        red, green, blue = leds[xy_to_index(0, HEIGHT - 1)]
        self.assertGreater(red, 3 * green)
        self.assertEqual(blue, 0)
        hot_red, hot_green, hot_blue = leds[xy_to_index(1, HEIGHT - 1)]
        self.assertGreater(hot_red, hot_green)
        self.assertGreater(hot_green, hot_red / 2)
        self.assertEqual(hot_blue, 0)

    def test_fireplace_is_twenty_percent_brighter_without_overflowing_hotspots(self):
        pattern = Fireplace()
        pattern.heat = [[0.0] * HEIGHT for _ in range(WIDTH)]
        pattern.heat[0][-1] = 0.5
        pattern.heat[1][-1] = 1.0
        leds = [(0, 0, 0)] * NUM_LEDS
        with patch("patterns.christmas.random.random", return_value=1.0):
            for frame in range(1, 21):
                pattern.update(leds, frame * 3 + 1)
        self.assertGreaterEqual(leds[xy_to_index(0, HEIGHT - 1)][0], 143)
        self.assertGreaterEqual(leds[xy_to_index(1, HEIGHT - 1)][0], 254)
        self.assertTrue(all(0 <= channel <= 255 for color in leds for channel in color))

    def test_candles_flicker_independently_and_stay_golden(self):
        pattern = Candlelight()
        pattern.candles[0].phase = 0
        pattern.candles[1].phase = 2
        levels = [candle.brightness(0) for candle in pattern.candles]
        self.assertNotAlmostEqual(levels[0], levels[1])
        leds = [(0, 0, 0)] * NUM_LEDS
        pattern.update(leds, 0)
        first = leds[:]
        pattern.update(leds, 1)
        self.assertTrue(all(r >= g >= b for r, g, b in leds))
        self.assertLessEqual(
            max(abs(a - b) for old, new in zip(first, leds)
                for a, b in zip(old, new)), 5
        )
        self.assertLess(max(leds[0]), 10)
        self.assertGreater(max(max(pixel) for pixel in leds), 100)

    def test_registered_patterns_animate_and_fill_valid_buffers(self):
        for pattern_class in (
            ChristmasTwinkles, Fireplace, Candlelight, ChristmasLights,
            ChristmasTree, CandyCane, ChristmasPlaid, ChristmasBauble, GoldenShimmer,
            ChristmasTreeLights,
        ):
            with self.subTest(pattern=pattern_class.name):
                self.assertIn(pattern_class, ALL_PATTERNS)
                pattern = pattern_class()
                if isinstance(pattern, ChristmasLightsMix):
                    pattern.lights[0].frames_remaining = 60
                leds = [(-1, -1, -1)] * NUM_LEDS
                pattern.update(leds, 0)
                first = leds[:]
                changed = False
                for frame in range(1, 600):
                    pattern.update(leds, frame)
                    changed = changed or leds != first
                    self.assertEqual(len(leds), NUM_LEDS)
                    self.assertTrue(all(
                        len(pixel) == 3
                        and all(isinstance(channel, int) and 0 <= channel <= 255
                                for channel in pixel)
                        for pixel in leds
                    ))
                self.assertTrue(changed)

    def test_tree_is_full_height_and_about_two_thirds_width(self):
        pattern = ChristmasTree()
        for _, _, orb in pattern.lights:
            orb.sleep_frames = 1000
        leds = [(17, 23, 42)] * NUM_LEDS
        pattern.update(leds, 0)
        widths = []
        for y in range(HEIGHT):
            row = [leds[xy_to_index(x, y)] for x in range(WIDTH)]
            widths.append(sum(pixel != (0, 0, 0) for pixel in row))
            self.assertEqual(row[1:], list(reversed(row[1:])))
        self.assertGreater(widths[0], 0)
        self.assertTrue(all(a <= b for a, b in zip(widths, widths[1:])))
        self.assertGreaterEqual(widths[-1], WIDTH // 2)
        self.assertLessEqual(widths[-1], round(WIDTH * 2 / 3))
        self.assertTrue(all(
            leds[xy_to_index(x, y)] == (0, 48, 5) for x, y in pattern.tree_pixels
        ))

    def test_tree_twinkles_are_red_and_white_and_stay_inside_triangle(self):
        pattern = ChristmasTree()
        for index, (x, y, orb) in enumerate(pattern.lights):
            self.assertIn((x, y), pattern.tree_pixels)
            orb.hue, orb.sat = (0, 245) if index % 2 == 0 else (0, 0)
            orb.state = "holding"
            orb.frame_in_state = 0
            orb.max_brightness = 255
        leds = [(0, 0, 0)] * NUM_LEDS
        pattern.update(leds, 0)
        x, y, _ = pattern.lights[0]
        red = leds[xy_to_index(x, y)]
        self.assertGreater(red[0], 10 * red[1])
        x, y, _ = pattern.lights[1]
        self.assertEqual(leds[xy_to_index(x, y)], (255, 255, 255))
        self.assertEqual(leds[xy_to_index(0, 0)], (0, 0, 0))

    def test_lights_follow_sagging_strands_and_fade_independently(self):
        pattern = ChristmasLights()
        self.assertEqual(len(pattern.bulbs), 15)
        for strand in range(3):
            bulbs = pattern.bulbs[strand * 5:(strand + 1) * 5]
            self.assertGreater(bulbs[2].y, bulbs[0].y)
            self.assertGreater(bulbs[2].y, bulbs[-1].y)
        first, second = pattern.bulbs[:2]
        first.phase, second.phase = 0, 2
        self.assertNotAlmostEqual(first.brightness(0), second.brightness(0))
        for frame in range(600):
            self.assertTrue(all(0.35 <= bulb.brightness(frame) <= 1 for bulb in pattern.bulbs))

    def test_candy_cane_bands_are_diagonal_and_drift(self):
        pattern = CandyCane()
        leds = [(0, 0, 0)] * NUM_LEDS
        pattern.update(leds, 0)
        self.assertEqual(leds[xy_to_index(2, 0)], (220, 220, 210))
        self.assertEqual(leds[xy_to_index(6, 0)], (210, 4, 6))
        self.assertEqual(leds[xy_to_index(10, 0)], (220, 220, 210))
        self.assertEqual(leds[xy_to_index(14, 0)], (4, 190, 12))
        edge = leds[xy_to_index(7, 0)]
        self.assertGreater(edge[1], leds[xy_to_index(6, 0)][1])
        self.assertLess(edge[1], leds[xy_to_index(8, 0)][1])
        self.assertEqual(leds[xy_to_index(3, 4)], leds[xy_to_index(4, 3)])
        pattern.update(leds, 160)
        self.assertEqual(leds[xy_to_index(2, 0)], (4, 190, 12))
        self.assertEqual(leds[xy_to_index(6, 0)], (220, 220, 210))
        self.assertEqual(leds[xy_to_index(10, 0)], (210, 4, 6))
        self.assertEqual(leds[xy_to_index(14, 0)], (220, 220, 210))

    def test_candy_cane_color_boundaries_fade_without_abrupt_jumps(self):
        pattern = CandyCane()
        leds = [(0, 0, 0)] * NUM_LEDS
        pattern.update(leds, 0)
        for frame in range(1, 641):
            previous = leds[:]
            pattern.update(leds, frame)
            self.assertLessEqual(
                max(abs(a - b) for old, new in zip(previous, leds)
                    for a, b in zip(old, new)), 5
            )

    def test_plaid_crosses_red_and_green_bands_with_dark_seams(self):
        leds = [(0, 0, 0)] * NUM_LEDS
        ChristmasPlaid().update(leds, 0)
        red = leds[xy_to_index(3, 3)]
        green = leds[xy_to_index(9, 9)]
        crossing = leds[xy_to_index(3, 9)]
        self.assertGreater(red[0], red[1])
        self.assertGreater(green[1], green[0])
        self.assertNotEqual(crossing, red)
        self.assertNotEqual(crossing, green)
        self.assertLess(max(leds[xy_to_index(0, 0)]), max(red))

    def test_bauble_is_circular_with_a_dark_background_and_gold_cap(self):
        pattern = ChristmasBauble()
        leds = [(17, 23, 42)] * NUM_LEDS
        pattern.update(leds, 0)
        for y in range(4, HEIGHT):
            for x in range(WIDTH):
                inside = (x - pattern.cx) ** 2 + (y - pattern.cy) ** 2 < (pattern.radius + 0.5) ** 2
                self.assertEqual(leds[xy_to_index(x, y)] != (0, 0, 0), inside)
        self.assertEqual(leds[xy_to_index(0, 0)], (0, 0, 0))
        r, g, b = leds[xy_to_index(7, 2)]
        self.assertGreater(r, g)
        self.assertGreater(g, b)

    def test_bauble_has_a_bright_highlight_and_red_shaded_body(self):
        pattern = ChristmasBauble()
        leds = [(0, 0, 0)] * NUM_LEDS
        pattern.update(leds, 0)
        body = [leds[xy_to_index(x, y)] for x in range(WIDTH) for y in range(4, HEIGHT)
                if leds[xy_to_index(x, y)] != (0, 0, 0)]
        highlight = max(body, key=lambda color: color[1])
        self.assertGreater(highlight[1], 150)
        self.assertGreater(highlight[2], 100)
        self.assertGreater(sum(r > 4 * g for r, g, b in body), len(body) / 2)
        self.assertGreater(leds[xy_to_index(5, 7)][0], leds[xy_to_index(11, 12)][0])

    def test_bauble_highlight_moves_smoothly_without_changing_silhouette(self):
        pattern = ChristmasBauble()
        leds = [(0, 0, 0)] * NUM_LEDS
        pattern.update(leds, 0)
        initial = leds[:]
        for frame in range(1, 301):
            previous = leds[:]
            pattern.update(leds, frame)
            self.assertLessEqual(
                max(abs(a - b) for old, new in zip(previous, leds)
                    for a, b in zip(old, new)), 3
            )
        self.assertNotEqual(initial, leds)
        self.assertEqual([pixel != (0, 0, 0) for pixel in initial],
                         [pixel != (0, 0, 0) for pixel in leds])

    def test_shared_fixed_noise_clamps_spikes_and_preserves_normal_scaling(self):
        for raw, expected in ((-65, 0), (-64, 0), (-32, 64), (0, 128), (32, 192), (64, 255)):
            with self.subTest(raw=raw), \
                 patch("simulator.fastled_noise.inoise8_raw", return_value=raw):
                self.assertEqual(inoise8_fixed(123, 456), expected)

    def test_shimmer_has_gold_body_and_warm_white_reflections(self):
        leds = [(0, 0, 0)] * NUM_LEDS
        pattern = GoldenShimmer()
        with patch("patterns.christmas.inoise8_fixed",
                   side_effect=itertools.cycle((128, 128))):
            for frame in range(60):
                pattern.update(leds, frame)
        gold = leds[0]
        self.assertGreater(gold[0], gold[1])
        self.assertGreater(gold[1], 5 * gold[2])
        with patch("patterns.christmas.inoise8_fixed",
                   side_effect=itertools.cycle((128, 192))):
            for frame in range(60, 120):
                pattern.update(leds, frame)
        self.assertGreater(leds[0][1], 220)
        self.assertGreater(leds[0][2], 190)
        self.assertTrue(all(pixel == leds[0] for pixel in leds))

    def test_shimmer_raw_noise_spike_cannot_make_white_flash(self):
        pattern = GoldenShimmer()
        leds = [(0, 0, 0)] * NUM_LEDS
        with patch("simulator.fastled_noise.inoise8_raw", return_value=-65):
            for frame in range(60):
                pattern.update(leds, frame)
        self.assertTrue(all(r < 80 and g < 55 and b < 10 for r, g, b in leds))

    def test_background_is_uniform_green_with_fixed_dim_bulbs(self):
        pattern = ChristmasLightsMix()
        for light in pattern.lights:
            light.frames_remaining = 1000
        leds = [(0, 0, 0)] * NUM_LEDS
        positions = {(light.x, light.y) for light in pattern.lights}
        self.assertEqual(len(positions), len(pattern.lights))
        original = [(light.x, light.y, light.color) for light in pattern.lights]
        for frame in (0, 60, 600):
            pattern.update(leds, frame)
            for x in range(WIDTH):
                for y in range(HEIGHT):
                    if (x, y) not in positions:
                        self.assertEqual(leds[xy_to_index(x, y)], pattern.background)
            for light in pattern.lights:
                self.assertEqual(leds[xy_to_index(light.x, light.y)], light.dim_color)
                self.assertGreater(max(light.dim_color), max(light.color) / 4)
                self.assertLess(max(light.dim_color), max(light.color) / 2)
        self.assertEqual(original, [(light.x, light.y, light.color) for light in pattern.lights])
        r, g, b = pattern.background
        self.assertGreater(g, r)
        self.assertGreater(g, b)
        self.assertGreaterEqual(g, 60)

    def test_tree_lights_use_three_shallow_curves_inside_the_existing_tree(self):
        pattern = ChristmasTreeLights()
        self.assertEqual(pattern.tree_pixels, set(ChristmasTree().tree_pixels))
        widths = []
        for y in (4, 8, 12):
            depth = 1
            lights = [light for light in pattern.lights if y <= light.y <= y + depth]
            widths.append(len(lights))
            self.assertEqual([light.x for light in lights], list(range(lights[0].x, lights[-1].x + 1)))
            self.assertEqual(lights[0].y, y)
            self.assertEqual(lights[-1].y, y)
            self.assertEqual(lights[len(lights) // 2].y, y + depth)
            self.assertEqual([light.y for light in lights], [light.y for light in reversed(lights)])
            for index, light in enumerate(lights):
                self.assertIn((light.x, light.y), pattern.tree_pixels)
                expected = ((255, 8, 3), (255, 255, 255))[index % 2]
                self.assertEqual(light.color, expected)
        self.assertLess(widths[0], widths[1])
        self.assertLess(widths[1], widths[2])
        self.assertEqual(len({(light.x, light.y) for light in pattern.lights}), len(pattern.lights))

    def test_tree_lights_leave_black_surroundings_even_when_edge_bulbs_flash(self):
        pattern = ChristmasTreeLights()
        leds = [(-1, -1, -1)] * NUM_LEDS
        for light in pattern.lights:
            light.frames_remaining = 1000
        pattern.update(leds, 0)
        self.assertEqual(
            leds[xy_to_index(WIDTH // 2, 2)],
            (0, 220, 27),
        )
        for x, y in pattern.tree_pixels:
            if y > 0 and (x, y) not in {(light.x, light.y) for light in pattern.lights}:
                self.assertEqual(leds[xy_to_index(x, y)], pattern.background)
        flashing = pattern.lights[0]
        flashing.frames_remaining = 0
        with patch("patterns.christmas.random.random", return_value=1.0), \
                patch("patterns.christmas.random.randint", return_value=12):
            for frame in range(12):
                pattern.update(leds, frame)
                for x in range(WIDTH):
                    for y in range(HEIGHT):
                        if (x, y) not in pattern.tree_pixels:
                            self.assertEqual(leds[xy_to_index(x, y)], (0, 0, 0))
                if frame == 3:
                    self.assertEqual(leds[xy_to_index(flashing.x, flashing.y)], flashing.color)
                    self.assertGreater(leds[xy_to_index(flashing.x, flashing.y + 1)][0], 0)
                for light in pattern.lights[1:]:
                    self.assertEqual(leds[xy_to_index(light.x, light.y)], light.dim_color)
        self.assertEqual(leds[xy_to_index(flashing.x, flashing.y)], flashing.dim_color)

    def test_tree_flashes_have_reduced_halos_without_dimming_bulbs(self):
        pattern = ChristmasTreeLights()
        original = ChristmasLightsMix()
        color = (255, 255, 255)
        for effect in (pattern, original):
            light = _FlashLight(8, 8, color)
            light.frames_remaining = 0
            effect.lights = [light]
        tree_leds = [(0, 0, 0)] * NUM_LEDS
        original_leds = tree_leds[:]
        with patch("patterns.christmas.random.random", return_value=1.0):
            for frame in range(4):
                pattern.update(tree_leds, frame)
                original.update(original_leds, frame)
        center = xy_to_index(8, 8)
        neighbor = xy_to_index(8, 9)
        self.assertEqual(tree_leds[center], color)
        self.assertEqual(original_leds[center], color)
        for channel in range(3):
            spill = tree_leds[neighbor][channel] - pattern.background[channel]
            old_spill = original_leds[neighbor][channel] - original.background[channel]
            self.assertGreater(spill, 0)
            self.assertLessEqual(spill, old_spill / 2)

    def test_tree_has_an_eleven_pixel_base_and_a_single_bright_yellow_star(self):
        pattern = ChristmasTreeLights()
        self.assertEqual({x for x, y in pattern.tree_pixels if y == 0}, {WIDTH // 2})
        self.assertEqual(len([x for x, y in pattern.tree_pixels if y == HEIGHT - 1]), 11)
        leds = [(0, 0, 0)] * NUM_LEDS
        for light in pattern.lights:
            light.frames_remaining = 0
        with patch("patterns.christmas.random.random", return_value=1.0):
            for frame in range(24):
                pattern.update(leds, frame)
                self.assertEqual(leds[xy_to_index(WIDTH // 2, 0)], (255, 230, 0))
                for x in range(WIDTH):
                    if x != WIDTH // 2:
                        self.assertEqual(leds[xy_to_index(x, 0)], (0, 0, 0))

    def test_tree_light_positions_and_colors_are_fixed_across_resets(self):
        first, second = ChristmasTreeLights(), ChristmasTreeLights()
        self.assertEqual(
            [(light.x, light.y, light.color) for light in first.lights],
            [(light.x, light.y, light.color) for light in second.lights],
        )

    def test_tree_all_flash_lights_peak_together_and_return_to_dim(self):
        pattern = ChristmasTreeLights()
        leds = [(0, 0, 0)] * NUM_LEDS
        for light in pattern.lights:
            light.frames_remaining = 10000
        for frame, full in ((814, True), (840, False), (904, True)):
            pattern.update(leds, frame)
            self.assertIn("All Flash", pattern.name)
            for light in pattern.lights:
                self.assertEqual(leds[xy_to_index(light.x, light.y)],
                                 light.color if full else light.dim_color)
            self.assertEqual(leds[xy_to_index(WIDTH // 2, 0)], (255, 230, 0))

    def test_tree_all_fade_is_synchronized_and_smooth_with_visible_idle_bulbs(self):
        pattern = ChristmasTreeLights()
        leds = [(0, 0, 0)] * NUM_LEDS
        previous = None
        for frame in range(1680, 1921):
            pattern.update(leds, frame)
            colors = [leds[xy_to_index(light.x, light.y)] for light in pattern.lights]
            self.assertEqual(len({color[0] for color in colors}), 1)
            for light, color in zip(pattern.lights, colors):
                self.assertTrue(all(dim <= shown <= full
                                    for dim, shown, full in zip(light.dim_color, color, light.color)))
                if frame in (1680, 1920):
                    self.assertEqual(color, light.dim_color)
                elif frame == 1800:
                    self.assertEqual(color, light.color)
            if previous is not None:
                self.assertLessEqual(max(abs(a - b) for old, new in zip(previous, colors)
                                         for a, b in zip(old, new)), 3)
            previous = colors
            self.assertEqual(leds[xy_to_index(WIDTH // 2, 0)], (255, 230, 0))
        self.assertIn("All Fade", pattern.name)

    def test_tree_modes_cycle_smoothly_without_changing_geometry_or_surroundings(self):
        pattern = ChristmasTreeLights()
        layout = [(light.x, light.y, light.color) for light in pattern.lights]
        for light in pattern.lights:
            light.frames_remaining = 10000
        leds = [(0, 0, 0)] * NUM_LEDS
        for boundary, mode in ((720, "All Flash"), (1440, "All Fade"), (2160, "Individual Flash")):
            previous = None
            for frame in range(boundary - 1, boundary + 61):
                pattern.update(leds, frame)
                colors = [leds[xy_to_index(light.x, light.y)] for light in pattern.lights]
                if previous is not None:
                    self.assertLessEqual(max(abs(a - b) for old, new in zip(previous, colors)
                                             for a, b in zip(old, new)), 64)
                previous = colors
                self.assertTrue(all(leds[index] == (0, 0, 0) for index in pattern.outside_indices))
                self.assertEqual(leds[xy_to_index(WIDTH // 2, 0)], (255, 230, 0))
                if frame == boundary:
                    self.assertIn(mode, pattern.name)
        self.assertEqual(layout, [(light.x, light.y, light.color) for light in pattern.lights])
        flashing = pattern.lights[0]
        flashing.frames_remaining = 0
        with patch("patterns.christmas.random.random", return_value=1.0):
            for frame in range(2221, 2225):
                pattern.update(leds, frame)
        self.assertEqual(leds[xy_to_index(flashing.x, flashing.y)], flashing.color)
        for light in pattern.lights[1:]:
            self.assertEqual(leds[xy_to_index(light.x, light.y)], light.dim_color)

    def test_flashes_rise_quickly_to_full_color_and_fade_back_to_idle(self):
        pattern = ChristmasLightsMix()
        light = _FlashLight(8, 8, (255, 8, 3))
        pattern.lights = [light]
        light.frames_remaining = 0
        leds = [(0, 0, 0)] * NUM_LEDS
        index = xy_to_index(light.x, light.y)
        colors = []
        with patch("patterns.christmas.random.randint", return_value=12), \
                patch("patterns.christmas.random.random", return_value=1.0):
            for frame in range(12):
                pattern.update(leds, frame)
                colors.append(leds[index])
        self.assertGreater(colors[0][0], light.dim_color[0])
        self.assertLess(colors[0][0], light.color[0])
        self.assertEqual(colors[3], light.color)
        self.assertEqual(colors[-1], light.dim_color)
        self.assertTrue(all(a[0] <= b[0] for a, b in zip(colors[:3], colors[1:4])))
        self.assertTrue(all(a[0] >= b[0] for a, b in zip(colors[-6:], colors[-5:])))
        self.assertLessEqual(max(abs(a[0] - b[0]) for a, b in zip(colors, colors[1:])), 64)
        with patch("patterns.christmas.random.randint", return_value=720):
            pattern.update(leds, 12)
        self.assertEqual(leds[index], light.dim_color)
        self.assertEqual(leds[xy_to_index(8, 9)], pattern.background)

    def test_flash_spill_tints_surroundings_without_changing_neighboring_bulbs(self):
        pattern = ChristmasLightsMix()
        red = _FlashLight(8, 8, (255, 0, 0))
        blue = _FlashLight(9, 8, (0, 0, 255))
        pattern.lights = [red, blue]
        red.frames_remaining = 0
        blue.frames_remaining = 1000
        leds = [(0, 0, 0)] * NUM_LEDS
        with patch("patterns.christmas.random.random", return_value=1.0):
            for frame in range(4):
                pattern.update(leds, frame)
        near = leds[xy_to_index(8, 9)]
        far = leds[xy_to_index(8, 10)]
        self.assertGreater(near[0], far[0])
        self.assertGreater(far[0], pattern.background[0])
        self.assertGreaterEqual(near[0] - pattern.background[0], 55)
        self.assertLessEqual(near[0] - pattern.background[0], 65)
        self.assertEqual(leds[xy_to_index(0, 0)], pattern.background)
        self.assertEqual(leds[xy_to_index(9, 8)], blue.dim_color)

    def test_flash_spill_does_not_wrap_at_panel_edges(self):
        pattern = ChristmasLightsMix()
        light = _FlashLight(0, 0, (0, 0, 255))
        light.frames_remaining = 0
        pattern.lights = [light]
        leds = [(0, 0, 0)] * NUM_LEDS
        pattern.update(leds, 0)
        self.assertGreater(leds[xy_to_index(1, 0)][2], pattern.background[2])
        self.assertEqual(leds[xy_to_index(WIDTH - 1, 0)], pattern.background)
        self.assertEqual(leds[xy_to_index(0, HEIGHT - 1)], pattern.background)

    def test_independent_flashes_average_about_four_per_second_across_the_panel(self):
        rng = random.Random(27)
        starts = 0
        with patch("patterns.christmas.random.randint", side_effect=rng.randint), \
                patch("patterns.christmas.random.random", side_effect=rng.random):
            lights = ChristmasLightsMix().lights
            for _ in range(18000):
                for light in lights:
                    was_lit = light.lit
                    light.update()
                    starts += light.lit and not was_lit
        # Five minutes at 60 FPS, including rare follow-up flashes.
        self.assertGreaterEqual(starts, 1050)
        self.assertLessEqual(starts, 1350)

    def test_bulb_color_and_position_stay_fixed_across_flashes(self):
        light = _FlashLight(3, 5, (8, 35, 255))
        light.frames_remaining = 0
        for _ in range(3):
            with patch("patterns.christmas.random.randint", return_value=12), \
                    patch("patterns.christmas.random.random", return_value=1.0):
                colors = [light.update() for _ in range(12)]
                self.assertIn((8, 35, 255), colors)
                self.assertEqual(colors[-1], light.dim_color)
            light.frames_remaining = 0
            with patch("patterns.christmas.random.randint", return_value=720):
                self.assertEqual(light.update(), light.dim_color)
            light.frames_remaining = 0
            self.assertEqual((light.x, light.y, light.color), (3, 5, (8, 35, 255)))

    def test_bulbs_keep_flashing_independently_at_former_mode_boundaries(self):
        pattern = ChristmasLightsMix()
        original = [(light.x, light.y, light.color) for light in pattern.lights]
        for light in pattern.lights:
            light.frames_remaining = 10000
        leds = [(0, 0, 0)] * NUM_LEDS
        flashing = pattern.lights[0]
        for start in (0, 720, 814, 1440, 2160):
            flashing.lit = False
            flashing.frames_remaining = 0
            colors = []
            with patch("patterns.christmas.random.randint", return_value=12), \
                    patch("patterns.christmas.random.random", return_value=1.0):
                for age in range(12):
                    pattern.update(leds, start + age)
                    colors.append(leds[xy_to_index(flashing.x, flashing.y)])
                    self.assertTrue(all(
                        leds[xy_to_index(light.x, light.y)] == light.dim_color
                        for light in pattern.lights[1:]
                    ))
            self.assertEqual(colors[3], flashing.color)
            self.assertEqual(colors[-1], flashing.dim_color)
        self.assertEqual(original, [(light.x, light.y, light.color) for light in pattern.lights])

    def test_individual_flashes_reach_full_brightness_with_varied_durations(self):
        pattern = ChristmasLightsMix()
        lights = [_FlashLight(4, 8, (255, 255, 255)), _FlashLight(11, 8, (255, 255, 255))]
        pattern.lights = lights
        for light in lights:
            light.frames_remaining = 0
        leds = [(0, 0, 0)] * NUM_LEDS
        with patch("patterns.christmas.random.random", return_value=1.0), \
                patch("patterns.christmas.random.randint", side_effect=(12, 24, 720)):
            for frame in range(24):
                pattern.update(leds, frame)
                if frame == 3:
                    for light in lights:
                        self.assertEqual(leds[xy_to_index(light.x, light.y)], light.color)
                    self.assertEqual(leds[xy_to_index(4, 9)], leds[xy_to_index(11, 9)])
                if frame == 11:
                    self.assertEqual(leds[xy_to_index(4, 8)], lights[0].dim_color)
                    self.assertEqual(leds[xy_to_index(11, 8)], lights[1].color)
        for light in lights:
            self.assertEqual(leds[xy_to_index(light.x, light.y)], light.dim_color)

    def test_double_twinkle_has_a_short_gap_and_a_full_brightness_non_repeating_echo(self):
        light = _FlashLight(4, 8, (255, 255, 255))
        light.frames_remaining = 0
        levels = []
        with patch("patterns.christmas.random.random", return_value=0.0) as choose, \
                patch("patterns.christmas.random.randint", side_effect=(12, 6, 12, 360)):
            for _ in range(31):
                light.update()
                levels.append(light.level)
        self.assertEqual(levels[3], 1.0)
        self.assertTrue(all(level == 0 for level in levels[11:18]))
        self.assertEqual(levels[21], 1.0)
        self.assertTrue(all(level == 0 for level in levels[29:]))
        self.assertFalse(light.echo_pending)
        self.assertFalse(light.lit)
        self.assertEqual(light.frames_remaining, 359)
        self.assertEqual(choose.call_count, 1)

    def test_every_glint_reaches_full_brightness_and_double_twinkles_remain_rare(self):
        rng = random.Random(27)
        doubles = 0
        with patch("patterns.christmas.random.random", side_effect=rng.random):
            for _ in range(1000):
                light = _FlashLight(4, 8, (255, 255, 255))
                light.frames_remaining = 0
                for _ in range(4):
                    light.update()
                self.assertEqual(light.level, 1)
                doubles += light.echo_pending
        self.assertGreaterEqual(doubles, 40)
        self.assertLessEqual(doubles, 120)

    def test_warm_white_and_white_halos_use_the_same_intensity(self):
        pattern = ChristmasLightsMix()
        warm = _FlashLight(4, 8, pattern.lights[0].color)
        white = _FlashLight(11, 8, (255, 255, 255))
        pattern.lights = [warm, white]
        warm.frames_remaining = white.frames_remaining = 0
        leds = [(0, 0, 0)] * NUM_LEDS
        with patch("patterns.christmas.random.random", return_value=1.0):
            for frame in range(4):
                pattern.update(leds, frame)
        warm_halo = leds[xy_to_index(4, 9)]
        white_halo = leds[xy_to_index(11, 9)]
        self.assertEqual(white_halo, (61, 126, 69))
        self.assertEqual(warm_halo[0], white_halo[0])
        self.assertGreater(
            warm_halo[1] - pattern.background[1], warm_halo[2] - pattern.background[2]
        )
        self.assertEqual(leds[xy_to_index(warm.x, warm.y)], warm.color)
        self.assertEqual(leds[xy_to_index(white.x, white.y)], white.color)

    def test_bulbs_alternate_pale_warm_white_and_white_along_all_three_rows(self):
        pattern = ChristmasLightsMix()
        for row in range(3):
            lights = pattern.lights[row * WIDTH:(row + 1) * WIDTH]
            for column, light in enumerate(lights):
                r, g, b = light.color
                if column % 2 == 0:
                    self.assertGreater(r, max(g, b))
                    self.assertGreater(g, b)
                    self.assertLessEqual(r - b, 80)
                else:
                    self.assertEqual(light.color, (255, 255, 255))
                if column:
                    self.assertNotEqual(light.color, lights[column - 1].color)

    def test_colored_bulbs_form_three_rows_with_two_row_deep_sags(self):
        pattern = ChristmasLightsMix()
        self.assertEqual(len(pattern.lights), 48)
        for row in range(3):
            lights = pattern.lights[row * WIDTH:(row + 1) * WIDTH]
            self.assertEqual([light.x for light in lights], list(range(WIDTH)))
            for section in (lights[:8], lights[8:]):
                self.assertEqual(section[0].y, section[-1].y)
                self.assertEqual(section[3].y - section[0].y, 2)
                self.assertEqual(section[4].y - section[-1].y, 2)
            if row:
                above = pattern.lights[(row - 1) * WIDTH:row * WIDTH]
                self.assertTrue(all(a.y < b.y for a, b in zip(above, lights)))
                self.assertLess(max(light.y for light in above), min(light.y for light in lights))

    def test_row_positions_and_colors_are_fixed_across_resets_without_duplicates(self):
        first = ChristmasLightsMix()
        second = ChristmasLightsMix()
        layout = [(light.x, light.y, light.color) for light in first.lights]
        self.assertEqual(layout, [(light.x, light.y, light.color) for light in second.lights])
        positions = [(light.x, light.y) for light in first.lights]
        self.assertEqual(len(set(positions)), len(positions))
        self.assertTrue(all(0 <= x < WIDTH and 0 <= y < HEIGHT for x, y in positions))


if __name__ == "__main__":
    unittest.main()
