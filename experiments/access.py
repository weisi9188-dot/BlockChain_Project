"""Owner calibration, Fabric policy import and guarded read probes."""
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
import math
import os
from time import perf_counter
from urllib.error import HTTPError

from peerdas.__main__ import check_ready
from peerdas.governance import STAGES, encoded, fingerprint, software, validate
from peerdas.network import request
from peerdas.sampler import fetch, sample_round
from peerdas.selection import SCENES, SEEDS, WARM, observe, workload, select
from peerdas.topology import PEERS, targets
from peerdas.verify import block_id, valid_column


def token():
    reader = os.environ.get("PEERDAS_READER", "")
    if len(reader) < 24 or not reader.isascii() or not reader.isalnum() or reader == os.getenv("PEERDAS_KEY"):
        raise ValueError("use a distinct random PEERDAS_READER (at least 24 ASCII alphanumeric characters)")
    return reader


def reader_id():
    return sha256(token().encode()).hexdigest()


def preflight(peers, policy=None):
    health = check_ready(peers)
    manifest = json.loads(request(peers["P0"] + "/manifest"))
    block = health["P0"]["block_id"]
    if (block_id(manifest) != block or manifest["block_id"] != block or
            manifest["blobs"] != 1 or manifest["codec"] != "synthetic-v1"):
        raise ValueError("publish a consistent synthetic-v1 block, 1 Blob")
    build = software()
    for p in PEERS:
        state = json.loads(request(peers[p] + "/policy"))
        if not state["guarded"] or state["software"] != build:
            raise ValueError(f"{p} not guarded or code differs")
        if policy and state["policy"] != fingerprint(policy):
            raise ValueError(f"{p} wrong policy. Ask publisher to apply the snapshot")
    return manifest, health


def calibrate(peers, machines):
    """One owner observation per provider per past round on its own column."""
    manifest, _ = preflight(peers)
    records = {}
    with ThreadPoolExecutor(max_workers=3) as pool:
        for scene in SCENES:
            for seed in SEEDS:
                samples = records[f"{scene}/{seed}"] = {p: [] for p in PEERS}
                for t in range(-WARM, 0):
                    tasks = []
                    for c, p in enumerate(PEERS):
                        delay, fail = workload(scene, seed, t, p, c)
                        tasks.append(pool.submit(fetch, peers[p], manifest, c, p, False, delay,
                                                 perf_counter(), 1, owner=True, fail=fail))
                    for task in tasks:
                        ev = task.result()
                        if ev["error"] not in ("", "http_503"):
                            raise ValueError("calibration failed: " + ev["error"])
                        samples[ev["peer"]].append(list(observe(t, ev)))
    return dict(block_id=manifest["block_id"], reporter="Org1MSP", records=records,
                source="loopback" if machines == 1 else "lan", software=software())


def check_history(doc):
    if (doc["reporter"] != "Org1MSP" or doc["source"] not in ("loopback", "lan")
            or set(doc["records"]) != {f"{s}/{n}" for s in SCENES for n in SEEDS}):
        raise ValueError("incomplete history")
    for key, group in doc["records"].items():
        scene, seed = key.split("/")
        if set(group) != set(PEERS):
            raise ValueError("missing provider")
        for c, p in enumerate(PEERS):
            if len(group[p]) != WARM:
                raise ValueError("wrong history length")
            for idx, (slot, ms, ok) in enumerate(group[p]):
                if (slot != idx-WARM or not math.isfinite(ms) or ms < 0
                        or ok is not (not workload(scene, int(seed), slot, p, c)[1])):
                    raise ValueError("invalid calibration observation")


