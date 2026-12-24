"""Smart provider selection and authorized cold-start experiments, version 2."""
import argparse
from contextlib import contextmanager
from hashlib import sha256
from ipaddress import ip_address
import json
import os
from pathlib import Path
import secrets
from urllib.parse import urlsplit

from peerdas.governance import encoded, fingerprint, software
from peerdas.network import local_stores
from peerdas.publisher import publish
from peerdas.topology import load_peers
from .access import activate, calibrate, mock, preflight, reader_id, validate_bundle, check_access
from .batch import lock_folder, record, version
from .records import FIELDS, combo, read_index
from .study_core import collect, replay, schedule, verify_model


def frozen_version(formal, release_id, model):
    """A field kit is pinned separately from a Git checkout. Never accept dirty Git."""
    if release_id is None:
        return version(formal)
    if Path(".git").exists():
        raise ValueError("use the Git freeze check inside a checkout")
    observed = fingerprint(dict(software=software(), model=fingerprint(model)))
    if release_id != observed:
        raise ValueError("release code or model does not match the independently supplied ID")
    return "release-" + observed


def save(path, value):
    with path.open("xb") as stream:
        stream.write(encoded(value))


@contextmanager
def environment(config):
    if config:
        yield load_peers(config)
        return
    os.environ.setdefault("PEERDAS_KEY", secrets.token_hex(24))
    os.environ.setdefault("PEERDAS_READER", "LoopbackOnlyPublicMockReader")
    with local_stores(guarded=True) as peers:
        publish(peers)
        yield peers


def index_attempt(root, path, entries, plan, model, bundle):
    with path.open("rb") as log:
        try:
            first = json.loads(log.readline())
        except ValueError:
            with (root / "failures.txt").open("a", encoding="utf-8") as stream:
                print(path.name, "unreadable first line", file=stream)
            return
    rid = first["run_id"]
    if path.stem != rid or first["plan_id"] != fingerprint(plan):
        raise ValueError("wrong attempt ID or plan")
    item = {k:first[k] for k in ("run_id", "study", "plan_id", "model_id", *FIELDS)}
    prior = next((e for e in reversed(entries) if combo(e) == combo(item)), None)
    item.update(file="logs/"+path.name, health_file=f"health/{rid}.json",
                retry_of=prior["run_id"] if prior else None,
                **{k:plan[k] for k in ("kind", "machines", "commit")})
    state, rows, reason = replay(root, item, model, bundle)
    item.update(status=state, note=reason, selected=state=="complete" and plan["kind"]=="formal",
                rounds_written=len(rows), sha256=sha256(path.read_bytes()).hexdigest())
    entries.append(item)
    record(root, entries)
    return state


