"""C · 相邻轮相关性脚本的回归测试，使用合成数据，不依赖正式数据包。"""
from contextlib import redirect_stdout
import csv
import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from analysis import correlation
from experiments.study_core import schedule
from peerdas.governance import fingerprint
from peerdas.selection import POLICIES, SCENES, SEEDS, TRANSITION
from peerdas.topology import PEERS


HEADER = ",".join(correlation.FIELDS) + "\n"


def line(scene, strategy, seed, peer, pairs, lag, run="run"):
    return f"{scene},{strategy},{seed},{run},{peer},{pairs},{lag}\n"


class StatisticsTests(unittest.TestCase):
    def test_pearson_returns_none_when_undefined(self):
        self.assertIsNone(correlation.pearson([1.0], [2.0]))
        self.assertIsNone(correlation.pearson([1.0, 1.0, 1.0], [1.0, 2.0, 3.0]))
        self.assertIsNone(correlation.pearson([1.0, 2.0], [1.0]))
        self.assertAlmostEqual(correlation.pearson([1.0, 2.0, 3.0], [2.0, 4.0, 6.0]), 1.0)

    def test_tier_midpoints_and_transition_rows(self):
        self.assertEqual(correlation.tier_midpoints(), (35.0, 75.0, 175.0, 300.0))
        self.assertEqual([sum(row) for row in TRANSITION], [100] * 4)
        stationary = correlation.markov_stationary()
        self.assertAlmostEqual(sum(stationary), 1.0)
        self.assertTrue(all(weight > 0 for weight in stationary))
        self.assertAlmostEqual(
            correlation.markov_midpoint_lag1(), correlation.markov_midpoint_lag1())
        self.assertGreater(correlation.markov_midpoint_lag1(), 0.6)
        self.assertLess(correlation.markov_midpoint_lag1(), 0.95)


class InjectedReferenceTests(unittest.TestCase):
    def test_every_scenario_seed_peer_has_100_rounds(self):
        for row in correlation.injected_table():
            self.assertEqual(sum(value for key, value in row.items()
                                 if key.startswith("rounds_")), 100)

    def test_iid_states_are_weakly_correlated(self):
        for seed in SEEDS:
            for peer in PEERS:
                value = correlation.injected_lag1("iid", seed, peer)
                self.assertIsNotNone(value)
                self.assertLess(abs(value), 0.25)

    def test_constant_states_have_no_defined_correlation(self):
        for scene in ("heterogeneous", "lan"):
            for seed in SEEDS:
                for peer in PEERS:
                    self.assertIsNone(correlation.injected_lag1(scene, seed, peer))

    def test_shock_only_persists_for_the_affected_node(self):
        shocked = [row for row in correlation.injected_table()
                   if row["scenario"] == "shock" and row["rounds_abnormal"]]
        self.assertEqual(len(shocked), 6)
        for row in shocked:
            self.assertEqual(row["rounds_abnormal"], 25)
            self.assertGreater(row["lag1"], 0.9)
        untouched = [row for row in correlation.injected_table()
                     if row["scenario"] == "shock" and not row["rounds_abnormal"]]
        self.assertEqual(len(untouched), 3)
        self.assertTrue(all(row["lag1"] is None for row in untouched))

    def test_markov_states_are_strongly_correlated(self):
        for seed in SEEDS:
            for peer in PEERS:
                self.assertGreater(correlation.injected_lag1("markov", seed, peer), 0.6)


