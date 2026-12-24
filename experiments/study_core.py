"""Shared deterministic plan, history-only decisions and replay checks for study v2."""
import json
from concurrent.futures import ThreadPoolExecutor
from time import perf_counter
from uuid import uuid4

from peerdas.__main__ import save_health
from peerdas.governance import fingerprint
from peerdas.ml_strategy import _check, predict, features, FEATURES as TIMING_FEATURES
from peerdas.sampler import sample_round
from peerdas.selection import FEATURES, POLICIES, SCENES, SEEDS, select, workload, observe
from peerdas.strategy import wait_ms, STRATEGIES
from peerdas.topology import PEERS, targets
from .access import preflight, token
from .records import inspect_log, FIELDS, combo

# First block covers all 12 comparisons on markov. Rotate order within seeds.
def schedule():
    for i, scene in enumerate(SCENES):
        for j, seed in enumerate(SEEDS):
            cut = (i + j*4) % len(POLICIES)
            for policy in POLICIES[cut:] + POLICIES[:cut]:
                yield scene, policy, seed


def verify_model(model):
    if (model["version"] != 2 or model["features"] != list(FEATURES)
            or list(model["timing"]["features"]) != list(TIMING_FEATURES)
            or not 0 < model["timing"]["threshold"] < 1):
        raise ValueError("expected source model v2")
    for part in (model, model["timing"]):
        _check(part["tree"], feature_count=len(part["features"]))
        used = set(part["train_seeds"]) | set(part["validation_seeds"])
        if used.intersection(SEEDS) or set(part["train_seeds"]).intersection(part["validation_seeds"]):
            raise ValueError("training or validation leakage")


class Decision:
    def __init__(self, model, bundle, key):
        self.scene, self.policy, self.seed = key
        self.model = model
        self.allowed = bundle["policies"][-1]["providers"]
        self.history = []
        self.nodes = {p: [] for p in PEERS}
        if self.policy in ("shared", "ledger"):
            source = "ordinary" if self.policy == "shared" else "history"
            initial = bundle[source]["records"][f"{self.scene}/{self.seed}"]
            self.nodes = {p: list(initial[p]) for p in PEERS}

    def choose(self, slot, cols):
        routes, scores = select(self.policy, self.model["tree"], self.nodes, slot,
                                self.seed, cols, self.allowed)
        risk = None
        threshold = self.model["timing"]["threshold"]
        if self.policy in STRATEGIES:
            after = wait_ms(self.policy, self.history)
        elif self.policy == "rank70":
            after = 70
        else:
            if self.history:
                risk = predict(self.model["timing"]["tree"], features(self.history))
            after = 50 if risk is not None and risk >= threshold else 100
        return dict(routes=routes, scores=scores, wait_ms=after, risk=risk, risk_threshold=threshold)

    def learn(self, row):
        if self.policy != "no_memory":
            self.history.append(row["slow_fraction"])
            for event in sorted(row["events"], key=lambda e: e["end_ms"]):
                self.nodes[event["peer"]].append(observe(row["slot"], event))


def collect(root, peers, plan, model, bundle, key):
    permit = bundle["policies"][-1]
    manifest, health = preflight(peers, permit)
    if manifest["block_id"] != plan["block_id"]:
        raise ValueError("changed block")
    engine = Decision(model, bundle, key)
    rid = uuid4().hex
    path = root / "logs" / (rid + ".jsonl")
    scene, policy, seed = key
    cols, reader = targets(), token()
    meta = {k: plan[k] for k in ("study", "model_id", *FIELDS[3:])}
    meta.update(run_id=rid, scenario=scene, strategy=policy, seed=seed, plan_id=fingerprint(plan))
    with ThreadPoolExecutor(max_workers=16) as pool, path.open("x", encoding="utf-8") as log:
        for slot in range(plan["rounds_planned"]):
            start = perf_counter()
            decision = engine.choose(slot, cols)
            cost = (perf_counter()-start)*1000
            row = sample_round(pool, peers, manifest, cols, slot, seed, scene,
                               decision["wait_ms"], 180, routes=decision["routes"], reader=reader)
            row.update(meta, **decision, decision_ms=cost, inference_ms=cost)
            print(json.dumps(row, separators=(",", ":"), allow_nan=False), file=log, flush=True)
            engine.learn(row)
            if any(e["error"] == "http_403" for e in row["events"]):
                raise ValueError("permission changed during collection")
    preflight(peers, permit)
    save_health(path, health)
    return path


def replay(root, entry, model, bundle):
    state, rows, note = inspect_log(root, entry)
    if state != "complete":
        return state, rows, note
    engine = Decision(model, bundle, combo(entry))
    for row in rows:
        decision = engine.choose(row["slot"], row["targets"])
        if (any(row[k] != v for k, v in decision.items())
                or row["inference_ms"] != row["decision_ms"]):
            raise ValueError("decision replay mismatch")
        for ev in row["events"]:
            ms, fail = workload(engine.scene, engine.seed, row["slot"], ev["peer"], ev["column"])
            if (ms != ev["delay_ms"] or ev["error"] == "http_403"
                    or (fail and ev["verified"]) or ev["verified"] and ev["bytes"] != 2048):
                raise ValueError("event inconsistent with plan")
        engine.learn(row)
    return state, rows, note
