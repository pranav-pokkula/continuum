#include "process.h"

#include <errno.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>

static const char *branch;
static unsigned sequence;

static void emit(const char *check, const char *verdict, const char *observed,
                 const char *expected, struct reply reply)
{
    int schema = 0, value = 0, snap_schema = 0, snap_value = 0;
    int state_rc = read_state(STATE_FILE, &schema, &value);
    int snapshot_rc = read_state(SNAPSHOT_FILE, &snap_schema, &snap_value);
    printf("{\"seq\":%u,\"branch\":\"%s\",\"check\":\"%s\",\"verdict\":\"%s\","
           "\"observed\":\"%s\",\"expected\":\"%s\","
           "\"versions\":{\"sensor\":%d,\"controller\":%d,\"config\":%d},"
           "\"pids\":{\"sensor\":%d,\"controller\":%d,\"config\":%d},"
           "\"state_read\":\"%s\",\"schema\":%d,\"threshold_mc\":%d,"
           "\"snapshot_read\":\"%s\",\"snapshot_schema\":%d,\"snapshot_threshold_mc\":%d,"
           "\"wire_encoding\":%d,\"received_mc\":%d}\n",
           ++sequence, branch, check, verdict, observed, expected,
           children[SENSOR].version, children[CONTROLLER].version, children[CONFIG].version,
           children[SENSOR].endpoint.pid, children[CONTROLLER].endpoint.pid, children[CONFIG].endpoint.pid,
           result_name(state_rc), schema, value, result_name(snapshot_rc), snap_schema, snap_value,
           reply.encoding, reply.value);
}

/* A deliberately reproduced violation is FAIL for its contract and success for the test suite. */
static void assertion(const char *check, int holds, const char *observed, const char *expected)
{
    emit(check, holds ? "PASS" : "UNKNOWN", observed, expected, (struct reply){0});
    if (!holds) { fprintf(stderr, "checkpoint assertion failed: %s\n", check); exit(2); }
}

static void health(const char *check, int expected)
{
    struct reply r = {0};
    if (transact(CONTROLLER, HEALTH, &r)) {
        emit(check, "UNKNOWN", "health_ipc_unavailable", result_name(expected), r);
        fatal("health IPC");
    }
    if (r.role != CONTROLLER || r.version != children[CONTROLLER].version ||
        r.sensor_version != children[SENSOR].version ||
        (r.status != WIRE_UNSUPPORTED && r.status != IPC_FAILURE && r.config_version != children[CONFIG].version)) {
        emit(check, "UNKNOWN", "reply_identity_mismatch", result_name(expected), r);
        exit(2);
    }
    const char *verdict = r.status == OK ? "PASS" :
        (r.status == IO_FAILURE || r.status == IPC_FAILURE || r.status == BAD_OPERATION ? "UNKNOWN" : "FAIL");
    emit(check, verdict, result_name(r.status), result_name(expected), r);
    if (r.status != expected) exit(2);
}

static int state_matches(const char *file, int expected_schema)
{
    int schema = 0, value = 0;
    return read_state(file, &schema, &value) == OK && schema == expected_schema && value == 45000;
}

static void start_versions(int sensor, int controller, int config)
{
    reset_run();
    replace_service(SENSOR, sensor);
    replace_service(CONFIG, config);
    replace_service(CONTROLLER, controller);
}

static void matrix(void)
{
    branch = "legacy_record_matrix";
    for (int s = 1; s <= 2; ++s) {
        for (int c = 1; c <= 2; ++c) {
            for (int k = 1; k <= 2; ++k) {
                char id[20];
                snprintf(id, sizeof(id), "matrix.%d%d%d", s, c, k);
                start_versions(s, c, k);
                health(id, s == 2 && c == 1 ? WIRE_UNSUPPORTED : OK);
            }
        }
    }
    start_versions(1, 1, 1);
    replace_service(SENSOR, 2);
    health("sensor.early_upgrade", WIRE_UNSUPPORTED);
}

static void configuration(enum operation op)
{
    struct reply r;
    if (transact(CONFIG, op, &r)) fatal("configuration IPC");
    if (r.status != OK) {
        fprintf(stderr, "configuration operation %d: %s\n", op, result_name(r.status)); exit(2);
    }
}

