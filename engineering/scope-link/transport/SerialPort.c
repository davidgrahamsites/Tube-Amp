#include "SerialPort.h"
#include <errno.h>
#include <fcntl.h>
#include <poll.h>
#include <stdio.h>
#include <string.h>
#include <sys/ioctl.h>
#include <termios.h>
#include <unistd.h>

int supply_port_open(const char *path, char *error, size_t capacity) {
    int fd = open(path, O_RDWR | O_NOCTTY | O_NONBLOCK | O_CLOEXEC | O_NOFOLLOW);
    struct termios options;
    if (fd < 0 || ioctl(fd, TIOCEXCL) < 0 || tcgetattr(fd, &options) < 0) goto fail;
    cfmakeraw(&options);
    options.c_cflag = CLOCAL | CREAD | CS8;
    options.c_cc[VMIN] = 0;
    options.c_cc[VTIME] = 0;
    if (cfsetspeed(&options, B9600) < 0 || tcsetattr(fd, TCSANOW, &options) < 0 ||
        tcflush(fd, TCIFLUSH) < 0) goto fail;
    return fd;
fail:
    snprintf(error, capacity, "Open Instek port: %s", strerror(errno));
    if (fd >= 0) close(fd);
    return -1;
}

int supply_port_exchange(int fd, const char *command, int delay_ms, char *reply,
                         size_t size, char *error, size_t capacity) {
    char line[18];
    int length = snprintf(line, sizeof(line), "%s\r\n", command);
    if (length < 3 || length >= (int)sizeof(line) || strpbrk(command, "\r\n;") ||
        write(fd, line, (size_t)length) != length) {
        snprintf(error, capacity, "Instek write failed. Check the front panel.");
        return -1;
    }
    // The supply specifies a minimum command interval, even for writes without replies.
    usleep((useconds_t)delay_ms * 1000);
    if (!size) return 0;
    size_t used = 0;
    struct pollfd input = { .fd = fd, .events = POLLIN };
    while (used < size) {
        int ready = poll(&input, 1, used ? 50 : 1000);
        if (ready == 0 && used) return (int)used;
        if (ready < 1 || (input.revents & (POLLHUP | POLLERR | POLLNVAL))) break;
        ssize_t received = read(fd, reply + used, size - used);
        if (received <= 0) break;
        used += (size_t)received;
        if (reply[used - 1] == '\n') return (int)used;
    }
    snprintf(error, capacity, "Incomplete Instek reply to %s. Check USB and 9600 baud.", command);
    return -1;
}

void supply_port_close(int fd) {
    close(fd);
}
