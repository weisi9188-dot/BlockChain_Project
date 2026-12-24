"""Per-provider workloads and selection. Only the experiment driver sees the workload."""
from functools import lru_cache
from random import Random
from statistics import mean, pstdev

from .ml_strategy import predict
from .topology import PEERS, holders

SCENES = ("markov", "iid", "heterogeneous", "shock", "lan")
SEEDS = (101, 202, 303)
POLICIES = ("50", "70", "100", "adaptive", "ml", "random", "mean", "joint",
            "no_memory", "shared", "ledger", "rank70")
WARM = 10
TRANSITION = ((85, 13, 2, 0), (15, 70, 13, 2), (5, 20, 65, 10), (2, 8, 20, 70))
PROFILE = ((20, 50, .01), (50, 100, .05), (100, 250, .15), (200, 400, .40))
FEATURES = ("last_ms", "mean5_ms", "mean20_ms", "trend_ms", "on_time",
            "over_budget", "std_ms", "age", "observations", "verified")


@lru_cache(maxsize=512)
def trajectory(scene, seed, peer):
    """Include a causal prefix. Never advance a node as a side effect of selecting it."""
    rng = Random(f"state:{seed}:{peer}")
    role = (PEERS.index(peer) + seed) % 3
    state = rng.randrange(3)
    result = []
    for t in range(-WARM, 100):
        if scene == "markov":
            state = rng.choices(range(4), TRANSITION[state])[0]
        elif scene == "iid":
            state = rng.choices(range(4), (45, 30, 20, 5))[0]
        elif scene == "heterogeneous":
            state = role
        elif scene == "shock":
            state = 3 if (role == 1 and 25 <= t < 50 or role == 0 and t >= 75) else 0
        elif scene == "lan":
            state = -1
        else:
            raise ValueError("unknown workload")
        result.append(state)
    return tuple(result)


def workload(scene, seed, slot, peer, column):
    if not -WARM <= slot < 100:
        raise ValueError("slot outside frozen trace")
    state = trajectory(scene, seed, peer)[slot + WARM]
    if state == -1:
        return 0, False
    lo, hi, failure = PROFILE[state]
    rng = Random(f"link:{seed}:{slot}:{peer}:{column}")
    return rng.randint(lo, hi), rng.random() < failure


def observe(slot, event):
    return (slot, round(event["end_ms"] - event["start_ms"], 4), event["verified"])


def vector(samples, slot):
    # Unavailable responses incur a conservative cost even if an error returns early.
    recent = samples[-20:]
    if not recent:
        return (180., 180., 180., 0., .5, .5, 0., 30, 0, .5)
    if any(t >= slot for t, _, _ in recent):
        raise ValueError("future observation")
    ms = [min(x, 600) if ok else 600 for _, x, ok in recent]
    short, long = mean(ms[-5:]), mean(ms)
    return (ms[-1], short, long, short-long, mean(ok and x <= 180 for _, x, ok in recent),
            mean(x > 180 for _, x, _ in recent), pstdev(ms), slot-recent[-1][0],
            len(ms), mean(ok for _, _, ok in recent))


def select(policy, tree, samples, slot, seed, columns, allowed):
    """For each column, return zero, one or two eligible peers, in request order."""
    ranking = policy in ("mean", "joint", "no_memory", "shared", "ledger", "rank70")
    features = {p: vector(samples[p], slot) for p in allowed} if ranking else {}
    scores = {p: predict(tree, v) for p, v in features.items()} if policy != "mean" else {}
    routes = {}
    for c in columns:
        pair = [p for p in holders(c) if p in allowed]
        rng = Random(f"explore:{seed}:{slot}:{c}")
        if policy == "random":
            rng.shuffle(pair)
        elif ranking:
            if policy == "mean":
                pair.sort(key=lambda p: features[p][2])
            else:
                pair.sort(key=lambda p: -scores[p])
            if rng.random() < .05:
                pair.reverse()
        routes[str(c)] = pair
    return routes, scores
