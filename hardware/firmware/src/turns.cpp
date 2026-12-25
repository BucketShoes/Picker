// Turn tracker: tap in, then the current player's seat glows; pressing it passes to the next player clockwise. Any other
// player pressing their own takes the turn (to fix a mistake). Tap MODE to set up the players again.
// Left alone it dims, flashes and sleeps; bringing it back with LAST carries on with the same player.
#include <Arduino.h>
#include "buttons.h"
#include "games.h"
#include "leds.h"

void turns_run() {
    static uint8_t players, cur;
    if (!resumed || !players) {
        last_result[TURNS] = NONE;
        uint8_t p;
        players = 0;
        if (join(p))
            return;
        players = p;
        cur = next_clockwise(SEATS - 1, players);
        for (uint8_t i = rng_below(__builtin_popcount(players)); i; i--)   // a random player starts
            cur = next_clockwise(cur, players);
    }
    ui_begin(IDLE_TURNS);
    for (;;) {
        last_result[TURNS] = cur + 1;
        light(cur, 15);
        if (tick())
            return;
        uint8_t p = seat_presses() & players;
        if (!p)
            continue;
        cur = (p >> cur) & 1 ? next_clockwise(cur, players) : __builtin_ctz(p);
    }
}
