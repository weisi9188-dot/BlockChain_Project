"""Run from repository root with python -m peerdas --help."""
import argparse
import json
from urllib.error import HTTPError

from .analysis import summarize
from .network import Store, local_stores, request
from .publisher import publish
from .sampler import run
from .strategy import SCENARIOS, STRATEGIES
from .topology import load_peers, PEERS


def show(data):
    print(json.dumps(data, ensure_ascii=False, indent=2))


def main():
    parser = argparse.ArgumentParser(description="PeerDAS 四机教学实验")
    sub = parser.add_subparsers(required=True, dest="command")
    for cmd in ("demo", "serve", "publish", "health", "sample", "summary"):
        p = sub.add_parser(cmd)
        if cmd in ("publish", "health", "sample"):
            p.add_argument("--config", default="config.example.json")
        if cmd == "serve":
            p.add_argument("peer", choices=PEERS)
            p.add_argument("--host", default="127.0.0.1")
            p.add_argument("--port", type=int)
        if cmd == "summary":
            p.add_argument("path")
        if cmd in ("demo", "publish"):
            p.add_argument("--blobs", type=int, default=1)
            p.add_argument("--block-seed", type=int, default=7594)
        if cmd in ("demo", "sample"):
            p.add_argument("--strategy", choices=STRATEGIES, default="adaptive")
            p.add_argument("--scenario", choices=SCENARIOS, default="lan")
            p.add_argument("--rounds", type=int, default=1)
            p.add_argument("--deadline", type=int, default=180)
            p.add_argument("--node-id", type=int, default=7594)
            p.add_argument("--seed", type=int, default=101)
            p.add_argument("--out", default="runs")
    args = parser.parse_args()

    def sample(peers):
        path = run(peers, args.out, args.strategy, args.scenario, args.rounds,
                   args.deadline, args.node_id, args.seed)
        show(summarize(path))

    if args.command == "demo":
        with local_stores() as peers:
            publish(peers, args.blobs, args.block_seed)
            sample(peers)
    elif args.command == "serve":
        port = args.port or 8900 + PEERS.index(args.peer)
        with Store(args.peer, args.host, port) as server:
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
