#include "EasyScope.h"
#include <stdio.h>
#include <string.h>
#include <unistd.h>

// Legacy DSOPPV20 framing. See the protocol references and unit checks in CONTEXT.md.
enum {
    identify = 0x01, disconnect_scope = 0x02, panel_key = 0x04, waveform = 0x05,
    begin_screen = 0x0b, screen_block = 0x0c, end_screen = 0x0d,
    command_pipe = 0x03, request_pipe = 0x05, reply_pipe = 0x86,
    usb_page = 512, block_size = 4000, block_header = 28, usb_timeout = 1600
};

typedef struct {
    libusb_device_handle *handle;
    char *error;
    size_t error_capacity;
    uint8_t reply[4096];
    bool direct;
    uint8_t key;
    uint8_t channel;
} Exchange;

bool easy_scope_matches(const struct libusb_device_descriptor *device,
                        const struct libusb_config_descriptor *config) {
    if (device->idVendor != 0xf4ec || device->idProduct != 0xee38 ||
        !config || config->bConfigurationValue != 1 || config->bNumInterfaces != 1 ||
        config->interface[0].num_altsetting != 1) return false;
    const struct libusb_interface_descriptor *alt = config->interface[0].altsetting;
    if (alt->bInterfaceNumber != 0 || alt->bAlternateSetting != 0 ||
        alt->bInterfaceClass != 0xdc || alt->bInterfaceSubClass != 0xa1 ||
        alt->bInterfaceProtocol != 0xb5 || alt->bNumEndpoints != 4) return false;

    const uint8_t pipes[] = {0x84, command_pipe, reply_pipe, request_pipe};
    for (size_t i = 0; i < sizeof(pipes); i++) {
        const struct libusb_endpoint_descriptor *ep = &alt->endpoint[i];
        if (ep->bEndpointAddress != pipes[i]) return false;
        if (ep->bEndpointAddress != 0x84 &&
            (ep->bmAttributes & LIBUSB_TRANSFER_TYPE_MASK) != LIBUSB_TRANSFER_TYPE_BULK) return false;
    }
    return true;
}

static uint32_t big32(const uint8_t *p) {
    return ((uint32_t)p[0] << 24) | ((uint32_t)p[1] << 16) | ((uint32_t)p[2] << 8) | p[3];
}

static bool transfer(Exchange *io, uint8_t endpoint, uint8_t *buffer, int length) {
    int count = 0;
    int result = libusb_bulk_transfer(io->handle, endpoint, buffer, length, &count, usb_timeout);
    if (result == 0 && count == length) return true;
    snprintf(io->error, io->error_capacity, "EasyScope USB %02X: %s. Reconnect the scope.",
             endpoint, result ? libusb_error_name(result) : "incomplete transfer");
    return false;
}

// Comm uses little-endian physical and useful lengths. The instrument payload uses big endian.
static bool announce(Exchange *io, bool read, int padded, int useful) {
    uint8_t packet[64] = "Comm";
    packet[4] = read ? 8 : 7;
    packet[5] = read ? 0x80 : 0;
    packet[6] = (uint8_t)padded;
    packet[7] = (uint8_t)(padded >> 8);
    packet[8] = (uint8_t)useful;
    packet[9] = (uint8_t)(useful >> 8);
    return transfer(io, command_pipe, packet, sizeof(packet));
}

static bool receive(Exchange *io, uint8_t *buffer, int useful) {
    int padded = ((useful + usb_page - 1) / usb_page) * usb_page;
    if (!announce(io, true, padded, useful)) return false;
    if (!io->direct) usleep(1000);
    return transfer(io, reply_pipe, buffer, padded);
}

static bool send_request(Exchange *io, uint8_t operation, uint32_t index) {
    uint8_t packet[64] = "DSOPPV20";
    packet[11] = operation == screen_block ? 8 : 4;
    packet[13] = operation;
    if (operation == waveform) packet[16] = io->channel;
    if (operation == panel_key) {
        packet[16] = io->key;
        packet[17] = 1; // One press or one detent. Never replay a key.
    }
    packet[20] = (uint8_t)(index >> 24);
    packet[21] = (uint8_t)(index >> 16);
    packet[22] = (uint8_t)(index >> 8);
    packet[23] = (uint8_t)index;
    // The end command uses a 24-byte envelope, despite its four-byte body.
    if (!announce(io, false, sizeof(packet), operation >= screen_block ? 24 : 20)) return false;
    if (!io->direct) usleep(1000);
    return transfer(io, request_pipe, packet, sizeof(packet));
}

