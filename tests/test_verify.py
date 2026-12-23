"""成员 D 的列校验样本，可供采样测试复用。"""
import json
import unittest
from tempfile import TemporaryDirectory
from typing import NamedTuple
from unittest.mock import patch

from peerdas import sampler
from peerdas.publisher import make_block
from peerdas.verify import block_id, digest, valid_column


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


class VerificationBoundaryTests(unittest.TestCase):
    def setUp(self):
        self.manifest, self.target, samples = make_verification_samples()
        self.payload = samples[0].payload
        self.assertIs(valid_column(self.manifest, self.target, self.payload), True)

    def test_negative_column(self):
        self.assertIs(valid_column(self.manifest, -1, self.payload), False)

    def test_column_past_end(self):
        self.assertIs(valid_column(self.manifest, 128, self.payload), False)

    def test_truncated_payload(self):
        truncated = self.payload[:-1]
        self.assertIs(valid_column(self.manifest, self.target, truncated), False)
        # 即使摘要与短载荷匹配，仍必须独立检查长度。
        self.manifest["digests"][self.target] = digest(self.target, truncated)
        self.manifest["block_id"] = block_id(self.manifest)
        self.assertIs(valid_column(self.manifest, self.target, truncated), False)

    def test_inconsistent_manifest(self):
        # 改动另一列，隔离清单自洽检查与目标列校验。
        manifest = self.manifest
        manifest["digests"][83] = manifest["digests"][82]
        self.assertNotEqual(block_id(manifest), manifest["block_id"])
        self.assertIs(valid_column(manifest, self.target, self.payload), True)

        response = json.dumps(manifest).encode()
        with TemporaryDirectory() as out, patch(
            "peerdas.sampler.request", return_value=response
        ) as request:
            with self.assertRaisesRegex(ValueError, "^bad manifest$"):
                sampler.run({"P1": "http://p1.test"}, out=out)
            self.assertEqual(request.call_count, 1)
            self.assertEqual(request.call_args.args[0], "http://p1.test/manifest")


if __name__ == "__main__":
    manifest, target, samples = make_verification_samples()
    print("target | source | expected | actual")
    for sample in samples:
        actual = valid_column(manifest, target, sample.payload)
        print(f"{target} | {sample.source} | {sample.expected} | {actual}")
