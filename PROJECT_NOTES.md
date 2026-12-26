# DiffusePanel - Project Notes

## Overview

A calm ambient 16×16 LED panel display that cycles through organic patterns with smooth transitions. Designed for relaxing background illumination.

## Current Status (July 2026)

### Arduino Firmware — COMPLETE (4 patterns ported)

The firmware (`DiffusePanelPatterns/DiffusePanelPatterns.ino`) is fully functional with:

| Setting | Value |
|---------|-------|
| Target board | ESP32-C6 (XIAO) |
| LED type | WS2812B, 16×16 serpentine grid |
| Data pin | D0 |
| Brightness | 150/255 |
| Power cap | 400mA (USB-safe) |
| Pattern duration | 90 seconds |
| Transitions | 3-second smoothstep fade-in/fade-out |
| Frame rate | ~60 FPS (16ms delay) |

#### Ported Patterns (in cycle order)

1. **Plasma** — 3 drifting blobs with feathered edges, toroidal wrapping, purple/pink/magenta palette
2. **Bokeh** — Per-LED independent fade-in/hold/fade-out orbs, orange palette, ~40% bloom on hold
3. **Ripple** — Up to 4 concentric expanding rings from random points, teal/cyan/lavender palette
4. **Ring Fade** — Thick ring with a rotating brightness wave, shared slow rainbow hue, partial white desaturation at the peak

#### Pattern Cycling & Transitions

- Patterns auto-cycle every 90 seconds
- 3-second smoothstep fade-out starts at the end of each pattern's duration
- After fade-out completes, the next pattern initializes and fades in over 3 seconds
- Shared slow rainbow hue (`getSharedHue()`) cycles full spectrum every ~70 seconds
- `hueOffset` is randomized on each pattern switch for variety

### Patterns NOT Yet Ported to Arduino

- **Aurora** — Slow drifting color blobs (exists in Python simulator)
- **Watercolor** — Perlin noise morphing color fields (exists in Python simulator)
- **Moon** — Sphere with wandering 3D light source (exists in Python simulator)
- **Ring Wave** — (exists in Python simulator)

### Christmas Firmware

`ChristmasPatterns/ChristmasPatterns.ino` ports the selected simulator effects
in this cycle order:

1. **Snowfall** — drifting white flakes; at 75 settled flakes, shed the bottom
   row and shift only the pile down. Flakes have fixed brightnesses from 25-255
   and can roll diagonally into an available neighboring column before settling.
2. **Red/Green/White Twinkles** — independent red/green fades with occasional warm-white accents.
3. **Fireplace** — red-dominant rising heat, slowly changing fuel, and sparks.
   Flame brightness is increased 20%, capped at 255, in the simulator and firmware;
   firmware uses shorter flames to make floating embers more visible.
4. **Candy Cane** — drifting red/white/green/white diagonal bands with soft edges.
   Firmware scrolls 15% faster than the preview and independently randomizes
   slant and scroll direction each time the pattern starts.
5. **Christmas Tree Lights** — the latest 11-pixel-wide tree with green fill
   RGB (0, 200, 25), a steady yellow star, three shallow curved red/white light
   rows, reduced halos clipped to the tree, and black surroundings.
   Individual flashes, flash-all, and fade-all run for 20 seconds each, with
   one-second mode crossfades. Off bulbs stay at 1/12 brightness; flash peaks
   and the star remain full brightness.

It retains the XIAO ESP32-C6/D0 wiring and rotated serpentine mapping, wall/USB
power profiles and two-second transitions. `POWER_WALL` is enabled: brightness
is 255/255, power is capped at 2500mA, startup delay is 30 seconds, and patterns
cycle every 60 seconds. Comment out `POWER_WALL` for USB testing at 150/255
brightness, 400mA, and a three-second startup delay; the pattern duration is
independently set by `PATTERN_DURATION_MS`.
Rendering and LED transmission share a 60 FPS frame budget.
The HSV conversion matches the simulator's conventional HSV colors rather
than FastLED's rainbow HSV mapping. Other seasonal sketches are unchanged.

