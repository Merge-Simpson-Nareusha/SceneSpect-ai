# 실사 폭력 영상 데이터셋 구축 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 권한이 확인된 실제 영상 구간만 사용해 R(2+1)D-18 호환 폭력/비폭력 클립과 검증 가능한 Manifest를 만든다.

**Architecture:** `sources.json`은 원본 접근·권한·메타데이터의 단일 기록으로 사용한다. 사람이 승인한 시간 구간만 `build_clips.py`가 FFmpeg로 추출하고, `validate_dataset.py`가 디코딩·해시·입력 규격·split 누수를 검증해 Manifest를 만든다. 권한이 확인되지 않은 원본은 다운로드·라벨링·클립 생성 대상에서 제외한다.

**Tech Stack:** Python 3.12 표준 라이브러리, FFmpeg/ffprobe, JSON/CSV, 기존 `.venv`의 PyTorch/torchvision/Ultralytics는 선택적 검증·Pose 점검에만 사용한다.

**Spec:** 사용자 제공 실사 폭력 영상 데이터셋 구축 요구사항(2026-10-19 대화)

## Global Constraints

- 실제 영상 확인 없이 정답 라벨을 만들지 않는다.
- 권한이 확인된 영상만 다운로드·가공하며, 권한 불명확 영상은 자동 다운로드하지 않는다.
- 같은 원본 영상 또는 사실상 동일한 재편집본은 하나의 split 그룹으로 둔다.
- 학습·fine-tuning은 이번 작업 범위에서 제외한다.
- 기존 프로젝트의 무관한 코드와 사용자 기존 변경사항은 수정하지 않는다.

## Review Focus

- 권한이 `unconfirmed`인 YouTube 원본이 실수로 다운로드되지 않는가 — source gate 테스트.
- 동일 원본의 clip이 split을 가로지르지 않는가 — group leakage 테스트.
- FFmpeg가 만든 파일이 실제로 디코딩 가능한가 — ffprobe/프레임 검증.
- 현재 결정된 Kinetics native 16×112 입력 계약이 코드·문서·smoke test에 일관되게 반영되는가.
- 판정 보류 구간이 학습 라벨로 들어가지 않는가 — `review_status` gate 테스트.

---

### Task 1: 원본 조사와 권한 게이트 기록

**Files:**
- Create: `261019-02-violence-dataset/sources/sources.json`
- Create: `261019-02-violence-dataset/records/SOURCE-ACCESS.md`
- Create: `261019-02-violence-dataset/records/MODEL-COMPATIBILITY.md`

**Interfaces:**
- Produces: source ID, URL, public metadata, permission status, source group, and blocked reason consumed by later scripts.

- [x] YouTube 공개 메타데이터와 로컬 저장소의 R(2+1)D-18 코드·checkpoint 기록을 대조한다.
- [x] 사용자 확인 권한을 `permission_status=confirmed`와 `rights_basis`로 세 원본에 기록하고 다운로드했다.
- [x] first RWF-2000 baseline의 학습 계약을 Kinetics native 16 frames/112×112로 정정하고, third-party checkpoint의 32 frames/224×224는 별도 비교 이력으로 분리한다.
- [x] 원본 영상 3개만으로 신뢰 가능한 train/val/test 분할이 불가능하다는 판단을 기록한다.

### Task 2: 승인 구간 기반 클립 추출기

**Files:**
- Create: `261019-02-violence-dataset/scripts/build_clips.py`
- Create: `261019-02-violence-dataset/annotations/segments.template.jsonl`
- Create: `261019-02-violence-dataset/README.md`

**Interfaces:**
- Consumes: `sources.json`, a human-reviewed JSONL segment file, and local authorized source videos.
- Produces: `clips/<label>/<clip_id>.mp4` and clip metadata without inventing labels or downloading URLs.

- [x] `permission_status != confirmed` 또는 `review_status != approved`인 source/segment는 명확한 오류로 거부한다.
- [x] `label`은 `0`/`1`만 허용하고 start/end는 source duration 범위를 벗어나지 않게 검증한다.
- [x] FFmpeg 추출 시 원본은 덮어쓰지 않고, clip별 메타데이터와 SHA-256을 기록한다.
- [x] 사람이 입력할 수 있도록 폭력·비폭력·보류 구간 템플릿과 판단 기준을 README에 둔다.

### Task 3: Manifest 및 데이터셋 검증기

**Files:**
- Create: `261019-02-violence-dataset/scripts/validate_dataset.py`
- Create: `261019-02-violence-dataset/manifests/manifest.jsonl`
- Create: `261019-02-violence-dataset/records/VALIDATION-RECORD.md`

**Interfaces:**
- Consumes: extracted clips and approved segment metadata.
- Produces: manifest fields `source_video_id`, `clip_id`, `start_sec`, `end_sec`, `label`, `split`, `file_path`, plus validation summary.

- [x] clip 존재·읽기 가능성·duration·frame rate·resolution을 ffprobe와 ffmpeg로 검사한다.
- [x] source group 단위 split 중복과 duplicate SHA-256을 검사한다.
- [x] 사용자 결정으로 Kinetics native 16×112 입력 계약을 확정하고, third-party checkpoint의 32×224 기록은 비교 이력으로 분리해 남긴다.
- [x] 템플릿/미승인 라벨을 거부하고, 검증 결과를 summary에 기록한다.

### Task 4: Pose Detection 보조 검토와 최종 문서

**Files:**
- Create: `261019-02-violence-dataset/scripts/pose_probe.py`
- Modify: `261019-02-violence-dataset/README.md`
- Create: `261019-02-violence-dataset/records/POSE-REVIEW.md`
- Create: `261019-02-violence-dataset/records/FINAL-REPORT.md`

**Interfaces:**
- Consumes: locally authorized clips only; never consumes labels to create labels.
- Produces: pose detection availability/occlusion notes as auxiliary evidence, not action labels.

- [x] Pose probe 결과와 실행 가능 조건을 기록했다.
- [x] 사용자의 결정에 따라 Pose 정밀검토는 현재 작업 우선순위에서 제외한다.
- [x] 최종 보고서에 원본 수, clip 수/분포, split, 라벨 검토, 전처리 호환성, pose 가능성, 실패 원인을 사실대로 기록한다.

## Execution Note

사용자가 세 원본에 대한 라이선스 사용 허가를 확인했다. 따라서 원본 다운로드와 처리 자체는 진행하되, 이 확인 내용을 source registry와 최종 기록에 보존한다.
