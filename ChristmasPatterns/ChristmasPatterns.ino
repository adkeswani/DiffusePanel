/*
 * DiffusePanel - Christmas Patterns with Auto-Cycling
 * Snowfall, Red/Green/White Twinkles, Fireplace, Candy Cane, Tree Lights.
 * Ported from patterns/snowfall.py and patterns/christmas.py.
 */

#include <FastLED.h>
#include <math.h>

// Uncomment for the 2.5A wall supply; otherwise use the USB-safe profile.
#define POWER_WALL

#ifdef POWER_WALL
  #define BRIGHTNESS       255
  #define MAX_MILLIAMPS    2500
#else
  #define BRIGHTNESS       150
  #define MAX_MILLIAMPS    400
#endif

#define DATA_PIN    D0
#define LED_TYPE    WS2812B
#define COLOR_ORDER GRB
#define WIDTH       16
#define HEIGHT      16
#define NUM_LEDS    (WIDTH * HEIGHT)
#define PATTERN_DURATION_MS  60000
#define TRANSITION_MS        2000
#define NUM_PATTERNS         5
#define FRAME_INTERVAL_US   16667

CRGB leds[NUM_LEDS];
uint32_t frame = 0;
uint8_t currentPattern = 0;
uint32_t lastPatternSwitch = 0;
bool transitioning = false;
uint32_t transitionStart = 0;
bool fadingIn = true;

struct ChristmasOrb;
void christmasOrbReset(ChristmasOrb &orb);
CRGB christmasOrbUpdate(ChristmasOrb &orb);

// Preserve the physical panel's 90-degree rotation relative to the simulator.
uint16_t xyToIndex(uint8_t x, uint8_t y) {
  return x * HEIGHT + ((x % 2 == 0) ? y : HEIGHT - 1 - y);
}

static inline float smoothstep(float t) {
  t = constrain(t, 0.0f, 1.0f);
  return t * t * (3.0f - 2.0f * t);
}

static inline float randFloat(float lo, float hi) {
  return lo + (random16(10001) / 10000.0f) * (hi - lo);
}

static inline int32_t randRange(int32_t lo, int32_t hi) {
  return lo + random16((uint16_t)(hi - lo + 1));
}

static inline bool chance(uint16_t perTenThousand) {
  return random16(10000) < perTenThousand;
}

// The simulator uses conventional HSV, not FastLED's rainbow HSV conversion.
CRGB simulatorHSV(float hue, uint8_t saturation, uint8_t value) {
  float h = fmodf(hue, 256.0f);
  if (h < 0) h += 256.0f;
  h = h / 255.0f * 6.0f;
  float c = value * (saturation / 255.0f);
  float x = c * (1.0f - fabsf(fmodf(h, 2.0f) - 1.0f));
  float m = value - c;
  float r = 0, g = 0, b = 0;
  if (h < 1) { r = c; g = x; }
  else if (h < 2) { r = x; g = c; }
  else if (h < 3) { g = c; b = x; }
  else if (h < 4) { g = x; b = c; }
  else if (h < 5) { r = x; b = c; }
  else { r = c; b = x; }
  return CRGB((uint8_t)(r + m), (uint8_t)(g + m), (uint8_t)(b + m));
}

CRGB interpolateColor(const CRGB &a, const CRGB &b, float amount) {
  return CRGB(
    (uint8_t)(a.r + ((int)b.r - a.r) * amount),
    (uint8_t)(a.g + ((int)b.g - a.g) * amount),
    (uint8_t)(a.b + ((int)b.b - a.b) * amount)
  );
}

// === Snowfall ===
#define MAX_SETTLED_FLAKES 75

struct Snowflake {
  uint8_t x, y, brightness;
};

static uint8_t snow[WIDTH][HEIGHT];
static Snowflake flakes[NUM_LEDS];
static uint16_t flakeCount = 0;
static uint16_t settledCount = 0;

void snowfallInit() {
  memset(snow, 0, sizeof(snow));
  flakeCount = 0;
  settledCount = 0;
}

