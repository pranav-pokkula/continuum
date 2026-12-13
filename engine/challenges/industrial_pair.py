"""Translate the six acquired deployment trials into policy checks."""
from ..scenario import require


def observations(rows):
    probes, visible = {}, {}
    require(len(rows) == 6, "expected six industrial trials")
    for line, row in enumerate(rows, 1):
        name = row["check"]
        parts = name.split(".")
        require(len(parts) == 2, "invalid trial key")
        h, a = parts
        require(h in ("before", "after") and a in ("legacy", "current", "inspect"), "unsupported paired trial")
        schema = 1 if h == "before" else 2
        version = {"legacy": 1, "current": 2, "inspect": schema}[a]
        compatible = version >= schema
        paired = version == schema
        expected = dict(rc=-1, checkpoint_exit=75, schema=schema, final_schema=schema, threshold=45000,
                        final_threshold=45000, diagnosis=schema if a == "inspect" else 0, sensor=2,
                        controller=2, config=version, sample=42000 if compatible else 0,
                        health="ok" if compatible else "schema_unsupported",
                        observed="paired" if paired else "unpaired", verdict="PASS" if paired else "FAIL")
        require(all(type(row.get(k)) is type(v) and row[k] == v for k, v in expected.items()), "industrial trial disagrees with model")
        require(all(type(row.get(k)) is int and row[k] > 0 for k in ("old_pid","restart_pid","errno"))
                and row["old_pid"] != row["restart_pid"], "missing process restart or IPC error")
        observation = f"rc=-1,errno={row['errno']},restarted=true"
        require(visible.setdefault(h, observation) == observation, "variable observation within history")
        key = name + ".finish" if a == "inspect" else name
        require(key not in probes, "duplicate trial")
        probes[key] = {"verdict": row["verdict"], "lines": [line]}
        if a == "inspect":
            probes[name + ".observe"] = {"verdict": "PASS", "lines": [line]}
        probes.setdefault(h + ".initial", {"verdict":"PASS", "lines":[]})["lines"].append(line)
    return probes, visible
