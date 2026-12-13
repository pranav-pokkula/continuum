#include "continuum.h"

void sensor_operation(int version, const struct request *req, struct reply *reply)
{
    if (req->op != SAMPLE) { reply->status = BAD_OPERATION; return; }
    /* Each version produces one representation. The consumer advertises its set. */
    if (!(req->encodings & (1 << version))) { reply->status = WIRE_UNSUPPORTED; return; }
    reply->encoding = version;
    reply->value = version == 1 ? 42 : 42000;
}

void controller_operation(int version, const struct request *req, struct reply *reply)
{
    if (req->op != HEALTH) { reply->status = BAD_OPERATION; return; }
    struct request read = {.magic = MAGIC, .op = SAMPLE, .encodings = 1 << 1};
    if (version == 2) read.encodings |= 1 << 2;
    struct reply sample, config;
    if (exchange(req->sensor, &read, &sample, 2000000000ULL) == -1) {
        reply->status = IPC_FAILURE;
        return;
    }
    reply->sensor_version = sample.version;
    reply->status = sample.status;
    if (sample.role != SENSOR) { reply->status = BAD_OPERATION; return; }
    if (reply->status != OK) return;
    read.op = THRESHOLD;
    if (exchange(req->config, &read, &config, 2000000000ULL) == -1) {
        reply->status = IPC_FAILURE;
        return;
    }
    reply->config_version = config.version;
    reply->schema = config.schema;
    reply->threshold_mc = config.threshold_mc;
    reply->encoding = sample.encoding;
    if (config.role != CONFIG) { reply->status = BAD_OPERATION; return; }
    reply->status = config.status;
    if (config.status != OK) return;
    /* Check the negotiated units before doing any conversion. */
    if (sample.encoding == 1 && sample.value >= -100 && sample.value <= 150)
        reply->value = sample.value * 1000;
    else if (version == 2 && sample.encoding == 2)
        reply->value = sample.value;
    else { reply->status = UNEXPECTED_VALUE; return; }
    if (reply->value != 42000 || config.threshold_mc != 45000)
        reply->status = UNEXPECTED_VALUE;
}