void snowDropBottomRow() {
  for (uint8_t x = 0; x < WIDTH; x++) {
    if (snow[x][HEIGHT - 1]) settledCount--;
    for (int y = HEIGHT - 1; y > 0; y--) snow[x][y] = snow[x][y - 1];
    snow[x][0] = 0;
  }
}

void snowfallStep() {
  bool occupied[WIDTH][HEIGHT] = {};
  for (uint16_t i = 0; i < flakeCount; i++) {
    occupied[flakes[i].x][flakes[i].y] = true;
  }
  uint16_t kept = 0;
  for (uint16_t i = 0; i < flakeCount; i++) {
    Snowflake flake = flakes[i];
    occupied[flake.x][flake.y] = false;
    if (flake.y == HEIGHT - 1 || snow[flake.x][flake.y + 1]) {
      bool rolled = false;
      if (flake.y < HEIGHT - 1) {
        int firstDirection = chance(5000) ? -1 : 1;
        for (int attempt = 0; attempt < 2; attempt++) {
          int nextX = flake.x + ((attempt == 0) ? firstDirection : -firstDirection);
          if (nextX < 0 || nextX >= WIDTH) continue;
          if (snow[nextX][flake.y] || snow[nextX][flake.y + 1] ||
              occupied[nextX][flake.y] || occupied[nextX][flake.y + 1]) continue;
          flake.x = nextX;
          flake.y++;
          occupied[flake.x][flake.y] = true;
          flakes[kept++] = flake;
          rolled = true;
          break;
        }
      }
      if (rolled) continue;
      snow[flake.x][flake.y] = flake.brightness;
      settledCount++;
      // Clear immediately so later flakes never settle above an outdated pile.
      if (settledCount >= MAX_SETTLED_FLAKES) snowDropBottomRow();
      continue;
    }
    uint8_t choice = randRange(0, 9);
    int drift = (choice == 0) ? -1 : ((choice == 9) ? 1 : 0);
    uint8_t nextX = constrain((int)flake.x + drift, 0, WIDTH - 1);
    if (snow[nextX][flake.y + 1] || occupied[nextX][flake.y + 1]) nextX = flake.x;
    if (!occupied[nextX][flake.y + 1]) {
      flake.x = nextX;
      flake.y++;
    }
    occupied[flake.x][flake.y] = true;
    flakes[kept++] = flake;
  }
  flakeCount = kept;
  if (chance(3500)) {
    uint8_t x = randRange(0, WIDTH - 1);
    if (!snow[x][0] && !occupied[x][0] && flakeCount < NUM_LEDS) {
      flakes[flakeCount++] = {x, 0, (uint8_t)randRange(25, 255)};
    }
  }
}

void patternSnowfall() {
  if (frame % 6 == 0) snowfallStep();
  for (uint8_t x = 0; x < WIDTH; x++) {
    for (uint8_t y = 0; y < HEIGHT; y++) {
      uint8_t brightness = snow[x][y];
      leds[xyToIndex(x, y)] = CRGB(brightness, brightness, brightness);
    }
  }
  for (uint16_t i = 0; i < flakeCount; i++) {
    Snowflake &flake = flakes[i];
    leds[xyToIndex(flake.x, flake.y)] = CRGB(flake.brightness, flake.brightness, flake.brightness);
  }
}

// === Fireplace ===
struct FireSpark {
  float x, y, speed, phase;
  uint16_t age, lifetime;
  bool active;
};

static float fireHeat[WIDTH][HEIGHT];
static float fireFuel[WIDTH];
static float fireShown[NUM_LEDS][3];
static FireSpark fireSparks[3];

void fireplaceInit() {
  memset(fireHeat, 0, sizeof(fireHeat));
  memset(fireShown, 0, sizeof(fireShown));
  memset(fireSparks, 0, sizeof(fireSparks));
  for (uint8_t x = 0; x < WIDTH; x++) {
    fireFuel[x] = randFloat(0.15f, 1.0f);
    fireHeat[x][HEIGHT - 1] = fireFuel[x];
  }
}

