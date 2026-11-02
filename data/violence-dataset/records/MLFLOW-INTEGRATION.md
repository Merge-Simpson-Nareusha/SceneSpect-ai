# MLflow 보조 연계 검토

작성일: 2026-10-19

## 조사 결과

현재 제공된 Skills 목록에는 MLflow 전용 skill이 없다. 공식 MLflow 문서 기준으로는 다음 기능이 이 데이터셋과 직접 관련된다.

- `mlflow.data`로 데이터셋의 source, digest, schema/profile을 기록할 수 있다.
- 실행(run)에서 `mlflow.log_input()`으로 Manifest와 데이터셋 컨텍스트를 연결할 수 있다.
- 추후 학습·평가를 수행할 때 파라미터, metric, artifact를 같은 run에 기록할 수 있다.
- PyTorch 모델 로깅과 autologging은 학습 단계의 보조 기능이며, 현재 범위인 데이터셋 구축에는 필수가 아니다.

참고: [MLflow Tracking](https://mlflow.org/docs/latest/tracking/), [Dataset Tracking](https://mlflow.org/docs/latest/dataset/), [mlflow.data API](https://mlflow.org/docs/latest/api_reference/python_api/mlflow.data.html), [PyTorch API](https://mlflow.org/docs/latest/api_reference/python_api/mlflow.pytorch.html)

## 현재 결정

- 이번 작업에는 MLflow 패키지 설치, Tracking Server 설정, 학습 run 생성은 추가하지 않는다.
- 이유: 현재 라벨이 사람 승인 전(`ai_provisional`)이고 validation 상태가 `blocked_or_failed`이므로 MLflow에 최종 데이터셋으로 기록할 확정 run이 없다.
- 첫 RWF-2000 run에서 train/validation split manifest, Manifest SHA-256, 클래스 분포, 입력 계약(`16 frames / 112×112`, Kinetics native)을 dataset input과 artifact로 기록한다.
- Test split은 threshold 선정이나 학습 run에 입력하지 않고, 최종 평가 run에서만 별도로 참조한다.

## 재개 조건

1. 사람이 모든 후보 구간의 시작·종료 시각과 label을 확인한다.
2. `review_status=approved`인 Manifest를 별도 최종 출력으로 생성한다.
3. 검증기가 `status=passed`가 되는지 확인한다.
4. 그때 MLflow를 설치하고 dataset lineage 및 평가 결과를 기록한다.

현재는 위 조건을 충족하지 않았으므로 이 문서는 연계 판단 기록이며, 실제 MLflow run을 생성하지 않았다.
