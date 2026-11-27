# Fusion 양자화 실험 개요

> **갱신 (2026-11-28):** 아래는 실험 착수 전 의의·입력·환경 설계 기록이다. 실제 결과는 [결합 설계·연혁 보고서](../../docs/reports/261128-01-quantization-integration-and-experiment-history.md), 현재 상태는 [status.md](status.md), 결과·Mermaid는 [dashboard](../../docs/reports/261124-11-quantization-experiments/dashboard.html)에 연결했다. 양자화 모델은 Fusion 경로에 통합되지 않았다.

- 작성일: 2026-11-24 · 이슈: [#45](https://github.com/Merge-Simpson-Nareusha/SceneSpect-ai/issues/45) · 상태: 계획 (실험 미착수)
- 관련 문서: 상위 계획 `docs/plans/261124-01-quantization-plan.md`, 실험 순서 `docs/plans/261124-02-quantization-experiment-order.md`, 결정 로그 `_wiki/decisions/2026-11-24-fusion-quantization-experiment-order.md`
- 이 폴더의 나머지 문서: [페르소나](261124-04-agent-personas.md), [실행 지시서](261124-05-agent-runbook.md), [작업 현황](status.md), [인수인계 로그](handoff-log.md)

## 1. 실험의 의의

- Fusion의 병목은 CPU 추론이다. 5분 영상 worker 356.7초(실시간 약 1.19배), 임계 경로 약 336초, 컨테이너 peak 약 4.4 GiB(파일럿 `summary.json`).
- 양자화가 시간·메모리를 줄일 수 있는지, 정확도를 얼마나 잃는지를 **모듈별로 격리해** 판정한다. 한 번에 한 모델만 바꾸므로 원인을 분리할 수 있다.
- 전체 파이프라인에서 병목이 **모델 간 전달 오버헤드**인지 **동시 메모리 점유**인지를 먼저 가른 뒤(Phase A), 양자화 우선순위를 확정한다.
- 결과가 "이득 없음"이어도 가치가 있다. 도입하지 않을 근거와 FP32 유지 결정을 기록으로 남긴다.
- 비목표: 학습·재튜닝, 레이블 기반 성능 개선, YOLO 양자화(Fusion 밖), Whisper 변경(이미 int8), GPU 경로.

## 2. 사용하는 데이터

| 이름 | 경로 | 내용 | 용도 |
|---|---|---|---|
| pilot-5min | `data/261124-01-cpu-1gb/pilot-5min.mp4` | 300.03초, 30fps, 69.7 MB, 숏 1개 | 속도·메모리, 연속값 정확도(subclip 점수 약 900개, YAMNet 패치 624개) |
| fight-30s | `docs/reports/261118-04-experiment-fight/fight.mp4` | 30초, 13숏(기존 FP32 결과 기준) | 컷 일치율. 비교용 FP32는 동일 조건으로 재실행 |
| FP32 기준선 | `docs/reports/261124-02-pilot-5min/{summary,result}.json` | CPU 한도 4, 1회 실행 | 읽기 전용 참조. 편차는 A0 3회로 보강 |
| 보정 목록 | `tools/261124-02-quantization-experiments/calib-list.txt` | RWF-2000 grouped manifest의 train 200개(시드 42), validation 겹침 0 | 정적 PTQ 보정 전용 |
| RWF-2000 | `data/rwf2000/extracted/RWF-2000` | train 1,600 / val 400 (총 2,000 avi, 존재 확인) | 보정 목록의 원천. val·test로 임계값·보정 선택 금지(#16) |
| 60분 e2e | `docs/reports/261124-03-cpu-1gb-full/` | 별도 세션이 생성 중 | **읽기 전용. 결과가 생긴 뒤 Phase C2에서만 대조** |

## 3. 사용하는 환경

| 항목 | 값 | 출처 |
|---|---|---|
| 호스트 | Apple M5, 10코어, 통합 메모리 16 GB, macOS arm64 | `docs/reports/261117-03-cpu-model-benchmark.md`, 파일럿 `host_cpu_cores=10` |
| 실행 환경 | Docker(29.9.3) `linux/amd64` 에뮬레이션, CPU 한도 4, CUDA 없음 | 파일럿 `summary.json`, 로컬 확인 |
| 컨테이너 이미지 | `Dockerfile` 기반(`nvidia/cuda:12.6.3-cudnn-runtime-ubuntu22.04`), 의존성 `requirements-fusion-api.txt`(faster-whisper 1.2.1 등) | 저장소 파일 |
| 스레드 설정 | 기준선 실행 설정과 동일하게 맞춘다. 정확한 값은 A0에서 확인해 `config.json`에 기록 | 미확인 |
| 해석 한계 | 에뮬레이션 속도는 서버 결론이 아니다. 속도 결론은 실제 Linux x86 CPU(C3)에서만. 서버 CPU 사양(AVX2/VNNI) 미확인 | 상위 계획 §4 |
| 신규 패키지 | onnxruntime·openvino 등 설치가 필요하면 **사용자 승인 후**에만 설치 | 운영 원칙 |

## 4. 브랜치 위치

- 작업 브랜치: `experiment/#45-fusion-quantization` (기존 폴더에서 전환, 새 worktree 없음)
- 분기 지점: `docs/261123-01-fusion-result-contract` @ `9e7b171` (기준 시점 Fusion API 스택 포함)
- 기준 현황(2026-11-24, HEAD `4e89dd7`): 양자화 계획·파일럿은 `4247f27`, 업로드 보고서는 `8788a87`, 60분 CPU 기준선·dashboard 산출물은 `1c7b103`·`14eae9c`·`4e89dd7`에 기록됐다. `scenespect/main`보다 현재 branch가 55커밋 앞서 있다.
- 검증을 통과한 실험 task의 변경은 Git 관리 규칙에 따라 범위가 확인된 파일만 자동 commit한다. push·PR·이슈 편집은 사용자 요청 때만 한다.

## 5. 앞으로 해야 할 일 (요약, 상세는 [status.md](status.md))

1. **준비(P):** 환경 지문 수집, 계측 하네스 작성(`fusion/` 미수정), 결과 JSON 스키마 검증기, 대시보드 뼈대(기준선 데이터로 먼저 생성).
2. **Phase A:** A0 FP32 3회 → A1 모듈 단독 → A2 디코딩·전달 → A3 동시 vs 단독합 → A4 메모리 누적 → A5 YAMNet 스레드. → 우선순위 확정 보고.
3. **Phase B:** B1 R(2+1)D → B2 CLIP → B3 YAMNet, 각 x.1 정확도 → x.2 단독 → x.3 파이프라인 → x.4 동시 메모리. 정확도 탈락 시 중단.
4. **Phase C:** 누적 조합 → 60분 e2e 대조 → Linux 서버 반복(가능 시).
5. **마감:** 최종 보고서, 대시보드 완성, 결정 로그·허브 갱신, 이슈 #45 체크리스트 갱신.

## 6. 반드시 기록할 것

| 대상 | 기록 내용 | 위치 |
|---|---|---|
| 실행 1회 | 결과 JSON(스키마: 순서 문서 §5): 시간, 단계별 시간, cgroup/RSS peak, CPU·메모리 시계열, 정확도 지표 | `docs/reports/261124-11-quantization-experiments/<exp_id>-<variant>-<run>.json` |
| 환경 지문 | git 커밋, 브랜치, Docker 이미지 ID, 라이브러리 버전, CPU 한도, 스레드 env, 실행 전 호스트 부하, 캐시 상태(cold/warm) | 각 결과 JSON의 `env_fingerprint` |
| 모델 | 변환 방식, 보정 목록 해시, 시드, 모델 파일 크기·sha256, 제외한 연산자 | 결과 JSON + 변환 보고서 |
| 실패 | 명령, 오류, 원인 가설, 재시도 횟수. 지우지 않는다 | `handoff-log.md` |
| 판정 | 모델별 도입/보류/기각과 근거, 허용 기준 대비 값 | 최종 보고서 + 결정 로그 |
| 진행 | 작업별 상태·담당·산출물 경로 | `status.md` |
| 사용자 결정 | 승인받은 설치·기준 수치·방식 | 결정 로그(날짜 포함) |

## 7. 산출물 경로 (확정)

- 결과 JSON: `docs/reports/261124-11-quantization-experiments/` (번호 충돌 시 다음 번호)
- 대시보드: `docs/reports/261124-11-quantization-experiments/dashboard.html`, 생성 도구 `tools/261124-02-quantization-experiments/build_dashboard.py` (기존 `tools/261124-01-build-cpu-1gb-dashboard.py`는 수정하지 않고 스타일·함수를 가져와 쓴다)
- 최종 보고서: `docs/reports/261124-11-quantization-experiments/final-report.md`
- 변환 모델: `runs/quantization/` (로컬 전용)