void fireplaceStep() {
  for (uint8_t y = 0; y < HEIGHT - 1; y++) {
    float cooling = 0.06f + 0.045f * (HEIGHT - 1 - y) / (HEIGHT - 1);
    for (uint8_t x = 0; x < WIDTH; x++) {
      uint8_t left = (x == 0) ? 0 : x - 1;
      uint8_t right = (x == WIDTH - 1) ? x : x + 1;
      float below = 0.9f * fireHeat[x][y + 1]
                  + 0.05f * fireHeat[left][y + 1]
                  + 0.05f * fireHeat[right][y + 1];
      fireHeat[x][y] = fmaxf(0.0f, below - cooling);
    }
  }
  for (uint8_t x = 0; x < WIDTH; x++) {
    if (chance(350)) fireFuel[x] = randFloat(0.1f, 1.0f);
    fireHeat[x][HEIGHT - 1] += (fireFuel[x] - fireHeat[x][HEIGHT - 1]) * 0.12f;
  }
}

void patternFireplace() {
  if (frame % 3 == 0) fireplaceStep();
  for (uint8_t x = 0; x < WIDTH; x++) {
    for (uint8_t y = 0; y < HEIGHT; y++) {
      float heat = fireHeat[x][y];
      CRGB color = simulatorHSV(24.0f * heat * heat, 255, (uint8_t)fminf(255, 288 * heat));
      uint16_t index = xyToIndex(x, y);
      float *shown = fireShown[index];
      shown[0] += (color.r - shown[0]) * 0.25f;
      shown[1] += (color.g - shown[1]) * 0.25f;
      shown[2] += (color.b - shown[2]) * 0.25f;
      leds[index] = CRGB((uint8_t)shown[0], (uint8_t)shown[1], (uint8_t)shown[2]);
    }
  }
  int freeSlot = -1;
  for (uint8_t i = 0; i < 3; i++) {
    FireSpark &spark = fireSparks[i];
    if (spark.active) {
      spark.age++;
      spark.y -= spark.speed;
      spark.x += 0.015f * sinf(spark.age * 0.07f + spark.phase);
      if (spark.age >= spark.lifetime || spark.y < 0) spark.active = false;
    }
    if (!spark.active && freeSlot < 0) freeSlot = i;
  }
  if (freeSlot >= 0 && chance(80)) {
    fireSparks[freeSlot] = {
      randFloat(1, WIDTH - 2), HEIGHT - 3,
      randFloat(0.04f, 0.08f), randFloat(0, 2 * PI),
      0, (uint16_t)randRange(100, 180), true
    };
  }
  for (uint8_t i = 0; i < 3; i++) {
    FireSpark &spark = fireSparks[i];
    if (!spark.active) continue;
    float fade = 0.6f * sinf(PI * spark.age / spark.lifetime);
    for (uint8_t x = 0; x < WIDTH; x++) {
      for (uint8_t y = 0; y < HEIGHT; y++) {
        float dx = x - spark.x, dy = y - spark.y;
        float distance = dx * dx + dy * dy;
        if (distance > 4) continue;
        float amount = fade * expf(-distance / 0.65f);
        leds[xyToIndex(x, y)] += CRGB(
          (uint8_t)(255 * amount), (uint8_t)(155 * amount), (uint8_t)(35 * amount)
        );
      }
    }
  }
}

// === Candy Cane ===
static int8_t candySlant = 1;
static int8_t candyScroll = 1;

void candyCaneInit() {
  candySlant = chance(5000) ? -1 : 1;
  candyScroll = chance(5000) ? -1 : 1;
}

