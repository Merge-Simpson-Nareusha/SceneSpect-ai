# 병렬 실험 오케스트레이션 (이슈 #45)

- 작성일: 2026-11-24 · 조정자: 이 문서를 만든 메인 세션(merge-simpson-87). 워커는 빈 컨텍스트의 서브에이전트이며, 각자 `briefs/`의 문서 하나만 읽고 작업한다.
- 전제: **worktree 생성 금지**, 브랜치는 `experiment/#45-fusion-quantization` 하나를 모두가 공유(전환 금지), 워커는 `git add/commit/checkout/stash/reset` 금지. 워커 산출물은 조정자가 검토하고 Git 관리 규칙의 task 경계 안에서 자동 commit한다. 기존 변경 파일과 동시 편집은 제외하고, push/PR은 사용자 요청 때만 한다.

## 1. 번호·경로 예약 (충돌 방지)

기존 `261124-` 번호 사용 현황(작성 시점): plans 01·02·09·10, reports 02·03·04·08, tools 01·02. 새 번호는 **`261124-11` 하나만** 쓰고, 그 아래는 이름 있는 하위 폴더로 나눠 각 워커가 자기 폴더에만 쓴다. 새 최상위 번호 파일을 만들지 않는다.

| 경로 | 소유 | 용도 |
|---|---|---|
| `docs/reports/261124-11-quantization-experiments/results/` | W1 | 파이프라인·단독·동시 측정 결과 JSON |
| `…/accuracy/r2plus1d/` | W3 | R(2+1)D 정확도 JSON·표 |
| `…/accuracy/clip/` | W4 | CLIP 정확도 JSON·표 |
| `…/accuracy/yamnet/` | 후속 | Wave 2 |
| `…/queue/` | 조정자 | 측정 요청 파일(W3/W4 → W1) |
| `…/dashboard.html` | W2 | 대시보드 산출 |
| `…/final-report.md` | 기록관(Wave 3) | 최종 보고서 |
| `tools/261124-02-quantization-experiments/harness/`, `env/` | W1 | 계측·환경 스크립트 |
| `…/dashboard/` | W2 | `build_dashboard.py` |
| `…/quant-r2plus1d/` | W3 | 변환·정확도 스크립트 |
| `…/quant-clip/` | W4 | 변환·정확도 스크립트 |
| `…/schema/`, `config.json`, `status.md`, `handoff-log.md`, `briefs/`, 본 문서 | 조정자 | 워커는 읽기 전용 |
| `runs/quantization/envs/<W>/`, `runs/quantization/<model>/` | 각 워커 | venv·변환본(로컬 전용, gitignore됨) |

공유 읽기 전용: `fusion/`, `shot_split/`, `audio_events/`, `speech/`, `r2plus1d_eval.py`, `data/`, 기준선 `docs/reports/261124-02-pilot-5min/`, `docs/reports/261124-03-cpu-1gb-full/`(C2 전까지 W2/W3/W4는 읽지 않음).

## 2. 환경 관리

| 항목 | 규칙 |
|---|---|
| Python 환경 | 워커마다 **자기 venv** `runs/quantization/envs/<W>/`. 기존 `.venv`와 시스템 Python은 수정 금지(읽기·실행만). 패키지는 PyPI 고정 버전(배포 2주 이상), 목록을 `tools/…/env/requirements-<W>.txt`에 기록 |
| 설치 범위 | 허용: 자기 venv 안 `pip install`(onnx, onnxruntime, openvino, nncf 등 계획 후보, 이유 기록). 금지: 시스템 전역 설치, 가중치·데이터 다운로드(YAMNet ONNX 변환본 등), Docker 이미지 재빌드·삭제 |
| Docker | 기존 이미지 `fusion-api:local`(14.5 GB)과 기존 볼륨·컨테이너는 수정·삭제 금지. 측정은 별도 프로젝트명 `quant45`의 일회성 컨테이너, CPU 한도 4, 컨테이너 이름 `quant45-*`. 다른 봇 컨테이너·이미지는 건드리지 않음 |
| 환경 지문 | 모든 결과 JSON에 `env_fingerprint`(커밋, 브랜치, 이미지 ID, 라이브러리 버전, 스레드 env, 실행 전 load average, 시각) |
| 정확도 오프라인 실행 | 로컬 `.venv`/자기 venv(arm64)에서 FP32와 양자화본을 **같은 환경에서** 비교. 기준선 `result.json`(Docker amd64 FP32)과는 일치 여부만 교차 확인. 최종 정확도는 B.x.3의 Docker 실행에서 재확인 |
| 스레드 | 오프라인 정확도 작업은 `OMP_NUM_THREADS=2`, `MKL_NUM_THREADS=2`(병렬 작업 간 간섭 제한) |

