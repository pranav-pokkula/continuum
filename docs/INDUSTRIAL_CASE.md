# A healthy upgrade can leave an unreadable rollback record

Consider an embedded release team changing the format of a temperature threshold. The sensor supplies a sample, the configuration service owns the on-disk threshold and the controller needs both. A successful read after upgrading all three is one acceptance test. The release engineer also needs to know what the older configuration reader will see if the writer exits during migration.

Seven project executables ran on QNX 8 x86-64 in QEMU. The runner started and reaped real processes, exercised synchronous messages and read back persistent records. In the native trace, the two paths below finish with sensor v2, controller v2 and config v1. The retained file determines which path can serve a temperature reading. [Native trace](../evidence/samples/qnx-industrial/events.jsonl) · [Service code](../native/services) · [Independent acquisition](../evidence/reproduction/qnx-industrial)

| Native event | Stored state | Observed result |
|---|---|---|
| 21 • direct rollback | Schema 2, threshold 45000 | Old reader returned `schema_unsupported`. |
| 34 • protected migration interrupted | Schema 2 committed, schema 1 saved | Writer exited before replying. |
| 37 • protected recovery | Schema 1 restored, threshold 45000 | Controller read 42000 millidegrees and completed the health check. |

The release engineer can require a saved legacy record before migration, restore it on the declared failure branch, and check application health before approving the 2/2/1 recovery terminal. The Release Passport carries the exact policy, observations and binary digests to CI. Its separate release checker followed eight policy nodes and seven required branches. The policy applies to one modeled interruption and the registered service versions. [Run the gate](PASSPORT.md)

The counter workload asks a different question. Two QNX writers exited at different points relative to an increment. The same client error followed both. A policy that knows the hidden count can appear successful even when the caller has no way to choose it. Inspection gave the caller that information. A receipt stored with the effect changed what replay does. The counter certificate covers these histories separately from the industrial policy.

Rollback compatibility is an established deployment concern. AWS describes preparing readers and writers to tolerate transitions in persistent formats. AUTOSAR's Adaptive Platform persistency requirements discuss rollback of persistent data. UN Regulation No. 156 provides context for vehicle software-update management. This experiment supports a proposed pre-release check. It supplies no field deployment, compliance determination, timing measurement or functional safety qualification. [AWS rollback safety](https://aws.amazon.com/builders-library/ensuring-rollback-safety-during-deployments/) · [AUTOSAR persistency requirements](https://www.autosar.org/fileadmin/standards/R23-11/AP/AUTOSAR_AP_RS_Persistency.pdf) · [UNECE Regulation 156](https://unece.org/transport/documents/2021/03/standards/un-regulation-no-156-software-update-and-software-update)

## Developer adoption edition

Five allowlisted v1 Recovery Contracts drive recorded verification or serialized acquisition. Git conflict recovery and industrial schema pairing each have a native acquisition and a checked policy. The original release and belief planners retain their separate semantics. [Contract, commands and trust boundary](RECOVERY_CONTRACT.md) · [Industrial experiment and differential results](UNIFIED_EXPERIMENT.md)
