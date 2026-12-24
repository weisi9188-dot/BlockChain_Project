"""Train a shallow CART risk classifier on independent simulated delay traces."""
import argparse
import json
from pathlib import Path
from collections import Counter

from peerdas.ml_strategy import FEATURES, features, predict
from peerdas.strategy import delay_ms
from peerdas.topology import targets


def trace(seed, scenario, length):
    columns = targets()
    history = []
    for slot in range(length):
        # This generator models injected latency only, not a measured network.
        slow = sum(delay_ms(seed, scenario, slot, col, False) > 100 for col in columns)
        if history:
            yield features(history), int(slow > 0)
        history.append(slow / len(columns))


def fit(rows, depth=3, minimum=25):
    """Minimize sample-weighted binary Gini impurity, with a minimum leaf size."""
    n = len(rows)
    ones = sum(y for _, y in rows)
    leaf = {"risk": ones / n, "count": n}
    if not depth or n < 2 * minimum or ones in (0, n):
        return leaf
    best = ones * (n - ones) / n
    split = None
    for i in range(len(FEATURES)):
        counts = Counter((x[i], y) for x, y in rows)
        sizes = sorted({v for v, _ in counts})
        a = left = 0
        for v, following in zip(sizes, sizes[1:]):
            a += counts[v, 1]
            left += counts[v, 1] + counts[v, 0]
            right, b = n - left, ones - a
            if min(left, right) < minimum:
                continue
            cost = a * (left - a) / left + b * (right - b) / right
            if cost < best - 1e-10:
                split, best = (i, (v + following) / 2), cost
    if not split:
        return leaf
    i, cut = split
    return {"feature": i, "cut": cut,
            "left": fit([(x, y) for x, y in rows if x[i] <= cut], depth - 1, minimum),
            "right": fit([(x, y) for x, y in rows if x[i] > cut], depth - 1, minimum)}


def scores(pairs, threshold):
    counts = Counter((int(p >= threshold), int(y)) for p, y in pairs)
    tp, tn, fp, fn = (counts[k] for k in ((1, 1), (0, 0), (1, 0), (0, 1)))

    def ratio(a, b):
        return a / b if b else None

    return dict(threshold=threshold, tp=tp, tn=tn, fp=fp, fn=fn,
                accuracy=ratio(tp + tn, tp + tn + fp + fn),
                precision=ratio(tp, tp + fp), recall=ratio(tp, tp + fn),
                f1=ratio(2 * tp, 2 * tp + fp + fn))


def train():
    train_seeds = list(range(1001, 1013))
    validation_seeds = list(range(2001, 2005))

    def dataset(seeds):
        return [pair for seed in seeds for scene in ("stable", "jitter", "mixed")
                for pair in trace(seed, scene, 100)]

    rows = dataset(train_seeds)
    tree = fit(rows)
    valid = [(predict(tree, x), y) for x, y in dataset(validation_seeds)]
    selected = max((scores(valid, p / 100) for p in range(10, 91, 5)),
                   key=lambda item: item["f1"] or 0)
    return dict(version=1, source="simulated primary delays only", features=FEATURES,
                tree=tree, train_seeds=train_seeds, validation_seeds=validation_seeds,
                training_examples=len(rows), validation=selected, threshold=selected["threshold"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=Path("runs/model.json"))
    args = parser.parse_args()
    model = train()
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open("x", encoding="utf-8", newline="\n") as f:
        json.dump(model, f, indent=2, sort_keys=True, allow_nan=False)
    print("Simulation validation only", model["validation"], args.out)