class TableTests(unittest.TestCase):
    def test_parse_reads_na_and_reports_structure_problems(self):
        text = (HEADER + line("markov", "50", 101, "P0", 99, "0.5")
                + line("markov", "50", 101, "P1", 1, "NA")
                + line("markov", "50", 101, "P0", 99, "0.7", "dup")
                + line("iid", "70", 202, "P2", 100, "0.1"))
        rows, problems = correlation.parse_correlation(csv.DictReader(io.StringIO(text)))
        self.assertEqual(len(rows), 4)
        self.assertEqual([row["lag1"] for row in rows[:2]], [0.5, None])
        self.assertEqual(rows[0]["adjacent_pairs"], 99)
        self.assertEqual(len(problems), 3)
        self.assertTrue(any("missing groups" in problem for problem in problems))
        self.assertTrue(any("duplicate group" in problem for problem in problems))
        self.assertTrue(any("outside 0..99" in problem for problem in problems))
        with self.assertRaises(ValueError):
            correlation.parse_correlation(csv.DictReader(io.StringIO("a,b\n1,2\n")))

    def test_summarize_counts_insufficient_rows_separately(self):
        rows = [
            dict(scenario="markov", strategy="50", peer="P0", lag1=0.5, adjacent_pairs=99),
            dict(scenario="markov", strategy="50", peer="P1", lag1=None, adjacent_pairs=1),
            dict(scenario="markov", strategy="50", peer="P2", lag1=0.9, adjacent_pairs=3),
            dict(scenario="markov", strategy="70", peer="P0", lag1=0.2, adjacent_pairs=99),
            dict(scenario="iid", strategy="50", peer="P0", lag1=0.1, adjacent_pairs=99),
        ]
        table = {(row["scenario"], row["strategy"]): row
                 for row in correlation.summarize(rows, min_pairs=20)}
        first = table["markov", "50"]
        self.assertEqual((first["rows"], first["valid"], first["insufficient"]), (3, 1, 2))
        self.assertEqual(first["mean"], 0.5)
        self.assertEqual(table["markov", "70"]["insufficient"], 0)
        self.assertEqual(table["iid", "50"]["valid"], 1)
        self.assertEqual(table["lan", "100"]["rows"], 0)
        self.assertEqual(table["lan", "100"]["mean"], "NA")

    def test_by_peer_uses_only_fixed_strategies_with_enough_pairs(self):
        rows = [
            dict(scenario="shock", strategy="50", peer="P0", lag1=0.4, adjacent_pairs=99),
            dict(scenario="shock", strategy="100", peer="P0", lag1=0.6, adjacent_pairs=99),
            dict(scenario="shock", strategy="rank70", peer="P0", lag1=-1.0, adjacent_pairs=99),
            dict(scenario="shock", strategy="50", peer="P1", lag1=0.9, adjacent_pairs=2),
        ]
        table = {(row["scenario"], row["peer"]): row
                 for row in correlation.by_peer(rows, min_pairs=20)}
        self.assertEqual(table["shock", "P0"]["mean"], 0.5)
        self.assertEqual(table["shock", "P1"]["valid"], 0)

    def test_missing_parameter_files_are_not_reported_as_passed(self):
        notes = correlation.check_parameters("does-not-exist")
        self.assertEqual([status for status, _ in notes], ["missing", "missing"])


class FormalInputTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.report = self.root / "report"
        self.report.mkdir()
        self.lines = [line(scene, strategy, seed, peer, 99, "0.3", f"{scene}-{strategy}-{seed}")
                      for scene in SCENES for strategy in POLICIES for seed in SEEDS for peer in PEERS]
        self.assertEqual(len(self.lines), 540)
        self.model = dict(version=2, train_seeds=list(range(3001, 3011)), validation_seeds=list(range(4001, 4005)),
                          timing=dict(train_seeds=list(range(1001, 1013)),
                                      validation_seeds=list(range(2001, 2005)), threshold=0.15))
        self.plan = dict(correlation.PLAN_EXPECTED, matrix_id=fingerprint(list(schedule())),
                         model_id=fingerprint(self.model))

    def run_analysis(self, expected_code, *messages):
        (self.report / "correlation.csv").write_text(HEADER + "".join(self.lines), encoding="utf-8")
        for name, data in (("plan", self.plan), ("model", self.model)):
            (self.root / f"{name}.json").write_text(json.dumps(data), encoding="utf-8")
        out = self.root / "results"
        output = io.StringIO()
        with redirect_stdout(output):
            code = correlation.main(["--report", str(self.report), "--out", str(out)])
        self.assertEqual(code, expected_code, output.getvalue())
        for message in messages:
            self.assertIn(message, output.getvalue())
        if expected_code:
            self.assertFalse(out.exists())
            self.assertNotIn("## 固定策略", output.getvalue())
        else:
            self.assertEqual(len(list(out.glob("c-correlation-*.csv"))), 4)

    def test_complete_plan_writes_four_tables(self):
        self.run_analysis(0, "rows=540")

    def test_missing_group(self):
        self.lines.pop()
        self.run_analysis(1, "missing groups", "rank70")

    def test_duplicate_group(self):
        self.lines.append(self.lines[0])
        self.run_analysis(1, "duplicate group")

    def test_unknown_group_replaces_valid_group(self):
        self.lines[0] = self.lines[0].replace(",P0,", ",P9,")
        self.run_analysis(1, "missing groups", "unknown groups", "P9")

    def test_duplicate_replaces_valid_group(self):
        self.lines[0] = self.lines[1]
        self.run_analysis(1, "missing groups", "duplicate group")

    def test_wrong_deadline(self):
        self.plan["deadline_ms"] = 181
        self.run_analysis(1, "mismatch", "deadline_ms")

    def test_wrong_model_parameters(self):
        self.model["timing"]["threshold"] = 0.5
        self.model["train_seeds"][0] = 101
        self.run_analysis(1, "mismatch", "plan.model_id", "source.train_seeds", "timing threshold")

    def test_wrong_plan_matrix(self):
        self.plan["matrix_id"] = fingerprint(list(schedule())[1:])
        self.run_analysis(1, "mismatch", "matrix_id")

    def test_invalid_correlation(self):
        self.lines[0] = self.lines[0].replace("0.3", "nan")
        self.run_analysis(1, "invalid lag1")


