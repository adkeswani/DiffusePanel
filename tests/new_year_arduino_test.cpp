#include "../NewYearPatterns/NewYearAnimation.h"

#include <assert.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

using namespace NewYear;

static uint32_t yearScene(uint32_t yearFrame) {
  const uint32_t cycle = yearFrame / YEAR_ANIMATION_FRAMES;
  const uint32_t age = yearFrame % YEAR_ANIMATION_FRAMES;
  return (cycle / 2) * SEQUENCE_FRAMES + CELEBRATION_FRAMES
         + (cycle % 2) * (YEAR_FRAMES + CELEBRATION_FRAMES)
         + (age * YEAR_FRAMES + YEAR_ANIMATION_FRAMES - 1) / YEAR_ANIMATION_FRAMES;
}

static bool lit(Color color) { return color.r || color.g || color.b; }

static void checkSequence() {
  const uint32_t boundaries[] = {0, 600, 1320, 1920, 2640, 3240};
  const Pattern expected[] = {Pattern::Fireworks, Pattern::Numbers, Pattern::Confetti,
                              Pattern::Numbers, Pattern::Fireworks, Pattern::Numbers};
  for (int i = 0; i < 6; ++i) {
    const Cue cue = cueAt(boundaries[i]);
    assert(cue.pattern == expected[i]);
    assert(cue.frame == 0);
    if (i) assert(cueAt(boundaries[i] - 1).frame + 1 == cueAt(boundaries[i] - 1).duration);
  }
  for (uint32_t cycle = 0; cycle < 12; ++cycle)
    assert(cueAt(yearScene(cycle * YEAR_ANIMATION_FRAMES + 480)).yearFrame
           == cycle * YEAR_FRAMES + 360);
}

static void checkMasksAndColors() {
  Animation animation;
  animation.begin(2027);
  const char *six[] = {
      "................", "..#####..#####..", "..#####..##.##..",
      ".....##..##.##..", "..#####..##.##..", "..##.....##.##..",
      "..#####..#####..", "................", "................",
      "..#####..#####..", "..#####..##.....", ".....##..#####..",
      "..#####..##.##..", "..##.....##.##..", "..#####..#####..",
      "................"};
  animation.render(yearScene(0));
  for (const Color color : animation.pixels) assert(!lit(color));
  animation.render(yearScene(60));
  bool assembling = false;
  for (const Color color : animation.pixels) assembling = assembling || lit(color);
  assert(assembling);
  animation.render(yearScene(120));  // Initial 2026 is fully assembled after 1.5s.
  Color initial[NUM_LEDS];
  memcpy(initial, animation.pixels, sizeof(initial));
  for (int y = 0; y < HEIGHT; ++y) {
    for (int x = 0; x < WIDTH; ++x) {
      const Color color = animation.pixels[y * WIDTH + x];
      assert(lit(color) == (six[y][x] == '#'));
    }
  }
  const uint8_t seven[] = {31, 31, 3, 6, 6, 6};
  animation.render(yearScene(600));  // Real time 7.5s: 2027 is fully formed.
  for (int y = 0; y < 6; ++y)
    for (int x = 0; x < 5; ++x)
      assert(lit(animation.pixels[(9 + y) * WIDTH + 9 + x]) == bool(seven[y] & (1 << (4 - x))));

  animation.render(yearScene(420));
  assert(memcmp(initial, animation.pixels, sizeof(initial)) != 0);
  animation.render(yearScene(480));
  for (const Color color : animation.pixels) assert(!lit(color));
  const uint32_t holdAges[] = {600, 720, 840, 958};
  for (uint32_t age : holdAges) {
    animation.render(yearScene(age));
    for (int y = 0; y < HEIGHT; ++y) {
      for (int x = 0; x < WIDTH; ++x) {
        const bool expected = y >= 9 && y < 15 && x >= 9 && x < 14
            ? bool(seven[y - 9] & (1 << (13 - x))) : six[y][x] == '#';
        assert(lit(animation.pixels[y * WIDTH + x]) == expected);
      }
    }
  }
  animation.render(yearScene(120));
  assert(memcmp(initial, animation.pixels, sizeof(initial)) == 0);
}

