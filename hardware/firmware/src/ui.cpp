#include <Arduino.h>
#include "buttons.h"
#include "games.h"
#include "leds.h"

uint8_t game, next_game;
bool restart;
uint16_t last_result[GAMES] = {NONE, NONE, NONE, NONE, NONE, NONE, NONE, NONE};

static bool left;
static Idle idle_times;
static uint32_t active, fresh_at;
static uint16_t was_held;

static void set_dim(uint8_t d) {
    if (leds_dim != d) {
        leds_dim = d;
        leds_show();      // again, with whatever the game last drew
    }
}

void fresh() {
    fresh_at = millis();
    set_dim(NORMAL);
}

void ui_begin(const Idle &idle) {
    left = false;
    idle_times = idle;
    active = millis();
    fresh();
}

bool leaving() { return left; }

void leave(uint8_t to) {
    next_game = to;
    left = true;
}

// MODE is down: every seat glows faintly, the current game brighter. A seat picks that game. A short tap without
// one starts the current game again; a longer look changes nothing.
static void menu() {
    static const uint16_t TAP_MS = 700;
    static const uint32_t STUCK_MS = 60000;
    uint8_t before[LEDS];
    for (uint8_t i = 0; i < LEDS; i++)
        before[i] = led[i];
    uint32_t t0 = millis();
    take_presses();
    while (held() & MODE_BIT) {
        light_seats(1 << game, 9, 1);
        service();
        uint16_t p = take_presses();
        if (p & SEAT_BITS) {
            uint8_t g = __builtin_ctz(p & SEAT_BITS);
            light(g, 15);
            wait_ms(500);
            leds_clear();
            buttons_ignore_held();
            restart = false;
            leave(g);
            return;
        }
        if (millis() - t0 > STUCK_MS) {   // stuck in a pocket: power_sleep() deals with it
            leave(SLEEP);
            return;
        }
    }
    if (millis() - t0 < TAP_MS) {
        leds_clear();
        restart = true;
        leave(game);
        return;
    }
    for (uint8_t i = 0; i < LEDS; i++)
        led[i] = before[i];
    leds_show();
}

bool tick() {
    if (left)
        return true;
    service();
    uint32_t idle = millis() - active;
    bool warning = idle >= idle_times.dim_s * 1000UL;
    if (warning && pressed()) {
        take_presses();
        buttons_ignore_held();
        active = millis();
        fresh();
        idle = 0;
        warning = false;
    }
    if (idle >= idle_times.off_s * 1000UL) {
        leave(SLEEP);
        return true;
    }
    set_dim(!warning ? (millis() - fresh_at < FRESH_MS ? NORMAL : REST) : idle < idle_times.flash_s * 1000UL ? DIMMED : idle / 400 % 2 ? BLANK : NORMAL);
    if (held() & MODE_BIT) {
        fresh();
        menu();
        active = millis();
    }
    if ((held() & ~was_held) || pressed()) {   // letting go doesn't count
        active = millis();
        fresh();
    }
    was_held = held();
    return left;
}

bool wait(uint16_t ms) {
    uint32_t t0 = millis();
    while (millis() - t0 < ms)
        if (tick())
            return true;
    return false;
}

bool pause(uint16_t ms) {
    uint32_t t0 = millis();
    while (millis() - t0 < ms)
        if (tick() || pressed())
            return true;
    return false;
}

void light(uint8_t i, uint8_t level) {
    for (uint8_t k = 0; k < LEDS; k++)
        led[k] = k == i ? gamma16(level) : 0;
    leds_show();
}

void light_seats(uint8_t mask, uint8_t on, uint8_t off) {
    for (uint8_t s = 0; s < SEATS; s++)
        led[s] = gamma16((mask >> s) & 1 ? on : off);
    led[DIGIT9] = led[DIGIT0] = 0;
    leds_show();
}

bool flash_seats(uint8_t mask, uint8_t times) {
    while (times--) {
        light_seats(mask, 15);
        if (wait(150))
            return true;
        leds_clear();
        if (wait(130))
            return true;
    }
    return false;
}

void spin(uint8_t level, uint16_t step_ms) {
    for (uint8_t s = 0; s < SEATS; s++) {
        light(s, level);
        wait_ms(step_ms);
    }
    leds_clear();
}

bool show_number(uint16_t v, uint8_t times) {
    uint8_t d[5], n = 0;
    do {
        d[n++] = v % 10;
        v /= 10;
    } while (v);
    while (times--) {
        for (uint8_t i = n; i--;) {
            light(d[i] == 0 ? DIGIT0 : d[i] == 9 ? DIGIT9 : d[i] - 1, 15);
            if (pause(500))
                return true;
            leds_clear();
            if (pause(i ? 180 : 900))   // a short gap between digits, so 11 reads as two ones
                return true;
        }
    }
    return false;
}

// The current game's best result where it keeps one, otherwise its last. Nothing yet: one faint blink.
static void show_result() {
    uint16_t v = game == REACT || game == MOLES || game == SIMON ? best(game) : last_result[game];
    leds_clear();
    if (pause(150))
        return;
    if (v == NONE) {
        light_seats(SEAT_BITS, 4);
        pause(300);
        leds_clear();
    } else {
        show_number(v, 3);
        leds_clear();
    }
}

uint8_t seat_presses() {
    uint16_t p = take_presses();
    if ((p & AUX_BIT) && !(p & SEAT_BITS))
        show_result();
    return p & SEAT_BITS;
}

void light_walk() {
    light(millis() / 300 % SEATS, 7);
}

void light_ready() {
    for (uint8_t s = 0; s < SEATS; s++)
        led[s] = 0;
    led[DIGIT9] = led[DIGIT0] = gamma16(5);
    leds_show();
}

void set_result(uint8_t g, uint16_t v) {
    last_result[g] = v;
    stir();
}

void stir() {
    for (uint8_t g = 0; g < GAMES; g++)
        rng_mix(last_result[g]);
    rng_mix(best(REACT) ^ (uint32_t)best(MOLES) << 16);
    rng_mix(best(SIMON) ^ millis() << 8);
    rng_mix(micros());
}

static uint8_t breath(uint16_t period) {   // 0..15..0
    uint8_t ph = (millis() % period) * 32 / period;
    return ph < 16 ? ph : 31 - ph;
}

int8_t wait_start() {
    ui_begin();
    for (;;) {
        if (tick())
            return -1;
        light_walk();
        uint8_t p = seat_presses();
        if (p) {
            leds_clear();
            ui_begin();
            return __builtin_ctz(p);
        }
    }
}

bool join(uint8_t &players) {
    static const uint16_t GO_MS = 3000;
    players = 0;
    uint32_t since = millis();
    ui_begin();
    for (;;) {
        if (tick())
            return true;
        uint8_t p = seat_presses();
        if (p) {
            players ^= p;
            since = millis();
        }
        bool enough = __builtin_popcount(players) >= 2;
        if (enough && millis() - since >= GO_MS)
            break;
        light_seats(players, enough ? 3 + breath(600) / 3 : 7, 1);
    }
    leds_clear();
    ui_begin();
    return wait(400);
}

uint8_t next_clockwise(uint8_t s, uint8_t players) {
    do
        s = (s + 1) % SEATS;
    while (!((players >> s) & 1));
    return s;
}
