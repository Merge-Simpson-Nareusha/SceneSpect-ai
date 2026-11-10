import tempfile
import unittest
from pathlib import Path
from unittest import mock

import cv2
import numpy as np
import torch
from torch import nn

from r2plus1d_eval import (
    binary_metrics,
    build_input_manifest,
    choose_threshold_for_recall,
    discover_rwf_samples,
    evaluate,
    parse_args,
)


class DummyModel(nn.Module):
    def forward(self, batch):
        return torch.tensor([[0.0, 1.0]] * batch.shape[0])


class R2Plus1DEvalTests(unittest.TestCase):
    def test_binary_metrics_reports_per_class_and_ranking_metrics(self):
        metrics = binary_metrics(
            labels=[0, 0, 1, 1],
            scores=[0.1, 0.8, 0.7, 0.2],
            threshold=0.5,
        )

        self.assertEqual(metrics["count"], 4)
        self.assertEqual(metrics["confusion_matrix"], [[1, 1], [1, 1]])
        self.assertEqual(metrics["accuracy"], 0.5)
        self.assertEqual(metrics["per_class"]["violent"]["recall"], 0.5)
        self.assertAlmostEqual(metrics["auroc"], 0.5)

    def test_threshold_selection_prioritizes_recall_then_precision(self):
        threshold = choose_threshold_for_recall(
            labels=[1, 1, 1, 0, 0],
            scores=[0.9, 0.8, 0.4, 0.7, 0.1],
            min_recall=0.9,
        )

        self.assertEqual(threshold, 0.4)

    def test_rwf_samples_manifest_keeps_split_label_and_hash(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            clip = root / "test" / "Fight" / "sample.avi"
            clip.parent.mkdir(parents=True)
            clip.write_bytes(b"clip")

            samples = discover_rwf_samples(root, "test")
            manifest = build_input_manifest(samples)

            self.assertEqual(samples, [{"path": str(clip), "label": 1, "label_name": "violent", "split": "test"}])
            self.assertEqual(manifest[0]["sha256"], "67905ad3cc2dd52b1f5f6a6d2814de0396618b29b4238b9af5207aeb69936e6d")

    def test_rwf_nonfight_directory_is_nonviolent(self):
        with tempfile.TemporaryDirectory() as tmp:
            clip = Path(tmp) / "val" / "Val_NonFight" / "sample.avi"
            clip.parent.mkdir(parents=True)
            clip.write_bytes(b"clip")

            samples = discover_rwf_samples(Path(tmp), "val")

            self.assertEqual(samples[0]["label"], 0)
            self.assertEqual(samples[0]["label_name"], "non-violent")

    def test_evaluate_decodes_clips_and_returns_predictions_and_runtime(self):
        with tempfile.TemporaryDirectory() as tmp:
            clip = Path(tmp) / "test" / "Fight" / "sample.avi"
            clip.parent.mkdir(parents=True)
            writer = cv2.VideoWriter(
                str(clip),
                cv2.VideoWriter_fourcc(*"MJPG"),
                10.0,
                (32, 32),
            )
            if not writer.isOpened():
                self.skipTest("OpenCV MJPG writer is unavailable")
            for value in range(40):
                writer.write((value * 5 % 255) * np.ones((32, 32, 3), dtype="uint8"))
            writer.release()

            samples = discover_rwf_samples(Path(tmp), "test")
            predictions, metrics, runtime = evaluate(
                DummyModel(), samples, torch.device("cpu"), batch_size=1
            )

            self.assertEqual(len(predictions), 1)
            self.assertEqual(predictions[0]["prediction_name"], "violent")
            self.assertEqual(metrics["count"], 1)
            self.assertEqual(runtime["sample_count"], 1)

    def test_calibration_root_requires_explicit_split(self):
        base = ["--dataset-root", "d", "--checkpoint", "c.pt"]
        with mock.patch("sys.argv", ["x", *base, "--calibration-root", "cal"]), self.assertRaises(SystemExit):
            parse_args()
        with mock.patch("sys.argv", ["x", *base, "--calibration-root", "cal", "--calibration-split", "val"]):
            self.assertEqual(parse_args().calibration_split, "val")
        with mock.patch("sys.argv", ["x", *base]):
            self.assertIsNone(parse_args().calibration_split)


if __name__ == "__main__":
    unittest.main()
