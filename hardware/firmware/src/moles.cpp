// Whack-a-mole: press the lit seat before it goes out. Each hit scores one and the next stays lit a little less long;
// a wrong seat or a missed one costs one of 3 lives. Then the score shows, after a lap of lights if it's a new best.
#include <Arduino.h>
#include "buttons.h"
#include "games.h"
#include "leds.h"

static const uint16_t FIRST_MS = 1300, SHORTEST_MS = 380;

void moles_run() {
    if (wait_start() < 0)
        return;
    spin(9, 60);
    uint16_t score = 0, window = FIRST_MS;
    uint8_t lives = 3, s = rng_below(SEATS);
    while (lives) {
        if (wait(250 + rng16() % 500))
            return;
        s = (s + 1 + rng_below(SEATS - 1)) % SEATS;   // never the same one twice running
        fresh();
        light(s, 15);
        take_presses();
        uint32_t t0 = millis();
        uint8_t p = 0;
        while (!p && millis() - t0 < window) {
            if (tick())
                return;
            p = take_presses() & SEAT_BITS;
        }
        leds_clear();
        if ((p >> s) & 1) {
            score++;
            window = window * 31UL / 32;
            if (window < SHORTEST_MS)
                window = SHORTEST_MS;
        } else {
            lives--;
            if (flash_seats(SEAT_BITS, 1))
                return;
        }
    }
    set_result(MOLES, score);
    if (wait(400))
        return;
    if (score && new_best(MOLES, score))
        spin(12, 40);
    take_presses();
    show_number(score, 3);
    take_presses();
}
