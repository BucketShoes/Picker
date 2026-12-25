// Turn tracker: tap in, then the current player's seat glows; pressing it passes to the next player clockwise. Any other
// player pressing their own takes the turn (to fix a mistake). Tap MODE to set up the players again.
// The players and the turn are kept, also asleep or while other games are played: choosing Turns again carries on.
#include <Arduino.h>
#include "buttons.h"
#include "games.h"
#include "leds.h"

void turns_run() {
    static uint8_t players, cur;
    if (restart || !players) {
        restart = false;
        uint8_t p;
        if (join(p))
            return;
        players = p;
        cur = next_clockwise(SEATS - 1, players);
        for (uint8_t i = rng_below(__builtin_popcount(players)); i; i--)   // a random player starts
            cur = next_clockwise(cur, players);
    }
    ui_begin(IDLE_TURNS);
    for (;;) {
        light(cur, 15);
        if (tick())
            return;
        uint8_t p = take_presses() & players;   // LAST has nothing to add here
        if (!p)
            continue;
        cur = (p >> cur) & 1 ? next_clockwise(cur, players) : __builtin_ctz(p);
    }
}
