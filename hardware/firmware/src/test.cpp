// Hardware test, for new boards and for tuning the touch pad: MODE + LAST. Every LED lights in turn once. Then each
// button lights its own LED while pressed (LAST the 9, MODE the 0), and touching the skull lights all eight seats.
// On the 328PB the touch readings also go out as text on the MOSI hole (USART1, 9600 baud): reading, untouched level,
// touched. MODE + LAST again leaves, or 2 minutes without a press.
#include <Arduino.h>
#include <avr/power.h>
#include "board.h"
#include "buttons.h"
#include "games.h"
#include "leds.h"
#include "touch.h"

#ifdef UDR1
static void uart_start() {
    power_usart1_enable();
    UBRR1 = 51;                          // 9600 at 4 MHz, double speed
    UCSR1A = _BV(U2X1);
    UCSR1C = _BV(UCSZ11) | _BV(UCSZ10);
    UCSR1B = _BV(TXEN1);
}

static void uart_stop() {
    while (!(UCSR1A & _BV(UDRE1))) {
    }
    delay(3);                            // the last byte goes out
    UCSR1B = 0;                          // PB3 is a pull-up input again
    power_usart1_disable();
}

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
#else
static void uart_start() {}
static void uart_stop() {}
static void put_number(int16_t, char) {}
#endif

void test_run() {
    static const uint32_t LIMIT_MS = 120000;
    for (uint8_t i = 0; i < LEDS; i++) {
        light(i, 15);
        wait_ms(250);
    }
    leds_clear();
    uart_start();
    touch_start();
    uint32_t active = millis(), printed = active;
    buttons_ignore_held();
    for (;;) {
        service();
        bool touched = touch_poll();
        uint16_t h = held();
        if ((h & MODE_BIT) && (h & AUX_BIT))
            break;
        if (h || touched)
            active = millis();
        if (millis() - active > LIMIT_MS)
            break;
        for (uint8_t s = 0; s < SEATS; s++)
            led[s] = (h >> s) & 1 ? 31 : touched ? 3 : 0;
        led[DIGIT9] = h & AUX_BIT ? 31 : 0;
        led[DIGIT0] = h & MODE_BIT ? 31 : 0;
        leds_show();
        if (millis() - printed >= 200) {
            printed = millis();
            put_number(touch_raw, ' ');
            put_number(touch_base, ' ');
            put_number(touched, '\n');
        }
    }
    touch_stop();
    uart_stop();
    leds_clear();
    buttons_ignore_held();
    next_game = PICKER;
}
