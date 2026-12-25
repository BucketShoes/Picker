// Quiz buzzer: the 9 and the 0 glow while it's armed. The first press wins and locks out the rest. It re-arms after 5 s, or when MODE is tapped.
// Presses that land in the same 4 ms poll count as a tie, decided at random.
#include <Arduino.h>
#include "buttons.h"
#include "games.h"
#include "leds.h"

static const uint16_t LOCK_MS = 5000;

void quiz_run() {
    for (;;) {
        light_ready();
        if (tick())
            return;
        uint8_t p = seat_presses();
        if (!p)
            continue;
        uint8_t s;
        do
            s = rng_below(SEATS);
        while (!((p >> s) & 1));
        set_result(QUIZ, s + 1);
        uint32_t t0 = millis(), e;
        while ((e = millis() - t0) < LOCK_MS) {
            light(s, e < 1500 && (e / 100) % 2 ? 4 : 15);
            if (tick())
                return;
        }
        take_presses();
    }
}
