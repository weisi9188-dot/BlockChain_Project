"""G 组计划延时表生成与核对。

计划延时只是注入值，不是实测耗时。生成模式：
  py -3 -m experiments.delays --g2 --out delays.csv
  py -3 -m experiments.delays --formal --out delays.csv
核对模式（读取 F 的采样 JSONL，文件或目录均可）：
  py -3 -m experiments.delays --audit runs/trial
"""
from argparse import ArgumentParser
from csv import writer
import json
from pathlib import Path
from sys import stdout

from peerdas.strategy import STRATEGIES, delay_ms
from peerdas.topology import targets

HEADER = ("scenario", "seed", "slot", "column", "backup", "delay_ms")
FORMAL_SCENARIOS = ("stable", "jitter", "mixed")
FORMAL_SEEDS = (101, 202, 303)
FORMAL_SLOTS = tuple(range(100))
FORMAL_COLUMNS = tuple(targets())

G2_SCENARIO = "mixed"
G2_SEED = 101
G2_SLOTS = (49, 50)
G2_COLUMNS = (82,)


def rows(scenarios, seeds, slots, columns, backups=(False, True)):
    for scenario in scenarios:
        for seed in seeds:
            for slot in slots:
                for column in columns:
                    for backup in backups:
                        yield (scenario, seed, slot, column,
                               "true" if backup else "false",
                               delay_ms(seed, scenario, slot, column, backup))


def formal_rows():
    return rows(FORMAL_SCENARIOS, FORMAL_SEEDS, FORMAL_SLOTS, FORMAL_COLUMNS)


def g2_rows():
    return rows((G2_SCENARIO,), (G2_SEED,), G2_SLOTS, G2_COLUMNS)


def _log_files(paths):
    files = []
    for raw in paths:
        path = Path(raw)
        if path.is_dir():
            files.extend(sorted(path.rglob("*.jsonl")))
        elif path.is_file():
            files.append(path)
        else:
            raise FileNotFoundError(f"log path not found: {raw}")
    if not files:
        raise ValueError("no .jsonl log found")
    return files


def audit(paths):
    """核对事件 delay_ms 并统计未发出的备用请求（只算计划值）。"""
    files = _log_files(paths)
    errors = []
    mismatches = []
    event_delays = {}
    key_strategies = {}
    planned_only = set()
    runs = {}
    rounds_count = 0
    events_count = 0

    for file in files:
        with file.open(encoding="utf-8") as handle:
            for line_no, raw in enumerate(handle, 1):
                if not raw.strip():
                    continue
                where = f"{file}:{line_no}"
                try:
                    row = json.loads(raw)
                    strategy = row["strategy"]
                    scenario = row["scenario"]
                    seed = int(row["seed"])
                    slot = int(row["slot"])
                    events = row["events"]
                    if strategy not in STRATEGIES:
                        raise ValueError(f"unknown strategy {strategy!r}")
                    run_id = row.get("run_id", "")
                    runs[(strategy, str(file), str(run_id))] = strategy
                except (KeyError, TypeError, ValueError, json.JSONDecodeError) as exc:
                    errors.append(f"{where}: {type(exc).__name__}: {exc}")
                    continue

                rounds_count += 1
                present = set()
                for event in events:
                    try:
                        column = int(event["column"])
                        backup = bool(event["backup"])
                        got = int(event["delay_ms"])
                    except (KeyError, TypeError, ValueError) as exc:
                        errors.append(f"{where}: bad event: {type(exc).__name__}: {exc}")
                        continue
                    key = (scenario, seed, slot, column, backup)
                    expected = delay_ms(seed, scenario, slot, column, backup)
                    present.add((column, backup))
                    events_count += 1
                    event_delays.setdefault(key, set()).add(got)
                    key_strategies.setdefault(key, set()).add(strategy)
                    if got != expected:
                        mismatches.append(
                            f"{where}: key={key} delay_ms={got}, expected={expected}")

                for column, backup in sorted(present):
                    if not backup and (column, True) not in present:
                        planned_only.add((strategy, scenario, seed, slot, column))

    cross_mismatches = [key for key, values in event_delays.items() if len(values) > 1]
    runs_by_strategy = {strategy: 0 for strategy in STRATEGIES}
    for strategy in runs.values():
        runs_by_strategy[strategy] += 1

    ok = not errors and not mismatches and not cross_mismatches
    report = [
        f"files={len(files)}",
        f"rounds={rounds_count}",
        f"events={events_count}",
        "runs_by_strategy=" + " ".join(
            f"{strategy}:{runs_by_strategy[strategy]}" for strategy in STRATEGIES),
        f"unique_input_keys={len(event_delays)}",
        f"keys_seen_in_multiple_strategies={sum(len(s) > 1 for s in key_strategies.values())}",
        f"keys_seen_in_all_four_strategies={sum(set(STRATEGIES) <= s for s in key_strategies.values())}",
        f"plan_delay_mismatches={len(mismatches)}",
        f"cross_strategy_delay_mismatches={len(cross_mismatches)}",
        f"unsent_backup_requests_planned_only={len(planned_only)}",
        f"errors={len(errors)}",
        f"result={'OK' if ok else 'FAIL'}",
    ]
    for line in mismatches[:10] + errors[:10]:
        report.append(line)
    return report, ok


def main():
    parser = ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--g2", action="store_true",
                      help="#37 固定子集：mixed, seed 101, column 82, slots 49/50")
    mode.add_argument("--formal", action="store_true",
                      help="#38 正式设置全表：stable/jitter/mixed, seeds 101/202/303, "
                           "slots 0..99, 8 个目标列, 主备各一行")
    mode.add_argument("--audit", nargs="+", metavar="PATH",
                      help="核对 F 的 JSONL 日志：文件或目录路径")
    parser.add_argument("--out", type=Path, help="写入文件；省略时输出到标准输出")
    args = parser.parse_args()

    if args.audit:
        lines, ok = audit(args.audit)
        text = "\n".join(lines) + "\n"
        if args.out:
            args.out.parent.mkdir(parents=True, exist_ok=True)
            args.out.write_text(text, encoding="utf-8")
        else:
            stdout.write(text)
        raise SystemExit(0 if ok else 1)

    data = g2_rows() if args.g2 else formal_rows()
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        stream = args.out.open("w", encoding="utf-8", newline="")
    else:
        stream = stdout
    try:
        output = writer(stream, lineterminator="\n")
        output.writerow(HEADER)
        output.writerows(data)
    finally:
        if args.out:
            stream.close()


if __name__ == "__main__":
    main()