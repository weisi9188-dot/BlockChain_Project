"""Run repeatable pilot or four-machine trials. Keep a directory per frozen plan."""
import argparse
from contextlib import contextmanager, nullcontext
from datetime import datetime, timezone
import ipaddress
import json
import os
from pathlib import Path
import subprocess
from urllib.parse import urlsplit

from peerdas.__main__ import check_ready, save_health
from peerdas.ml_strategy import RiskModel
from peerdas.network import local_stores, request
from peerdas.publisher import publish
from peerdas.sampler import run
from peerdas.strategy import STRATEGIES
from peerdas.topology import load_peers
from .records import FIELDS, atomic, combo, inspect_log, read_index

SCENES = ("mixed", "stable", "jitter")
SEEDS = (101, 202, 303)


def schedule(policies):
    offset = 0
    for scene in SCENES:
        for seed in SEEDS:
            for policy in policies[offset:] + policies[:offset]:
                yield scene, policy, seed
            offset = (offset + 1) % len(policies)


@contextmanager
def lock_folder(root):
    with (root / ".batch.lock").open("a+b") as f:
        f.seek(0)
        if os.name == "nt":
            import msvcrt
            msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield


def record(root, entries):
    atomic(root / "index.jsonl", "".join(json.dumps(e) + "\n" for e in entries))


def reconcile(root, entries, plan):
    indexed = {e["file"] for e in entries}
    for log in sorted((root / "logs").glob("*.jsonl")):
        file = log.relative_to(root).as_posix()
        if file in indexed:
            continue
        try:
            with log.open("rb") as f:
                first = json.loads(f.readline())
            item = {k: first[k] for k in ("run_id", *FIELDS)}
        except (ValueError, KeyError, TypeError):
            with (root / "failures.txt").open("a", encoding="utf-8") as out:
                print(file, "no readable first row", file=out)
            continue
        rid = item["run_id"]
        if any(r["run_id"] == rid for r in entries):
            raise ValueError(f"duplicate run_id in {file}")
        previous = next((r for r in reversed(entries) if combo(r) == combo(item)), None)
        health = f"health/{rid}.json"
        item.update(schema_version=1, file=file, health_file=health if (root / health).is_file() else None,
                    retry_of=previous["run_id"] if previous else None, selected=False,
                    model_id=first.get("model_id"), note="",
                    **{k: plan[k] for k in ("commit", "kind", "machines")})
        entries.append(item)
    complete = set()
    planned = set(schedule(plan["policies"]))
    for e in entries:
        key = combo(e)
        if (key not in planned or any(e[k] != plan[k] for k in (
                "commit", "kind", "machines", "block_id", "codec", "rounds_planned",
                "blobs", "node_id", "deadline_ms"))
                or e.get("model_id") != (plan["model_id"] if e["strategy"] == "ml" else None)):
            raise ValueError(f"foreign run {e['run_id']} in batch folder")
        state, rows, reason = inspect_log(root, e)
        if state == "complete":
            if key in complete:
                raise ValueError(f"duplicate completed combination {key}")
            complete.add(key)
        e.update(status=state, rounds_written=len(rows), note=reason or e.get("note", ""),
                 selected=state == "complete" and e["kind"] == "formal")
    record(root, entries)
    return complete


