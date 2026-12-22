"""G 组接口。等待参数均为教学变量。自适应策略只读取已结束的轮次。"""
from random import Random

STRATEGIES = ("50", "70", "100", "adaptive")
SCENARIOS = ("lan", "stable", "jitter", "mixed")


def wait_ms(strategy, history):
    if strategy not in STRATEGIES:
        raise ValueError(strategy)
    if strategy != "adaptive":
        return int(strategy)
    window = history[-20:]
    return 50 if window and sum(window) / len(window) > .10 else 100


def delay_ms(seed, scenario, slot, col, backup):
    """同一实验条件总是生成相同的附加时延，与并发顺序无关。"""
    if scenario == "lan":
        return 0
    rng = Random(f"{seed}/{slot}/{col}/{int(backup)}")
    if backup:
        return rng.randint(40, 145)
    noisy = scenario == "jitter" or (scenario == "mixed" and (slot // 50) % 2 == 1)
    return rng.randint(220, 320) if rng.random() < (.20 if noisy else .01) else rng.randint(20, 70)
