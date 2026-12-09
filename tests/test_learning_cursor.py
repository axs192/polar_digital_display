"""Unit tests for polar_digital_display.learning.learning_cursor (pure, no mocking)."""

import random
import unittest
from datetime import date

from polar_digital_display.learning.learning_cursor import (
    advance_for_new_day,
    clamp_index,
    learning_position_label,
    new_order,
    next_order,
    reconcile_order,
    select_learning_record,
)
from polar_digital_display.learning.learning_models import LearningRecord


def _record(record_id: str, date_set: str = "") -> LearningRecord:
    return LearningRecord(
        id=record_id, title=f"Record {record_id}", category="Test", date_set=date_set
    )


class ClampIndexTests(unittest.TestCase):
    def test_in_range_index_is_unchanged(self) -> None:
        self.assertEqual(clamp_index(2, 5), 2)

    def test_out_of_range_index_resets_to_zero(self) -> None:
        self.assertEqual(clamp_index(4, 2), 0)

    def test_zero_count_returns_zero(self) -> None:
        self.assertEqual(clamp_index(0, 0), 0)

    def test_negative_index_resets_to_zero(self) -> None:
        self.assertEqual(clamp_index(-1, 3), 0)


class NewOrderTests(unittest.TestCase):
    def test_covers_every_record_exactly_once(self) -> None:
        records = [_record("a"), _record("b"), _record("c")]
        order = new_order(records, rng=random.Random(0))
        self.assertEqual(sorted(order), ["a", "b", "c"])

    def test_empty_records_gives_empty_order(self) -> None:
        self.assertEqual(new_order([], rng=random.Random(0)), [])

    def test_is_shuffled_not_input_order(self) -> None:
        # Large enough that a stable/no-op "shuffle" would be a coincidence.
        records = [_record(str(i)) for i in range(20)]
        order = new_order(records, rng=random.Random(1))
        self.assertNotEqual(order, [r.id for r in records])
        self.assertEqual(sorted(order), sorted(r.id for r in records))


class ReconcileOrderTests(unittest.TestCase):
    def test_no_records_clears_order(self) -> None:
        self.assertEqual(reconcile_order(["a"], 0, []), ([], 0))

    def test_empty_order_generates_a_fresh_one(self) -> None:
        records = [_record("a"), _record("b")]
        order, index = reconcile_order([], 0, records, rng=random.Random(0))
        self.assertEqual(sorted(order), ["a", "b"])
        self.assertEqual(index, 0)

    def test_matching_order_is_left_untouched(self) -> None:
        records = [_record("a"), _record("b"), _record("c")]
        order, index = reconcile_order(["c", "a", "b"], 1, records)
        self.assertEqual(order, ["c", "a", "b"])
        self.assertEqual(index, 1)

    def test_changed_record_set_reshuffles_and_resets_index(self) -> None:
        records = [_record("a"), _record("b"), _record("new")]
        order, index = reconcile_order(["a", "b", "old"], 2, records, rng=random.Random(0))
        self.assertEqual(sorted(order), ["a", "b", "new"])
        self.assertEqual(index, 0)

    def test_out_of_range_index_clamps_when_order_is_kept(self) -> None:
        records = [_record("a"), _record("b")]
        order, index = reconcile_order(["a", "b"], 99, records)
        self.assertEqual(order, ["a", "b"])
        self.assertEqual(index, 0)


class NextOrderTests(unittest.TestCase):
    def test_advances_within_the_same_cycle(self) -> None:
        records = [_record("a"), _record("b"), _record("c")]
        order, index = next_order(["a", "b", "c"], 0, records)
        self.assertEqual(order, ["a", "b", "c"])
        self.assertEqual(index, 1)

    def test_reshuffles_once_the_cycle_completes(self) -> None:
        records = [_record("a"), _record("b"), _record("c")]
        order, index = next_order(["a", "b", "c"], 2, records, rng=random.Random(0))
        self.assertEqual(sorted(order), ["a", "b", "c"])
        self.assertEqual(index, 0)

    def test_every_record_is_visited_exactly_once_per_cycle(self) -> None:
        records = [_record(str(i)) for i in range(10)]
        rng = random.Random(42)
        order, index = reconcile_order([], 0, records, rng)
        seen: list[str] = []
        for _ in range(len(records)):
            seen.append(order[index])
            order, index = next_order(order, index, records, rng)
        self.assertEqual(sorted(seen), sorted(r.id for r in records))
        # Completing the cycle reshuffled back to a (new) index 0.
        self.assertEqual(index, 0)

    def test_zero_records_stays_empty(self) -> None:
        self.assertEqual(next_order([], 0, []), ([], 0))

    def test_single_record_stays_at_zero_every_press(self) -> None:
        records = [_record("a")]
        order, index = next_order(["a"], 0, records, rng=random.Random(0))
        self.assertEqual(order, ["a"])
        self.assertEqual(index, 0)


