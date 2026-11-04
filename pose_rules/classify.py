"""클립 점수 = 모든 (A,B) 순서쌍 × 규칙의 이벤트 강도 최댓값."""
from itertools import permutations

from .config import Config
from .features import pair_series
from .rules import push, strike


def score_clip(frames, dt, cfg: Config = Config()):
    """frames: [{track_id: (17,3) ndarray}], dt: 프레임 간격(초). 반환: (score, {규칙: 강도})."""
    ids = {i for f in frames for i in f}
    best = {"punch": 0.0, "kick": 0.0, "push": 0.0}
    for a, b in permutations(ids, 2):
        p = pair_series(frames, a, b, dt, cfg.kp_conf)
        best["punch"] = max(best["punch"], strike(p["d_wrist"], p["v_wrist"], p["r"], dt, cfg))
        best["kick"] = max(best["kick"], strike(p["d_ankle"], p["v_ankle"], p["r"], dt, cfg))
        best["push"] = max(best["push"], push(p["d_wrist"], p["hip_a"], p["hip_b"], p["s"], cfg))
    return max(best.values()), best


def predict(score, cfg: Config = Config()):
    # ASSUMPTION: tau=1.0은 탐색 격자에 없는 기본값이다 (강도 1 이상 = 모든 조건 충족).
    return int(score >= cfg.tau)  # 1=violent, 0=non_violent
