// Picker box: wakes on any button in the turn picker; MODE + a seat switches game; it sleeps when left alone.
// After waking, LAST brings back the game it went to sleep in, until there is a new pick or another game is started.
#include <Arduino.h>
#include "board.h"
#include "buttons.h"
#include "games.h"
#include "leds.h"
#include "power.h"

#ifdef TOUCH_TUNE
void touch_tune();
#endif

static void (*const RUN[])() = {picker_run, dice_run, turns_run, quiz_run, react_run, potato_run, moles_run, simon_run};

void setup() {
    board_init();
    buttons_reset(0);
    leds_start();
#ifdef TOUCH_TUNE
    touch_tune();            // never returns
#endif
    spin(12, 80);            // on power-up (cell in): one lap, then the digits, which also checks every LED
    light(DIGIT9, 15);
    wait_ms(250);
    light(DIGIT0, 15);
    wait_ms(250);
    leds_clear();
}

void loop() {
    next_game = game;        // unless something asks for another
    ui_begin();
    if (resumed)
        show_result();
    RUN[game]();
    leds_clear();
    resumed = false;
    if (next_game == SLEEP) {
        if (game != PICKER)
            slept_in = game;
        power_sleep();       // returns on a press, which then counts in the picker
        next_game = PICKER;
    } else if (game == PICKER && next_game == slept_in && next_game != PICKER) {
        resumed = true;
    }
    if (next_game != PICKER)
        slept_in = PICKER;   // something else is being played
    game = next_game;
}
