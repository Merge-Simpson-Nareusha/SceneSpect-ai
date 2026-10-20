# 최종 작업 보고서

작성일: 2026-10-19

## 결과

- 확보 원본: 3개
- AI 사전 라벨 후보 clip: 17개
- 후보 클래스 분포: `label=0` 9개, `label=1` 8개
- split: train 7개(NZxGYkV_-p0), val 3개(0mJV2BFUrvc), test 7개(riZyfarT8v0)
- 모든 split은 원본 source group 단위로 분리했다.
- 현재 라벨은 AI가 실제 영상 프레임을 보고 선별한 사전 라벨이다. 사람의 최종 확인 전이므로 확정 라벨이 아니며, 학습용 최종셋으로 사용하면 안 된다.

## 전처리·호환성

원본은 MP4로 추출하며, clip 추출 시 원본을 덮어쓰지 않는다. 실제 원본 규격은 `records/SOURCE-ACCESS.md`에 기록했다. 첫 RWF-2000 baseline의 입력 계약은 Kinetics native `16 frames / 112×112`이며, transform smoke test로 구현을 확인해야 한다.

## Pose

`yolo11n-pose.pt`를 설치하고 세 원본에 Pose probe를 실행했다. 사람·관절 검출 가능성은 확인했지만, 사람 겹침·가림·모션 블러 때문에 보조 특징으로만 검토해야 하며, pose만으로 라벨을 만들지 않는다.

## 최종 판단

파일·Manifest·검증 스크립트가 갖춰진 소규모 후보 데이터셋으로는 사용할 수 있다. 파일 디코딩·해시·split 구조 검사는 통과했지만, 사람 라벨 승인이 없어 현재 최종 검증 상태는 `blocked_or_failed`다. Test는 양 클래스가 포함된 `riZyfarT8v0`로 개선했지만, source가 하나뿐이고 전체 데이터가 3개 원본에 의존하므로 일반화 성능 평가에는 여전히 부족하다. 추가 학습 전에는 사람 라벨 승인과 더 많은 독립 원본 확보가 필요하다.

## MLflow

현재는 확정 라벨과 통과한 최종 Manifest가 없어 MLflow 패키지 설치·run 생성·dataset lineage 기록을 수행하지 않았다. 승인 완료 후 `mlflow.log_input()`과 Manifest SHA-256을 사용해 데이터셋 출처와 평가 run을 기록하는 방안을 `records/MLFLOW-INTEGRATION.md`에 남겼다.