## 3. 측정 직렬화 (속도 오염 방지)

M5 호스트는 10코어이며 다른 세션·컨테이너가 동시에 돈다(작성 시점 load average 약 4.7). 속도·메모리 **측정은 한 번에 하나만**, 병렬 작업은 속도 비측정 작업(구현·변환·오프라인 정확도·대시보드)으로 한정한다.

- 측정 락: `runs/quantization/measure.lock`(디렉터리). `mkdir`로 획득, 종료·실패 시 `rmdir`. 락이 이미 있으면 대기(최대 30분 후 보고). **락은 W1 하네스만 사용**한다. W3/W4는 측정이 필요하면 `…/queue/<요청ID>.json`(변환본 경로, 입력, 실험 ID)을 남긴다.
- 측정 전 load average와 `docker ps`를 기록하고, 결과 JSON `notes`에 간섭 가능성을 쓴다.
- 정확도 오프라인 작업(W3, W4)은 시간 지표를 보고서에 쓰지 않는다.

## 4. 웨이브

| 웨이브 | 워커 | 내용 | 상태표 반영 |
|---|---|---|---|
| 1 | W1 계측·환경, W2 대시보드, W3 R(2+1)D 변환+오프라인 정확도, W4 CLIP 변환+오프라인 정확도 | 병렬. 측정(타이밍) 없음 | P1–P4, P3, B1.1, B2.1 |
| 2 | W1 | 측정 큐 직렬 실행: A0→A1→A2→A3→A4→A5, 이후 `queue/` 요청(B1.2–4, B2.2–4) | A0–A5, A6(조정자·분석), B1.2–4, B2.2–4 |
| 2 | W5 YAMNet | 변환 후보 조사(다운로드 없음)·승인 요청, 승인되면 변환·정확도 | B3.1 |
| 3 | W2, 기록관 | 대시보드 최종, C1·C2·C3, 최종 보고서 | Z1, Z2 |

**순서 예외 기록:** 원 계획은 A6(우선순위 확정) 뒤에 B1.1을 하도록 했으나, 오프라인 변환·정확도는 측정 결과에 의존하지 않고 우선순위(R(2+1)D→CLIP)가 이미 임시 확정이라 Wave 1에서 병행한다. 우선순위가 A6에서 바뀌면 그에 맞게 Wave 2를 조정한다.

## 5. 충돌 방지 규칙 (요약)

1. 자기 소유 경로 밖에 쓰지 않는다. 소유자가 필요한 변경은 최종 보고의 "요청" 항목으로 올린다.
2. git 변경 명령 금지. `git status/diff/log`만 허용.
3. `fusion/` 등 기존 코드 수정 금지. 필요한 계측은 자기 폴더의 래퍼로 한다(`sys.path`·monkeypatch·환경변수).
4. 같은 파일 동시 편집 금지: status.md·handoff-log.md는 조정자만. 워커는 자기 폴더의 `done.md`에 결과를 쓰고, 최종 응답은 15줄 이내로 요약한다.
5. 결과 JSON은 `schema/result.schema.json`을 따른다. 기존 파일을 덮어쓰지 말고 run 번호를 올린다.
6. 사용자 승인이 필요한 일(허용 외 설치, 다운로드, 서버 접근)을 만나면 멈추고 보고한다.

## 6. 완료 처리

각 워커 완료 알림을 받으면 조정자가 ① `done.md`와 산출물 존재·스키마를 확인하고 ② `status.md`를 해당 작업 `done`(또는 `blocked`/`needs-user`)으로 갱신하고 ③ `handoff-log.md`에 한 항목을 추가한다.
