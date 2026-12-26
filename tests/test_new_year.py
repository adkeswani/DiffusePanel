import math
import random
import unittest
from unittest.mock import patch

from patterns import ALL_PATTERNS
from patterns.base import NUM_LEDS, xy_to_index
from patterns.new_year import (
    GOLD, CelebrationRibbons, ChampagneBubbles, Confetti, DiscoBall,
    FireworksEmbers, MidnightBloom, YearTransition, _Firework, _plot,
)


class NewYearTests(unittest.TestCase):
    def setUp(self):
        random.seed(2027)
        self.leds = [(0, 0, 0)] * NUM_LEDS

    def test_browser_order(self):
        self.assertEqual(ALL_PATTERNS[:7], [
            FireworksEmbers, YearTransition, DiscoBall, ChampagneBubbles,
            Confetti, CelebrationRibbons, MidnightBloom,
        ])

    def test_subpixel_sparks_clip_without_wrapping(self):
        _plot(self.leds, -0.5, 4.0, (200, 100, 50))
        self.assertEqual(self.leds[xy_to_index(0, 4)], (100, 50, 25))
        self.assertEqual(sum(any(pixel) for pixel in self.leds), 1)
        _plot(self.leds, -2.0, 4.0, GOLD)
        self.assertEqual(sum(any(pixel) for pixel in self.leds), 1)

    def test_year_holds_exact_digit_masks(self):
        pattern = YearTransition()
        for frame, suffix, color in ((0, pattern.six, GOLD),
                                     (480, pattern.seven, GOLD)):
            pattern.update(self.leds, frame)
            expected = {xy_to_index(x, y) for x, y in pattern.prefix + suffix}
            self.assertEqual({i for i, pixel in enumerate(self.leds) if any(pixel)},
                             expected)
            self.assertTrue(all(self.leds[i] == color for i in expected))

    def test_prefix_stays_visible_while_six_crumbles(self):
        pattern = YearTransition()
        pattern.update(self.leds, 240)
        self.assertTrue(all(self.leds[xy_to_index(x, y)] == GOLD
                            for x, y in pattern.prefix))
        self.assertTrue(any(self.leds[xy_to_index(x, y)] != GOLD
                            for x, y in pattern.six))

    def test_bold_year_fits_square_with_separate_digits(self):
        pattern = YearTransition()
        pattern.update(self.leds, 90)
        rows = [
            "".join("#" if any(self.leds[xy_to_index(x, y)]) else "."
                    for x in range(16))
            for y in range(16)
        ]
        self.assertEqual(rows, [
            "..#####..#####..",
            "..#####..##.##..",
            ".....##..##.##..",
            "..#####..##.##..",
            "..##.....##.##..",
            "..#####..##.##..",
            "..#####..#####..",
            "................",
            "................",
            "..#####..#####..",
            "..#####..#####..",
            ".....##..##.....",
            "..#####..#####..",
            "..##.....##.##..",
            "..#####..##.##..",
            "..#####..#####..",
        ])
        pattern.update(self.leds, 480)
        self.assertEqual(
            ["".join("#" if any(self.leds[xy_to_index(x, y)]) else "."
                     for x in range(9, 14)) for y in range(9, 16)],
            ["#####", "#####", "...##", "...##", "..##.", "..##.", "..##."],
        )

    def test_full_cycles_are_bounded_and_replayable(self):
        for pattern in (FireworksEmbers(), YearTransition(), DiscoBall(),
                        ChampagneBubbles(), Confetti(), CelebrationRibbons(), MidnightBloom()):
            frames = 11520 if isinstance(pattern, YearTransition) else 1920
            for frame in range(frames):
                pattern.update(self.leds, frame)
                self.assertEqual(len(self.leds), NUM_LEDS)
                self.assertTrue(all(
                    len(pixel) == 3 and all(isinstance(c, int) and 0 <= c <= 255
                                           for c in pixel)
                    for pixel in self.leds
                ))
            pattern.update(self.leds, 90)
            expected = self.leds.copy()
            pattern.update(self.leds, 1200)
            pattern.update(self.leds, 90)
            self.assertEqual(self.leds, expected)

    def test_bubbles_rise_and_confetti_falls(self):
        for pattern, attribute, direction in (
            (ChampagneBubbles(), "bubbles", -1),
            (Confetti(), "pieces", 1),
        ):
            setattr(pattern, attribute, [(7.0, 300, 60, 0.0, GOLD)])
            positions = []
            for frame in (0, 30):
                with patch("patterns.new_year._plot") as plot:
                    pattern.update(self.leds, frame)
                    positions.append(plot.call_args_list[0].args[1:3])
            self.assertGreater((positions[1][1] - positions[0][1]) * direction, 1.0)
            self.assertNotEqual(positions[0][0], positions[1][0])

    def test_bubbles_pop_near_surface_and_confetti_stays_sparse(self):
        pattern = ChampagneBubbles()
        pattern.bubbles = [(7.0, 300, 270, 0.0, GOLD)]
        with patch("patterns.new_year._plot") as plot:
            pattern.update(self.leds, 0)
            pops = [call.args[1:3] for call in plot.call_args_list[2:]]
            self.assertEqual(len(pops), 2)
            self.assertLess(pops[0][0], 7.0)
            self.assertGreater(pops[1][0], 7.0)
            self.assertTrue(all(y < 1.0 for _, y in pops))
        confetti = Confetti()
        for frame in (0, 90, 180, 270):
            confetti.update(self.leds, frame)
            self.assertTrue(0 < sum(any(pixel) for pixel in self.leds) <= 48)

    def test_ribbons_have_broad_colored_bands_and_move(self):
        pattern = CelebrationRibbons()
        pattern.update(self.leds, 0)
        first = self.leds.copy()
        bright = [pixel for pixel in first if max(pixel) > 80]
        self.assertGreater(len(bright), 64)
        self.assertGreater(len({max(range(3), key=lambda c: pixel[c]) for pixel in bright}), 1)
        pattern.update(self.leds, 120)
        self.assertNotEqual(self.leds, first)

    def test_midnight_ripples_expand_over_blue_background(self):
        pattern = MidnightBloom()
        cx, cy = pattern.centers[0]
        radii = []
        for frame in (30, 120):
            pattern.update(self.leds, frame)
            weighted = total = 0.0
            for y in range(16):
                for x in range(16):
                    r, g, b = self.leds[xy_to_index(x, y)]
                    self.assertGreaterEqual(b, pattern.BACKGROUND[2])
                    self.assertGreaterEqual(g, pattern.BACKGROUND[1])
                    weight = r - pattern.BACKGROUND[0]
                    weighted += math.hypot(x - cx, y - cy) * weight
                    total += weight
            self.assertGreater(total, 100)
            radii.append(weighted / total)
        self.assertGreater(radii[1], radii[0] + 1.0)

    def test_firework_launch_burst_and_expiration(self):
        shell = _Firework()
        for age in (24, 80, 130):
            self.leds = [(0, 0, 0)] * NUM_LEDS
            shell.draw(self.leds, age)
            self.assertTrue(any(any(pixel) for pixel in self.leds))
        self.leds = [(0, 0, 0)] * NUM_LEDS
        shell.draw(self.leds, shell.LAUNCH_FRAMES + shell.BURST_FRAMES)
        self.assertFalse(any(any(pixel) for pixel in self.leds))

    def test_bursts_can_reach_high_and_low_on_panel(self):
        heights = [_Firework().y for _ in range(48)]
        self.assertTrue(all(1.0 <= y <= 11.0 for y in heights))
        self.assertLess(min(heights), 3.0)
        self.assertGreater(max(heights), 9.0)

    def test_fireworks_overlap_and_wrap_without_losing_embers(self):
        pattern = FireworksEmbers()
        for frame, active in ((120, ((0, 120),)),
                              (180, ((0, 180), (1, 30))),
                              (930, ((5, 180), (0, 30)))):
            expected = [(0, 0, 0)] * NUM_LEDS
            for index, age in active:
                pattern.shells[index].draw(expected, age)
            pattern.update(self.leds, frame)
            self.assertEqual(self.leds, expected)
            if len(active) > 1:
                for index, age in active:
                    single = [(0, 0, 0)] * NUM_LEDS
                    pattern.shells[index].draw(single, age)
                    self.assertNotEqual(self.leds, single)

    def test_willow_finishes_within_three_seconds_of_burst(self):
        with patch("patterns.new_year.random.choice",
                   side_effect=lambda choices: "willow" if "willow" in choices else choices[0]):
            shell = _Firework()
        for burst_age, visible in ((120, True), (170, False), (220, False)):
            self.leds = [(0, 0, 0)] * NUM_LEDS
            shell.draw(self.leds, shell.LAUNCH_FRAMES + burst_age)
            self.assertEqual(any(any(pixel) for pixel in self.leds), visible)

    def test_double_burst_adds_delayed_secondary_sparks(self):
        with patch("patterns.new_year.random.choice",
                   side_effect=lambda choices: "double" if "willow" in choices else choices[0]):
            shell = _Firework()
        shell.x, shell.y = 7, 4.0
        sparks = shell.sparks
        for burst_age in (41, 70):
            combined = [(0, 0, 0)] * NUM_LEDS
            shell.sparks = sparks
            shell.draw(combined, shell.LAUNCH_FRAMES + burst_age)
            primary = [(0, 0, 0)] * NUM_LEDS
            shell.sparks = [spark for spark in sparks if not spark.delay]
            shell.draw(primary, shell.LAUNCH_FRAMES + burst_age)
            if burst_age < 42:
                self.assertEqual(combined, primary)
            else:
                self.assertNotEqual(combined, primary)

    def test_only_double_and_willow_bursts_are_selected(self):
        self.assertEqual({_Firework().style for _ in range(48)}, {"double", "willow"})

    def test_willow_forms_separated_bright_falling_trails(self):
        with patch("patterns.new_year.random.choice",
                   side_effect=lambda choices: "willow" if "willow" in choices else choices[0]):
            shell = _Firework()
        shell.x, shell.y = 7, 3.0
        shell.gravity = 1.8 * (14.0 - shell.y) / shell.BURST_FRAMES ** 2
        shell.draw(self.leds, shell.LAUNCH_FRAMES + 119)
        visible = {(x, y) for x in range(16) for y in range(16)
                   if self.leds[xy_to_index(x, y)][0] >= 30}
        columns = sorted({x for x, _ in visible})
        self.assertEqual(len(columns), 5)
        self.assertTrue(all(b - a >= 2 for a, b in zip(columns, columns[1:])))
        self.assertGreaterEqual(max(y for _, y in visible), 6)
        self.assertGreaterEqual(len({y for _, y in visible}), 4)
        self.assertTrue(all(r >= g >= b for r, g, b in self.leds))

    def test_willow_has_two_pixel_lift_then_falls_quickly(self):
        with patch("patterns.new_year.random.choice",
                   side_effect=lambda choices: "willow" if "willow" in choices else choices[0]):
            shell = _Firework()
        with patch("patterns.new_year._plot") as plot:
            shell.draw(self.leds, shell.LAUNCH_FRAMES + 20)
            early = [call.args[1:3] for call in plot.call_args_list]
            self.assertTrue(all(y >= shell.y - 2.0 for _, y in early))
            self.assertLess(min(y for _, y in early), shell.y)
            self.assertLess(max(y for _, y in early) - shell.y, 1.0)
            self.assertGreater(max(x for x, _ in early) - min(x for x, _ in early), 3.0)
            for spark, (_, y) in zip(shell.sparks, early[::len(shell.tail_weights)]):
                travel = shell.drag * (1.0 - math.exp(-32.0 / shell.drag))
                unlifted_y = shell.y + spark.vy * travel + shell.gravity * 32.0 ** 2
                self.assertAlmostEqual(unlifted_y - y, 2.0)
            plot.reset_mock()
            shell.draw(self.leds, shell.LAUNCH_FRAMES + 100)
            late = [call.args[1:3] for call in plot.call_args_list]
            self.assertTrue(all(y >= shell.y for _, y in late))
            self.assertGreater(max(y for _, y in late), max(y for _, y in early) + 1.0)
            heads = late[::len(shell.tail_weights)]
            self.assertTrue(all(y >= shell.y + 0.6 * (14.0 - shell.y) for _, y in heads))

    def test_willow_trails_leave_blank_columns_after_spreading(self):
        with patch("patterns.new_year.random.choice",
                   side_effect=lambda choices: "willow" if "willow" in choices else choices[0]):
            shell = _Firework()
        shell.x = 7
        for age in (40, 60, 90):
            self.leds = [(0, 0, 0)] * NUM_LEDS
            shell.draw(self.leds, shell.LAUNCH_FRAMES + age)
            columns = sorted({x for x in range(16) for y in range(16)
                              if any(self.leds[xy_to_index(x, y)])})
            self.assertEqual(len(columns), 5)
            self.assertTrue(all(b - a >= 2 for a, b in zip(columns, columns[1:])))

    def test_rising_firework_is_silver_and_stays_in_one_column(self):
        for _ in range(12):
            shell = _Firework()
            for age in range(shell.LAUNCH_FRAMES):
                self.leds = [(0, 0, 0)] * NUM_LEDS
                shell.draw(self.leds, age)
                columns = {
                    x for x in range(16) for y in range(16)
                    if any(self.leds[xy_to_index(x, y)])
                }
                self.assertEqual(columns, {shell.x})
                self.assertTrue(all(r == g == b for r, g, b in self.leds))
            self.leds = [(0, 0, 0)] * NUM_LEDS
            shell.draw(self.leds, shell.LAUNCH_FRAMES)
            self.assertTrue(any(any(self.leds[xy_to_index(shell.x, y)])
                                for y in range(16)))

    def test_year_cycle_restarts_cleanly(self):
        pattern = YearTransition()
        pattern.update(self.leds, 960)
        first_frame = self.leds.copy()
        self.assertEqual({i for i, pixel in enumerate(self.leds) if any(pixel)},
                         {xy_to_index(x, y) for x, y in pattern.prefix + pattern.six})
        pattern.update(self.leds, 959)
        self.assertTrue(all(abs(a - b) <= 4
                            for before, after in zip(self.leds, first_frame)
                            for a, b in zip(before, after)))
        pattern.update(self.leds, 90)
        expected = self.leds.copy()
        pattern.update(self.leds, 1050)
        pattern.update(self.leds, 90)
        self.assertEqual(self.leds, expected)

    def test_prefix_stays_gold_while_seven_gathers(self):
        pattern = YearTransition()
        pattern.update(self.leds, 360)
        self.assertTrue(all(self.leds[xy_to_index(x, y)] == (183, 133, 25)
                            for x, y in pattern.prefix))

    def test_year_pulses_without_changing_shape_or_gold_hue(self):
        pattern = YearTransition()
        pattern.update(self.leds, 0)
        bright = self.leds.copy()
        pattern.update(self.leds, 120)
        self.assertEqual([bool(any(pixel)) for pixel in self.leds],
                         [bool(any(pixel)) for pixel in bright])
        for peak, dim in zip(bright, self.leds):
            if any(peak):
                self.assertTrue(0.7 < dim[0] / peak[0] < 0.8)
                self.assertAlmostEqual(dim[1] / dim[0], GOLD[1] / GOLD[0], delta=0.01)
                self.assertAlmostEqual(dim[2] / dim[0], GOLD[2] / GOLD[0], delta=0.01)

    def test_reassembly_reverses_crumble_for_all_2026_pixels(self):
        pattern = YearTransition()
        with patch.object(pattern, "_scatter", wraps=pattern._scatter) as scatter:
            for frame, progress in ((720, 1.0), (750, 0.75), (780, 0.5), (810, 0.25)):
                pattern.update(self.leds, frame)
                scatter.assert_called_with(
                    self.leds, pattern.prefix + pattern.six, progress, frame
                )
                if frame == 720:
                    self.assertFalse(any(any(pixel) for pixel in self.leds))
                else:
                    self.assertTrue(any(any(pixel) for pixel in self.leds))
        pattern.update(self.leds, 840)
        self.assertEqual(
            {i for i, pixel in enumerate(self.leds) if any(pixel)},
            {xy_to_index(x, y) for x, y in pattern.prefix + pattern.six},
        )

    def test_crumble_variations_have_distinct_motion_and_reverse_paths(self):
        pattern = YearTransition()
        pixels = [(3, 1), (12, 14)]
        pattern.departures = {pixel: (0.0, 4.0, 0.0) for pixel in pixels}
        positions = {}
        for cycle, mode in enumerate(pattern.CRUMBLES):
            with patch("patterns.new_year._plot") as plot:
                pattern._scatter(self.leds, pixels, 0.4, cycle * 960 + 648)
                forward = [call.args[1:3] for call in plot.call_args_list]
                plot.reset_mock()
                pattern._scatter(self.leds, pixels, 0.4, cycle * 960 + 792)
                self.assertEqual(forward, [call.args[1:3] for call in plot.call_args_list])
                positions[mode] = forward
        self.assertGreater(positions["Wind"][0][0], positions["Falling"][0][0] + 1)
        self.assertLess(positions["Outward"][0][0], pixels[0][0])
        self.assertLess(positions["Outward"][0][1], pixels[0][1])
        self.assertGreater(positions["Outward"][1][0], pixels[1][0])
        self.assertGreater(positions["Outward"][1][1], pixels[1][1])
        self.assertGreater(positions["Cascade"][0][1], pixels[0][1])
        self.assertEqual(positions["Cascade"][1], pixels[1])

    def test_wind_only_pushes_right_and_leaves_the_panel(self):
        pattern = YearTransition()
        pixels = pattern.prefix + pattern.seven
        pattern.departures = {pixel: (-2.0, 4.0, 0.0) for pixel in pixels}
        previous = [x for x, _ in pixels]
        for progress in (0.0, 0.1, 0.4, 0.7, 1.0):
            with patch("patterns.new_year._plot") as plot:
                pattern._scatter(self.leds, pixels, progress, 960 + 648)
                positions = [call.args[1] for call in plot.call_args_list]
            self.assertTrue(all(px >= x for px, (x, _) in zip(positions, pixels)))
            self.assertTrue(all(px >= before for px, before in zip(positions, previous)))
            if progress == 1.0:
                self.assertTrue(all(px >= 16 for px in positions))
            previous = positions

    def test_shared_2027_pixels_retrace_paths_when_rebuilding_2026(self):
        pattern = YearTransition()
        outgoing = pattern.prefix + pattern.seven
        incoming = pattern.prefix + pattern.six
        for cycle in range(4):
            with patch("patterns.new_year._plot") as plot:
                pattern.update(self.leds, cycle * 960 + 636)
                forward = dict(zip(outgoing, [call.args[1:3] for call in plot.call_args_list]))
                plot.reset_mock()
                pattern.update(self.leds, cycle * 960 + 804)
                reverse = dict(zip(incoming, [call.args[1:3] for call in plot.call_args_list]))
            for pixel in forward.keys() & reverse.keys():
                self.assertEqual(forward[pixel], reverse[pixel])

    def test_seven_reverses_six_crumble_for_every_mode(self):
        pattern = YearTransition()
        for cycle in range(4):
            with patch("patterns.new_year._plot") as plot:
                pattern.update(self.leds, cycle * 960 + 216)
                forward = dict(zip(pattern.six, [
                    call.args[1:3] for call in plot.call_args_list[len(pattern.prefix):]
                ]))
                plot.reset_mock()
                pattern.update(self.leds, cycle * 960 + 384)
                reverse = dict(zip(pattern.seven, [
                    call.args[1:3] for call in plot.call_args_list[len(pattern.prefix):]
                ]))
            for pixel in forward.keys() & reverse.keys():
                self.assertEqual(forward[pixel], reverse[pixel])
            with patch.object(pattern, "_scatter", wraps=pattern._scatter) as scatter:
                frame = cycle * 960 + 384
                pattern.update(self.leds, frame)
                scatter.assert_called_once_with(self.leds, pattern.seven, 0.3, frame)

    def test_2026_reassembles_in_next_look_before_loop_boundary(self):
        pattern = YearTransition()
        expected_mask = {xy_to_index(x, y) for x, y in pattern.prefix + pattern.six}
        for cycle, look in enumerate(("Rainbow", "Sparkles", "Gold")):
            frame = cycle * 960 + 840
            pattern.update(self.leds, frame)
            self.assertIn(look, pattern.name)
            self.assertEqual({i for i, pixel in enumerate(self.leds) if any(pixel)}, expected_mask)
            colors = {self.leds[i] for i in expected_mask}
            self.assertEqual(len(colors) == 1, look == "Gold")
            pattern.update(self.leds, cycle * 960 + 780)
            self.assertIn(look, pattern.name)
            self.assertTrue(any(any(pixel) for pixel in self.leds))

    def test_disco_has_mirror_highlights_and_moving_outer_reflections(self):
        pattern = DiscoBall()
        highlights = []
        reflections = []
        for frame in (0, 90, 180, 270):
            pattern.update(self.leds, frame)
            highlights.append(max(min(self.leds[idx]) for idx, *_ in pattern.surface))
            reflections.append({
                (x, y): self.leds[xy_to_index(x, y)]
                for x in range(16) for y in range(16)
                if math.hypot(x - pattern.cx, y - pattern.cy) > pattern.radius
                and any(self.leds[xy_to_index(x, y)])
            })
        self.assertGreater(max(highlights), 120)
        self.assertTrue(all(len(spots) >= 8 for spots in reflections))
        self.assertNotEqual(reflections[0], reflections[1])

    def test_looks_rotate_with_readable_masks_and_visible_sparkles(self):
        pattern = YearTransition()
        expected = {xy_to_index(x, y) for x, y in pattern.prefix + pattern.six}
        for cycle, look in enumerate(pattern.LOOKS):
            pattern.update(self.leds, cycle * 960 + 90)
            self.assertIn(look, pattern.name)
            self.assertEqual({i for i, pixel in enumerate(self.leds) if any(pixel)}, expected)
            colors = {self.leds[i] for i in expected}
            if look == "Gold":
                self.assertEqual(len(colors), 1)
            elif look == "Rainbow":
                self.assertTrue(all(any(pixel[c] > pixel[(c + 1) % 3] * 2
                                        for pixel in colors) for c in range(3)))
            else:
                self.assertTrue(any(b > 100 for _, _, b in colors))
                self.assertTrue(any(b < 40 for _, _, b in colors))
                previous = self.leds.copy()
                pattern.update(self.leds, cycle * 960 + 110)
                self.assertNotEqual(self.leds, previous)

    def test_look_changes_are_smooth_at_loop_boundaries(self):
        pattern = YearTransition()
        for cycle in range(1, 13):
            pattern.update(self.leds, cycle * 960 - 1)
            previous = self.leds.copy()
            pattern.update(self.leds, cycle * 960)
            self.assertTrue(all(abs(a - b) <= 16
                                for before, after in zip(previous, self.leds)
                                for a, b in zip(before, after)))

    def test_dissolve_preserves_gold_at_boundary(self):
        pattern = YearTransition()
        pattern.update(self.leds, 599)
        expected = self.leds.copy()
        pattern.update(self.leds, 600)
        self.assertEqual(self.leds, expected)


if __name__ == "__main__":
    unittest.main()
