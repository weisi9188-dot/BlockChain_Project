"""F 组接口。一个目标至多两个来源，迟到和重复请求计成本。"""
from concurrent.futures import ThreadPoolExecutor, wait
import json
from pathlib import Path
from time import perf_counter
from urllib.error import HTTPError
from uuid import uuid4

from .network import request
from .strategy import delay_ms, wait_ms
from .topology import holders, targets
from .verify import block_id, valid_column


def fetch(base, manifest, col, peer, backup, delay, start, timeout, *, reader="", fail=False, owner=False):
    payload = b""
    url = f"{base}/column/{manifest['block_id']}/{col}"
    sent = perf_counter()
    try:
        payload = request(url, timeout=timeout, delay=delay, reader=reader, fail=fail, owner=owner)
        error = "" if valid_column(manifest, col, payload) else "invalid"
    except HTTPError as exc:
        error = f"http_{exc.code}"
        exc.close()
    except OSError as exc:
        error = type(exc).__name__
    return dict(column=col, peer=peer, backup=backup, delay_ms=delay,
                start_ms=(sent-start)*1000, end_ms=(perf_counter()-start)*1000,
                bytes=len(payload), verified=not error, error=error)


def sample_round(pool, peers, manifest, columns, slot, seed, scenario, after, deadline,
                 *, routes=None, reader=""):
    start = perf_counter()
    timeout = min(3.0, max(0.6, deadline / 1000 + .35))

    def send(i, backup):
        if routes is not None:
            from .selection import workload
            peer = routes[str(i)][int(backup)]
            delay, fail = workload(scenario, seed, slot, peer, i)
            return pool.submit(fetch, peers[peer], manifest, i, peer, backup, delay, start,
                               timeout, reader=reader, fail=fail)
        peer = holders(i)[int(backup)]
        delay = delay_ms(seed, scenario, slot, i, backup)
        return pool.submit(fetch, peers[peer], manifest, i, peer, backup, delay, start, timeout)

    primary = {i: send(i, False) for i in columns if routes is None or routes[str(i)]}

    def remaining(ms):
        return max(0, start + ms/1000 - perf_counter())

    wait(primary.values(), timeout=remaining(after))
    retries = []
    for i, future in primary.items():
        if future.done() and future.result()["verified"]:
            continue
        if remaining(deadline) > 0 and (routes is None or len(routes[str(i)]) > 1):
            retries.append(send(i, True))
    # 在轮与轮之间排空请求。决策时长只看有效列首次返回的时间，不把排空计入。
    events = [f.result() for f in [*primary.values(), *retries]]
    arrival = {}
    for ev in sorted(events, key=lambda e: e["end_ms"]):
        if ev["verified"] and ev["end_ms"] <= deadline:
            arrival.setdefault(ev["column"], ev["end_ms"])
    missing = sorted(set(columns) - set(arrival))
    slow = sum(not ev["verified"] or ev["end_ms"] > 100
               for ev in events if not ev["backup"]) / len(columns)
    return dict(slot=slot, wait_ms=after, deadline_ms=deadline, targets=columns,
                valid_count=len(arrival), missing=missing, success=not missing,
                elapsed_ms=deadline if missing else max(arrival.values()),
                requests=len(events), response_bytes=sum(e["bytes"] for e in events),
                slow_fraction=slow, events=events)


def run(peers, out="runs", strategy="adaptive", scenario="lan", rounds=1,
        deadline=180, node_id=7594, seed=101, *, model=None,
        expected_block=None, window=20):
    if rounds < 1 or not 100 < deadline <= 2500:
        raise ValueError("rounds >= 1, deadline in 101..2500 ms")
    if (strategy == "ml") != (model is not None):
        raise ValueError("use --strategy ml and --model together")
    if model and seed in model.seeds:
        raise ValueError("training/validation seed cannot be used for evaluation")
    if window != 20 and (strategy != "adaptive" or window != 10):
        raise ValueError("only the adaptive ablation supports window=10")
    columns = targets(node_id)
    for address in peers.values():
        try:
            manifest = json.loads(request(address + "/manifest", timeout=1))
            break
        except OSError:
            continue
    else:
        raise OSError("No manifest available. Start stores and publish a block first.")
    if manifest["block_id"] != block_id(manifest):
        raise ValueError("bad manifest")
    if expected_block is not None and manifest["block_id"] != expected_block:
        raise ValueError("manifest changed after preflight")
    run_id = uuid4().hex
    path = Path(out) / f"{scenario}-{strategy}-{seed}-{run_id[:8]}.jsonl"
    path.parent.mkdir(parents=True, exist_ok=True)
    history = []
    with path.open("x", encoding="utf-8") as log, ThreadPoolExecutor(max_workers=16) as pool:
        for slot in range(rounds):
            t = perf_counter()
            if model:
                after, risk = model.decide(history)
            else:
                after = wait_ms(strategy, history[-window:])
            decision_ms = (perf_counter() - t) * 1000
            row = sample_round(pool, peers, manifest, columns, slot, seed, scenario,
                               after, deadline)
            row["decision_ms"] = decision_ms
            if model:
                row.update(model_id=model.model_id, risk=risk, inference_ms=decision_ms,
                           risk_threshold=model.threshold)
            if window != 20:
                row["window"] = window
            history.append(row["slow_fraction"])
            row.update(run_id=run_id, rounds_planned=rounds, strategy=strategy, scenario=scenario, seed=seed,
                       node_id=node_id, codec=manifest["codec"], blobs=manifest["blobs"],
                       block_id=manifest["block_id"])
            print(json.dumps(row, separators=(",", ":")), file=log, flush=True)
    return path
