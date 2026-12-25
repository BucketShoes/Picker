#pragma once
#include <stdint.h>
#define EEMEM
inline uint16_t eeprom_read_word(const uint16_t *p) { return *p; }
inline void eeprom_update_word(uint16_t *p, uint16_t v) { *p = v; }
