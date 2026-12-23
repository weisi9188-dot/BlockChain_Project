"""成员 D 的列校验样本，可供采样测试复用。"""
import unittest
from typing import NamedTuple

from peerdas.publisher import make_block
from peerdas.verify import valid_column


class ColumnSample(NamedTuple):
    source: str
    payload: bytes
    expected: bool


def make_verification_samples():
    """返回当前清单、共同目标列号和四份样本。不同种子模拟旧区块。"""
    manifest, current = make_block(seed=7594)
    _, old = make_block(seed=7593)
    target = 82
    correct = current[target]
    damaged = bytes([correct[0] ^ 1]) + correct[1:]
    samples = (
        ColumnSample("current[82]", correct, True),
        ColumnSample("current[83]", current[target + 1], False),
        ColumnSample("current[82] byte 0 changed", damaged, False),
        ColumnSample("old[82]", old[target], False),
    )
    return manifest, target, samples


class VerificationSampleTests(unittest.TestCase):
    def test_column_samples(self):
        manifest, target, samples = make_verification_samples()
        self.assertEqual([s.expected for s in samples], [True, False, False, False])
        for sample in samples:
            with self.subTest(target=target, source=sample.source):
                actual = valid_column(manifest, target, sample.payload)
                self.assertIs(actual, sample.expected)


if __name__ == "__main__":
    manifest, target, samples = make_verification_samples()
    print("target | source | expected | actual")
    for sample in samples:
        actual = valid_column(manifest, target, sample.payload)
        print(f"{target} | {sample.source} | {sample.expected} | {actual}")
