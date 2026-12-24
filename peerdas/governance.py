"""Admission for the teaching network. The trusted publisher imports Fabric snapshots."""
import json
from hashlib import sha256
from pathlib import Path
import re

from .topology import PEERS

STAGES = (list(PEERS), ["P0", "P2"], [], list(PEERS))
HEX = re.compile("[0-9a-f]{64}")


def encoded(value):
    return json.dumps(value, separators=(",", ":"), sort_keys=True, allow_nan=False).encode()


def fingerprint(value):
    return sha256(encoded(value)).hexdigest()


def software():
    root = Path(__file__).resolve().parents[1]
    files = [p for d in ("peerdas", "experiments", "fabric", "fabric/contract")
             for p in (root / d).iterdir() if p.suffix in (".py", ".html", ".go", ".mod", ".sum")]
    return fingerprint({p.relative_to(root).as_posix(): sha256(
        p.read_bytes().replace(b"\r\n", b"\n")).hexdigest() for p in files})


def validate(policy, block, previous=None):
    if not isinstance(policy, dict) or policy.get("block_id") != block:
        raise ValueError("wrong authorization dataset")
    rev = policy.get("revision")
    if (type(rev) is not int or rev not in range(1, 5)
            or policy.get("providers") != STAGES[rev-1]
            or policy.get("org") != "Org2MSP"
            or any(not HEX.fullmatch(policy.get(k, "")) for k in (
                "block_id", "reader", "history", "tx"))):
        raise ValueError("bad authorization")
    if previous and (rev <= previous["revision"] and policy != previous or
                     any(policy[k] != previous[k] for k in ("reader", "history", "block_id"))):
        raise ValueError("stale or conflicting authorization")
