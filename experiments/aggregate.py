"""Read only a batch package. Audit all files before writing any tables."""
import argparse
import csv
from collections import defaultdict
from hashlib import sha256
import json
from math import ceil
from pathlib import Path
from statistics import mean, stdev

from peerdas.strategy import STRATEGIES
from peerdas.ml_strategy import RiskModel
from .batch import schedule
from .records import combo, inspect_log, read_index
from .train_model import scores


def table(path, fields, records):
    with path.open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=fields)
        writer.writeheader()
        for record in records:
            writer.writerow({k: "NA" if record[k] is None else record[k] for k in fields})


def audit(root, pilot=False):
    entries = read_index(root)
    if not entries:
        raise ValueError("no index entries")
    plan_path = root / "plan.json"
    plan = json.loads(plan_path.read_text(encoding="utf-8")) if plan_path.exists() else {}
    policies = plan.get("policies", list(STRATEGIES))
    if policies not in (list(STRATEGIES), [*STRATEGIES, "ml"]):
        raise ValueError("unexpected policy set")
    if plan and plan["kind"] != ("pilot" if pilot else "formal"):
        raise ValueError("use --pilot only for pilot folders")
    expected = set(schedule(policies))
    model = RiskModel(root / "model.json") if "ml" in policies else None
    if model and (model.model_id != plan["model_id"] or
                  any(seed in model.seeds for _, _, seed in expected)):
        raise ValueError("model fingerprint or evaluation seed mismatch")
    results, excluded, errors = {}, [], []
    frozen = None
    prior = {}
    for entry in entries:
        key, rid = combo(entry), entry["run_id"]
        if entry.get("retry_of") is not None and prior.get(entry["retry_of"]) != key:
            errors.append(f"{rid}: unknown or mismatched retry_of")
        prior[rid] = key
        eligible = (entry["kind"] == "formal" and entry["machines"] == 4
                    and entry["status"] == "complete")
        if entry["selected"] and not eligible:
            errors.append(f"{rid}: ineligible selection")
        include = (entry["kind"] == "pilot" and entry["status"] == "complete"
                   if pilot else entry["selected"])
        if not include:
            excluded.append([entry["file"], entry["status"], entry.get("note")])
            continue
        if key not in expected or key in results:
            errors.append(f"{rid}: duplicate or unexpected combination {key}")
            continue
        status, rows, reason = inspect_log(root, entry)
        if status != "complete" or len(rows) != entry["rounds_written"]:
            errors.append(f"{entry['file']}: {reason or 'wrong status/count'}")
            continue
        if key[1] == "ml":
            history = []
            for row in rows:
                if (model.decide(history) != (row["wait_ms"], row["risk"]) or
                        model.threshold != row["risk_threshold"]):
                    errors.append(f"{rid}: cannot reproduce ML decision at slot {row['slot']}")
                    break
                history.append(row["slow_fraction"])
        params = {k: entry[k] for k in ("commit", "block_id", "codec", "blobs", "deadline_ms",
                                       "node_id", "rounds_planned", "machines")}
        if (any(plan.get(k, v) != v for k, v in params.items()) or
                frozen is not None and params != frozen or
                entry.get("model_id") != (plan.get("model_id") if key[1] == "ml" else None)
                or (not pilot and (params["rounds_planned"], params["blobs"],
                                   params["node_id"], params["deadline_ms"]) != (100, 1, 7594, 180))):
            errors.append(f"{rid}: inconsistent frozen parameters")
            continue
        frozen = params
        results[key] = rows
    if errors:
        raise ValueError("\n".join(errors))
    if not results:
        raise ValueError("no eligible complete runs, check the plan and the index")
    return results, {"kind": "pilot" if pilot else "formal", "included": len(results),
                     "expected": len(expected), "missing": sorted(expected - results.keys()),
                     "excluded": excluded, "parameters": frozen, "model_id": plan.get("model_id")}


def aggregate(root, out, pilot=False):
    results, report = audit(root, pilot)
    write_results(out, results, report)


