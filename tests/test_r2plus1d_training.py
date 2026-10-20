from pathlib import Path
import sys
import unittest
from unittest.mock import patch

import torch


TRAINING_ROOT = Path(__file__).parents[1] / "r2plus1d_training"
sys.path.insert(0, str(TRAINING_ROOT.parent))

from r2plus1d_training.model import ACTION_LABELS, build_model  # noqa: E402
from r2plus1d_training.video import preprocess_video  # noqa: E402


class TestR2Plus1DTraining(unittest.TestCase):
    def test_default_model_is_action_only_binary_classifier(self):
        model = build_model(pretrained=False)

        self.assertEqual(ACTION_LABELS, ("non_violent", "violent"))
        self.assertEqual(model.fc.out_features, len(ACTION_LABELS))
        self.assertFalse(hasattr(model, "weapon_head"))
        self.assertFalse(hasattr(model, "object_head"))

    def test_model_accepts_confirmed_video_input_contract(self):
        model = build_model(pretrained=False).eval()
        clip = torch.zeros(1, 3, 16, 112, 112)

        with torch.inference_mode():
            output = model(clip)

        self.assertEqual(tuple(output.shape), (1, 2))

    def test_pretrained_model_uses_legacy_torchvision_flag_when_weights_enum_is_unavailable(self):
        from r2plus1d_training import model as model_module

        stub = torch.nn.Module()
        stub.fc = torch.nn.Linear(4, 400)
        with patch.object(model_module, "R2Plus1D_18_Weights", None), patch.object(
            model_module, "r2plus1d_18", return_value=stub
        ) as factory:
            model_module.build_model(pretrained=True)

        factory.assert_called_once_with(pretrained=True)

    def test_video_transform_returns_uniformly_sampled_kinetics_clip(self):
        frames = torch.arange(20, dtype=torch.uint8).view(20, 1, 1, 1).expand(20, 128, 171, 3).contiguous()

        clip = preprocess_video(frames)

        self.assertEqual(tuple(clip.shape), (3, 16, 112, 112))
        mean = clip.new_tensor((0.43216, 0.394666, 0.37645)).view(3, 1)
        std = clip.new_tensor((0.22803, 0.22145, 0.216989)).view(3, 1)
        sampled = torch.linspace(0, 19, 16).long().to(clip.device).float() / 255
        expected = (sampled.unsqueeze(0) - mean) / std
        self.assertTrue(torch.allclose(clip[:, :, 56, 56], expected, atol=1e-5, rtol=0))

    def test_video_transform_rejects_invalid_frame_layout(self):
        with self.assertRaisesRegex(ValueError, "THWC RGB"):
            preprocess_video(torch.zeros(16, 128, 171, 1, dtype=torch.uint8))

    def test_weapon_related_labels_are_rejected(self):
        for label in ("weapon", "firearm", "knife", "shooting", "stabbing"):
            with self.subTest(label=label):
                with self.assertRaisesRegex(ValueError, "weapon-related"):
                    build_model(labels=("non_violent", label), pretrained=False)


if __name__ == "__main__":
    unittest.main()
