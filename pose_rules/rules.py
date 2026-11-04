"""R-PUNCH / R-KICK / R-PUSH. 각 규칙은 이벤트 강도(>=1 이면 모든 조건 충족)의 최댓값을 반환한다."""
import numpy as np

from .config import Config


def _max(x):
    return float(np.nanmax(x)) if np.isfinite(x).any() else 0.0


def strike(d, v, r, dt, cfg: Config):
    """접근(v>θv) → 최소 거리(d≤θd) → 이후 반응(r>θr). 창은 window_sec."""
    w = max(1, round(cfg.window_sec / dt))
    best = 0.0
    for i in range(len(d)):
        if not np.isfinite(d[i]):
            continue
        v_peak = _max(v[max(0, i - w + 1) : i + 1])
        r_peak = _max(r[i : i + w + 1])
        if v_peak <= 0 or r_peak <= 0:
            continue
        # CONTRACT: 강도 = min(v_peak/θv, θd/d, r_peak/θr). 1 이상이면 모든 조건 충족.
        best = max(best, min(v_peak / cfg.theta_v, cfg.theta_d / max(d[i], 1e-6), r_peak / cfg.theta_r))
    return best


def push(d_wrist, hip_a, hip_b, s, cfg: Config):
    """손목 근접을 push_frames 이상 유지 + B 골반이 A→B 방향으로 θp 이상 이동."""
    k = cfg.push_frames
    best = 0.0
    for i in range(len(d_wrist) - k + 1):
        win = d_wrist[i : i + k]
        if not np.isfinite(win).all() or not np.isfinite(hip_a[i]).all() or not np.isfinite(hip_b[[i, i + k - 1]]).all():
            continue
        direction = hip_b[i] - hip_a[i]
        norm = np.linalg.norm(direction)
        if norm == 0 or not np.isfinite(s[i]):
            continue
        p = float(np.dot(hip_b[i + k - 1] - hip_b[i], direction / norm)) / s[i]
        if p <= 0:
            continue
        # CONTRACT: 거리항은 구간 최대 거리(win.max)를 쓴다. RULE-BASED-ALGORITHM 문서는 평균 거리(d_mean)로 적었다.
        best = max(best, min(cfg.theta_d / max(win.max(), 1e-6), p / cfg.theta_p))
    return best
