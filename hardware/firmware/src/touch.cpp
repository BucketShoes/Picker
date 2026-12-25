// Self-capacitance by charge sharing. The pad (PE2/ADC6) is driven high while the ADC's own sample capacitor (about 14 pF)
// is emptied through the internal 0 V input. Then the pad floats, the ADC is switched to it, and the two share the
// charge: the more capacitance on the pad, the higher the reading, so a finger raises it.
//
// The guard ring and its track (PE3) are high while the pad charges and go low as it is read, which takes the pad's
// capacitance to the guard out of the reading. The rest of the time it is held low as a shield.
//
// The ADC samples 1.5 of its clocks (12 us) into a conversion. Each reading starts only when no LED edge is due for a
// while, so LED switching can't couple in and the PWM isn't disturbed.
#include <Arduino.h>
#include <avr/power.h>
#include <util/delay.h>
#include "board.h"
#include "touch.h"

int16_t touch_raw, touch_base;

#ifdef PORTE
static const uint8_t SUM = 8;           // readings per result
static const int16_t ON = 80, OFF = 40; // rise over the untouched level (sum of 8), with hysteresis
static const uint16_t STUCK_MS = 15000; // touched this long: something is lying on it, so learn that as untouched
static const uint8_t MUX_PAD = _BV(REFS0) | 6, MUX_0V = _BV(REFS0) | 15;

static bool on;
static uint32_t last, since;

static uint16_t sample() {
    PORTE |= _BV(PE2) | _BV(PE3);       // pad and guard high
    DDRE |= _BV(PE2) | _BV(PE3);
    ADMUX = MUX_0V;                     // empty the sample capacitor
    _delay_us(5);
    for (;;) {                          // wait for a gap of at least 9 counts (72 us) before the next LED edge
        cli();
        uint8_t gap = OCR2A - TCNT2;
        if (gap >= 9 && gap < 128 && !(TIFR2 & _BV(OCF2A)))
            break;
        sei();
        _delay_us(4);
    }
    DDRE &= ~_BV(PE2);                  // pad floating
    PORTE &= ~_BV(PE2);
    PORTE &= ~_BV(PE3);                 // guard low
    ADMUX = MUX_PAD;                    // share
    _delay_us(2);
    ADCSRA |= _BV(ADSC);
    _delay_us(20);                      // past the sampling point
    sei();
    while (ADCSRA & _BV(ADSC)) {
    }
    return ADC;
}

static int16_t read_sum() {
    uint16_t s = 0;
    for (uint8_t i = 0; i < SUM; i++)
        s += sample();
    return s;
}

void touch_start() {
    power_adc_enable();
    ADCSRA = _BV(ADEN) | _BV(ADPS2) | _BV(ADPS0);   // clk/32 = 125 kHz
    ADMUX = MUX_0V;
    delay(5);                                       // AREF's 100 nF charges
    read_sum();
    int32_t s = 0;
    for (uint8_t i = 0; i < 16; i++)
        s += read_sum();
    touch_base = touch_raw = s / 16;
    on = false;
    last = since = millis();
}

void touch_stop() {
    ADCSRA = 0;
    power_adc_disable();
    DDRE &= ~(_BV(PE2) | _BV(PE3));
    PORTE |= _BV(PE2) | _BV(PE3);
}

bool touch_poll() {
    uint32_t t = millis();
    if (t - last < 20)
        return on;
    last = t;
    touch_raw = read_sum();
    int16_t d = touch_raw - touch_base;
    if (on ? d < OFF : d > ON) {
        on = !on;
        since = t;
    }
    if (on && t - since > STUCK_MS) {
        touch_base = touch_raw;
        on = false;
    } else if (!on && d) {
        touch_base += d > 0 ? 1 : -1;   // follow slow drift
    }
    return on;
}
#else
void touch_start() {}
void touch_stop() {}
bool touch_poll() { return false; }
#endif
