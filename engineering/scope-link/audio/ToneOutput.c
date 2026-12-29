#include "ToneOutput.h"
#include "HeadphoneDevice.h"

#include <AudioToolbox/AudioToolbox.h>
#include <math.h>
#include <stdatomic.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

struct ScopeToneOutput {
    AudioDeviceID device;
    AudioUnit unit;
    ScopeToneSignal *tone;
    _Atomic float level;
};

static OSStatus render(void *ref, AudioUnitRenderActionFlags *flags,
                       const AudioTimeStamp *time, UInt32 bus, UInt32 frames, AudioBufferList *buffers) {
    (void)time;
    (void)bus;
    ScopeToneOutput *output = ref;
    if (!buffers || buffers->mNumberBuffers != 1 || buffers->mBuffers[0].mNumberChannels != 2 ||
        !buffers->mBuffers[0].mData || buffers->mBuffers[0].mDataByteSize < 2 * frames * sizeof(float)) {
        if (buffers) {
            for (UInt32 index = 0; index < buffers->mNumberBuffers; index++) {
                AudioBuffer buffer = buffers->mBuffers[index];
                if (buffer.mData) memset(buffer.mData, 0, buffer.mDataByteSize);
            }
        }
        *flags |= kAudioUnitRenderAction_OutputIsSilence;
        return kAudio_ParamError;
    }
    scope_tone_signal_render(output->tone, buffers->mBuffers[0].mData, frames,
                             atomic_load_explicit(&output->level, memory_order_relaxed));
    return noErr;
}

static OSStatus prepare_unit(ScopeToneOutput *output, double sample_rate) {
    AudioComponentDescription desc = {
        .componentType = kAudioUnitType_Output,
        .componentSubType = kAudioUnitSubType_HALOutput,
        .componentManufacturer = kAudioUnitManufacturer_Apple,
    };
    AudioComponent component = AudioComponentFindNext(NULL, &desc);
    if (!component) return kAudioUnitErr_FailedInitialization;
    OSStatus status = AudioComponentInstanceNew(component, &output->unit);
    if (status != noErr) return status;

    status = AudioUnitSetProperty(output->unit, kAudioOutputUnitProperty_CurrentDevice,
                                  kAudioUnitScope_Global, 0, &output->device, sizeof(output->device));
    if (status != noErr) return status;

    AudioStreamBasicDescription format = {
        .mSampleRate = sample_rate,
        .mFormatID = kAudioFormatLinearPCM,
        .mFormatFlags = kAudioFormatFlagsNativeFloatPacked,
        .mBytesPerPacket = 2 * sizeof(float),
        .mFramesPerPacket = 1,
        .mBytesPerFrame = 2 * sizeof(float),
        .mChannelsPerFrame = 2,
        .mBitsPerChannel = 8 * sizeof(float),
    };
    status = AudioUnitSetProperty(output->unit, kAudioUnitProperty_StreamFormat,
                                  kAudioUnitScope_Input, 0, &format, sizeof(format));
    if (status != noErr) return status;

    AURenderCallbackStruct callback = { .inputProc = render, .inputProcRefCon = output };
    status = AudioUnitSetProperty(output->unit, kAudioUnitProperty_SetRenderCallback,
                                  kAudioUnitScope_Input, 0, &callback, sizeof(callback));
    if (status != noErr) return status;
    return AudioUnitInitialize(output->unit);
}

ScopeToneOutput *scope_tone_open(ScopeToneSettings settings, char *message, size_t capacity) {
    AudioDeviceID device = kAudioObjectUnknown;
    if (scope_headphone_device(&device, message, capacity) != noErr) return NULL;

    const AudioObjectPropertyAddress address = {
        kAudioDevicePropertyNominalSampleRate,
        kAudioObjectPropertyScopeGlobal,
        kAudioObjectPropertyElementMain,
    };
    Float64 sample_rate = 0;
    UInt32 size = sizeof(sample_rate);
    OSStatus status = AudioObjectGetPropertyData(device, &address, 0, NULL, &size, &sample_rate);
    if (status != noErr) {
        snprintf(message, capacity, "Could not read the headphone sample rate (%d).", status);
        return NULL;
    }

    ScopeToneOutput *output = calloc(1, sizeof(*output));
    if (!output) {
        snprintf(message, capacity, "Could not allocate the audio output.");
        return NULL;
    }
    output->device = device;
    atomic_init(&output->level, 0);
    output->tone = scope_tone_signal_create(settings, sample_rate);
    if (!output->tone) {
        snprintf(message, capacity, "These settings are outside the headphone output range at %.0f Hz.",
                 sample_rate);
        scope_tone_close(output);
        return NULL;
    }
    status = prepare_unit(output, sample_rate);
    if (status == noErr && !scope_tone_route_valid(output)) {
        snprintf(message, capacity, "The headphone output changed before playback. Plug it in and retry.");
        scope_tone_close(output);
        return NULL;
    }
    if (status == noErr) status = AudioOutputUnitStart(output->unit);
    if (status != noErr) {
        snprintf(message, capacity, "Could not start the headphone output (%d).", status);
        scope_tone_close(output);
        return NULL;
    }
    return output;
}

void scope_tone_level(ScopeToneOutput *output, double decibels) {
    float level = isfinite(decibels) ? (float)pow(10, fmax(-80, fmin(0, decibels)) / 20) : 0;
    atomic_store_explicit(&output->level, level, memory_order_relaxed);
}

void scope_tone_mute(ScopeToneOutput *output) {
    atomic_store_explicit(&output->level, 0, memory_order_relaxed);
}

bool scope_tone_route_valid(ScopeToneOutput *output) {
    AudioDeviceID current;
    UInt32 size = sizeof(current);
    return output->unit &&
           AudioUnitGetProperty(output->unit, kAudioOutputUnitProperty_CurrentDevice,
                                kAudioUnitScope_Global, 0, &current, &size) == noErr &&
           current == output->device && scope_headphone_device_matches(current);
}

void scope_tone_close(ScopeToneOutput *output) {
    if (!output) return;
    if (output->unit) {
        AudioOutputUnitStop(output->unit);
        AudioUnitUninitialize(output->unit);
        AudioComponentInstanceDispose(output->unit);
    }
    scope_tone_signal_destroy(output->tone);
    free(output);
}