def run(root, peers, plan, model, bundle, limit, priority=False):
    with lock_folder(root):
        logs = root / "logs"
        logs.mkdir(exist_ok=True)
        for name, value in (("plan", plan), ("model", model), ("bundle", bundle)):
            file = root / (name+".json")
            if file.exists():
                if file.read_bytes() != encoded(value):
                    raise ValueError(f"{name} changed: use a new directory")
            else:
                save(file, value)
        entries = read_index(root)
        known = {e["file"] for e in entries}
        for path in sorted(logs.glob("*.jsonl"), key=lambda x:x.stat().st_mtime_ns):
            if "logs/"+path.name not in known:
                index_attempt(root, path, entries, plan, model, bundle)
        complete = set()
        if entries:
            from .study_report import audit
            complete.update(audit(root)[0])
        for key in schedule():
            if limit == 0 or (priority and key[0] != "markov"):
                break
            if key in complete:
                continue
            print("Starting", *key, flush=True)
            before = set(logs.glob("*.jsonl"))
            try:
                path = collect(root, peers, plan, model, bundle, key)
            except (Exception, KeyboardInterrupt) as exc:
                with (root / "failures.txt").open("a", encoding="utf-8") as stream:
                    print(*key, type(exc).__name__, file=stream)
                for partial in set(logs.glob("*.jsonl")) - before:
                    index_attempt(root, partial, entries, plan, model, bundle)
                raise
            if index_attempt(root, path, entries, plan, model, bundle) != "complete":
                raise ValueError(f"incomplete batch {key}")
            complete.add(key)
            limit -= 1
        print(f"{len(complete)} / {len(list(schedule()))} complete")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("action", choices=["prepare", "activate", "run", "report"])
    p.add_argument("--config", help="omit only for single-host pilot")
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--bundle", type=Path)
    p.add_argument("--model", type=Path)
    p.add_argument("--formal", action="store_true")
    p.add_argument("--release-id", help="group leader's frozen archive ID, outside Git only")
    p.add_argument("--machines", type=int, choices=(1, 2, 3, 4))
    p.add_argument("--limit", type=int, help="max new batches")
    p.add_argument("--priority", action="store_true", help="markov only")
    p.add_argument("--rounds", type=int)
    args = p.parse_args()
    root = args.out
    if args.action == "report":
        from .study_report import report
        report(root)
        return
    if args.formal and (args.action != "run" or not args.config or args.machines != 4):
        p.error("formal requires run, LAN configuration and four machines")
    if args.action == "run" and (args.config and not args.machines or
                                 not args.config and args.machines not in (None, 1)):
        p.error("state --machines for external services, omit for automatic loopback")
    rounds = args.rounds if args.rounds is not None else (100 if args.formal else 5)
    if not 1 <= rounds <= 100 or (args.formal and rounds != 100) or (
            args.limit is not None and args.limit < 1):
        p.error("use 1..100 rounds (formal 100), positive limit")
    root.mkdir(parents=True, exist_ok=True)
    with environment(args.config) as peers:
        hosts = {ip_address(urlsplit(v).hostname) for v in peers.values()}
        external = len(hosts)==3 and not any(h.is_loopback or h.is_unspecified for h in hosts)
        if args.formal and not external:
            p.error("three distinct LAN hosts required")
        if any(h.is_loopback for h in hosts) and args.machines not in (None, 1):
            p.error("loopback is single-host only")
        if args.action == "prepare":
            doc = calibrate(peers, 3 if external else 1)
            save(root / "calibration.json", dict(history=doc, reader=reader_id(), digest=fingerprint(doc)))
            print("Owner calibration ready", fingerprint(doc))
            return
        if args.bundle:
            bundle = json.loads(args.bundle.read_bytes())
            if args.config and args.action == "run":
                if "access" not in bundle:
                    p.error("use ready.json from activate")
                access = bundle.pop("access")
        elif args.config or args.action == "activate":
            p.error("LAN requires --bundle from fabric/share.py")
        elif (root/"bundle.json").exists():
            bundle = json.loads((root/"bundle.json").read_bytes())
        else:
            bundle = mock(calibrate(peers, 1))
        validate_bundle(bundle, formal=args.formal)
        if args.config and bundle["source"] != "fabric":
            p.error("mock allowed only in loopback")
        if args.action == "activate" or not args.config:
            access = activate(peers, bundle)
            check_access(access, bundle)
            if args.action == "activate":
                save(root/"access.json", access)
                save(root/"ready.json", dict(bundle, access=access))
                print("HTTP access checks", len(access["checks"]), "passed. Deliver ready.json.")
                return
            if (root/"access.json").exists():
                access = json.loads((root/"access.json").read_bytes())
        check_access(access, bundle)
        if (root/"access.json").exists():
            if json.loads((root/"access.json").read_bytes()) != access:
                p.error("access evidence changed")
        else:
            save(root/"access.json", access)
        policy = bundle["policies"][-1]
        manifest, _ = preflight(peers, policy)
        if (reader_id() != policy["reader"] or manifest["block_id"] != policy["block_id"]
                or software() != bundle["history"]["software"]):
            p.error("reader, software or dataset mismatch")
        if args.model:
            model = json.loads(args.model.read_bytes())
        elif (root/"model.json").exists():
            model = json.loads((root/"model.json").read_bytes())
        elif args.formal:
            p.error("provide frozen --model")
        else:
            from .train_sources import build
            model = build()
        verify_model(model)
        plan = dict(study=2, kind="formal" if args.formal else "pilot", machines=args.machines or 1,
                    commit=frozen_version(args.formal, args.release_id, model),
                    software=software(), node_id=7594, blobs=1,
                    codec=manifest["codec"], deadline_ms=180, rounds_planned=rounds,
                    block_id=manifest["block_id"], model_id=fingerprint(model),
                    bundle_id=fingerprint(bundle), access_id=fingerprint(access),
                    matrix_id=fingerprint(list(schedule())))
        run(root, peers, plan, model, bundle, args.limit or 180, args.priority)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, KeyError, TypeError, IndexError) as exc:
        raise SystemExit(str(exc))
