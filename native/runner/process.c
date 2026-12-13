#include "process.h"

#include <errno.h>
#include <fcntl.h>
#include <limits.h>
#include <poll.h>
#include <spawn.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include <sys/wait.h>
#include <time.h>
#include <unistd.h>

extern char **environ;
struct child children[4];
volatile sig_atomic_t cancelled;
static char binary_dir[PATH_MAX], run_dir[] = "experiment.XXXXXX";
static int inside_run;
static const char *const roles[] = {"", "sensor", "controller", "config"};

_Noreturn void fatal(const char *operation)
{
    perror(operation);
    exit(2);
}

static void on_cancel(int signo) { cancelled = signo; }
static void check_cancel(void)
{
    if (cancelled) { fprintf(stderr, "run cancelled (signal %d)\n", (int)cancelled); exit(2); }
}

/* Only unreaped child PIDs returned by our own posix_spawn enter this table. */
static void stop_service(enum role role)
{
    struct child *child = &children[role];
    if (!child->endpoint.pid) return;
    int status;
    pid_t pid = child->endpoint.pid;
    if (child->version && !cancelled) {
        struct reply reply;
        struct request req = {.magic = MAGIC, .op = SHUTDOWN};
        (void)exchange(child->endpoint, &req, &reply, 300000000ULL);
    }
    for (int step = 0; step < 30; ++step) {
        pid_t result = waitpid(pid, &status, WNOHANG);
        if (result == pid || (result == -1 && errno == ECHILD)) goto done;
        if (step == 10) kill(pid, SIGTERM);
        struct timespec delay = {0, 10000000};
        nanosleep(&delay, NULL);
    }
    kill(pid, SIGKILL);
    while (waitpid(pid, &status, 0) == -1 && errno == EINTR) {}
done:
    *child = (struct child){0};
}

static void clear_files(void)
{
    const char *files[] = {STATE_FILE, SNAPSHOT_FILE, STAGING_FILE, "threshold.candidate"};
    for (size_t i = 0; i < sizeof(files)/sizeof(files[0]); ++i) {
        if (unlink(files[i]) && errno != ENOENT) fatal("unlink owned experiment file");
    }
}

static void cleanup(void)
{
    for (int i = CONTROLLER; i <= CONFIG; ++i) stop_service(i);
    stop_service(SENSOR);
    if (inside_run) {
        /* No recursive deletion, globbing or user-controlled directories. */
        unlink(STATE_FILE); unlink(SNAPSHOT_FILE); unlink(STAGING_FILE); unlink("threshold.candidate");
        if (chdir(binary_dir) || rmdir(run_dir)) perror("cleanup run directory");
    }
}

void setup_run(void)
{
    umask(077);
    if (!getcwd(binary_dir, sizeof(binary_dir))) fatal("getcwd deployment directory");
    if (!mkdtemp(run_dir)) fatal("mkdtemp experiment");
    if (chdir(run_dir)) fatal("enter experiment");
    inside_run = 1;
    atexit(cleanup);
    struct sigaction sa = {0};
    sa.sa_handler = on_cancel;
    sigemptyset(&sa.sa_mask);
    if (sigaction(SIGTERM, &sa, NULL) || sigaction(SIGINT, &sa, NULL) ||
        sigaction(SIGHUP, &sa, NULL) || sigaction(SIGPIPE, &sa, NULL)) fatal("sigaction");
    setvbuf(stdout, NULL, _IOLBF, 0);
}

void reset_run(void)
{
    check_cancel();
    for (int i = SENSOR; i <= CONFIG; ++i) stop_service(i);
    clear_files();
    if (write_state(STATE_FILE, 1, 45000) != OK) fatal("initialize application state");
}

int transact(enum role role, enum operation operation, struct reply *reply)
{
    check_cancel();
    struct request req = {.magic = MAGIC, .op = operation,
                          .sensor = children[SENSOR].endpoint, .config = children[CONFIG].endpoint};
    uint64_t deadline = operation == WITHHOLD_REPLY ? 200000000ULL : 6500000000ULL;
    return exchange(children[role].endpoint, &req, reply, deadline);
}

void replace_service(enum role role, int version)
{
    check_cancel();
    stop_service(role);
    char exe[PATH_MAX], parent[32];
    int n = snprintf(exe, sizeof(exe), "%s/%s-v%d", binary_dir, roles[role], version);
    if (n < 0 || (size_t)n >= sizeof(exe)) { errno = ENAMETOOLONG; fatal("service path"); }
    snprintf(parent, sizeof(parent), "%ld", (long)getpid());
    char *args[] = {exe, parent, NULL};
    int ready[2];
    if (pipe(ready)) fatal("service readiness pipe");
    posix_spawn_file_actions_t actions;
    int err = posix_spawn_file_actions_init(&actions);
    if (!err) err = posix_spawn_file_actions_addclose(&actions, ready[0]);
    if (!err) err = posix_spawn_file_actions_adddup2(&actions, ready[1], STDOUT_FILENO);
    if (!err) err = posix_spawn_file_actions_addclose(&actions, ready[1]);
    pid_t pid;
    if (!err) err = posix_spawn(&pid, exe, &actions, NULL, args, environ);
    if (err) { errno = err; fatal(exe); }
    children[role].endpoint.pid = pid;
    posix_spawn_file_actions_destroy(&actions);
    close(ready[1]);
    struct pollfd fd = {.fd = ready[0], .events = POLLIN};
    int chid;
    if (poll(&fd, 1, 8000) != 1 || read(ready[0], &chid, sizeof(chid)) != sizeof(chid)) {
        fprintf(stderr, "%s-v%d did not advertise a QNX channel\n", roles[role], version);
        exit(2);
    }
    close(ready[0]);
    children[role].endpoint.chid = chid;
    struct reply identity;
    if (transact(role, IDENTIFY, &identity)) fatal("service identity IPC");
    if (identity.role != (int)role || identity.version != version || identity.status != OK) {
        fprintf(stderr, "service version identification failed\n"); exit(2);
    }
    children[role].version = version;
}

int collect_checkpoint(void)
{
    pid_t pid = children[CONFIG].endpoint.pid;
    for (int i = 0; i < 100 && pid > 0; ++i) {
        check_cancel();
        int status;
        pid_t result = waitpid(pid, &status, WNOHANG);
        if (result == pid) {
            children[CONFIG].endpoint = (struct endpoint){0};
            /* Preserve the installed version while the process is down. */
            return WIFEXITED(status) && WEXITSTATUS(status) == CHECKPOINT_EXIT;
        }
        if (result == -1 && errno != EINTR) return 0;
        struct timespec delay = {0, 10000000};
        nanosleep(&delay, NULL);
    }
    return 0;
}
