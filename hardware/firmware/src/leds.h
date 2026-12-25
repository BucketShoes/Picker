// Software PWM for the 10 LED pins (8 seats, digits 9 and 0), one lit at a time, about 1 kHz, on Timer 2.
#pragma once
#include <stdint.h>
#include "board.h"

extern uint8_t led[LEDS];   // duty per LED pin, 0 (off) to 31 (full); index DIGIT9 / DIGIT0 for the digits

void leds_start();       // Timer 2 on
void leds_stop();        // Timer 2 off, every LED off (for sleep)
void leds_show();        // publish led[] (takes effect at the next PWM frame, within 1 ms)
void leds_clear();       // all off, published
enum Dim : uint8_t { NORMAL, DIMMED, BLANK };
extern uint8_t leds_dim; // applied to every LED by leds_show()
static inline uint8_t dimmed(uint8_t duty) { return leds_dim == NORMAL || !duty ? duty : leds_dim == BLANK ? 0 : (duty + 5) / 6; }
uint8_t gamma16(uint8_t level);   // perceived brightness 0..15 to duty 0..31
