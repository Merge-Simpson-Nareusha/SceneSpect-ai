from pathlib import Path
from typing import Union

import torch
from torch.nn import functional as F
try:
    from torchvision.io import read_video
except ImportError:
    read_video = None


def preprocess_video(frames: torch.Tensor) -> torch.Tensor:
    """Convert uint8 THWC RGB frames to the Kinetics R(2+1)D input contract."""

    if frames.ndim != 4 or frames.shape[0] == 0 or frames.shape[-1] != 3 or frames.dtype != torch.uint8:
        raise ValueError("frames must be a nonempty THWC RGB uint8 tensor")

    # CONTRACT: 입력 프레임 수와 무관하게 16장으로 맞춘다(체크포인트가 16장으로 학습됨). 5초 초과 숏은 fusion/visual.py가 서브클립으로 나눠 넘긴다.
    indices = torch.linspace(0, frames.shape[0] - 1, 16, device=frames.device).long()
    clip = frames.index_select(0, indices).permute(0, 3, 1, 2).float().div_(255.0)
    # CONTRACT: resize 128x171 → center crop 112x112 → Kinetics mean/std 정규화.
    clip = F.interpolate(clip, size=(128, 171), mode="bilinear", align_corners=False)
    clip = clip[:, :, 8:120, 29:141]
    mean = clip.new_tensor((0.43216, 0.394666, 0.37645)).view(1, 3, 1, 1)
    std = clip.new_tensor((0.22803, 0.22145, 0.216989)).view(1, 3, 1, 1)
    return ((clip - mean) / std).permute(1, 0, 2, 3).contiguous()


def load_video_clip(path: Union[str, Path]) -> torch.Tensor:
    if read_video is not None:
        frames, _, _ = read_video(str(path), pts_unit="sec")
    else:
        import av

        with av.open(str(path)) as container:
            frames = torch.stack([
                torch.from_numpy(frame.to_ndarray(format="rgb24"))
                for frame in container.decode(video=0)
            ])
    return preprocess_video(frames)
