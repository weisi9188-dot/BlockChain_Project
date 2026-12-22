"""A2: check the formal entry point without requiring four machines."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from peerdas.__main__ import check_ready, main, save_health
from peerdas.network import local_stores
from peerdas.publisher import publish


class ReadinessTests(unittest.TestCase):
    def setUp(self):
        self.peers = {name: f"http://private-{name}" for name in ("P0", "P1", "P2")}
        self.info = {
            name: dict(peer=name, block_id="a"*64, count=count, address="private", key="secret")
            for name, count in zip(self.peers, (85, 86, 85))
        }

    def reply(self, url):
        peer = next(p for p, addr in self.peers.items() if url == addr + "/health")
        return json.dumps(self.info[peer]).encode()

    def test_snapshot_includes_only_agreed_fields(self):
        with patch("peerdas.__main__.request", self.reply):
            snapshot = check_ready(self.peers)
        self.assertEqual(snapshot, {
            name: dict(online=True, count=value["count"], block_id=value["block_id"])
            for name, value in self.info.items()
        })

    def test_unavailable_and_malformed_response_hide_private_details(self):
        check = dict(self.peers)
        del check["P1"]
        with patch("peerdas.__main__.request", self.reply):
            with self.assertRaisesRegex(ValueError, "P1.*configuration"):
                check_ready(check)
        for error in (OSError("private-address"), ValueError("secret")):
            with self.subTest(error=error), patch("peerdas.__main__.request", side_effect=error):
                with self.assertRaisesRegex(ValueError, "P0") as caught:
                    check_ready(self.peers)
                self.assertNotIn(str(error), str(caught.exception))

    def test_formal_rejects_bad_health_before_sampling(self):
        cases = [
            ("P1", "peer", "P2", "P1.*peer mismatch"),
            ("P2", "block_id", None, "P2.*block_id"),
            ("P0", "block_id", " ", "P0.*block_id"),
            ("P0", "block_id", "b"*64, "block_id mismatch.*P0 vs P1/P2"),
            ("P1", "count", 85, "P1.*count"),
            ("P2", "count", 85.0, "P2.*count"),
        ]
        for peer, key, value, message in cases:
            with self.subTest(peer=peer, key=key, value=value), \
                    patch.dict(self.info[peer], {key: value}), \
                    patch("peerdas.__main__.request", self.reply):
                self.assert_blocked(message)
        with patch("peerdas.__main__.request", side_effect=TimeoutError):
            self.assert_blocked("P0 unavailable")

    def assert_blocked(self, message):
        with patch("sys.argv", ["peerdas", "sample", "--formal"]), \
                patch("peerdas.__main__.load_peers", return_value=self.peers), \
                patch("peerdas.__main__.run") as sample:
            with self.assertRaisesRegex(ValueError, message):
                main()
            sample.assert_not_called()

    def test_loopback_log_and_snapshot_match(self):
        with local_stores() as peers, tempfile.TemporaryDirectory() as folder:
            with self.assertRaisesRegex(ValueError, "publish first"):
                check_ready(peers)
            manifest = publish(peers)
            with patch("sys.argv", ["peerdas", "sample", "--formal", "--out", folder]), \
                    patch("peerdas.__main__.load_peers", return_value=peers), \
                    patch("peerdas.__main__.show") as show:
                main()
            result = show.call_args.args[0]
            log = Path(result["file"])
            row = json.loads(log.read_text(encoding="utf-8"))
            health = Path(result["health_file"])
            self.assertEqual(health, Path(folder) / "health" / (row["run_id"] + ".json"))
            data = json.loads(health.read_text(encoding="utf-8"))
            self.assertEqual(data["run_id"], row["run_id"])
            self.assertEqual(data["peers"], check_ready(peers))
            self.assertEqual(row["block_id"], manifest["block_id"])
            changed = publish(peers, seed=42)
            self.assertNotEqual(changed["block_id"], manifest["block_id"])
            with self.assertRaisesRegex(ValueError, "block_id changed"):
                save_health(log, check_ready(peers))

    def test_no_snapshot_for_invalid_log(self):
        with tempfile.TemporaryDirectory() as folder:
            log = Path(folder) / "logs" / "batch.jsonl"
            log.parent.mkdir()
            row = {"block_id": "a"*64, "run_id": "1"*32}
            for rows in ([], [dict(row, run_id="../bad")],
                         [row, dict(row, run_id="2"*32)], [row, dict(row, block_id="b"*64)]):
                log.write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
                with self.subTest(rows=rows), self.assertRaises(ValueError):
                    save_health(log, self.info)
                self.assertFalse((Path(folder) / "health").exists())

    def test_fault_experiment_bypasses_formal_gate(self):
        with local_stores() as peers, tempfile.TemporaryDirectory() as folder:
            publish(peers)
            peers["P1"] += "/offline"
            with self.assertRaisesRegex(ValueError, "P1 health HTTP"):
                check_ready(peers)
            with patch("sys.argv", ["peerdas", "sample", "--out", folder, "--deadline", "1200"]), \
                    patch("peerdas.__main__.load_peers", return_value=peers), \
                    patch("peerdas.__main__.show") as show:
                main()
            self.assertEqual(show.call_args.args[0]["last_missing"], [])
            self.assertFalse((Path(folder) / "health").exists())
