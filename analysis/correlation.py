"""C · V2 相邻轮相关性与模拟参数核对（交 G、H）。

输入是 experiments.study_report 生成的 correlation.csv，口径见 docs/study-analysis.md：
同一节点相邻两轮“首选请求实际耗时均值”的 Pearson 相关，只用相邻两轮都有观测的样本。

在仓库根目录运行 python -m analysis.correlation --report runs/field-v2/report。
1. 核对正式计划的全部组合及报表上级目录中的 plan.json 和 model.json；
2. 按场景、策略和节点汇总 lag1，标出相邻对数不足或为 NA 的行；
3. 用仓库内的冻结轨迹（peerdas.selection）计算“注入档位”自身的相邻轮相关，
   作为实测值的参照。注入参照不含网络与调度噪声，不能替代实测。

仅依赖标准库。输出目录中的文件以独占方式创建，已存在则报错，不覆盖旧记录。
"""
from argparse import ArgumentParser, RawDescriptionHelpFormatter
from collections import Counter
import csv
import json
from pathlib import Path
from statistics import StatisticsError, correlation, mean

from experiments.study_core import schedule
from peerdas.governance import fingerprint
from peerdas.selection import PROFILE, SCENES, SEEDS, TRANSITION, WARM, trajectory
from peerdas.topology import PEERS

FIELDS = ("scenario", "strategy", "seed", "run_id", "peer", "adjacent_pairs", "lag1")
FIXED_STRATEGIES = ("50", "70", "100")
# C 的报告口径：相邻对数少于该值时在汇总表中标注“样本不足”，原表数值保持不变。
MIN_PAIRS = 20
PLAN_EXPECTED = {
    "study": 2, "blobs": 1, "node_id": 7594, "codec": "synthetic-v1",
    "deadline_ms": 180, "rounds_planned": 100, "machines": 4, "kind": "formal",
}
ROUNDS = 100


def pearson(xs, ys):
    """样本不足两对或任一序列方差为零时返回 None，与原表的 NA 口径一致。"""
    if len(xs) != len(ys) or len(xs) < 2:
        return None
    try:
        return correlation(xs, ys)
    except StatisticsError:
        return None


def tier_midpoints():
    """四档注入延时区间 (下限, 上限) 的中点，lan 用 0 表示不注入。"""
    return tuple(mean(profile[:2]) for profile in PROFILE)


def injected_states(scene, seed, peer):
    """第 0–99 轮的注入档位，-1 表示 lan 不注入。直接取自实验驱动所用的冻结轨迹。"""
    return trajectory(scene, seed, peer)[WARM:WARM + ROUNDS]


def injected_lag1(scene, seed, peer, scale=tier_midpoints):
    states = injected_states(scene, seed, peer)
    values = [0.0 if state < 0 else scale()[state] for state in states]
    return pearson(values[:-1], values[1:])


def transition_probs():
    """把以百分比给出的转移行归一化为概率行。"""
    return [[value / sum(row) for value in row] for row in TRANSITION]


def markov_stationary(steps=2000):
    """转移矩阵的平稳分布，用幂法逼近。"""
    probs = transition_probs()
    current = [0.25] * 4
    for _ in range(steps):
        current = [sum(current[i] * probs[i][j] for i in range(4)) for j in range(4)]
    return current


def markov_midpoint_lag1():
    """档位中点延时在平稳 Markov 链下的相邻轮相关；只在 markov 场景有意义。"""
    probs = transition_probs()
    weights = markov_stationary()
    mid = tier_midpoints()
    mu = sum(w * m for w, m in zip(weights, mid))
    variance = sum(w * (m - mu) ** 2 for w, m in zip(weights, mid))
    covariance = sum(
        weights[i] * probs[i][j] * (mid[i] - mu) * (mid[j] - mu)
        for i in range(4) for j in range(4)
    )
    return covariance / variance


def load_correlation(path):
    """读取 correlation.csv 并检查结构；返回 (rows, problems)。NA 记为 None。"""
    with Path(path).open(encoding="utf-8-sig", newline="") as handle:
        return parse_correlation(csv.DictReader(handle))


