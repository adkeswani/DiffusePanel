#pragma once

#include <math.h>
#include <stdint.h>
#include <string.h>

namespace NewYear {

constexpr int WIDTH = 16;
constexpr int HEIGHT = 16;
constexpr int NUM_LEDS = WIDTH * HEIGHT;
constexpr uint32_t FPS = 60;
// Temporary preview durations; number motion finishes once, then holds for the scene fade.
constexpr uint32_t CELEBRATION_FRAMES = 10 * FPS;
constexpr uint32_t YEAR_FRAMES = 12 * FPS;
constexpr uint32_t YEAR_ANIMATION_FRAMES = 960;
constexpr uint32_t SEQUENCE_FRAMES = 2 * (CELEBRATION_FRAMES + YEAR_FRAMES);
constexpr float PI_F = 3.14159265358979323846f;
constexpr float TAU = 2.0f * PI_F;

struct Color {
  uint8_t r, g, b;
};

constexpr Color GOLD = {255, 135, 0};
constexpr Color SILVER = {220, 220, 220};
constexpr Color ORANGE = {255, 85, 8};
constexpr Color RED = {150, 12, 2};
constexpr Color BURST_COLORS[] = {
    GOLD, {65, 185, 255}, {255, 65, 145},
    {155, 95, 255}, {45, 255, 65}, {255, 30, 15}};

enum class Pattern : uint8_t { Fireworks, Numbers, Confetti };

struct Cue {
  Pattern pattern;
  uint8_t slot;
  uint32_t frame;
  uint32_t yearFrame;
  uint32_t duration;
};

inline Cue cueAt(uint32_t frame) {
  const uint32_t sequence = frame / SEQUENCE_FRAMES;
  uint32_t age = frame % SEQUENCE_FRAMES;
  if (age < CELEBRATION_FRAMES)
    return {Pattern::Fireworks, 0, age, 0, CELEBRATION_FRAMES};
  age -= CELEBRATION_FRAMES;
  if (age < YEAR_FRAMES)
    return {Pattern::Numbers, 1, age, sequence * 2 * YEAR_FRAMES + age, YEAR_FRAMES};
  age -= YEAR_FRAMES;
  if (age < CELEBRATION_FRAMES)
    return {Pattern::Confetti, 2, age, 0, CELEBRATION_FRAMES};
  age -= CELEBRATION_FRAMES;
  return {Pattern::Numbers, 3, age, (sequence * 2 + 1) * YEAR_FRAMES + age, YEAR_FRAMES};
}

// The physical panel has column-serpentine wiring, as in FallPatterns.
inline uint16_t panelIndex(uint8_t x, uint8_t y) {
  return x * HEIGHT + ((x & 1) ? HEIGHT - 1 - y : y);
}

inline float clamp01(float value) {
  return fmaxf(0.0f, fminf(1.0f, value));
}

inline Color scale(Color color, float amount) {
  amount = clamp01(amount);
  return {uint8_t(color.r * amount), uint8_t(color.g * amount), uint8_t(color.b * amount)};
}

inline Color blend(Color a, Color b, float amount) {
  amount = clamp01(amount);
  return {uint8_t(a.r + (b.r - a.r) * amount),
          uint8_t(a.g + (b.g - a.g) * amount),
          uint8_t(a.b + (b.b - a.b) * amount)};
}

inline Color emberColor(float progress) {
  return progress < 0.5f ? blend(GOLD, ORANGE, progress * 2.0f)
                         : blend(ORANGE, RED, (progress - 0.5f) * 2.0f);
}

// Match patterns.base.hsv_to_rgb, whose hue wheel differs from FastLED's rainbow.
inline Color rainbow(float hue) {
  float h = fmodf(hue, 256.0f) / 255.0f * 6.0f;
  const float chroma = 235.0f;
  const float x = chroma * (1.0f - fabsf(fmodf(h, 2.0f) - 1.0f));
  const uint8_t low = 20;
  const uint8_t mid = uint8_t(x + low);
  if (h < 1) return {255, mid, low};
  if (h < 2) return {mid, 255, low};
  if (h < 3) return {low, 255, mid};
  if (h < 4) return {low, mid, 255};
  if (h < 5) return {mid, low, 255};
  return {255, low, mid};
}

class Animation {
 public:
  // Logical row-major pixels; only the sketch applies the physical wiring map.
  Color pixels[NUM_LEDS] = {};

