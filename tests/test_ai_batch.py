"""A integration checks. All runs use temporary loopback nodes."""
from contextlib import ExitStack
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from experiments.aggregate import audit, aggregate
from experiments.batch import make_plan, execute, schedule, main
from experiments.records import read_index, within
from experiments.train_model import train
from peerdas.ml_strategy import RiskModel, features
from peerdas.network import local_stores
from peerdas.publisher import publish
from peerdas.sampler import run, sample_round
from peerdas.strategy import STRATEGIES


class TestIntelligentTrials(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = train()

    def setUp(self):
        stack = ExitStack()
        self.addCleanup(stack.close)
        self.peers = stack.enter_context(local_stores())
        self.folder = Path(stack.enter_context(TemporaryDirectory()))
        self.path = self.folder / "tree.json"
        self.path.write_text(json.dumps(self.data), encoding="utf-8")
        self.model = RiskModel(self.path)
        publish(self.peers)
        self.plan = make_plan(self.peers, "pilot", 1, 2, self.model, "local-pilot")

    def launch(self, limit):
        execute(self.folder, self.peers, self.plan, self.model, limit=limit)
        return read_index(self.folder)

    def test_training_and_frozen_decision(self):
        self.assertEqual(self.model.decide([]), (100, None))
        self.assertEqual(self.model.decide([0.] * 20)[0], 100)
        self.assertEqual(self.model.decide([.5] * 20)[0], 50)
        self.assertEqual(features([1] + [0] * 20), features([0] * 20))
        self.assertFalse(set(self.data["train_seeds"]) & set(self.data["validation_seeds"]))
        with self.assertRaisesRegex(ValueError, "seed"):
            run(self.peers, strategy="ml", model=self.model, seed=1001)
        with self.assertRaisesRegex(ValueError, "model"):
            run(self.peers, strategy="ml")
        with self.assertRaisesRegex(ValueError, "changed"):
            run(self.peers, expected_block="wrong")
        for policies in (STRATEGIES, self.plan["policies"]):
            self.assertEqual(len(set(schedule(policies))), 9 * len(policies))

    def test_resume_keeps_interrupted_run(self):
        def interrupt(*args):
            if args[4] == 1:
                raise KeyboardInterrupt
            return sample_round(*args)
        with patch("peerdas.sampler.sample_round", side_effect=interrupt):
            with self.assertRaises(KeyboardInterrupt):
                self.launch(1)
        old, = read_index(self.folder)
        log = self.folder / old["file"]
        data = log.read_bytes()
        self.assertEqual(old["status"], "partial")
        self.assertFalse(old["selected"])
        original, retry = self.launch(1)
        self.assertEqual(original, old)
        self.assertEqual(retry["retry_of"], old["run_id"])
        self.assertNotEqual(retry["run_id"], old["run_id"])
        self.assertEqual(retry["status"], "complete")
        self.assertEqual(log.read_bytes(), data)
        self.assertEqual(self.launch(1)[2]["strategy"], "70")

    def test_replay_and_separation(self):
        items = self.launch(5)
        with self.assertRaises(ValueError):
            audit(self.folder)
        results, report = audit(self.folder, pilot=True)
        self.assertEqual(len(report["missing"]), 40)
        self.assertTrue(all(not r["selected"] for r in items))
        aggregate(self.folder, self.folder / "report", pilot=True)
        rows = results["mixed", "ml", 101]
        self.assertIsNone(rows[0]["risk"])
        self.assertEqual(rows[1]["risk"], self.model.decide([rows[0]["slow_fraction"]])[1])
        rows[1]["risk"] = 0.01 if rows[1]["wait_ms"] == 100 else .99
        (self.folder / items[-1]["file"]).write_text(
            "".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "reproduce ML"):
            audit(self.folder, True)

    def test_index_rejects_duplicates_and_partial_data(self):
        item, = self.launch(1)
        with (self.folder / "index.jsonl").open("a", encoding="utf-8") as f:
            print(json.dumps(item), file=f)
        with self.assertRaisesRegex(ValueError, "duplicate run_id"):
            audit(self.folder, True)
        with self.assertRaises(ValueError):
            within(self.folder, "../other/log")
        with patch("experiments.aggregate.read_index", return_value=[item, dict(item, run_id="f"*32)]):
            with self.assertRaisesRegex(ValueError, "duplicate or unexpected"):
                audit(self.folder, True)
        with patch("experiments.aggregate.read_index", return_value=[item]):
            (self.folder / item["file"]).write_text("", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "missing rounds"):
                audit(self.folder, True)

    def test_formal_rejects_loopback_and_short_batches(self):
        config = self.folder / "config.json"
        config.write_text(json.dumps(self.peers), encoding="utf-8")
        argv = ["batch", "--out", str(self.folder), "--config", str(config),
                "--formal", "--machines", "4"]
        for options in ([], ["--rounds", "5"]):
            with patch("sys.argv", argv + options), patch("sys.stderr"), self.assertRaises(SystemExit):
                main()
        self.assertFalse((self.folder / "index.jsonl").exists())

    def test_resume_rejects_changed_model_and_plan(self):
        self.launch(1)
        with self.assertRaisesRegex(ValueError, "plan changed"):
            execute(self.folder, self.peers, dict(self.plan, rounds_planned=3), self.model)
        (self.folder / "model.json").write_bytes(self.model.raw + b" ")
        with self.assertRaisesRegex(ValueError, "model fingerprint"):
            audit(self.folder, pilot=True)
        with self.assertRaisesRegex(ValueError, "model changed"):
            self.launch(1)
