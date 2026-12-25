// The skull touch pad (328PB only: on a 328P its pin is analog input only, and this always reads "not touched").
// No game uses it yet, only the touchtune build. Not tried on a real board: the thresholds are guesses until then.
#pragma once
#include <stdint.h>

void touch_start();        // ADC on, learn the untouched level (about 50 ms; don't touch it meanwhile)
void touch_stop();         // ADC off, both pins back to pull-ups
bool touch_poll();         // read when due (every 20 ms), and return whether it's touched
extern int16_t touch_raw, touch_base;   // the sums of 8 ADC readings, for tuning
