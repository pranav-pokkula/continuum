# CONTINUUM

![CONTINUUM. Rehearse the way back. Evidence-backed recovery engineering for QNX releases.](docs/assets/continuum.svg)

CONTINUUM tests what an embedded software release can recover after an interruption, then issues a release decision an independent checker can verify.

**QNX 8 · Python 3.9+ · C11 · Apache-2.0**

[![Recorded recovery verification](https://github.com/pranav-pokkula/continuum/actions/workflows/host.yml/badge.svg?branch=main)](https://github.com/pranav-pokkula/continuum/actions/workflows/host.yml)

[Live workstation](https://continuum-tau-ten.vercel.app/?view=guide) · [Interactive codelab](https://continuum-tau-ten.vercel.app/docs/codelab/) · [Quick start](#quick-start) · [Architecture](ARCHITECTURE.md) · [Native evidence](EVIDENCE_INDEX.md)

[Watch the narrated demonstration (2:49)](https://youtu.be/-sRhJjBfKG8) · [Caption-only version](https://youtu.be/Lz0pHefKGjU) · [Demonstration guide](docs/DEMO_SCRIPT.md)

## A restart leaves a question open

A QNX client asked a service to increment a persistent counter. The service exited before replying. In both measured histories the caller saw return value `-1`, errno `3`, and a service that could restart. In one history the record still held zero. In the other it held one.

| Recovery choice | Writer exited before commit | Writer exited after commit |
|---|---:|---:|
| Retry immediately | 1 | **2** |
| Skip the operation | **0** | 1 |
| Read the counter, then act | 1 | 1 |
| Replay a request with a preinstalled receipt | 1 | 1 |

The goal was exactly one effect. Both blind choices violated it in one history. A read distinguished the two histories. A stored receipt made the repeated request safe under the measured protocol. Three separately collected QNX acquisitions reproduced these eight outcomes, totaling 24 trials. [Raw observations](evidence/challenges/qnx-counter/events.jsonl) · [Counter protocol](docs/CHALLENGES.md)

## Quick start

From a source checkout or an extracted source ZIP, use Python 3.9 or newer. Recorded verification requires neither the QNX SDK nor third-party Python packages. These commands assume fresh output paths. If you already extracted the ZIP, start with the Python commands.

```sh
git clone https://github.com/pranav-pokkula/continuum.git
cd continuum
python3 bin/continuum init --adapter industrial-pair-v1 recovery.contract.json
python3 bin/continuum validate recovery.contract.json
python3 bin/continuum gate recovery.contract.json --output build/paired-passport
```

Expect `VALID`, then `PASS` with an accepted certificate. Open `build/paired-passport/index.html`. Run the following commands separately. The first intentionally blocks release with `FAIL` and exit 1. The second returns `ACCEPTED` and exit 0.

```sh
python3 -m engine.passport challenges/counter.json --bundle evidence/challenges/qnx-counter --require-native
python3 -m engine.challenges.check challenges/counter.json evidence/challenges/qnx-counter evidence/certificates/counter-diagnosis.json
```

Fresh acquisition uses the registered runner, an authorized QNX environment and the project’s pinned loopback SSH connection. A new application requires a reviewed model, adapter and evidence acquisition. [Contract and adapter authoring](docs/RECOVERY_CONTRACT.md) · [Native reproduction](docs/REPRODUCTION.md) · [Measured onboarding](docs/ADOPTION.md)

## How a release decision is made

```mermaid
flowchart LR
  A[Application and Recovery Contract] --> B[Registered adapter and native evidence]
  B --> C[Recovery planning and intervention]
  C --> D[Independent certificate checker]
  D --> E[Release Passport and gate]
  E --> F[Workstation and CI]
```

The release planner reasons over known versions, persistent state and declared interruption outcomes. The belief-state planner considers every underlying state consistent with the observations and looks for a policy that handles every required branch. Both use the contract and Passport workflow. The paired industrial protocol brings versions, schema and incomplete observations into one decision. The original planners retain separate semantics. [Architecture](ARCHITECTURE.md) · [Combined protocol and differential results](docs/UNIFIED_EXPERIMENT.md)

![Recorded CONTINUUM workstation showing the counter histories and their intervention results.](docs/assets/workstation.jpg)

## Native QNX workloads

| Registered adapter | What the guest showed |
|---|---|
| Counter | A lost reply hid whether the increment committed. Inspection and receipt replay each achieved one effect under the single-writer protocol. |
| Industrial release | Rolling back the config executable left schema 2 unreadable. Restoring the protected record recovered the same installed versions. |
| SQLite catalog | Two transaction histories left different derived index contents. Rebuilding the index converged while preserving the source inventory. |
| Industrial version/schema pairing | The same synchronous IPC failure hid two schemas. The diagnostic query selected config v1 or v2 according to the declared version pairing. A second six-trial acquisition reproduced the outcomes. |
| Git cherry-pick | Git 2.51.0 left three unmerged index stages. A fresh process aborted and restored the original commit and a clean worktree. The exact guest port source commit is unknown. |

These are five registered protocols. The Git integration runs independently authored software with a project-authored experiment and model. The QNX runs exercise synchronous messages, process boundaries, service termination and restart, and persistent application records. [Native evidence index](EVIDENCE_INDEX.md) · [Git provenance](integrations/git-pick/README.md) · [QNX APIs](docs/QNX_TECHNOLOGIES.md)

## Read a Release Passport

![Recorded industrial Release Passport with its verdict, artifact identities and verification conditions.](docs/assets/passport.jpg)

- **PASS** means the observations and independently checked policy satisfy the declared recovery obligations.
- **FAIL** means the evaluated model and observations reject the recovery obligations under the selected configuration.
- **INCONCLUSIVE** means the available evidence or analysis cannot establish approval.

A witness binds the model, acquisition and artifact identities. The checker validates the required branches, terminal conditions and decreasing termination ranks. Match the Passport’s hashes against the executables being promoted. The recorded gate cannot verify an unmeasured build by inspecting surrounding source changes. [Passport specification](docs/PASSPORT.md)

## Validation and scope

The host regression covers 82 engine tests, 10 API tests plus six subtests, five contract workflows, and frozen model evaluations. The workstation tests exercise both local and static modes. The 324-case reference oracle and 284-case singleton-belief comparison are finite model tests. In 91 differential cases, the release planner returned `FAIL` and the projection returned `INCONCLUSIVE`. Both blocked promotion. General planner equivalence was not established. [Validation](docs/VALIDATION.md) · [Evaluation methodology](benchmarks/README.md)

The native evidence covers registered, bounded protocols on QNX 8 x86-64 in QEMU. The toolkit and reviewed adapters form the trust boundary. The persistence mutation removing `fsync` survived. Physical power-loss durability, real-time guarantees, field adoption and safety certification remain unverified. [Limitations](docs/LIMITATIONS.md)

## Repository map

| Path | Purpose |
|---|---|
| `bin/`, `engine/` | Contract launcher, planners, evidence binding, certificate checkers and Passports |
| `native/`, `integrations/` | QNX services, experiment drivers and documented external integration |
| `scenarios/`, `challenges/`, `evidence/` | Models, sealed observations and accepted and rejected certificates |
| `backend/`, `frontend/` | Loopback API and workstation with a read-only static export |
| `tests/`, `benchmarks/`, `scripts/`, `.github/` | Regression tests, comparison methods, reproduction and CI |
| `docs/` | [Codelab](docs/CODELAB.md), [reproduction](docs/REPRODUCTION.md) and [publication audit](docs/SUBMISSION_READINESS.md) |

CONTINUUM was designed and developed by Pranav Pokkula using AI-assisted engineering tools. Original code is Apache-2.0. [License](LICENSE) · [Third-party notices](THIRD_PARTY_NOTICES.md) · [AI assistance](AI_ASSISTANCE.md) · [Contributing](CONTRIBUTING.md) · [Security](SECURITY.md)
