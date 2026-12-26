"""Validate Christmas firmware and simulator parity where behavior is shared."""

import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from patterns.base import HEIGHT, WIDTH, xy_to_index
from patterns.christmas import ChristmasTwinkles


ROOT = Path(__file__).resolve().parents[1]

# Only hardware/FastLED I/O is replaced; the pattern algorithms are compiled
# directly from the sketch. Zero-valued RNG matches the Python fixtures below.
FASTLED_STUB = r"""
#pragma once
#include <algorithm>
#include <cstdint>
#include <cstring>
#include <cmath>
struct CRGB {
    uint8_t r, g, b;
    CRGB(uint8_t r = 0, uint8_t g = 0, uint8_t b = 0): r(r), g(g), b(b) {}
    CRGB& operator+=(const CRGB& other) {
        r = std::min(255, int(r) + other.r);
        g = std::min(255, int(g) + other.g);
        b = std::min(255, int(b) + other.b);
        return *this;
    }
    static const CRGB Black;
};
inline const CRGB CRGB::Black = CRGB();
inline void fill_solid(CRGB* leds, int count, const CRGB& color) {
    for (int i = 0; i < count; i++) leds[i] = color;
}
inline void nscale8(CRGB* leds, int count, uint8_t amount) {
    for (int i = 0; i < count; i++) {
        leds[i].r = (unsigned(leds[i].r) * (amount + 1)) >> 8;
        leds[i].g = (unsigned(leds[i].g) * (amount + 1)) >> 8;
        leds[i].b = (unsigned(leds[i].b) * (amount + 1)) >> 8;
    }
}
inline uint64_t mockMicros = 0;
inline uint32_t millis() { return mockMicros / 1000; }
inline uint32_t micros() { return mockMicros; }
inline void delay(uint32_t ms) { mockMicros += uint64_t(ms) * 1000; }
inline void delayMicroseconds(uint32_t us) { mockMicros += us; }
inline uint16_t random16(uint16_t = 65535) { return 0; }
inline void random16_set_seed(uint16_t) {}
inline void randomSeed(uint32_t) {}
inline uint32_t esp_random() { return 1; }
struct SerialStub {
    void begin(int) {}
    template<class T> void print(T) {}
    template<class T> void println(T) {}
};
inline SerialStub Serial;
struct WS2812B {};
enum { D0, GRB, TypicalLEDStrip };
struct FastLEDStub {
    int brightness = 0, powerCap = 0;
    template<class LED, int Pin, int Order>
    FastLEDStub& addLeds(CRGB*, int) { return *this; }
    FastLEDStub& setCorrection(int) { return *this; }
    void setBrightness(int value) { brightness = value; }
    void setMaxPowerInVoltsAndMilliamps(int, int value) { powerCap = value; }
    void clear(bool = false) {}
    void show() {}
};
inline FastLEDStub FastLED;
#define PI 3.14159265358979323846
#define constrain(x, lo, hi) ((x) < (lo) ? (lo) : ((x) > (hi) ? (hi) : (x)))
#define min(a, b) ((a) < (b) ? (a) : (b))
#define max(a, b) ((a) > (b) ? (a) : (b))
"""

