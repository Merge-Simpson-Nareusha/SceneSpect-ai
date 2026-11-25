# scene_split 2배 원인 격리 (이슈 #47, Wave 2c)

## 결론 (측정 근거)
- **확인된 원인**: `--network none`에서 `CLIPProcessor.from_pretrained`가 HF 허브 조회를 하다 이름 해석 실패 후 재시도(1+2+4+8+8초)한다. 로그에 3묶음(15줄), `clip_processor_load_s` 약 70초. `HF_HUB_OFFLINE=1`·`TRANSFORMERS_OFFLINE=1`로 0.7~1.3초가 된다(C0→C1). 기준선 워커는 네트워크가 연결된 compose 네트워크였으므로 이 대기가 없었던 것으로 **추정**(기준선 당시 허브 응답 시간은 기록 없음).
- **미설명 잔차**: 수정 후에도 scene_split 150~168초(기준선 112.8초, +33~49%). 원인 변수 ②③④는 영향이 없었다. 잔차는 CLIP 임베딩 구간(`clip_embed_s` 113~153초, 94배치)이며 호스트 load 3~7 구간의 간섭 또는 기준선 실행 시점의 호스트 상태 차이 가능성(미확인).
- 수정: `run_pipeline.py` 기본 환경변수에 `HF_HUB_OFFLINE=1`, `TRANSFORMERS_OFFLINE=1` 추가. 가중치 다운로드 없음.

## 기준선 워커(`merge-simpson-worker-1`, `docker inspect`) 대비 하네스 차이
| 항목 | 기준선 워커 | 하네스 | 영향 검증 |
|---|---|---|---|
| cpus | NanoCpus 4e9 | `--cpus=4` | 같음 |
| 스레드 env | OMP/MKL/OPENBLAS/TF_INTRAOP=4, TF_INTEROP=1 | 동일 | ⑤ 같음(inspect). 컨테이너 안 `torch.get_num_threads()`=4 (`stage_detail_s.torch_threads`) |
| HF_HOME / TFHUB / FUSION_* / WHISPER_* | 동일 값 | 동일 | 같음 |
| HF 오프라인 env | 없음 | (수정 전 없음, 수정 후 `HF_HUB_OFFLINE=1`) | **C0→C1에서 약 70초 제거** |
| 네트워크 | `merge-simpson_default`(bridge) | `--network none` | C4(+bridge)에서 추가 변화 없음(오프라인 env 상태) |
| cap_drop / no-new-privileges | ALL / true | 동일 | C4(제거)에서 변화 없음 |
| 영상 입력 | `job-data` 볼륨(`/data`) | macOS 바인드 마운트 `:ro` | ② C2(tmpfs 복사)에서 변화 없음 |
| work 디렉터리 | `job-data` 볼륨 하위 | tmpfs 3g | scene_split은 work를 쓰지 않음 |
| `/cache`·`/app/speech/work` | 볼륨 rw | 같은 볼륨 `:ro` | ③ C3(HF 캐시 tmpfs 복사)에서 로드 시간 변화 없음(C1 0.7~1.3초 → 0.7~0.8초) |
| 이미지·platform | `fusion-api:local`, linux/amd64 | 동일 | 같음 |
| 프로세스 구조 | 장기 실행 worker → `fusion.run` 서브프로세스 | 일회성 컨테이너 → `fusion.run`(래퍼) | 단계 시간은 `fusion.run` 안 측정이라 영향 없음 |

## 조건별 측정 (래퍼 `harness/wrap_scene_split.py`, pilot-5min, 조건당 run 순서대로 표기, 초)
| 조건 | n | scene_split | CLIP 로드 | CLIP 임베딩(94배치) | 디코딩·HSV·리사이즈 | RSS 피크(MiB) |
|---|---:|---|---|---|---|---|
| C0 A0 설정(허브 온라인 시도, `--network none`) | 2 | 227.2 / 220.4 | 70.6 / 70.3 | 121.6 / 117.6 | 29.5 / 28.4 | 1302 / 1309 |
| C1 = C0 + `HF_HUB_OFFLINE=1`, `TRANSFORMERS_OFFLINE=1` (① 로드 분리) | 2 | 151.5 / 168.5 | 1.3 / 0.7 | 113.6 / 136.7 | 27.5 / 27.7 | 1285 / 1325 |
| C2 = C1 + 영상 tmpfs 복사 (②) | 2 | 155.0 / 155.6 | 0.6 / 0.7 | 122.2 / 122.7 | 28.5 / 28.5 | 1295 / 1295 |
| C3 = C1 + HF 캐시 tmpfs 복사 (③) | 2 | 190.4 / 146.6 | 0.8 / 0.7 | 153.2 / 115.2 | 29.2 / 27.4 | 1270 / 1271 |
| C4 = C1 + cap-drop·no-new-privileges 제거 + bridge (④, 1회) | 1 | 153.0 | 0.8 | 120.2 | 28.0 | 1295 |
| (참고) 기준선 scene_split | 1 | 112.8 | – | – | – | – |

- 같은 조건 안 편차: C1 151.5↔168.5, C3 190.4↔146.6(임베딩 구간 115~153). 호스트 load(10초 간격 `_raw/A2-iso-*/load.log`)는 3~7 사이에서 변했다.
- 임베딩 단계 평균 CPU(docker stats): C0 약 245%(허브 대기 포함), C1~C4 약 320~360%.
- 디코딩·HSV·리사이즈(`decode_prep_s`)는 모든 조건에서 27~30초로 일정(C1 기준 단계의 약 17~18%).
- 1회 제한: C4는 브리프대로 1회. C2·C3는 2회씩.

## 수정 후 전체 파이프라인 재측정 (A0b, 1회)
`A0b-fp32-pilot-5min-r01.json`: elapsed 421.5초(기준선 351.3, +20.0%), scene_split 153.4초(+36%), speech 91.8초(-33%), video_score 234.8초(+14.6%), audio_events 23.1초(+30%). 전체 합은 ±20% 경계(+20.0%)이고 scene_split 단독은 ±20%를 넘는다. 시작 load 2.93.
