// Only in the `touchtune` build, for setting touch.cpp's thresholds on a real board; not in the normal firmware.
// Touching the skull lights the seats faintly (one LED pin at a time, as always). Text on the MOSI hole, 9600 baud,
// five times a second: reading, untouched level, touched.
#ifdef TOUCH_TUNE
#include <Arduino.h>
#include <avr/power.h>
#include "buttons.h"
#include "leds.h"
#include "touch.h"

static void put(char c) {
    while (!(UCSR1A & _BV(UDRE1))) {
    }
    UDR1 = c;
}

static void put_number(int16_t v, char end) {
    char s[8];
    itoa(v, s, 10);
    for (char *p = s; *p; p++)
        put(*p);
    put(end);
}

void touch_tune() {
    power_usart1_enable();
    UBRR1 = 51;                          // 9600 at 4 MHz, double speed
    UCSR1A = _BV(U2X1);
    UCSR1C = _BV(UCSZ11) | _BV(UCSZ10);
    UCSR1B = _BV(TXEN1);
    touch_start();
    uint32_t printed = 0;
    for (;;) {
        service();
        bool touched = touch_poll();
        for (uint8_t s = 0; s < SEATS; s++)
            led[s] = touched ? 3 : 0;
        leds_show();
        if (millis() - printed >= 200) {
            printed = millis();
            put_number(touch_raw, ' ');
            put_number(touch_base, ' ');
            put_number(touched, '\n');
        }
    }
}
#endif
