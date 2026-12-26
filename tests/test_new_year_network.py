"""Exercise the actual sketch's network state machine without Wi-Fi or credentials."""

from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest


STUBS = r"""
#include <stdint.h>
#include <math.h>
#include <functional>

constexpr int D0 = 0, GRB = 0, TypicalLEDStrip = 0, WIFI_STA = 1, WL_CONNECTED = 3;
struct WS2812B {};
struct CRGB {
  uint8_t r, g, b;
  CRGB(uint8_t red = 0, uint8_t green = 0, uint8_t blue = 0) : r(red), g(green), b(blue) {}
};
struct FakeLED {
  int shows = 0;
  template<class Chipset, int Pin, int Order> FakeLED &addLeds(CRGB *, int) { return *this; }
  void setCorrection(int) {}
  void setBrightness(int) {}
  void setMaxPowerInVoltsAndMilliamps(int, int) {}
  void clear(bool) {}
  void show() { ++shows; }
} FastLED;
struct FakeSerial {
  void begin(int) {}
  void print(const char *) {}
  void println(const char *) {}
  template<typename... Args> void printf(const char *, Args...) {}
} Serial;
struct FakeWiFi {
  int state = 0, attempts = 0, disconnects = 0;
  void persistent(bool) {}
  void mode(int) {}
  void setAutoReconnect(bool) {}
  void setHostname(const char *) {}
  void begin(const char *, const char *) { ++attempts; }
  void disconnect() { ++disconnects; state = 0; }
  int status() { return state; }
  const char *localIP() { return "192.0.2.10"; }
} WiFi;
using ota_error_t = int;
struct FakeOTA {
  int begins = 0, ends = 0, handles = 0;
  std::function<void()> start, finish;
  std::function<void(ota_error_t)> error;
  void begin() { ++begins; }
  void end() { ++ends; }
  void handle() { ++handles; }
  void setHostname(const char *) {}
  void setPassword(const char *) {}
  void onStart(std::function<void()> callback) { start = callback; }
  void onEnd(std::function<void()> callback) { finish = callback; }
  void onError(std::function<void(ota_error_t)> callback) { error = callback; }
} ArduinoOTA;
uint32_t fakeNow = 100;
uint32_t millis() { return fakeNow; }
uint32_t esp_random() { return 2027; }
void delay(int) {}
#define ARDUINO_ARCH_ESP32
#define ARDUINO_WIFI_SSID "COMPILE_ONLY_NOT_A_NETWORK"
#define ARDUINO_WIFI_PASSWORD "COMPILE_ONLY_NOT_A_WIFI_PASSWORD"
#define ARDUINO_OTA_HOSTNAME "compile-only-new-year"
#define ARDUINO_OTA_PASSWORD "COMPILE_ONLY_NOT_AN_OTA_PASSWORD"
"""

HARNESS = r"""
#include <assert.h>
#include "NewYearPatterns.ino"

int main() {
  setup();
  assert(WiFi.attempts == 1 && wifiConnecting);
  serviceNetwork(10100);
  assert(WiFi.attempts == 1 && WiFi.disconnects == 0);
  serviceNetwork(20100);
  assert(!wifiConnecting && WiFi.disconnects == 1 && ArduinoOTA.handles == 0);
  fakeNow = 25100;
  loop();
  assert(FastLED.shows > 0 && ArduinoOTA.handles == 0);
  serviceNetwork(30099);
  assert(WiFi.attempts == 1);
  serviceNetwork(30100);
  assert(WiFi.attempts == 2 && wifiConnecting);
  WiFi.state = WL_CONNECTED;
  serviceNetwork(30101);
  serviceNetwork(30102);
  assert(ArduinoOTA.begins == 1 && ArduinoOTA.handles == 2 && !wifiConnecting);
  WiFi.state = 0;
  serviceNetwork(30103);
  assert(ArduinoOTA.ends == 1 && ArduinoOTA.handles == 2);
  serviceNetwork(40102);
  assert(WiFi.attempts == 2);
  serviceNetwork(40103);
  assert(WiFi.attempts == 3);
  WiFi.state = WL_CONNECTED;
  serviceNetwork(40104);
  assert(ArduinoOTA.begins == 2 && ArduinoOTA.handles == 3);

  fakeNow = 40105;
  ArduinoOTA.start();
  const int shows = FastLED.shows;
  loop();
  assert(otaUpdating && FastLED.shows == shows && ArduinoOTA.handles == 4);
  ArduinoOTA.error(1);
  loop();
  assert(!otaUpdating && FastLED.shows > shows);

  WiFi.state = 0;
  otaReady = false;
  wifiConnecting = true;
  wifiAttempt = UINT32_MAX - 9000;
  serviceNetwork(10998);
  assert(wifiConnecting);
  serviceNetwork(10999);
  assert(!wifiConnecting);
  const int attempts = WiFi.attempts;
  serviceNetwork(20998);
  assert(WiFi.attempts == attempts);
  serviceNetwork(20999);
  assert(WiFi.attempts == attempts + 1);

  WiFi.state = WL_CONNECTED;
  fakeNow = UINT32_MAX - 4;
  lastTick = fakeNow;
  elapsedMs = 0;
  lastFrame = UINT32_MAX;
  loop();
  fakeNow = 10;
  loop();
  assert(elapsedMs == 15);
  fakeNow = 12;
  loop();
  assert(elapsedMs == 17 && lastFrame == 1);
}
"""


class NetworkTests(unittest.TestCase):
    def test_disconnect_retry_timeout_ota_and_timer_wraparound(self):
        compiler = shutil.which("g++")
        if not compiler:
            self.skipTest("g++ is needed for host-side sketch checks")
        sketch = Path(__file__).resolve().parents[1] / "NewYearPatterns"
        with tempfile.TemporaryDirectory(prefix="new-year-network-") as directory:
            root = Path(directory)
            # Only API stubs and explicitly synthetic settings are generated here.
            for name in ("FastLED.h", "WiFi.h", "ArduinoOTA.h", "esp_random.h", "arduino_secrets.h"):
                (root / name).write_text("", encoding="ascii")
            (root / "stubs.h").write_text(STUBS, encoding="ascii")
            (root / "network_test.cpp").write_text(HARNESS, encoding="ascii")
            executable = root / "network_test.exe"
            subprocess.run(
                [compiler, "-std=c++11", "-O2", "-Wall", "-Wextra", "-Werror",
                 "-I", str(root), "-I", str(sketch), "-include", str(root / "stubs.h"),
                 str(root / "network_test.cpp"), "-o", str(executable)],
                check=True,
            )
            subprocess.run([str(executable)], check=True)


if __name__ == "__main__":
    unittest.main()
