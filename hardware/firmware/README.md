# Picker box firmware

Arduino (MiniCore) under PlatformIO, for the ATmega328PB or 328P on the picker board (`../pcb`). Sleep is done directly
with avr-libc. Design and pin map: [`../design.md`](../design.md).

```
pio run            # 328PB (default)
pio run -e 328p    # 328P
```

## What it does

- **Asleep** until any button is pressed (power-down, about 0.2 µA). The press that wakes it counts.
- **Turn picker**, always the mode it wakes in. Everyone holds their button; held seats glow. Once at least 2 are held,
  they breathe faster for 3 s; any press or release restarts the 3 s. Then a light runs round the held seats, slows, and
  stops on one. That seat flashes until everyone lets go (at least 10 s). Then a new round can start, or after 5 s with
  nothing held it sleeps.
- **Choosing a game:** hold MODE (every seat glows, the current game brighter) and press a seat, as printed on the board.
  A short tap on MODE starts the current game again; holding it without choosing changes nothing.
- **LAST** (by the 9) shows the current game's result as digits: the last one for the picker, dice, quiz and hot potato, the
  best one for reaction, whack-a-mole and Simon. One faint blink means there isn't one yet. It works between rounds, not in the
  middle of one. Best results are in EEPROM; the rest last until the cell comes out.
- **Numbers** light digit by digit (seats 1-8, and the 9 and 0), then a blank, and repeat: 17 is 1, 7, blank.

| Seat | Game | How it plays |
|---|---|---|
| 1 | Picker | As above |
| 2 | Dice | Press a die: 1 D10, 2 D2, 3 D20, 4 D4, 5 D12, 6 D6, 7 D100, 8 D8. The result repeats until the next press |
| 3 | Turns | Tap in (3 s after the last tap it starts with a random player). The current player's seat glows; pressing it passes clockwise. Another player pressing theirs takes the turn. The players and the turn are kept while asleep or in another game; tap MODE for new players |
| 4 | Quiz | The first press wins and locks out the rest for 5 s |
| 5 | React | Press to start; after a lap of lights, the 9 and the 0 glow for 2-6 s, then every seat lights and the first press wins. Then its time in ms. Pressing early puts that seat out |
| 6 | Potato | Tap in; press to pass the light clockwise. Whoever has it after a hidden 10-30 s loses |
| 7 | Moles | Press the lit seat before it goes out; it gets faster. 3 lives |
| 8 | Simon | Repeat the sequence, one longer each round, 5 s per press. The score is the rounds completed |

- **Left alone:** the picker sleeps as above. Other games dim after 9 minutes without a press, flash at normal brightness at 9:45
  and go off at 10:00. Turns dims at 10 minutes, flashes at 29 and goes off at 30. A press while dim or flashing only brings
  the lights back; the game doesn't see it.
- **Waking** always starts the picker, and LAST there shows the last pick.
- **Brightness:** one LED pin at full takes about 14 mA from the cell, so full brightness lasts 10 s after a press or something new
  (a result, the next turn, a mole), then drops to about a third. Waiting to start is one dim light going round; the 9 and the 0
  glowing means armed (Quiz, React). The levels are in `leds.h` (`dimmed()`) and `games.h`, to be tuned on a real board.
- **Power-up** (cell in): one lap of the seats, then the 9 and the 0, which also checks every LED.
- **Stuck button** (in a pocket): one button held alone for a minute sends it to sleep with that button driven low
  (no pull-up current) and ignored, and the watchdog looks every 8 s (about 3 µA) until it is released. Any button
  still held when it goes to sleep is treated the same way.

## How

- **Clock:** 4 MHz, the internal 8 MHz RC divided by 2 at start-up (`board.cpp`), so the factory fuses work as they
  are (CKDIV8 makes it 1 MHz only until the code runs). 4 MHz is in spec down to 1.8 V.
- **LEDs:** software PWM on Timer 2, about 1 kHz, the same on both chips, so the 328PB's extra timers aren't needed.
  One LED pin at a time: each frame gives every lit pin one continuous on-time, one after another, so only one seat's
  pair (or one digit) ever draws current. Duty 0-31 per pin (`led[]`: seats 0-7, then `DIGIT9` and `DIGIT0`;
  `gamma16()` for even brightness steps). One pin at full is on for 124 of every 125 counts; when the lit pins add up to
  more than a frame, they're all scaled down together, so with n seats lit at full each gets 1/n.
- **Buttons:** polled every 4 ms, each debounced on its own over 4 samples (12-16 ms), so who was first is right to 4 ms.
  Closer than that is a tie, decided at random. Arduino's `millis()` runs as usual (Timer 0).
- **Skull touch pad** (`touch.cpp`, 328PB only): charge sharing with the ADC, read between LED edges, with the guard ring
  driven. The games don't use it yet; what it does isn't decided. Its thresholds are guesses until it has
  been tried on a board: `pio run -e touchtune` builds a separate program that prints the readings on the MOSI hole.
- **Structure:** a game is a function that runs until `tick()` says to stop (`games.h`); `ui.cpp` has the menu, digits, LAST and
  tapping in.
- **Randomness:** the exact time (`micros()`) of every button change is stirred into the generator, and before each roll or pick
  everything stored: every game's last result, the best scores and the time (`stir()`).
- **Pins:** all in `board.h`. If routing swaps pins within a category, only those tables change.

## Flashing

Over ISP (the JISP holes: GND VCC RST SCK MISO MOSI), cell out. The programmer (an ESP32-C6) isn't set up yet, so
`upload_protocol` isn't set. A factory-fresh chip runs at 1 MHz, so the first flash needs a slow ISP clock (avrdude `-B 8`
or slower). Fuses don't need changing (brown-out detection is off from the factory); `pio run -t fuses` writes MiniCore's
equivalent set.

## Trying it without a board

`sim/sim.cpp` runs the real game, menu and debounce code on a PC with scripted players, and checks the results (dice and picker
fairness, reaction times, scores, sleeping). Not covered: LED PWM, power-down sleep and the touch pad.
Nothing here has run on a real board yet. From this folder, with g++ in a bash shell:

```
g++ -std=c++17 -O2 -I sim/shim -I src sim/sim.cpp src/{main,ui,scores,buttons,picker,dice,turns,quiz,react,potato,moles,simon}.cpp -o .pio/sim && .pio/sim
```

## In the browser

`web/build.py` compiles the same game code to WebAssembly (`docs/games.js`), and the site's front page runs it on the
rendered board. Run it again after changing a game. `web/web.cpp` stands in for the hardware; best scores go in the browser's
storage. It needs Emscripten (how to get it is at the top of `build.py`).

## Ideas

- Low-battery warning: measure VCC against the internal 1.1 V reference on wake, blink if under about 2.4 V.
- Something for the skull to do.
