# 데이터셋 검증 기록

검증 명령:

```bash
cd 261019-02-violence-dataset
python3 scripts/validate_dataset.py --dataset-root .
```

검증기는 각 clip에 대해 파일 존재, ffprobe 기반 duration/해상도/FPS/frame 수, ffmpeg 전체 디코딩, SHA-256 중복을 검사한다. 또한 source group이 여러 split에 걸쳐 섞이지 않는지 검사한다.

`manifests/manifest.jsonl`은 clip 파일 검증 결과를 기록하며, `records/validation-summary.json`에 실패·경고를 남긴다. `review_status=ai_provisional`이면 파일이 정상이어도 최종 학습 Manifest로 간주하지 않는다.

## 실제 실행 결과

2026-10-19 최초 파일 검증 결과:

```json
{"valid_clip_count":17,"label_counts":{"0":9,"1":8},"split_counts":{"train":7,"val":7,"test":3},"source_groups":3,"errors":[],"status":"passed"}
```

추가로 템플릿을 `--dry-run`으로 넣었을 때 미확정 source ID를 이유로 거부되었고, 저장소 R(2+1)D-18 테스트는 `python tests/test_r2plus1d_training.py`로 3개 모두 통과했다. `pytest` 명령은 환경에 pytest 모듈이 없어 실행하지 못했다.

추출 전 template 또는 미승인 라벨을 넣으면 `build_clips.py`가 의도적으로 중단한다. 이는 사람이 확인하지 않은 라벨이 데이터셋에 들어가는 것을 막기 위한 것이다.

현재 metadata를 `ai_provisional`로 낮춘 뒤 재검증하면 review gate 오류가 발생해야 하며, 이는 의도된 보류 상태다. 사람이 승인한 별도 segment 파일로 재추출한 후에만 `status=passed`를 최종 결과로 사용할 수 있다.

현재 `records/validation-summary.json`의 상태는 `blocked_or_failed`다. 17개 파일 자체의 디코딩·중복·split 검사는 통과했지만, 17개 모두 사람 승인 전이라 최종 검증을 통과시키지 않았다.
