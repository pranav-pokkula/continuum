"""Bounded finite reachability games solved by monotonic attractor iteration."""
from collections import defaultdict, deque
from .evidence import read_bundle
from .native_adapter import INDUSTRIAL_SHA256, bind_native
from .scenario import digest, state_id, validate_scenario, require


def _observations(events):
    groups = defaultdict(list)
    for i, event in enumerate(events, 1):
        if "check" in event:
            groups[event["check"]].append((i, event))
    return groups


def plan(scenario, bundle=None):
    validate_scenario(scenario)
    if bundle is None:
        report = analyse(scenario, [], "unavailable", None)
        report["record"] = None
        report["analysis_mode"] = "model_without_observations"
        return report
    meta, events = read_bundle(bundle)
    require(meta["scenario"] == scenario["id"] and meta["scenario_sha256"] == digest(scenario), "bundle belongs to a different scenario definition")
    if meta["classification"] == "unavailable" or not meta["complete"]:
        events = []
    elif (meta["classification"] in {"actual_native_qnx","recorded_native"} or
          (meta["classification"] == "actual_host" and meta["scenario_sha256"] == INDUSTRIAL_SHA256 and
           meta["environment"].get("suite") == "all")):
        events = bind_native(scenario, events)
    report = analyse(scenario, events, meta["classification"], meta["id"])
    report["record"] = meta
    report["analysis_mode"] = "recorded_observations"
    return report


