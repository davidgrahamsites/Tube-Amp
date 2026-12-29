#include "ToneSignal.h"

#include <math.h>
#include <stdlib.h>

enum { table_size = 2048, harmonic_limit = 128 };
static const double cycle_radians = 6.2831853071795864769;
static const double nyquist_margin = 0.47;

struct ScopeToneSignal {
    ScopeToneSettings settings;
    double sample_rate;
    double phase;
    double level_step;
    float gain;
    float table[table_size + 1];
    uint32_t noise_state;
    uint64_t sweep_frame;
    uint64_t sweep_frames;
    double sweep_frequency;
    double sweep_factor;
};

static bool within(double value, double low, double high) {
    return value >= low && value <= high;
}

static double harmonic(ScopeToneSettings settings, int index, double angle) {
    bool odd = index % 2 != 0;

    switch (settings.waveform) {
    case ScopeWaveSquare:
        return odd ? sin(index * angle) / index : 0;
    case ScopeWaveTriangle:
        return odd ? (((index - 1) % 4 == 0 ? 1.0 : -1.0) * sin(index * angle)) /
                         (index * index) : 0;
    case ScopeWaveSawtooth:
        return -sin(index * angle) / index;
    case ScopeWavePulse:
        return sin(0.5 * cycle_radians * index * settings.duty) * cos(index * angle) / index;
    default:
        return sin(angle);
    }
}

ScopeToneSignal *scope_tone_signal_create(ScopeToneSettings settings, double sample_rate) {
    double limit = fmin(20000, nyquist_margin * sample_rate);
    if (!within(sample_rate, 32000, 384000) ||
        settings.waveform < ScopeWaveSine || settings.waveform > ScopeWaveSweep ||
        !within(settings.frequency, 20, limit) ||
        !within(settings.duty, 0.05, 0.95) ||
        (settings.waveform == ScopeWaveSweep &&
            (!within(settings.end_frequency, 20, limit) ||
             !within(settings.sweep_seconds, 0.1, 120)))) {
        return NULL;
    }

    ScopeToneSignal *tone = calloc(1, sizeof(*tone));
    if (!tone) return NULL;
    tone->settings = settings;
    tone->sample_rate = sample_rate;
    tone->level_step = 1.0 / (sample_rate * 0.01);
    tone->noise_state = 0x785e26f2u;

    if (settings.waveform == ScopeWaveSweep) {
        tone->sweep_frames = (uint64_t)round(settings.sweep_seconds * sample_rate);
        tone->sweep_frequency = settings.frequency;
        tone->sweep_factor = pow(settings.end_frequency / settings.frequency,
                                 1.0 / (double)(tone->sweep_frames - 1));
    }
    if (settings.waveform == ScopeWaveNoise) return tone;

    int harmonics = 1;
    if (settings.waveform != ScopeWaveSine && settings.waveform != ScopeWaveSweep) {
        harmonics = (int)fmin(harmonic_limit, floor(nyquist_margin * sample_rate / settings.frequency));
    }
    double peak = 0;
    for (size_t i = 0; i < table_size; i++) {
        double angle = cycle_radians * (double)i / table_size;
        double sample = 0;
        for (int partial = 1; partial <= harmonics; partial++) {
            sample += harmonic(settings, partial, angle);
        }
        tone->table[i] = (float)sample;
        peak = fmax(peak, fabs(sample));
    }
    for (size_t i = 0; i < table_size; i++) tone->table[i] /= (float)peak;
    tone->table[table_size] = tone->table[0];
    return tone;
}

static float oscillator(ScopeToneSignal *tone, double frequency) {
    double position = tone->phase * table_size;
    size_t index = (size_t)position;
    float fraction = (float)(position - (double)index);
    float value = tone->table[index] + fraction * (tone->table[index + 1] - tone->table[index]);
    tone->phase += frequency / tone->sample_rate;
    if (tone->phase >= 1) tone->phase -= 1;
    return value;
}

static float next_sample(ScopeToneSignal *tone) {
    if (tone->settings.waveform == ScopeWaveNoise) {
        uint32_t bits = tone->noise_state;
        bits ^= bits << 13;
        bits ^= bits >> 17;
        bits ^= bits << 5;
        tone->noise_state = bits;
        return (float)((double)bits * (2.0 / UINT32_MAX) - 1.0);
    }
    if (tone->settings.waveform == ScopeWaveSweep) {
        const double fade = 0.01 * tone->sample_rate;
        double edge = fmin((double)tone->sweep_frame, (double)(tone->sweep_frames - 1 - tone->sweep_frame));
        float value = oscillator(tone, tone->sweep_frequency) * (float)fmin(1, edge / fade);
        tone->sweep_frequency *= tone->sweep_factor;
        if (++tone->sweep_frame == tone->sweep_frames) {
            tone->sweep_frame = 0;
            tone->phase = 0;
            tone->sweep_frequency = tone->settings.frequency;
        }
        return value;
    }
    return oscillator(tone, tone->settings.frequency);
}

void scope_tone_signal_render(ScopeToneSignal *tone, float *stereo, size_t frames, float level) {
    for (size_t frame = 0; frame < frames; frame++) {
        double difference = (double)level - tone->gain;
        tone->gain += (float)fmin(tone->level_step, fmax(-tone->level_step, difference));
        stereo[2 * frame] = next_sample(tone) * tone->gain;
        stereo[2 * frame + 1] = 0;
    }
}

void scope_tone_signal_destroy(ScopeToneSignal *tone) {
    free(tone);
}
