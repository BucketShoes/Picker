# Picker box: design (parts and general layout)

A business-card-sized board with 8 buttons down its long sides, each with two red LEDs. Players sit round it the way they sit
round the table and reach in. It picks who goes first; other modes (dice, turn tracker, quiz buzzer, timers, Simon) are
firmware only. Planned as a small run of handouts for the gaming club.

Kept deliberately simple and cheap: no USB, no charger, no boost, no sound, no case. It runs from a CR2032 and sleeps until a
button is pressed. Every part is SMD and on the top side, so the bottom is flat (stick-on feet, nothing to scratch a table).

Status: **routed KiCad board** in [`pcb/`](pcb), DRC clean. Firmware started in [`firmware/`](firmware). Lit renders: [`render/`](render), shown live on the site ([`../docs`](../docs)). KiCad renders `pcb/render-*.png` are local only (git-ignored, so new versions don't pile up in history); the switch close-ups there show the **hand-made switch model**, see below. All prices are USD.

## Parts

Live JLC data, 2026-11-26. Prices per unit at the lowest break unless noted.

| Ref | Qty | Part | LCSC | JLC type | Stock | Notes |
|---|---|---|---|---|---|---|
| U1 | 1 | ATmega328PB-AU (TQFP-32) | C132230 | Extended | not checked | Default since 29 Nov (USD 1.46 at 10 when last looked up). The board takes either chip with no KiCad change: pins 3 and 6 are wired GND and VCC, which on the 328PB are PE0/PE1 (firmware must leave them as inputs). The 328P-AU is C14877 (Promotional Extended, 36,556 then) |
| SW1–SW8 | 8 | BZCN TSF002A05026A, 12×12 mm tactile, 260 gf, 5.0 mm tall (plunger 1.8 mm above the rim, 1.25 mm above the corner domes), 6.8 mm plunger, ≥ 30,000 cycles | C2888710 | Extended | 652 | USD 0.033. Every field of the part number is decoded by its datasheet. Packed loose (code A): check JLC will place it |
| SWMODE, SWAUX | 2 | TS-1088-AR02016, 3.9×3 mm tactile, 1.6 N | C720477 | Basic | 715,648 | Mode (right) and aux (left, on SCK) buttons, between seats 1/2 and 8/7 |
| BAT1 | 1 | Lian Xin XDCR-2032-603, CR2032 holder, top-loading | C7498148 | Extended | 32,265 | Plastic hooks one side, hooked metal contact the other. + face slightly recessed. USD 0.17 |
| LED1A/B–LED8A/B, LED0, LED9 | 18 | KT-0603R red LED, 0603 | C2286 | Basic | 8.6 M | One outside and one inside each button, between its pads; LED0/LED9 are the "0" and "9" digits by MODE and AUX |
| RL1A/B–RL8A/B | 16 | 47 Ω 0603 | C23182 | Basic | not checked | One per LED (28 Nov: was 270 Ω C22966). See LED drive |
| RLEDV | 1 | 10 Ω 0603 | C22859 | Basic | not checked | VCC to `LEDV`, the anode rail of all LEDs: shared, so the current falls as more seats light |
| RL0, RL9 | 2 | 100 Ω 0603 | C22775 | Basic | not checked | Digit LEDs. 100 Ω keeps one lit digit under the LED's 40 mW on 5 V (see LED drive) |
| RSCK, RMISO, RMOSI | 3 | 1 kΩ 0603 | C21190 | Basic | not checked | In series between the ISP holes and the MCU: limit the ESD-diode current from a 5 V programmer, and RSCK limits a programmer's SCK into a pressed AUX button to 5 mA |
| RTCH, RGRD | 2 | 1 kΩ 0603 | C21190 | Basic | not checked | In series with the skull touch pad and its guard ring (ESD); same part as RSCK |
| RPROG | 1 | 47 Ω 0603 | C23182 | Basic | not checked | Programmer VCC (JISP pin 2, `VPROG`) to VCC: caps the LED current on 5 V; no effect on the cell |
| RRST | 1 | 10 kΩ 0603 | C25804 | Basic | 40 M | RESET pull-up, on the header side of RRST2 |
| RRST2 | 1 | 1 kΩ 0603 | C21190 | Basic | not checked | In series between `ISP_RESET` (JISP pin 3, RRST) and U1's `RESET` pin (ESD); same part as RSCK |
| QBAT | 1 | AO3401A P-MOSFET, SOT-23 | C15127 | Basic | 1.06 M | Reverse-cell protection; gate tied to GND |
| CDEC1, CDEC2, CAVCC, CAREF | 4 | 100 nF 0603 | C14663 | Basic | 49 M | VCC ×2, AVCC, AREF (the 328PB has one VCC pin, so one fewer) |
| CBULK | 1 | 100 µF 6.3 V X5R 1206 | C15008 | Basic | 2.1 M | Covers LED current peaks a coin cell can't |
| JISP | — | 6 plated holes in a row, 2.54 mm pitch (footprint of header C37208, not fitted) | C37208 | — | — | Program by pushing a pin strip into the holes, wired to a breadboard programmer. Order GND, VCC, RST, SCK, MISO, MOSI (pin 1 square), every pin labelled in silkscreen |
| H1, H2 | — | 3.2 mm holes | — | — | — | Lanyard and/or mounting. KiCad's stock `MountingHole_3.2mm_M3` (no copper, no model): the one footprint not from EasyEDA, since a bare hole has no EasyEDA part |

Extended fees (about USD 3 each): **2** with the 328P (switches, holder), 3 with the 328PB. Promotional and Economic status only really shows at the ordering step.

### Switch candidates (all 12×12 SMD, all with a 6.8 mm round plunger)

| Part | LCSC | Force | Height (plunger proud) | Life | Land across pads | Stock | USD |
|---|---|---|---|---|---|---|---|
| BZCN TSF002**A055**26A | C2888711 | 260 gf | 5.5 mm (2.3 mm) | ≥ 30,000 | 16.5 mm | 369 | 0.033 |
| BZCN TSF002**B050**30AL | C53243731 | 300 gf (3 N, JLC listing) | 5.0 mm (1.8 mm) | ≥ 100,000 | 16.5 mm | 435 | 0.067 |
| XKB TS-1103S-**C**-C | C318916 | 260 gf | 5.0 mm (1.7 mm) | 200,000 | 18 mm | 709 | 0.10 |
| XKB TS-1103S-**C**-E | C318915 | 260 gf | 6.0 mm (2.7 mm) | 200,000 | 18 mm | 588 | 0.083 |
| XKB TS-1103S-**C**-H | C561244 | 260 gf | 7.5 mm (4.2 mm) | 200,000 | 18 mm | 2,740 | 0.099 |

- **Sources:** BZCN TSF002 drawing and spec (2021-06-01): body 3.2 mm, travel 0.30–0.35 mm, part number = life letter, height, force, packing.
  XKB TS-1103S-C-H drawing (rev A1): body 3.30 mm, travel 0.25 mm, code C = 260 gf, B = 160 gf.
- **Kinghelm KH-12X12** (the earlier pick): its datasheet lists 160 ± 30 and 260 ± 50 gf but not which part number is which, so it's out.
- **The narrower BZCN land** (16.5 mm) is what lets the board stay 53 mm wide with the cell between the columns.
- **BZCN packing code "A" means loose (bulk).** Check in the JLC dry run that they'll place it.
- **Force for reference:** both Basic tactiles (TS-1088, TS-1187A) are 1.6 N, about 163 gf. 260 gf is 1.6× that; 300 gf is 1.8×.
  For the same force a bigger plunger spreads it over more fingertip, so it feels less sharp, not lighter.
- **Bigger plunger tops:** every 12×12 datasheet read here (Kinghelm, XKB, BZCN) has a 6.0–6.8 mm plunger. A bigger flat top
  means a square-stem switch with a snap-on cap, which is a hand-fitted extra part.
- **Chosen:** TSF002A05026A (C2888710), same land as the 5.5 mm C2888711 it replaced (too pointy). TSF002B05030AL (C53243731) was dropped: its datasheet (the TSF002 family spec) lists force codes 18 and 26 only,
  so its "30" (300 gf) rests on JLC's listing alone, and the trailing "L" sits in a field the datasheet calls a special code, "not normally used", without defining it.
- **EasyEDA land vs datasheet:** EasyEDA's land is larger (pads 3.0 × 1.7 mm, 18 mm across) than BZCN's drawing (2.0 × 1.5 mm, 16.5 mm across).
  Kept per the all-EasyEDA rule; it covers the datasheet land.
- **EasyEDA 3D model is wrong:** it's a 7.35 mm square-stem switch, not this 5.5 mm round-plunger part. (The earlier C53243731's EasyEDA model
  was 4.5 mm tall for a 5.0 mm part, so it was off too.)
