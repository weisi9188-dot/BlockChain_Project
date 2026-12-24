"""Compare a local receipt with a report. No network, keys or Fabric runtime needed."""
import argparse
from hashlib import sha256
import json
from pathlib import Path

FILES = {"coverage.json", "summary.csv", "groups.csv", "timing.csv", "predictions.csv"}


def check(evidence, receipt=None):
    raw = evidence.read_bytes()
    data = json.loads(raw)
    names = FILES
    if json.loads((evidence.parent / "coverage.json").read_bytes()).get("study")==2:
        names = FILES | {"sources.csv", "cold.csv", "correlation.csv", "paired.csv"}
    if set(data["files"]) != names:
        raise ValueError("unexpected report files")
    for name in names:
        if sha256((evidence.parent / name).read_bytes()).hexdigest() != data["files"][name]:
            raise ValueError(f"report digest mismatch: {name}")
    if receipt:
        tx = json.loads(receipt.read_bytes())
        if (tx["evidence_sha256"] != sha256(raw).hexdigest() or tx["dataset"] != data["block_id"]
                or not tx["same_receipt"]):
            raise ValueError("receipt does not match the report")
    return data["block_id"], sha256(raw).hexdigest()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("evidence", type=Path)
    parser.add_argument("receipt", type=Path)
    args = parser.parse_args()
    print("Local report and receipt match", *check(args.evidence, args.receipt))