static bool matches_operation(const uint8_t *header, uint8_t operation) {
    return !memcmp(header, "DSOPPV20", 8) && header[12] == 1 && header[13] == operation;
}

static bool request(Exchange *io, uint8_t operation, uint32_t index) {
    if (!send_request(io, operation, index)) return false;
    if (operation == screen_block) usleep(12000);
    else if (operation == panel_key) {
        if (io->key == 0x14) sleep(5); // AUTO can take several seconds.
        else usleep(100000);
    }
    else if (operation == begin_screen) usleep(io->direct ? 120000 : 350000);
    else if (operation == end_screen) usleep(io->direct ? 25000 : 150000);
    else usleep(600000);

    uint8_t header[usb_page];
    if (!receive(io, header, 16)) return false;
    uint32_t size = big32(header + 8);
    if (!matches_operation(header, operation) || size > sizeof(io->reply) - 16) {
        snprintf(io->error, io->error_capacity, "EasyScope request %02X/%u received %02X %02X, size %u.",
                 operation, index, header[12], header[13], size);
        return false;
    }
    // Screen end returns only its header a second time.
    if (operation == end_screen) usleep(io->direct ? 17000 : 100000);
    int length = operation == end_screen ? 16 : 16 + (int)size;
    if (!receive(io, io->reply, length)) return false;
    if (memcmp(header, io->reply, 16)) {
        snprintf(io->error, io->error_capacity, "EasyScope reply changed during transfer.");
        return false;
    }
    return true;
}

void easy_scope_disconnect(libusb_device_handle *handle) {
    char ignored[128];
    Exchange io = {.handle = handle, .error = ignored, .error_capacity = sizeof(ignored)};
    request(&io, disconnect_scope, 0);
}

int easy_scope_identify(libusb_device_handle *handle, EasyScopeMode *mode,
                        uint8_t serial[easy_scope_serial_size],
                        uint8_t *reply, size_t capacity,
                        char *error, size_t error_capacity) {
    Exchange io = {.handle = handle, .error = error, .error_capacity = error_capacity};
    if (!request(&io, identify, 0)) return -1;
    // The scope returns an SDS serial number at 18 and firmware at 43, with no model text.
    const uint8_t *version = io.reply + 43;
    size_t length = strnlen((const char *)version, 20);
    if (big32(io.reply + 8) != 80 || memcmp(io.reply + 18, "SDS", 3) ||
        length == 0 || length == 20 || version[0] < '0' || version[0] > '9' ||
        strspn((const char *)version, "0123456789.-ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz") != length) {
        snprintf(error, error_capacity, "Unrecognized EasyScope instrument identity.");
        easy_scope_disconnect(handle);
        return -1;
    }
    int count = snprintf((char *)reply, capacity, "Siglent SDS / FW %s / EasyScope USB", version);
    if (count < 0 || (size_t)count >= capacity) {
        snprintf(error, error_capacity, "Insufficient space for the scope identity.");
        easy_scope_disconnect(handle);
        return -1;
    }
    // Limit shorter timings and fixed-length block reads to the tested identity.
    bool tested = io.reply[16] == 0 && io.reply[17] == 0x84 &&
                  strcmp((const char *)version, "3.01.01.22") == 0;
    memcpy(serial, io.reply + 18, easy_scope_serial_size);
    *mode = tested ? easy_scope_direct : easy_scope_standard;
    return count;
}

bool easy_scope_key(libusb_device_handle *handle, uint8_t key,
                    char *error, size_t error_capacity) {
    Exchange io = {.handle = handle, .error = error, .error_capacity = error_capacity,
                   .key = key};
    if (!request(&io, panel_key, 0)) return false;
    if (big32(io.reply + 8) != 72 || io.reply[16] != 0) {
        snprintf(error, error_capacity, "Panel command unconfirmed. Check the scope.");
        return false;
    }
    return true;
}