class SelectLearningRecordTests(unittest.TestCase):
    def test_selects_by_order_position(self) -> None:
        records = [_record("a"), _record("b"), _record("c")]
        picked = select_learning_record(records, ["c", "a", "b"], 0)
        assert picked is not None
        self.assertEqual(picked.id, "c")

    def test_empty_records_returns_none(self) -> None:
        self.assertIsNone(select_learning_record([], [], 0))

    def test_empty_order_returns_none(self) -> None:
        records = [_record("a")]
        self.assertIsNone(select_learning_record(records, [], 0))

    def test_out_of_range_index_clamps_rather_than_raising(self) -> None:
        records = [_record("a"), _record("b")]
        picked = select_learning_record(records, ["a", "b"], 99)
        assert picked is not None
        self.assertEqual(picked.id, "a")


class AdvanceForNewDayTests(unittest.TestCase):
    def test_first_ever_run_does_not_advance(self) -> None:
        records = [_record("a"), _record("b"), _record("c")]
        order, index, last_advanced = advance_for_new_day(
            ["a", "b", "c"], 0, records, None, date(2026, 9, 13)
        )
        self.assertEqual(order, ["a", "b", "c"])
        self.assertEqual(index, 0)
        self.assertEqual(last_advanced, date(2026, 9, 13))

    def test_same_day_does_not_advance(self) -> None:
        records = [_record("a"), _record("b"), _record("c")]
        order, index, last_advanced = advance_for_new_day(
            ["a", "b", "c"], 0, records, date(2026, 9, 13), date(2026, 9, 13)
        )
        self.assertEqual(order, ["a", "b", "c"])
        self.assertEqual(index, 0)
        self.assertEqual(last_advanced, date(2026, 9, 13))

    def test_new_day_advances_by_one(self) -> None:
        records = [_record("a"), _record("b"), _record("c")]
        order, index, last_advanced = advance_for_new_day(
            ["a", "b", "c"], 0, records, date(2026, 9, 12), date(2026, 9, 13)
        )
        self.assertEqual(order, ["a", "b", "c"])
        self.assertEqual(index, 1)
        self.assertEqual(last_advanced, date(2026, 9, 13))

    def test_new_day_reshuffles_once_the_cycle_completes(self) -> None:
        records = [_record("a"), _record("b"), _record("c")]
        order, index, last_advanced = advance_for_new_day(
            ["a", "b", "c"], 2, records, date(2026, 9, 12), date(2026, 9, 13), rng=random.Random(0)
        )
        self.assertEqual(sorted(order), ["a", "b", "c"])
        self.assertEqual(index, 0)
        self.assertEqual(last_advanced, date(2026, 9, 13))

    def test_zero_records_stays_empty(self) -> None:
        order, index, last_advanced = advance_for_new_day(
            [], 0, [], date(2026, 9, 12), date(2026, 9, 13)
        )
        self.assertEqual(order, [])
        self.assertEqual(index, 0)
        self.assertEqual(last_advanced, date(2026, 9, 13))


class LearningPositionLabelTests(unittest.TestCase):
    def test_formats_one_indexed_position(self) -> None:
        self.assertEqual(learning_position_label(0, 3), "Record 1 of 3")
        self.assertEqual(learning_position_label(2, 3), "Record 3 of 3")

    def test_zero_count_is_empty(self) -> None:
        self.assertEqual(learning_position_label(0, 0), "")

    def test_out_of_range_index_clamps(self) -> None:
        self.assertEqual(learning_position_label(99, 2), "Record 1 of 2")


if __name__ == "__main__":
    unittest.main()
