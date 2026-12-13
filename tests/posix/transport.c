#include "continuum.h"
#include "transport.h"
#include <errno.h>
#include <stdio.h>
#include <string.h>
#include <sys/socket.h>
#include <sys/time.h>
#include <unistd.h>

int host_address(struct sockaddr_un *address, pid_t pid)
{
    memset(address, 0, sizeof(*address));
    address->sun_family = AF_UNIX;
    return snprintf(address->sun_path, sizeof(address->sun_path), "svc-%ld.sock", (long)pid);
}

int host_timeout(int fd, uint64_t ns)
{
    struct timeval tv = {(time_t)(ns / 1000000000), (suseconds_t)((ns % 1000000000) / 1000)};
    if (setsockopt(fd, SOL_SOCKET, SO_RCVTIMEO, &tv, sizeof(tv))) return -1;
    return setsockopt(fd, SOL_SOCKET, SO_SNDTIMEO, &tv, sizeof(tv));
}

int host_io(int fd, void *data, size_t length, int sending)
{
    unsigned char *p = data;
    while (length) {
        ssize_t n = sending ? send(fd, p, length, 0) : recv(fd, p, length, 0);
        if (n < 0 && errno == EINTR) continue;
        if (n <= 0) {
            if (n == 0) errno = ECONNRESET;
            if (errno == EAGAIN || errno == EWOULDBLOCK) errno = ETIMEDOUT;
            return -1;
        }
        p += n;
        length -= (size_t)n;
    }
    return 0;
}

int exchange(struct endpoint to, const struct request *req, struct reply *reply, uint64_t ns)
{
    struct sockaddr_un address;
    struct request copy = *req;
    host_address(&address, to.pid);
    int fd = socket(AF_UNIX, SOCK_STREAM, 0);
    if (fd < 0) return -1;
    int rc = host_timeout(fd, ns);
    if (!rc) rc = connect(fd, (struct sockaddr *)&address, sizeof(address));
    if (!rc) rc = host_io(fd, &copy, sizeof(copy), 1);
    if (!rc) rc = host_io(fd, reply, sizeof(*reply), 0);
    if (!rc && reply->magic != MAGIC) { errno = EPROTO; rc = -1; }
    int saved = errno;
    close(fd);
    errno = saved;
    return rc;
}

const char *result_name(int code)
{
    switch (code) {
    case OK: return "ok";
    case WIRE_UNSUPPORTED: return "wire_unsupported";
    case SCHEMA_UNSUPPORTED: return "schema_unsupported";
    case INVALID_DATA: return "invalid_application_record";
    case NO_SNAPSHOT: return "snapshot_missing";
    case BAD_OPERATION: return "unsupported_operation";
    case UNEXPECTED_VALUE: return "semantic_mismatch";
    case IO_FAILURE: return "state_io_error";
    case IPC_FAILURE: return "ipc_unavailable";
    default: return "invalid_reply";
    }
}
