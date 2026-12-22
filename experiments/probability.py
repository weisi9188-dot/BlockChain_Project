"""H 组离线基线。每轮独立随机选择可取列，不包含数据重构和网络补取。"""
from argparse import ArgumentParser
from math import comb
from random import Random


def compare(trials, seed):
    rng = Random(seed)
    for available in (128, 100, 64, 63):
        successes = {8: 0, 16: 0}
        for _ in range(trials):
            # 只生成目标列在随机可用性排列中的名次。
            ranks = rng.sample(range(128), 16)
            for count in successes:
                successes[count] += max(ranks[:count]) < available
        for count, hits in successes.items():
            yield available, count, comb(available, count) / comb(128, count), hits / trials


if __name__ == "__main__":
    parser = ArgumentParser()
    parser.add_argument("--trials", type=int, default=100000)
    parser.add_argument("--seed", type=int, default=7594)
    args = parser.parse_args()
    if args.trials < 1:
        parser.error("trials must be positive")
    print("available,samples,theory,observed")
    for row in compare(args.trials, args.seed):
        print(*row, sep=",")
