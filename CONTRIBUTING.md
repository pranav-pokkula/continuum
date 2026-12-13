# Contributing

Start with the host-only quickstart in README.md. Add a scenario under scenarios/development before extending the planner. Define the controllable action, every required outcome, its evidence requirement and a terminal policy. Include both a healthy case and a failing or inconclusive case.

For native changes, build with the existing SDK and rerun the isolated workload after changing its probe or service. Classify host results and QNX results explicitly. Keep the frozen evaluation immutable; document new revisions alongside previous results. Include the command, scenario digest, test outcome and remaining uncertainty in change descriptions.

The original project uses Apache-2.0. Ownership review and publication are reserved to the owner.

Run the engine tests and all recorded release gates from the root.

```sh
python3 -m unittest discover -s tests
sh scripts/check_recorded_release.sh
```

For workstation changes, install the backend development requirements in a virtual environment. Run `npm --prefix frontend ci`, `npm --prefix frontend run build` and `npm --prefix frontend test` after installing Chromium with Playwright.

For a bug report, include the source revision, platform, scenario, evidence classification, expected verdict and a minimal public reproduction. Send suspected security issues privately as described in [SECURITY.md](SECURITY.md).
