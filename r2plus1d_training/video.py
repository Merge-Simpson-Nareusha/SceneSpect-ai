from pathlib import Path
from typing import Union

import torch
from torch.nn import functional as F
from torchvision.io import read_video


def preprocess_video(frames: torch.Tensor) -> torch.Tensor:
    """Convert uint8 THWC RGB frames to the Kinetics R(2+1)D input contract."""

    if frames.ndim != 4 or frames.shape[0] == 0 or frames.shape[-1] != 3 or frames.dtype != torch.uint8:
        raise ValueError("frames must be a nonempty THWC RGB uint8 tensor")

    indices = torch.linspace(0, frames.shape[0] - 1, 16, device=frames.device).long()
    clip = frames.index_select(0, indices).permute(0, 3, 1, 2).float().div_(255.0)
    clip = F.interpolate(clip, size=(128, 171), mode="bilinear", align_corners=False)
    clip = clip[:, :, 8:120, 29:141]
    mean = clip.new_tensor((0.43216, 0.394666, 0.37645)).view(1, 3, 1, 1)
    std = clip.new_tensor((0.22803, 0.22145, 0.216989)).view(1, 3, 1, 1)
    return ((clip - mean) / std).permute(1, 0, 2, 3).contiguous()


def load_video_clip(path: Union[str, Path]) -> torch.Tensor:
    frames, _, _ = read_video(str(path), pts_unit="sec")
    return preprocess_video(frames)
