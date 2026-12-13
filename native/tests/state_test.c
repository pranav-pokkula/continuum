/* Runs the production persistence implementation on a POSIX host.
   Parent/child interruption here checks file semantics only. */
#include "continuum.h"

#include <assert.h>
#include <errno.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/wait.h>
#include <unistd.h>

static void check_record(const char *path, int wanted_schema, int wanted_value)
{
    int schema, value;
    assert(read_state(path, &schema, &value) == OK);
    assert(schema == wanted_schema && value == wanted_value);
}

static void checkpoint(enum operation point)
{
    pid_t pid = fork();
    assert(pid >= 0);
    if (!pid) {
        struct reply reply = {0};
        config_operation(point, 2, &reply);
        _exit(1);
    }
    int status;
    assert(waitpid(pid, &status, 0) == pid);
    assert(WIFEXITED(status) && WEXITSTATUS(status) == CHECKPOINT_EXIT);
}

int main(void)
{
    struct reply reply = {0};
    int schema = 0, value = 0;
    assert(read_state(SNAPSHOT_FILE, &schema, &value) == NO_SNAPSHOT);
    assert(write_state(STATE_FILE, 1, 45000) == OK);
    assert(config_operation(SNAPSHOT, 2, &reply) == OK);
    checkpoint(BEFORE_COMMIT);
    check_record(STATE_FILE, 1, 45000);
    check_record("threshold.candidate", 2, 45000);
    checkpoint(AFTER_COMMIT);
    check_record(STATE_FILE, 2, 45000);
    assert(config_operation(THRESHOLD, 1, &reply) == SCHEMA_UNSUPPORTED);
    assert(config_operation(THRESHOLD, 2, &reply) == OK);
    assert(config_operation(RESTORE, 1, &reply) == OK);
    assert(config_operation(RETIRE, 1, &reply) == OK);
    check_record(STATE_FILE, 1, 45000);
    assert(config_operation(THRESHOLD, 1, &reply) == OK);
    assert(config_operation(RESTORE, 1, &reply) == NO_SNAPSHOT);
    assert(write_state(STATE_FILE, 1, 45001) == INVALID_DATA);
    assert(write_state(STATE_FILE, 2, -100001) == INVALID_DATA);
    static const char *cases[] = {
        "", "CTR1 C 45", "CTR1 C 045\n", "CTR1 C +45\n", "CTR1 C 151\n",
        "CTR2 mC 45000\nextra", "CTR2 mC 999999999999999999999999\n"
    };
    for (size_t i = 0; i < sizeof(cases)/sizeof(cases[0]); ++i) {
        FILE *file = fopen(STATE_FILE, "wb");
        assert(file && fputs(cases[i], file) >= 0 && fclose(file) == 0);
        assert(read_state(STATE_FILE, &schema, &value) == INVALID_DATA);
    }
    puts("PASS host persistence, schema validation and checkpoint regression");
    return 0;
}
