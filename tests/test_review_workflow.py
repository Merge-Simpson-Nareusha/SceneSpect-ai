import importlib.util
import unittest
from pathlib import Path

import fiftyone as fo


MODULE_PATH = (
    Path(__file__).parents[1]
    / "261019-02-violence-dataset"
    / "visualization"
    / "review_workflow.py"
)
SPEC = importlib.util.spec_from_file_location("review_workflow", MODULE_PATH)
review_workflow = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(review_workflow)

LAUNCH_PATH = MODULE_PATH.with_name("launch_fiftyone.py")
LAUNCH_SPEC = importlib.util.spec_from_file_location("launch_fiftyone", LAUNCH_PATH)
launch_fiftyone = importlib.util.module_from_spec(LAUNCH_SPEC)
LAUNCH_SPEC.loader.exec_module(launch_fiftyone)


class ReviewWorkflowTests(unittest.TestCase):
    def test_review_fields_create_a_valid_active_annotation_schema(self):
        name = "violence_review_schema_test"
        if fo.dataset_exists(name):
            fo.delete_dataset(name)
        dataset = fo.Dataset(name)
        try:
            dataset.add_sample(
                fo.Sample(
                    filepath="/tmp/schema-test.mp4",
                    review_status="ai_provisional",
                    source_video_id="0mJV2BFUrvc",
                )
            )

            launch_fiftyone.configure_review_fields(dataset)

            self.assertIn("ground_truth", dataset.active_label_schemas)
            self.assertEqual(dataset.first().ground_truth.label, "unreviewed")
            self.assertEqual(
                dataset.label_schemas["ground_truth"]["classes"],
                ["violent", "non_violent", "uncertain", "excluded", "unreviewed"],
            )
        finally:
            fo.delete_dataset(name)

    def test_export_keeps_only_human_confirmed_binary_labels(self):
        candidates = [
            {"clip_id": "same", "label": 0, "file_path": "same.mp4"},
            {"clip_id": "changed", "label": 0, "file_path": "changed.mp4"},
            {"clip_id": "unclear", "label": 1, "file_path": "unclear.mp4"},
            {"clip_id": "explicit-pending", "label": 0, "file_path": "explicit.mp4"},
            {"clip_id": "pending", "label": 1, "file_path": "pending.mp4"},
        ]
        reviews = {
            "same": {"ground_truth": "non_violent"},
            "changed": {
                "ground_truth": "violent",
                "quality_flags": ["low_resolution"],
                "review_note": "타격 확인",
            },
            "unclear": {"ground_truth": "uncertain"},
            "explicit-pending": {"ground_truth": "unreviewed"},
        }

        exported, skipped = review_workflow.build_reviewed_manifest(
            candidates,
            reviews,
            reviewer="human-reviewer",
            reviewed_at="2026-10-19T12:00:00+00:00",
        )

        self.assertEqual([row["clip_id"] for row in exported], ["same", "changed"])
        self.assertEqual(exported[0]["label"], 0)
        self.assertEqual(exported[0]["review_status"], "approved")
        self.assertEqual(exported[1]["label"], 1)
        self.assertEqual(exported[1]["review_status"], "corrected")
        self.assertEqual(exported[1]["candidate_label"], 0)
        self.assertEqual(exported[1]["quality_flags"], ["low_resolution"])
        self.assertEqual(exported[1]["reviewer"], "human-reviewer")
        self.assertEqual(skipped, {"uncertain": 1, "unreviewed": 2, "excluded": 0})

    def test_export_rejects_unknown_ground_truth(self):
        with self.assertRaisesRegex(ValueError, "unknown ground_truth"):
            review_workflow.build_reviewed_manifest(
                [{"clip_id": "bad", "label": 0}],
                {"bad": {"ground_truth": "maybe"}},
                reviewer="human-reviewer",
                reviewed_at="2026-10-19T12:00:00+00:00",
            )


if __name__ == "__main__":
    unittest.main()
