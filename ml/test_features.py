from copy import deepcopy
import unittest

from build_features import FEATURES, assign_splits, feature_rows, model_input


class HistoryFeatureTests(unittest.TestCase):
    def setUp(self):
        # overlapping rentals make placement order different from available history
        self.tables = {
            "packages": [{"package_id": "P1", "category": "Movie night"}],
            "equipment_types": [{"equipment_type_id": "T1", "equipment_code": "light"},
                                {"equipment_type_id": "T2", "equipment_code": "microphone"}],
            "bookings": [], "booking_addon_offers": [], "booking_addon_choices": [],
        }
        for booking_id, placed, completed in [("R1", "2026-01-01T10:00:00+08:00", "2026-01-05T18:00:00+08:00"),
                                               ("R2", "2026-01-03T10:00:00+08:00", "2026-01-08T18:00:00+08:00"),
                                               ("R3", "2026-01-06T10:00:00+08:00", "2026-01-09T18:00:00+08:00")]:
            self.tables["bookings"].append({
                "booking_id": booking_id, "customer_id": "C1", "package_id": "P1", "placed_at": placed,
                "completed_at": completed, "start_date": placed[:10], "end_date": completed[:10], "status": "Completed",
            })
            for addon_id, type_id in [("A1", "T1"), ("A2", "T2")]:
                self.tables["booking_addon_offers"].append({
                    "booking_id": booking_id, "addon_id": addon_id, "equipment_type_id": type_id, "daily_price": "8.00",
                })
        self.tables["booking_addon_choices"] = [{"booking_id": "R1", "addon_id": "A1"},
                                                {"booking_id": "R2", "addon_id": "A2"}]

    def test_earlier_placement_is_not_enough_for_history(self):
        # the second rental is too early to know the first rental's final choices
        rows = feature_rows(self.tables)
        second = [row for row in rows if row["booking_id"] == "R2"]
        third = [row for row in rows if row["booking_id"] == "R3"]
        self.assertTrue(all(row["prior_completed_rentals"] == 0 for row in second))
        self.assertTrue(all(row["prior_completed_rentals"] == 1 for row in third))
        self.assertEqual([row["prior_type_added_count"] for row in third], [1, 0])
        self.assertEqual([row["baseline_score"] for row in third], [0.4, 0.2])

    def test_completion_at_exact_decision_time_is_not_history(self):
        # the history rule is strictly before the decision, not before or equal
        self.tables["bookings"][2]["placed_at"] = self.tables["bookings"][1]["completed_at"]
        rows = [row for row in feature_rows(self.tables) if row["booking_id"] == "R3"]
        self.assertTrue(all(row["prior_completed_rentals"] == 1 for row in rows))

    def test_current_choice_changes_label_but_not_current_inputs(self):
        # current selection is the target and cannot help predict itself
        before = feature_rows(self.tables)
        self.tables["booking_addon_choices"].append({"booking_id": "R2", "addon_id": "A1"})
        after = feature_rows(self.tables)
        before = [row for row in before if row["booking_id"] == "R2"]
        after = [row for row in after if row["booking_id"] == "R2"]
        self.assertEqual([model_input(row) for row in before], [model_input(row) for row in after])
        self.assertEqual([row["baseline_score"] for row in before], [row["baseline_score"] for row in after])
        self.assertNotEqual([row["added"] for row in before], [row["added"] for row in after])

    def test_future_choices_cannot_change_past_inputs_or_baseline(self):
        # editing later outcomes must leave every earlier recommendation unchanged
        before = feature_rows(self.tables)
        changed = deepcopy(self.tables)
        changed["booking_addon_choices"].append({"booking_id": "R3", "addon_id": "A1"})
        after = feature_rows(changed)
        self.assertEqual([row for row in before if row["booking_id"] != "R3"],
                         [row for row in after if row["booking_id"] != "R3"])

    def test_incomplete_and_cancelled_rentals_cannot_contribute(self):
        # only completed records with observed choices can become historical examples
        for status in ["Cancelled", "Confirmed", "Collected"]:
            with self.subTest(status=status):
                changed = deepcopy(self.tables)
                changed["bookings"][0]["status"] = status
                changed["bookings"][0]["completed_at"] = ""
                rows = feature_rows(changed)
                self.assertFalse(any(row["booking_id"] == "R1" for row in rows))
                self.assertTrue(all(row["prior_completed_rentals"] == 0 for row in rows))

    def test_training_purges_labels_not_known_at_boundary(self):
        # the first booking is trainable, the overlapping one is purged and the later one is test
        rows = assign_splits(feature_rows(self.tables), "2026-01-06T10:00:00+08:00")
        splits = {row["booking_id"]: row["split"] for row in rows}
        self.assertEqual(splits, {"R1": "train", "R2": "purged", "R3": "test"})
        for booking_id in splits:
            self.assertEqual(len({row["split"] for row in rows if row["booking_id"] == booking_id}), 1)

    def test_model_inputs_exclude_audit_and_target_columns(self):
        # ids, totals, timestamps and labels never reach the estimator
        row = feature_rows(self.tables)[0]
        row.update({"total": "999.00", "private_preferences": "must not be used", "added": 1})
        inputs = model_input(row)
        self.assertEqual(set(inputs), set(FEATURES))
        self.assertTrue(all(isinstance(value, (str, float)) for value in inputs.values()))


if __name__ == "__main__":
    unittest.main()
