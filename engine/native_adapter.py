"""Binding between the built-in QNX harness and the exact industrial model it exercises."""
from .scenario import digest, require

INDUSTRIAL_SHA256 = "4d2b1fe3af8dd6f32f82cb3fa1891e2280d0cbb81476314417e73e178201433c"
ALL_RELEASE_BRANCHES = {"direct_normal", "exposed_interruption", "protected_normal", "protected_interruption"}
BRANCHES = {
    "initial.health": ALL_RELEASE_BRANCHES,
    "controller.upgrade": ALL_RELEASE_BRANCHES,
    "sensor.upgrade": ALL_RELEASE_BRANCHES,
    "config.upgrade": ALL_RELEASE_BRANCHES,
    "sensor.early_upgrade": {"legacy_record_matrix"},
    "config.snapshot": {"protected_normal", "protected_interruption"},
    "migrate.normal": {"direct_normal"},
    "migrate.interrupt": {"exposed_interruption"},
    "protected_migrate.normal": {"protected_normal"},
    "protected_migrate.interrupt": {"protected_interruption"},
    "rollback.exposed": {"exposed_interruption"},
    "restore.protected": {"protected_interruption"},
    "desired.health": {"direct_normal", "protected_normal"},
    "restored.health": {"protected_interruption"},
}
CONTROLLER_PROBES = {"initial.health","controller.upgrade","sensor.upgrade","config.upgrade",
                     "desired.health","restored.health","rollback.exposed","sensor.early_upgrade"}


def require_supported(scenario):
    require(digest(scenario) == INDUSTRIAL_SHA256,
            "native harness requires its exact versioned industrial scenario; this definition has no native adapter")


def _measurement_matches(state, event):
    if type(event.get("branch")) is not str or event["branch"] not in BRANCHES[event["check"]]:
        return False
    versions = {service:int(v) for service, v in state["versions"].items()}
    if event.get("versions") != versions:
        return False
    pids = event.get("pids")
    if not isinstance(pids, dict) or pids.keys() != versions.keys():
        return False
    live = []
    for name, status in state["availability"].items():
        pid = pids[name]
        if type(pid) is not int or (pid != 0 if status == "down" else pid <= 0):
            return False
        if pid > 0:
            live.append(pid)
    if len(set(live)) != len(live):
        return False
    record = state["persistent"]
    if event.get("state_read") != "ok" or event.get("schema") != int(record["schema"]) or event.get("threshold_mc") != int(record["threshold_mC"]):
        return False
    if record["snapshot"] == "absent":
        if event.get("snapshot_read") != "snapshot_missing":
            return False
    elif (event.get("snapshot_read"),event.get("snapshot_schema"),event.get("snapshot_threshold_mc")) != ("ok",1,45000):
        return False
    if event["check"] in CONTROLLER_PROBES and event["verdict"] == "PASS":
        return (event["observed"] == "ok" and event.get("wire_encoding") == versions["sensor"] and
                event.get("received_mc") == int(state["workload"]["temperature_mC"]))
    return True


def bind_native(s, events):
    require_supported(s)
    targets = {state["health"]:state for state in s["states"].values() if state["health"]}
    targets.update({e["check"]:s["states"][e["to"]] for a in s["actions"] for e in a["outcomes"].values()})
    bound = []
    for event in events:
        key = event.get("check")
        if key in targets and not _measurement_matches(targets[key], event):
            event = {**event, "verdict":"UNKNOWN", "observed":"native observation disagrees with the modeled branch, processes, or persistent state"}
        bound.append(event)
    return bound
