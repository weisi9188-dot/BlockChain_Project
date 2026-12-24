"""G1/G2 wait-policy and delay tests (#36, #37).

Run from the repository root:
    python -m unittest tests.test_strategy -v

slow_fraction source: in a real run, peerdas.sampler.sample_round returns a
row per round and sampler.run appends row["slow_fraction"] to the history
only after wait_ms has decided that round's wait. Inputs below are completed
rounds' slow_fraction values passed directly to the unit under test.
"""
import unittest

from peerdas.strategy import STRATEGIES, delay_ms, wait_ms

FIXED = ("50", "70", "100")


def replay_waits(completed_slow_fractions):
    """Replay sampling order: decide first, append the round's slow_fraction afterwards."""
    history = []
    waits = []
    for slow_fraction in completed_slow_fractions:
        waits.append(wait_ms("adaptive", history))
        history.append(slow_fraction)
    return waits


class G1StrategyTests(unittest.TestCase):
    def test_fixed_strategies_return_their_value_for_any_history(self):
        histories = (
            [],
            [0.0],
            [1.0] * 20,
            [0.25] * 20,
            [0.0, 1.0] * 10,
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

    def test_adaptive_cold_start_returns_100(self):
        self.assertEqual(wait_ms("adaptive", []), 100)
        self.assertEqual(wait_ms("adaptive", [0.0] * 19), 100)

    def test_adaptive_after_high_slow_fraction_returns_50(self):
        self.assertEqual(wait_ms("adaptive", [1.0] * 20), 50)
        self.assertEqual(wait_ms("adaptive", [0.25] * 20), 50)

    def test_current_round_result_not_in_current_decision(self):
        # Round 0 has no completed history -> waits 100 even though its own
        # slow_fraction is 1.0. Round 1 sees only that completed 1.0 -> waits 50.
        self.assertEqual(replay_waits([1.0, 1.0, 1.0]), [100, 50, 50])
        # If the current round were appended early, round 0 would see [1.0] -> 50.
        self.assertEqual(wait_ms("adaptive", [1.0]), 50)

    def test_four_strategy_input_output_table(self):
        cases = (
            ("empty", [], {"50": 50, "70": 70, "100": 100, "adaptive": 100}),
            ("slow 0.25x20", [0.25] * 20,
             {"50": 50, "70": 70, "100": 100, "adaptive": 50}),
        )
        for label, history, expected in cases:
            for strategy in STRATEGIES:
                with self.subTest(case=label, strategy=strategy):
                    self.assertEqual(wait_ms(strategy, history), expected[strategy])


class G2AdaptiveWindowTests(unittest.TestCase):
    def test_exactly_ten_percent_waits_100(self):
        history = [1.0] * 2 + [0.0] * 18
        self.assertEqual(wait_ms("adaptive", history), 100)

    def test_above_ten_percent_waits_50(self):
        history = [1.0] * 2 + [0.125] + [0.0] * 17
        self.assertEqual(wait_ms("adaptive", history), 50)

    def test_appending_20_zeros_evicts_old_records(self):
        history = [1.0] * 2 + [0.125] + [0.0] * 17
        self.assertEqual(wait_ms("adaptive", history), 50)
        recovery = history + [0.0] * 20
        self.assertEqual(len(recovery), 40)
        self.assertEqual(wait_ms("adaptive", recovery), 100)

    def test_window_keeps_only_last_20_rounds(self):
        # All-time mean is 0.50 (> 0.10), but the last 20 rounds are all zero.
        self.assertEqual(wait_ms("adaptive", [1.0] * 20), 50)
        self.assertEqual(wait_ms("adaptive", [1.0] * 20 + [0.0] * 20), 100)


class G2DelayTableTests(unittest.TestCase):
    def test_fixed_seed_delay_table_for_mixed_repeats(self):
        expected = {
            (49, False): 62,
            (49, True): 71,
            (50, False): 43,
            (50, True): 66,
        }
        for _ in range(2):
            for (slot, backup), value in expected.items():
                with self.subTest(slot=slot, backup=backup):
                    self.assertEqual(
                        delay_ms(101, "mixed", slot, 82, backup), value
                    )


if __name__ == "__main__":
    unittest.main()