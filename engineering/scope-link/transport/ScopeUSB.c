#include "ScopeUSB.h"
#include "EasyScope.h"

#include <libusb.h>
#include <stdarg.h>
#include <stdbool.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <strings.h>
#include <unistd.h>

enum {
    siglent_vendor = 0xf4ec,
    rigol_vendor = 0x1ab1,
    tmc_interface_class = 0xfe,
    tmc_subclass = 3,
    tmc_message_out = 1,
    tmc_message_in = 2,
    tmc_end_of_message = 1,
    tmc_header_size = 12,
    usb_timeout_ms = 1500,
    reply_chunk = 32768,
    maximum_reply = 4 * 1024 * 1024,
};

typedef struct {
    uint8_t number;
    uint8_t alternate;
    uint8_t in;
    uint8_t out;
    bool legacy;
} Interface;

struct ScopeUSB {
    libusb_context *context;
    libusb_device_handle *handle;
    Interface interface;
    uint8_t tag;
    bool failed;
    bool rigol;
    EasyScopeMode legacy_mode;
    uint8_t serial[easy_scope_serial_size];
};

static void report_error(char *error, size_t capacity, const char *format, ...) {
    if (capacity == 0) return;
    va_list args;
    va_start(args, format);
    vsnprintf(error, capacity, format, args);
    va_end(args);
}

static void append_report(char *text, size_t capacity, const char *format, ...) {
    if (capacity == 0) return;
    size_t used = strlen(text);
    va_list args;
    va_start(args, format);
    vsnprintf(text + used, capacity - used, format, args);
    va_end(args);
}

static bool is_tmc(const struct libusb_interface_descriptor *descriptor) {
    return descriptor->bInterfaceClass == tmc_interface_class &&
           descriptor->bInterfaceSubClass == tmc_subclass &&
           descriptor->bInterfaceProtocol <= 1;
}

static bool get_tmc_interface(const struct libusb_config_descriptor *configuration,
                              Interface *result) {
    for (uint8_t i = 0; i < configuration->bNumInterfaces; i++) {
        const struct libusb_interface *interface = &configuration->interface[i];
        for (int j = 0; j < interface->num_altsetting; j++) {
            const struct libusb_interface_descriptor *alternate = &interface->altsetting[j];
            if (!is_tmc(alternate)) continue;
            Interface candidate = {
                .number = alternate->bInterfaceNumber,
                .alternate = alternate->bAlternateSetting,
            };
            for (uint8_t k = 0; k < alternate->bNumEndpoints; k++) {
                const struct libusb_endpoint_descriptor *endpoint = &alternate->endpoint[k];
                if ((endpoint->bmAttributes & LIBUSB_TRANSFER_TYPE_MASK) != LIBUSB_TRANSFER_TYPE_BULK) {
                    continue;
                }
                if (endpoint->bEndpointAddress & LIBUSB_ENDPOINT_IN) {
                    candidate.in = endpoint->bEndpointAddress;
                } else {
                    candidate.out = endpoint->bEndpointAddress;
                }
            }
            if (candidate.in && candidate.out) {
                *result = candidate;
                return true;
            }
        }
    }
    return false;
}

static void read_usb_string(libusb_device_handle *handle, uint8_t index,
                            char *output, size_t capacity) {
    output[0] = '\0';
    if (!index) return;
    int length = libusb_get_string_descriptor_ascii(handle, index,
                                                   (unsigned char *)output, (int)capacity);
    if (length < 0) output[0] = '\0';
}

static bool identify_vendor(libusb_device *device, const struct libusb_device_descriptor *descriptor,
                            bool print_product, char product[128]) {
    product[0] = '\0';
    bool known_vendor = descriptor->idVendor == siglent_vendor;
    if (known_vendor && !print_product) return true;

    // Device strings can identify legacy units with a different vendor ID.
    libusb_device_handle *handle = NULL;
    if (libusb_open(device, &handle) != 0) return known_vendor;
    char manufacturer[128];
    read_usb_string(handle, descriptor->iManufacturer, manufacturer, sizeof(manufacturer));
    read_usb_string(handle, descriptor->iProduct, product, 128);
    libusb_close(handle);
    return known_vendor || strcasestr(manufacturer, "siglent") ||
           strcasestr(product, "siglent") || strcasestr(product, "sds1062cm");
}

