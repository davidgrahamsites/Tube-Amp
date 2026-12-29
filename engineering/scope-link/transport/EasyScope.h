#ifndef EASY_SCOPE_H
#define EASY_SCOPE_H

#include <libusb.h>
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

typedef enum {
    easy_scope_offline,
    easy_scope_standard,
    easy_scope_direct
} EasyScopeMode;

enum { easy_scope_serial_size = 25 };
enum { easy_scope_trace_pending = -2 };

bool easy_scope_matches(const struct libusb_device_descriptor *device,
                        const struct libusb_config_descriptor *config);
int easy_scope_identify(libusb_device_handle *handle, EasyScopeMode *mode,
                        uint8_t serial[easy_scope_serial_size],
                        uint8_t *reply, size_t capacity,
                        char *error, size_t error_capacity);
int easy_scope_screen(libusb_device_handle *handle, EasyScopeMode mode,
                      uint8_t *reply, size_t capacity,
                      char *error, size_t error_capacity);
void easy_scope_disconnect(libusb_device_handle *handle);
bool easy_scope_key(libusb_device_handle *handle, uint8_t key,
                    char *error, size_t error_capacity);
int easy_scope_trace(libusb_device_handle *handle, uint8_t channel,
                     uint8_t *samples, size_t capacity, char *error, size_t error_capacity);

#endif