def parse_correlation(reader):
    missing = [name for name in FIELDS if name not in (reader.fieldnames or [])]
    if missing:
        raise ValueError(f"correlation.csv lacks columns: {missing}")
    problems, rows = [], []
    for item in reader:
        where = f"correlation.csv:{reader.line_num}"
        row = dict(item)
        if not (row["run_id"] or "").strip():
            problems.append(f"{where}: missing run_id")
        try:
            row["seed"] = int(row["seed"])
            row["adjacent_pairs"] = int(row["adjacent_pairs"])
        except (TypeError, ValueError):
            problems.append(f"{where}: non-integer seed or adjacent_pairs")
            continue
        lag = row["lag1"]
        if lag == "NA":
            row["lag1"] = None
        else:
            try:
                row["lag1"] = float(lag)
            except (TypeError, ValueError):
                problems.append(f"{where}: non-numeric lag1")
                continue
            if not -1 <= row["lag1"] <= 1 or row["adjacent_pairs"] < 2:
                problems.append(f"{where}: invalid lag1 for adjacent_pairs")
        if not 0 <= row["adjacent_pairs"] <= ROUNDS - 1:
            problems.append(f"{where}: adjacent_pairs outside 0..{ROUNDS - 1}")
        rows.append(row)
    counts = Counter((r["scenario"], r["strategy"], r["seed"], r["peer"]) for r in rows)
    problems.extend(f"duplicate group {key} ({n} rows)" for key, n in counts.items() if n > 1)
    expected = {(*batch, peer) for batch in schedule() for peer in PEERS}
    for label, keys in (("missing", expected - counts.keys()), ("unknown", counts.keys() - expected)):
        if keys:
            problems.append(f"{label} groups ({len(keys)}): {sorted(keys)}")
    return rows, problems


def check_parameters(root):
    """核对 plan.json 与 model.json；文件缺失时只记录，不当作通过。"""
    notes = []
    plan = {}
    plan_path = Path(root) / "plan.json"
    if not plan_path.exists():
        notes.append(("missing", "plan.json not found"))
    else:
        plan = json.loads(plan_path.read_text(encoding="utf-8"))
        if not isinstance(plan, dict):
            raise ValueError("plan.json: expected an object")
        for key, expected in {**PLAN_EXPECTED, "matrix_id": fingerprint(list(schedule()))}.items():
            actual = plan.get(key)
            matches = type(actual) is type(expected) and actual == expected
            notes.append(("ok" if matches else "mismatch",
                          f"plan.{key}={actual!r} (expected {expected!r})"))
    model_path = Path(root) / "model.json"
    if not model_path.exists():
        notes.append(("missing", "model.json not found"))
    else:
        model = json.loads(model_path.read_text(encoding="utf-8"))
        if not isinstance(model, dict) or not isinstance(model.get("timing"), dict):
            raise ValueError("model.json: expected model and timing objects")
        notes.append(("ok" if model.get("version") == 2 else "mismatch", "model.version (expected 2)"))
        if plan:
            notes.append(("ok" if plan.get("model_id") == fingerprint(model) else "mismatch",
                          "plan.model_id vs model.json"))
        for part, body, train, validation in (
            ("source", model, range(3001, 3011), range(4001, 4005)),
            ("timing", model["timing"], range(1001, 1013), range(2001, 2005)),
        ):
            for field, expected in (("train_seeds", train), ("validation_seeds", validation)):
                actual = body.get(field)
                notes.append(("ok" if actual == list(expected) else "mismatch",
                              f"{part}.{field}={actual!r} (expected {expected[0]}..{expected[-1]})"))
        threshold = model["timing"].get("threshold")
        notes.append(("ok" if threshold == 0.15 else "mismatch",
                      f"timing threshold={threshold} (expected 0.15)"))
    return notes


def _stats(values):
    if not values:
        return dict(valid=0, mean="NA", minimum="NA", maximum="NA")
    return dict(valid=len(values), mean=round(mean(values), 4),
                minimum=round(min(values), 4), maximum=round(max(values), 4))


