#include "process.h"
#include <errno.h>
#include <stdio.h>
#include <stdlib.h>

static void trial(enum operation hook, int choice)
{
    reset_run();
    replace_service(SENSOR, 2);
    replace_service(CONTROLLER, 2);
    replace_service(CONFIG, 2);
    int old_pid = children[CONFIG].endpoint.pid;
    struct reply reply = {0};
    errno = 0;
    int rc = transact(CONFIG, hook, &reply);
    int error = errno;
    if (rc != -1 || !collect_checkpoint()) fatal("writer checkpoint");

    int schema, threshold;
    if (read_state(STATE_FILE, &schema, &threshold) != OK) fatal("observer readback");
    replace_service(CONFIG, 2);
    int new_pid = children[CONFIG].endpoint.pid;
    int diagnosis = 0;
    if (choice == 0) {
        if (transact(CONFIG, THRESHOLD, &reply) || reply.status != OK) fatal("operator query");
        diagnosis = reply.schema;
    }
    int version = choice ? choice : diagnosis;
    if (version != 1 && version != 2) fatal("invalid schema");
    replace_service(CONFIG, version);
    if (transact(CONTROLLER, HEALTH, &reply)) fatal("health IPC");
    int final_schema, final_threshold;
    if (read_state(STATE_FILE, &final_schema, &final_threshold) != OK) fatal("final readback");
    int pass = version == schema && schema == final_schema && threshold == 45000 &&
        final_threshold == threshold && reply.status == OK && reply.value == 42000 &&
        reply.threshold_mc == threshold && reply.sensor_version == 2 && reply.config_version == version;
    printf("{\"check\":\"%s.%s\",\"observed\":\"%s\",\"verdict\":\"%s\","
           "\"rc\":%d,\"errno\":%d,\"old_pid\":%d,\"restart_pid\":%d,\"checkpoint_exit\":%d,"
           "\"schema\":%d,\"threshold\":%d,\"diagnosis\":%d,\"final_schema\":%d,\"final_threshold\":%d,"
           "\"sensor\":%d,\"controller\":%d,\"config\":%d,\"sample\":%d,\"health\":\"%s\"}\n",
           hook == BEFORE_COMMIT ? "before" : "after", choice == 0 ? "inspect" : choice == 1 ? "legacy" : "current",
           pass ? "paired" : "unpaired", pass ? "PASS" : "FAIL",rc,error,old_pid,new_pid,CHECKPOINT_EXIT,
           schema,threshold,diagnosis,final_schema,final_threshold,children[SENSOR].version,children[CONTROLLER].version,
           children[CONFIG].version,reply.value,result_name(reply.status));
}

int main(void)
{
    setup_run();
    for (int choice = 0; choice <= 2; ++choice) {
        trial(BEFORE_COMMIT, choice);
        trial(AFTER_COMMIT, choice);
    }
    return 0;
}
