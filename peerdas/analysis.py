"""H 组接口。每个 JSONL 对应一个独立批次。"""
from math import ceil
from statistics import mean
from pathlib import Path
import json


def summarize(path):
    with Path(path).open(encoding="utf-8") as log:
        rows = [json.loads(line) for line in log if line.strip()]
    if not rows or [r["slot"] for r in rows] != list(range(len(rows))):
        raise ValueError("empty log or missing/duplicate slots")
    if len({r["run_id"] for r in rows}) != 1:
        raise ValueError("mixed run IDs")
    if len(rows) != rows[0].get("rounds_planned", len(rows)):
        raise ValueError("incomplete run")
    times = sorted(r["elapsed_ms"] for r in rows)
    return dict(file=str(path), rounds=len(rows),
                success_rate=round(mean(r["success"] for r in rows), 5),
                requests_per_round=round(mean(r["requests"] for r in rows), 2),
                p95_capped_ms=round(times[ceil(.95*len(rows))-1], 2),
                bytes_per_round=round(mean(r["response_bytes"] for r in rows), 1),
                last_missing=rows[-1]["missing"])
