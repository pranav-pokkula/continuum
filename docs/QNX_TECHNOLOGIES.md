# QNX technologies in CONTINUUM

The industrial workload compiles six x86-64 service executables and one runner. Every probe creates a local connection to a running process. Controller health requires two independent round trips. Identification happens before a new process enters the version map.

| Technology | Implementation | Consequence for verification | Native observation to inspect |
| --- | --- | --- | --- |
| ChannelCreate and ChannelDestroy | `native/services/main.c`, `main` | Each service owns a local channel and sends its ID to its parent over a startup pipe. An identity request confirms the role and version. | Every health event includes three process IDs. An unavailable channel prevents a valid health result. |
| ConnectAttach and ConnectDetach | `native/services/ipc.c`, `exchange` | A fresh side-channel connection targets a particular PID and channel. A restarted config service receives subsequent reads on its newly advertised endpoint. | `migration.restart`, `restored.health` |
| MsgSend, MsgReceive, MsgReply and MsgError | `exchange` and service `main` | A controller requests a sensor sample and reads the threshold through a separate service. The sensor checks advertised encodings. Services reject invalid envelopes and restrict administrative operations to their own supervisor's PID. | `matrix.211` should fail wire negotiation. `matrix.221` should return 42000 m°C. |
| TimerTimeout, CLOCK_MONOTONIC | `exchange` and service receive loop | The send and reply states share one relative deadline. A withheld reply must return ETIMEDOUT. A separate receive timeout lets an idle service detect parent exit. | `timeout.bounded`, `timeout.reconnect` |
| Native process lifecycle | `native/runner/process.c`, `replace_service` and `collect_checkpoint` | Separate service images are started with posix_spawn, identified by IPC and reaped with waitpid. The migration hook exits inside the config process after the application record changes and before replying. | `migrate.interrupt` records the down config and schema 2. `rollback.exposed` captures the old reader's rejection. |
| QNX toolchain and target | `native/Makefile`, `scripts/qnx.py` | qcc targets gcc_ntox86_64. The host verifies artifact digests and target identity before collecting the suite's observations. | Build metadata and the experiment bundle's target identity and binary digests. |

Local IPC uses the kernel-provided sender information to validate the request size and authorize control operations. The channel omits the unblock-notification flag so a REPLY-blocked client can time out without cooperation from the server. The demo requires a target policy permitting its service processes to create public local channels. The source uses owned child PIDs and local channels throughout.

The evidence index records which experiments actually ran. A successful cross-build demonstrates target compilation. Release decisions need a complete, verified run with corresponding observations. QEMU scheduling and process-level checkpoints support functional tests only. [Evidence index](../EVIDENCE_INDEX.md)

## QNX references

- [Channels and connections](https://qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.lib_ref/topic/c/channelcreate.html)
- [Local side-channel connections](https://qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.lib_ref/topic/c/connectattach.html)
- [Message receipt and sender information](https://qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.lib_ref/topic/m/msgreceive.html)
- [Message sending and replies](https://qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.lib_ref/topic/m/msgsend.html)
- [Timeout behavior and unblock pulses](https://qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.lib_ref/topic/t/timertimeout.html)

## Observed native behavior

The two QNX acquisitions used the same seven compiled artifact hashes and each supplied a 44-event stream. Every matrix health check verifies separate service PIDs, version replies and the negotiated encoding. At event 21 the old reader rejected schema 2; event 37 shows a successful read at the same installed versions after restoring schema 1. Event 38 reports an actual bounded reply timeout and event 39 reports successful new communication. These observations changed the supported release policy: a protected migration passes while direct migration has an unhandled interruption branch. [Recorded QNX events](../evidence/samples/qnx-industrial/events.jsonl) · [Independent repeat](../evidence/reproduction/qnx-industrial/events.jsonl)

The counter workload uses a native channel in each writer process. Its client uses ConnectAttach, TimerTimeout and MsgSend. A private pipe reports readiness and the harness waits for the exact child to exit before launching a replacement. Both deterministic exits occur inside the handler after MsgReceive and before MsgReply. The two application histories produced the same failed send with errno 3. The eight outcomes in each acquisition were measured on the guest. [Counter source](../native/ambiguity/counter.c) · [Native evidence](../evidence/challenges/qnx-counter/events.jsonl) · [QNX 8 MsgSend reference](https://qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.lib_ref/topic/m/msgsend.html)