static void checkWiring() {
  bool seen[NUM_LEDS] = {};
  for (uint8_t y = 0; y < HEIGHT; ++y) {
    for (uint8_t x = 0; x < WIDTH; ++x) {
      const uint16_t index = panelIndex(x, y);
      assert(index < NUM_LEDS && !seen[index]);
      seen[index] = true;
    }
  }
  assert(panelIndex(0, 15) == 15);
  assert(panelIndex(1, 0) == 31);
  assert(panelIndex(15, 15) == 240);
}

static void checkLaunchAndConfetti() {
  Animation animation;
  animation.begin(2027);
  animation.render(24);
  int launchColumn = -1;
  for (int y = 0; y < HEIGHT; ++y) {
    for (int x = 0; x < WIDTH; ++x) {
      const Color color = animation.pixels[y * WIDTH + x];
      if (!lit(color)) continue;
      assert(color.r == color.g && color.g == color.b);
      if (launchColumn < 0) launchColumn = x;
      assert(x == launchColumn);
    }
  }
  assert(launchColumn >= 4 && launchColumn <= 11);
  animation.begin(1);
  int maximumBurstPixels = 0;
  // Seed 1 starts with a double burst, before the next launch at frame 150.
  for (uint32_t frame = 50; frame < 150; ++frame) {
    animation.render(frame);
    int count = 0;
    for (const Color color : animation.pixels) count += lit(color);
    assert(count <= (frame < 90 ? 12 : 20));
    if (count > maximumBurstPixels) maximumBurstPixels = count;
  }
  assert(maximumBurstPixels > 12);  // The delayed second burst still adds distinct sparks.
  for (uint32_t frame = 1320; frame < 1920; ++frame) {
    animation.render(frame);
    int count = 0;
    for (const Color color : animation.pixels) count += lit(color);
    assert(count <= 48);
  }
}

static void checkSingleBurst() {
  Animation animation;
  animation.begin(3);  // First shell is a single burst.
  int maximumPixels = 0;
  for (uint32_t frame = 50; frame < 150; ++frame) {
    animation.render(frame);
    int count = 0;
    for (const Color color : animation.pixels) {
      count += lit(color);
      if (frame >= 95) {
        assert(color.r <= 165 && color.g <= 165 && color.b <= 165);
      }
    }
    assert(count <= 12);  // No second burst, halos, or trails.
    if (count > maximumPixels) maximumPixels = count;
  }
  assert(maximumPixels == 12);
}

static uint8_t lookFromHold(const Color *pixels) {
  int minimum = 255, maximum = 0;
  for (int i = 0; i < NUM_LEDS; ++i) {
    const Color color = pixels[i];
    if (!lit(color)) continue;
    if (color.b > color.r) return 1;
    if (color.r < minimum) minimum = color.r;
    if (color.r > maximum) maximum = color.r;
  }
  return maximum - minimum <= 1 ? 0 : 2;
}

