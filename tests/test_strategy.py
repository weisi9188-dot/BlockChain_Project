"""G1/G2/G3 wait-policy and delay tests (#36, #37, #38).

Run from the repository root:
    python -m unittest tests.test_strategy -v
"""
import unittest

from peerdas.strategy import STRATEGIES, delay_ms, wait_ms

FIXED = ("50", "70", "100")


def replay_waits(results, window=20):
    """Replay F's sampling order: decide first, append this round's slow_fraction afterwards."""
    history = []
    waits = []
    for slow_fraction in results:
        waits.append(wait_ms("adaptive", history[-window:]))
        history.append(slow_fraction)
    return waits


class G1StrategyTests(unittest.TestCase):
    def test_fixed_strategies_return_their_value_for_any_history(self):
        histories = (
            [],
            [0.0],
            [1.0] * 20,
            [0.375] * 20,
            [0.0, 1.0] * 10,
            [0.0] * 5 + [1.0] * 25,
        )
        for strategy in FIXED:
            for history in histories:
                with self.subTest(strategy=strategy, history=history):
                    self.assertEqual(wait_ms(strategy, history), int(strategy))

    def test_fixed_strategies_do_not_modify_history(self):
        history = [1.0, 0.0, 0.25]
        before = list(history)
        for strategy in FIXED:
            self.assertEqual(wait_ms(strategy, history), int(strategy))
        self.assertEqual(history, before)

    def test_adaptive_cold_start_waits_100(self):
        self.assertEqual(wait_ms("adaptive", []), 100)
        self.assertEqual(wait_ms("adaptive", [0.0] * 19), 100)
        self.assertEqual(wait_ms("adaptive", [0.1] * 19), 100)

    def test_adaptive_waits_50_after_high_slow_fraction(self):
        self.assertEqual(wait_ms("adaptive", [1.0] * 20), 50)
        self.assertEqual(wait_ms("adaptive", [0.25] * 20), 50)
        self.assertEqual(wait_ms("adaptive", [0.0] * 17 + [1.0] * 3), 50)

    def test_threshold_is_strictly_greater_than_10_percent(self):
        exactly = [1.0] * 2 + [0.0] * 18  # 2 / 20 = 0.10 -> still 100
        above = [1.0] * 2 + [0.125] + [0.0] * 17  # 2.125 / 20 = 0.10625 -> 50
        self.assertEqual(wait_ms("adaptive", exactly), 100)
        self.assertEqual(wait_ms("adaptive", above), 50)

    def test_window_reads_at_most_the_last_20_rounds(self):
        self.assertEqual(wait_ms("adaptive", [0.0] * 30 + [1.0] * 15), 50)
        # All-time mean is high, but the last 20 rounds are all zero -> 100.
        self.assertEqual(wait_ms("adaptive", [1.0] * 10 + [0.0] * 20), 100)
        self.assertEqual(wait_ms("adaptive", [1.0] * 30 + [0.0] * 20), 100)

    def test_current_round_result_not_in_current_decision(self):
        # Round 0 has no history, so it waits 100 even though its own slow_fraction is 1.
        self.assertEqual(replay_waits([1.0, 1.0, 1.0]), [100, 50, 50])
        waits = replay_waits([1.0] * 2 + [0.0] * 18)
        # Round 2 still decides from the two earlier 1.0 values -> mean 1 > 0.10.
        self.assertEqual(waits[2], 50)

    def test_four_strategy_input_output_table(self):
        cases = (
            ("empty", [], {"50": 50, "70": 70, "100": 100, "adaptive": 100}),
            ("slow 0.25x20", [0.25] * 20,
             {"50": 50, "70": 70, "100": 100, "adaptive": 50}),
            ("exactly 10%", [1.0] * 2 + [0.0] * 18,
             {"50": 50, "70": 70, "100": 100, "adaptive": 100}),
            ("above 10%", [1.0] * 2 + [0.125] + [0.0] * 17,
             {"50": 50, "70": 70, "100": 100, "adaptive": 50}),
        )
        for label, history, expected in cases:
            for strategy in STRATEGIES:
                with self.subTest(case=label, strategy=strategy):
                    self.assertEqual(wait_ms(strategy, history), expected[strategy])


class G2DelayTableTests(unittest.TestCase):
    def test_fixed_seed_delay_table_for_mixed(self):
        expected = {
            (49, False): 62,
            (49, True): 71,
            (50, False): 43,
            (50, True): 66,
        }
        for _ in range(2):
            for (slot, backup), value in expected.items():
                with self.subTest(slot=slot, backup=backup):
                    self.assertEqual(delay_ms(101, "mixed", slot, 82, backup), value)

    def test_same_input_is_repeatable(self):
        args = (101, "jitter", 7, 82, True)
        self.assertEqual(delay_ms(*args), delay_ms(*args))

    def test_lan_has_no_added_delay(self):
        for slot in (49, 50):
            for backup in (False, True):
                self.assertEqual(delay_ms(101, "lan", slot, 82, backup), 0)

    def test_mixed_switches_every_50_rounds(self):
        for backup in (False, True):
            with self.subTest(backup=backup):
                self.assertEqual(delay_ms(101, "mixed", 49, 82, backup),
                                 delay_ms(101, "stable", 49, 82, backup))
                self.assertEqual(delay_ms(101, "mixed", 50, 82, backup),
                                 delay_ms(101, "jitter", 50, 82, backup))

    def test_window_boundary_recovery(self):
        history = [1.0] * 2 + [0.125] + [0.0] * 17
        self.assertEqual(wait_ms("adaptive", history), 50)
        # 追加 20 个 0 后，旧记录全部滑出 20 轮窗口。
        self.assertEqual(wait_ms("adaptive", history + [0.0] * 20), 100)


class G3FreezeTests(unittest.TestCase):
    def test_all_strategies_share_planned_delays_for_same_input(self):
        """delay_ms does not take strategy: same input has one planned value."""
        for scenario in ("lan", "stable", "jitter", "mixed"):
            for seed in (101, 202, 303):
                for slot in (0, 49, 50, 99):
                    for column in (0, 48, 82, 127):
                        for backup in (False, True):
                            with self.subTest(scenario=scenario, seed=seed,
                                              slot=slot, column=column,
                                              backup=backup):
                                values = {
                                    strategy: delay_ms(
                                        seed, scenario, slot, column, backup)
                                    for strategy in STRATEGIES
                                }
                                self.assertEqual(len(set(values.values())), 1)

    def test_formal_delay_table_shape_and_unique_keys(self):
        from experiments.delays import formal_rows

        table = list(formal_rows())
        self.assertEqual(len(table), 3 * 3 * 100 * 8 * 2)
        self.assertEqual(len({row[:5] for row in table}), len(table))


if __name__ == "__main__":
    unittest.main()