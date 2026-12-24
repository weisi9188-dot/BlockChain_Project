"""Index checks shared by the batch writer and offline reader."""
from collections import Counter
import json
import math
from pathlib import Path
import re

from peerdas.topology import holders, targets

FIELDS = ("scenario", "strategy", "seed", "node_id", "blobs", "block_id",
          "codec", "deadline_ms", "rounds_planned")
KEY = FIELDS[:3]


def combo(row):
    return tuple(row[k] for k in KEY)


def within(root, name):
    if not isinstance(name, str) or not name or "\\" in name or ":" in name:
        raise ValueError("invalid package path")
    path = Path(name)
    resolved = (root / path).resolve()
    if path.is_absolute() or ".." in path.parts or not resolved.is_relative_to(root.resolve()):
        raise ValueError("file outside package")
    return resolved


def atomic(path, text):
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(text, encoding="utf-8")
    tmp.replace(path)


def validate_round(r):
    if "decision_ms" in r and not 0 <= r["decision_ms"] < math.inf:
        raise ValueError("invalid decision latency")
    cols = targets(r["node_id"])
    events = r["events"]
    if r["targets"] != cols or not 8 <= len(events) <= 16 or len(events) != r["requests"]:
        raise ValueError("targets or request count")
    seen, arrived = set(), {}
    slow = 0
    for e in events:
        c, backup = e["column"], e["backup"]
        if (type(backup) is not bool or c not in cols or (c, backup) in seen
                or e["peer"] != (r["routes"][str(c)][backup] if r.get("study")==2 else holders(c)[backup])
                or type(e["verified"]) is not bool
                or e["verified"] != (e["error"] == "") or type(e["bytes"]) is not int
                or e["bytes"] < 0 or not 0 <= e["start_ms"] <= e["end_ms"]
                or not math.isfinite(e["end_ms"]) or type(e["delay_ms"]) is not int):
            raise ValueError("invalid event")
        seen.add((c, backup))
        if not backup and (not e["verified"] or e["end_ms"] > 100):
            slow += 1
        if e["verified"] and e["end_ms"] <= r["deadline_ms"]:
            arrived[c] = min(e["end_ms"], arrived.get(c, math.inf))
    missing = sorted(set(cols) - arrived.keys())
    elapsed = r["deadline_ms"] if missing else max(arrived.values())
    if (any((c, False) not in seen for c in cols)
            or r["missing"] != missing or r["valid_count"] != len(arrived)
            or r["success"] is not (not missing) or r["slow_fraction"] != slow / 8
            or r["elapsed_ms"] != elapsed or not 0 < r["wait_ms"] <= 100
            or r["response_bytes"] != sum(e["bytes"] for e in events)):
        raise ValueError("event totals disagree with round")


def verify_snapshot(path, item):
    data = json.loads(path.read_text(encoding="utf-8"))
    if data["run_id"] != item["run_id"] or data["stage"] != "all_up":
        raise ValueError("wrong snapshot")
    for peer, count in zip(("P0", "P1", "P2"), (85, 86, 85)):
        p = data["peers"][peer]
        if p["online"] is not True or p["block_id"] != item["block_id"] or p["count"] != count:
            raise ValueError("inconsistent snapshot")


def inspect_log(root, item):
    """Recompute status from disk, never infer a successful batch from an index flag."""
    rows = []
    try:
        if not re.fullmatch("[a-f0-9]{32}", item["run_id"]):
            raise ValueError("bad run_id")
        lines = within(root, item["file"]).read_bytes().splitlines()
        for slot, line in enumerate(lines):
            try:
                row = json.loads(line)
            except (json.JSONDecodeError, UnicodeDecodeError):
                if slot == len(lines) - 1 and slot < item["rounds_planned"]:
                    return "partial", rows, "incomplete last line"
                raise
            rows.append(row)
        history = []
        for slot, row in enumerate(rows):
            if (row.get("study") != item.get("study") or
                    row.get("plan_id") != item.get("plan_id")):
                raise ValueError("study mismatch")
            if row["slot"] != slot or any(row[k] != item[k] for k in ("run_id", *FIELDS)):
                raise ValueError("slot or run metadata mismatch")
            if row.get("model_id") != item.get("model_id") or row.get("window", 20) != 20:
                raise ValueError("model or ablation mismatch")
            if item["strategy"] == "ml":
                risk = row["risk"]
                if (not item.get("model_id") or (risk is None) != (slot == 0)
                        or risk is not None and not 0 <= risk <= 1
                        or not 0 < row["risk_threshold"] < 1 or row["inference_ms"] < 0):
                    raise ValueError("invalid ML record")
                expected = 50 if risk is not None and risk >= row["risk_threshold"] else 100
            elif item.get("study") == 2:
                expected = row["wait_ms"]  # Full deterministic replay in study_report.
            else:
                from peerdas.strategy import wait_ms
                expected = wait_ms(item["strategy"], history)
            if row["wait_ms"] != expected:
                raise ValueError("wrong strategy decision")
            validate_round(row)
            history.append(row["slow_fraction"])
        if len(rows) < item["rounds_planned"]:
            return "partial", rows, "missing rounds"
        if not rows or len(rows) > item["rounds_planned"]:
            raise ValueError("unexpected round count")
        verify_snapshot(within(root, item["health_file"]), item)
        return "complete", rows, ""
    except (OSError, TypeError, KeyError, ValueError, IndexError) as exc:
        return "invalid", rows, str(exc) if not isinstance(exc, OSError) else type(exc).__name__


def read_index(root):
    index = root / "index.jsonl"
    if not index.exists():
        return []
    entries = [json.loads(s) for s in index.read_text(encoding="utf-8").splitlines()]
    ids = Counter(r["run_id"] for r in entries)
    if ids and max(ids.values()) > 1:
        raise ValueError("duplicate run_id: " + str([i for i, n in ids.items() if n > 1]))
    for item in entries:
        if type(item["selected"]) is not bool:
            raise ValueError("selected must be boolean")
        within(root, item["file"])
        if item.get("health_file") is not None:
            within(root, item["health_file"])
    return entries
