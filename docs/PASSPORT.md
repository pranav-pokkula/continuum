# Gate a release with recorded evidence

From the extracted source root, a Python 3.9+ interpreter and its standard library are sufficient.

```sh
python3 -m engine.passport --require-native --output build/industrial-passport
```

Open `build/industrial-passport/index.html` directly. The default inputs are the registered industrial model, its complete recorded QNX bundle and its checked-in policy certificate. The header should read PASS. Expand the policy, evidence rows and identities. The adjacent JSON carries the model, evidence summary, underlying observations, selected policy, original witness and independent checker result. Raw transcripts and the corresponding build receipt are in the source archive. A saved report can be read offline. To repeat verification, supply the original model and bundle to the CLI.

| Exit | Meaning for CI |
|---|---|
| 0 • PASS | Every required policy branch reaches an approved terminal within the stated model. The certificate passed its checker. |
| 1 • FAIL | A measured incompatibility or conflicting required actions defeats the proposed configuration. |
| 2 • INCONCLUSIVE | Evidence, modeled coverage or the requested native provenance is insufficient. Block promotion. |
| 3 • input or infrastructure error | A model, certificate, artifact identity, bundle integrity check or export failed. Block promotion and inspect stderr. |

The GitHub workflow runs the command with `--require-native --source-revision "$GITHUB_SHA"`. The example also compares the current industrial native build inputs with the recorded source receipt before running the gate. Require that job as a branch or deployment check when connecting a real repository. Rely on the current process exit status. A preexisting HTML file is never a substitute for a successful invocation. The workflow replays a fixed acquisition offline. Evaluating a new binary requires its own matching model, evidence and certificate, plus the caller's trusted association between the candidate binary and the recorded binary digest.

## Counter example

The blind counter policy returns 1. Enabling a diagnostic lets the controller choose between retry and skip. A receipt is another supported intervention and must already be installed when the request begins.

```sh
python3 -m engine.passport challenges/counter.json --bundle evidence/challenges/qnx-counter
python3 -m engine.passport challenges/counter.json --bundle evidence/challenges/qnx-counter --enable inspect --certificate evidence/certificates/counter-diagnosis.json --require-native
python3 -m engine.passport scenarios/examples/industrial.json
python3 -m engine.challenges.check challenges/counter.json evidence/challenges/qnx-counter evidence/certificates/rejected/omitted-observation-branch.json
```

Expected exits in order are 1, 0, 2 and 3. The last command runs the standalone challenge checker on a deliberately incomplete witness. The industrial checker reasons over full release states. The counter checker requires a common choice for all histories still consistent with an observation. Each checks its own model and evidence. The synthetic mailbox case can demonstrate model-scoped PASS, but `--require-native` withholds approval on fixture or host evidence.

## Identity and applicability

The schema tag is `continuum.release-passport.v1`. The passport identifier hashes canonical JSON with the identifier field omitted. It binds the model, evidence file digests, binary identities, policy and checker result. Fixed inputs, selected interventions and declared revision yield the same identifier. A caller-supplied Git revision labels the source used for review. Recorded build-input hashes and executable hashes identify what the acquisition actually used. Empty source fields mean unavailable. The checker verifies a bounded policy against supplied observations. A trusted acquisition or signature, validation of model completeness and hardware qualification require separate evidence.

For a new challenge, declare observations, allowable actions, outcomes, terminals and evidence checks before evaluation. Start with the template and the mailbox fixture, keep expected outcomes separate, and provide a registered semantic adapter before labeling evidence as native. [Authoring guide](CHALLENGES.md) · [Template](../challenges/TEMPLATE.md) · [Authorized native reproduction](REPRODUCTION.md)

## Developer adoption edition

Five allowlisted v1 Recovery Contracts drive recorded verification or serialized acquisition. Git conflict recovery and industrial schema pairing each have a native acquisition and a checked policy. The original release and belief planners retain their separate semantics. [Contract, commands and trust boundary](RECOVERY_CONTRACT.md) · [Industrial experiment and differential results](UNIFIED_EXPERIMENT.md)