def analyse(s, events, classification, experiment):
    observations = _observations(events)
    def probe(check):
        rows = observations.get(check, [])
        if not rows:
            return "UNKNOWN", "missing completed observation", []
        for verdict in ("FAIL", "UNKNOWN", "PASS"):
            matching = [item for item in rows if item[1]["verdict"] == verdict]
            if matching:
                return verdict, matching[0][1]["observed"], [f"{experiment}/events.jsonl#{i}" for i, _ in rows]

    initial, desired = s["initial"], s["desired"]
    states = s["states"]
    terminals = {desired, *s["approved_recovery"]}
    actions = defaultdict(list)
    for action in sorted(s["actions"], key=lambda a: (a["from"], a["id"])):
        actions[action["from"]].append(action)
    explored = {initial}
    queue = deque([initial])
    frontier = set()
    edges = []
    moves = defaultdict(list)
    while queue:
        name = queue.popleft()
        if name in terminals:
            continue
        for action in actions[name]:
            branches = []
            for outcome, edge in sorted(action["outcomes"].items()):
                target, check = edge["to"], edge["check"]
                if len(edges) >= s["limits"]["edges"]:
                    frontier.add(target)
                    branches.append((outcome, None, "UNKNOWN"))
                    continue
                verdict, reason, evidence = probe(check)
                if target not in explored:
                    if len(explored) < s["limits"]["states"]:
                        explored.add(target)
                        queue.append(target)
                    else:
                        frontier.add(target)
                branches.append((outcome, target if target in explored else None, verdict))
                edges.append({"from": name, "action": action["id"], "service": action["service"], "kind": action["kind"],
                              "outcome": outcome, "to": target, "check": check, "verdict": verdict,
                              "reason": reason, "evidence": evidence})
            moves[name].append((action["id"], branches))
    health = {name: probe(state["health"])[0] for name, state in states.items() if state["health"] is not None}
    def attract(optimistic):
        # Rank zero = an admitted terminal. A later layer can depend only on earlier layers.
        good = {"PASS", "UNKNOWN"} if optimistic else {"PASS"}
        ranks = {t: 0 for t in sorted(terminals & explored) if health[t] in good}
        chosen = {}
        while True:
            wave = {}
            for name in sorted(explored - ranks.keys() - terminals):
                if health.get(name, "PASS") not in good:
                    continue
                for action_id, branches in moves[name]:
                    if all(v in good and (target in ranks or (optimistic and target is None)) for _, target, v in branches):
                        wave[name] = (action_id, branches, 1 + max(ranks.get(t, 0) for _, t, _ in branches))
                        break
            if not wave:
                return ranks, chosen
            for name, (action_id, branches, rank) in wave.items():
                ranks[name] = rank
                chosen[name] = {"action": action_id, "rank": rank, "branches": [{"outcome": o, "to": t} for o, t, _ in branches]}
    ranks, winning = attract(False)
    possible, _ = attract(True)
    verdict = ("FAIL" if health[initial] == "FAIL" or initial not in possible else
               "PASS" if health[initial] == "PASS" and initial in ranks else "INCONCLUSIVE")
    reachable_policy = {}
    sequence = []
    if verdict == "PASS":
        todo = [initial]
        while todo:
            n = todo.pop()
            if n in winning and n not in reachable_policy:
                reachable_policy[n] = winning[n]
                todo.extend(b["to"] for b in winning[n]["branches"])
        n = initial
        while n in reachable_policy:
            step = reachable_policy[n]
            sequence.append(step["action"])
            n = next(b["to"] for b in step["branches"] if b["outcome"] == "normal")
    alternatives = {}
    rejections = []
    for n in sorted(moves):
        for action_id, branches in moves[n]:
            if all(v == "PASS" and t in ranks and (n not in ranks or ranks[t] < ranks[n]) for _, t, v in branches):
                alternatives.setdefault(n, []).append(action_id)
            elif any(v == "FAIL" or (t is not None and t not in possible) for _, t, v in branches):
                rejections.append({"state": n, "action": action_id, "reason": "required branch failed or cannot reach an approved terminal"})
    blockers = []
    if health[initial] != "PASS":
        blockers.append(f"Initial health {health[initial]}: {states[initial]['health']}")
    for name in sorted(explored & terminals):
        if health[name] != "PASS":
            blockers.append(f"Terminal health {health[name]}: {states[name]['health']}")
    for name in sorted((explored & health.keys()) - terminals - {initial}):
        if health[name] != "PASS":
            blockers.append(f"Intermediate health {health[name]}: {states[name]['health']}")
    if frontier:
        blockers.append("Exploration budget reached")
    if initial not in possible:
        blockers.append("No finite policy reaches an approved terminal on every modeled branch")
    for row in edges:
        if row["verdict"] != "PASS":
            blockers.append(f"{row['check']} {row['verdict']}: {row['reason']}")
    # Shortest discovered *evidenced* trace to each reported failure, bounded to explored graph.
    paths = {initial: []}
    trace_queue = deque([initial])
    outgoing = defaultdict(list)
    for row in edges:
        outgoing[row["from"]].append(row)
    while trace_queue:
        name = trace_queue.popleft()
        for row in outgoing[name]:
            if row["verdict"] == "PASS" and row["to"] not in paths and row["to"] in explored:
                paths[row["to"]] = [*paths[name], row["check"]]
                trace_queue.append(row["to"])
    counterexamples = [
        {"state": row["from"], "action": row["action"], "outcome": row["outcome"], "trace": [*paths[row["from"]], row["check"]],
         "evidence": row["evidence"], "observed": row["reason"], **s["checks"][row["check"]]}
        for row in edges if row["verdict"] == "FAIL" and row["from"] in paths
    ]
    for case in counterexamples:
        # Only call a trace observed together when all steps appear in order on
        # the same named runner branch. A composed graph trace remains inspectable.
        trace = case["trace"]
        case["trace_evidence"] = []
        case["trace_scope"] = "composed_from_observations"
        if classification not in {"actual_native_qnx", "actual_host", "recorded_native"}:
            continue
        branch_names = sorted({e["branch"] for _, e in observations[trace[-1]] if type(e.get("branch")) is str})
        for branch in branch_names:
            selected = []
            for i, event in enumerate(events, 1):
                needed = trace[len(selected)]
                expected = "FAIL" if len(selected) == len(trace)-1 else "PASS"
                if event.get("branch") == branch and event.get("check") == needed and event.get("verdict") == expected:
                    selected.append(f"{experiment}/events.jsonl#{i}")
                    if len(selected) == len(trace):
                        break
            if len(selected) == len(trace):
                case.update(trace_scope="observed_in_one_branch", trace_evidence=selected, branch=branch)
                break
    total = sum(len(a["outcomes"]) for a in s["actions"])
    return {"id": s["id"], "scenario_sha256": digest(s), "verdict": verdict, "classification": classification,
            "experiment": experiment, "initial": initial, "desired": desired, "approved_recovery": s["approved_recovery"],
            "states": {n: {**s["states"][n], "identity": state_id(s["states"][n])} for n in sorted(explored)},
            "edges": edges, "policy": reachable_policy, "normal_sequence": sequence, "alternatives": alternatives,
            "rejected_actions": rejections, "blockers": blockers, "counterexamples": counterexamples,
            "health": {n: {"verdict": probe(states[n]["health"])[0], "evidence": probe(states[n]["health"])[2]} for n in sorted(health)},
            "coverage": {"explored_states": len(explored), "declared_states": len(states), "unexplored_states": sorted(states.keys()-explored),
                         "frontier": sorted(frontier), "evidenced_edges": sum(r["verdict"] != "UNKNOWN" for r in edges),
                         "total_edges": total, "explored_edges": len(edges), "limits": s["limits"]},
            "assumptions": s["assumptions"]}
