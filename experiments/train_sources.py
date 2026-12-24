"""Fit a separate provider model. Supervision uses only held-out future labels."""
import argparse
import json
from pathlib import Path
from random import Random

from peerdas.ml_strategy import predict
from peerdas.selection import FEATURES, SCENES, vector, workload
from peerdas.topology import PEERS, targets
from .train_model import fit, scores, train


def examples(seeds):
    for scene in SCENES[:-1]:
        for seed in seeds:
            for peer in PEERS:
                rng = Random(f"training:{seed}:{peer}")
                history = []
                for slot in range(100):
                    if rng.random() < .15:
                        continue
                    x = vector(history, slot)
                    for _ in range(rng.randint(1, 3)):
                        ms, failed = workload(scene, seed, slot, peer, rng.choice(targets()))
                        yield x, int(not failed and ms <= 180)
                        history.append((slot, ms, not failed))


def build():
    dev, val = list(range(3001, 3011)), list(range(4001, 4005))
    rows = list(examples(dev))
    tree = fit(rows, depth=5, minimum=50)
    validation = scores([(predict(tree, x), y) for x, y in examples(val)], .5)
    return dict(version=2, features=list(FEATURES), source="simulated provider traces",
                tree=tree, train_seeds=dev, validation_seeds=val, validation=validation,
                training_examples=len(rows), timing=train())


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out", type=Path, required=True)
    args = p.parse_args()
    args.out.parent.mkdir(exist_ok=True, parents=True)
    with args.out.open("x", encoding="utf-8") as out:
        model = build()
        json.dump(model, out, sort_keys=True)
    print(model["training_examples"], model["validation"])
