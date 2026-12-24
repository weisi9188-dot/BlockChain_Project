"""Self-contained HTML. Embed only selected event fields and anonymous run IDs."""
import json
from pathlib import Path


def render(path, detail, results, report):
    runs = []
    for row in detail:
        key = row["scenario"], row["strategy"], row["seed"]
        rounds = []
        for r in results[key]:
            item = {k: r.get(k) for k in ("slot", "wait_ms", "deadline_ms", "slow_fraction",
                    "decision_ms", "risk", "risk_threshold", "success", "targets", "missing",
                    "scores", "routes")}
            item["events"] = [[e["column"], e["peer"], e["backup"], e["start_ms"],
                               e["end_ms"], e["verified"], e["error"]] for e in r["events"]]
            rounds.append(item)
        runs.append(dict(summary=row, rounds=rounds))
    data = json.dumps(dict(kind=report["kind"], expected=report["expected"], runs=runs),
                      separators=(",", ":"), allow_nan=False).replace("<", "\\u003c")
    template = Path(__file__).with_name("replay.html").read_text(encoding="utf-8")
    path.write_text(template.replace("__TRIAL_DATA__", data), encoding="utf-8")
