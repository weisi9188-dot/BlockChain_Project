"""Independent physical stop/restart exercise. Never append to the study index."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
from uuid import uuid4

from .access import check_access, validate_bundle, token, reader_id, preflight
from peerdas.governance import encoded, fingerprint, software
from peerdas.network import request
from peerdas.sampler import sample_round
from peerdas.topology import PEERS, holders, load_peers, targets
from peerdas.verify import block_id

STAGES = {"online": PEERS, "p1": ("P0","P2"), "both": ("P0",), "restored": PEERS}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=[*STAGES,"restore"])
    parser.add_argument("--config",default="config.local.json")
    parser.add_argument("--bundle",required=True,type=Path)
    parser.add_argument("--out",type=Path,default=Path("runs/faults"))
    args = parser.parse_args()
    peers = load_peers(args.config)
    bundle = json.loads(args.bundle.read_bytes())
    access = bundle.pop("access")
    check_access(access,bundle)
    validate_bundle(bundle)
    policy = bundle["policies"][-1]
    if bundle["source"]!="fabric" or bundle["history"]["software"]!=software():
        parser.error("use the same Fabric release and ready.json")
    if args.stage=="restore":
        preflight(peers)
        for peer in PEERS:
            request(peers[peer]+"/policy", encoded(policy))
        preflight(peers,policy)
        print("Restored final policy, repeat restored stage on M4")
        return
    if reader_id()!=policy["reader"]:
        parser.error("wrong reader")
    manifest = json.loads(request(peers["P0"]+"/manifest"))
    if manifest["block_id"]!=block_id(manifest) or manifest["block_id"]!=policy["block_id"]:
        parser.error("wrong block")
    health = {}
    for i,p in enumerate(PEERS):
        try:
            h = json.loads(request(peers[p]+"/health",timeout=1))
        except OSError:
            health[p] = {"online":False}
            continue
        if (h["peer"]!=p or h["block_id"]!=policy["block_id"] or h["count"]!=(85,86,85)[i]
            or json.loads(request(peers[p]+"/policy"))["policy"]!=fingerprint(policy)):
            parser.error(f"{p} needs a fresh publish and policy")
        health[p] = dict(online=True, count=h["count"])
    online = [p for p in PEERS if health[p]["online"]]
    if tuple(online)!=STAGES[args.stage]:
        parser.error(f"wrong stage, observed {online}")
    coverage = sum(any(p in online for p in holders(c)) for c in range(128))
    # Keep unreachable but authorized peers in the route to observe actual fallback.
    routes = {str(c):list(holders(c)) for c in targets()}
    args.out.mkdir(exist_ok=True,parents=True)
    rid = uuid4().hex
    path = args.out/f"{args.stage}-{rid}.jsonl"
    recovered = success = 0
    with path.open("x",encoding="utf-8") as out, ThreadPoolExecutor(16) as pool:
        for slot in range(20 if args.stage=="p1" else 1):
            row = sample_round(pool,peers,manifest,targets(),slot,101,"lan",50,1200,
                               routes=routes,reader=token())
            row.update(stage=args.stage,run_id=rid,block_id=manifest["block_id"],health=health,
                       coverage=coverage,policy=fingerprint(policy))
            print(json.dumps(row),file=out,flush=True)
            success += row["success"]
            recovered += any(e["peer"]=="P2" and e["column"]==82 and e["verified"]
                             and e["end_ms"]<=1200 for e in row["events"])
    print(dict(stage=args.stage,coverage=coverage,success=success,via_p2_82=recovered,
               rounds=slot+1,last_missing=row["missing"],log=str(path)))


if __name__=="__main__":
    main()
