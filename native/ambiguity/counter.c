#include "counter.h"

#include <errno.h>
#include <poll.h>
#include <signal.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/netmgr.h>
#include <sys/neutrino.h>
#include <sys/stat.h>
#include <sys/wait.h>
#include <time.h>
#include <unistd.h>

enum { MAGIC = 0x434e5431 };
struct service { pid_t pid; int chid; };
static struct service current;
static char directory[] = "counter-run.XXXXXX";
static int inside;
static volatile sig_atomic_t cancelled;

static _Noreturn void fail(const char *where)
{
    perror(where);
    exit(2);
}

static void signal_stop(int signo) { cancelled = signo; }

static long request(struct service endpoint, int operation, struct reply *out)
{
    int coid = ConnectAttach(ND_LOCAL_NODE, endpoint.pid, endpoint.chid,
                             _NTO_SIDE_CHANNEL, _NTO_COF_CLOEXEC);
    if (coid == -1) return -1;
    struct request q = {MAGIC, operation, operation == INCREMENT ? OP_ID : 0};
    uint64_t deadline = 4000000000ULL;
    *out = (struct reply){0};
    long rc = TimerTimeout(CLOCK_MONOTONIC, _NTO_TIMEOUT_SEND | _NTO_TIMEOUT_REPLY,
                           NULL, &deadline, NULL);
    if (rc != -1) rc = MsgSend(coid, &q, sizeof(q), out, sizeof(*out));
    int error = errno;
    ConnectDetach(coid);
    if (rc == -1) { errno = error; return rc; }
    if (rc || out->magic != MAGIC) { errno = EPROTO; return -1; }
    return rc;
}

static _Noreturn void server(pid_t parent, int ready_pipe, enum fault fault, int receipts)
{
    int chid = ChannelCreate(_NTO_CHF_SENDER_LEN);
    if (chid == -1 || write(ready_pipe, &chid, sizeof(chid)) != sizeof(chid)) {
        perror("server channel ready"); _exit(2);
    }
    close(ready_pipe);
    while (getppid() == parent && !cancelled) {
        union { struct request q; struct _pulse p; } in;
        struct _msg_info info;
        uint64_t deadline = 1000000000ULL;
        if (TimerTimeout(CLOCK_MONOTONIC, _NTO_TIMEOUT_RECEIVE, NULL, &deadline, NULL) == -1)
            _exit(2);
        rcvid_t id = MsgReceive(chid, &in, sizeof(in), &info);
        if (id == -1 && (errno == EINTR || errno == ETIMEDOUT)) continue;
        if (id < 0) _exit(2);
        if (!id) continue;
        if (info.pid != parent || info.srcmsglen != (ssize_t)sizeof(in.q) ||
            in.q.magic != MAGIC) { MsgError(id, EPROTO); continue; }
        struct reply reply = {.magic = MAGIC};
        struct record state;
        switch (in.q.operation) {
        case READY:
        case STOP: break;
        case INSPECT:
            if (load_record(&state)) { MsgError(id, EIO); continue; }
            reply.value = state.count;
            break;
        case INCREMENT:
            if (in.q.op_id != OP_ID) { MsgError(id, EINVAL); continue; }
            if (fault == BEFORE_EFFECT) _exit(INTERRUPTION);
            if (load_record(&state) || apply_increment(&state, in.q.op_id, receipts, &reply.was_duplicate)) {
                MsgError(id, EIO); continue;
            }
            if (fault == AFTER_EFFECT) _exit(INTERRUPTION);
            reply.value = state.count;
            break;
        default: MsgError(id, EINVAL); continue;
        }
        MsgReply(id, 0, &reply, sizeof(reply));
        if (in.q.operation == STOP) break;
    }
    ChannelDestroy(chid);
    _exit(0);
}

static void reap(int expected_status)
{
    int status;
    for (int i = 0; i < 200; ++i) {
        pid_t waited = waitpid(current.pid, &status, WNOHANG);
        if (waited == current.pid) {
            current = (struct service){0};
            if (WIFEXITED(status) && WEXITSTATUS(status) == expected_status) return;
            errno = EPROTO; fail("unexpected service exit");
        }
        if (waited < 0 && errno != EINTR) fail("waitpid");
        struct timespec delay = {0,10000000};
        nanosleep(&delay, NULL);
    }
    errno = ETIMEDOUT; fail("service exit");
}

static void cleanup(void)
{
    if (current.pid > 0) {
        /* Only our own unreaped child can hold this PID. */
        kill(current.pid, SIGKILL);
        while (waitpid(current.pid, NULL, 0) == -1 && errno == EINTR) {}
    }
    if (inside) {
        unlink("counter.next"); unlink("counter");
        if (chdir("..") || rmdir(directory)) perror("clean owned counter directory");
    }
}

