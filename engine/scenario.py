"""Strict JSON release graph. Scenario data never becomes executable code."""
import hashlib
import json
import re
from pathlib import Path

ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,95}\Z")
OPERATIONS = {"upgrade", "rollback", "migrate", "restore", "snapshot", "restart", "probe"}
OUTCOMES = {"normal", "after_commit", "failed_restart", "ipc_loss", "partial_write", "terminated", "recovery_failed"}


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False).encode()


def digest(value):
    return hashlib.sha256(canonical(value)).hexdigest()


def unique_keys(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate JSON key: {key}")
        result[key] = value
    return result


def parse_json(text):
    return json.loads(text, object_pairs_hook=unique_keys, parse_constant=lambda x: fail(f"invalid JSON number: {x}"))


def load(path):
    path = Path(path)
    if path.stat().st_size > 2_000_000:
        fail("scenario exceeds 2 MB")
    return validate_scenario(parse_json(path.read_text()))


def fail(message):
    raise ValueError(message)


def require(condition, message):
    if not condition:
        fail(message)


def fields(obj, names, where):
    require(type(obj) is dict, f"{where}: object required")
    required = set(names.split())
    if set(obj) != required:
        fail(f"{where}: missing {sorted(required - set(obj))}, unexpected {sorted(set(obj) - required)}")


def identifier(value, where):
    require(type(value) is str and ID.fullmatch(value), f"{where}: expected an identifier")


def string(value, where):
    require(type(value) is str and 0 < len(value) <= 2048, f"{where}: expected 1–2048 characters")


def strings(value, where, *, ids=False):
    require(type(value) is list, f"{where}: list required")
    for item in value:
        (identifier if ids else string)(item, where)
    require(len(set(value)) == len(value), f"{where}: duplicate values")


def mapping(value, where, limit=4096, empty=False):
    require(type(value) is dict and (empty or value) and len(value) <= limit, f"{where}: expected a bounded object")
    for key in value:
        identifier(key, where)


def integer(value, where, low, high):
    require(type(value) is int and low <= value <= high, f"{where}: expected integer in [{low}, {high}]")


def member(value, choices, where):
    require(type(value) is str and value in choices, f"{where}: unknown reference {value!r}")


def stable_state(state):
    """history is an ordered summary. All other list dimensions are sets by schema."""
    return {**state, "contracts": sorted(state["contracts"]), "recovery": sorted(state["recovery"])}


def state_id(state):
    semantic = dict(stable_state(state))
    semantic.pop("health")
    return digest(semantic)


def validate_scenario(s):
    fields(s, "format id revision title assumptions services checks states initial desired approved_recovery actions limits", "scenario")
    integer(s["format"], "format", 1, 1)
    integer(s["revision"], "revision", 1, 65535)
    identifier(s["id"], "id")
    string(s["title"], "title")
    strings(s["assumptions"], "assumptions")
    fields(s["limits"], "states edges", "limits")
    integer(s["limits"]["states"], "limits.states", 1, 4096)
    integer(s["limits"]["edges"], "limits.edges", 1, 16384)
    services = s["services"]
    mapping(services, "services", 32)
    for name, service in services.items():
        fields(service, "versions depends_on role", name)
        mapping(service["versions"], name + ".versions", 32)
        for artifact in service["versions"].values():
            identifier(artifact, name + ".artifact")
        strings(service["depends_on"], name + ".depends_on", ids=True)
        require(set(service["depends_on"]) <= services.keys(), f"{name}: unknown dependency")
        string(service["role"], name + ".role")
    checks = s["checks"]
    mapping(checks, "checks", 16384)
    for name, check in checks.items():
        fields(check, "contract expected", name)
        identifier(check["contract"], name)
        string(check["expected"], name)
    states = s["states"]
    mapping(states, "states")
    for key in ("initial", "desired"):
        member(s[key], states, key)
    strings(s["approved_recovery"], "approved_recovery", ids=True)
    identities = {}
    for name, state in states.items():
        fields(state, "versions availability communication persistent workload contracts recovery history fault_budget health", name)
        for key in ("versions", "availability"):
            require(type(state[key]) is dict and state[key].keys() == services.keys(), f"{name}.{key}: name every service")
        for service, version in state["versions"].items():
            member(version, services[service]["versions"], name + ".versions")
            member(state["availability"][service], {"up","down","failed"}, name + ".availability")
        for key in ("communication", "persistent", "workload"):
            mapping(state[key], name + "." + key, 64, empty=True)
            for value in state[key].values():
                string(value, name + "." + key)
        for key in ("contracts", "recovery", "history"):
            strings(state[key], name + "." + key, ids=True)
        require(set(state["recovery"]) <= OPERATIONS, f"{name}: unsupported recovery operation")
        require(set(state["contracts"]) <= {v["contract"] for v in checks.values()}, f"{name}: undeclared contract")
        require(state["contracts"], f"{name}: declare active contracts")
        if state["health"] is not None:
            member(state["health"], checks, name + ".health")
            require(checks[state["health"]]["contract"] in state["contracts"], f"{name}: health contract is inactive")
        integer(state["fault_budget"], name + ".fault_budget", 0, 32)
        # A probe name is an evidence handle, not a semantic state dimension.
        identity = state_id(state)
        require(identity not in identities, f"{name}: duplicate canonical state of {identities.get(identity)}")
        identities[identity] = name
    for name in [s["initial"], s["desired"], *s["approved_recovery"]]:
        member(name, states, "terminal")
        require(states[name]["health"] is not None, f"{name}: initial/terminal requires health probe")
    for name in s["approved_recovery"]:
        require(states[name]["fault_budget"] < states[s["initial"]]["fault_budget"], f"{name}: recovery requires a consumed modeled fault")
    require(type(s["actions"]) is list and len(s["actions"]) <= 8192, "actions: expected a bounded list")
    selectors = set()
    evidence_slots = {}
    for name, state in states.items():
        if state["health"] is not None:
            check = state["health"]
            require(check not in evidence_slots, f"{name}: reused state health evidence")
            evidence_slots[check] = name
    for action in s["actions"]:
        fields(action, "id from kind service outcomes", "action")
        identifier(action["id"], "action.id")
        start = action["from"]
        member(start, states, "action.from")
        op = action["kind"]
        member(op, OPERATIONS, "action.kind")
        member(action["service"], services, "action.service")
        if op in {"rollback", "restart", "restore"}:
            require(op in states[start]["recovery"], f"{start}: {op} absent from available recovery operations")
        key = (start, action["id"])
        require(key not in selectors, f"duplicate action {key}")
        selectors.add(key)
        outcomes = action["outcomes"]
        mapping(outcomes, "action.outcomes", len(OUTCOMES))
        require("normal" in outcomes and set(outcomes) <= OUTCOMES, f"{key}: unsupported/missing normal outcome")
        for event, edge in outcomes.items():
            fields(edge, "to check", str(key))
            target = edge["to"]
            member(target, states, "edge.to")
            check = edge["check"]
            member(check, checks, "edge.check")
            require(checks[check]["contract"] in states[start]["contracts"] or checks[check]["contract"] in states[target]["contracts"],
                    f"{key}: observation contract is inactive at both endpoints")
            require(check not in evidence_slots, f"{key}: evidence {check} already assigned to {evidence_slots.get(check)}")
            evidence_slots[check] = key
            require(states[target]["fault_budget"] == states[start]["fault_budget"] - (event != "normal"), f"{key}.{event}: inconsistent remaining fault budget")
    return s
