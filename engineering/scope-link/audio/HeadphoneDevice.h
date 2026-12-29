#ifndef SCOPE_HEADPHONE_DEVICE_H
#define SCOPE_HEADPHONE_DEVICE_H

#include <CoreAudio/CoreAudio.h>
#include <stdbool.h>
#include <stddef.h>

/* Queries Core Audio without switching the system output or starting playback. */
OSStatus scope_headphone_device(AudioDeviceID *device, char *message, size_t capacity);

/* Recheck eligibility on a control queue. This function is not real-time safe. */
bool scope_headphone_device_matches(AudioDeviceID device);

#endif
