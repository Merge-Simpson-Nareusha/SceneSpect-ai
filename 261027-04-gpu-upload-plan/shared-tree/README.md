# shared/multimodal-fusion (GPU 서버 업로드 루트)

| 경로 | 내용 | 출처 |
|---|---|---|
| code/shot_split | 숏 분할 (CLIP+HSV) | feat/pyscenedetect |
| code/speech | 오디오 추출·VAD·Whisper 전사 | feat/py-voice-detect |
| code/audio_events | YAMNet (미구현, 인터페이스만) | 신규 |
| code/fusion | PTS·숏 어댑터·evidence·run.py | 신규 |
| code/r2plus1d_training | R(2+1)D-18 모델·추론 | 이 저장소 |
| models/ | 가중치. 서버에서 인터넷 없이 로드 | 계획 문서 §3 |
| hf-cache | `HF_HOME` (CLIP·Whisper 오프라인 캐시) | |
| samples/videos | 스모크 테스트 영상 소수 | |
| outputs | 실행 결과 JSON (업로드 대상 아님) | |