def execute(root, peers, plan, model=None, limit=None, mixed_only=False):
    root.mkdir(parents=True, exist_ok=True)
    with lock_folder(root):
        if model:
            copy = root / "model.json"
            if copy.exists():
                if copy.read_bytes() != model.raw:
                    raise ValueError("model changed, use a new directory")
            else:
                with copy.open("xb") as out:
                    out.write(model.raw)
        frozen = root / "plan.json"
        if frozen.exists():
            if json.loads(frozen.read_text(encoding="utf-8")) != plan:
                raise ValueError("frozen plan changed, use a new directory")
        elif any((root / "logs").glob("*.jsonl")) or (root / "index.jsonl").exists():
            raise ValueError("existing data without plan, use a new directory")
        else:
            atomic(frozen, json.dumps(plan, indent=2))
        entries = read_index(root)
        complete = reconcile(root, entries, plan)
        count = 0
        for key in schedule(plan["policies"]):
            scene, policy, seed = key
            if key in complete or (mixed_only and scene != "mixed"):
                continue
            if count == limit:
                break
            print(f"Starting {scene} / {policy} / {seed}", flush=True)
            try:
                health = check_ready(peers)
                if health["P0"]["block_id"] != plan["block_id"]:
                    raise ValueError("preflight block changed")
                log = run(peers, root / "logs", policy, scene, plan["rounds_planned"],
                          plan["deadline_ms"], plan["node_id"], seed,
                          expected_block=plan["block_id"], model=model if policy == "ml" else None)
                save_health(log, health)
            except (KeyboardInterrupt, Exception) as exc:
                with (root / "failures.txt").open("a", encoding="utf-8") as out:
                    print(datetime.now(timezone.utc).isoformat(), key, type(exc).__name__, file=out)
                reconcile(root, entries, plan)
                raise
            complete = reconcile(root, entries, plan)
            if key not in complete:
                raise ValueError(f"invalid log for {key}, see index")
            count += 1
        print(f"{plan['kind']}: {len(complete)} / {len(plan['policies']) * 9} complete")


def make_plan(peers, kind, machines, rounds, model, commit):
    health = check_ready(peers)
    manifest = json.loads(request(peers["P0"] + "/manifest"))
    if manifest["blobs"] != 1 or manifest["block_id"] != health["P0"]["block_id"]:
        raise ValueError("publish a consistent 1-Blob block first")
    return dict(kind=kind, machines=machines, commit=commit, node_id=7594, deadline_ms=180,
                rounds_planned=rounds, blobs=1, block_id=manifest["block_id"], codec=manifest["codec"],
                policies=list(STRATEGIES) + (["ml"] if model else []),
                model_id=model.model_id if model else None)


def version(formal):
    if not (Path.cwd() / ".git").exists():
        if formal:
            raise ValueError("formal collection requires a frozen git checkout")
        return "local-pilot"
    try:
        commit = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
        dirty = subprocess.check_output(
            ["git", "status", "--porcelain", "--", "peerdas", "experiments"], text=True)
    except (OSError, subprocess.CalledProcessError):
        if not formal:
            return "local-pilot"
        raise ValueError("formal collection requires a frozen git checkout") from None
    if formal and dirty:
        raise ValueError("freeze experimental code before formal collection")
    return commit + ("-dirty" if dirty else "")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out", required=True, type=Path)
    p.add_argument("--config", help="omit to start temporary loopback services")
    p.add_argument("--formal", action="store_true", help="operator confirms four independent machines")
    p.add_argument("--model", help="add ml to the four baseline strategies")
    p.add_argument("--rounds", type=int)
    p.add_argument("--limit", type=int, help="maximum NEW combinations")
    p.add_argument("--mixed-only", action="store_true")
    p.add_argument("--machines", type=int, choices=range(1, 5))
    args = p.parse_args()
    rounds = args.rounds if args.rounds is not None else (100 if args.formal else 5)
    if rounds < 1 or (args.limit is not None and args.limit < 1):
        p.error("rounds and limit must be positive")
    peers = load_peers(args.config) if args.config else None
    if peers and not args.machines:
        p.error("specify actual --machines for external services")
    if not peers and args.machines not in (None, 1):
        p.error("loopback uses one machine")
    if args.formal:
        if not peers or args.machines != 4 or rounds != 100:
            p.error("formal requires --config FILE --machines 4 and 100 rounds")
        hosts = {ipaddress.ip_address(urlsplit(addr).hostname) for addr in peers.values()}
        if len(hosts) != 3 or any(ip.is_loopback or ip.is_unspecified for ip in hosts):
            p.error("formal requires three distinct LAN IP addresses")
    model = RiskModel(args.model) if args.model else None
    if model and model.seeds.intersection(SEEDS):
        p.error("training or validation overlaps evaluation seeds")
    commit = version(args.formal)
    with (nullcontext(peers) if peers else local_stores()) as active:
        if not peers:
            publish(active)
        plan = make_plan(active, "formal" if args.formal else "pilot",
                         args.machines or 1, rounds, model, commit)
        execute(args.out, active, plan, model, args.limit, args.mixed_only)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, KeyError) as exc:
        raise SystemExit(str(exc))