- **HAND-MADE 3D models** (asked for, Nov 2026): `pcb/lib/handmade.3dshapes/HANDMADE_TSF002A0<HH>26A.wrl` for H 4.3, 4.5, 5.0 and 5.5,
  made by `pcb/tools/make_switch_model.py` from the BZCN drawing. Body and top are the same for every height; only the plunger length changes.
  - **Dimensioned on the drawing:** 12 × 12 body, 3.2 mm to the top of the rim, 0.3 mm stand-off, plunger Ø6.8, legs 1.0 × 0.3 at 5 mm pitch, 15.0 mm tip to tip.
  - **Scaled off the drawing** (about 22 px/mm against the 12 mm body): rim about 0.95 wide around an inset metal plate with a Ø7.2 opening;
    four domes about Ø1.75 at ±4.05, their tops about 0.55 mm above the rim; plunger top face about Ø6.3 with a rounded edge.
  - **Guessed:** the plate sits 0.22 mm below the rim; the dome and edge profiles; the leg bend shape.
  - Colours from the drawing's parts table: black PPA body and plunger, tin-plated plate, silver legs. Matches LCSC's product photos by eye.
  - Check against a real switch when one arrives. JLC's own viewer still shows EasyEDA's model.
- **Plunger height** above the rim is H − 3.2: 1.1 (H 4.3), 1.3 (4.5), 1.8 (5.0), 2.3 (5.5); above the dome tops it is 0.55 less.
  Side by side: `pcb/render-switch-heights.png`, `pcb/render-switch-heights-side.png` (local only).
  Same family at JLC, all 260 gf, Extended (JLC API, 26 Nov 2026):

  | H | Part | C-number | Stock | USD at 200 | EasyEDA land |
  |---|---|---|---|---|---|
  | 4.3 | TSF002**B**04326A (100k cycles) | C2888833 | 375 | 0.036 (at 100) | not checked; listing omits "gull wing" |
  | 4.5 | TSF002A04526A | C2888709 | 1,808 | 0.026 | `SW-SMD_4P-...-LS15.1`: pads 2.54 × 1.4 at ±7.0 (16.5 across, matches BZCN's land); a different footprint from the board's |
  | 5.0 | TSF002A05026A (**on the board**) | C2888710 | 652 | 0.027 | `KEY-SMD_4P-...-LS15.0` |
  | 5.5 | TSF002A05526A (was on the board) | C2888711 | 369 | 0.026 | `KEY-SMD_4P-...-LS15.0` |
  | 5.0 | TSF002B05026A (100k cycles) | C2888837 | 966 | 0.037 (at 100) | `LS15.1`, as for C2888709 |

  C2888709's EasyEDA model is 4.5 mm tall but its body is about 3.6 mm, so it isn't BZCN's shape either.
- **Contact rating vs reliability:** the 50 mA 12 V rating is the most it may switch, not a reliability figure. Life (100,000 cycles here) is mechanical wear.
  Whether it registers every press depends on contact resistance (≤ 100 mΩ) and the minimum load: BZCN rate it down to 1 V 10 µA, and a 20–50 kΩ
  pull-up at 3 V passes 60–150 µA, comfortably above that.

## Footprints and models

**All EasyEDA** (easyeda2kicad, installed). KiCad's built-in libraries don't cover the switches or the holder, and boards don't
mix libraries. No hand-made footprints. **One hand-made 3D model**, the main switch (above), made on request because EasyEDA's is a different part.

## Power

```
CR2032 + ── QBAT drain ─┤ AO3401A ├─ source ── VCC ── U1, LED anodes
                          gate ── GND
JISP VCC ── VCC (direct)
CR2032 − ── GND
```

- **On the cell:** QBAT is fully on (gate 3 V below the source; still on at 2.2 V), so the drop is a few mV.
- **Reversed cell:** QBAT stays off and its body diode blocks. (A holder contact touching both the top and side of a reversed cell
  shorts it inside the holder; no circuit can prevent that.)
- **Programming: take the cell out first.** Programmer VCC reaches VCC through RPROG (47 Ω). The ISP holes sit right next to the holder as the reminder,
  and the silkscreen says so.
- **Sleep current:** 0.2 µA typical (328PB power-down, WDT off, 3 V, 25 °C; DS40001906C Table 33-3). 3.2 µA with the watchdog running.

## LED drive (5 V safe)

- **LEDs are driven by sinking:** anode to `LEDV`, cathode through its resistor to the pin; a low pin lights it. The LED current then returns
  through the chip's two GND pins rather than its single VCC pin.
- **Resistors (28 Nov 2026, the user's choice): 47 Ω per LED, 10 Ω shared (RLEDV, VCC to the anode rail), 47 Ω in the programmer's VCC line
  (RPROG).** Goal: as bright as practical on the cell with one seat lit (the normal case), nothing broken on 5 V programmer power. Firmware
  lights one seat at a time (software PWM, one continuous on-time per lit seat per frame), so these are the instantaneous currents.
  Model: LED Vf = 1.85 V + 12 Ω × I; pin 28 Ω at 3 V, 0–20 Ω at 5 V; MCU 3 mA; brightness ≈ 10.6 mcd per mA for a typical bin.

  | Supply | Per LED | Per pin (2 LEDs) | VCC | Brightness per LED |
  |---|---|---|---|---|
  | Cell, fresh (3.0 V, 10 Ω) | 7.2 mA | 14.5 mA | 2.83 V | 77 mcd |
  | Cell, half-used (3.0 V, 20 Ω) | 6.2 mA | 12.5 mA | 2.69 V | 66 mcd |
  | Cell, 2/3 used (2.95 V, 35 Ω) | 4.9 mA | 9.7 mA | 2.51 V | 52 mcd |
  | 3.3 V programmer, through RPROG | 5.9 mA | 11.7 mA | 2.61 V | 62 mcd |
  | 5 V programmer, through RPROG, pin 20 Ω | 14.1 mA | 28.3 mA | 3.53 V | 150 mcd |
  | 5 V programmer, through RPROG, pin 0 Ω (bound) | 17.4 mA | 34.8 mA | 3.22 V | 185 mcd |

  Limits: LED 25 mA DC, 40 mW (KT-0603R rev A.0); pin 40 mA absolute maximum (DS40001906C). The 5 V bound is 17.4 mA per LED (70% of
  its rating) and 34.8 mA per pin (87%). Was 270 Ω per LED, no shared or programmer resistor: 3.2 mA per LED, 34 mcd, on a fresh cell.
  Cell figures from FDK CR2032 DS_935: ~3.0 V open circuit; 10 mA and 50 mA × 15 s pulse curves give ~10 Ω fresh, ~20 Ω at
  half capacity, ~35 Ω at 160 mAh; ratings 4 mA continuous, 20 mA pulse.
- **Data lines from a 5 V programmer:** with an LED lit, VCC sits at 3.2–3.5 V behind RPROG while a 5 V programmer's idle data lines can
  sit at 5 V, so the ESD diodes conduct. 1 kΩ in each of SCK, MISO, MOSI (RSCK, RMISO, RMOSI) holds that to about 1.5 mA. RESET needs none
  for that: the pin has no clamp diode to VCC (so 12 V can still be applied, 13 V absolute maximum; DS40001906C, 33.1).
- **RESET series resistor (RRST2, 1 kΩ, 24 Dec 2026):** for ESD, since that pin lacks the diode. The 10 kΩ pull-up must stay on the header
  side: reset needs under 0.1 VCC (V_IL2), and a programmer pulling low through 1 kΩ against 10 kΩ on the chip side would leave about
  0.09 VCC before counting the internal pull-up. On the header side only the internal pull-up works against the 1 kΩ.
- **Digits "0" and "9" (LED0/LED9, one LED each, 100 Ω):** a single LED with its own resistor still shares RLEDV, the cell and the pin,
  so the same total current gives the same shared drop as a seat's pair. Double a seat LED's current (22 Ω) would be 13.7 mA on a fresh
  cell but 27–33 mA and up to 74 mW on 5 V, over the LED's 25 mA / 40 mW (KT-0603R rev A.0, sec. 4). 100 Ω: 7.0 / 6.4 / 5.4 mA on a
  fresh / half / 2/3-used cell (about one seat LED's brightness), 15.9–17.8 mA and at most 36.7 mW on 5 V.
- **PWM:** software, 5-bit, about 1 kHz on Timer 2 (firmware), one LED pin at a time. PWM sets the average only; it can't make anything brighter than 100%.
  The MCU's limits (40 mA per pin, 100 mA per VCC/GND pin, 100 mA per port group "under steady state") have no pulse rating, so
  they're treated as instantaneous.

## Pin map (as on the board and in the schematic, 27 Nov 2026)

Pins are swappable within a category: what's fixed is the category, not which seat gets which pin, so routing may still swap them.
Seat n always means SWn, LEDnA/B, RLnA/B and the silkscreen number n; only the nets to U1 move. Pin numbers are TQFP-32.

**Categories** overlap on purpose: a pin is in every category it could serve, as "good" or "possible but undesirable".
Overlaps are resolved first, then rotation, then swaps within a category for routing.
- **PWM (LEDs):** good: PD0 (30), PD1 (31), PD2 (32), PD3 (1), PD5 (9), PD6 (10), PB1 (13), PB2 (14), all on the 328PB.
  Possible: PB3/MOSI (15, OC2A), undesirable since it's a programming pin. 8 LEDs need 8, so the 8 good pins are forced and decide themselves.
  Timers: 0 (PD6, PD5), 1 (PB1, PB2), 2 (PD3), 3 (PD0, PD2), 4 (PD1). On the 328P, PD0–PD2 have no PWM.
- **Button (needs a pull-up and a pin-change interrupt to wake):** good: every I/O pin, since every one has both. That is all of PB, PC0–PC5
  and PD, and on the 328PB also PE2/PE3 (19, 22). Possible but undesirable: MOSI, MISO, SCK (shared with programming).
  Not usable: RESET (only as I/O with a fuse that disables programming), ADC6/ADC7 on the 328P (analog only: no pull-up, no wake),
  pins 3 and 6 (tied to GND/VCC so either chip fits).
- **Analog:** ADC0–ADC5 (PC0–PC5, 23–28), ADC6 (19), ADC7 (22). Nothing needs one: the battery is measured against the internal
  1.1 V reference, with no pin.
- **Programming:** MOSI (15), MISO (16), SCK (17), RESET (29), fixed.
- **Power:** VCC 4 and 6 (pin 6 is PE1 on the 328PB), GND 3, 5, 21 (pin 3 is PE0 on the 328PB), AVCC 18, AREF 20.

Resolving the overlaps is trivial here: the 8 PWM pins go to the LEDs, and the 9 buttons take any 9 of the 11 remaining good I/O pins
(PB0, PB6, PB7, PC0–PC5, PD4, PD7), leaving the programming pins alone.

**U1 rotation: unchanged.** On this footprint pins 1–8 run along U1's bottom edge, 9–16 up its right edge, 17–24 right to left along the
top, 25–32 down its left edge. That already suits the board: the right edge (9–14) plus the bottom-right corner (7, 8) hold 4 PWM and
4 button pins, matching seats 1–4 on the right; the left edge (25–32) plus the bottom-left corner (1) hold 4 PWM and 4 button pins for
seats 5–8 on the left; the top edge has PC0 right under the mode button and AVCC/AREF by their caps; the bottom edge has VCC/GND
towards CBULK and the holder. Rotating 180° would put the mode-button pins at the bottom, away from the button.

**Assignment:** nearest first, keeping each category's pins in the same top-to-bottom order as the seats they go to, so tracks
within a category don't cross.

| Seat | Position | LED | Button |
|---|---|---|---|
| 1 | top right | PB2 (14) | PB0 (12) |
| 2 | right, upper | PB1 (13) | PC1 (24) |
| 3 | right, lower | PD6 (10) | PB7 (8) |
| 4 | bottom right | PD5 (9) | PB6 (7) |
| 5 | bottom left | PD3 (1) | PC5 (28) |
| 6 | left, lower | PD2 (32) | PC4 (27) |
| 7 | left, upper | PD1 (31) | PC3 (26) |
| 8 | top left | PD0 (30) | PC2 (25) |

- **Mode button:** PC0 (23). **Aux button (SWAUX):** PB5/SCK (17), through nothing on the MCU side; RSCK sits between it and the ISP
  hole, so a press while programming only loads the programmer's SCK with 1 kΩ. PB3/PB4 stay free (the 328PB's USART1 for debugging).
- **Digit LEDs:** "0" on PD7 (11), "9" on PD4 (2): all 10 LED pins are on ports B and D (seat 2's button moved from PD7 to PC1 for this).
- **ISP:** PB3 MOSI (15), PB4 MISO (16), PB5 SCK (17), PC6 RESET (29).
- **Skull touch:** pad on PE2/ADC6 (19, net `TOUCH`), guard ring on PE3/ADC7 (22, net `GUARD`); see below. No I/O pin is left spare
  except PB3/PB4. On the 328PB they are PE2/PE3
  (full I/O with pull-up and wake); on the 328P analog input only (no digital in or out, no pull-up).
- **Firmware (decided):** the LEDs use software PWM on Timer 2 (about 1 kHz, one pin at a time) on both chips, so the hardware PWM pins
  aren't relied on and Timer 0 stays with Arduino's millis(). The clock is 4 MHz. See [`firmware/README.md`](firmware/README.md).
- **Wake:** every I/O pin has a pin-change interrupt, so any button wakes it.
- **Battery level:** the internal 1.1 V reference against AVCC; no pin needed.
- **Nets on the board:** each seat's LED pin drives `LEDn`, which feeds two 47 Ω resistors to the two LED cathodes (`LEDnA_K` outside, `LEDnB_K` inside);
  LED anodes are on `LEDV` (RLEDV from `VCC`). JISP pin 2 is `VPROG` (RPROG to `VCC`); pins 4–6 are `ISP_SCK`, `ISP_MISO`, `ISP_MOSI` (1 kΩ each to `SCK`, `MISO`, `MOSI`). Switch pads 1–2 are `BTNn`, pads 3–4 `GND`.

## Skull touch button (24 Dec 2026)

The small skull on the top is a touch pad, read only while awake. What it does is undecided; the firmware doesn't read it yet.
- **Copper:** `TSKULL`, a HAND-MADE footprint (`HANDMADE_SKULL_TOUCH`) made by `pcb/tools/skull_touch.py` from the skull's own silkscreen,
  smoothed: a 0.3 mm guard ring whose outer edge is the silk's edge (so the pour's clearance outlines the skull), then a 0.3 mm gap, then a
  solid pad 8.2 × 10.3 mm, all under the mask and silk. The ring opens at the upper right, where the pad's track comes in. The bottom
  pour stays solid behind it (1.6 mm away, only a few pF).
- **RTCH, RGRD** (1 kΩ each, for ESD) sit below seat 2's switch, partway along the tracks. Fingers can still touch the resistors'
  other ends and U1 itself, as with every part on this caseless board, so they're a help, not full protection.
- **Tracks to U1** (routed by hand, 24 Dec): `TOUCH` and `GUARD` run side by side nearly all the way. The only other signal
  within 0.75 mm of the touch track is LED0, for about 1 mm.
- **Reading it:** charge the pad high, set the ADC's sample capacitor to 0 V through the internal GND input, then switch the ADC to the pad;
  take readings between LED PWM edges. Not tested on hardware.

## Sleep and pocket behaviour

- **Normally asleep.** Any button press wakes it and that same press counts: holding a finger down starts the picker straight away.
- **A stuck button** (pressed in a pocket) would draw 60–150 µA through its internal pull-up (RPU 20–50 kΩ at 3 V), flattening the cell in months.
  So if one button stays down alone for about a minute with nothing else happening, the firmware drops that pin's pull-up, ignores it, and
  goes back to sleep, waking every 8 s or so on the watchdog (about 3.2 µA) to see whether it's been released. No separate pocket mode needed.

## General layout (as on the first board)

- **Board:** **53 × 82 mm**, 3 mm corner radius, so it fits a 54 × 85.6 mm card slot. 2-layer, 1.6 mm, purple (chosen; same price as green). The board's stackup is set to purple so KiCad's 3D view matches.
  JLC lists purple as a standard colour with no extra fee on most 2-layer orders ([JLC blog](https://jlcpcb.com/blog/pcb-solder-mask-colors-performance),
  [capabilities](https://jlcpcb.com/capabilities/Capabilities)); confirm in the dry-run quote.
- **Buttons:** 4 down each long side, symmetric, the outer ones in the corners. Rows at 6.5, 29.5, 52.5, 75.5 mm from the top.
  - **Corner switches** sit 3 mm further in than the middle ones (centres 11.9 mm from the long edges), pads left and right.
  - **Middle switches** are turned 90° (pads top and bottom) so their wide land clears the cell holder.
- **LEDs:** one outside each button (towards its player, next to the seat number) and one inside (towards the middle, where
  players across the board can see it), clear of the switch legs. Placed by hand in KiCad; the right side mirrors the left.
- **Numbers:** 1–8 in bold silkscreen, 4–5 mm tall at the long edges next to each seat's outer LED, reading from that side.
  **Clockwise from the top right:** right column top to bottom 1–4, left column bottom to top 5–8 (most games pass clockwise).
- **Game legend:** the game each seat picks from the MODE menu, 1 mm text in the edge strip beside its button, read from that side:
  1 PICKER, 2 DICE, 3 TURNS, 4 QUIZ, 5 REACT, 6 POTATO, 7 MOLES, 8 SIMON. LAST by the 9 button (SWAUX) mirrors MODE.
- **Dice legend:** between each switch's legs, next to its number: 1 D10, 2 D2, 3 D20, 4 D4, 5 D12, 6 D6, 7 D100, 8 D8 (D20 has triangle faces, D12 pentagons).
- **No reference designators on the silkscreen** (all hidden); "Remove cell to program" either side of the holder's bottom contact.
- **Middle strip**, top to bottom: hole H1, U1 with its capacitors and, either side of it, the two digit LEDs with their buttons (AUX with
  the "9" on the left, MODE with the "0" on the right), the cell holder (centred on the board) with a 20 mm silkscreen circle
  showing the cell, the ISP holes (labels above), the small logo, hole H2.
- **Resistors:** each seat's pair side by side, lined up to take the track from the MCU.
- **Branding:** the Exiles Gaming Club skull ([`art/exiles-logo-hires.jpg`](art/exiles-logo-hires.jpg)) in silkscreen, placed by
  `tools/silk_logo.py`: 48 mm tall on the back with the club name cut out of the skull (purple mask shows through); 12.6 mm tall
  on top (skull only; the text is too fine).
- **Bottom:** flat. No parts, the big logo; tentacles from the same art in the bottom corners (styles being tried, see Open).
  Positions for 4 stick-on feet to be marked.

## KiCad files ([`pcb/`](pcb))
- `picker-box.kicad_pcb`: the board. Made by `tools/build_board.py` as a starting point; **the board file is now the source** (edited in KiCad since 26 Nov 2026). The build script no longer matches it.
- `lib/`: EasyEDA footprints and symbols (`PickerBox`). The 3D models aren't in git (unclear redistribution terms): run `tools/fetch_parts.py` to fetch them.
- `picker-box.kicad_sch`: the schematic, **now the netlist source**. Started by `tools/make_schematic.py` from the board's nets: one symbol
  per footprint, a net label on every pin (no wires), one row per seat. `kicad-cli pcb drc --schematic-parity` reports 0 footprint errors.
  ERC lists pin-type warnings only: EasyEDA's symbols mark most pins "unspecified". PDF: [`pcb/picker-box-schematic.pdf`](pcb/picker-box-schematic.pdf).
  From here on change nets in the schematic and use Update PCB from Schematic.
- **Footprint names and rotations (25 Dec 2026):** U1's and QBAT's footprints are named `LCSC_C14877_TQFP-32_…` and `LCSC_C15127_SOT-23_…`.
  Under their EasyEDA names the Fabrication Toolkit turned them 270° and 180° in `positions.csv` (the 29 Nov and 24 Dec exports were
  wrong). The right rotation is always the board's own; check each export with the KiCad skill's `check_rotations.py`.
  Proof, from JLC's viewer in the 26 Nov dry run (U1 already as the 328PB, C132230): sent 270°, it drew U1's pin 1 at the top of the left
  column, so at 0° pin 1 is at the left end of the bottom row, as on this board. QBAT, sent 180°, had pin 1 top left, so at 0° it is
  bottom right, as here. The LARP board has the same FET, also exported at the board's rotation.
- **Routing:** started with `tools/autoroute.py` (my own grid router, run with KiCad's Python; it wipes all tracks, vias and
  zones first, so only for starting over), then tidied by hand in KiCad. 0.25 mm signal tracks, 0.3 mm VCC/VBAT/GND, 0.2 mm
  clearance, 0.6/0.3 mm vias, 0.5 mm to the edge, copper kept 3 mm from the mounting-hole centres. GND is a pour on both sides.
  Vias through the back logo's silk cost the router extra (a ban left nets unroutable).
  - The switch footprints declare pads 1-2 and 3-4 as jumper pad groups (joined inside the switch), so GND may pass through a
    switch (SW1 pad 3 carries CAVCC/CAREF's GND that way).
- **Courtyards (28 Nov 2026, `tools/courtyard.py`, board and library):** EasyEDA's body outline moved to F.Fab; each courtyard is
  the union of pads and body grown by 0.2 mm (TQFP 0.3, header 0.5), so courtyards touch at JLC's minimum spacing
  (chip-chip 0.4, QFP-chip 0.5). Not covered: QFP-SOT needs 1.0 mm (no SOT near U1). Tested: 0.30 mm chip-chip and 0.45 mm
  chip-QFP both flag.
  - Copper picture: `pcb/route-copper.png` (local only), drawn by `tools/plot_copper.py`. Red/orange = top,
    blue/cyan = bottom, orange = VCC, pink = VBAT, white dots = vias.
- **DRC** (`kicad-cli pcb drc --schematic-parity`): keep it at 0 errors, 0 unconnected and 0 parity issues.
- **Renders:** the main switches use the hand-made model; everything else is EasyEDA's.

## Open
1. 328P or 328PB: the board now defaults to the 328PB (C132230, 29 Nov); either fits with no KiCad change.
2. **Tentacles on the back:** test versions of several layer styles are on the board (see the board's tentacle groups);
   pick one and delete the rest before ordering. Not done, optional: shift the corner numbers 1, 4, 5 and 8 together if any
   crowd their LED; move the seat 2 and 7 resistor pairs up so the far LED's track doesn't double back.
   **Clean-up list (29 Nov, maybe; the board may be ordered as it is):** copper edge revealed where silk was removed in the
   top-right; silk dots inside top-right and bottom-right suckers; vias in the art for forced copper; vias in the top-right
   tentacle (BTN7 at 107.1/108.5, 119.1 and the MISO track touch its GND outline copper: move them off, the art isn't cut
   round them).
3. Programmer: an ESP32-C6 the user already has, wired on a breadboard to the ISP holes at 3.3 V (cell out). Either as a USB ISP bridge, or
   storing the image and flashing it itself (handy for updates on site). Framework: see 4.
   **When the boards arrive** (27 Nov 2026 plan): try an existing ESP32 project before writing one. None was found tested
   on the C6, so expect small pin or SPI changes.
   - First choice: [OTA_update_AVR_using_ESP32](https://github.com/laukik-hase/OTA_update_AVR_using_ESP32), if it's simple
     to use. It flashes from an image stored on the ESP32 and takes `.bin` (convert ours, or adapt it). It assumes a level
     shifter for 5 V targets; we don't need one, since everything is 3.3 V. Remote updates are a bonus, not a need.
   - Bridges for avrdude, as alternatives: [ESPAVRISP](https://github.com/tab4moji/ESPAVRISP),
     [esp_avr_programmer](https://github.com/supperbo/esp_avr_programmer) (the ESP8266 AVR ISP library, ported).
   - If none of them works, write one: ISP for the 328P/PB is well-trodden ground. (An earlier ATtiny10 programmer from
     scratch hit TPI's need for 5 V to program; ISP on the 328 works at 3.3 V.)
   - Either way: first flash with a slow ISP clock (about 100 kHz or less), since a new chip runs at 1 MHz.
4. **Firmware framework (decided 27 Nov 2026):** Arduino core (MiniCore, which covers both the 328P and the 328PB) built with
   PlatformIO in VS Code, not the Arduino IDE. Sleep is done directly with avr-libc (`avr/sleep.h`, pin-change wake), which works
   fine alongside the Arduino core. If the Arduino core ever gets in the way of sleeping properly, drop to plain avr-gcc.
   - Baseline mode (must work hundreds of times and survive years on a shelf): wake on a press, pick once at least two buttons
     are held, 3 s after the last press (like the web version), then sleep after a short while.
   - Other games (e.g. Simon) may run at full power, but sleep when the game ends or after about 10 min idle.
   - **First version written** in [`firmware/`](firmware) (27 Nov 2026): the turn picker (always the mode on wake), MODE for Simon,
     power-down sleep with the stuck-button handling above. Builds for both chips; not yet run on hardware.
5. **JLC dry run:** done 26 Nov; it showed the BOM goes through Economic PCBA (a few Extended parts, all simple ones). The
   ordering flow only checks the BOM and part placement against footprints, never the copper; parts it misses can be
   added after the boards ship. Not repeated.
