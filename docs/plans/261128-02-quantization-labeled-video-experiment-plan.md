# 양자화 후보 폭력·비폭력 영상 실험 계획 및 진행표

- 작성일: 2026-11-28
- 목적: 기존 양자화 후보를 폭력/비폭력 라벨 영상에 적용해 FP32 대비 품질과 실행 성능을 비교하고, 재현 가능한 판정을 남긴다.
- 관련 결과 대시보드: `docs/reports/261124-11-quantization-experiments/dashboard.html`
- 관련 기존 기록: [양자화 결합 설계·실험 연혁](../reports/261128-01-quantization-integration-and-experiment-history.md)
- 실행 기록과 판정: [실험 기록](../reports/261128-02-quantization-labeled-video-experiment-record.md)

## 요청을 실험 요구사항으로 정리

1. 후보마다 같은 폭력 영상과 비폭력 영상을 사용한다. 우선 목표는 **클래스별 원본 영상 합계 약 1 GiB**다. 같은 파일 복제나 영상 이어붙이기로 용량만 채우지 않는다.
2. 라이선스·사용 범위가 출처에서 확인된 자료만 사용한다. 영상은 로컬 전용으로 두고 Git에 넣거나 재배포하지 않는다.
3. 후보와 FP32 기준 모델을 같은 입력·전처리·환경으로 비교한다. 결과 숫자, 입력 manifest/hash, 실행환경, 실패와 원인을 저장한다.
4. 각 후보가 실제로 무엇을 판단하는 모델인지 분리한다. R(2+1)D는 폭력/비폭력 분류, CLIP은 장면 경계/임베딩, YAMNet은 음향 이벤트 점수다. CLIP/YAMNet의 임베딩·음향 점수 보존율을 폭력 분류 정확도로 부르지 않는다.
5. 끝에 후보별 판정, 기준 대비 변화, 한계와 후속 일을 대시보드 및 문서로 연결한다.

## 사전 조사와 데이터 선택