def summarize(rows, strategies=FIXED_STRATEGIES, min_pairs=MIN_PAIRS):
    """按 (场景, 策略) 汇总所选策略。

    insufficient 统计相邻对数不足或 lag1 为 NA 的行数，这些行不参与均值、最小和最大。
    """
    table = []
    for scene in SCENES:
        for strategy in strategies:
            selected = [row for row in rows
                        if row["scenario"] == scene and row["strategy"] == strategy]
            values = [row["lag1"] for row in selected
                      if row["lag1"] is not None and row["adjacent_pairs"] >= min_pairs]
            entry = dict(scenario=scene, strategy=strategy, rows=len(selected),
                         insufficient=sum(row["adjacent_pairs"] < min_pairs
                                          or row["lag1"] is None for row in selected),
                         **_stats(values))
            table.append(entry)
    return table


def pooled(rows, strategies=FIXED_STRATEGIES, min_pairs=MIN_PAIRS):
    """所选策略合并后按场景汇总；abs_gt_0.2 统计 |lag1|>0.2 的行数（粗略参照 2/√99≈0.20）。"""
    table = []
    for scene in SCENES:
        selected = [row for row in rows
                    if row["scenario"] == scene and row["strategy"] in strategies
                    and row["lag1"] is not None and row["adjacent_pairs"] >= min_pairs]
        values = [row["lag1"] for row in selected]
        table.append(dict(scenario=scene, rows=len(selected),
                          **{"abs_gt_0.2": sum(abs(v) > 0.2 for v in values)},
                          **_stats(values)))
    return table


def by_peer(rows, strategies=FIXED_STRATEGIES, min_pairs=MIN_PAIRS):
    """固定策略合并后按 (场景, 节点) 汇总，用于判断异常节点是否被反复访问。"""
    table = []
    for scene in SCENES:
        for peer in PEERS:
            selected = [row for row in rows if row["scenario"] == scene
                        and row["peer"] == peer and row["strategy"] in strategies]
            values = [row["lag1"] for row in selected
                      if row["lag1"] is not None and row["adjacent_pairs"] >= min_pairs]
            table.append(dict(scenario=scene, peer=peer, rows=len(selected), **_stats(values)))
    return table


def injected_table(scale=tier_midpoints):
    """冻结轨迹下注入档位（按档位中点延时取值）的相邻轮相关。"""
    table = []
    for scene in SCENES:
        for seed in SEEDS:
            for peer in PEERS:
                states = injected_states(scene, seed, peer)
                counts = Counter(states)
                table.append(dict(
                    scenario=scene, seed=seed, peer=peer,
                    lag1=injected_lag1(scene, seed, peer, scale),
                    rounds_good=counts.get(0, 0), rounds_ordinary=counts.get(1, 0),
                    rounds_congested=counts.get(2, 0), rounds_abnormal=counts.get(3, 0),
                    rounds_no_injection=counts.get(-1, 0)))
    return table


def _cell(value, digits=4):
    if value is None:
        return "NA"
    if isinstance(value, float):
        return f"{value:.{digits}f}"
    return str(value)


def markdown_table(fields, rows, labels):
    lines = ["| " + " | ".join(labels[name] for name in fields) + " |",
             "|" + "---|" * len(fields)]
    for row in rows:
        lines.append("| " + " | ".join(_cell(row[name]) for name in fields) + " |")
    return "\n".join(lines)


def write_csv(path, fields, rows):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields, lineterminator="\n")
        writer.writeheader()
        for row in rows:
            writer.writerow({name: ("NA" if row.get(name) is None else row.get(name))
                             for name in fields})