def write_results(out, results, report):
    detail, ml, timing, groups = [], [], [], defaultdict(list)
    metrics = ("success_rate", "requests_per_round", "p95_capped_ms", "bytes_per_round")
    for key, rows in sorted(results.items()):
        scene, policy, seed = key
        times = sorted(r["elapsed_ms"] for r in rows)
        info = dict(run_id=rows[0]["run_id"], scenario=scene, strategy=policy, seed=seed,
                    rounds=len(rows), success_rate=mean(r["success"] for r in rows),
                    requests_per_round=mean(r["requests"] for r in rows),
                    p95_capped_ms=times[ceil(.95 * len(rows)) - 1],
                    bytes_per_round=mean(r["response_bytes"] for r in rows))
        detail.append(info)
        groups[scene, policy].append(info)
        if all("decision_ms" in r for r in rows):
            totals = [r["decision_ms"] + r["elapsed_ms"] for r in rows]
            timing.append(dict(run_id=info["run_id"], scenario=scene, strategy=policy, seed=seed,
                               decision_ms=mean(r["decision_ms"] for r in rows),
                               including_decision_rate=mean(
                                   r["success"] and t <= r["deadline_ms"] for r, t in zip(rows, totals)),
                               wait50_count=sum(r["wait_ms"] == 50 for r in rows),
                               backups=sum(r["requests"] - len(r["targets"]) for r in rows)))
        if policy == "ml" or any(r.get("risk") is not None for r in rows):
            pairs = [(r["risk"], r["slow_fraction"] > 0) for r in rows if r["risk"] is not None]
            ml.append(dict(run_id=info["run_id"], scenario=scene, seed=seed, predictions=len(pairs),
                           inference_ms=mean(r["inference_ms"] for r in rows),
                           **scores(pairs, rows[0]["risk_threshold"])))
    grouped = []
    for (scene, policy), runs in groups.items():
        g = dict(scenario=scene, strategy=policy, seeds=len(runs))
        for name in metrics:
            values = [r[name] for r in runs]
            g[name] = mean(values)
            g[name + "_sd"] = stdev(values) if len(values) > 1 else None
        grouped.append(g)
    out.mkdir(parents=True, exist_ok=True)
    table(out / "summary.csv", ["run_id", "scenario", "strategy", "seed", "rounds", *metrics], detail)
    table(out / "timing.csv", ["run_id", "scenario", "strategy", "seed", "decision_ms",
          "including_decision_rate", "wait50_count", "backups"], timing)
    table(out / "groups.csv", ["scenario", "strategy", "seeds",
          *[field for name in metrics for field in (name, name + "_sd")]], grouped)
    table(out / "predictions.csv", ["run_id", "scenario", "seed", "predictions", "inference_ms",
          "threshold", "tp", "tn", "fp", "fn", "accuracy", "precision", "recall", "f1"], ml)
    (out / "coverage.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    if detail:
        names = ["coverage.json", "summary.csv", "groups.csv", "predictions.csv", "timing.csv"]
        if report.get("study") == 2:
            names += ["sources.csv", "cold.csv", "correlation.csv", "paired.csv"]
        files = {f: sha256((out / f).read_bytes()).hexdigest() for f in names}
        evidence = dict(block_id=report["parameters"]["block_id"], kind=report["kind"],
                        commit=report["parameters"]["commit"], model_id=report["model_id"],
                        files=files, included=len(results), expected=report["expected"])
        (out / "evidence.json").write_text(json.dumps(evidence, indent=2), encoding="utf-8")
        from .replay import render
        render(out / "replay.html", detail, results, report)
    print(f"{report['kind']}: {len(detail)} included, {len(report['missing'])} missing, "
          f"{len(report['excluded'])} excluded. See {out / 'coverage.json'}")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("root", type=Path)
    p.add_argument("--out", type=Path)
    p.add_argument("--pilot", action="store_true")
    args = p.parse_args()
    try:
        aggregate(args.root, args.out or args.root / ("pilot-report" if args.pilot else "report"),
                  args.pilot)
    except (OSError, KeyError, TypeError, ValueError) as exc:
        raise SystemExit(str(exc))