static void start(enum fault fault, int receipts)
{
    int ready[2];
    if (cancelled) { errno = EINTR; fail("cancelled"); }
    if (pipe(ready)) fail("pipe");
    pid_t parent = getpid();
    pid_t pid = fork();
    if (pid == -1) fail("fork counter service");
    if (pid == 0) {
        close(ready[0]);
        server(parent, ready[1], fault, receipts);
    }
    current.pid = pid;
    close(ready[1]);
    struct pollfd fd = {.fd = ready[0], .events = POLLIN};
    if (poll(&fd, 1, 5000) != 1 || read(ready[0], &current.chid, sizeof(int)) != sizeof(int)) {
        errno = EIO; fail("counter service startup");
    }
    close(ready[0]);
    struct reply identity;
    if (request(current, READY, &identity) == -1) fail("ready round trip");
}

struct recovery { int retried, deduplicated, diagnostic_count; };

/* Operates only on the live endpoint. Fault location and harness data are unavailable here. */
static struct recovery recover(struct service endpoint, enum policy policy)
{
    struct recovery recovery = {.diagnostic_count = -1};
    struct reply reply;
    if (policy == DIAGNOSE) {
        if (request(endpoint, INSPECT, &reply) == -1) fail("diagnostic IPC");
        recovery.diagnostic_count = reply.value;
        if (reply.value != 0 && reply.value != 1) { errno = EPROTO; fail("diagnostic range"); }
    }
    if (policy == RETRY || policy == RECEIPT || (policy == DIAGNOSE && !recovery.diagnostic_count)) {
        if (request(endpoint, INCREMENT, &reply) == -1) fail("recovery increment IPC");
        recovery.retried = 1;
        recovery.deduplicated = reply.was_duplicate;
    }
    return recovery;
}

static void experiment(enum fault fault, enum policy policy)
{
    const char *boundary = fault == BEFORE_EFFECT ? "before" : "after";
    static const char *const actions[] = {"retry", "skip", "diagnose", "receipt"};
    int receipts = policy == RECEIPT;
    if (store_record((struct record){0})) fail("initialize counter");
    struct record initial, hidden, final;
    if (load_record(&initial) || initial.count || initial.receipt_id) fail("verify reset");
    start(fault, receipts);
    pid_t old_pid = current.pid;
    struct reply response;
    long ipc = request(current, INCREMENT, &response);
    int error = ipc == -1 ? errno : 0;
    int acknowledged = ipc == 0;
    reap(INTERRUPTION);
    if (load_record(&hidden)) fail("inspect hidden checkpoint record");

    start(NO_FAULT, receipts);
    pid_t new_pid = current.pid;
    struct recovery decision = recover(current, policy);
    if (request(current, INSPECT, &response) == -1) fail("terminal contract IPC");
    if (load_record(&final) || final.count != response.value) fail("terminal contract readback");
    if (request(current, STOP, &response) == -1) fail("stop current service");
    reap(0);

    const char *result = final.count == 1 ? "exactly_once" :
                         final.count == 0 ? "missing_effect" : "duplicate_effect";
    const char *diagnostic = decision.diagnostic_count < 0 ? "none" :
                             decision.diagnostic_count == 0 ? "absent" : "applied";
    printf("{\"check\":\"%s.%s\",\"verdict\":\"%s\",\"observed\":\"%s\","
           "\"boundary\":\"%s\",\"action\":\"%s\",\"client_rc\":%ld,\"client_errno\":%d,"
           "\"acknowledged\":%s,\"exit_status\":%d,\"restarted\":true,"
           "\"old_pid\":%ld,\"new_pid\":%ld,\"initial_count\":%d,\"hidden_count\":%d,"
           "\"final_count\":%d,\"op_id\":%d,\"attempt_ids\":%s,\"duplicate_count\":%d,"
           "\"diagnostic\":\"%s\",\"diagnostic_count\":%d,\"receipt_enabled\":%s,"
           "\"hidden_receipt_id\":%d,\"final_receipt_id\":%d,\"deduplicated\":%s}\n",
           boundary, actions[policy], final.count == 1 ? "PASS" : "FAIL", result,
           boundary, actions[policy], ipc, error, acknowledged ? "true" : "false", INTERRUPTION,
           (long)old_pid, (long)new_pid, initial.count, hidden.count, final.count, OP_ID,
           decision.retried ? "[4107,4107]" : "[4107]", final.count > 1 ? final.count-1 : 0,
           diagnostic, decision.diagnostic_count, receipts ? "true" : "false",
           hidden.receipt_id, final.receipt_id, decision.deduplicated ? "true" : "false");
    if (fflush(stdout)) fail("write evidence");
}

int main(void)
{
    umask(077);
    if (!mkdtemp(directory) || chdir(directory)) fail("create private experiment directory");
    inside = 1;
    atexit(cleanup);
    struct sigaction sa = {0};
    sa.sa_handler = signal_stop;
    sigemptyset(&sa.sa_mask);
    if (sigaction(SIGTERM, &sa, NULL) || sigaction(SIGINT, &sa, NULL) ||
        sigaction(SIGHUP, &sa, NULL) || sigaction(SIGPIPE, &sa, NULL)) fail("signal setup");
    for (int fault = BEFORE_EFFECT; fault <= AFTER_EFFECT; ++fault)
        for (int policy = RETRY; policy <= RECEIPT; ++policy)
            experiment(fault, policy);
    return 0;
}