static void release_branch(int snapshot, int interrupt)
{
    branch = snapshot ? (interrupt ? "protected_interruption" : "protected_normal") :
                        (interrupt ? "exposed_interruption" : "direct_normal");
    start_versions(1, 1, 1);
    health("initial.health", OK);
    replace_service(CONTROLLER, 2);
    health("controller.upgrade", OK);
    replace_service(SENSOR, 2);
    health("sensor.upgrade", OK);
    replace_service(CONFIG, 2);
    health("config.upgrade", OK);
    if (snapshot) {
        configuration(SNAPSHOT);
        assertion("config.snapshot", state_matches(SNAPSHOT_FILE, 1) && state_matches(STATE_FILE, 1),
                  "legacy_snapshot_readback", "legacy_snapshot_and_original");
    }
    if (!interrupt) {
        configuration(MIGRATE);
        if (snapshot) configuration(RETIRE);
        assertion(snapshot ? "protected_migrate.normal" : "migrate.normal",
                  state_matches(STATE_FILE, 2) && access(SNAPSHOT_FILE, F_OK) == -1 && errno == ENOENT,
                  "committed_state_readback", "schema2_and_no_snapshot");
        health("desired.health", OK);
        return;
    }
    struct reply r;
    int ipc = transact(CONFIG, AFTER_COMMIT, &r);
    int saw_exit = collect_checkpoint();
    int snapshot_evidence = snapshot ? state_matches(SNAPSHOT_FILE, 1) :
        (access(SNAPSHOT_FILE, F_OK) == -1 && errno == ENOENT);
    assertion(snapshot ? "protected_migrate.interrupt" : "migrate.interrupt",
              ipc == -1 && saw_exit && state_matches(STATE_FILE, 2) && snapshot_evidence,
              saw_exit ? "config_exited_after_commit_before_reply" : "checkpoint_unconfirmed",
              "no_reply_exit75_schema2");
    replace_service(CONFIG, 1);
    if (!snapshot) { health("rollback.exposed", SCHEMA_UNSUPPORTED); return; }
    health("rollback.protected_before_restore", SCHEMA_UNSUPPORTED);
    configuration(RESTORE);
    configuration(RETIRE);
    assertion("restore.protected", state_matches(STATE_FILE, 1) &&
              access(SNAPSHOT_FILE, F_OK) == -1 && errno == ENOENT,
              "legacy_record_restored", "schema1_and_no_snapshot");
    health("restored.health", OK);
}

static void diagnostics(void)
{
    branch = "controlled_diagnostics";
    start_versions(1, 2, 2);
    struct reply reply;
    int ipc = transact(SENSOR, WITHHOLD_REPLY, &reply);
    const int timed_out = ipc == -1 && errno == ETIMEDOUT;
    assertion("timeout.bounded", timed_out, timed_out ? "reply_timed_out" : "timeout_unconfirmed",
              "kernel_reply_timeout");
    health("timeout.reconnect", OK);

    ipc = transact(CONFIG, BEFORE_COMMIT, &reply);
    int saw_exit = collect_checkpoint();
    assertion("migration.before_publish", ipc == -1 && saw_exit && state_matches(STATE_FILE, 1) &&
              state_matches("threshold.candidate", 2),
              "unpublished_candidate_readback", "schema1_active_schema2_candidate");
    replace_service(CONFIG, 1);
    health("migration.restart", OK);
    FILE *bad = fopen(STATE_FILE, "wb");
    if (!bad || fputs("CTR1 C 4x\n", bad) < 0 || fclose(bad)) fatal("malformed state fixture");
    health("record.invalid", INVALID_DATA);
    if (transact(CONFIG, RESTORE, &reply)) fatal("snapshot recovery IPC");
    emit("restore.missing", reply.status == NO_SNAPSHOT ? "FAIL" : "UNKNOWN",
         result_name(reply.status), "snapshot_available", reply);
    if (reply.status != NO_SNAPSHOT) exit(2);
    if (write_state(STATE_FILE, 1, 52000) != OK) fatal("semantic drift fixture");
    health("threshold.semantic", UNEXPECTED_VALUE);
}

int main(int argc, char **argv)
{
    const char *suite = argc == 1 ? "all" : argv[1];
    if (argc > 2 || (strcmp(suite, "all") && strcmp(suite, "matrix") &&
        strcmp(suite, "release") && strcmp(suite, "diagnostics") &&
        strcmp(suite, "exposed") && strcmp(suite, "protected"))) {
        fprintf(stderr, "usage: ./continuum-runner [all|matrix|release|diagnostics|exposed|protected]\n"); return 64;
    }
    setup_run();
    if (!strcmp(suite, "all") || !strcmp(suite, "matrix")) matrix();
    if (!strcmp(suite, "all") || !strcmp(suite, "release")) {
        release_branch(0, 0); release_branch(0, 1);
        release_branch(1, 0); release_branch(1, 1);
    }
    if (!strcmp(suite, "all") || !strcmp(suite, "diagnostics")) diagnostics();
    if (!strcmp(suite, "exposed")) release_branch(0, 1);
    if (!strcmp(suite, "protected")) release_branch(1, 1);
    return cancelled ? 2 : 0;
}
