# Recovery decision experiments

The [frozen definitions](method.json) and [hash](method.sha256) precede the comparison. Nine implementer-authored cases share two workload models. Every method gets the same case, with explicitly declared nominal-probe inputs for A and C. D additionally sees the hidden state. F may change the installed intervention set. Its expected outcome is defined separately from the current release's verdict. The original 20-case release comparison remains in [release validation](../docs/VALIDATION.md).

| Method | Matched expectations / 9 | Approvals on expected FAIL | Conclusive on expected INCONCLUSIVE |
|---|---:|---:|---:|
| A · Final nominal probe | 3 | 3 | 3 |
| B · Static dependency order | 3 | 3 | 3 |
| C · Nominal compatibility probes | 3 | 3 | 3 |
| D · Full-state recovery | 6 | 2 | 1 |
| E · Observation-limited recovery | 9 | 0 | 0 |
| F · Supported intervention and checked witness | 9 | 0 | 0 |

No method returned FAIL on an expected PASS. Two cases have a demonstrated baseline observation conflict with separate state-specific actions. E identified both. In the case with an unmeasured diagnostic and a working receipt, E remained inconclusive and F verified the alternative. The per-case results include explored beliefs, choices, selected subsets and actual checker outcomes. This is a comparison of the implemented methods on known cases. It supplies no performance or adoption estimate for other software. [Raw decisions](results.json)

An independent decision-table oracle enumerated 324 combinations of action-contract results, available observations and diagnostic permission. It matched the planner on all 324. Five separate modified copies of the production solver were detected by the oracle or the adverse mailbox and native regressions. Twelve malformed witnesses or substituted inputs were presented to the unmodified verifier. It rejected all twelve. The code mutant definitions and rejection messages are available for replay. [Adversarial runner](adversarial.py) · [Results](adversarial-results.json)

Host-side mutation of native persistence code is a separate experiment. The first tests detected five of seven mutants. A trailing-NUL test raised detection to six of seven. The removed fsync survived. Process restart cannot establish durability across a power cut. [Mutant catalog and results](../native/ambiguity/tests/mutation-final.json)

## Optional experiment selection

The offline selector estimates whether one additional PASS or FAIL probe could settle the decision. It can access only answers already disclosed. Pending ties use initial applicability and dependency order. All strategies receive the same applicable probes and unit cost. Missing probes return UNKNOWN and consume one query. At a budget of six queries, fixed order settled 3/9 cases, dependency order 2/9, adaptive order 3/9, and random order 34/144 over 16 seeds. Through resolution or exhaustion the three deterministic orders used 69, 71 and 68 queries respectively. All 171 terminal decisions matched the case expectations. This small replay provides no general efficiency claim or native timing measurement. [Experiment code](prioritization.py) · [Per-trial results](prioritization-results.json)

```sh
python3 benchmarks/compare.py
python3 benchmarks/adversarial.py
python3 benchmarks/prioritization.py
python3 native/ambiguity/tests/mutate.py
```
