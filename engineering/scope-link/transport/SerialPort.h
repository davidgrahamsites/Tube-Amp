#ifndef SCOPE_LINK_SERIAL_PORT_H
#define SCOPE_LINK_SERIAL_PORT_H
#include <stddef.h>

int supply_port_open(const char *path, char *error, size_t capacity);
int supply_port_exchange(int fd, const char *command, int delay_ms, char *reply,
                         size_t size, char *error, size_t capacity);
void supply_port_close(int fd);
#endif
