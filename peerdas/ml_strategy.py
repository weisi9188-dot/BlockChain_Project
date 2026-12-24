"""Frozen risk tree. No label, seed or current-round event enters inference."""
import json
from hashlib import sha256
from math import isfinite
from pathlib import Path

FEATURES = ("last", "mean5", "mean20", "trend")


def features(history):
    """Fractions of slow primary requests from completed rounds only."""
    if not history:
        return (0., 0., 0., 0.)
    short = sum(history[-5:]) / min(len(history), 5)
    long = sum(history[-20:]) / min(len(history), 20)
    return history[-1], short, long, short - long


def predict(tree, values):
    while "feature" in tree:
        side = "left" if values[tree["feature"]] <= tree["cut"] else "right"
        tree = tree[side]
    return tree["risk"]


def _check(node, depth=0, feature_count=len(FEATURES)):
    if depth > 8 or not isinstance(node, dict):
        raise ValueError("invalid decision tree")
    if "risk" in node:
        if not 0 <= node["risk"] <= 1:
            raise ValueError("invalid leaf probability")
        return
    if (type(node["feature"]) is not int or not 0 <= node["feature"] < feature_count
            or not isfinite(node["cut"])):
        raise ValueError("invalid split")
    for side in ("left", "right"):
        _check(node[side], depth + 1, feature_count)


class RiskModel:
    def __init__(self, path):
        raw = Path(path).read_bytes()
        self.raw = raw
        self.model_id = sha256(raw).hexdigest()
        try:
            data = json.loads(raw)
            if (data["version"] != 1 or data["features"] != list(FEATURES)
                    or not 0 < data["threshold"] < 1):
                raise ValueError("incompatible risk model")
            self.threshold = data["threshold"]
            self.tree = data["tree"]
            self.seeds = set(data["train_seeds"] + data["validation_seeds"])
            _check(self.tree)
        except (KeyError, TypeError, ValueError, RecursionError) as exc:
            raise ValueError("invalid ML model JSON") from exc

    def decide(self, history):
        if not history:
            return 100, None
        risk = predict(self.tree, features(history))
        return (50 if risk >= self.threshold else 100), risk