| 소스 | 라벨·구성 | 공식 용량 | 사용 조건·적합성 | 상태 |
|---|---|---:|---|---|
| [Bus Violence](https://zenodo.org/records/7044203) | 수동 라벨 700 violent / 700 non-violent, 버스 장면을 배우가 연기 | ZIP 449.3 MB | CC Attribution 비상업 사용. 공식 호스트 응답은 약 0.16 MB/s로 측정되어 시간 대비 용량이 낮음 | 전송 8.2 MB에서 중단, 이번 측정에는 미사용 |
| [AIRTLab](https://github.com/airtlab/A-Dataset-for-Automatic-Violence-Detection-in-Videos) | 230 violent / 120 non-violent; cam1/cam2가 같은 행동을 촬영하므로 같은 동작을 같은 split에 둔다 | ZIP 1,100,538,961 B; 내부 비폭력 351,665,829 B, 폭력 749,180,615 B | 저자 저장소는 연구·교육용 공개라고 명시. 배우가 연기한 1080p 영상 | ZIP SHA-256 및 추출 확인 완료; manifest 350개 |
| [VID](https://dataverse.harvard.edu/dataset.xhtml?persistentId=doi:10.7910/DVN/N4LNZD) | 1,510 violent / 1,510 non-violent raw clips, 추가 pose 영상 별도 | `nv_b_01.rar` 713,547,207 B, `v_d_b_01.rar` 836,969,248 B | Dataverse API metadata `CC0 1.0`; 논문은 학술·연구·교육 목적 접근으로 설명 | 선택 두 RAR MD5 및 추출 확인 완료; manifest 524개 |
| [RWF-2000 공식 저장소](https://github.com/mchengny/RWF2000-Video-Database-for-Violence-Detection) | 2,000개 surveillance clips | 현재 제공 안 함 | 저자 저장소는 영상이 개인정보 사유로 비공개라고 명시하고 임의 재배포를 금지 | 미사용 |

AIRTLab과 VID는 연기/참여자 촬영 중심이라 실제 거리 CCTV 폭력의 대표성은 제한적이다. Dataverse API의 2024-08-25 게시 버전에서 license=`CC0 1.0`과 파일별 checksum/byte size를 확인했다. 논문이 학술·연구·교육 목적으로 데이터 접근을 설명하므로 이 실험에서도 연구 목적으로만 사용하고 재배포하지 않는다. 선택 RAR 원본의 클래스별 합은 각각 0.993 GiB 비폭력, 1.478 GiB 폭력이다. 평가 입력은 AIRTLab cam1과 VID 선택 파일을 결합했다. SHA-256 중복 2쌍을 제거한 평가 manifest는 비폭력 264개/905,771,500 B/0.844 GiB, 폭력 433개/1,215,991,409 B/1.132 GiB다. 파일 반복·클립 복제로 용량을 채우지 않았다. 세 manifest 및 정확한 hash는 실행 보고서에 기록한다.

## 실험 설계

### 고정 입력과 분할

- 후보 전부에 동일한 원본 파일 manifest를 쓴다. 다운로드 후 SHA-256과 byte size를 기록하고 선택 RAR의 archive checksum 및 추출 파일 접근성을 확인했다. 전체 파일 ffprobe/전 프레임 디코딩 품질 감사는 후속 D1 작업이다.
- 이번 실험은 기존 checkpoint/threshold를 고정한 외부 평가이며 학습·튜닝을 하지 않는다. 따라서 이 데이터로 train/val/test를 나누지 않는다. AIRTLab 평가는 cam1만 포함해 cam2 행동 중복을 피하고, VID 내 동일 SHA-256 파일 2쌍을 중복 제거했다. 그 밖의 유사 동작/출처 그룹 중복 점검은 후속 데이터 큐레이션 과제다.
- 라벨이 불분명하거나 파일이 깨진 경우 해당 행을 지우지 않고 `excluded`와 이유를 남긴다. 병합 영상은 boundary가 라벨을 섞으므로 정확도 평가에 쓰지 않는다.
- 전처리·고정 threshold·평가 split을 먼저 확정한다. 기존 RWF-2000 official val 400개는 이미 한 번 사용했으므로 재사용 금지.

### 후보별 비교 항목

| 후보 | FP32 기준 | 양자화 후보 | 라벨 기반 지표 | FP32 동등성 지표 | 자원 지표 |
|---|---|---|---|---|---|
| R(2+1)D-18 video score | Fusion Torch checkpoint | ONNX static QDQ per-channel; dynamic int8은 대조 후보 | accuracy, balanced accuracy, precision, violent recall, F1, confusion matrix, 가능하면 AUROC | score MAE/Pearson, threshold 0.5 flip | cold load, warmup, steady inference, end-to-end per clip, peak RSS, 파일 크기 |
| CLIP ViT-B/32 scene split | Transformers FP32 | dynamic int8 후보 중 기존 최고 후보와 대조 변환본 | 수동 컷 라벨이 확보된 경우에만 cut precision/recall/F1 | embedding cosine, 컷 개수/시점 차이, 기존 FP32 기준 재현 | 입력 처리시간, 추론시간, peak RSS, 파일 크기 |
| YAMNet audio events | TensorFlow SavedModel FP32 | ONNX dynamic int8 | audio event 정답 라벨이 있을 때만 event precision/recall/F1; 영상 라벨을 audio 정답으로 대체하지 않음 | target score MAE, top-k match, 고정 gate(0.3) flip | cold load, patch 처리시간, peak RSS, 파일 크기 |

CLIP/YAMNet에는 영상-level 폭력 정답을 그대로 적용할 수 없다. 이 후보들은 양자화 때문에 기존 모델 기능이 얼마나 변했는지 측정한다. 의미 있는 라벨 정확도/성능값은 별도 audio/cut annotation을 마련하기 전까지 `미측정`이다.

### 실행 순서

1. **출처·권한·크기 확인:** 공식 저장소에서 배포하는 파일인지 확인하고, 허가된 연구/비상업 조건에 맞게 로컬에 내려받는다. 파일별 license/attribution을 manifest에 넣는다.
2. **데이터 검사:** archive integrity, 파일 수, class count, 합계 바이트, SHA-256, ffprobe, 전체 디코딩, 동일 행동/중복 검사를 한다.
3. **평가 split 고정:** 사람 라벨과 source group으로 split을 고정하고 manifest hash를 기록한다. test는 모델·threshold 선택에 사용하지 않는다.
4. **FP32 기준:** 고정 split에 모든 후보의 해당 FP32 모델을 동일 전처리로 실행하고 raw output을 저장한다.
5. **양자화 실행:** 품질 평가에서는 각 모델을 같은 manifest 순서로 1회 실행하고 raw 점수를 저장한다. 목표 하드웨어 성능 측정은 별도 D3에서 warm-up 후 3회 순차 실행한다. 측정기 실행 실패와 모델 결과 실패를 분리해 기록한다.
6. **비교·판정:** 품질 gate를 먼저 적용한다. 기존 임시 기준(사용자 미확정)은 R2+1D Pearson ≥.99, score MAE ≤.02, flip ≤1%; CLIP cosine ≥.99 및 컷 성능; YAMNet mean |Δ| ≤.02 및 flip ≤1%다. 후보별 task metric은 별도다. 기준 초과 개선/동등성을 확인할 수 없으면 `hold`로 둔다.
7. **실행 성능 판정:** 목표 Linux x86 서버에서 같은 CPU/스레드/부하 조건 3회 반복을 우선한다. 현재 기기에서만 측정하면 ARM64 탐색 결과로 표시한다. 모델 파일 축소만으로 속도 향상을 주장하지 않는다.
8. **기록과 대시보드 반영:** 결과 JSON/CSV, 환경지문, manifest hash, 실패 내역, 판정 근거를 보고서에 연결한다. dashboard는 해당 후보에 대한 수치만 갱신한다.

### 기록 서식과 판정

각 실행 행은 `실험 ID / 후보·변환 / 데이터셋 버전 / 클래스별 개수·byte·GiB / manifest SHA-256 / 모델 SHA-256 / 코드 HEAD / 실행 시각 / CPU·OS·runtime / thread / 반복 / raw metric / 판정 / 실패·제외 이유`를 기록한다.

- `pass`: 유효한 label 평가와 동등성 gate, 실행 환경 gate를 모두 충족.
- `hold`: 표본·label/라이선스·재현성·목표 환경 중 하나라도 부족하여 채택 근거가 미완성.
- `fail`: 재현 가능한 입력/실행에서 품질 gate를 넘거나, 변환 모델 실행이 반복 실패.
- 기존 임시 기준은 제품 승인값이 아니다. threshold를 test 결과에 맞춰 조정하지 않는다.

## 도메인 작업 분리 및 상태

| Domain | 전담 범위 | 산출물 | 상태 |
|---|---|---|---|
| D1 데이터 권한·취득·manifest | 출처 확인, 다운로드, 메타데이터/무결성/중복/분할 | 로컬 raw + 추적 manifest | 다운로드·기본 manifest 완료; full decode/source-group 감사 후속 |
| D2 모델 정확도·출력 동등성 | R2+1D label metrics; CLIP/YAMNet은 기존 기능별 자료 확인 | 정확도 JSON 및 판정표 | R2+1D 완료; 영상 폭력 label로 CLIP/YAMNet의 task accuracy를 산출하지 않는 것으로 판정 |
| D3 자원·실행 성능 | 각 후보 latency/RSS/file-size, 환경 비교 | 반복 계측 JSON | D2와 분리해 진행 |
| D4 대시보드·종합 판정 | D1–D3 근거를 UI와 결론으로 연결 | dashboard + 이 보고서 | 실행 결과 이후 |

Domain 경계: D1은 후보 품질 판정이나 모델 실행시간을 계산하지 않는다. D2는 host 도입 성능을 판정하지 않는다. D3는 정확도 기준·threshold를 바꾸지 않는다. D4는 원시 결과를 다시 계산하지 않고 결과 산출물에 링크한다.

## 현재 진행표

- [x] 기존 대시보드/후보 및 기존 결과 확인
- [x] 공식 영상 데이터 후보·사용 조건 조사
- [x] AIRTLab 다운로드·archive integrity·SHA-256 manifest 확인
- [x] VID 선택 archive 다운로드, Dataverse MD5 및 추출 확인
- [x] 추출 manifest 기준 클래스별 영상 용량 확인
- [x] archive 추출 무결성·SHA-256·중복 파일 검사
- [x] AIRTLab cam1 175개 R(2+1)D 동일 입력 FP32/양자화 평가
- [x] AIRTLab+VID 결합 manifest R(2+1)D 평가 (697/697 성공, 실패 0)
- [x] CLIP/YAMNet에 폭력 영상 라벨 정확도를 적용하지 않음; 기존 B2.1/B3.1 기능별 출력 기록을 대시보드에서 참조
- [ ] 후보별 실제 하드웨어 자원 반복 측정
- [x] 결과 기록, 대시보드 갱신, 정량 판정
- [ ] 목표 Linux x86 하드웨어 반복 속도/RSS 측정 및 D1 전체 media quality audit
