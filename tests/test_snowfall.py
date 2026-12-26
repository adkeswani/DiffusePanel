import unittest
from unittest.mock import patch

from patterns import ALL_PATTERNS
from patterns.base import HEIGHT, NUM_LEDS, WIDTH, xy_to_index
from patterns.snowfall import MAX_SETTLED_FLAKES, STEP_FRAMES, Snowfall


class SnowfallTests(unittest.TestCase):
    def setUp(self):
        self.pattern = Snowfall()
        self.leds = [(17, 23, 42)] * NUM_LEDS
        self.no_spawn = patch("patterns.snowfall.random.random", return_value=1.0)
        self.no_spawn.start()
        self.addCleanup(self.no_spawn.stop)

    def test_flakes_drift_down_and_render_varying_white(self):
        self.pattern.flakes = [(3, 2, 210), (8, 4, 245)]
        with patch("patterns.snowfall.random.choice", return_value=1):
            self.pattern.update(self.leds, 0)
        self.assertEqual(self.pattern.flakes, [(4, 3, 210), (9, 5, 245)])
        self.assertEqual(self.leds[xy_to_index(4, 3)], (210, 210, 210))
        self.assertEqual(self.leds[xy_to_index(9, 5)], (245, 245, 245))
        self.assertEqual(self.leds[xy_to_index(3, 2)], (0, 0, 0))
        self.pattern.update(self.leds, STEP_FRAMES - 1)
        self.assertEqual(self.pattern.flakes, [(4, 3, 210), (9, 5, 245)])

    def test_snow_settles_at_floor_and_on_pile(self):
        self.pattern.snow[4][HEIGHT - 1] = 220
        self.pattern.flakes = [(2, HEIGHT - 1, 205), (4, HEIGHT - 2, 250)]
        self.pattern._step()
        self.assertEqual(self.pattern.flakes, [])
        self.assertEqual(self.pattern.snow[2][HEIGHT - 1], 205)
        self.assertEqual(self.pattern.snow[4][-2:], [250, 220])

    def _fill_pile(self, count):
        for index in range(count):
            x = index % WIDTH
            y = HEIGHT - 1 - index // WIDTH
            self.pattern.snow[x][y] = 200 + index % 56

    def test_seventy_fifth_settled_flake_drops_entire_pile_once(self):
        self._fill_pile(74)
        before = [column[:] for column in self.pattern.snow]
        self.pattern.flakes = [(10, 11, 255), (10, 2, 225)]
        with patch("patterns.snowfall.random.choice", return_value=0):
            self.pattern._step()
        before[10][11] = 255
        self.assertEqual(self.pattern.snow, [[0] + col[:-1] for col in before])
        self.assertEqual(self.pattern.flakes, [(10, 3, 225)])
        self.assertEqual(sum(bool(v) for col in self.pattern.snow for v in col), 59)

    def test_seventy_four_settled_plus_airborne_snow_do_not_clear(self):
        self._fill_pile(74)
        before = [column[:] for column in self.pattern.snow]
        self.pattern.flakes = [(12, 9, 215), (10, 2, 225)]
        with patch("patterns.snowfall.random.choice", return_value=0):
            self.pattern._step()
        self.assertEqual(self.pattern.snow, before)
        self.assertEqual(self.pattern.flakes, [(12, 10, 215), (10, 3, 225)])

    def test_threshold_clears_before_next_flake_can_settle(self):
        self._fill_pile(74)
        self.pattern.flakes = [(10, 11, 255), (10, 10, 210)]
        with patch("patterns.snowfall.random.choice", return_value=0):
            self.pattern._step()
        self.assertEqual(self.pattern.snow[10][11], 0)
        self.assertEqual(self.pattern.snow[10][12], 255)
        self.assertEqual(self.pattern.flakes, [(10, 11, 210)])

    def test_remaining_pile_rebuilds_to_seventy_five_before_next_drop(self):
        self._fill_pile(74)
        self.pattern.flakes = [(10, 11, 255)]
        self.pattern._step()
        for count in range(60, MAX_SETTLED_FLAKES + 1):
            x = (count - 60) % WIDTH
            top = next(y for y, value in enumerate(self.pattern.snow[x]) if value)
            self.pattern.flakes = [(x, top - 1, 220)]
            self.pattern._step()
            expected = count if count < MAX_SETTLED_FLAKES else count - WIDTH
            self.assertEqual(
                sum(bool(v) for col in self.pattern.snow for v in col), expected
            )

    def test_full_column_blocks_spawning_without_early_clear(self):
        self.pattern.snow[3][1:] = [220] * (HEIGHT - 1)
        self.pattern.flakes = [(3, 0, 255)]
        with patch("patterns.snowfall.random.random", return_value=0.0), \
             patch("patterns.snowfall.random.randrange", return_value=3):
            self.pattern._step()
            self.pattern._step()
        self.assertEqual(self.pattern.snow[3], [255] + [220] * (HEIGHT - 1))
        self.assertEqual(self.pattern.flakes, [])

    def test_spawn_and_reset(self):
        with patch("patterns.snowfall.random.random", return_value=0.0), \
             patch("patterns.snowfall.random.randrange", return_value=WIDTH - 1), \
             patch("patterns.snowfall.random.randint", return_value=207):
            self.pattern.update(self.leds, 0)
        self.assertEqual(self.pattern.flakes, [(WIDTH - 1, 0, 207)])
        self.assertEqual(self.leds[xy_to_index(WIDTH - 1, 0)], (207,) * 3)
        self.pattern = Snowfall()
        self.pattern.update(self.leds, 1)
        self.assertEqual(self.pattern.flakes, [])
        self.assertTrue(all(pixel == (0, 0, 0) for pixel in self.leds))
        self.assertIn(Snowfall, ALL_PATTERNS)


if __name__ == "__main__":
    unittest.main()
