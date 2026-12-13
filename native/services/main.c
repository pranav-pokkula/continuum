#include "continuum.h"

#include <errno.h>
#include <limits.h>
#include <stdio.h>
#include <stdlib.h>
#include <sys/neutrino.h>
#include <time.h>
#include <unistd.h>

#ifndef SERVICE_ROLE
#error build the service with its role and version
#endif

int main(int argc, char **argv)
{
    if (argc != 2) return 64;
    char *end;
    long owner = strtol(argv[1], &end, 10);
    if (*end || owner <= 1 || owner > INT_MAX || (pid_t)owner != getppid()) return 64;
    int chid = ChannelCreate(_NTO_CHF_SENDER_LEN);
    if (chid == -1) { perror("ChannelCreate"); return 70; }
    if (write(STDOUT_FILENO, &chid, sizeof(chid)) != sizeof(chid)) return 70;
    close(STDOUT_FILENO);
    while (getppid() == (pid_t)owner) {
        union { struct request req; struct _pulse pulse; } message;
        struct _msg_info info;
        uint64_t ns = 1000000000ULL;
        if (TimerTimeout(CLOCK_MONOTONIC, _NTO_TIMEOUT_RECEIVE, NULL, &ns, NULL) == -1) {
            perror("TimerTimeout"); break;
        }
        rcvid_t id = MsgReceive(chid, &message, sizeof(message), &info);
        if (id == -1) {
            if (errno == EINTR || errno == ETIMEDOUT) continue;
            perror("MsgReceive"); break;
        }
        if (!id) continue;
        const struct request *req = &message.req;
        if (info.srcmsglen != (ssize_t)sizeof(*req) || req->magic != MAGIC) {
            MsgError(id, EPROTO); continue;
        }
        if (info.pid != (pid_t)owner && req->op != SAMPLE && req->op != THRESHOLD) {
            MsgError(id, EPERM); continue;
        }
        struct reply reply = {.magic = MAGIC, .role = SERVICE_ROLE, .version = SERVICE_VERSION};
        if (req->op == WITHHOLD_REPLY) continue;
        if (req->op != IDENTIFY && req->op != SHUTDOWN) {
            switch (SERVICE_ROLE) {
            case SENSOR: sensor_operation(SERVICE_VERSION, req, &reply); break;
            case CONTROLLER: controller_operation(SERVICE_VERSION, req, &reply); break;
            case CONFIG: reply.status = config_operation(req->op, SERVICE_VERSION, &reply); break;
            }
        }
        MsgReply(id, 0, &reply, sizeof(reply));
        if (req->op == SHUTDOWN) break;
    }
    ChannelDestroy(chid);
    return 0;
}
