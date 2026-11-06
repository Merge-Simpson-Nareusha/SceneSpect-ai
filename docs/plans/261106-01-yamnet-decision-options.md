# YAMNet 음향 경로 미결 항목 결정안 (2026-11-06)

> 갱신: E4 클래스는 5개(Shout, Yell, Screaming, Slap, Slam)로 사용자 확정, D6은 E4와 합쳐 "숏 안 패치 1개 이상"으로 재정의. 상세는 `docs/handoff/261106-02-yamnet-ablation-decisions.md`. 아래 표는 결정 당시 선택지 기록이다.

원칙 문서(`261015-04-multimodal-fusion.md` §8)에서 미결인 항목과 권장안이다. 사용자 확정 전에는 코드에 반영하지 않는다.

## 이미 원칙이 있어 구현한 것
| 항목 | 근거 | 반영 |
|---|---|---|
| 16 kHz 모노 입력, 0.96 s 패치/0.48 s 홉, ms 구간 | 04 §3, 03 확정 | `audio_events/yamnet.py` |
| 음향·언어는 같은 오디오를 쓰는 독립 경로 | 04 §3-3,4 | `fusion/run.py` `prepare_audio` 분리 (#22 일부) |
| 이벤트별 1행 | 04 §6 | 겹치는 패치 병합 (#20) |
| GPU 선점 금지(≤절반 VRAM) | 서버 제약 | TF를 CPU로 고정 |

## 미결 결정안
### E4. 음향 클래스·score 필터 (#19)
| 안 | 내용 | 평가 |
|---|---|---|
| A (권장) | 충격·타격 계열 AudioSet 클래스 소집합 + score 하한. 소집합과 하한은 검증 때 정한다. 필터는 `evidence.py`에 두고 `yamnet.run`은 원본을 유지 | 04 §7(b) "클래스·threshold 조정"과 일치. 필터 변경이 모델 재실행을 요구하지 않음 |
| B | 필터 없이 부가 증거 표시만 유지 | 04이 허용한 후퇴안. `audio_supported`가 항상 켜져 정보량이 없음 |
| C | `yamnet.run`에서 필터 | 임계값 변경 때마다 재추론 |

보조 결정: 패치당 top-1만 저장(현재 구현)하면 2순위 충격 클래스를 놓친다. top-k(권장 k=5)를 `audio_events`에 저장하고 필터가 소집합과 대조하는 쪽을 권장한다.

### D6. 겹침 허용 오차 (#21)
| 안 | 내용 | 평가 |
|---|---|---|
| A (권장) | 최소 겹침 = 패치 길이의 25%(240 ms) | 0.48 s 홉 해상도와 맞고 경계 우연 겹침을 거름 |
| B | 최소 겹침 고정 100 ms | 단순하나 패치 길이 변경에 둔감 |
| C | 현행 `o > 0` 유지 | 04 §5 "o > 0만으로 행동 확정 금지"와 긴장 |

양쪽(`audio_supported`, `audio_only_unverified`)에 같은 값을 적용한다. 값은 validation으로 정하고 그 전까지 `ASSUMPTION` 주석을 붙인다.

### 오디오 트랙 없음 상태 (#22 나머지)
| 안 | 내용 |
|---|---|
| A (권장) | `evidence_status`에 `audio_absent` 추가. 현재는 `settings.audio_track=false`로만 구분 |
| B | `audio_not_run` 유지 + `settings.audio_track`만 신뢰 |

### 런타임
| 안 | 내용 |
|---|---|
| A (권장) | `tensorflow` + `tensorflow_hub`(현재 구현, CPU 고정). 모델 약 17 MB |
| B | ONNX 변환본 + onnxruntime. TF 의존 제거, 변환본 출처·라이선스 확인 필요 |