  void begin(uint32_t seed) {
    randomState = seed ? seed : 1;
    lastSceneStart = UINT32_MAX;
    for (int i = 0; i < NUM_LEDS; ++i) {
      departures[i] = {uniform(-2, 2), uniform(3, 6), uniform(0, 0.25f)};
    }
  }

  Cue render(uint32_t frame) {
    const Cue cue = cueAt(frame);
    const uint32_t sceneStart = frame - cue.frame;
    if (lastSceneStart != sceneStart) {
      if (cue.pattern == Pattern::Fireworks)
        for (auto &shell : shells) initShell(shell);
      if (cue.pattern == Pattern::Confetti)
        for (int i = 0; i < 6; ++i)
          pieces[i] = {uint16_t(integer(180, 300)), uint16_t(integer(0, 300)),
                       uniform(0, TAU)};
      if (cue.pattern == Pattern::Numbers) {
        numberLook = integer(1, 2);
        sevenLook = numberLook == 1 ? 2 : 1;
        numberCrumble = integer(0, 3);
      }
      lastSceneStart = sceneStart;
    }
    memset(pixels, 0, sizeof(pixels));
    switch (cue.pattern) {
      case Pattern::Fireworks: fireworks(cue.frame); break;
      case Pattern::Numbers: numbers(cue.yearFrame); break;
      case Pattern::Confetti: confetti(cue.frame); break;
    }
    return cue;
  }

 private:
  enum class BurstStyle : uint8_t { Single, Double, Willow };
  struct Departure { float dx, dy, delay; };
  struct Spark { float vx, vy, phase; uint16_t life; uint8_t delay; };
  struct Shell {
    float x, y, gravity, drag;
    Color color, secondary;
    bool willow;
    uint8_t count;
    Spark sparks[20];
  };
  struct Piece { uint16_t period, offset; float phase; };

  Departure departures[NUM_LEDS];
  Shell shells[6];
  Piece pieces[6];
  uint32_t randomState = 1;
  uint32_t lastSceneStart = UINT32_MAX;
  uint8_t numberLook = 1;
  uint8_t sevenLook = 2;
  uint8_t numberCrumble = 0;

  uint32_t nextRandom() {
    randomState ^= randomState << 13;
    randomState ^= randomState >> 17;
    randomState ^= randomState << 5;
    return randomState;
  }

  float uniform(float low, float high) {
    return low + (nextRandom() >> 8) * (1.0f / 16777216.0f) * (high - low);
  }

  uint32_t integer(uint32_t low, uint32_t high) {
    return low + nextRandom() % (high - low + 1);
  }

  void plot(float x, float y, Color color) {
    const int left = int(floorf(x)), top = int(floorf(y));
    for (int py = top; py <= top + 1; ++py) {
      for (int px = left; px <= left + 1; ++px) {
        if (px < 0 || px >= WIDTH || py < 0 || py >= HEIGHT) continue;
        const float weight = (1.0f - fabsf(x - px)) * (1.0f - fabsf(y - py));
        Color &pixel = pixels[py * WIDTH + px];
        pixel.r = uint8_t(fminf(255, pixel.r + int(color.r * weight)));
        pixel.g = uint8_t(fminf(255, pixel.g + int(color.g * weight)));
        pixel.b = uint8_t(fminf(255, pixel.b + int(color.b * weight)));
      }
    }
  }