---

## Parts List

- **LED Panel**: BTF-LIGHTING Individual Addressable Flexible RGB LED Panel — https://www.amazon.com/BTF-LIGHTING-Individual-Addressable-Flexible-Controllers/dp/B088BTYJH6/
- **Cover Panel**: https://www.amazon.com/dp/B0DJLMVD6Q?ref=ppx_yo2ov_dt_b_fed_asin_title&th=1
  - **Note:** Does not provide any diffusion, it's just transparent

## LED Simulator

A local 16×16 LED panel simulator for testing patterns before uploading to hardware.

### Running the Simulator

```bash
python run_simulator.py
```

### Controls

The Christmas section follows the seven New Year's patterns, starting with
**Snowfall**: white pixels drift down with slightly
varying brightness and accumulate at the bottom. Whenever the pile reaches 75
settled snowflakes, the bottom row is removed and the entire pile drops one row.
The remaining snow builds back up to 75 before the next drop; airborne flakes
do not count. Use the pattern controls below to switch to other patterns.

The next three patterns are **Christmas Twinkles** (independent red/green fades
with occasional warm-white accents), **Fireplace** (red-dominant rising flames
with orange hotspots, an ember bed, and drifting sparks), and **Candlelight**
(three soft golden glows with independent gentle flicker).

These are followed by **Christmas Lights** (three curved bulb strands with slow,
independent fades), **Christmas Tree** (a full-height green triangle, roughly
two-thirds of the panel width, with red/white twinkles), **Candy Cane** (slowly
drifting red/white/green/white diagonal bands with soft two-pixel edge blends),
and **Christmas Plaid** (crossing red/green
bands with dark seams and fine gold accents), and **Christmas Bauble** (a shaded
red sphere with a slowly moving warm-white highlight and a gold hanging cap).
**Golden Shimmer** follows: an abstract flowing gold field with wandering
warm-white reflections and soft temporal smoothing. It uses the shared
spike-safe `inoise8_fixed` in `simulator/fastled_noise.py`.
**Christmas Tree Lights** follows, combining the tree silhouette with three
light rows and a steady bright-yellow, single-pixel star at the tip.
The tree has an odd-width, 11-pixel base (one column wider than before).
Its green fill is RGB (0, 220, 27), retaining the original green tint.
It uses three
shallow curved rows of lights starting at y=4, 8, and 12, each sagging one pixel
in the center.
Each row spans only the tree's width
at that height; bulbs and their halos are clipped to the green tree, with black
surroundings. Positions and colors are
consistent across resets, alternating red and pure white along all three rows.
Bulbs stay at least one-third illuminated. At 60 FPS the animation cycles every
12 seconds through individual flashes, all-flash (half a second on, one second
off), and all-together fading (a four-second dim-to-full-to-dim cycle).
Modes crossfade over one second, and the active mode appears in the pattern name.
There is no chaser. Every glint reaches full brightness.
About 8% receive one full-brightness follow-up twinkle after a 6-12-frame gap.
Follow-up twinkles cannot trigger further echoes.
Halos follow the bulb brightness, with the same glow intensity for all colors,
reduced to roughly half the original Lights Mix intensity.
Bulb peaks and the yellow star remain full brightness.
Flashes use four-frame fade-ins and six-frame fade-outs.
Independent flashes last 12-24 frames, with staggered 360-1080-frame waits,
with the same per-bulb timing as before and occasional follow-up twinkles.
This pattern uses no noise.
All remain available in the simulator; the five selected effects are also
ported in the Christmas firmware above. The tree preview retains all three
lighting modes; firmware cycles through the same modes with the timing and
brightness adjustments described above.
Other Christmas experiments remain simulator-only.

| Key | Action |
|-----|--------|
| A / D (or Left/Right) | Switch patterns |
| W / S (or Up/Down) | Adjust speed (FPS) |
| Space | Pause / Resume |
| R | Reset current pattern |
| G | Toggle grid lines |
| B | Cycle brightness levels |
| Q / Escape | Quit |

