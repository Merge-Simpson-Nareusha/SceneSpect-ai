"""한 쌍(공격자 A, 타깃 B)의 프레임별 특징. 프레임 = {track_id: (17,3) ndarray [x, y, conf]}."""
import numpy as np

NOSE, SH_L, SH_R, WR_L, WR_R, HIP_L, HIP_R, AN_L, AN_R = 0, 5, 6, 9, 10, 11, 12, 15, 16
# CONTRACT: 거리·속도는 타깃 어깨 폭(S_B) 단위로 정규화한다. 무효 프레임은 nan.
B_TARGETS = (NOSE, SH_L, SH_R, HIP_L, HIP_R)  # 타깃의 머리·어깨·골반
WRISTS, ANKLES = (WR_L, WR_R), (AN_L, AN_R)


def _pts(kp, idx, conf):
    return [kp[i, :2] for i in idx if kp[i, 2] >= conf]


def _center(kp, a, b, conf):
    if kp[a, 2] < conf or kp[b, 2] < conf:
        return None
    return (kp[a, :2] + kp[b, :2]) / 2


def _min_dist(src, dst):
    return min((np.linalg.norm(s - d) for s in src for d in dst), default=np.nan)


def pair_series(frames, a, b, dt, conf):
    """반환: dict of arrays (길이 = 프레임 수, 무효는 nan)
    d_wrist, d_ankle: A 관절→B 상체 최소거리 / S_B
    v_wrist, v_ankle: 접근 속도 (양수=접근)
    r: B 골반 이동 속도 (신체크기/초, i→i+1)
    hip_a, hip_b: 골반 중심 (nan 가능), s: 어깨 폭
    """
    n = len(frames)
    nan = np.full(n, np.nan)
    out = {k: nan.copy() for k in ("d_wrist", "d_ankle", "s")}
    out["hip_a"], out["hip_b"] = np.full((n, 2), np.nan), np.full((n, 2), np.nan)
    for i, f in enumerate(frames):
        if a not in f or b not in f:
            continue
        ka, kb = f[a], f[b]
        if kb[SH_L, 2] < conf or kb[SH_R, 2] < conf:
            continue
        s = np.linalg.norm(kb[SH_L, :2] - kb[SH_R, :2])
        if s <= 0:
            continue
        dst = _pts(kb, B_TARGETS, conf)
        out["s"][i] = s
        out["d_wrist"][i] = _min_dist(_pts(ka, WRISTS, conf), dst) / s
        out["d_ankle"][i] = _min_dist(_pts(ka, ANKLES, conf), dst) / s
        for key, k in (("hip_a", ka), ("hip_b", kb)):
            c = _center(k, HIP_L, HIP_R, conf)
            if c is not None:
                out[key][i] = c
    for name in ("wrist", "ankle"):
        d = out[f"d_{name}"]
        v = nan.copy()
        v[1:] = (d[:-1] - d[1:]) / dt
        out[f"v_{name}"] = v
    r = nan.copy()
    r[:-1] = np.linalg.norm(out["hip_b"][1:] - out["hip_b"][:-1], axis=1) / (out["s"][:-1] * dt)
    out["r"] = r
    return out
