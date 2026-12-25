// Best results in EEPROM. Each is stored with its complement, so a blank or half-written one reads as "none".
// The EESAVE fuse keeps them when the chip is reflashed.
#include <avr/eeprom.h>
#include "games.h"

struct Score { uint16_t v, check; };
static Score EEMEM saved[GAMES];

uint16_t best(uint8_t g) {
    uint16_t v = eeprom_read_word(&saved[g].v);
    return eeprom_read_word(&saved[g].check) == (uint16_t)~v ? v : NONE;
}

bool new_best(uint8_t g, uint16_t v) {
    uint16_t b = best(g);
    if (b != NONE && (g == REACT ? v >= b : v <= b))
        return false;
    eeprom_update_word(&saved[g].v, v);
    eeprom_update_word(&saved[g].check, ~v);
    return true;
}