void patternCandyCane() {
  static const CRGB palette[] = {
    CRGB(220, 220, 210), CRGB(210, 4, 6),
    CRGB(220, 220, 210), CRGB(4, 190, 12)
  };
  for (uint8_t x = 0; x < WIDTH; x++) {
    for (uint8_t y = 0; y < HEIGHT; y++) {
      float position = fmodf(x + candySlant * y - candyScroll * (frame * 0.02875f), 16.0f);
      if (position < 0) position += 16;
      uint8_t stripe = (uint8_t)(position / 4);
      float amount = smoothstep(fmaxf(0.0f, (fmodf(position, 4) - 2) / 2));
      leds[xyToIndex(x, y)] = interpolateColor(palette[stripe], palette[(stripe + 1) % 4], amount);
    }
  }
}

// === Christmas Tree Lights ===
#define LIGHT_CAPACITY (WIDTH * 3)
#define TREE_LIGHT_MODE_MS 20000

struct ChristmasLight {
  uint8_t x, y;
  CRGB color;
  bool lit, echoPending;
  uint8_t duration;
  int16_t remaining;
  float level;
};

static ChristmasLight christmasLights[LIGHT_CAPACITY];
static uint8_t lightCount = 0;
static uint32_t christmasLightsStart = 0;

bool treePixel(int x, int y) {
  return abs(x - WIDTH / 2) * (HEIGHT - 1) <= 5 * y;
}

float flashEnvelope(int age, int duration) {
  float strength = fminf(1.0f, fminf((age + 1) / 4.0f, (duration - 1 - age) / 6.0f));
  return smoothstep(strength);
}

float christmasLightStrength(uint8_t mode, uint16_t modeFrame, float individual) {
  if (mode == 0) return individual;
  if (mode == 1) return flashEnvelope(modeFrame % 90, 30);
  return 0.5f - 0.5f * cosf(2.0f * PI * modeFrame / 240.0f);
}

void christmasLightsInit() {
  christmasLightsStart = millis();
  const uint8_t bases[] = {4, 8, 12};
  lightCount = 0;
  for (uint8_t row = 0; row < 3; row++) {
    uint8_t columns = 0;
    for (uint8_t x = 0; x < WIDTH; x++) {
      if (treePixel(x, bases[row])) columns++;
    }
    uint8_t column = 0;
    for (uint8_t x = 0; x < WIDTH; x++) {
      if (!treePixel(x, bases[row])) continue;
      uint8_t y = bases[row] + (uint8_t)roundf(sinf(PI * column / (columns - 1)));
      christmasLights[lightCount++] = {
        x, y, (column % 2 == 0) ? CRGB(255, 8, 3) : CRGB(255, 255, 255),
        false, false, 0, (int16_t)randRange(0, 1080), 0.0f
      };
      column++;
    }
  }
}