### New Year's Patterns (Simulator Only)

The first two patterns in the browser are **New Year Fireworks & Embers** and
**New Year 2026 -> 2027**. Start with fireworks; press D or Right to see the year
transition. No Arduino firmware changes are included.
The third pattern is **New Year Disco Ball** (press D or Right twice from startup).
The next four are **Champagne Bubbles**, **Confetti**, **Celebration Ribbons**,
and **Midnight Bloom**, in that order.

Fireworks launch every 2.5 seconds at 60 FPS, each in a single LED column with a
silver rocket and trail. Bursts can be gold, blue, pink, purple, green, or red.
Burst centers range from LED row 1 to row 11 (top is row 0), allowing both high
and low explosions.
Only two burst styles are used: double bursts with a smaller, differently colored
second explosion after 0.7 seconds, and golden willows that spread sideways with
a brief two-pixel lift, then fall in five separated bright ember trails.
Each willow trail occupies one LED column with gaps once the fan has spread.
Willow motion and fading are sped up 1.6x, with 1.8x stronger gravity,
lasting about 2.5-2.8 seconds after bursting at 60 FPS. They adjust their
fall to the burst height to stay visible on the panel. Up to two fireworks
overlap as embers cool through gold, orange, and red.
The year sequence uses bold 5x7 digits in a centered square layout, with `20`
above `26` / `27`, two blank columns between digits, and two blank rows between
lines. Vertical strokes are two LEDs wide: hold 2026, crumble the 6 while keeping
202 visible, reverse the same crumble paths to assemble a 7, hold 2027 for three seconds, crumble all four
digits, then reassemble 2026 by playing the crumble paths backward.

Each 16-second loop rotates both the crumble (falling embers, rightward wind,
outward scatter, top-to-bottom cascade) and the number look (gold, moving rainbow,
gold with silver sparkles). The current combination appears in the pattern name;
all 12 combinations appear over 12 loops. Each crumble reverses along its own
paths when rebuilding 2026. The next color look is already active as 2026
reassembles, and continues through the next loop without a later color change.
Forward wind paths always move right and off the panel; reverse assembly comes
back from the right without blowing the last digit into its neighbors.
The numbers keep their gentle four-second brightness pulse (72%-100%).
The sequence does not track midnight. Like other frame-driven patterns, changing
the simulator FPS changes animation speed; R resets with fresh random sparks.
Text readability through the physical diffuser remains a hardware experiment.

Disco Ball uses a large, rotating silver-faceted globe with colored mirror
highlights and orbiting reflected light spots. It emphasizes moving light and
contrast rather than small decorative details, with no full-panel strobe.

Champagne Bubbles sends gold and ivory bubbles upward at varied speeds, with
small sparkles as they pop at the top. Confetti uses six colorful, fluttering
chips with rotating highlights and plenty of dark space. Celebration Ribbons
weaves broad teal, purple, and ruby bands with soft edges and bright crossings.
Midnight Bloom sends slow pairs of golden ripples outward from changing centers
over a deep-blue background. All four are simulator-only and frame-driven.

### Project Structure

```
patterns/           Python pattern files (simulator)
  base.py           Shared utilities: xy_to_index, hsv_to_rgb, Pattern base class
  snowfall.py       White snowfall with a 75-flake accumulation limit
  christmas.py      Christmas patterns, including bauble and golden shimmer
  new_year.py       Seven New Year's patterns (simulator only)
  bokeh.py          Soft glowing orbs fading in/out independently
  ripple.py         Expanding rings from random points, like raindrops
  aurora.py         Slow drifting color blobs
  watercolor.py     Perlin noise morphing color fields
  ring_fade.py      Thick ring with a rotating color wave that fades behind it
  ring_wave.py      Ring wave pattern
  moon.py           Sphere with wandering 3D light source (Lambert shading)
simulator/
  main.py           Pygame-ce display engine
DiffusePanelPatterns/
  DiffusePanelPatterns.ino   Arduino firmware (all 4 ported patterns + auto-cycling)
DiffusePanelTest/
  DiffusePanelTest.ino       Hardware test sketch
diffusePanel.3mf             3D-printable frame/mask model
```