def main(argv=None):
    parser = ArgumentParser(description=__doc__,
                            formatter_class=RawDescriptionHelpFormatter)
    parser.add_argument("--report", default="runs/field-v2/report",
                        help="directory containing correlation.csv")
    parser.add_argument("--out", default=None,
                        help="output directory; omitted means print only")
    parser.add_argument("--min-pairs", type=int, default=MIN_PAIRS,
                        help="reporting threshold for insufficient adjacent pairs")
    args = parser.parse_args(argv)

    try:
        rows, problems = load_correlation(Path(args.report) / "correlation.csv")
        notes = check_parameters(Path(args.report).parent)
    except (OSError, ValueError, csv.Error) as exc:
        print(f"problem: {args.report}: {exc}")
        return 1
    for status, text in notes:
        print(f"- 参数核对 {status}：{text}")
    for problem in problems:
        print(f"problem: {problem}")
    if problems or any(status != "ok" for status, _ in notes):
        return 1

    summary = summarize(rows, min_pairs=args.min_pairs)
    pooled_rows = pooled(rows, min_pairs=args.min_pairs)
    peers = by_peer(rows, min_pairs=args.min_pairs)
    injected = injected_table()

    print(f"rows={len(rows)} scenarios={len({r['scenario'] for r in rows})} "
          f"strategies={len({r['strategy'] for r in rows})} "
          f"na={sum(r['lag1'] is None for r in rows)}")
    print("## 注入参照")
    print(f"- 四档中点延时（ms）：{[round(m, 1) for m in tier_midpoints()]}；转移行合计："
          f"{[sum(row) for row in TRANSITION]}")
    print(f"- markov 平稳分布：{[round(w, 4) for w in markov_stationary()]}，"
          f"档位中点延时的相邻轮相关：{markov_midpoint_lag1():.4f}")
    print("- 各场景的分档轮数见注入表；"
          "heterogeneous 与 lan 的注入档位全程不变，lag1 为 NA")
    print("\n## 固定策略按场景汇总（相邻对数不足 %d 的行不参与均值）" % args.min_pairs)
    fields = ("scenario", "strategy", "rows", "insufficient", "valid", "mean", "minimum", "maximum")
    print(markdown_table(fields, summary, dict(
        scenario="场景", strategy="策略", rows="行数", insufficient="不足或 NA",
        valid="有效", mean="均值", minimum="最小", maximum="最大")))
    print("\n## 固定策略 50、70、100 合并后按场景汇总")
    pooled_fields = ("scenario", "rows", "valid", "mean", "minimum", "maximum", "abs_gt_0.2")
    print(markdown_table(pooled_fields, pooled_rows,
                        dict(scenario="场景", rows="行数", valid="有效", mean="均值", minimum="最小",
                             maximum="最大", **{"abs_gt_0.2": "绝对值大于 0.2 的行数"})))
    print("\n## 固定策略合并后按节点汇总")
    print(markdown_table(("scenario", "peer", "rows", "valid", "mean", "minimum", "maximum"), peers,
                        dict(scenario="场景", peer="节点", rows="行数", valid="有效",
                             mean="均值", minimum="最小", maximum="最大")))
    print("\n## 注入档位的相邻轮相关（冻结轨迹，档位中点延时）")
    print(markdown_table(("scenario", "seed", "peer", "lag1", "rounds_good", "rounds_ordinary",
                          "rounds_congested", "rounds_abnormal", "rounds_no_injection"), injected,
                        dict(scenario="场景", seed="种子", peer="节点", lag1="lag1",
                             rounds_good="良好", rounds_ordinary="普通", rounds_congested="拥塞",
                             rounds_abnormal="异常", rounds_no_injection="不注入")))

    if args.out:
        out = Path(args.out)
        write_csv(out / "c-correlation-summary.csv", fields, summary)
        write_csv(out / "c-correlation-pooled.csv", pooled_fields, pooled_rows)
        write_csv(out / "c-correlation-by-peer.csv",
                  ("scenario", "peer", "rows", "valid", "mean", "minimum", "maximum"), peers)
        write_csv(out / "c-correlation-injected.csv",
                  ("scenario", "seed", "peer", "lag1", "rounds_good", "rounds_ordinary",
                   "rounds_congested", "rounds_abnormal", "rounds_no_injection"), injected)
        print(f"wrote 4 tables to {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
