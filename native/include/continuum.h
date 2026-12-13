#ifndef CONTINUUM_H
#define CONTINUUM_H

#include <stdint.h>
#include <sys/types.h>

enum role { SENSOR = 1, CONTROLLER, CONFIG };
enum operation {
    IDENTIFY = 1, SAMPLE, THRESHOLD, HEALTH, MIGRATE, AFTER_COMMIT,
    SNAPSHOT, RESTORE, RETIRE, WITHHOLD_REPLY, SHUTDOWN, BEFORE_COMMIT
};
enum result {
    OK = 0, WIRE_UNSUPPORTED, SCHEMA_UNSUPPORTED, INVALID_DATA,
    NO_SNAPSHOT, BAD_OPERATION, UNEXPECTED_VALUE, IO_FAILURE, IPC_FAILURE
};
enum { MAGIC = 0x43544d31, CHECKPOINT_EXIT = 75 };
#define STATE_FILE "threshold.record"
#define SNAPSHOT_FILE "threshold.snapshot"
#define STAGING_FILE "threshold.staging"

struct endpoint { int32_t pid, chid; };
struct request {
    uint32_t magic;
    int32_t op, encodings;
    struct endpoint sensor, config;
};
struct reply {
    uint32_t magic;
    int32_t status, role, version, value, encoding, schema, threshold_mc;
    int32_t sensor_version, config_version;
};

int exchange(struct endpoint to, const struct request *req, struct reply *reply,
             uint64_t timeout_ns);
const char *result_name(int result);
int read_state(const char *name, int *schema, int *threshold_mc);
int write_state(const char *name, int schema, int threshold_mc);
int config_operation(int op, int version, struct reply *reply);
void sensor_operation(int version, const struct request *req, struct reply *reply);
void controller_operation(int version, const struct request *req, struct reply *reply);

#endif
