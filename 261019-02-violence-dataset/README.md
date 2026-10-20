# 실사 폭력 영상 데이터셋 구축

이 디렉터리는 허가가 확인된 YouTube 원본에서 검토 후보 구간을 추출하는 최소 데이터셋 파이프라인이다. 학습이나 fine-tuning은 수행하지 않았다.

## 현재 결과

- 원본: 5개 확보 및 ffprobe 확인. 추가 원본의 선택 구간 clip은 전체 디코딩 검증 완료
- 후보 구간 및 clip: 19개 (비폭력 후보 11개, 폭력 후보 8개)
- 비폭력 후보 중 3개는 `uncertain`으로 제외 대상이며, 나머지 비폭력 8개와 폭력 8개가 1:1 후보 비율이다.
- split: train 8개, val 3개(모두 uncertain), test 8개
- 원본 단위 split을 유지한다. 추가 원본 2개는 각각 train/test에 배정했다.
- 추가 비폭력 clip 2개는 고정 검색 결과에서 seed `20261020`으로 선택해 시각 검토했으며, 사람 승인 전 후보 상태다. 표본 내역은 `records/261020-05-balanced-nonviolent-sampling.md`에 있다.
- split은 원본 영상 단위로 고정했다. 따라서 같은 원본의 clip이 여러 split에 섞이지 않는다.
- test는 폭력·비폭력 후보가 각각 4개지만 원본 그룹이 2개뿐이고 라벨 승인도 끝나지 않아 신뢰할 만한 모델 평가셋으로 보기 어렵다.

## 라벨 규칙

- `1`: 실제 신체 타격, 발차기, 공격적 몸싸움/레슬링
- `0`: 신체 공격이 없는 이동, 대치, 인터뷰, 일반 행동
- 현재 `review_status=ai_provisional`은 AI가 시각적으로 선별한 후보일 뿐이다.
- 사람이 직접 확인하고 `review_status=approved`로 바꾼 행만 최종 학습 대상이다.
- 보류/불명확 구간은 `annotations/segments.template.jsonl` 형식으로 남기고 추출하지 않는다.

## 실행

저장소 루트에서 다음처럼 실행한다.

```bash
cd 261019-02-violence-dataset
python3 scripts/build_clips.py --segments annotations/segments.jsonl --output-dir .
python3 scripts/validate_dataset.py --dataset-root .
```

`build_clips.py`는 원본을 덮어쓰지 않고, 같은 clip 출력이 있으면 중단한다. `validate_dataset.py`는 파일 존재, ffprobe, 실제 ffmpeg 디코딩, SHA-256 중복, source-group split leakage를 검사하고 `manifests/manifest.jsonl`과 `records/validation-summary.json`을 생성한다.

현재 `annotations/segments.jsonl`은 사람 승인 전 상태이므로 다시 추출하면 의도적으로 거부된다. 사람이 구간·라벨을 확인한 뒤에만 `ai_provisional`을 `approved`로 변경하고 별도 출력 디렉터리에서 최종 clip을 만든다.

## 모델 호환성

첫 RWF-2000 baseline의 입력 계약은 Kinetics native `16 frames / 112×112`로 확정했다. 이 후보 데이터셋은 해당 baseline 학습에 사용하지 않는다. 자세한 내용은 `records/MODEL-COMPATIBILITY.md`를 참고한다.

## Pose Detection

COCO pose는 사람 위치·관절을 보조 특징으로 확인할 수 있지만, 겹침·가림·빠른 동작에서 누락될 수 있다. 과거 `yolo11n-pose.pt` smoke probe를 실행했으나 현재는 사용하지 않으며 관련 코드·가중치는 삭제했다(`261020-02-yolo26-pose-classification-test/DECISIONS-AND-PLAN.md`). pose 출력으로 폭력 라벨을 만들지 않는다.

## 필수 기록

- 원본 권한과 실제 파일 메타데이터: `records/SOURCE-ACCESS.md`
- 모델 입력 및 checkpoint 불일치: `records/MODEL-COMPATIBILITY.md`
- 검증 결과: `records/VALIDATION-RECORD.md`
- pose 검토(과거 smoke probe 기록, 현재 미사용): `records/POSE-REVIEW.md`
- 미확정 우선순위: `records/UNCONFIRMED-PRIORITIES.md`
- 개발자 전달용 결정: `records/DEVELOPER-DECISIONS.md`
- Test 부족 원인·개선: `records/TEST-DATA-ANALYSIS.md`
- 환경 세팅: `records/ENVIRONMENT.md`
- 튜토리얼 자막 검토: `records/SUBTITLE-REVIEW-uNLJBBmVs7Q.md`
- MLflow 연계 검토: `records/MLFLOW-INTEGRATION.md`
- 최종 판단 및 제한사항: `records/FINAL-REPORT.md`

원본 영상과 clip은 재배포하지 말고, 사용 허가 범위·보관 기간·접근 권한을 별도로 관리해야 한다.
