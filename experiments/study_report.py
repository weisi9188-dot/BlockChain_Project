"""Offline replay of decisions, paired comparisons and cold-start results."""
from hashlib import sha256
import json
import re
from statistics import correlation, mean, StatisticsError

from peerdas.governance import fingerprint
from peerdas.topology import PEERS, holders
from .access import validate_bundle, check_access
from .aggregate import table, write_results
from .records import read_index, combo, within
from .study_core import replay, schedule, verify_model


def audit(root):
    plan, model, bundle = [json.loads((root/f"{name}.json").read_bytes())
                           for name in ("plan", "model", "bundle")]
    verify_model(model)
    formal = plan["kind"] == "formal"
    validate_bundle(bundle, formal=formal)
    access = json.loads((root/"access.json").read_bytes())
    check_access(access, bundle)
    if plan["access_id"] != fingerprint(access):
        raise ValueError("access evidence changed")
    expected = set(schedule())
    if (plan["study"] != 2 or plan["kind"] not in ("pilot", "formal")
            or plan["matrix_id"] != fingerprint(list(schedule()))
            or plan["block_id"] != bundle["history"]["block_id"]
            or plan["software"] != bundle["history"]["software"]
            or plan["model_id"] != fingerprint(model) or plan["bundle_id"] != fingerprint(bundle)
            or (plan["node_id"], plan["blobs"], plan["codec"], plan["deadline_ms"])
                != (7594, 1, "synthetic-v1", 180)
            or not 1 <= plan["rounds_planned"] <= 100
            or formal and (plan["rounds_planned"] != 100 or plan["machines"] != 4
                    or not (re.fullmatch("[a-f0-9]{40}",plan["commit"]) or
                        plan["commit"] == "release-" + fingerprint(dict(
                            software=plan["software"],model=plan["model_id"]))))):
        raise ValueError("invalid frozen inputs")
    results, excluded, last, digests = {}, [], {}, {}
    for e in read_index(root):
        key = combo(e)
        if (key not in expected or key in results or e["retry_of"] != last.get(key)
                or e["plan_id"] != fingerprint(plan) or e["study"] != 2
                or any(e[k] != v for k,v in plan.items() if k in e)
                or e["file"] != "logs/"+e["run_id"]+".jsonl"
                or e["health_file"] != "health/"+e["run_id"]+".json"):
            raise ValueError("duplicate combination or bad index")
        last[key] = e["run_id"]
        digest = sha256(within(root, e["file"]).read_bytes()).hexdigest()
        if digest != e["sha256"]:
            raise ValueError("raw log digest mismatch")
        digests[e["run_id"]] = digest
        state, rows, note = replay(root, e, model, bundle)
        if (state != e["status"] or len(rows) != e["rounds_written"]
                or e["selected"] != (formal and state == "complete")):
            raise ValueError("index status or count mismatch")
        if state != "complete":
            excluded.append([e["file"], state, note])
        else:
            results[key] = rows
    unindexed = sorted(x.name for x in (root/"logs").glob("*.jsonl") if x.stem not in digests)
    return results, dict(study=2, kind=plan["kind"], expected=len(expected), included=len(results),
        missing=sorted(expected-results.keys()), excluded=excluded, unindexed=unindexed,
        parameters=plan, model_id=plan["model_id"], authority=bundle["source"],
        access_tx=bundle["policies"][-1]["tx"] if bundle["source"]=="fabric" else None,
        history_query_ms=bundle.get("query_ms"), log_digests=digests,
        http_probes=len(access["checks"]), access_valid_counts=[r["valid_count"] for r in access["traces"]])


def report(root):
    data, info = audit(root)
    if not data:
        raise ValueError("no complete study runs")
    out = root / ("report" if info["kind"]=="formal" else "pilot-report")
    out.mkdir(exist_ok=True)
    sources, cold, correlations, paired = [], [], [], []
    for (scene, policy, seed), rows in sorted(data.items()):
        meta = dict(scenario=scene, strategy=policy, seed=seed, run_id=rows[0]["run_id"])
        for n in (10, 20):
            if len(rows) >= n:
                cold.append(dict(**meta, first_rounds=n, success_rate=mean(x["success"] for x in rows[:n]),
                                 requests=mean(x["requests"] for x in rows[:n])))
        for p in PEERS:
            events, series = [], {}
            for r in rows:
                primary = [e for e in r["events"] if e["peer"]==p and not e["backup"]]
                if primary:
                    series[r["slot"]] = mean(e["end_ms"]-e["start_ms"] for e in primary)
                events.extend((r, e) for e in primary)
            pairs = [(v,series[t+1]) for t,v in series.items() if t+1 in series]
            try:
                rho = correlation([x for x,y in pairs], [y for x,y in pairs])
            except StatisticsError:
                rho = None
            correlations.append(dict(**meta, peer=p, adjacent_pairs=len(pairs), lag1=rho))
            observed = [(r["scores"].get(p), int(e["verified"] and e["end_ms"]-e["start_ms"] <= 180))
                        for r,e in events]
            loss = [(s-y)**2 for s,y in observed if s is not None]
            sources.append(dict(**meta, peer=p, primary=len(events),
                switched=sum(holders(e["column"])[0] != p for _,e in events),
                on_time=sum(y for _, y in observed), brier=mean(loss) if loss else None,
                failed=sum(not e["verified"] for _,e in events)))
        for candidate, base in (("rank70","70"),("ml","70"),("joint","ml"),("joint","random"),
                                ("joint","mean"),("joint","no_memory"),("shared","joint"),
                                ("ledger","shared"),("ledger","joint")):
            other = data.get((scene, base, seed))
            if candidate != policy or not other:
                continue
            for n in sorted({10,20,len(rows)}):
                if n <= len(rows):
                    diff = lambda k: mean(a[k]-b[k] for a,b in zip(rows[:n], other[:n]))
                    paired.append(dict(**meta, baseline=base, first_rounds=n,
                        success_pp=100*diff("success"), extra_requests=diff("requests"),
                        elapsed_delta_ms=diff("elapsed_ms")))
    table(out/"sources.csv", list(sources[0]), sources)
    table(out/"cold.csv", [*meta, "first_rounds","success_rate","requests"], cold)
    table(out/"correlation.csv", list(correlations[0]), correlations)
    table(out/"paired.csv", [*meta,"baseline","first_rounds","success_pp",
                             "extra_requests","elapsed_delta_ms"], paired)
    write_results(out, data, info)