### Porting Patterns to Arduino

The pattern API is designed so each Python pattern translates directly to C++:

| Python | Arduino/FastLED |
|--------|-----------------|
| `hsv_to_rgb(h, s, v)` | `CHSV(h, s, v)` |
| `leds[idx] = (r, g, b)` | `leds[idx] = CRGB(r, g, b)` |
| `xy_to_index(x, y)` | `xyToIndex(x, y)` |
| `math.sin(x)` | `sin8(x)` / `sin16(x)` |
| `math.cos(x)` | `cos8(x)` |
| `math.sqrt(x)` | `sqrt16(x)` or squared-distance comparison |
| `random.randint(a, b)` | `random8(a, b)` / `random16(a, b)` |
| `frame` counter | `frame` global or `millis()` |
| Perlin noise | `inoise8(x, y, z)` / `inoise16(x, y, z)` |

#### ESP32-C6 Considerations

- **No hardware FPU** — Use integer math (`uint8_t`, `uint16_t`, `int16_t`) wherever possible
- **Budget**: ~6ms per frame for pattern logic (WS2812B data for 256 LEDs takes ~7ms at 800kHz)
- FastLED provides optimized helpers: `sin8()`, `cos8()`, `sqrt16()`, `inoise8()`, `qadd8()`, `qsub8()`
- Current firmware uses float math and runs fine — optimize only if frame budget becomes tight

#### Per-Pattern Porting Notes (for remaining patterns)

**Aurora** (Moderate)
- 6 blobs × 256 pixels = 1536 distance checks per frame
- Replace `math.sqrt` with squared-distance: `dist_sq = dx*dx + dy*dy`, compare against `radius_sq`
- Replace `math.cos(t * pi)` falloff with a lookup table or FastLED's `cos8()`
- Alternatively: use `255 - (dist_sq * 255 / radius_sq)` for linear falloff (simpler, still soft through diffuser)
- Blob positions stored as `int16_t` in 8.8 fixed point for sub-pixel movement

**Watercolor** (Moderate — use FastLED's built-in noise)
- Replace custom Perlin noise with `inoise8(x, y, z)` — it's designed for exactly this, runs in microseconds
- Multi-octave: call `inoise8` at 1x, 2x, 4x scales and blend (or just use single octave — looks great through diffuser)
- Hue offset rotation maps to a simple `(inoise8(...) + frame_offset) % 256`
- Full pattern becomes ~10 lines of C++ with `inoise8`

**Moon** (Moderate)
- Sphere normal computation: `nx = dx/r`, `ny = dy/r`, `nz = sqrt(1 - nx² - ny²)`
- Replace `math.sqrt` with `sqrt16()` or precompute a radial LUT (only 6-pixel radius = ~113 pixels inside sphere)
- Light direction uses layered sine waves — replace with `sin8()`/`cos8()` at different phase offsets
- Lambert dot product is just 3 multiplies + 2 adds — trivial in integer math
- Use 8.8 fixed point for normal components; final brightness fits in `uint8_t`

### Dependencies

- Python 3.10+ with `pygame-ce` and `numpy`
- Arduino IDE / PlatformIO with FastLED library
- Board support: ESP32-C6 (Seeed XIAO ESP32C6)

## Hardware / Enclosure Notes

- Need a way to keep a flat LED panel, so we'll need to stick a solid grid on the back, might need trusses on the grid? No, they aren't long arms
- Thicken the mask too so it doesn't warp
- And then update the grooves accordingly
- 3D model is in `diffusePanel.3mf`

## Next Steps
[ ] Finalize the patterns, especially blobs.
[ ] Maybe attach the power code with another zip tie to reduce strain.