// The board's own game code in a browser (docs/index.html?games). This stands in for the hardware: the page sets which
// buttons are down and reads how bright each LED is; time is the browser's. Built by web/build.py into docs/games.js.
#include <Arduino.h>
#include <emscripten.h>
#include <math.h>
#include "board.h"
#include "buttons.h"
#include "games.h"
#include "leds.h"
#include "power.h"

void setup();
void loop();

EM_JS(int, js_ee_get, (int word), {
    try { const v = localStorage.getItem("picker.ee." + word); return v === null ? 0xFFFF : +v; } catch (e) { return 0xFFFF; }
});
EM_JS(void, js_ee_set, (int word, int v), {
    try { localStorage.setItem("picker.ee." + word, v); } catch (e) {}
});

uint8_t led[LEDS], leds_dim;
static uint8_t out[LEDS];        // time on per frame, 0-124 of 125, as on the board
static uint16_t raw;             // buttons down
static uint8_t asleep;
static uint32_t now_ms;
static double offset = -1;       // real time minus now_ms

extern "C" {
EMSCRIPTEN_KEEPALIVE uint8_t *web_leds() { return out; }
EMSCRIPTEN_KEEPALIVE void web_buttons(int mask) { raw = mask; }
EMSCRIPTEN_KEEPALIVE int web_game() { return game; }
EMSCRIPTEN_KEEPALIVE int web_asleep() { return asleep; }
}

uint32_t millis() { return now_ms; }
uint32_t micros() { return (uint32_t)fmod(emscripten_get_now() * 1000, 4294967296.0); }   // only stirs the random numbers

// The firmware idles here until its 1 ms tick. Runs up to the present, then lets the browser get on. After a pause (a
// hidden tab) time carries on from where it stopped rather than racing to catch up.
void sleep_mode() {
    now_ms++;
    for (;;) {
        double t = emscripten_get_now();
        if (offset < 0 || t - offset - now_ms > 200)
            offset = t - now_ms;
        if (t - offset >= now_ms)
            return;
        emscripten_sleep(4);
    }
}

uint16_t btn_raw() { return raw; }
void board_init() {}
void leds_start() {}

void leds_show() {
    uint16_t sum = 0;
    for (uint8_t i = 0; i < LEDS; i++)
        sum += dimmed(led[i]);
    for (uint8_t i = 0; i < LEDS; i++)
        out[i] = on_time(dimmed(led[i]), sum);
}

void leds_clear() {
    for (uint8_t i = 0; i < LEDS; i++)
        led[i] = 0;
    leds_show();
}

uint8_t gamma16(uint8_t level) {
    static const uint8_t G[16] = {0, 1, 2, 3, 4, 5, 6, 7, 9, 11, 13, 16, 19, 23, 27, 31};
    return G[level > 15 ? 15 : level];
}

void power_sleep() {
    leds_clear();
    asleep = 1;
    uint16_t stuck = raw;
    do {
        sleep_mode();
        stuck &= raw;
    } while (!(raw & ~stuck));
    asleep = 0;
    buttons_reset(stuck);
}

int main() {
    setup();
    for (;;)
        loop();
}