int scope_usb_scan(char *report, size_t capacity) {
    if (capacity > 0) report[0] = '\0';
    libusb_context *context = NULL;
    int status = libusb_init(&context);
    if (status < 0) {
        report_error(report, capacity, "USB initialization failed: %s", libusb_error_name(status));
        return -1;
    }
    libusb_device **devices = NULL;
    ssize_t total = libusb_get_device_list(context, &devices);
    if (total < 0) {
        report_error(report, capacity, "USB enumeration failed: %s", libusb_error_name((int)total));
        libusb_exit(context);
        return -1;
    }

    int candidates = 0;
    for (ssize_t i = 0; i < total; i++) {
        struct libusb_device_descriptor descriptor;
        if (libusb_get_device_descriptor(devices[i], &descriptor) != 0) continue;
        struct libusb_config_descriptor *configuration = NULL;
        bool active = libusb_get_active_config_descriptor(devices[i], &configuration) == 0;
        if (!active) libusb_get_config_descriptor(devices[i], 0, &configuration);

        Interface interface;
        bool tmc = configuration && get_tmc_interface(configuration, &interface);
        bool legacy = easy_scope_matches(&descriptor, configuration);
        char product[128];
        bool siglent = identify_vendor(devices[i], &descriptor, true, product);
        if (siglent || tmc || descriptor.idVendor == rigol_vendor) {
            if (candidates++) append_report(report, capacity, "\n");
            const char *protocol = tmc ? "USBTMC" : "unsupported interface";
            if (legacy) protocol = "EasyScope USB";
            append_report(report, capacity, "%04X:%04X %s%s · %s\n", descriptor.idVendor,
                          descriptor.idProduct, product[0] ? product : "USB device",
                          siglent ? " (Siglent candidate)" :
                          descriptor.idVendor == rigol_vendor ? " (Rigol candidate)" : " (other instrument)",
                          protocol);
            if (configuration) {
                append_report(report, capacity, "  Configuration %u%s\n",
                              configuration->bConfigurationValue, active ? "" : " (inactive)");
                for (uint8_t j = 0; j < configuration->bNumInterfaces; j++) {
                    const struct libusb_interface *item = &configuration->interface[j];
                    for (int k = 0; k < item->num_altsetting; k++) {
                        const struct libusb_interface_descriptor *alt = &item->altsetting[k];
                        append_report(report, capacity, "  Interface %u alt %u: %02X/%02X/%02X",
                                      alt->bInterfaceNumber, alt->bAlternateSetting, alt->bInterfaceClass,
                                      alt->bInterfaceSubClass, alt->bInterfaceProtocol);
                        for (uint8_t n = 0; n < alt->bNumEndpoints; n++) {
                            append_report(report, capacity, " ep %02X", alt->endpoint[n].bEndpointAddress);
                        }
                        append_report(report, capacity, "\n");
                    }
                }
            }
        }
        libusb_free_config_descriptor(configuration);
    }
    libusb_free_device_list(devices, 1);
    libusb_exit(context);
    if (!candidates) {
        report_error(report, capacity, "No Siglent or USBTMC interface detected. Check the data cable "
                                       "and select Computer under Utility → Back USB on the scope.");
    }
    return candidates;
}

