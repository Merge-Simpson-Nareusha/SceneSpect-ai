# YOLO26 Pose 분류 성능 측정 — 결정 기록과 실행 계획 (2026-10-20)

## 사용자 결정

1. `yolo11n-pose.pt`는 사용하지 않고 YOLO26과 대조하지도 않는다. 관련 코드·가중치를 삭제한다.
2. 기존 smoke probe는 사용하지 않는다.
3. 자체 데이터셋(`261019-02-violence-dataset`)의 라벨은 사람 승인을 거쳤다. 해당 AI 검토 과정의 지표값은 그대로 활용한다.
4. 지표는 **분류만** 사용한다. 검출·추적 지표는 사용하지 않는다.
5. 목적: YOLO26 pose로 자체 제작 데이터셋(폭력/비폭력 클립)을 test하여 성능 지표를 얻는다.

## 삭제한 것

- `261019-02-violence-dataset/scripts/pose_probe.py`
- `261019-02-violence-dataset/models/yolo11n-pose.pt` (+ 빈 `models/` 폴더)
- README의 yolo11n-pose 사용 문구 수정
- 유지(과거 실행 사실 기록, 소급 삭제 안 함): `records/POSE-REVIEW.md`, `records/pose_probe-*.json`, `records/DEVELOPER-DECISIONS.md` 등. 이전 결정("Pose 정밀검토 현재 제외")은 이 문서로 대체된다.

## 평가셋 보강이란 (이전 답변에 없던 설명)

현재 클립 17개는 원본 3개에서 나왔고, 원본 단위 split 규칙 때문에 다음과 같다.

| split | 원본 | 비폭력 | 폭력 |
|---|---|---:|---:|
| train | `NZxGYkV_-p0` | 3 | 4 |
| val | `0mJV2BFUrvc` | 3 | 0 |
| test | `riZyfarT8v0` | 3 | 4 |

문제:
- Test는 **원본 1개, 클립 7개**다. 한 영상의 장소·출연자·촬영 스타일에 성능이 좌우되어 일반화 성능이라 말할 수 없다.
- 클립 1개가 정오답이면 accuracy가 약 14%p 변한다. F1·AUC도 신뢰구간이 매우 넓다.
- Val에는 폭력 클립이 없어 threshold 선정이 불가능하다.

보강: 폭력·비폭력이 모두 있는 **독립 원본**(다른 장소·출연자, 재편집본 아님)을 2개 이상 추가해 Test 원본을 2개 이상으로 만든다. 이것은 성능 수치를 "참고용"이 아닌 "보고 가능한" 수준으로 만드는 선택 항목이며, 보강 없이 진행하면 결과는 "7개 클립 기준 예비 수치"로 명시한다.

## 확인이 필요한 점 (충돌/주의)

- `annotations/segments.jsonl`의 `review_status`가 아직 `ai_provisional`/`uncertain`이다. 사람 승인 사실이 파일에 반영되지 않았다. 승인본 파일 위치를 알려주거나 상태를 갱신해야 한다.
- pose 모델은 keypoint를 출력할 뿐 폭력/비폭력 클래스를 내지 않는다. "분류 성능"을 재려면 keypoint → 클래스 판정기가 필요하다(아래 4번).

## 실행 항목 (성능 지표를 보고하기까지)

1. **라벨 확정 반영**: 사람 승인 결과를 `segments.jsonl`/`manifest.jsonl`에 반영(또는 승인본 경로 지정). 기존 AI 검토 지표값은 그대로 사용.
2. **YOLO26 pose 준비**: 공식 `yolo26*-pose.pt` 체크포인트를 `models/`에 설치(자동 다운로드 없음, `.pt`는 gitignore). Ultralytics 버전이 YOLO26을 지원하는지 확인. GPU 서버 사용 시 VRAM 절반 이하.
3. **키포인트 추출**: 클립 17개를 YOLO26 pose로 전 프레임(또는 고정 간격) 추론하여 프레임별 keypoint·confidence를 파일로 저장(smoke probe 코드 재사용 없이 새로 작성).
4. **분류 판정기 결정·구현**: (a) 규칙 기반(예: 인물 간 거리·손목 속도), (b) Train 클립으로 학습한 경량 분류기 중 선택. Train이 1개 원본 7클립이므로 (b)는 과적합 위험이 크다 — 사용자 결정 필요.
5. **Val로 threshold 선정**: 현재 Val에 폭력 클립이 없어 불가. 평가셋 보강 또는 Train 내 교차검증으로 대체할지 결정.
6. **Test 분류 평가**: Test 클립에서 예측 → accuracy, precision, recall, F1, confusion matrix, (점수가 있으면) ROC-AUC 산출. 클립 수가 적음을 결과에 명시.
7. **결과 제시**: 지표표와 클립별 예측/정답 표를 이 폴더의 결과 문서와 JSON으로 저장하고 사용자에게 보고.

## 갱신 (2026-10-20, 이후 번복)

- 판정기는 **규칙 기반**으로 확정 → `RULE-BASED-ALGORITHM.md`, `.mmd`
- 데이터셋 관련 앞선 결정(사람 승인 반영, Train 교차검증 대체)은 **철회**한다. 라벨 파일의 `review_status`를 변경 전 상태(`ai_provisional` 14 / `uncertain` 3, manifest는 17개 `ai_provisional`)로 되돌렸다.
- 현재 미해결: ① 승인 라벨 상태 ② Val에 폭력 클립 없음 ③ 임계값을 정할 데이터 ④ `uncertain`(화질저하로 폭력 성능 측정 불가 판정) Shorts 3개의 처리
