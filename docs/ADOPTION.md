# Developer adoption measurements

From a fresh Git archive of e361708 and then aa6ac49, a project operator created separate temporary Python environments with no pip or third-party packages. Neither extraction contained private settings, build artifacts or Git metadata. The enhanced launcher was installed by a symlink into its environment and invoked from a separate empty application directory. The result was a new contract, a validated model and an independently checked offline Passport for each of five adapters. No QNX installation was required for recorded verification.

| Single local run | Fallback | Contract edition |
|---|---:|---:|
| Create environment | 0.2613 s | 0.1474 s |
| Install optional launcher symlink | — | 0.0032 s |
| Industrial default gate only | 0.1654 s | 0.0905 s |
| Industrial starter + validation + gate | No contract starter | 0.3093 s |
| Counter with inspection, gate only | 0.0480 s | 0.0522 s |
| External Git starter + validation + gate | No Git adapter | 0.1237 s |

These are single host subprocess wall times, including interpreter startup. Extraction, research, reading and human work were outside these timings. Cache effects and run order limit comparisons. The fallback already demonstrated its default workload in one command. The improvement is a portable application-owned file, repeatable validation, and a uniform evidence-to-gate interface. A developer previously supplied the counter model path, evidence path and intervention on each explicit invocation. A registered application can now retain these choices in one generated contract and run one gate command. [Individual measurements](../benchmarks/adoption-measurements.json)

## Integrating an independently authored application

The project selected the existing QNX Git 2.51.0 binary. Version, binary digest, upstream reference, conflict scenario, expected invariants and procedure were frozen at 5e25d29. The elapsed interval from the recorded start of target discovery to the first sealed acquisition was 101 seconds on this already configured host. This excludes subsequent adapter, checker, packaging and documentation work and does not estimate onboarding time for a new developer. Zero Git application source changes and zero redistributed Git binaries. The experiment added one shell driver, one model, one Python acquisition entry point, one semantic observation validator and registration/dispatch. A supported end user maintains one generated contract. The guest's precise port source commit and build compiler remain unknown.

The native Git process returned conflict status 1, left three unmerged index stages and preserved the deployed HEAD and proposed commit reference. A new Git process aborted successfully, restored the local setting, removed the pending operation and left a clean worktree. The policy checker accepted two nodes and one choice. This project-operated test demonstrates applicability to independently authored software. Independent customer adoption, production use, real interruption of Git during a write and separately conducted human trials remain unmeasured. [Frozen protocol, license and upstream source](../integrations/git-pick/README.md)

## Acceptance boundary

The authenticated native acquisition-to-gate path was exercised on the industrial pair, including rebuilding its driver on the guest and a fresh six-trial policy retest. Model-only singleton projection produced conservative verdict differences, described in the experiment report. The transferable workflow was tested locally through the same launcher with valid, incompatible, missing, partial, unsupported, mismatched and synthetic inputs. GitHub-hosted execution, source publication and human feedback await owner action. The 169-second caption-led film remains the reviewed counter demonstration; the enhanced workflows are available through the guided review, codelab and portable Passports. [Experiment report](UNIFIED_EXPERIMENT.md)
