# QNX interrupted counter

The single-threaded runner forks one local writer for each instance. Each writer accepts requests only from its supervisor. The request payload is identical across fault histories. A private pipe communicates readiness. A bounded QNX request confirms connectivity after each restart. The crash hook exits either immediately before applying the increment or immediately after publication and before replying. A zero-exit run means that acquisition completed. Each event's contract verdict depends on the measured final count. [QNX fork](https://qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.lib_ref/topic/f/fork.html) · [QNX MsgSend](https://qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.lib_ref/topic/m/msgsend.html)

The supervisor records the actual IPC return and errno, child exit, new PID, diagnostic reply, record readback, attempted IDs and duplicate application count. The duplicate application count is the observed count beyond one. Recovery code receives the new endpoint and policy. Checkpoint labels, postmortem record readbacks and child exit IDs are harness observations. Blind recovery cannot access them. Diagnosis adds a read of the counter through IPC. Receipt mode requires an implementation change before the initial request. One writer, a single logical ID, one interrupted process and a still-running filesystem bound the experiment. [Protocol](protocol.json) · [Tutorial](../../docs/codelab/counter.html)

## Persistence mutation experiment

Run the following commands from the repository root. The host regression compiles the production record functions. The mutator copies the original C into a fresh private directory per edit, recompiles it and executes the same regression. A compile error invalidates the measurement. The program checks the compiler output status before testing behavior.

```sh
sh native/ambiguity/tests/host-record.sh
python3 native/ambiguity/tests/mutate.py
```

Seven controlled C mutations were evaluated before and after adding a regression for a valid record followed by a NUL byte. The first run detected five. The length-predicate mutant survived the original text-only malformed input. The added binary fixture exposed that gap and the final regression detected six. The original source passed both runs. Removing the file sync still survived. Both runs are retained with the corresponding test-source hashes. Resource limits disable core dumps from assertion failures. [Initial results](tests/mutation-results.json) · [Final results](tests/mutation-final.json)

| Production change | Final detector |
| --- | --- |
| Drop the increment | First post-increment count assertion |
| Lose the operation receipt during publication | Reopened record's stored receipt assertion |
| Reverse receipt comparison | Repeated-ID duplicate flag assertion |
| Continue after matching a duplicate | Repeated-ID duplicate flag and count checks |
| Reopen every record as empty | Reopened state and downstream count checks |
| Accept a longer record | Malformed trailing NUL test |
| Remove fsync | Survived. A live filesystem can return the new contents from cache. |

These are host mutations of persistence logic. The seven edits exclude kernel IPC, QNX scheduling and physical power loss. Native counter results come from the separately hashed QNX acquisitions.