  void initShell(Shell &shell) {
    shell.x = integer(4, 11);
    shell.y = uniform(1, HEIGHT - 5);
    const int color = integer(0, 5);
    shell.color = BURST_COLORS[color];
    const BurstStyle style = static_cast<BurstStyle>(integer(0, 2));
    shell.willow = style == BurstStyle::Willow;
    shell.secondary = BURST_COLORS[(color + integer(1, 5)) % 6];
    shell.drag = shell.willow ? 90.0f : 35.0f;
    shell.gravity = shell.willow
        ? 1.8f * (HEIGHT - 2.0f - shell.y) / (270.0f * 270.0f) : 0.00016f;
    shell.count = shell.willow ? 5 : (style == BurstStyle::Double ? 20 : 12);
    for (int i = 0; i < shell.count; ++i) {
      const bool secondary = i >= 12;
      const float angle = TAU * (secondary ? i - 12 : i) / (secondary ? 8 : 12)
                          + uniform(-0.12f, 0.12f);
      const float speed = uniform(0.10f, 0.17f) * (secondary ? 0.7f : 1.0f);
      float vx = cosf(angle) * speed, vy = sinf(angle) * speed;
      if (shell.willow) {
        const float spread = i / 4.0f;
        vx = (spread - 0.5f) * 0.16f;
        vy = 0.004f + 0.008f * fabsf(2 * spread - 1);
      }
      shell.sparks[i] = {vx, vy, uniform(0, TAU),
                         uint16_t(shell.willow ? integer(240, 270) : integer(100, 150)),
                         uint8_t(secondary ? 42 : 0)};
    }
  }

  void drawShell(const Shell &shell, uint32_t age) {
    if (age >= 318) return;
    if (age < 48) {
      const float y = HEIGHT - 1 - (HEIGHT - 1 - shell.y) * age / 48.0f;
      for (int tail = 0; tail < 5; ++tail) {
        const float strength = 1.0f - tail / 5.0f;
        plot(shell.x, y + tail * 0.65f, scale(SILVER, strength * strength));
      }
      return;
    }
    static constexpr float willowWeights[] = {1, 0.8f, 0.6f, 0.44f, 0.3f, 0.2f, 0.1f};
    for (int i = 0; i < shell.count; ++i) {
      const Spark &spark = shell.sparks[i];
      float burstAge = int32_t(age) - 48 - spark.delay;
      if (shell.willow) burstAge *= 1.6f;
      if (burstAge < 0) continue;
      const float progress = burstAge / spark.life;
      if (progress >= 1) continue;
      const Color base = spark.delay ? shell.secondary : shell.color;
      const Color color = blend(base, emberColor(progress), (progress - 0.3f) / 0.7f);
      const float twinkle = powf(0.5f + 0.5f * sinf(burstAge * 0.16f + spark.phase), 8);
      float brightness = powf(1 - progress, shell.willow ? 0.65f : 1.3f)
                         * (0.65f + 0.35f * twinkle);
      if (spark.delay) brightness *= fminf(1, burstAge / 6);
      if (!shell.willow) {
        const float travel = shell.drag * (1 - expf(-burstAge / shell.drag));
        plot(roundf(shell.x + spark.vx * travel),
             roundf(shell.y + spark.vy * travel + shell.gravity * burstAge * burstAge),
             scale(color, brightness * 0.65f));
        continue;
      }
      const float headTravel = shell.drag * (1 - expf(-burstAge / shell.drag));
      for (int tail = 0; tail < 7; ++tail) {
        const float tailAge = fmaxf(0, burstAge - tail * 10);
        const float travel = shell.drag * (1 - expf(-tailAge / shell.drag));
        const float lift = 2 * sinf(PI_F * fminf(tailAge / 64, 1));
        plot(roundf(shell.x + spark.vx * headTravel),
             shell.y + spark.vy * travel + shell.gravity * tailAge * tailAge - lift,
             scale(color, brightness * willowWeights[tail]));
      }
    }
  }

  void fireworks(uint32_t frame) {
    const uint32_t latest = frame / 150;
    const uint32_t first = frame < 318 ? 0 : (frame - 318) / 150 + 1;
    for (uint32_t launch = first; launch <= latest; ++launch)
      drawShell(shells[launch % 6], frame - launch * 150);
  }

  Color numberColor(int x, int y, uint32_t frame) {
    const uint32_t age = frame % YEAR_ANIMATION_FRAMES;
    const uint8_t look = age >= 480 ? sevenLook : numberLook;
    if (look == 1) return rainbow(x * 9 + y * 5 + frame * 1.25f);
    const float twinkle = powf(0.5f + 0.5f * sinf(frame * 0.14f + x * 2.39f + y * 1.17f), 12);
    return scale(GOLD, 0.25f + 0.75f * twinkle);
  }