static ScopeUSB *open_instrument(bool rigol, char *error, size_t error_capacity) {
    libusb_context *context = NULL;
    int status = libusb_init(&context);
    if (status != 0) {
        report_error(error, error_capacity, "USB initialization failed: %s", libusb_error_name(status));
        return NULL;
    }
    libusb_device **devices = NULL;
    ssize_t total = libusb_get_device_list(context, &devices);
    if (total < 0) {
        report_error(error, error_capacity, "USB enumeration failed: %s", libusb_error_name((int)total));
        libusb_exit(context);
        return NULL;
    }

    libusb_device *match = NULL;
    Interface selected = {0};
    unsigned int matches = 0;
    bool saw_vendor = false;
    for (ssize_t i = 0; i < total; i++) {
        struct libusb_device_descriptor descriptor;
        if (libusb_get_device_descriptor(devices[i], &descriptor) != 0) continue;
        char product[128];
        if (rigol) {
            if (descriptor.idVendor != rigol_vendor) continue;
        } else if (!identify_vendor(devices[i], &descriptor, false, product)) {
            continue;
        }
        saw_vendor = true;

        struct libusb_config_descriptor *configuration = NULL;
        if (libusb_get_active_config_descriptor(devices[i], &configuration) != 0) continue;
        Interface candidate = {0};
        bool tmc = get_tmc_interface(configuration, &candidate);
        candidate.legacy = !rigol && easy_scope_matches(&descriptor, configuration);
        libusb_free_config_descriptor(configuration);
        if (tmc || candidate.legacy) {
            match = devices[i];
            selected = candidate;
            matches++;
        }
    }

    libusb_device_handle *handle = NULL;
    if (matches == 1) status = libusb_open(match, &handle);
    libusb_free_device_list(devices, 1);
    const char *name = rigol ? "Rigol" : "Siglent";
    if (matches == 0) {
        report_error(error, error_capacity, saw_vendor
                     ? "Unsupported %s USB interface. Check Scan USB."
                     : "No %s USB instrument found. Check the rear USB data cable.", name);
    } else if (matches > 1) {
        report_error(error, error_capacity, "Connect only one %s USB instrument.", name);
    } else if (status != 0) {
        report_error(error, error_capacity, "Could not open %s: %s", name, libusb_error_name(status));
    }
    if (!handle) {
        libusb_exit(context);
        return NULL;
    }

    status = libusb_claim_interface(handle, selected.number);
    if (status != 0) {
        report_error(error, error_capacity, "Could not claim the USB interface: %s", libusb_error_name(status));
        libusb_close(handle);
        libusb_exit(context);
        return NULL;
    }
    if (selected.alternate != 0) {
        status = libusb_set_interface_alt_setting(handle, selected.number, selected.alternate);
        if (status != 0) {
            report_error(error, error_capacity, "Could not select the USB alternate setting: %s",
                         libusb_error_name(status));
            libusb_release_interface(handle, selected.number);
            libusb_close(handle);
            libusb_exit(context);
            return NULL;
        }
    }

    ScopeUSB *device = calloc(1, sizeof(*device));
    if (!device) {
        report_error(error, error_capacity, "Could not allocate a USB session.");
        libusb_release_interface(handle, selected.number);
        libusb_close(handle);
        libusb_exit(context);
        return NULL;
    }
    device->rigol = rigol;
    device->context = context;
    device->handle = handle;
    device->interface = selected;
    return device;
}

ScopeUSB *scope_usb_open(char *error, size_t error_capacity) {
    return open_instrument(false, error, error_capacity);
}

ScopeUSB *rigol_usb_open(char *error, size_t error_capacity) {
    return open_instrument(true, error, error_capacity);
}

static uint8_t next_tag(ScopeUSB *device) {
    device->tag = device->tag == UINT8_MAX ? 1 : device->tag + 1;
    return device->tag;
}

static void build_header(uint8_t *buffer, uint8_t message, uint8_t tag, uint32_t length,
                         uint8_t attributes) {
    memset(buffer, 0, tmc_header_size);
    buffer[0] = message;
    buffer[1] = tag;
    buffer[2] = (uint8_t)~tag;
    for (unsigned int i = 0; i < 4; i++) buffer[4 + i] = (uint8_t)(length >> (i * 8));
    buffer[8] = attributes;
}

