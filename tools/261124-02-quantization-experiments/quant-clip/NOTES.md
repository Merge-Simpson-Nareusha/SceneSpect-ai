# W4 장면 분할 경로 사실 정리 (읽은 코드 기준)

- 진입: `shot_split/api.py: detect()` -> `CLIPModel.from_pretrained("openai/clip-vit-base-patch32")`(config.MODEL_NAME), `detect_video_changes` -> `merge_nearby_candidates` -> `refine_candidates`. 반환은 컷 시각 목록과 길이. `fusion/run.py`가 이 컷으로 숏을 만든다.
- 샘플링: 프레임을 순차 디코드하며 `INTERVAL=0.2`초마다 1프레임(`timestamp+1e-6 >= next_sample_time`). 224x224 `INTER_AREA` 리사이즈 -> RGB -> `CLIPProcessor` -> `model.get_image_features` 를 `BATCH_SIZE=16` 배치로, L2 정규화(`_embed_batch`). 같은 프레임에서 HSV 32x32 히스토그램(`utils.get_histogram`)도 계산.
- 1차 후보(`_candidate_from_pair`, 인접 샘플 쌍): `sim = <emb_prev, emb>`, `hist = Bhattacharyya(hist_prev, hist)`. 후보 조건 = `(sim < 0.88 and hist > 0.15) or hist > 0.62`. 점수 `0.6*(1-sim)+0.4*hist`.
- 병합: 시각 간격 <= `MERGE_WINDOW=0.35`초 후보를 묶어 점수 최대 1개. 2차 정밀: 후보 +-0.25초를 원본 프레임에서 `0.6*hist + 0.4*픽셀차`로 재탐색(임베딩 미사용), 다시 병합. 즉 **CLIP 임베딩은 1차 후보 생성(임계 0.88, 단독 아님)에만 영향**, 컷 위치는 2차 정밀이 정한다.
- 따라서 int8 영향 경로: 코사인 유사도가 0.88 부근에서 뒤집히며 후보가 늘거나 줄어드는 것. HSV만으로 통과하는 컷(hist>0.62)은 CLIP과 무관.
- 래퍼 방식(`accuracy.py`): `shot_split.detector._embed_batch`만 monkeypatch(기록 후 변형별 임베딩 재생)하고 나머지는 원래 함수를 그대로 호출. `shot_split/` 파일 수정 없음.
- ONNX 범위: `get_image_features`(vision_model + visual_projection)만. 전처리(CLIPProcessor)·정규화·HSV는 그대로 torch/numpy. 변환본은 MatMul(97개)만 동적 int8 대상(모델에 Gemm 없음).
