// Just enough of Arduino and avr-libc to build the games on a PC. Time is virtual: it moves on 1 ms per idle sleep.
#pragma once
#include <stdint.h>
#include <stdlib.h>
uint32_t millis();
uint32_t micros();
