/*
 * XIAO ESP32-C6 / 16x16 WS2812B panel on D0.
 * Fireworks -> 2026/2027 -> confetti -> 2026/2027.
 * See README.md for private credentials, wired setup, and authenticated OTA.
 */
#include <FastLED.h>
#include <WiFi.h>
#include <ArduinoOTA.h>
#include <esp_random.h>
#include <arduino_secrets.h>
#include "NewYearAnimation.h"

#ifndef ARDUINO_ARCH_ESP32
#error "This sketch targets the XIAO ESP32-C6 and requires the ESP32 Arduino core."
#endif

#if !defined(ARDUINO_WIFI_SSID) || !defined(ARDUINO_WIFI_PASSWORD) || \
    !defined(ARDUINO_OTA_HOSTNAME) || !defined(ARDUINO_OTA_PASSWORD)
#error "Fill in all four settings in the private arduino_secrets.h. See README.md."
#endif

static_assert(sizeof(ARDUINO_WIFI_SSID) > 1, "Set ARDUINO_WIFI_SSID in the private header.");
static_assert(sizeof(ARDUINO_WIFI_PASSWORD) > 1, "Set ARDUINO_WIFI_PASSWORD in the private header.");
static_assert(sizeof(ARDUINO_OTA_HOSTNAME) > 1, "Set a device-specific ARDUINO_OTA_HOSTNAME.");
static_assert(sizeof(ARDUINO_OTA_PASSWORD) >= 9, "Choose an OTA password of at least 8 characters.");

// Keep USB-safe by default; enable only with the panel's 5V/2.5A wall supply.
// #define POWER_WALL
#ifdef POWER_WALL
constexpr uint8_t BRIGHTNESS = 255;
constexpr uint16_t MAX_MILLIAMPS = 2500;
#else
constexpr uint8_t BRIGHTNESS = 150;
constexpr uint16_t MAX_MILLIAMPS = 400;
#endif

constexpr uint32_t WIFI_TIMEOUT_MS = 20000;
constexpr uint32_t WIFI_RETRY_MS = 10000;
CRGB leds[NewYear::NUM_LEDS];
NewYear::Animation animation;
bool wifiConnecting = false;
bool otaReady = false;
bool otaUpdating = false;
uint32_t wifiAttempt = 0;
uint32_t lastTick = 0;
uint64_t elapsedMs = 0;
uint32_t lastFrame = UINT32_MAX;

void connectWiFi(uint32_t now) {
  wifiAttempt = now;
  wifiConnecting = true;
  WiFi.begin(ARDUINO_WIFI_SSID, ARDUINO_WIFI_PASSWORD);
  Serial.println("Wi-Fi connection attempt started.");
}

void serviceNetwork(uint32_t now) {
  if (WiFi.status() == WL_CONNECTED) {
    wifiConnecting = false;
    if (!otaReady) {
      ArduinoOTA.begin();
      otaReady = true;
      Serial.println("Wi-Fi connected; authenticated OTA ready.");
      Serial.print("IP address: ");
      Serial.println(WiFi.localIP());
    }
    ArduinoOTA.handle();
    return;
  }
  if (otaReady) {
    ArduinoOTA.end();
    otaReady = false;
    otaUpdating = false;
    wifiAttempt = now;
    Serial.println("Wi-Fi disconnected; patterns continue, retry in 10 seconds.");
  }
  if (wifiConnecting && uint32_t(now - wifiAttempt) >= WIFI_TIMEOUT_MS) {
    WiFi.disconnect();
    wifiConnecting = false;
    wifiAttempt = now;
    Serial.println("Wi-Fi timed out; patterns continue, retry in 10 seconds.");
  } else if (!wifiConnecting && uint32_t(now - wifiAttempt) >= WIFI_RETRY_MS) {
    connectWiFi(now);
  }
}

void setup() {
  Serial.begin(115200);
  FastLED.addLeds<WS2812B, D0, GRB>(leds, NewYear::NUM_LEDS).setCorrection(TypicalLEDStrip);
  FastLED.setBrightness(BRIGHTNESS);
  FastLED.setMaxPowerInVoltsAndMilliamps(5, MAX_MILLIAMPS);
  FastLED.clear(true);
  animation.begin(esp_random());

  WiFi.persistent(false);
  WiFi.mode(WIFI_STA);
  WiFi.setAutoReconnect(false);
  WiFi.setHostname(ARDUINO_OTA_HOSTNAME);
  ArduinoOTA.setHostname(ARDUINO_OTA_HOSTNAME);
  ArduinoOTA.setPassword(ARDUINO_OTA_PASSWORD);
  ArduinoOTA.onStart([]() {
    otaUpdating = true;
    Serial.println("OTA update started; LED output paused.");
  });
  ArduinoOTA.onEnd([]() { Serial.println("OTA complete; rebooting."); });
  ArduinoOTA.onError([](ota_error_t error) {
    otaUpdating = false;
    Serial.printf("OTA failed (code %u); patterns resumed.\n", unsigned(error));
  });
  connectWiFi(millis());
  lastTick = millis();
  Serial.println("New Year sequence ready.");
}

void loop() {
  const uint32_t now = millis();
  elapsedMs += uint32_t(now - lastTick);
  lastTick = now;
  serviceNetwork(now);
  const uint32_t frame = uint32_t(elapsedMs * NewYear::FPS / 1000);
  if (!otaUpdating && frame != lastFrame) {
    lastFrame = frame;
    const NewYear::Cue cue = animation.render(frame);
    const uint32_t remaining = cue.duration - 1 - cue.frame;
    const float envelope = fminf(1, fminf(cue.frame, remaining) / float(NewYear::FPS));
    for (uint8_t y = 0; y < NewYear::HEIGHT; ++y) {
      for (uint8_t x = 0; x < NewYear::WIDTH; ++x) {
        const NewYear::Color color = NewYear::scale(animation.pixels[y * NewYear::WIDTH + x], envelope);
        leds[NewYear::panelIndex(x, y)] = CRGB(color.r, color.g, color.b);
      }
    }
    FastLED.show();
  }
  delay(1);
}
