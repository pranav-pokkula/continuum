/* CI-only Unix socket transport. Never linked into QNX artifacts. */
#ifndef HOST_TRANSPORT_H
#define HOST_TRANSPORT_H
#include <sys/un.h>
#include <sys/types.h>
#include <stdint.h>
int host_address(struct sockaddr_un *address, pid_t pid);
int host_timeout(int fd, uint64_t nanoseconds);
int host_io(int fd, void *data, size_t length, int sending);
#endif
