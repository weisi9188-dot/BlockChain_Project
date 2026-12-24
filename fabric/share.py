"""Register the owner's prehistory and export Org2's authorized Fabric read."""
import argparse
from contextlib import ExitStack
import json
import os
from pathlib import Path
import sys
import tempfile
from time import perf_counter

from lab import experiment

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from experiments.access import check_history, validate_bundle
from peerdas.governance import encoded, fingerprint, software


def authorize(doc, reader):
    def exchange(invoke, query):
        payload = encoded(doc).decode()
        invoke(2, "Share", payload, denied="share denied")
        invoke(1, "Share", payload)
        invoke(2, "History", denied="read denied")
        invoke(2, "Permit", reader, "all", denied="permit denied")
        states = []
        for scope in ("all", "exceptP1", "off", "all"):
            invoke(1, "Permit", reader, scope)
            a = query(1, "Policy")
            if a != query(2, "Policy"):
                raise ValueError("policy mismatch")
            states.append(json.loads(a))
            if scope == "off":
                invoke(2, "History", denied="read denied")
        start = perf_counter()
        read = query(2, "History")
        query_ms = (perf_counter()-start)*1000
        if read != payload or query(1, "History") != read:
            raise ValueError("history mismatch")
        return dict(history=json.loads(read), ordinary=doc, source="fabric", policies=states,
                    query_ms=query_ms, checks=dict(before="denied", unauthorized="denied",
                    revoked="denied", identical=True))
    return exchange


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("home", type=Path)
    p.add_argument("calibration", type=Path)
    p.add_argument("output", type=Path)
    args = p.parse_args()
    home, output = args.home.resolve(), args.output.resolve()
    data = json.loads(args.calibration.read_bytes())
    doc = data["history"]
    check_history(doc)
    if doc["software"] != software() or data["digest"] != fingerprint(doc) or output.exists():
        p.error("changed software, changed observations or output exists")
    os.environ["PATH"] = str(home / "bin") + ":" + os.environ["PATH"]
    with tempfile.TemporaryDirectory() as tmp, ExitStack() as stack:
        stack.callback(os.chdir, Path.cwd())
        os.chdir(tmp)
        os.environ.update(FABRIC_CFG_PATH=tmp, FABRIC_LOGGING_SPEC="warning")
        result = experiment(stack, home, doc["block_id"], None, authorize(doc, data["reader"]))
        validate_bundle(result)
        with output.open("xb") as out:
            out.write(encoded(result))
        print("Authorized history verified by both peers", result["policies"][-1]["history"])


if __name__ == "__main__":
    main()
