from dataclasses import dataclass


@dataclass(frozen=True)
class Config:
    # 초기값은 모두 AI 가정(미확정). 설계 문서 §3 참고.
    kp_conf: float = 0.5  # 관절 사용 최소 신뢰도
    theta_d: float = 0.6  # 접촉 거리 (어깨 폭 단위)
    theta_v: float = 1.5  # 접근 속도 (어깨 폭/초)
    theta_r: float = 0.8  # 타깃 반응 속도
    theta_p: float = 0.3  # 밀침 이동량 (어깨 폭 단위)
    window_sec: float = 0.5  # 접근→접촉→반응 허용 시간
    push_frames: int = 3  # 밀침 근접 유지 최소 프레임
    tau: float = 1.0  # 클립 판정 점수 임계
    target_fps: float = 10.0  # 분석 fps