// Short single-channel record. The wire payload contains padding after the samples.
int easy_scope_trace(libusb_device_handle *handle, uint8_t channel,
                     uint8_t *samples, size_t capacity, char *error, size_t error_capacity) {
    Exchange io = {.handle = handle, .error = error, .error_capacity = error_capacity,
                   .direct = true, .channel = channel};
    uint8_t header[usb_page], response[32768];
    if (!send_request(&io, waveform, 0)) return -1;
    usleep(38000);
    if (!receive(&io, header, 16)) return -1;
    uint32_t size = big32(header + 8);
    if (!matches_operation(header, waveform) || size < 8 || size > sizeof(response) - 16) {
        snprintf(error, error_capacity, "Invalid trace header.");
        return -1;
    }
    if (!receive(&io, response, (int)size + 16)) return -1;
    // Selector zero returns status and scales, not channel samples.
    if (!channel && size >= 72 && !memcmp(header, response, 16) &&
        !response[16] && !response[17] && capacity >= 72) {
        memcpy(samples, response + 16, 72);
        return 72;
    }
    uint32_t count = big32(response + 20);
    // During a range change the instrument can acknowledge the read before
    // the new record is ready. Only a fully consumed reply can be retried.
    if (channel && !memcmp(header, response, 16) && response[17] == channel &&
        (response[16] != 0 || count == 0)) return easy_scope_trace_pending;
    if (!channel || memcmp(header, response, 16) || response[16] || response[17] != channel ||
        !count || count > size - 8 || count > capacity) {
        snprintf(error, error_capacity, "No valid CH%u trace. Check the channel and RUN/STOP.", channel);
        return -1;
    }
    memcpy(samples, response + 24, count);
    return (int)count;
}

static bool get_block(Exchange *io, uint32_t index) {
    if (!io->direct) return request(io, screen_block, index);

    // Each block already contains its header. Read both in one transfer.
    // An early read may still contain the previous block or the frame opener.
    if (!send_request(io, screen_block, index)) return false;
    usleep(8200);
    if (!receive(io, io->reply, 4032)) return false;
    if (matches_operation(io->reply, screen_block) &&
        big32(io->reply + 8) == 4016 && big32(io->reply + 16) == index) return true;

    // Send the same request again with conservative timing and full header checks.
    io->direct = false;
    bool recovered = request(io, screen_block, index);
    io->direct = true;
    return recovered;
}

static int read_bitmap(Exchange *io, uint8_t *output, size_t capacity) {
    uint32_t padded = big32(io->reply + 20);
    if (big32(io->reply + 8) != 12 || padded < 54 || padded > capacity) {
        snprintf(io->error, io->error_capacity, "Invalid EasyScope screen size (%u, %u).",
                 big32(io->reply + 8), padded);
        return -1;
    }

    uint32_t length = padded;
    uint32_t received = 0;
    for (uint32_t index = 0; received < length; index++) {
        if (!get_block(io, index)) return -1;
        uint32_t count = big32(io->reply + 20);
        const uint8_t *data = io->reply + block_header;
        if (big32(io->reply + 16) != index || count > block_size ||
            count + block_header > big32(io->reply + 8) + 16 ||
            (count < block_size && count < length - received)) {
            snprintf(io->error, io->error_capacity, "Invalid EasyScope display block %u.", index);
            return -1;
        }
        uint32_t checksum = big32(io->reply + 24);
        for (uint32_t i = 0; i < count; i++) checksum += data[i];
        if (checksum != 0) {
            snprintf(io->error, io->error_capacity, "EasyScope checksum failed on block %u.", index);
            return -1;
        }
        if (index == 0) {
            length = data[2] | ((uint32_t)data[3] << 8) |
                     ((uint32_t)data[4] << 16) | ((uint32_t)data[5] << 24);
            if (memcmp(data, "BM", 2) || length < 54 || length > padded || padded - length > 3) {
                snprintf(io->error, io->error_capacity, "Invalid EasyScope bitmap header.");
                return -1;
            }
        }
        if (count > length - received) count = length - received;
        memcpy(output + received, data, count);
        received += count;
    }
    return (int)length;
}

int easy_scope_screen(libusb_device_handle *handle, EasyScopeMode mode,
                      uint8_t *reply, size_t capacity,
                      char *error, size_t error_capacity) {
    Exchange io = {.handle = handle, .error = error, .error_capacity = error_capacity,
                   .direct = mode == easy_scope_direct};
    // This firmware sometimes acknowledges an image request with a zero
    // length while the display is busy. Close the empty frame before retrying.
    for (int attempt = 0; attempt < 3; attempt++) {
        if (!request(&io, begin_screen, 0)) return -1;
        if (big32(io.reply + 8) != 12 || big32(io.reply + 20) != 0) break;
        if (!request(&io, end_screen, 0)) return -1;
        if (attempt == 2) {
            snprintf(error, error_capacity, "The scope display is busy.");
            return -1;
        }
        usleep(250000);
    }
    int count = read_bitmap(&io, reply, capacity);
    // Release the frozen bitmap even if decoding failed, retaining the first error.
    char ignored[128];
    if (count < 0) {
        io.error = ignored;
        io.error_capacity = sizeof(ignored);
    }
    if (!request(&io, end_screen, 0)) return -1;
    return count;
}
