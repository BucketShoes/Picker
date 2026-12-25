// EEPROM for the browser: localStorage, one key per 16-bit word of `saved` (scores.cpp).
#pragma once
#include <stdint.h>
#define EEMEM
struct Score;
extern Score saved[];
extern "C" int js_ee_get(int word);
extern "C" void js_ee_set(int word, int v);
inline int ee_word(const uint16_t *p) { return (int)(p - (const uint16_t *)saved); }
inline uint16_t eeprom_read_word(const uint16_t *p) { return js_ee_get(ee_word(p)); }
inline void eeprom_update_word(uint16_t *p, uint16_t v) { js_ee_set(ee_word(p), v); }
