#include "continuum.h"
#include "transport.h"
#include <errno.h>
#include <poll.h>
#include <signal.h>
#include <stdlib.h>
#include <sys/socket.h>
#include <unistd.h>

/* All sockets live in the runner's private, freshly created experiment directory. */
int main(int argc, char **argv)
{
    if (argc != 2 || getppid() != (pid_t)atoi(argv[1])) return 64;
    pid_t owner = getppid();
    signal(SIGPIPE, SIG_IGN);
    struct sockaddr_un address;
    host_address(&address, getpid());
    int server = socket(AF_UNIX, SOCK_STREAM, 0);
    if (server < 0 || bind(server, (struct sockaddr *)&address, sizeof(address)) || listen(server, 4)) return 70;
    int channel = 1;
    if (write(STDOUT_FILENO, &channel, sizeof(channel)) != sizeof(channel)) return 70;
    close(STDOUT_FILENO);
    int withheld = -1;
    while (getppid() == owner) {
        struct pollfd acceptor = {.fd = server, .events = POLLIN};
        if (poll(&acceptor, 1, 500) <= 0) continue;
        int client = accept(server, NULL, NULL);
        if (client < 0) continue;
        struct request req;
        if (host_timeout(client, 1000000000) || host_io(client, &req, sizeof(req), 0) || req.magic != MAGIC) {
            close(client);
            continue;
        }
        if (withheld >= 0) { close(withheld); withheld = -1; }
        if (req.op == WITHHOLD_REPLY) { withheld = client; continue; }
        struct reply reply = {.magic = MAGIC, .role = SERVICE_ROLE, .version = SERVICE_VERSION};
        if (req.op != IDENTIFY && req.op != SHUTDOWN) {
            switch (SERVICE_ROLE) {
            case SENSOR: sensor_operation(SERVICE_VERSION, &req, &reply); break;
            case CONTROLLER: controller_operation(SERVICE_VERSION, &req, &reply); break;
            case CONFIG:
                /* The shared checkpoint operation exits directly after its write. */
                if (req.op == AFTER_COMMIT || req.op == BEFORE_COMMIT) unlink(address.sun_path);
                reply.status = config_operation(req.op, SERVICE_VERSION, &reply);
                break;
            }
        }
        host_io(client, &reply, sizeof(reply), 1);
        close(client);
        if (req.op == SHUTDOWN) break;
    }
    if (withheld >= 0) close(withheld);
    close(server);
    unlink(address.sun_path);
    return 0;
}