static size_t payload_size(const uint8_t *header) {
    return (size_t)header[4] | ((size_t)header[5] << 8) |
           ((size_t)header[6] << 16) | ((size_t)header[7] << 24);
}

static size_t padded_size(size_t length) {
    return (length + 3) & ~(size_t)3;
}

static bool send_message(ScopeUSB *device, uint8_t *bytes, size_t length,
                         char *error, size_t error_capacity) {
    int actual = 0;
    int status = libusb_bulk_transfer(device->handle, device->interface.out, bytes, (int)length,
                                      &actual, usb_timeout_ms);
    if (status == 0 && (size_t)actual == length) return true;
    report_error(error, error_capacity, "USB send failed: %s",
                 status == 0 ? "short transfer" : libusb_error_name(status));
    device->failed = true;
    return false;
}

static int tmc_exchange(ScopeUSB *device, const char *command, uint8_t *response,
                        size_t response_capacity, char *error, size_t error_capacity);

int scope_usb_query(ScopeUSB *device, const char *command, uint8_t *response,
                    size_t response_capacity, char *error, size_t error_capacity) {
    if (!device || device->rigol || device->failed) {
        report_error(error, error_capacity, "Reconnect the scope before trying another USB request.");
        return -1;
    }
    if (strcmp(command, "*IDN?") != 0 && strcmp(command, "SCDP") != 0) {
        report_error(error, error_capacity, "The USB transport accepts identity and display reads only.");
        return -1;
    }
    if (!response || response_capacity == 0 || response_capacity > maximum_reply) {
        report_error(error, error_capacity, "Invalid USB reply buffer size.");
        return -1;
    }

    if (device->interface.legacy) {
        int count;
        if (strcmp(command, "*IDN?") == 0 && device->legacy_mode == easy_scope_offline) {
            count = easy_scope_identify(device->handle, &device->legacy_mode, device->serial, response,
                                        response_capacity, error, error_capacity);
        } else if (strcmp(command, "SCDP") == 0 && device->legacy_mode != easy_scope_offline) {
            count = easy_scope_screen(device->handle, device->legacy_mode, response,
                                      response_capacity, error, error_capacity);
        } else {
            report_error(error, error_capacity, "Reconnect to start an EasyScope session.");
            return -1;
        }
        device->failed = count < 0;
        return count;
    }

    return tmc_exchange(device, command, response, response_capacity, error, error_capacity);
}

int rigol_usb_exchange(ScopeUSB *device, const char *command, uint8_t *response,
                       size_t response_capacity, char *error, size_t error_capacity) {
    // A missed reply must not prevent an OFF attempt. Keep failed sessions
    // marked failed so the app reports any unconfirmed shutdown.
    bool off = command && !response_capacity &&
               (!strcmp(command, "OUTP OFF") || !strcmp(command, "OUTP:CH2 OFF"));
    if (!device || !device->rigol || (device->failed && !off) || !command || !command[0] ||
        strlen(command) > 127 || strpbrk(command, "\r\n;") || response_capacity > maximum_reply ||
        (response_capacity > 0 && !response)) {
        report_error(error, error_capacity, "Invalid Rigol request or disconnected device.");
        return -1;
    }
    return tmc_exchange(device, command, response, response_capacity, error, error_capacity);
}

