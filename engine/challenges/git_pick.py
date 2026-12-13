"""Semantic binding for the registered Git conflict/abort experiment."""
import re
from ..scenario import require

MODEL = "ee34679f3c8bb775ccf56b85a7fa3294d5828e21bb5672b903171a5f426de62d"
BINARY = "9a9e797a4f0e08160f4cdb8788c5280467737495c91bec55d5a19e684369aa3d"
SCRIPT = "8b4971eb0513ebaf77e95317adcd785420b1ef1f88637b903e331b49bb6da68d"


def observations(rows):
    require(len(rows) == 2, "expected conflict and abort observations")
    conflict, abort = rows
    for field in ("head", "proposal"):
        value = conflict.get(field)
        require(isinstance(value, str) and re.fullmatch("[0-9a-f]{40}", value), "missing commit identity")
    require(conflict["head"] != conflict["proposal"] and conflict.get("check") == "pick.conflict"
            and conflict.get("observed") == "unmerged" and type(conflict.get("status")) is int
            and conflict["status"] == 1 and conflict.get("stages") == 3, "incorrect conflict observation")
    require(abort.get("check") == "pick.abort" and abort.get("observed") == "restored"
            and abort.get("head") == conflict["head"] and abort.get("setting") == "local"
            and abort.get("status") == "clean" and abort.get("pending") is False, "deployment was not restored")
    require(all(row.get("verdict") == "PASS" for row in rows), "unexpected Git measurement verdict")
    return {row["check"]: {"verdict": "PASS", "lines": [i]} for i, row in enumerate(rows, 1)}
