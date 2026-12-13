#include "continuum.h"

#include <errno.h>
#include <fcntl.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>

/* Canonical on-disk integers make the state identity independent of padding. */
int read_state(const char *name, int *schema, int *threshold_mc)
{
    char raw[64] = {0}, canonical[64];
    FILE *f = fopen(name, "rb");
    if (!f) return errno == ENOENT && strcmp(name, SNAPSHOT_FILE) == 0 ? NO_SNAPSHOT : IO_FAILURE;
    size_t n = fread(raw, 1, sizeof(raw) - 1, f);
    int error = ferror(f);
    int complete = feof(f);
    if (fclose(f) || error) return IO_FAILURE;
    if (!complete || n < 8 || memchr(raw, 0, n)) return INVALID_DATA;
    const char *prefix;
    if (strncmp(raw, "CTR1 C ", 7) == 0) {
        prefix = "CTR1 C ";
        *schema = 1;
    } else if (strncmp(raw, "CTR2 mC ", 8) == 0) {
        prefix = "CTR2 mC ";
        *schema = 2;
    } else return INVALID_DATA;

    char *end;
    errno = 0;
    long value = strtol(raw + strlen(prefix), &end, 10);
    if (errno || end == raw + strlen(prefix) || value < -100000 || value > 150000)
        return INVALID_DATA;
    int len = snprintf(canonical, sizeof(canonical), "%s%ld\n", prefix, value);
    if (len < 0 || (size_t)len != n || memcmp(raw, canonical, n)) return INVALID_DATA;
    *threshold_mc = *schema == 1 ? (int)value * 1000 : (int)value;
    return *threshold_mc < -100000 || *threshold_mc > 150000 ? INVALID_DATA : OK;
}

int write_state(const char *name, int schema, int threshold_mc)
{
    if ((schema != 1 && schema != 2) || threshold_mc < -100000 || threshold_mc > 150000 ||
        (schema == 1 && threshold_mc % 1000)) return INVALID_DATA;
    FILE *f = fopen(STAGING_FILE, "wb");
    if (!f) return IO_FAILURE;
    int rc = schema == 1 ? fprintf(f, "CTR1 C %d\n", threshold_mc / 1000)
                         : fprintf(f, "CTR2 mC %d\n", threshold_mc);
    int failed = rc < 0 || fflush(f) || fsync(fileno(f));
    if (fclose(f)) failed = 1;
    if (failed || rename(STAGING_FILE, name)) return IO_FAILURE;
    return OK;
}

int config_operation(int op, int version, struct reply *reply)
{
    int schema = 0, threshold = 0;
    int rc = read_state(op == RESTORE ? SNAPSHOT_FILE : STATE_FILE, &schema, &threshold);
    reply->schema = schema;
    reply->threshold_mc = threshold;
    if (rc != OK) return rc;
    if (schema > version) return SCHEMA_UNSUPPORTED;
    switch (op) {
    case THRESHOLD: return OK;
    case SNAPSHOT:
        return schema == 1 ? write_state(SNAPSHOT_FILE, schema, threshold) : BAD_OPERATION;
    case RESTORE:
        return schema == 1 ? write_state(STATE_FILE, schema, threshold) : BAD_OPERATION;
    case RETIRE: return unlink(SNAPSHOT_FILE) ? IO_FAILURE : OK;
    case MIGRATE:
    case AFTER_COMMIT:
    case BEFORE_COMMIT:
        if (version != 2 || schema != 1) return BAD_OPERATION;
        if (op == BEFORE_COMMIT) {
            /* Persist an unpublished candidate. Readers still see the old record. */
            rc = write_state("threshold.candidate", 2, threshold);
            if (rc == OK) _exit(CHECKPOINT_EXIT);
            return rc;
        }
        rc = write_state(STATE_FILE, 2, threshold);
        if (op == AFTER_COMMIT && rc == OK) _exit(CHECKPOINT_EXIT);
        reply->schema = 2;
        return rc;
    default: return BAD_OPERATION;
    }
}
