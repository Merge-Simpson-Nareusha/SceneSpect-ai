"""
[File: utils.py]
Description: 실행 장치(CPU/GPU/MPS) 설정 및 HSV 색상 히스토그램 계산 등 공통 유틸리티 함수를 제공합니다.
"""

import cv2
import torch


def get_device():
    if torch.cuda.is_available():
        return torch.device("cuda")

    if (
        hasattr(torch.backends, "mps")
        and torch.backends.mps.is_available()
    ):
        return torch.device("mps")

    return torch.device("cpu")


def get_histogram(frame):
    hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)

    histogram = cv2.calcHist(
        [hsv],
        [0, 1],
        None,
        [32, 32],
        [0, 180, 0, 256]
    )

    cv2.normalize(
        histogram,
        histogram,
        alpha=1,
        norm_type=cv2.NORM_L1
    )

    return histogram