// Reaction: press any seat to start a round. A lap of lights, then the 9 and the 0 glow: get ready. After a random 2 to 6 s
// every seat lights; the first press wins: that seat flashes, then its time shows in milliseconds. A press before the lights
// is out for the round (that seat glows). If nobody presses, every seat blinks once.
#include <Arduino.h>
#include "buttons.h"
#include "games.h"
#include "leds.h"

static const uint16_t TIMEOUT_MS = 3000;
static const uint8_t LATENCY_MS = 14;   // from the contact closing to the debounced press: 0-4 ms to the poll that
                                        // sees it, then 3 more polls of 4 ms

void react_run() {
    if (wait_start() < 0)
        return;
    spin(9, 60);
    take_presses();
    uint8_t out = 0;
    uint16_t delay_ms = 2000 + rng16() % 4000;
    uint32_t t0 = millis();
    while (millis() - t0 < delay_ms) {
        if (tick())
            return;
        out |= take_presses() & SEAT_BITS;
        light_ready();
        for (uint8_t s = 0; s < SEATS; s++)
            led[s] = (out >> s) & 1 ? 4 : 0;
        leds_show();
    }
    stir();
    fresh();
    light_seats(~out, 15);
    t0 = millis();
    uint8_t p = 0;
    while (!p) {
        if (tick())
            return;
        p = take_presses() & SEAT_BITS & ~out;
        if (millis() - t0 >= TIMEOUT_MS) {
            leds_clear();
            if (!wait(300))
                flash_seats(SEAT_BITS, 1);
            return;                     // nobody: back to waiting for a start
        }
    }
    uint32_t e = millis() - t0;
    uint16_t ms = e > LATENCY_MS ? e - LATENCY_MS : 1;
    if (__builtin_popcount(p) > 1) {    // same poll: a tie, decided at random
        uint8_t s;
        do
            s = rng_below(SEATS);
        while (!((p >> s) & 1));
        p = 1 << s;
    }
    set_result(REACT, ms);
    bool record = new_best(REACT, ms);
    if (flash_seats(p, 6))
        return;
    if (record)
        spin(12, 40);
    take_presses();
    show_number(ms, 2);
    take_presses();
}
