#ifndef SCOPE_TONE_OUTPUT_H
#define SCOPE_TONE_OUTPUT_H

#include "ToneSignal.h"

typedef struct ScopeToneOutput ScopeToneOutput;

ScopeToneOutput *scope_tone_open(ScopeToneSettings settings, char *message, size_t capacity);
void scope_tone_level(ScopeToneOutput *output, double decibels);
void scope_tone_mute(ScopeToneOutput *output);
bool scope_tone_route_valid(ScopeToneOutput *output);
void scope_tone_close(ScopeToneOutput *output);

#endif
