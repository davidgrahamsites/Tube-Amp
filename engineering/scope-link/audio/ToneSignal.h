#ifndef SCOPE_TONE_SIGNAL_H
#define SCOPE_TONE_SIGNAL_H

#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

typedef enum {
    ScopeWaveSine = 0,
    ScopeWaveSquare,
    ScopeWaveTriangle,
    ScopeWaveSawtooth,
    ScopeWavePulse,
    ScopeWaveNoise,
    ScopeWaveSweep,
} ScopeWaveform;

typedef struct {
    ScopeWaveform waveform;
    double frequency;
    double end_frequency;
    double sweep_seconds;
    double duty;
} ScopeToneSettings;

typedef struct ScopeToneSignal ScopeToneSignal;

ScopeToneSignal *scope_tone_signal_create(ScopeToneSettings settings, double sample_rate);
void scope_tone_signal_render(ScopeToneSignal *tone, float *stereo, size_t frames, float level);
void scope_tone_signal_destroy(ScopeToneSignal *tone);

#endif