static int tmc_exchange(ScopeUSB *device, const char *command, uint8_t *response,
                        size_t response_capacity, char *error, size_t error_capacity) {
    size_t length = strlen(command) + 1;
    uint8_t out[tmc_header_size + 128] = {0};
    build_header(out, tmc_message_out, next_tag(device), (uint32_t)length, tmc_end_of_message);
    memcpy(out + tmc_header_size, command, length - 1);
    out[tmc_header_size + length - 1] = '\n';
    if (!send_message(device, out, tmc_header_size + padded_size(length), error, error_capacity)) {
        return -1;
    }

    // This DG1022 drops a read request sent immediately after a query.
    // Wait before requesting a reply. Never repeat a write to recover a timeout.
    if (device->rigol) usleep(120000);
    if (response_capacity == 0) return 0;
    size_t received = 0;
    uint8_t in[tmc_header_size + reply_chunk];
    while (received < response_capacity) {
        size_t request_size = response_capacity - received;
        size_t limit = device->rigol ? 64 : reply_chunk;
        if (request_size > limit) request_size = limit;
        uint8_t tag = next_tag(device);
        build_header(out, tmc_message_in, tag, (uint32_t)request_size, 0);
        if (!send_message(device, out, tmc_header_size, error, error_capacity)) return -1;

        int actual = 0;
        int status = libusb_bulk_transfer(device->handle, device->interface.in, in,
                                          (int)(tmc_header_size + padded_size(request_size)),
                                          &actual, usb_timeout_ms);
        if (status != 0) {
            report_error(error, error_capacity, "USB reply failed: %s", libusb_error_name(status));
            device->failed = true;
            return -1;
        }
        if (actual < tmc_header_size || in[0] != tmc_message_in || in[1] != tag ||
            in[2] != (uint8_t)~tag) {
            report_error(error, error_capacity, "USB reply header did not match the request.");
            device->failed = true;
            return -1;
        }
        size_t count = payload_size(in);
        bool end = (in[8] & tmc_end_of_message) != 0;
        if (count > request_size || count > (size_t)(actual - tmc_header_size) || (count == 0 && !end)) {
            report_error(error, error_capacity, "USB reply payload did not match its declared size.");
            device->failed = true;
            return -1;
        }
        memcpy(response + received, in + tmc_header_size, count);
        received += count;
        if (end) return (int)received;
    }

    report_error(error, error_capacity, "USB reply exceeded the available buffer.");
    device->failed = true;
    return -1;
}

const uint8_t *scope_usb_serial(const ScopeUSB *device, size_t *length) {
    if (!device || !length || device->legacy_mode == easy_scope_offline) return NULL;
    *length = sizeof(device->serial);
    return device->serial;
}

int scope_usb_has_panel(const ScopeUSB *device) {
    return device && !device->failed && device->legacy_mode == easy_scope_direct;
}

int scope_usb_press(ScopeUSB *device, uint8_t key, char *error, size_t error_capacity) {
    if (!scope_usb_has_panel(device)) {
        report_error(error, error_capacity, "No compatible panel is connected.");
        return 0;
    }
    device->failed = !easy_scope_key(device->handle, key, error, error_capacity);
    return !device->failed;
}

int scope_usb_trace(ScopeUSB *device, uint8_t channel, uint8_t *samples, size_t capacity,
                    char *error, size_t error_capacity) {
    if (!scope_usb_has_panel(device) || (channel != 1 && channel != 2) || !samples) {
        report_error(error, error_capacity, "A two-channel EasyScope session is required.");
        return -1;
    }
    int count = easy_scope_trace(device->handle, channel, samples, capacity, error, error_capacity);
    if (count == easy_scope_trace_pending) {
        report_error(error, error_capacity, "Waiting for a new trace.");
        return count;
    }
    device->failed = count < 0;
    return count;
}

int scope_usb_scales(ScopeUSB *device, uint8_t *bytes, size_t capacity,
                     char *error, size_t error_capacity) {
    if (!scope_usb_has_panel(device) || !bytes || capacity < 72) return -1;
    int size = easy_scope_trace(device->handle, 0, bytes, capacity, error, error_capacity);
    device->failed = size < 0;
    return size;
}

void scope_usb_close(ScopeUSB *device) {
    if (!device) return;
    if (device->legacy_mode != easy_scope_offline) easy_scope_disconnect(device->handle);
    libusb_release_interface(device->handle, device->interface.number);
    libusb_close(device->handle);
    libusb_exit(device->context);
    free(device);
}
