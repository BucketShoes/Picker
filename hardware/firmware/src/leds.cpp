// One LED pin at a time: each frame (1 ms, about 1 kHz) gives every lit pin one continuous on-time, one after another,
// never two at once, then all off for the rest of the frame. So the currents in design.md ("LED drive") are the only
// ones that ever flow: one seat's pair, or one digit.
//
// Time unit: one Timer 2 count, clk/32 = 8 us at 4 MHz; a frame is 125 counts. Duty d (0..31) is 4d counts, so one pin
// at full is on for 124 of 125. When the lit pins add up to more than the frame, every on-time is scaled down by the
// same factor (each keeps its share); a lit pin always gets at least one count.
//
// Timer 2 runs free and each interrupt moves OCR2A on by the next segment's length, so timing doesn't drift with
// interrupt latency. If a segment has already run out by the time the interrupt has set it up (a short one behind
// Arduino's Timer 0 interrupt), it moves straight on to the next instead of waiting a whole timer lap.
#include <avr/interrupt.h>
#include <avr/sleep.h>
#include "board.h"
#include "leds.h"

uint8_t led[LEDS];
uint8_t leds_dim;

static const uint8_t FRAME = 125;   // counts per frame (1 ms)
static const uint8_t PER_DUTY = 4;  // counts per duty step: 31 x 4 = 124

struct Frame {
    uint8_t n;                      // segments: the lit pins, then the all-off rest
    uint8_t b[LEDS + 1], d[LEDS + 1], t[LEDS + 1];
    uint8_t d_last;                 // bit i: segment i lights a PORTD pin, so PORTB is written first (and vice versa),
};                                  // and the previous pin is off before the next comes on
// Two copies: the interrupt reads `front`, leds_show() writes the other.
static volatile Frame frames[2];
static volatile uint8_t front, swap_req, running;
static uint8_t seg;                 // interrupt: the segment to start next

ISR(TIMER2_COMPA_vect) {
    for (;;) {
        uint8_t i = seg;
        if (i == 0 && swap_req) {
            front ^= 1;
            swap_req = 0;
        }
        volatile Frame &f = frames[front];
        if ((f.d_last >> i) & 1) {
            PORTB = f.b[i];
            PORTD = f.d[i];
        } else {
            PORTD = f.d[i];
            PORTB = f.b[i];
        }
        uint8_t next = OCR2A + f.t[i];
        OCR2A = next;
        seg = i + 1 == f.n ? 0 : i + 1;
        if ((uint8_t)(next - TCNT2 - 1) < 128)   // still ahead: wait for it
            break;
    }
}

void leds_show() {
    while (swap_req && running) {   // the previous frame hasn't been taken yet: idle until the next interrupt
        set_sleep_mode(SLEEP_MODE_IDLE);
        sleep_mode();
    }
    uint8_t duty[LEDS];
    uint16_t sum = 0;
    for (uint8_t i = 0; i < LEDS; i++) {
        if (led[i] > 31)
            led[i] = 31;
        duty[i] = dimmed(led[i]);
        sum += duty[i];
    }
    volatile Frame &f = frames[front ^ 1];
    uint8_t n = 0, used = 0;
    f.d_last = 0;
    for (uint8_t i = 0; i < LEDS; i++) {
        if (!duty[i])
            continue;
        uint8_t t = sum * PER_DUTY < FRAME ? duty[i] * PER_DUTY : (uint16_t)duty[i] * (FRAME - 1) / sum;
        if (!t)
            t = 1;
        f.b[n] = IDLE_PB & ~LED_B[i];
        f.d[n] = IDLE_PD & ~LED_D[i];
        f.t[n] = t;
        if (LED_D[i])
            f.d_last |= 1 << n;
        used += t;
        n++;
    }
    f.b[n] = IDLE_PB;               // the rest of the frame: all off (at least one count, so the last pin goes off)
    f.d[n] = IDLE_PD;
    f.t[n] = used < FRAME ? FRAME - used : 1;
    f.n = n + 1;
    if (running)
        swap_req = 1;
    else
        front ^= 1;
}

void leds_clear() {
    for (uint8_t i = 0; i < LEDS; i++)
        led[i] = 0;
    leds_show();
}

void leds_start() {
    PORTB = IDLE_PB;
    PORTD = IDLE_PD;
    seg = 0;
    TCCR2A = 0;                          // normal mode (Arduino's init() set phase-correct PWM)
    TCCR2B = _BV(CS21) | _BV(CS20);      // clk/32
    OCR2A = TCNT2 + 4;
    TIFR2 = _BV(OCF2A);
    running = 1;
    TIMSK2 = _BV(OCIE2A);
}

void leds_stop() {
    TIMSK2 = 0;
    TCCR2B = 0;
    running = 0;
    swap_req = 0;
    PORTB = IDLE_PB;
    PORTD = IDLE_PD;
}

uint8_t gamma16(uint8_t level) {
    static const uint8_t G[16] = {0, 1, 2, 3, 4, 5, 6, 7, 9, 11, 13, 16, 19, 23, 27, 31};
    return G[level > 15 ? 15 : level];
}
