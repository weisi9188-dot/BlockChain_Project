import json
from pathlib import Path
import tempfile
import unittest
from urllib.error import HTTPError

from peerdas.analysis import summarize
from peerdas.network import local_stores, request
from peerdas.publisher import make_block, publish
from peerdas.sampler import run
from peerdas.strategy import delay_ms, wait_ms
from peerdas.topology import holders, PEERS, targets
from peerdas.verify import valid_column


class CoreTests(unittest.TestCase):
    def test_topology(self):
        self.assertEqual(targets(), [48, 113, 0, 18, 45, 102, 89, 82])
        self.assertEqual(len(set(targets(7594, 128))), 128)
        self.assertEqual(holders(82), ("P1", "P2"))
        for i in range(128):
            self.assertEqual(len(set(holders(i))), 2)

    def test_manifest(self):
        m, data = make_block()
        self.assertEqual(make_block()[0], m)
        self.assertTrue(valid_column(m, 1, data[1]))
        self.assertFalse(valid_column(m, 1, data[0]))
        damaged = bytes([data[1][0] ^ 1]) + data[1][1:]
        self.assertFalse(valid_column(m, 1, damaged))

    def test_strategy(self):
        self.assertEqual(wait_ms("adaptive", []), 100)
        self.assertEqual(wait_ms("adaptive", [.25] * 20), 50)
        self.assertEqual(wait_ms("adaptive", [1] * 5 + [0] * 20), 100)
        self.assertEqual(wait_ms("70", [1]), 70)
        self.assertEqual(delay_ms(10, "lan", 1, 0, False), 0)
        self.assertEqual(delay_ms(10, "mixed", 55, 0, False),
                         delay_ms(10, "jitter", 55, 0, False))

    def test_incomplete_log(self):
        with tempfile.TemporaryDirectory() as out:
            log = Path(out) / "partial.jsonl"
            log.write_text('{"slot":0,"run_id":"abc","rounds_planned":2}', encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "incomplete run"):
                summarize(log)


class HttpTests(unittest.TestCase):
    def test_placement_and_wrong_block(self):
        with local_stores() as peers:
            m = publish(peers, blobs=6)
            counts = [json.loads(request(peers[p]+"/health"))["count"] for p in PEERS]
            self.assertEqual(counts, [85, 86, 85])
            for suffix in (m["block_id"] + "/82", "old/0"):
                with self.assertRaises(HTTPError) as ctx:
                    request(peers["P0"] + "/column/" + suffix)
                self.assertEqual(ctx.exception.code, 404)
                ctx.exception.close()

    def test_round_trip_and_backup(self):
        with local_stores() as peers, tempfile.TemporaryDirectory() as out:
            publish(peers)
            def sample():
                return summarize(run(peers, out=out, strategy="50", deadline=1500))
            self.assertEqual(sample()["success_rate"], 1)
            # 不停系统服务。只用不存在的实验路径为客户端模拟 HTTP 404。
            peers["P1"] += "/offline"
            result = sample()
            self.assertEqual(result["success_rate"], 1)
            self.assertGreater(result["requests_per_round"], 8)
            peers["P2"] += "/offline"
            result = sample()
            self.assertEqual(result["success_rate"], 0)
            self.assertEqual(result["last_missing"], [82])


if __name__ == "__main__":
    unittest.main()
