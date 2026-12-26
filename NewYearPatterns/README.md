# New Year patterns

Standalone firmware for the **Seeed XIAO ESP32-C6**, the 16x16 WS2812B panel
on **D0**, and the column-serpentine orientation used by `FallPatterns`.
The existing sketches and simulator are unchanged.

The temporary preview sequence repeats every **44 seconds**:

| Pattern | Duration |
|---|---|
| Fireworks and embers | 10 seconds |
| 2026 -> 2027, then hold | 12 seconds |
| Falling confetti | 10 seconds |
| 2026 -> 2027, then hold | 12 seconds |

These are ports of the latest `patterns\new_year.py` simulator patterns:
silver single-column rockets every 2.5 seconds, randomly mixed single bursts,
double bursts, and five-trail willows, and six fluttering confetti pieces.
Willows use random burst colors from the same palette as the other fireworks,
then cool into gold/orange embers.
Single bursts use the same twelve primary sparks and reduced brightness as double
bursts, without a delayed second explosion. Double bursts have twelve primary
sparks and eight delayed secondary sparks, drawn as single LEDs without halos or
tails. Their brightness is reduced to keep overlapping sparks from washing out.
Numbers use the bold
stacked `20` / `26` layout, with fast rainbow motion and high-contrast sparkling gold.
Digits are 5x6 LEDs to leave a black one-pixel outer border and two blank rows
between the stacked digit pairs. The border also stays black during spark motion.
The gold palette is deeper amber-gold, with no blue component. Number sparkles
vary golden brightness rather than blending to silver; launch trails remain silver.
Rainbow motion is five times faster than the original port. Golden sparkles run
four times faster, with bright peaks over a dimmer base; there is no plain gold style.
Each number appearance randomly selects rainbow or sparkling gold, plus
falling, rightward wind, outward scatter, or cascade crumble. The crumble stays
fixed during the scene. The other color style takes over as soon as
2027 starts reassembling.
2026 first assembles from scattered sparks in its randomly selected color and
crumble style, completing at 1.5 seconds. 2026 holds for 3 seconds, then all four digits
crumble and reassemble into 2027. Shared digit pixels reuse their paths in
reverse. 2027 is fully assembled by 7.5 seconds and stays
visible for the remaining 4.5 seconds (including the final one-second fade),
with its selected color style and
gentle pulse. It does not crumble again or return to 2026 before switching.
There is a one-second fade at each
scene boundary. This is a repeating animation, not a midnight clock.
Confetti keeps its colored flutter, with independently phased bright twinkles
over a continuously visible base rather than white flashes or hard on/off blinking.

The temporary durations are `CELEBRATION_FRAMES` and `YEAR_FRAMES` near the top
of `NewYearAnimation.h`; the original durations were 60 seconds and 16 seconds.

USB-safe power is the default: brightness 150 and a 400mA FastLED cap.
Enable `POWER_WALL` in the sketch only with the existing 5V/2.5A panel supply;
this selects brightness 255 and a 2500mA cap.

## Private settings

The private header on this machine is:

```text
%LOCALAPPDATA%\ArduinoSecrets\NewYearPatterns\arduino_secrets.h
```

An empty header has been created there. Fill in these four string macros
**locally in your editor**, not in chat:

- `ARDUINO_WIFI_SSID`
- `ARDUINO_WIFI_PASSWORD`
- `ARDUINO_OTA_HOSTNAME`: a unique device name, letters/digits/hyphens, no `.local`
- `ARDUINO_OTA_PASSWORD`: your own password, at least eight characters

On another machine, copy `arduino_secrets.example.h` to that private location,
after verifying that neither it nor any parent is in a Git working tree.
Never overwrite an existing secret header. Blank/missing settings cause a build
error; there are no fallback credentials or unauthenticated OTA modes.

`build.ps1` supplies the private include directory without reading or printing
the header. Output goes outside Git to
`%LOCALAPPDATA%\ArduinoBuilds\NewYearPatterns`.
Treat the entire output directory as sensitive: firmware contains credentials.
Do not commit, attach, publish, or share it or secret-bearing build logs.
Ignore rules are a precaution, not protection against other tools or manual Git operations.

## First wired upload

Install the ESP32 Arduino board package (this project was built with 3.3.8),
FastLED, and Arduino CLI (the Arduino IDE's bundled CLI also works).
Connect the XIAO by USB and use its actual COM port in a local PowerShell terminal,
from the repository root:

```powershell
.\NewYearPatterns\build.ps1 -Port COM5
```

Omit `-Port` to compile only. If needed, supply `-ArduinoCli` with the path to
`arduino-cli.exe`. `-SecretsDirectory` and `-BuildDirectory` allow private paths
outside Git; neither accepts credentials.

Open the serial monitor at 115200 baud. Animation starts without waiting for
Wi-Fi. Connection attempts time out after 20 seconds and retry after 10 seconds,
including after a disconnect. OTA starts only after Wi-Fi connects, always with
the password from your header. LED output pauses during updates.
On connection/reconnection the serial log prints the panel's IPv4 address.

## Subsequent authenticated OTA uploads

Build first, then run the uploader **in an interactive local terminal**:

```powershell
.\NewYearPatterns\build.ps1
$espota = Join-Path $env:LOCALAPPDATA 'Arduino15\packages\esp32\hardware\esp32\3.3.8\tools\espota.py'
python .\NewYearPatterns\upload_ota.py --host YOUR-DEVICE-NAME.local --espota $espota
```

Replace the hostname with your header's hostname plus `.local`, or use the
device's IPv4 address. The uploader prompts privately for the matching OTA
password; it is not passed in OS command-line arguments, saved, or printed.
Use the installed ESP32 core 3.3.8 uploader; the wrapper checks its API.
Allow Python through Windows Firewall on your trusted LAN for the return TCP
connection. Keep the computer and panel on the same trusted network.

If Windows cannot resolve the `.local` name, no upload is attempted and the
password prompt is not shown. Find the panel's IP address in your router's
connected-device list (or the serial connection log on firmware with IP logging),
then use that address as `--host`. Hostnames should use letters, digits, and
hyphens, not underscores. Changing the header's hostname only takes effect after
uploading the updated firmware; reach the old firmware by IP or USB first.

If Wi-Fi settings change, upload while the device is still reachable on the old
network or use USB again. If uploading fails, check the device's serial log and
network before retrying; no hardware upload is performed by project setup.

## Renderer checks

The animation core is independent of Arduino and FastLED, allowing host checks
without credentials or a panel. With a C++11 compiler available:

```powershell
g++ -std=c++11 -O2 -Wall -Wextra -Werror .\tests\new_year_arduino_test.cpp -o "$env:TEMP\new_year_arduino_test.exe"
& "$env:TEMP\new_year_arduino_test.exe"
python -m unittest discover -s .\tests -p test_new_year_network.py -v
python -m unittest discover -s .\tests -p test_upload_ota.py -v
```

The network check compiles the actual sketch against fake Wi-Fi/OTA APIs and
synthetic settings, checking disconnects, bounded retries, OTA gating, and
timer wraparound. It never connects or uploads to a device.