void patternChristmasLights() {
  uint32_t elapsed = millis() - christmasLightsStart;
  uint8_t mode = (elapsed / TREE_LIGHT_MODE_MS) % 3;
  uint16_t modeFrame = (elapsed % TREE_LIGHT_MODE_MS) * 60 / 1000;
  fill_solid(leds, NUM_LEDS, CRGB(0, 200, 25));
  for (uint8_t i = 0; i < lightCount; i++) {
    ChristmasLight &light = christmasLights[i];
    if (light.remaining <= 0) {
      light.lit = !light.lit;
      if (light.lit) {
        light.duration = randRange(12, 24);
        light.remaining = light.duration;
        if (light.echoPending) light.echoPending = false;
        else light.echoPending = chance(800);
      } else {
        light.remaining = light.echoPending ? randRange(6, 12) : randRange(360, 1080);
      }
    }
    float individual = light.lit ? flashEnvelope(light.duration - light.remaining, light.duration) : 0;
    light.level = christmasLightStrength(mode, modeFrame, individual);
    if (elapsed >= TREE_LIGHT_MODE_MS && modeFrame < 60) {
      float previous = christmasLightStrength(
        (mode + 2) % 3, TREE_LIGHT_MODE_MS * 60 / 1000 + modeFrame, individual
      );
      light.level = previous + (light.level - previous) * smoothstep(modeFrame / 60.0f);
    }
    light.remaining--;
  }
  // Radius-two halo weights include the tree preview's reduced 0.22 glow gain.
  static const float glow[] = {0, 0.11775751f, 0.06303106f, 0, 0.01805870f};
  for (uint8_t i = 0; i < lightCount; i++) {
    ChristmasLight &light = christmasLights[i];
    if (light.level <= 0) continue;
    for (int x = max(0, (int)light.x - 2); x <= min(WIDTH - 1, (int)light.x + 2); x++) {
      for (int y = max(0, (int)light.y - 2); y <= min(HEIGHT - 1, (int)light.y + 2); y++) {
        int dx = x - light.x, dy = y - light.y;
        int distance = dx * dx + dy * dy;
        if (distance == 0 || distance > 4) continue;
        float amount = light.level * glow[distance];
        leds[xyToIndex(x, y)] += CRGB(
          (uint8_t)(light.color.r * amount),
          (uint8_t)(light.color.g * amount),
          (uint8_t)(light.color.b * amount)
        );
      }
    }
  }
  // Protect bulb colors from neighboring halos.
  for (uint8_t i = 0; i < lightCount; i++) {
    ChristmasLight &light = christmasLights[i];
    CRGB dim(light.color.r / 12, light.color.g / 12, light.color.b / 12);
    leds[xyToIndex(light.x, light.y)] = interpolateColor(dim, light.color, light.level);
  }
  for (uint8_t x = 0; x < WIDTH; x++) {
    for (uint8_t y = 0; y < HEIGHT; y++) {
      if (!treePixel(x, y)) leds[xyToIndex(x, y)] = CRGB::Black;
    }
  }
  leds[xyToIndex(WIDTH / 2, 0)] = CRGB(255, 230, 0);
}

// === Red/Green Twinkles ===
enum { ORB_SLEEPING, ORB_FADING_IN, ORB_HOLDING, ORB_FADING_OUT };

struct ChristmasOrb {
  uint8_t hue, saturation, maxBrightness, state;
  uint16_t sleepFrames, fadeIn, hold, fadeOut, frameInState;
};

static ChristmasOrb christmasOrbs[NUM_LEDS];

void christmasOrbReset(ChristmasOrb &orb) {
  uint8_t choice = randRange(0, 10);
  orb.hue = (choice < 5) ? 0 : ((choice < 10) ? 85 : 30);
  orb.saturation = (choice < 10) ? 245 : 55;
  orb.maxBrightness = randRange(140, 255);
  orb.sleepFrames = randRange(240, 900);
  orb.fadeIn = randRange(60, 150);
  orb.hold = randRange(20, 70);
  orb.fadeOut = randRange(80, 180);
  orb.state = ORB_SLEEPING;
  orb.frameInState = 0;
}

void christmasTwinklesInit() {
  for (uint16_t i = 0; i < NUM_LEDS; i++) {
    christmasOrbReset(christmasOrbs[i]);
    christmasOrbs[i].sleepFrames = randRange(0, 480);
  }
}

CRGB christmasOrbUpdate(ChristmasOrb &orb) {
  orb.frameInState++;
  if (orb.state == ORB_SLEEPING) {
    if (orb.frameInState >= orb.sleepFrames) {
      orb.state = ORB_FADING_IN;
      orb.frameInState = 0;
    }
    return CRGB::Black;
  }
  if (orb.state == ORB_FADING_IN) {
    uint8_t brightness = (uint8_t)(orb.maxBrightness * smoothstep((float)orb.frameInState / orb.fadeIn));
    if (orb.frameInState >= orb.fadeIn) {
      orb.state = ORB_HOLDING;
      orb.frameInState = 0;
    }
    return simulatorHSV(orb.hue, orb.saturation, brightness);
  }
  if (orb.state == ORB_HOLDING) {
    if (orb.frameInState >= orb.hold) {
      orb.state = ORB_FADING_OUT;
      orb.frameInState = 0;
    }
    return simulatorHSV(orb.hue, orb.saturation, orb.maxBrightness);
  }
  float t = 1.0f - (float)orb.frameInState / orb.fadeOut;
  uint8_t brightness = (uint8_t)(orb.maxBrightness * smoothstep(t));
  CRGB color = simulatorHSV(orb.hue, orb.saturation, brightness);
  if (orb.frameInState >= orb.fadeOut) christmasOrbReset(orb);
  return color;
}

