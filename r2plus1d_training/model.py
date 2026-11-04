from __future__ import annotations

from collections.abc import Sequence

from torch import nn
from torchvision.models.video import r2plus1d_18

try:
    from torchvision.models.video import R2Plus1D_18_Weights
except ImportError:  # torchvision < 0.13
    R2Plus1D_18_Weights = None


ACTION_LABELS = ("non_violent", "violent")
# CONSTRAINT: 이 모델은 행동(violent/non_violent)만 다룬다. 무기 라벨은 범위 밖이라 거부한다.
_WEAPON_TERMS = ("weapon", "firearm", "knife", "gun", "shoot", "stab")


def _validate_action_labels(labels: Sequence[str]) -> tuple[str, ...]:
    normalized = tuple(label.strip().lower() for label in labels)
    if len(normalized) < 2:
        raise ValueError("R(2+1)D-18 needs at least two action labels")
    if any(not label for label in normalized):
        raise ValueError("R(2+1)D-18 action labels cannot be empty")
    if any(term in label for label in normalized for term in _WEAPON_TERMS):
        raise ValueError("weapon-related labels are outside the R(2+1)D-18 model scope")
    return normalized


def build_model(
    *,
    labels: Sequence[str] = ACTION_LABELS,
    pretrained: bool = True,
) -> nn.Module:
    """Build the dedicated action-only R(2+1)D-18 classifier.

    The model exposes one classifier head for temporal action labels. Set
    ``pretrained=False`` for offline tests or smoke runs.
    """

    action_labels = _validate_action_labels(labels)
    if R2Plus1D_18_Weights is None:
        model = r2plus1d_18(pretrained=pretrained)
    else:
        weights = R2Plus1D_18_Weights.KINETICS400_V1 if pretrained else None
        model = r2plus1d_18(weights=weights)
    model.fc = nn.Linear(model.fc.in_features, len(action_labels))
    return model
