// Software PWM for the 10 LED pins (8 seats, digits 9 and 0), one lit at a time, about 1 kHz, on Timer 2.
#pragma once
#include <stdint.h>
#include "board.h"

extern uint8_t led[LEDS];   // duty per LED pin, 0 (off) to 31 (full); index DIGIT9 / DIGIT0 for the digits

void leds_start();       // Timer 2 on
void leds_stop();        // Timer 2 off, every LED off (for sleep)
void leds_show();        // publish led[] (takes effect at the next PWM frame, within 1 ms)
void leds_clear();       // all off, published
enum Dim : uint8_t { NORMAL, REST, DIMMED, BLANK };   // full, about a third, a tenth, off
extern uint8_t leds_dim; // applied to every LED by leds_show()
static inline uint8_t dimmed(uint8_t duty) {
    return leds_dim == NORMAL || !duty ? duty : leds_dim == BLANK ? 0 : leds_dim == REST ? (duty + 2) / 3 : (duty + 9) / 10;
}
uint8_t gamma16(uint8_t level);   // perceived brightness 0..15 to duty 0..31

// How long an LED pin is on in each frame, in counts of 125: 4 per duty step, or, when the lit pins together would need more
// than the frame, its share of it (at least one).
static const uint8_t FRAME = 125;
static inline uint8_t on_time(uint8_t duty, uint16_t sum) {
    if (!duty)
        return 0;
    uint8_t t = sum * 4 < FRAME ? duty * 4 : (uint16_t)duty * (FRAME - 1) / sum;
    return t ? t : 1;
}
