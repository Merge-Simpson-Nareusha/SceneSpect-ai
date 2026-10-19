from pathlib import Path
import sys
import unittest

import torch


TRAINING_ROOT = Path(__file__).parents[1] / "r2plus1d_training"
sys.path.insert(0, str(TRAINING_ROOT.parent))

from r2plus1d_training.model import ACTION_LABELS, build_model  # noqa: E402


class TestR2Plus1DTraining(unittest.TestCase):
    def test_default_model_is_action_only_binary_classifier(self):
        model = build_model(pretrained=False)

        self.assertEqual(ACTION_LABELS, ("non_violent", "violent"))
        self.assertEqual(model.fc.out_features, len(ACTION_LABELS))
        self.assertFalse(hasattr(model, "weapon_head"))
        self.assertFalse(hasattr(model, "object_head"))

    def test_model_accepts_video_clip_in_tchw_batch_format(self):
        model = build_model(pretrained=False).eval()
        clip = torch.zeros(1, 3, 16, 112, 112)

        with torch.inference_mode():
            output = model(clip)

        self.assertEqual(tuple(output.shape), (1, 2))

    def test_weapon_related_labels_are_rejected(self):
        for label in ("weapon", "firearm", "knife", "shooting", "stabbing"):
            with self.subTest(label=label):
                with self.assertRaisesRegex(ValueError, "weapon-related"):
                    build_model(labels=("non_violent", label), pretrained=False)


if __name__ == "__main__":
    unittest.main()
