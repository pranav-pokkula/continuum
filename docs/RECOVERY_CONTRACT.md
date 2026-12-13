# A Recovery Contract beside an application

Use an original CONTINUUM source extraction with Python 3.9 or later. The launcher resolves its installation directory, so a symlink in an existing PATH directory works from another checkout. The four commands need only the standard library for recorded acquisitions.

```sh
python3 bin/continuum init --adapter git-pick-v1 recovery.contract.json
python3 bin/continuum validate recovery.contract.json
python3 bin/continuum gate recovery.contract.json --output build/git-passport
```

Open the exported index.html. Expect VALID, then PASS and an accepted certificate. Commit the contract beside the application. To install a launcher, run `chmod +x bin/continuum` if your ZIP extractor discarded mode bits, then `ln -s "$PWD/bin/continuum" "$VIRTUAL_ENV/bin/continuum"` in an activated virtual environment. Its target checkout must remain available. Use an unused output name for a different result.

## File format and compatibility

The v1 object requires exactly five keys. `format` equals `continuum.recovery-contract.v1`. `application` equals the enclosed model ID, `adapter` selects a reviewed version, `model` embeds the complete existing release or challenge schema and `enabled` lists the selected supported interventions. The starter writes a complete example. The release schema describes services, state identity including history and remaining faults, available operations, all environmental branches, desired state and approved recovery terminals. The challenge schema adds observations, action domains, persistent goal fields, state invariant flags and intervention preconditions. Descriptive invariant text documents the intent. State flags, evidence checks, goal equality and checker constraints implement the decision.

An empty intervention list is meaningful. For the paired industrial and counter contracts it blocks the blind recovery policy. Changing operational semantics requires a separately reviewed model and adapter registration. Unsupported version, fields, executables or observation protocols cannot promote. Use the existing scenario/challenge commands and explicit fixtures while developing a new model.

## Trusted adapters

The five registrations are industrial-v1, counter-v1, sqlite-catalog-v1, git-pick-v1 and industrial-pair-v1. Each entry in engine/registered.json fixes the model digest, build receipt digest, reviewed recorded manifest digests, default intervention selection, and a fixed local acquisition entry point. Model-supplied commands and code loading are outside this interface. The industrial release validator lives in engine/native_adapter.py. The challenge dispatcher in engine/challenges/evidence.py binds each supported native protocol and translates measured rows to checks and visible observations.

For a new integration, follow integrations/git-pick/ from the frozen question and executable identity through scripts/git_pick.py and engine/challenges/git_pick.py. Declare component versions, goal, invariants, observation boundary, every supported action/outcome and raw checks first. Record original binary provenance and permitted distribution. Run the fixed protocol through the project-owned target driver, retain stdout, stderr, parsed index and source/build identities. Implement a strict row validator that rejects omissions, duplicates and inconsistent fields. Add a reviewed registration, positive and negative tests and an independently checked witness. Unregistered workloads require engineering review. A new manifest alone cannot authorize a native gate.

The gate snapshots one bundle, verifies its manifest, parses observed semantics, computes the policy and checks its witness. The installed toolkit, its registered receipts and the experiment operator are trusted. A malicious installation can replace pins. The certificate checker is separate from policy search and shares the model and observation validators. Exit codes are 0 verified PASS, 1 incompatible FAIL, 2 INCONCLUSIVE and 3 invalid input or acquisition error. `gate --bundle DIR` selects recorded evidence. `--certificate FILE` checks a supplied witness; otherwise a passing gate issues and checks one. Fixture-only exploration remains available through the original model commands.

## Fresh QNX and CI

With the existing pinned, authenticated loopback target and licensed binaries, run:

```sh
python3 bin/continuum rehearse recovery.contract.json --evidence build/new-git-run --output build/new-git-passport
```

The launcher runs only the registered acquisition, rechecks the receipt and gates that private acquisition directly. Each fresh run has a distinct manifest. Offline reuse as a native approval requires independent admission of that manifest to the trusted installation. The native industrial-pair runner requires the four reviewed service executables in build/native and the guest C compiler. See docs/REPRODUCTION.md for the existing target procedure. A source-only extraction can immediately gate recorded data.

The reusable .github/workflows/recovery-contract.yml checks out the caller and trusted tool separately. A protected caller workflow must pin the reusable workflow and supply the trusted toolkit repository and full commit SHA as constants, with recovery.contract.json at the caller root. Its output covers the measured artifact identities in that contract. Bind independently built release binaries to the Passport hashes before approving those binaries for deployment. For fresh acquisition, use the local authorized runner and promote only after its zero exit. The offline workflow requires no guest access. There is no remote CI run or public example repository URL for this edition.

After publication, a protected caller can use the following template. Replace both owner/repository names and both revision placeholders with the published toolkit identity. The uppercase placeholders keep this template inert until the owner supplies that information.

```yaml
name: Recovery gate
on: [pull_request]
permissions:
  contents: read
jobs:
  recorded:
    uses: OWNER/TOOLKIT/.github/workflows/recovery-contract.yml@REVIEWED_FULL_COMMIT_SHA
    with:
      toolkit_repository: OWNER/TOOLKIT
      toolkit_revision: REVIEWED_FULL_COMMIT_SHA
```
