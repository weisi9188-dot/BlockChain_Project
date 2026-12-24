"""Run from repository root with python -m peerdas --help."""
import argparse
import json
import re
from pathlib import Path
from urllib.error import HTTPError

from .analysis import summarize
from .network import Store, local_stores, request
from .publisher import publish
from .sampler import run
from .strategy import SCENARIOS, STRATEGIES
from .topology import load_peers, PEERS


def show(data):
    print(json.dumps(data, ensure_ascii=False, indent=2))


def check_ready(peers: dict[str, str]) -> dict:
    """Check all stores before a formal batch. Never copy addresses into snapshots."""
    snapshot = {}
    groups = {}
    for peer, expected in (("P0", 85), ("P1", 86), ("P2", 85)):
        address = peers.get(peer)
        if not address:
            raise ValueError(f"{peer} missing configuration")
        try:
            info = json.loads(request(address + "/health"))
        except HTTPError as exc:
            exc.close()
            raise ValueError(f"{peer} health HTTP {exc.code}") from None
        except OSError:
            raise ValueError(f"{peer} unavailable") from None
        except ValueError:
            raise ValueError(f"{peer} invalid health response") from None
        if not isinstance(info, dict) or info.get("peer") != peer:
            raise ValueError(f"{peer} invalid health response or peer mismatch")
        block = info.get("block_id")
        if not isinstance(block, str) or not block.strip():
            raise ValueError(f"{peer} missing block_id, publish first")
        if type(info.get("count")) is not int or info["count"] != expected:
            raise ValueError(f"{peer} wrong column count, expected {expected}")
        groups.setdefault(block, []).append(peer)
        snapshot[peer] = {"online": True, "count": expected, "block_id": block}
    if len(groups) != 1:
        names = " vs ".join("/".join(group) for group in groups.values())
        raise ValueError(f"block_id mismatch between {names}")
    return snapshot


def save_health(log_path: Path, snapshot: dict) -> Path:
    """Bind the preflight snapshot to the completed run, rejecting a changed block."""
    run_id = None
    with log_path.open(encoding="utf-8") as log:
        for line in log:
            row = json.loads(line)
            if row.get("block_id") != snapshot["P0"]["block_id"]:
                raise ValueError("block_id changed after health check, exclude this batch")
            if run_id is None:
                run_id = row.get("run_id")
                if not isinstance(run_id, str) or not re.fullmatch("[0-9a-f]{32}", run_id):
                    raise ValueError("invalid run_id")
            elif row.get("run_id") != run_id:
                raise ValueError("mixed run IDs")
    if run_id is None:
        raise ValueError("empty sample log")
    record = dict(schema_version=1, run_id=run_id, stage="all_up", peers=snapshot)
    path = log_path.parent.parent / "health" / (run_id + ".json")
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8") as out:
        json.dump(record, out, indent=2)
    return path


def main():
    parser = argparse.ArgumentParser(description="PeerDAS 四机教学实验")
    sub = parser.add_subparsers(required=True, dest="command")
    for cmd in ("demo", "serve", "publish", "health", "sample", "summary"):
        p = sub.add_parser(cmd)
        if cmd in ("publish", "health", "sample"):
            p.add_argument("--config", default="config.example.json")
        if cmd == "serve":
            p.add_argument("--guarded", action="store_true", help="require an imported study policy for reader GETs")
            p.add_argument("peer", choices=PEERS)
            p.add_argument("--host", default="127.0.0.1")
            p.add_argument("--port", type=int)
        if cmd == "summary":
            p.add_argument("path")
        if cmd == "sample":
            p.add_argument("--formal", action="store_true",
                           help="require three consistent stores; write logs/ and health/ under --out")
        if cmd in ("demo", "publish"):
            p.add_argument("--blobs", type=int, default=1)
            p.add_argument("--block-seed", type=int, default=7594)
        if cmd in ("demo", "sample"):
            p.add_argument("--strategy", choices=(*STRATEGIES, "ml"), default="adaptive")
            p.add_argument("--model", help="frozen JSON tree for --strategy ml")
            p.add_argument("--scenario", choices=SCENARIOS, default="lan")
            p.add_argument("--rounds", type=int, default=1)
            p.add_argument("--deadline", type=int, default=180)
            p.add_argument("--node-id", type=int, default=7594)
            p.add_argument("--seed", type=int, default=101)
            p.add_argument("--out", default="runs")
    args = parser.parse_args()

    def sample(peers):
        from .ml_strategy import RiskModel
        model = RiskModel(args.model) if args.model else None
        formal = args.command == "sample" and args.formal
        snapshot = check_ready(peers) if formal else None
        out = Path(args.out) / "logs" if formal else args.out
        path = run(peers, out, args.strategy, args.scenario, args.rounds,
                   args.deadline, args.node_id, args.seed, model=model,
                   expected_block=snapshot["P0"]["block_id"] if formal else None)
        result = summarize(path)
        if formal:
            result["health_file"] = str(save_health(path, snapshot))
        show(result)

    if args.command == "demo":
        with local_stores() as peers:
            publish(peers, args.blobs, args.block_seed)
            sample(peers)
    elif args.command == "serve":
        port = args.port or 8900 + PEERS.index(args.peer)
        with Store(args.peer, args.host, port, guarded=args.guarded) as server:
            print(f"{args.peer} listening on {args.host}:{port}", flush=True)
            server.serve_forever()
    elif args.command == "summary":
        show(summarize(args.path))
    else:
        peers = load_peers(args.config)
        if args.command == "publish":
            manifest = publish(peers, args.blobs, args.block_seed)
            show({k: v for k, v in manifest.items() if k != "digests"})
        elif args.command == "sample":
            sample(peers)
        else:
            for peer, addr in peers.items():
                try:
                    show(json.loads(request(addr + "/health")))
                except OSError as e:
                    print(f"{peer} unavailable: {e}")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        pass
    except (ValueError, OSError, HTTPError) as exc:
        raise SystemExit(str(exc))