static void checkRandomNumberScenes() {
  Animation first, replay;
  first.begin(2027);
  replay.begin(2027);
  bool looks[3] = {};
  Color previous[NUM_LEDS] = {};
  bool varied = false;
  bool checkedRainbowReassembly = false;
  for (uint32_t scene = 0; scene < 48; ++scene) {
    const uint32_t start = yearScene(scene * YEAR_ANIMATION_FRAMES);
    first.render(start);
    replay.render(start);
    for (const Color color : first.pixels) assert(!lit(color));
    first.render(start + 90);  // Initial assembly has completed.
    replay.render(start + 90);
    assert(memcmp(first.pixels, replay.pixels, sizeof(previous)) == 0);
    if (scene && memcmp(previous, first.pixels, sizeof(previous)) != 0) varied = true;
    memcpy(previous, first.pixels, sizeof(previous));
    const uint8_t initialLook = lookFromHold(first.pixels);
    assert(initialLook == 1 || initialLook == 2);
    looks[initialLook] = true;
    if (initialLook != 1) {
      for (const Color color : first.pixels) {
        assert(color.b == 0);
        assert(color.g <= color.r * 0.54f + 1);
      }
    }

    first.render(start + 360);  // Virtual age 480: all of 2026 has crumbled.
    for (const Color color : first.pixels) assert(!lit(color));
    first.render(start + 450);  // Virtual age 600: hold 2027 in its new look.
    const uint8_t sevenLook = lookFromHold(first.pixels);
    assert(sevenLook != initialLook);
    if (initialLook != 1 && sevenLook == 1) {
      first.render(start + 420);  // Virtual age 560: still reassembling.
      bool blueSpark = false;
      for (const Color color : first.pixels)
        blueSpark = blueSpark || color.b > 16;
      assert(blueSpark);  // Rainbow is applied during assembly, not after it.
      checkedRainbowReassembly = true;
    }

    first.render(start + 315);  // Whole-year crumble: virtual age 420.
    replay.render(start + 315);
    assert(memcmp(first.pixels, replay.pixels, sizeof(previous)) == 0);
    bool moved = false;
    for (int i = 0; i < 8 * WIDTH; ++i)
      moved = moved || lit(previous[i]) != lit(first.pixels[i]);
    assert(moved);

    first.render(start + 630);  // Virtual age 840: 2027 is still holding.
    assert(lookFromHold(first.pixels) == sevenLook);
    for (int y = 0; y < 6; ++y) {
      static constexpr uint8_t seven[] = {31, 31, 3, 6, 6, 6};
      for (int x = 0; x < 5; ++x)
        assert(lit(first.pixels[(9 + y) * WIDTH + 9 + x]) == bool(seven[y] & (1 << (4 - x))));
    }
  }
  assert(varied);
  assert(checkedRainbowReassembly);
  assert(!looks[0] && looks[1] && looks[2]);
}

static void checkRepeatedSequence() {
  struct GuardedAnimation {
    uint32_t before = 0x12345678;
    Animation animation;
    uint32_t after = 0x87654321;
  } guarded;
  guarded.animation.begin(2027);
  for (uint32_t frame = 0; frame < SEQUENCE_FRAMES * 6; ++frame) {
    const Cue cue = guarded.animation.render(frame);
    if (cue.pattern == Pattern::Numbers) {
      for (int i = 0; i < WIDTH; ++i) {
        assert(!lit(guarded.animation.pixels[i]));
        assert(!lit(guarded.animation.pixels[(HEIGHT - 1) * WIDTH + i]));
        assert(!lit(guarded.animation.pixels[i * WIDTH]));
        assert(!lit(guarded.animation.pixels[i * WIDTH + WIDTH - 1]));
      }
    }
    assert(guarded.before == 0x12345678 && guarded.after == 0x87654321);
  }
}

int main(int argc, char **argv) {
  if (argc >= 3 && (strcmp(argv[1], "--year") == 0 || strcmp(argv[1], "--scene") == 0)) {
    Animation animation;
    animation.begin(2027);
    for (int i = 2; i < argc; ++i) {
      const uint32_t frame = uint32_t(strtoul(argv[i], nullptr, 10));
      animation.render(strcmp(argv[1], "--year") == 0 ? yearScene(frame) : frame);
      for (const Color color : animation.pixels)
        printf("%u %u %u\n", color.r, color.g, color.b);
    }
    return 0;
  }
  checkSequence();
  checkMasksAndColors();
  checkWiring();
  checkLaunchAndConfetti();
  checkSingleBurst();
  checkRandomNumberScenes();
  checkRepeatedSequence();
  puts("New Year renderer checks passed.");
}
