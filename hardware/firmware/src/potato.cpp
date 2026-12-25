// Hot potato: tap in, then one seat holds the light; pressing it passes it clockwise. After a hidden 10 to 30 s
// whoever has it loses. Any press starts another round with the same players; tap MODE to change them.
#include <Arduino.h>
#include "buttons.h"
#include "games.h"
#include "leds.h"

void potato_run() {
    uint8_t players;
    if (join(players))
        return;
    uint8_t cur = rng_below(SEATS);
    cur = next_clockwise(cur, players);
    for (;;) {
        stir();
        uint16_t fuse = 10000 + rng16() % 20000;
        uint32_t t0 = millis();
        take_presses();
        while (millis() - t0 < fuse) {
            light(cur, 15);
            if (tick())
                return;
            if ((take_presses() >> cur) & 1)
                cur = next_clockwise(cur, players);
        }
        set_result(POTATO, cur + 1);
        fresh();
        if (flash_seats(SEAT_BITS, 3) || flash_seats(1 << cur, 10))
            return;
        take_presses();
        if (wait_start() < 0)
            return;
        if (wait(500))
            return;
    }
}