void patternChristmasTwinkles() {
  for (uint16_t i = 0; i < NUM_LEDS; i++) leds[i] = christmasOrbUpdate(christmasOrbs[i]);
}

// === Cycling and Hardware ===
typedef void (*PatternFunc)();
PatternFunc patterns[] = {
  patternSnowfall,
  patternChristmasTwinkles,
  patternFireplace,
  patternCandyCane,
  patternChristmasLights,
};

void resetPatternState() {
  switch (currentPattern) {
    case 0: snowfallInit(); break;
    case 1: christmasTwinklesInit(); break;
    case 2: fireplaceInit(); break;
    case 3: candyCaneInit(); break;
    case 4: christmasLightsInit(); break;
  }
}

void setup() {
#ifdef POWER_WALL
  delay(30000);
#else
  delay(3000);
#endif
  Serial.begin(115200);
  delay(500);
  uint32_t seed = esp_random() ^ micros();
  randomSeed(seed);
  random16_set_seed(seed & 0xFFFF);
  FastLED.addLeds<LED_TYPE, DATA_PIN, COLOR_ORDER>(leds, NUM_LEDS)
         .setCorrection(TypicalLEDStrip);
  FastLED.setBrightness(BRIGHTNESS);
  FastLED.setMaxPowerInVoltsAndMilliamps(5, MAX_MILLIAMPS);
  FastLED.clear(true);
  currentPattern = 0;
  frame = 0;
  resetPatternState();
  lastPatternSwitch = millis();
  transitionStart = lastPatternSwitch;
  fadingIn = true;
  transitioning = false;
  Serial.println("DiffusePanel Christmas Ready - 5 patterns");
}

void loop() {
  uint32_t frameStart = micros();
  uint32_t now = millis();
  uint32_t elapsed = now - lastPatternSwitch;
  bool switched = false;
  if (!transitioning && elapsed >= PATTERN_DURATION_MS - TRANSITION_MS) {
    transitioning = true;
    fadingIn = false;
    transitionStart = now;
  }
  patterns[currentPattern]();
  uint8_t fadeBrightness = 255;
  if (fadingIn) {
    uint32_t fadeElapsed = now - transitionStart;
    if (fadeElapsed < TRANSITION_MS) {
      fadeBrightness = (uint8_t)(smoothstep((float)fadeElapsed / TRANSITION_MS) * 255);
    } else {
      fadingIn = false;
    }
  } else if (transitioning) {
    uint32_t fadeElapsed = now - transitionStart;
    if (fadeElapsed < TRANSITION_MS) {
      fadeBrightness = (uint8_t)(smoothstep(1.0f - (float)fadeElapsed / TRANSITION_MS) * 255);
    } else {
      transitioning = false;
      fadingIn = true;
      transitionStart = now;
      lastPatternSwitch = now;
      currentPattern = (currentPattern + 1) % NUM_PATTERNS;
      frame = 0;
      FastLED.clear();
      resetPatternState();
      switched = true;
      Serial.print("Pattern: ");
      Serial.println(currentPattern);
      fadeBrightness = 0;
    }
  }
  if (fadeBrightness < 255) nscale8(leds, NUM_LEDS, fadeBrightness);
  FastLED.show();
  if (!switched) frame++;
  // Include rendering and LED transmission in the simulator's 60 FPS budget.
  uint32_t renderTime = micros() - frameStart;
  if (renderTime < FRAME_INTERVAL_US) {
    uint32_t remaining = FRAME_INTERVAL_US - renderTime;
    delay(remaining / 1000);
    delayMicroseconds(remaining % 1000);
  } else {
    delay(1);
  }
}
