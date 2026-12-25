// The games, and what they share (ui.cpp). A game is a function that runs until tick() (or anything that calls it)
// returns true, then returns; main.cpp starts the next one. Returning earlier just starts the same game again.
#pragma once
#include <stdint.h>
#include "board.h"

// Seat n on the legend is number n - 1 here.
enum Game : uint8_t { PICKER, DICE, TURNS, QUIZ, REACT, POTATO, MOLES, SIMON, GAMES, SLEEP = 0xFF };

void picker_run();
void dice_run();
void turns_run();
void quiz_run();
void react_run();
void potato_run();
void moles_run();
void simon_run();

extern uint8_t game;       // the one running
extern uint8_t next_game;  // what main.cpp starts when it returns
extern bool restart;       // started by a tap on MODE: from scratch, even if it could carry on (Turns)

// One LED pin at full takes about 14 mA from the cell, so full brightness is for the first few seconds after something
// happens: a press, or a game calling fresh(). After that everything rests at about a third.
static const uint16_t FRESH_MS = 10000;
void fresh();

// With no button pressed for much longer the lights dim further, then flash at normal brightness as a warning, then it sleeps. A press while they
// are dim or flashing only brings them back: no game sees it.
struct Idle { uint16_t dim_s, flash_s, off_s; };
static const Idle IDLE = {540, 585, 600};            // 9:00, 9:45, 10:00
static const Idle IDLE_TURNS = {600, 1740, 1800};    // 10, 29, 30 min

void ui_begin(const Idle &idle = IDLE);      // main.cpp calls it before each game; a game can call it to change the times
bool tick();                                 // service() plus the MODE menu and the idle times. True: the game must return
bool leaving();                              // tick() has returned true
void leave(uint8_t to);                      // make tick() return true
bool wait(uint16_t ms);                      // tick() for that long. True: the game must return
bool pause(uint16_t ms);                     // also ends early on a press (left for take_presses()). True: either happened
uint8_t seat_presses();                      // new seat presses; LAST, if pressed, shows the last or best result first

void light(uint8_t i, uint8_t level);        // only this LED (0-7 seats, DIGIT9, DIGIT0); level as gamma16()
void light_seats(uint8_t mask, uint8_t on, uint8_t off = 0);   // the seats in the mask at `on`, the others at `off`
bool flash_seats(uint8_t mask, uint8_t times);                 // True: the game must return
void spin(uint8_t level, uint16_t step_ms);  // one lap of the seats, clockwise from seat 1
bool show_number(uint16_t v, uint8_t times); // digit by digit, then a blank, repeated. True: pressed or leaving
void light_walk();                           // waiting to start: one dim light going round
void light_ready();                          // armed: the 9 and the 0 glow
int8_t wait_start();                         // between games: light_walk() until a seat is pressed; that seat, or -1: return
bool join(uint8_t &players);                 // tap seats in or out; 3 s after the last tap with 2 or more in, go
uint8_t next_clockwise(uint8_t s, uint8_t players);

// Results. The last ones are kept until the cell comes out, the best ones in EEPROM.
static const uint16_t NONE = 0xFFFF;
extern uint16_t last_result[GAMES];
void set_result(uint8_t g, uint16_t v);      // sets it, and stirs it into the random numbers
void stir();                                 // stir in everything stored: last and best results, the time
uint16_t best(uint8_t g);                    // REACT (ms, lower is better), MOLES, SIMON; NONE if there isn't one
bool new_best(uint8_t g, uint16_t v);        // saves it if it beats the old one
