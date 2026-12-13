#include "continuum.h"

#include <errno.h>
#include <sys/netmgr.h>
#include <sys/neutrino.h>
#include <time.h>

int exchange(struct endpoint to, const struct request *req, struct reply *reply,
             uint64_t timeout_ns)
{
    int coid = ConnectAttach(ND_LOCAL_NODE, to.pid, to.chid,
                             _NTO_SIDE_CHANNEL, _NTO_COF_CLOEXEC);
    if (coid == -1) return -1;
    *reply = (struct reply){0};
    int rc = TimerTimeout(CLOCK_MONOTONIC, _NTO_TIMEOUT_SEND | _NTO_TIMEOUT_REPLY,
                          NULL, &timeout_ns, NULL);
    if (rc != -1) rc = (int)MsgSend(coid, req, sizeof(*req), reply, sizeof(*reply));
    int error = errno;
    ConnectDetach(coid);
    if (rc != 0 || reply->magic != MAGIC) {
        errno = rc == -1 ? error : EPROTO;
        return -1;
    }
    return 0;
}

const char *result_name(int code)
{
    static const char *const names[] = {
        "ok", "wire_unsupported", "schema_unsupported", "invalid_application_record",
        "snapshot_missing", "unsupported_operation", "semantic_mismatch",
        "state_io_error", "ipc_unavailable"
    };
    if (code < 0 || (unsigned)code >= sizeof(names)/sizeof(names[0])) return "invalid_reply";
    return names[code];
}