def validate_bundle(bundle, *, formal=False):
    doc = bundle["history"]
    check_history(doc)
    if formal and (bundle["source"] != "fabric" or doc["source"] != "lan"):
        raise ValueError("formal run requires Fabric and LAN calibration")
    if (bundle["source"] not in ("fabric", "mock") or bundle["ordinary"] != doc
            or len(bundle["policies"]) != 4 or bundle["checks"] != (
            dict(before="denied", unauthorized="denied", revoked="denied", identical=True)
            if bundle["source"] == "fabric" else {})):
        raise ValueError("history or permission evidence mismatch")
    seen = set()
    for rev, policy in enumerate(bundle["policies"], 1):
        validate(policy, doc["block_id"])
        if (policy["revision"] != rev or policy["reader"] != bundle["policies"][0]["reader"]
                or policy["history"] != fingerprint(doc) or policy["tx"] in seen):
            raise ValueError("snapshot mismatch")
        seen.add(policy["tx"])


def mock(doc):
    return dict(history=doc, ordinary=doc, source="mock", checks={},
        policies=[dict(block_id=doc["block_id"], revision=i, providers=scope, org="Org2MSP",
                       reader=reader_id(), history=fingerprint(doc), tx=fingerprint(["mock", i]))
                  for i, scope in enumerate(STAGES, 1)])


def activate(peers, bundle):
    """Publisher imports both peers' agreed snapshots. Only run outside timed batches."""
    validate_bundle(bundle)
    manifest, _ = preflight(peers)
    if (bundle["history"]["software"] != software() or
            manifest["block_id"] != bundle["history"]["block_id"] or
            reader_id() != bundle["policies"][0]["reader"]):
        raise ValueError("wrong build, dataset or reader")
    results, traces = [], []
    for policy in bundle["policies"]:
        for peer in PEERS:
            ack = json.loads(request(peers[peer]+"/policy", encoded(policy)))
            if ack["policy"] != fingerprint(policy):
                raise ValueError("wrong policy acknowledgement")
        for p, c in zip(PEERS, (0, 82, 82)):
            for credential in ("", token()):
                expected = 200 if credential and p in policy["providers"] else 403
                url = f"{peers[p]}/column/{manifest['block_id']}/{c}"
                try:
                    payload = request(url, reader=credential)
                    status = 200 if valid_column(manifest, c, payload) else 422
                except HTTPError as e:
                    status = e.code
                    e.close()
                results.append(dict(revision=policy["revision"], peer=p, column=c,
                                    authenticated=bool(credential), expected=expected, status=status))
                if status != expected:
                    raise ValueError(f"provider {p} expected {expected}, got {status}")
        # Same sampler and candidate filter, no injected delays. Check both sides of the gate.
        routes, _ = select("70", None, {}, 0, 101, targets(), policy["providers"])
        with ThreadPoolExecutor(max_workers=16) as pool:
            row = sample_round(pool, peers, manifest, targets(), 0, 101, "lan", 70, 1200,
                               routes=routes, reader=token())
        row.update(routes=routes, revision=policy["revision"])
        traces.append(row)
        if any(e["peer"] not in policy["providers"] for e in row["events"]):
            raise ValueError("requested unapproved provider")
    return dict(bundle_id=fingerprint(bundle), checks=results, traces=traces)


def check_access(access, bundle):
    if (access["bundle_id"] != fingerprint(bundle) or len(access["checks"]) != 24
            or len(access["traces"]) != 4):
        raise ValueError("incomplete access probes")
    for i, scope in enumerate(STAGES):
        row = access["traces"][i]
        routes, _ = select("70", None, {}, 0, 101, targets(), scope)
        if (row["revision"] != i+1 or row["routes"] != routes
                or any(e["peer"] not in scope for e in row["events"])
                or row["requests"] != len(row["events"])
                or not scope and (row["requests"] or row["valid_count"])):
            raise ValueError("permission trace mismatch")
        for j, peer in enumerate(PEERS):
            for auth in (0, 1):
                item = access["checks"][i*6+j*2+auth]
                status = 200 if auth and peer in scope else 403
                if item != dict(revision=i+1, peer=peer, column=(0,82,82)[j],
                                authenticated=bool(auth), expected=status, status=status):
                    raise ValueError("access probe mismatch")
