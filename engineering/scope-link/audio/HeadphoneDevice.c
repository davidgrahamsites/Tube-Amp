#include "HeadphoneDevice.h"

#include <CoreFoundation/CoreFoundation.h>
#include <stdio.h>
#include <stdlib.h>

// Core Audio reports 'hdpn' for the active built-in headphone data source.
static const UInt32 headphone_data_source = 0x6864706e;
static const UInt32 internal_speaker_data_source = 0x6973706b;

static bool read_uint(AudioObjectID object, AudioObjectPropertySelector selector,
                      AudioObjectPropertyScope scope, UInt32 *value) {
    AudioObjectPropertyAddress address = {selector, scope, kAudioObjectPropertyElementMain};
    UInt32 size = sizeof(*value);
    return AudioObjectGetPropertyData(object, &address, 0, NULL, &size, value) == noErr &&
           size == sizeof(*value);
}

static AudioObjectID *copy_audio_ids(AudioObjectID object, AudioObjectPropertySelector selector,
                                     AudioObjectPropertyScope scope, size_t *count) {
    *count = 0;
    AudioObjectPropertyAddress address = {selector, scope, kAudioObjectPropertyElementMain};
    UInt32 size = 0;
    if (AudioObjectGetPropertyDataSize(object, &address, 0, NULL, &size) != noErr || size == 0) {
        return NULL;
    }
    AudioObjectID *ids = malloc(size);
    if (!ids) return NULL;
    if (AudioObjectGetPropertyData(object, &address, 0, NULL, &size, ids) != noErr ||
        size % sizeof(*ids) != 0) {
        free(ids);
        return NULL;
    }
    *count = size / sizeof(*ids);
    return ids;
}

static bool is_dedicated_jack(AudioDeviceID device) {
    AudioObjectPropertyAddress address = {kAudioDevicePropertyDeviceUID,
                                         kAudioObjectPropertyScopeGlobal,
                                         kAudioObjectPropertyElementMain};
    CFStringRef uid = NULL;
    UInt32 size = sizeof(uid);
    if (AudioObjectGetPropertyData(device, &address, 0, NULL, &size, &uid) != noErr || !uid) {
        return false;
    }
    bool matches = CFEqual(uid, CFSTR("BuiltInHeadphoneOutputDevice"));
    CFRelease(uid);
    return matches;
}

bool scope_headphone_device_matches(AudioDeviceID device) {
    UInt32 transport = 0;
    UInt32 alive = 0;
    if (!read_uint(device, kAudioDevicePropertyTransportType, kAudioObjectPropertyScopeGlobal, &transport) ||
        transport != kAudioDeviceTransportTypeBuiltIn ||
        !read_uint(device, kAudioDevicePropertyDeviceIsAlive, kAudioObjectPropertyScopeGlobal, &alive) ||
        alive == 0) return false;

    UInt32 connected = 0;
    AudioObjectPropertyAddress jack = {kAudioDevicePropertyJackIsConnected,
                                       kAudioDevicePropertyScopeOutput,
                                       kAudioObjectPropertyElementMain};
    if (AudioObjectHasProperty(device, &jack) &&
        (!read_uint(device, jack.mSelector, jack.mScope, &connected) || connected == 0)) return false;

    size_t stream_count = 0;
    AudioObjectID *streams = copy_audio_ids(device, kAudioDevicePropertyStreams,
                                            kAudioDevicePropertyScopeOutput, &stream_count);
    bool has_channels = false;
    bool all_headphone_terminals = stream_count > 0;
    for (size_t i = 0; i < stream_count; i++) {
        AudioObjectPropertyAddress format = {kAudioStreamPropertyVirtualFormat,
                                             kAudioObjectPropertyScopeGlobal,
                                             kAudioObjectPropertyElementMain};
        AudioStreamBasicDescription description = {0};
        UInt32 size = sizeof(description);
        OSStatus status = AudioObjectGetPropertyData(streams[i], &format, 0, NULL, &size, &description);
        if (status == noErr && description.mChannelsPerFrame > 0) has_channels = true;

        UInt32 terminal = 0;
        if (!read_uint(streams[i], kAudioStreamPropertyTerminalType, kAudioObjectPropertyScopeGlobal,
                       &terminal) || terminal != kAudioStreamTerminalTypeHeadphones) {
            all_headphone_terminals = false;
        }
    }
    free(streams);

    if (!has_channels) return false;
    UInt32 source = 0;
    if (read_uint(device, kAudioDevicePropertyDataSource, kAudioDevicePropertyScopeOutput, &source)) {
        if (source == headphone_data_source || source == kAudioStreamTerminalTypeHeadphones) return true;
        if (source == internal_speaker_data_source || source == kAudioStreamTerminalTypeSpeaker) return false;
    }

    return all_headphone_terminals || is_dedicated_jack(device);
}

OSStatus scope_headphone_device(AudioDeviceID *device, char *message, size_t capacity) {
    *device = kAudioObjectUnknown;
    size_t count = 0;
    AudioObjectID *devices = copy_audio_ids(kAudioObjectSystemObject, kAudioHardwarePropertyDevices,
                                            kAudioObjectPropertyScopeGlobal, &count);
    unsigned int matches = 0;
    for (size_t i = 0; i < count; i++) {
        if (scope_headphone_device_matches(devices[i])) {
            *device = devices[i];
            matches++;
        }
    }
    free(devices);
    if (matches == 1) {
        if (capacity) message[0] = '\0';
        return noErr;
    }
    *device = kAudioObjectUnknown;
    if (capacity) {
        snprintf(message, capacity, "%s", matches > 1
                 ? "More than one built-in headphone route was detected."
                 : "Plug a 3.5 mm cable into the Mac’s headphone jack and try again.");
    }
    return kAudioHardwareBadDeviceError;
}
