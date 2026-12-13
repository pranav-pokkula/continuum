# CONTINUUM — Rehearse the way back

**Tagline** • A QNX release gate that shows what recovery can still guarantee when an update loses its reply.

A QNX client asks a writer to increment a counter. The writer exits. The client sees the same error whether the writer died just before changing the record or just after. If you retry, one history ends at two. If you skip, the other ends at zero. Restarting the service tells you that a process is available again. It leaves the most important question open. Did the operation happen?

CONTINUUM lets a developer describe the actions, observations and acceptable outcomes available during recovery. It searches for a decision that works for every history the caller could still be in. When those histories demand conflicting actions, it identifies the blind spot and tries a finite catalog of changes. On QNX, reading the counter after restart supplied the missing information. Installing an operation receipt alongside the effect made replay safe for both measured histories. Three separately collected QNX acquisitions reproduced the same eight outcomes, totaling 24 trials. In each acquisition both interventions finished at one in both histories.

For a release engineer, the same problem can be an unreadable configuration file. Our native sensor, controller and configuration services worked after upgrade. After a writer committed a new schema and exited before replying, rolling back its executable left the older reader unable to serve the threshold. Saving the old record before migration and restoring it afterward recovered a working system at exactly the same installed versions. The controller read a 42 °C sample against a 45 °C threshold. A separate native SQLite catalog experiment exercised rebuilding a derived search table while preserving the authoritative inventory.

The industrial policy also had to choose between two installed deployments after the same IPC error. A schema query allowed it to select 2/2/1 or 2/2/2 under the declared version-pairing requirement. Two separately collected six-trial QNX runs reproduced that decision. We also froze and tested an unmodified external application, the guest’s Git 2.51.0. A conflicted cherry-pick left three index stages. A fresh Git process restored the original commit and clean worktree. A developer can initialize either registered Recovery Contract, validate it, then gate it offline or rehearse it on an authorized guest.

The Release Passport turns those experiments into something an engineer can review in a change request. It records the model, artifacts, observations, selected recovery policy and scope. A separate checker tests the witness against the supplied model and evidence. Delete a required branch and it rejects the certificate. Run `python3 -m engine.passport --require-native` to check the recorded industrial release with Python alone. Missing evidence blocks promotion. The guided workstation and interactive codelab link the result back to the observed application behavior.

QNX supplies the synchronous messages, process boundaries and restarts that make the counter and industrial experiments observable. These are controlled workloads on QNX 8 in QEMU. The models cover declared interruptions and small, explicit action sets. The 324 decision-table comparisons are finite model tests. A host-side mutation removing fsync survived. Physical power loss, worst-case timing and field adoption remain unverified.

CONTINUUM was designed and developed by Pranav Pokkula using AI-assisted engineering tools. He set the research questions, design direction and experimental objectives. AI tools supported research, design, implementation, experimental execution, validation and documentation under his direction. [Project attribution and contributions](https://github.com/pranav-pokkula/continuum/blob/main/AI_ASSISTANCE.md)

## Project links

- [GitHub source](https://github.com/pranav-pokkula/continuum)
- [Live Guided Review](https://continuum-tau-ten.vercel.app/?view=guide)
- [Interactive codelab](https://continuum-tau-ten.vercel.app/docs/codelab/)
- [Primary YouTube demonstration, narrated](https://youtu.be/-sRhJjBfKG8)
- [Caption-only alternative](https://youtu.be/Lz0pHefKGjU)