class MainTests(unittest.TestCase):
    def test_print_only_run_writes_nothing_and_reports_ok(self):
        rows = [dict(scenario=scene, strategy=strategy, seed=seed, peer=peer, run_id="r",
                     adjacent_pairs=99, lag1=0.3)
                for scene, strategy, seed in schedule() for peer in PEERS]
        notes = [("ok", "plan.deadline_ms=180")]
        output = io.StringIO()
        with patch.object(correlation, "load_correlation", return_value=(rows, [])), \
                patch.object(correlation, "check_parameters", return_value=notes), \
                redirect_stdout(output):
            code = correlation.main(["--report", "unused"])
        text = output.getvalue()
        self.assertEqual(code, 0)
        self.assertIn("rows=540", text)
        self.assertIn("参数核对 ok：plan.deadline_ms=180", text)
        self.assertIn("| markov | 50 | 9 | 0 | 9 | 0.3000 |", text)
        self.assertIn("| heterogeneous | 101 | P0 | NA |", text)
        self.assertNotIn("wrote 4 tables", text)
        self.assertIn("| iid | 27 | 27 | 0.3000 | 0.3000 | 0.3000 | 27 |", text)

    def test_pooled_counts_large_values(self):
        rows = [dict(scenario="markov", strategy="50", peer="P0", lag1=0.7, adjacent_pairs=99),
                dict(scenario="markov", strategy="100", peer="P0", lag1=-0.3, adjacent_pairs=99),
                dict(scenario="markov", strategy="rank70", peer="P0", lag1=0.9, adjacent_pairs=99),
                dict(scenario="markov", strategy="70", peer="P1", lag1=0.1, adjacent_pairs=5)]
        table = {row["scenario"]: row for row in correlation.pooled(rows, min_pairs=20)}
        self.assertEqual((table["markov"]["rows"], table["markov"]["abs_gt_0.2"]), (2, 2))
        self.assertAlmostEqual(table["markov"]["mean"], 0.2)

    def test_structure_problem_or_parameter_mismatch_fails(self):
        rows = [dict(scenario="markov", strategy="50", seed=101, peer="P0", run_id="r",
                     adjacent_pairs=99, lag1=0.3)]
        output = io.StringIO()
        with patch.object(correlation, "load_correlation",
                          return_value=(rows, ["duplicate group"])), \
                patch.object(correlation, "check_parameters", return_value=[]), \
                redirect_stdout(output):
            code = correlation.main(["--report", "unused"])
        self.assertEqual(code, 1)
        self.assertIn("problem: duplicate group", output.getvalue())


if __name__ == "__main__":
    unittest.main()
