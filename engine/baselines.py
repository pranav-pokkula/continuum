"""Deliberately limited comparison methods, run on the same finite graph and observations."""
from collections import defaultdict, deque
from graphlib import TopologicalSorter, CycleError


def compare(scenario, report):
    initial, goal = scenario["initial"], scenario["desired"]
    health = report["health"]
    final = health[goal]["verdict"]
    def release(v):
        return "INCONCLUSIVE" if v == "UNKNOWN" else v
    try:
        tuple(TopologicalSorter({name: service["depends_on"] for name, service in scenario["services"].items()}).static_order())
        dependency = "PASS"
    except CycleError:
        dependency = "FAIL"
    edges = defaultdict(list)
    for e in report["edges"]:
        edges[e["from"]].append(e)
    def normal_path(allow_unknown):
        allowed = {"PASS","UNKNOWN"} if allow_unknown else {"PASS"}
        todo = deque([(initial, [])])
        seen = {initial}
        while todo:
            name, path = todo.popleft()
            if health.get(name, {"verdict":"PASS"})["verdict"] not in allowed:
                continue
            if name == goal:
                return path
            for e in edges[name]:
                if e["outcome"] == "normal" and e["verdict"] in allowed and e["to"] not in seen:
                    seen.add(e["to"])
                    todo.append((e["to"], [*path, e]))
        return None
    path = normal_path(False)
    endpoint = {health[initial]["verdict"], final}
    if "FAIL" in endpoint:
        compatibility = "FAIL"
    elif path is not None and endpoint == {"PASS"}:
        compatibility = "PASS"
    elif normal_path(True) is not None or report["coverage"]["frontier"]:
        compatibility = "INCONCLUSIVE"
    else:
        compatibility = "FAIL"
    rollback = compatibility
    if compatibility == "PASS":
        # Conventional policy: follow the shortest normal path; immediately roll
        # back on interruption. No snapshot, forward repair or search for a detour.
        for step in path:
            for fault in edges[step["from"]]:
                if fault["action"] != step["action"] or fault["outcome"] == "normal":
                    continue
                results = [e["verdict"] if e["to"] in scenario["approved_recovery"] and health[e["to"]]["verdict"] == "PASS"
                           else ("UNKNOWN" if e["to"] in scenario["approved_recovery"] and health[e["to"]]["verdict"] == "UNKNOWN" else "FAIL")
                           for e in edges[fault["to"]] if e["kind"] == "rollback" and e["outcome"] == "normal"]
                if fault["verdict"] == "FAIL" or (fault["verdict"] == "PASS" and not ({"PASS","UNKNOWN"} & set(results))):
                    rollback = "FAIL"
                elif rollback == "PASS" and (fault["verdict"] == "UNKNOWN" or "PASS" not in results):
                    rollback = "INCONCLUSIVE"
        if report["coverage"]["frontier"] and rollback == "PASS":
            rollback = "INCONCLUSIVE"
    return {"final_release_only":release(final), "dependency_dag":dependency, "normal_cross_version":compatibility,
            "immediate_rollback":rollback, "recoverability":report["verdict"]}
