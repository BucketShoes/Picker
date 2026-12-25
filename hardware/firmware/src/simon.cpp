// Simon on the 8 seats: the board plays a sequence, the table repeats it (anyone can press), one step longer each round.
// A wrong press or 5 s without one ends it: everything flashes, the right seat flashes, then the score shows (rounds
// completed), after a lap of lights if it's a new best.
#include <Arduino.h>
#include "buttons.h"
#include "games.h"
#include "leds.h"

static const uint16_t INPUT_TIMEOUT_MS = 5000;
static const uint8_t MAX_LEN = 99;

static void game_over(uint8_t score) {
    set_result(SIMON, score);
    if (wait(400))
        return;
    if (score && new_best(SIMON, score))
        spin(12, 40);
    take_presses();
    show_number(score, 3);
    take_presses();
}

void simon_run() {
    static uint8_t seq[MAX_LEN];
    uint8_t len = 0;
    if (wait_start() < 0)
        return;
    spin(10, 50);
    if (wait(500))
        return;

    while (len < MAX_LEN) {
        seq[len++] = rng_below(SEATS);
        fresh();
        uint16_t on = len < 20 ? 480 - 14 * len : 200;   // speeds up as it gets longer
        for (uint8_t i = 0; i < len; i++) {
            light(seq[i], 14);
            if (wait(on))
                return;
            leds_clear();
            if (wait(on / 3))
                return;
        }
        take_presses();
        for (uint8_t i = 0; i < len; i++) {
            uint8_t p = 0;
            uint32_t t0 = millis();
            while (!p && millis() - t0 < INPUT_TIMEOUT_MS) {
                if (tick())
                    return;
                p = take_presses() & SEAT_BITS;
            }
            uint8_t s = p ? __builtin_ctz(p) : SEATS;
            if (s != seq[i]) {
                if (flash_seats(SEAT_BITS, 3) || flash_seats(1 << seq[i], 3))
                    return;
                game_over(len - 1);
                return;
            }
            light(s, 14);                   // lit while held (at least 150 ms, at most 1 s)
            t0 = millis();
            while (millis() - t0 < 1000 && ((held() >> s) & 1 || millis() - t0 < 150))
                if (tick())
                    return;
            leds_clear();
        }
        if (wait(700))
            return;
    }
    for (uint8_t i = 0; i < 3; i++)         // all the way
        spin(15, 40);
    game_over(len);
}
