// Dice: press a die (the legend by the switches): 1 D10, 2 D2, 3 D20, 4 D4, 5 D12, 6 D6, 7 D100, 8 D8.
// The lights run, then the result shows digit by digit, again and again until the next press (or for about half a minute).
#include <Arduino.h>
#include "buttons.h"
#include "games.h"
#include "leds.h"

static const uint8_t SIDES[SEATS] = {10, 2, 20, 4, 12, 6, 100, 8};

void dice_run() {
    for (;;) {
        light_seats(SEAT_BITS, 3);
        uint8_t p = 0;
        while (!p) {
            if (tick())
                return;
            uint8_t was = pressed();
            p = seat_presses();
            if (was && !p)
                light_seats(SEAT_BITS, 3);   // after LAST
        }
        do {
            uint8_t die = __builtin_ctz(p);
            for (uint8_t i = 0; i < 9; i++) {
                light(rng_below(SEATS), 9);
                if (wait(40 + 8 * i))
                    return;
            }
            leds_clear();
            if (wait(250))
                return;
            take_presses();
            uint8_t roll = rng_below(SIDES[die]) + 1;
            last_result[DICE] = roll;
            show_number(roll, 12);
            if (leaving())
                return;
            p = seat_presses();              // 0 when it has shown long enough (or LAST was pressed)
        } while (p);
    }
}
