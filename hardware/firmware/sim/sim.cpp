// Plays the games on a PC: the real game, menu and debounce code, with scripted players pressing buttons in virtual time.
// Not covered: LED PWM, power-down sleep and the touch pad, which need a real board.
//   g++ -std=c++17 -Wall -Wextra -I sim/shim -I src sim/sim.cpp src/{main,ui,scores,buttons,picker,dice,turns,quiz,react,potato,moles,simon}.cpp -o .pio/sim && .pio/sim
#include <Arduino.h>
#include <stdio.h>
#include <functional>
#include <string>
#include <vector>
#include "board.h"
#include "buttons.h"
#include "games.h"
#include "leds.h"
#include "power.h"

void setup();
void loop();

struct Done {};
static uint32_t now_ms = 1000, stop_at, jitter;
static uint16_t raw;                                // buttons down
static std::function<uint16_t(uint32_t)> player;    // called every ms with the time since the scenario began
static uint32_t began;
static int sleeps, fails;
static bool fresh_game = true;      // scenarios start games from scratch, as a tap on MODE does
static bool asleep, no_jitter;
uint8_t led[LEDS], leds_dim;
static uint8_t shown[LEDS];

uint32_t millis() { return now_ms; }
uint32_t micros() { return now_ms * 1000 + (no_jitter ? 0 : (jitter = jitter * 1103515245 + 12345) / 65536 % 1000 / 16 * 16); }
void sleep_mode() {
    now_ms++;
    raw = player ? player(now_ms - began) : 0;
    if (now_ms >= stop_at)
        throw Done();
}
uint16_t btn_raw() { return raw; }
void board_init() {}
void leds_start() {}
void leds_stop() {}
void leds_show() { for (int i = 0; i < LEDS; i++) { if (led[i] > 31) { printf("FAIL duty\n"); fails++; } shown[i] = dimmed(led[i]); } }
void leds_clear() { for (auto &l : led) l = 0; leds_show(); }
uint8_t gamma16(uint8_t l) { static const uint8_t G[] = {0, 1, 2, 3, 4, 5, 6, 7, 9, 11, 13, 16, 19, 23, 27, 31}; return G[l > 15 ? 15 : l]; }
void power_sleep() {
    leds_clear();
    sleeps++;
    asleep = true;
    uint16_t stuck = raw;
    do { sleep_mode(); stuck &= raw; } while (!(raw & ~stuck));
    asleep = false;
    buttons_reset(stuck);
}

static void check(bool ok, const std::string &what) {
    printf("%s  %s\n", ok ? "ok  " : "FAIL", what.c_str());
    fails += !ok;
}
static void run(uint8_t g, uint32_t ms, std::function<uint16_t(uint32_t)> p) {
    raw = 0;
    buttons_reset(0);
    take_presses();
    player = p;
    began = now_ms;
    stop_at = now_ms + ms;
    sleeps = 0;
    game = g;
    restart = fresh_game;
    try { for (;;) loop(); } catch (Done &) {}
}
static uint16_t S(int seat) { return 1 << (seat - 1); }
struct Press { uint32_t at; uint16_t m; uint32_t len = 80; };
static std::function<uint16_t(uint32_t)> script(std::vector<Press> v) {
    return [v](uint32_t t) { uint16_t m = 0; for (auto &p : v) if (t >= p.at && t < p.at + p.len) m |= p.m; return m; };
}
static int lit() { int n = -1; for (int i = 0; i < LEDS; i++) if (shown[i]) n = n < 0 ? i : 99; return n; }   // the only LED lit
static int digit(int i) { return i == DIGIT0 ? 0 : i == DIGIT9 ? 9 : i + 1; }
// Watches the lights and reads off what a person would: the digits, "_" for a long blank.
struct Reader {
    std::string s; int was = -1; uint32_t dark = 0, on = 0;
    void see(uint32_t t) {
        int l = lit();
        if (l != was) {
            if (was >= 0 && was < LEDS && t - on > 400 && t - on < 600) s += char('0' + digit(was));
            if (l >= 0) { if (was < 0 && dark && t - dark > 600 && !s.empty()) s += '_'; on = t; } else dark = t;
            was = l;
        }
    }
};

