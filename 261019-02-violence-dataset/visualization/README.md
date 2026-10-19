# FiftyOne 로컬 영상 검토

정적 HTML 요약 화면과 별도로, 실제 MP4를 바로 재생하고 Manifest 필드로 필터링하려면 FiftyOne App을 사용한다. FiftyOne은 `fo.Sample(filepath=...)`의 로컬 비디오를 비디오 샘플로 인식하고 `fo.launch_app(dataset)`으로 웹 App을 연다.

## 실행

저장소 루트에서:

```bash
.venv/bin/python 261019-02-violence-dataset/visualization/launch_fiftyone.py
```

그 다음 브라우저에서 `http://127.0.0.1:5151`을 연다.

App에서 확인할 수 있는 필드:

- `candidate_label`: `violent` / `non_violent`
- `split`: `train` / `val` / `test`
- `review_status`: 현재 모두 `ai_provisional`
- `source_video_id`, `clip_id`, `start_sec`, `end_sec`

이 런처는 원본을 복사하거나 변환하지 않는다. Manifest의 실제 `file_path`를 그대로 연결하므로 Clip을 선택하면 로컬 MP4가 FiftyOne에서 재생된다. 최종 라벨 승인이나 학습은 수행하지 않는다.

공식 참고: [FiftyOne video datasets](https://docs.voxel51.com/user_guide/using_datasets.html), [FiftyOne dataset import](https://docs.voxel51.com/user_guide/import_datasets.html)
