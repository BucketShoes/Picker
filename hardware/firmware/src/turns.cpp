// Turn tracker: tap in, then the current player's seat glows; pressing it passes to the next player clockwise. Any other
// player pressing their own takes the turn (to fix a mistake). Tap MODE to set up the players again.
#include <Arduino.h>
#include "buttons.h"
#include "games.h"
#include "leds.h"

static const uint32_t LONG_TURN_MS = 3600000;   // turns can be long: an hour without a press before it sleeps
static const uint16_t BRIGHT_MS = 10000;        // then the glow drops, to spare the cell

void turns_run() {
    uint8_t players;
    if (join(players))
        return;
    uint8_t cur = SEATS - 1;
    cur = next_clockwise(cur, players);
    for (uint8_t i = rng_below(__builtin_popcount(players)); i; i--)   // a random player starts
        cur = next_clockwise(cur, players);
    ui_begin(LONG_TURN_MS);
    uint32_t since = millis();
    for (;;) {
        last_result[TURNS] = cur + 1;
        light(cur, millis() - since < BRIGHT_MS ? 15 : 8);
        if (tick())
            return;
        uint8_t p = seat_presses() & players;
        if (!p)
            continue;
        cur = (p >> cur) & 1 ? next_clockwise(cur, players) : __builtin_ctz(p);
        since = millis();
    }
}
