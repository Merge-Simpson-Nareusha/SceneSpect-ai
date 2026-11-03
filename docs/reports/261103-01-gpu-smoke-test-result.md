# 261103-01 GPU 서버 스모크 테스트 결과

실행일: 2026-11-03 · 서버: `10.80.160.148:8888` 사용자 `teammergedgsw`, `shared/multimodal-fusion/` · 절차·환경: `docs/plans/261103-01-gpu-upload-plan.md` §7
입력: `data/1103test-folder/requirements-gpu.mp4` (16.65초, 956x720, H.264 + AAC) → 서버 `samples/videos/requirements-gpu.mp4`
실행: `CUDA_VISIBLE_DEVICES=0 python -m fusion.run … --ckpt models/r2plus1d18/best_randomsplit.pt` (Whisper medium CPU int8, 영상 R(2+1)D-18 CUDA)
산출: 서버 `outputs/smoke.json` (GPU), `outputs/smoke-cpu.json` (CPU 비교용)

## 1. 결과 요약
| 항목 | 값 |
|---|---|
| 종료 코드 | 0 (성공) |
| GPU VRAM 최대 | 1,108 MiB (한도 12 GB 이하) |
| 숏 수 / 분석 구간 / 이벤트 | 4 / 4 / 4 |
| 디코딩 실패 구간 | 0 |
| `evidence_status` | 전부 `audio_not_run` (YAMNet 미구현) |
| `threshold` | 0.5 (기본 고정값, 미검증) |
| CPU 실행과 GPU 실행 점수 | 동일 |

## 2. 숏별 결과
| shot | 구간(ms) | R(2+1)D-18 점수 | 이벤트 | 전사 구간(Whisper) | 영상 확인(사람이 4프레임 확인) |
|---|---|---:|---|---|---|
| S0001 | 0–972 | 0.629 | `physical_violence_candidate` | 없음 | 두 사람이 밀착해 몸싸움하는 장면 |
| S0002 | 972–5428 | 1.000 | `physical_violence_candidate` | 1462–2742 "어 시럽", 3042–4222 "어 시럽" | 두 사람이 붙잡고 엉킨 장면 |
| S0003 | 5428–6970 | 0.814 | `physical_violence_candidate` | 없음 | 두 사람이 떨어져 서 있고 한 명이 팔을 올린 장면 |
| S0004 | 6970–16653 | 0.971 | `physical_violence_candidate` | 없음 | 멀리서 몸싸움과 구경하는 사람들 |

## 3. 해석과 한계
- 영상은 밤거리 몸싸움으로 보이며 4개 숏 모두 후보로 올린 것은 방향이 맞다. 다만 **정답 라벨이 없어 정확도·재현율을 계산할 수 없다.** 단일 영상 1개의 관찰일 뿐 성능 근거가 아니다.
- S0003은 프레임상 직접 타격이 보이지 않는데도 0.814로 후보가 됐다. 숏 단위 점수는 숏 안에서 16프레임을 균등 추출하므로 직전·직후 장면의 영향이나 임계값 0.5의 낮음 가능성이 있다(`docs/261028-01-fusion-risks-and-open-items.md` 위험 1·4와 같은 계열).
- S0004는 9.7초로 길고 16프레임만 사용했다(위험 1).
- 체크포인트가 random split 기준이라 그룹 split 재학습 전에는 성능을 보증하지 않는다.
- Whisper 전사는 S0002의 짧은 발화 2건만 잡혔다. 한국어 정확도는 검증하지 않았다(원문 청취 확인 없음).
- 음향(YAMNet) 근거가 없어 `audio_supported` 판정은 아직 불가능하다.

## 4. 다음 단계
1. 정답 구간이 있는 영상으로 숏 분할·점수를 비교한다.
2. 그룹 split 재학습 후 체크포인트 교체, validation으로 threshold 선택.
3. YAMNet 구현 후 `audio_supported`/`visual_only` 구분 확인.