HARNESS = r"""
#include <iostream>
#include <string>
#include <cassert>
#include "ChristmasPatterns.ino"
int main(int argc, char** argv) {
    if (argc == 2 && std::string(argv[1]) == "snow") {
        for (int brightness : {25, 140, 255}) {
            snowfallInit();
            flakes[0] = {8, 9, (uint8_t)brightness};
            flakeCount = 1;
            snow[8][10] = 220;
            settledCount = 1;
            snowfallStep();
            assert(flakes[0].x == 7 && flakes[0].y == 10);
            assert(settledCount == 1 && !snow[8][9]);
            flakes[0].y = HEIGHT - 1;
            frame = 6;
            patternSnowfall();
            assert(snow[7][HEIGHT - 1] == brightness);
            auto pixel = leds[xyToIndex(7, HEIGHT - 1)];
            assert(pixel.r == brightness && pixel.g == brightness && pixel.b == brightness);
        }
        snowfallInit();
        patternSnowfall();
        assert(flakes[0].brightness == 25);
        std::cout << "true\n";
        return 0;
    }
    if (argc == 2 && std::string(argv[1]) == "fire-height") {
        fireplaceInit();
        for (int step = 0; step < 100; step++) {
            for (int x = 0; x < WIDTH; x++) fireHeat[x][HEIGHT - 1] = 1;
            fireplaceStep();
        }
        int height = 1;
        for (int y = 0; y < HEIGHT - 1; y++) height += fireHeat[8][y] > 0;
        std::cout << height << "\n";
        return 0;
    }
    if (argc == 2 && std::string(argv[1]) == "candy-directions") {
        for (int slant : {-1, 1}) for (int scroll : {-1, 1}) {
            candySlant = slant;
            candyScroll = scroll;
            frame = 600;
            patternCandyCane();
            assert(candySlant == slant && candyScroll == scroll);
            for (int x = 0; x < WIDTH; x++) for (int y = 0; y < HEIGHT; y++) {
                double position = x + slant * y - scroll * (600 * 0.02875);
                position -= 16 * floor(position / 16);
                const CRGB palette[] = {CRGB(220,220,210), CRGB(210,4,6), CRGB(220,220,210), CRGB(4,190,12)};
                int stripe = int(position / 4);
                double t = fmax(0.0, (fmod(position, 4) - 2) / 2);
                t = t * t * (3 - 2 * t);
                auto a = palette[stripe], b = palette[(stripe + 1) % 4];
                auto actual = leds[xyToIndex(x, y)];
                assert(abs(int(actual.r) - int(a.r + (int(b.r) - a.r) * t)) <= 1);
                assert(abs(int(actual.g) - int(a.g + (int(b.g) - a.g) * t)) <= 1);
                assert(abs(int(actual.b) - int(a.b + (int(b.b) - a.b) * t)) <= 1);
            }
        }
        std::cout << "true\n";
        return 0;
    }
    if (argc == 2 && std::string(argv[1]) == "tree-modes") {
        for (uint32_t start : {123456u, UINT32_MAX - 1000u}) {
            mockMicros = uint64_t(start) * 1000;
            christmasLightsInit();
            for (uint32_t elapsed : {0u, 19999u, 20000u, 21000u, 21100u, 22000u, 39999u, 40000u, 41000u, 42000u, 59999u, 60000u}) {
                mockMicros = uint64_t(uint32_t(start + elapsed)) * 1000;
                for (int i = 0; i < lightCount; i++) {
                    christmasLights[i].lit = false;
                    christmasLights[i].remaining = 10000;
                }
                patternChristmasLights();
                int mode = elapsed / 20000 % 3;
                int f = elapsed % 20000 * 60 / 1000;
                auto expectedStrength = [](int m, int age) -> double {
                    if (m == 0) return 0;
                    if (m == 2) return (1 - cos(2 * PI * age / 240)) / 2;
                    age %= 90;
                    double t = fmax(0.0, fmin(1.0, fmin((age + 1) / 4.0, (29 - age) / 6.0)));
                    return t * t * (3 - 2 * t);
                };
                double expected = expectedStrength(mode, f);
                if (elapsed >= 20000 && f < 60) {
                    double previous = expectedStrength((mode + 2) % 3, 1200 + f);
                    double t = f / 60.0;
                    expected = previous + (expected - previous) * t * t * (3 - 2 * t);
                }
                for (int i = 0; i < lightCount; i++) {
                    const auto& light = christmasLights[i];
                    assert(fabs(light.level - expected) < 0.00001);
                    auto pixel = leds[xyToIndex(light.x, light.y)];
                    assert(abs(int(pixel.r) - int(light.color.r / 12 + (light.color.r - light.color.r / 12) * expected)) <= 1);
                    assert(abs(int(pixel.g) - int(light.color.g / 12 + (light.color.g - light.color.g / 12) * expected)) <= 1);
                    assert(abs(int(pixel.b) - int(light.color.b / 12 + (light.color.b - light.color.b / 12) * expected)) <= 1);
                }
                auto tree = leds[xyToIndex(8, 2)], star = leds[xyToIndex(8, 0)];
                assert(tree.r == 0 && tree.g == 200 && tree.b == 25);
                assert(star.r == 255 && star.g == 230 && star.b == 0);
            }
        }
        std::cout << "true\n";
        return 0;
    }
    if (argc == 2 && std::string(argv[1]) == "power") {
        setup();
        std::cout << "[" << FastLED.brightness << "," << FastLED.powerCap
                  << "," << millis() << "]\n";
        return 0;
    }
    if (argc == 2 && std::string(argv[1]) == "cycle") {
        currentPattern = 0;
        resetPatternState();
        std::cout << "[";
        for (int i = 0; i < 5; i++) {
            mockMicros = uint64_t(lastPatternSwitch + 57999) * 1000;
            loop();
            if (currentPattern != i || transitioning) return 3;
            mockMicros = uint64_t(lastPatternSwitch + 58000) * 1000;
            loop();
            if (currentPattern != i || !transitioning) return 4;
            mockMicros = uint64_t(lastPatternSwitch + 59999) * 1000;
            loop();
            if (currentPattern != i) return 5;
            mockMicros = uint64_t(lastPatternSwitch + 60000) * 1000;
            loop();
            if (i) std::cout << ",";
            std::cout << "[" << int(currentPattern) << "," << frame;
            loop();
            std::cout << "," << frame << "]";
        }
        std::cout << "]\n";
        return 0;
    }
    if (argc != 4) return 2;
    currentPattern = std::stoi(argv[1]);
    int lastFrame = std::stoi(argv[2]);
    std::string fixture = argv[3];
    resetPatternState();
    if (fixture == "snow-threshold") {
        for (int x = 0; x < WIDTH; x++) {
            for (int y = 12; y < HEIGHT; y++) snow[x][y] = 220;
            if (x < 10) snow[x][11] = 220;
        }
        settledCount = 74;
        flakes[0] = {0, 10, 230};
        flakes[1] = {15, 0, 210};
        flakeCount = 2;
    }
    if (fixture == "fire") {
        for (int x = 0; x < WIDTH; x++) {
            fireFuel[x] = 0.15f + 0.85f * x / (WIDTH - 1);
            fireHeat[x][HEIGHT - 1] = fireFuel[x];
        }
    }
    if (fixture == "twinkles") {
        for (int x = 0; x < WIDTH; x++) {
            for (int y = 0; y < HEIGHT; y++) {
                auto& orb = christmasOrbs[xyToIndex(x, y)];
                int color = (x + y) % 3;
                orb.hue = color == 0 ? 0 : (color == 1 ? 85 : 30);
                orb.saturation = color == 2 ? 55 : 245;
            }
        }
    }
    for (int i = 0; i <= lastFrame; i++) {
        frame = i;
        patterns[currentPattern]();
    }
    std::cout << "{\"pixels\":[";
    for (int y = 0; y < HEIGHT; y++) {
        for (int x = 0; x < WIDTH; x++) {
            if (x || y) std::cout << ",";
            CRGB color = leds[xyToIndex(x, y)];
            std::cout << "[" << int(color.r) << "," << int(color.g) << "," << int(color.b) << "]";
        }
    }
    std::cout << "],\"settled\":" << settledCount << ",\"airborne\":" << flakeCount << "}\n";
}
"""


class ChristmasArduinoTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        compiler = shutil.which("g++")
        if compiler is None:
            raise unittest.SkipTest("Native Arduino parity tests require g++")
        temporary = tempfile.TemporaryDirectory(prefix="christmas-arduino-")
        cls.addClassCleanup(temporary.cleanup)
        directory = Path(temporary.name)
        directory.joinpath("FastLED.h").write_text(FASTLED_STUB, encoding="ascii")
        source = directory.joinpath("harness.cpp")
        source.write_text(HARNESS, encoding="ascii")
        cls.executable = directory.joinpath("patterns.exe")
        result = subprocess.run(
            [compiler, "-std=c++17", "-Wall", "-Wextra", "-Werror", "-O2",
             "-I", str(directory), "-I", str(ROOT.joinpath("ChristmasPatterns")),
             str(source), "-o", str(cls.executable)],
            capture_output=True, text=True, check=False,
        )
        if result.returncode:
            raise RuntimeError(f"Native sketch compilation failed:\n{result.stdout}{result.stderr}")

    def native(self, *arguments):
        result = subprocess.run(
            [str(self.executable), *(str(argument) for argument in arguments)],
            capture_output=True, text=True, check=True,
        )
        return json.loads(result.stdout)

    def reference(self, pattern_class, last_frame, fixture="default"):
        with patch("random.random", return_value=0.0), \
                patch("random.randint", side_effect=lambda lo, hi: lo), \
                patch("random.uniform", side_effect=lambda lo, hi: lo), \
                patch("random.randrange", return_value=0), \
                patch("random.choice", side_effect=lambda values: values[0]):
            pattern = pattern_class()
            if fixture == "twinkles":
                for x in range(WIDTH):
                    for y in range(HEIGHT):
                        orb = pattern.orbs[xy_to_index(x, y)]
                        orb.hue, orb.sat = ((0, 245), (85, 245), (30, 55))[(x + y) % 3]
            leds = [(0, 0, 0)] * (WIDTH * HEIGHT)
            for frame in range(last_frame + 1):
                pattern.update(leds, frame)
        return pattern, [list(leds[xy_to_index(x, y)]) for y in range(HEIGHT) for x in range(WIDTH)]

    def assert_matches_simulator(self, index, pattern_class, frames, fixture="default", tolerance=1):
        for frame in frames:
            with self.subTest(frame=frame):
                actual = self.native(index, frame, fixture)["pixels"]
                _, expected = self.reference(pattern_class, frame, fixture)
                self.assertEqual(len(actual), WIDTH * HEIGHT)
                difference = max(abs(a - b) for left, right in zip(actual, expected)
                                 for a, b in zip(left, right))
                self.assertLessEqual(difference, tolerance)

    def test_snow_rolls_into_adjacent_column_and_preserves_brightness(self):
        self.assertTrue(self.native("snow"))

    def test_snowfall_clears_at_75_without_dropping_airborne_flakes(self):
        result = self.native(0, 0, "snow-threshold")
        self.assertEqual(result["settled"], 59)
        self.assertEqual(result["airborne"], 2)  # Surviving flake plus a newly spawned flake.
        self.assertEqual(result["pixels"][14 + WIDTH], [210, 210, 210])

    def test_fireplace_shorter_flames_leave_space_for_embers(self):
        self.assertEqual(self.native("fire-height"), 13)

    def test_candy_cane_both_slants_and_scroll_directions_at_faster_speed(self):
        self.assertTrue(self.native("candy-directions"))

    def test_tree_twenty_second_modes_preserve_green_star_and_dim_bulbs(self):
        self.assertTrue(self.native("tree-modes"))

    def test_twinkle_palette_and_complete_fade_lifecycles_match_simulator(self):
        self.assert_matches_simulator(1, ChristmasTwinkles, (0, 30, 60, 75, 100, 159, 180, 410), "twinkles")

    def test_wall_profile_sets_brightness_power_cap_and_startup(self):
        self.assertEqual(self.native("power"), [255, 2500, 30500])

    def test_cycling_wraps_in_order_and_new_patterns_start_at_frame_zero(self):
        self.assertEqual(self.native("cycle"), [[1, 0, 1], [2, 0, 1], [3, 0, 1], [4, 0, 1], [0, 0, 1]])


if __name__ == "__main__":
    unittest.main()
