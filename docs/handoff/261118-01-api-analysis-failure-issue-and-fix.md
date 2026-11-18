# Fusion API 분석 실패: 이슈 초안과 별도 해결 기록

상태: [GitHub 이슈 #41](https://github.com/Merge-Simpson-Nareusha/SceneSpect-ai/issues/41) 등록 완료. 수정 전용 커밋이 원격에 반영되기 전이라 이슈는 열어 둠.

## GitHub 이슈 초안

**등록 제목:** `[Fusion API] YAMNet Tensor 인덱싱 오류로 분석 요청 실패`

### 현상

신규 영상을 Fusion API로 분석하면 장면 분할, 영상 점수화, Whisper 전사 뒤 YAMNet 음향 분석에서 작업이 `analysis_failed`로 끝난다. Worker 로그에는 다음 오류가 남는다.

```text
TypeError: Only integers, slices (`:`), ellipsis (`...`), tf.newaxis (`None`)
and scalar tf.int32/tf.int64 tensors are valid indices, got [6, 9, 11, 352, 461]
```

### 원인

`audio_events/yamnet.py::_scores()`가 TensorFlow EagerTensor에 Python 정수 목록을 열 인덱스로 직접 전달했다. TensorFlow의 이 인덱싱 형태는 허용되지 않아 API 작업이 실패했다.

### 재현 범위

- API 입력: `Spoken_Words.webm` (20.2초, VP8/Vorbis)
- 실패 단계: YAMNet 점수 열 추출
- 장면 분할, 오디오 추출, Whisper 전사는 완료됨

## 별도 해결 기록

이슈 원인 수정은 API 핸들러나 `fusion.run` 흐름을 바꾸지 않고 공통 YAMNet 헬퍼 `_scores()`에서 처리했다. TensorFlow 텐서를 NumPy 배열로 변환한 다음 기존 Python 정수 목록으로 열을 선택하도록 변경했다. 신규 패키지나 API/Whisper/영상 모델 의존성은 추가하지 않았다. 이 헬퍼를 공유하는 `run()`과 `patches_by_shot()` 양쪽 경로에 수정이 적용된다.

- 해결 전용 커밋(현재 로컬): `e87922d` (`fix: YAMNet API Tensor 인덱싱 오류 수정`)
- 성능·보고서 작업 커밋(독립): `12122ed` (`feature: Fusion worker 성능 계측과 신규 영상 보고서 추가`)
- 해결 댓글: https://github.com/Merge-Simpson-Nareusha/SceneSpect-ai/issues/41#issuecomment-6973148694
- 워커 이미지 재빌드·재기동 후 같은 영상을 API로 재실행: `succeeded`
- 결과: YAMNet 패치 35개 생성, 요청 전체 218.77초
- 별도 회귀 테스트는 실행하지 않음. 실제 API 재실행과 Python 구문 검사를 확인함.

### 이슈/수정의 경계

- 이슈는 API 요청에서 관찰된 실패와 원인만 추적한다.
- 해결은 YAMNet 텐서 출력 변환 한 곳에 한정하며, CPU 할당·성능 계측·대시보드 작업을 해결의 선행 조건으로 두지 않는다.
- 수정은 보고서 작업과 별도의 로컬 커밋으로 분리했다. 이슈 본문은 실패 현상과 원인, 댓글은 해결 방법과 검증을 담는다. 원격 push 후 이슈를 닫을 수 있다.