int main() {
    const uint16_t M = MODE_BIT, L = AUX_BIT;

    // Menu
    run(PICKER, 3000, script({{500, M, 1000}, {900, S(2)}}));
    check(game == DICE, "MODE + 2 starts dice");
    for (int g = 0; g < 8; g++) {
        run((g + 3) % 8, 3000, script({{500, M, 1000}, {900, S(g + 1)}}));
        if (game != g) check(false, "MODE + seat " + std::to_string(g + 1));
    }
    run(PICKER, 900, script({{500, M, 1000}}));
    { int n = 0; for (int i = 0; i < 8; i++) n += shown[i] > 0; check(n == 8 && shown[0] > shown[1], "holding MODE lights every seat, the current game brighter"); }
    run(PICKER, 70000, script({{500, M, 69000}}));
    check(sleeps == 1, "MODE stuck down: sleeps");

    // Picker: fair, only held seats, needs two, and LAST
    int hist[9] = {};
    for (int i = 0; i < 2000; i++) {
        uint32_t o = i * 7 % 331;
        run(PICKER, 6500, script({{300 + o, S(2), 9000}, {420 + o * 3 % 200, S(5), 9000}, {610, S(7), 9000}}));
        hist[last_result[PICKER]]++;
    }
    printf("      picks of 2/5/7: %d %d %d\n", hist[2], hist[5], hist[7]);
    check(hist[2] + hist[5] + hist[7] == 2000 && hist[2] > 580 && hist[5] > 580 && hist[7] > 580, "picker chooses only held seats, evenly");
    last_result[PICKER] = 4;
    { Reader r; auto p = script({{500, L}}); run(PICKER, 6000, [&](uint32_t t) { r.see(t); return p(t); }); check(r.s.substr(0, 3) == "4_4", "LAST in the picker shows the winner: " + r.s); }
    last_result[PICKER] = NONE;
    run(PICKER, 65000, script({{300, S(3), 64000}}));
    check(last_result[PICKER] == NONE && sleeps == 1, "one seat held alone never picks, and sleeps after a minute");
    run(PICKER, 6000, script({}));
    check(sleeps == 1 && asleep, "picker sleeps after 5 s with nothing held");
    run(DICE, 610000, script({{605000, S(4), 200}}));
    check(sleeps == 1 && game == PICKER, "a game sleeps after 10 min and wakes in the picker");

    // Dice
    const int SIDES[] = {10, 2, 20, 4, 12, 6, 100, 8};
    for (int d = 0; d < 8; d++) {
        no_jitter = d % 2;                 // half of them with nothing but the press time (in 4 ms steps) to go on
        std::vector<int> h(101);
        int N = SIDES[d] * 200;
        for (int i = 0; i < N; i++) {
            uint32_t at = 200 + i * 37 % 911;
            last_result[DICE] = 0;
            run(DICE, at + 1300, script({{at, S(d + 1)}}));
            h[last_result[DICE] > 100 ? 0 : last_result[DICE]]++;
        }
        double chi = 0; int lo = N, hi = 0;
        for (int v = 1; v <= SIDES[d]; v++) { chi += (h[v] - 200.) * (h[v] - 200.) / 200; lo = std::min(lo, h[v]); hi = std::max(hi, h[v]); }
        double df = SIDES[d] - 1;
        char b[120]; snprintf(b, 120, "D%d: every value, 200 expected each, got %d to %d (chi2 %.0f, df %.0f)", SIDES[d], lo, hi, chi, df);
        check(h[0] == 0 && lo > 0 && chi < df + 4 * std::max(1.0, __builtin_sqrt(2 * df)), b);
    }
    no_jitter = false;
    { bool ok = true; std::string ex;
      for (int i = 0; i < 60; i++) { Reader r; auto p = script({{300u + i * 53, S(i % 2 ? 7 : 3)}}); run(DICE, 9000, [&](uint32_t t) { if (t > 1300u + i * 53) r.see(t); return p(t); });
        std::string w = std::to_string(last_result[DICE]); if (r.s.substr(0, 2 * w.size() + 1) != (w + "_" + w).substr(0, r.s.size()) || r.s.size() < w.size()) { ok = false; ex += r.s + "!=" + w + " "; } else if (i < 6) ex += r.s.substr(0, 7) + " "; }
      check(ok, "dice results read back from the lights: " + ex); }

    // The shuffle keeps to the die's own numbers
    for (int d = 0; d < 8; d++) {
        std::vector<int> n(LEDS);
        for (int i = 0; i < 60; i++) { auto p = script({{300u + i * 7, S(d + 1)}}); run(DICE, 1100, [&](uint32_t t) { if (t > 345u + i * 7) { int l = lit(); if (l >= 0 && l < LEDS) n[l]++; } return p(t); }); }
        int kinds = 0; bool ok = true;
        for (int l = 0; l < LEDS; l++) { int v = digit(l) ? digit(l) : 10; if (n[l]) { kinds++; ok &= v <= SIDES[d]; } }
        if (!ok || kinds != std::min(SIDES[d], 10)) check(false, "shuffle of D" + std::to_string(SIDES[d]));
    }
    check(true, "dice shuffle only through their own numbers");

    // Turns: seats 1, 4, 6; pass clockwise; then away and back
    int cur = -1;
    { std::vector<int> seq; int was = -1; auto v = script({{500, S(1)}, {800, S(4)}, {1100, S(6)}});
      run(TURNS, 20000, [&](uint32_t t) -> uint16_t { int l = lit(); if (t > 5000 && l >= 0 && l < 8 && l != was) { was = l; seq.push_back(l + 1); }
        if (t > 5000 && t % 1500 < 80 && was >= 0) return 1 << was;
        return v(t); });
      bool ok = seq.size() > 6; for (size_t i = 1; i < seq.size(); i++) { int a = seq[i - 1], b = seq[i]; ok &= (a == 1 && b == 4) || (a == 4 && b == 6) || (a == 6 && b == 1); }
      cur = seq.back(); check(ok, "turns pass clockwise round the players who tapped in"); }
    fresh_game = false;
    { const uint32_t W = 1900000; int shows = 0; last_result[PICKER] = 7;
      Reader r; auto p = script({{W, L}, {W + 6000, M, 900}, {W + 6300, S(3)}});
      run(TURNS, W + 9000, [&](uint32_t t) { if (t == 1000) shows = lit() + 1; if (t > W && t < W + 5000) r.see(t); return p(t); });
      check(shows == cur, "turns: chosen again, it carries on with the same player");
      check(sleeps == 1 && r.s.substr(0, 3) == "7_7", "asleep, woken with LAST: the picker's last pick: " + r.s);
      check(game == TURNS && lit() + 1 == cur, "then MODE + 3: still the same player's turn"); }
    run(DICE, 6000, script({{500, M, 100}, {2000, M, 900}, {2300, S(3)}}));
    check(game == TURNS && lit() + 1 == cur, "a MODE tap in another game doesn't reset the turns");
    run(TURNS, 3000, script({{500, M, 100}}));
    check(restart == false && shown[0] == shown[1] && shown[0] > 0, "turns: a tap on MODE sets up the players again");
    fresh_game = true;

    // Left alone. The brightest any LED gets, second by second, from the last press.
    auto watch = [](uint8_t g, std::vector<Press> v, uint32_t s0, uint32_t secs, std::function<void(int, int, int)> f) {
        int lo = 99, hi = 0; auto p = script(v);
        run(g, s0 + secs * 1000, [&](uint32_t t) { int m = 0; for (int i = 0; i < LEDS; i++) m = std::max<int>(m, shown[i]); if (t >= s0) { lo = std::min(lo, m); hi = std::max(hi, m); if ((t - s0) % 1000 == 999) { f((t - s0) / 1000, lo, hi); lo = 99; hi = 0; } } return p(t); }); };
    { bool ok = true; int off = 0;
      watch(TURNS, {{500, S(1)}, {800, S(4)}, {5000, S(1)}, {5000, S(4)}}, 5000, 1810, [&](int s, int lo, int hi) {
        if (s > 1 && s < 8) ok &= lo == 31;
        if (s > 12 && s < 598) ok &= lo == 11 && hi == 11;
        if (s > 602 && s < 1738) ok &= lo == 4 && hi == 4;
        if (s > 1742 && s < 1798) ok &= lo == 0 && hi == 31;
        if (s > 1802) { ok &= hi == 0; off++; } });
      check(ok && off && sleeps == 1, "turns: full for 10 s, a third to 10 min, dim to 29, flashing to 30, then off"); }
    { bool ok = true;
      watch(DICE, {}, 0, 610, [&](int s, int lo, int hi) { if (s > 1 && s < 8) ok &= hi == 7; if (s > 12 && s < 538) ok &= hi == 3; if (s > 542 && s < 583) ok &= lo == 1 && hi == 1; if (s > 587 && s < 598) ok &= lo == 0 && hi == 7; if (s > 602) ok &= hi == 0; });
      check(ok && sleeps == 1, "dice: dim at 9:00, flashing at 9:45, off at 10:00"); }
    { int before = 0, after = 0; auto p = script({{500, S(1)}, {800, S(4)}, {700000, uint16_t(S(1) | S(4))}, {703000, uint16_t(S(1) | S(4))}}); int last = 0;
      run(TURNS, 705000, [&](uint32_t t) { if (t == 650000) before = lit(); if (t == 702000) after = lit(); if (t == 704000) last = lit(); return p(t); });
      check(before == after && last != before && before >= 0, "turns: a tap while dim only brings the light back; the next one passes"); }

    // Battery: average current with a fresh cell, 14.5 mA while a seat is on, 7 for a digit (design.md), first minute then the next
    { struct C { uint8_t g; const char *n; std::vector<Press> v; };
      std::vector<Press> two{{300, S(1)}, {600, S(4)}};
      for (auto &c : std::vector<C>{{DICE, "Dice, waiting", {}}, {DICE, "Dice, one roll", {{300, S(3)}}}, {TURNS, "Turns, one long turn", two}, {QUIZ, "Quiz, armed", {}}, {REACT, "React, waiting", {}}, {MOLES, "Moles, waiting", {}}}) {
        double a[2] = {0, 0}; auto p = script(c.v);
        run(c.g, 120000, [&](uint32_t t) { int sum = 0; for (int i = 0; i < LEDS; i++) sum += shown[i]; for (int i = 0; i < LEDS; i++) a[t >= 60000] += on_time(shown[i], sum) / 125. * (i < SEATS ? 14.5 : 7.0); return p(t); });
        printf("      %-22s LEDs %4.1f mA in the first minute, %4.1f in the second\n", c.n, a[0] / 60000, a[1] / 60000);
        if (a[1] / 60000 > 6) check(false, "LED current when left alone"); } }

    // Quiz
    { int w[9] = {}; bool ok = true;
      for (int i = 0; i < 300; i++) { run(QUIZ, 2000, script({{500, S(3)}, {504u + i % 5, S(8)}, {900, S(1)}})); w[last_result[QUIZ]]++; ok &= last_result[QUIZ] != 1; }
      for (int i = 0; i < 100; i++) { run(QUIZ, 2000, script({{500u + i % 4, S(3)}, {510u + i % 4, S(8)}})); ok &= last_result[QUIZ] == 3; }
      check(ok, "quiz: first press wins (always, if 10 ms ahead)"); }
    run(QUIZ, 9000, script({{500, S(3)}, {7000, S(5)}}));
    check(last_result[QUIZ] == 5, "quiz re-arms after 5 s");

    // React: a player with a true 200 ms reaction; one early press is out
    { long sum = 0; int lo = 9999, hi = 0; bool early_ok = true;
      for (int i = 0; i < 200; i++) { uint32_t go = 0; last_result[REACT] = 0;
        run(REACT, 10500, [&](uint32_t t) -> uint16_t { int n = 0; for (int k = 0; k < 8; k++) n += shown[k] == 31; if (!go && t > 2500 && n >= 7) go = t;
          uint16_t m = 0; if (t >= 300u + i && t < 380u + i) m |= S(1); if (t >= 1700 && t < 1780) m |= S(2);
          if (go && t >= go + 100 && t < go + 180) m |= S(2);
          if (go && t >= go + 200 && t < go + 280) m |= S(6);
          return m; });
        int r = last_result[REACT]; early_ok &= r > 150; sum += r; lo = std::min(lo, r); hi = std::max(hi, r); }
      printf("      200 ms reactions measured as %d to %d, mean %.1f\n", lo, hi, sum / 200.);
      check(early_ok && lo > 194 && hi < 206, "react: timing right, and an early presser is out"); check(best(REACT) == lo, "react: best time saved"); }

    // Potato: everyone passes after 700 ms; the holder at the end loses
    { bool ok = true; int len0 = 99999, len1 = 0;
      for (int i = 0; i < 40; i++) { int holder = -1; uint32_t got = 0, end = 0; last_result[POTATO] = 0;
        run(POTATO, 38000, [&](uint32_t t) -> uint16_t { if (t < 4300) return script({{300u + i, S(2)}, {500, S(3)}, {700, S(8)}})(t);
          if (last_result[POTATO]) { if (!end) end = t; return 0; } int l = lit(); if (l != holder) { holder = l; got = t; } return l >= 0 && l < 8 && t - got > 700 && t - got < 780 ? 1 << l : 0; });
        ok &= end && (last_result[POTATO] == 2 || last_result[POTATO] == 3 || last_result[POTATO] == 8) && (holder == last_result[POTATO] - 1); if (end) { len0 = std::min(len0, (int)end - 4200); len1 = std::max(len1, (int)end - 4200); } }
      check(ok && len0 > 9000 && len1 < 31000, "potato: the holder loses, after " + std::to_string(len0 / 1000) + " to " + std::to_string(len1 / 1000) + " s"); }

    // Moles: a 420 ms player, then one who never presses
    { auto bot = [](int react) { return [react, was = -1, at = 0u](uint32_t t) mutable -> uint16_t { if (t >= 300 && t < 380) return S(1); if (t < 2500) return 0; int l = lit(); if (l != was) { was = l; at = t; } return l >= 0 && l < 8 && (int)(t - at) >= react && (int)(t - at) < react + 60 ? 1 << l : 0; }; };
      last_result[MOLES] = NONE; run(MOLES, 90000, bot(420)); int a = last_result[MOLES]; int b1 = best(MOLES);
      last_result[MOLES] = NONE; run(MOLES, 12000, bot(9000)); check(a > 20 && a < 60 && b1 == a && last_result[MOLES] == 0, "moles: a 420 ms player scores " + std::to_string(a) + ", an absent one 0"); check(best(MOLES) == a, "moles: the best stays"); }

    // Simon: a perfect player who slips at round 13
    { std::vector<int> seq, heard; int was = -1; uint32_t quiet = 0; size_t pos = 0; bool mine = false; uint32_t next = 0; uint16_t down = 0; uint32_t upat = 0;
      last_result[SIMON] = NONE; Reader r; bool over = false;
      run(SIMON, 200000, [&](uint32_t t) -> uint16_t { if (t >= 300 && t < 380) return S(1); if (t < 1600) return 0;
        if (last_result[SIMON] != NONE) { if (!over) { over = true; r = Reader(); } r.see(t); return 0; }
        int l = lit(); if (!mine) { if (l != was) { was = l; if (l >= 0 && l < 8) heard.push_back(l); quiet = t; } if (heard.size() && l < 0 && t - quiet > 400) { mine = true; pos = 0; next = t + 100; } return 0; }
        if (down) { if (t < upat) return down; down = 0; next = t + 300; return 0; }
        if (t < next) return 0;
        if (pos == heard.size()) { mine = false; heard.clear(); was = lit(); quiet = t; return 0; }
        int s = heard[pos]; if (heard.size() == 13 && pos == 12) s = (s + 1) % 8; pos++; down = 1 << s; upat = t + 120; return down; });
      check(last_result[SIMON] == 12 && best(SIMON) == 12, "simon: wrong on round 13 scores " + std::to_string(last_result[SIMON])); check(r.s.find("12_12") != std::string::npos, "simon: score reads back as " + r.s); }

    // Mash everything at random in every game for an hour each: nothing hangs or breaks
    srand(1);
    for (int g = 0; g < 8; g++) { uint16_t m = 0; run(g, 3600000, [&](uint32_t t) -> uint16_t { if (t % 23 == 0 && rand() % 4 == 0) m ^= 1 << rand() % BUTTONS; if (rand() % 20000 == 0) m = 0; return m; }); }
    check(true, "8 hours of random mashing");
    printf(fails ? "\n%d FAILED\n" : "\nall passed\n", fails);
    return fails != 0;
}
