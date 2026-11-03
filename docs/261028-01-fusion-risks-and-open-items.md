# 261028-01 통합 코드 위험·검증 필요·미결정 사항

기준일: 2026-10-28 · 대상: main의 `fusion/`, `shot_split/`, `speech/`, `audio_events/`

## 전제
- main에는 `fusion/`이 없었다. 폐기 대상 worktree(`Merge-simpson-fusion`, `feature/261027-03-multimodal-fusion`)의 코드를 읽어 직접 복사한 뒤 숏 단위 분석으로 수정했다(병합 아님).
- 요청에 있던 문서 경로 `Merge-simpson-fusion/docs/plans/261027-03-multimodal-fusion-flow/`는 해당 worktree에 없었고, `Merge-simpson/docs/plans/261027-03-multimodal-fusion-flow/`에서 읽었다.

## 위험 (코드로 확인됨)
1. **프레임 샘플링이 숏 길이에 비례하지 않음** — `fusion/visual.py`는 구간 길이와 무관하게 16프레임만 균등 추출한다. R(2+1)D-18은 RWF-2000(5초 클립)으로 학습했으므로, 수십 초 숏은 프레임 간격이 크게 벌어져 학습 분포와 달라진다. 짧은 숏(예: 0.3초)은 같은 프레임이 반복 추출된다.
2. **긴 숏의 짧은 폭력 장면 희석** — 숏 전체에 점수 1개라 폭력이 일부 구간에만 있으면 점수가 낮아질 수 있다. 고정 윈도우가 이 문제를 완화했으나 제거됨.
3. **숏 분할 오류가 그대로 전파** — 컷 누락 시 서로 다른 장면이 한 숏으로 묶이고, 오탐 시 폭력 장면이 쪼개진다. 숏 분할 성능은 미검증(코드 주석 기준).
4. **임계값 0.5는 근거 없는 기본값** — validation으로 정해지지 않았고 이번 변경에서도 유지했다. 숏 길이 분포가 바뀌었으므로 점수 분포도 달라질 수 있다.
5. **디코딩 실패 숏은 조용히 제외** — `score=None`은 `decode_failed_windows`에 기록되지만 이벤트는 만들어지지 않는다.
6. **복사된 외부 코드** — `speech/`, `shot_split/`는 다른 브랜치에서 가져온 코드이며 이번 작업에서 로직을 검토·수정하지 않았다. `shot_split/main.py`·`evaluator.py` 등은 `fusion`이 쓰지 않는다.

## 검증이 필요한 항목 (실행하지 못함)
- 실제 영상 + 체크포인트로 `python -m fusion.run` 엔드투엔드 실행 (torch/cv2/transformers 포함 환경 필요, 이번 작업에서는 순수 로직 테스트만 실행).
- 5초 초과 숏과 1초 미만 숏에서 점수 분포가 5초 분할 대비 어떻게 달라지는지.
- `shot_split.api.detect`의 컷 정확도 (정답 컷 라벨이 있는 영상으로).
- 숏 경계 안 보장: `_read_frames`의 마지막 프레임 인덱스는 `int(end_ms/1000*fps)-1`로 숏 끝을 넘지 않음을 수식으로만 확인, 실제 영상 미확인(fps 반올림 오차 가능).

## 근거 부족·미결정
- 긴 숏 처리 방식(상한 도입, 프레임 수 증가, 다중 샘플 평균)은 결정되지 않았다. 사용자 결정: 숏 전체를 그대로 사용.
- 임계값 확정 방법, YAMNet 구현(현재 `AVAILABLE=False` → `audio_not_run`), R-VERBAL 위협 발화 규칙(사용자 수정 중), Whisper 모델(medium vs large-v3-turbo).
- GPU 공유 폴더(JupyterHub) 업로드 구조.
