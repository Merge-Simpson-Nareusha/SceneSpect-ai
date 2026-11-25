# W1 Wave 2d (계측자) — A3·A4·A5 + 양자화본 단독 측정(B1.2/B2.2/B3.2) + A0b 반복

**GOAL:** Phase A 나머지와 양자화본 단독 속도·메모리를 측정해 Z2(최종 제안)의 근거를 만든다.

읽기: `briefs/00-common.md`, `harness/{done-wave2c.md,RUN-RECIPE.md,DESIGN-A1-A5.md,wrap_module.py,run_pipeline.py}`, `results/{A0-summary,A1-summary,A2-summary,SCENE-SPLIT-ISOLATION}.md`, `docs/reports/261124-11-quantization-experiments/queue/*.json`, 변환본 `runs/quantization/{r2plus1d,clip,yamnet}/`, 각 `quant-*/NOTES.md`, `config.json`. 금지: `fusion/` 수정, git 변경, 기존 이미지·볼륨·컨테이너 수정, 다운로드·설치(venv 기존 것 사용). 측정은 항상 측정 락, 시작 1분 load < 6, `load.log` 10초 간격, 전체 3시간 한도.

작업(순서대로)
1. **A5** YAMNet 스레드 1→4 (FP32, 컨테이너, `run_pipeline.py` 기본 설정 위에 wrap_module 사용), 각 3회.
2. **A3** Whisper ∥ R(2+1)D: 각각 단독(A1 값 재사용 가능, 같으면 재측정 생략) vs 동시(ThreadPoolExecutor, 코어 4) 3회. 경과시간·cgroup 메모리 시간축.
3. **A4** 메모리 누적: `fusion/`을 수정하지 않고 래퍼에서 단계 경계마다 RSS를 기록하고 모델 참조 해제(del+gc) 후 변화를 본다. 래퍼로 불가능하면 해당 항목만 `needs-user`로 두고 사유 기록.
4. **B1.2/B2.2/B3.2 양자화본 단독(호스트 네이티브 arm64, 스레드 4 고정)**: 컨테이너 이미지에 onnxruntime이 없고 수정 금지라 호스트의 기존 venv(`runs/quantization/envs/W3|W4|W5`)에서, 같은 입력(pilot-5min 해당 구간, 모듈별 A1과 동일 작업량)으로 torch/TF FP32 vs ORT FP32 vs ORT int8을 각 3회: 로드 시간, 처리 시간, RSS 피크, 파일 크기. 후보: R(2+1)D static-pc(+dynamic 참고), CLIP c2(`matmul-pc`)와 c3, YAMNet int8-dynamic. 이 결과는 **호스트 arm64 상대 비교**이며 amd64 에뮬레이션·서버 절대 속도로 쓰지 않는다고 JSON `env`와 notes에 명시. `queue/` JSON의 정의를 따르고 결과는 `results/`에 스키마 JSON(exp_id B1.2/B2.2/B3.2).
5. **A0b 반복 2회 추가**(총 3회, 수정된 기본 설정): 중앙값·범위.
6. `results/{A3,A4,A5,B-standalone}-summary.md` (사실 + 관측 수치만, 해석은 별도 항).

완료: 모든 JSON `validate_result.py` 통과, `harness/done-wave2d.md`, 15줄 이내 보고(핵심 수치 5개, 이상, 미실시 항목과 사유). 막히면 3회 실패 시 `blocked`로 중간 결과 보고.
