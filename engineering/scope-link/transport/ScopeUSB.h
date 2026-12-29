#ifndef SCOPE_USB_H
#define SCOPE_USB_H

#include <stddef.h>
#include <stdint.h>

typedef struct ScopeUSB ScopeUSB;

/* Diagnostic text is always terminated when capacity is positive. */
int scope_usb_scan(char *report, size_t capacity);

/* Open the only supported Siglent interface. One caller owns the session. */
ScopeUSB *scope_usb_open(char *error, size_t error_capacity);

/* DG1022 uses a separate USBTMC session. Zero reply capacity means write only. */
ScopeUSB *rigol_usb_open(char *error, size_t error_capacity);
int rigol_usb_exchange(ScopeUSB *device, const char *command, uint8_t *response,
                       size_t response_capacity, char *error, size_t error_capacity);

/* *IDN? and SCDP select identity and screen reads on either protocol. */
int scope_usb_query(ScopeUSB *device, const char *command, uint8_t *response,
                    size_t response_capacity, char *error, size_t error_capacity);

void scope_usb_close(ScopeUSB *device);

/* Valid while the identified session is open. Never sent outside this process. */
const uint8_t *scope_usb_serial(const ScopeUSB *device, size_t *length);
int scope_usb_has_panel(const ScopeUSB *device);
int scope_usb_press(ScopeUSB *device, uint8_t key, char *error, size_t error_capacity);
/* A consumed, temporarily empty channel record may be requested again. */
enum { scope_usb_trace_pending = -2 };
int scope_usb_trace(ScopeUSB *device, uint8_t channel, uint8_t *samples, size_t capacity,
                    char *error, size_t error_capacity);
int scope_usb_scales(ScopeUSB *device, uint8_t *bytes, size_t capacity,
                     char *error, size_t error_capacity);

#endif
