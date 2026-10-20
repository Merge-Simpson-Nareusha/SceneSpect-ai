# FiftyOne 로컬 영상 검토

정적 HTML 요약 화면과 별도로, 실제 MP4를 바로 재생하고 Manifest 필드로 필터링하려면 FiftyOne App을 사용한다. FiftyOne은 `fo.Sample(filepath=...)`의 로컬 비디오를 비디오 샘플로 인식하고 `fo.launch_app(dataset)`으로 웹 App을 연다.

## 실행

저장소 루트에서:

```bash
.venv/bin/python 261019-02-violence-dataset/visualization/launch_fiftyone.py
```

그 다음 브라우저에서 `http://127.0.0.1:5151`을 연다.

App에서 확인하거나 입력할 수 있는 필드:

- `candidate_label`: `violent` / `non_violent`
- `ground_truth`: 사람이 선택하는 최종 라벨
- `quality_flags`: 화질 저하·가림·혼합 행동·잘못된 경계 표시
- `review_note`: 수정·제외 이유
- `split`: `train` / `val` / `test`
- `review_status`: 내보내기 전에는 `unreviewed`, 내보낸 뒤에는 `approved` / `corrected`
- `source_video_id`, `clip_id`, `start_sec`, `end_sec`

## 직접 라벨링하는 방법

1. 왼쪽 위 Saved View에서 `01_short_priority`를 선택한다.
2. 첫 번째 영상을 눌러 확대하고 처음부터 끝까지 재생한다.
3. 오른쪽의 `Annotate` 탭을 누른다.
4. `ground_truth` 항목을 눌러 다음 중 하나를 선택한다.
   - `violent`: 실제 타격·발차기·공격적 몸싸움이 확인됨
   - `non_violent`: 신체 공격이 없음을 확인함
   - `uncertain`: 화질·가림 때문에 판정 불가능
   - `excluded`: 잘못 잘린 영상 등 학습에 사용할 수 없음
5. 화질이나 경계 문제가 있으면 `quality_flags`를 선택하고 `review_note`에 이유를 적는다.
6. 다음 영상으로 이동한다. 변경 내용은 FiftyOne 데이터베이스에 자동 저장된다.

화질이 낮다는 이유로 `non_violent`를 선택하지 않는다. 공격 여부가 보이지 않으면 `uncertain`을 선택한다.

검수가 끝나면 저장소 루트에서 다음 명령으로 확정 라벨만 별도 Manifest에 내보낸다.

```bash
.venv/bin/python 261019-02-violence-dataset/visualization/export_reviews.py --reviewer "검수자 이름"
```

결과는 `manifests/reviewed_manifest.jsonl`에 생성된다. 기존 후보 Manifest는 덮어쓰지 않으며 `unreviewed`, `uncertain`, `excluded` 클립은 결과에서 제외된다.

이 런처는 원본을 복사하거나 변환하지 않는다. Manifest의 실제 `file_path`를 그대로 연결하므로 Clip을 선택하면 로컬 MP4가 FiftyOne에서 재생된다.

공식 참고: [FiftyOne video datasets](https://docs.voxel51.com/user_guide/using_datasets.html), [FiftyOne dataset import](https://docs.voxel51.com/user_guide/import_datasets.html)