  void digit(uint8_t shape, int originX, int originY, uint32_t frame,
             bool scatter, float progress) {
    static constexpr uint8_t digits[4][6] = {
        {31, 27, 27, 27, 27, 31},  // 0
        {31, 31, 3, 31, 24, 31},   // 2
        {31, 24, 31, 27, 27, 31},  // 6
        {31, 31, 3, 6, 6, 6}};    // 7
    for (int row = 0; row < 6; ++row) {
      for (int column = 0; column < 5; ++column) {
        if (!(digits[shape][row] & (1 << (4 - column)))) continue;
        const int x = originX + column, y = originY + row;
        float px = x, py = y, amount = 0;
        if (scatter) {
          const Departure &departure = departures[y * WIDTH + x];
          const uint8_t crumble = numberCrumble;
          float delay = departure.delay;
          if (crumble == 3)
            delay = (y - 1) / 13.0f * 0.65f + delay * 0.2f;
          amount = clamp01((progress - delay) / (1 - delay));
          px += departure.dx * amount;
          py += departure.dy * amount * amount;
          if (crumble == 1)
            px = x + fabsf(departure.dx) * amount + WIDTH * amount * amount;
          else if (crumble == 2) {
            px = x + ((x - 7.5f) * 1.5f + departure.dx * 0.25f) * amount;
            py = y + (y - 7.5f) * 1.5f * amount;
          } else if (crumble == 3)
            py = y + departure.dy * 2 * amount * amount;
        }
        plot(px, py, scale(blend(numberColor(x, y, frame), emberColor(amount), amount),
                           powf(1 - amount, 1.5f)));
      }
    }
  }

  void numbers(uint32_t frame) {
    frame = (frame / YEAR_FRAMES) * YEAR_ANIMATION_FRAMES
            + (frame % YEAR_FRAMES) * YEAR_ANIMATION_FRAMES / YEAR_FRAMES;
    const uint32_t age = frame % YEAR_ANIMATION_FRAMES;
    const bool scatter = age < 120 || (age >= 360 && age < 600);
    float progress = 0;
    if (age < 120) progress = (120 - age) / 120.0f;
    else if (age >= 360 && age < 480) progress = (age - 360) / 120.0f;
    else if (age >= 480 && age < 600) progress = (600 - age) / 120.0f;
    const uint8_t suffix = age >= 480 ? 3 : 2;
    digit(1, 2, 1, frame, scatter, progress);
    digit(0, 9, 1, frame, scatter, progress);
    digit(1, 2, 9, frame, scatter, progress);
    digit(suffix, 9, 9, frame, scatter, progress);
    const float glow = 0.86f + 0.14f * cosf(TAU * age / 240.0f);
    for (auto &pixel : pixels) pixel = scale(pixel, glow);
    for (int i = 0; i < WIDTH; ++i) {
      pixels[i] = pixels[(HEIGHT - 1) * WIDTH + i] = {0, 0, 0};
      pixels[i * WIDTH] = pixels[i * WIDTH + WIDTH - 1] = {0, 0, 0};
    }
  }

  void confetti(uint32_t frame) {
    for (int i = 0; i < 6; ++i) {
      const Piece &piece = pieces[i];
      const float progress = ((frame + piece.offset) % piece.period) / float(piece.period);
      const float x = 1 + i * 2.5f + sinf(frame * 0.04f + piece.phase) * 1.1f;
      const float y = -1 + (HEIGHT + 2.0f) * progress;
      const float spin = frame * 0.065f + piece.phase;
      const float fade = fminf(1, fminf(progress * 10, (1 - progress) * 10));
      const float twinkle = powf(0.5f + 0.5f * sinf(frame * 0.15f + piece.phase), 8);
      const float brightness = clamp01(0.45f + 0.2f * fabsf(cosf(spin)) + 0.6f * twinkle);
      const Color color = scale(BURST_COLORS[i], fade * brightness);
      plot(x, y, color);
      plot(x + cosf(spin) * 0.8f, y + sinf(spin) * 0.8f, scale(color, 0.7f));
    }
  }
};

}  // namespace NewYear
