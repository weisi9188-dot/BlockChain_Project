"""C · 相邻轮相关性脚本的回归测试：只用内存数据，不依赖正式数据包或临时目录。"""
from contextlib import redirect_stdout
import csv
import io
import unittest
from unittest.mock import patch

from experiments import correlation
from peerdas.selection import SCENES, SEEDS, TRANSITION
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
        self.assertEqual(len(problems), 2)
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


class MainTests(unittest.TestCase):
    def test_print_only_run_writes_nothing_and_reports_ok(self):
        rows = [dict(scenario=scene, strategy=strategy, seed=101, peer=peer, run_id="r",
                     adjacent_pairs=99, lag1=0.3)
                for scene in SCENES for strategy in correlation.FIXED_STRATEGIES
                for peer in PEERS]
        notes = [("ok", "plan.deadline_ms=180")]
        output = io.StringIO()
        with patch.object(correlation, "load_correlation", return_value=(rows, [])), \
                patch.object(correlation, "check_parameters", return_value=notes), \
                redirect_stdout(output):
            code = correlation.main(["--report", "unused"])
        text = output.getvalue()
        self.assertEqual(code, 0)
        self.assertIn("rows=45", text)
        self.assertIn("参数核对 ok：plan.deadline_ms=180", text)
        self.assertIn("| markov | 50 | 3 | 0 | 3 | 0.3000 |", text)
        self.assertIn("| heterogeneous | 101 | P0 | NA |", text)
        self.assertNotIn("wrote 4 tables", text)
        self.assertIn("| iid | 9 | 9 | 0.3000 | 0.3000 | 0.3000 | 9 |", text)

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
