# 통합용 전사 함수

`whisper_integration.py`는 다른 프로젝트에 복사할 수 있는 독립 파일입니다.

```python
from whisper_integration import transcribe_file

transcript = transcribe_file("영상.mp4", output_dir="outputs/영상")
print(transcript["text"])
# 일반 Whisper 전사만 쓰려면 use_vad=False를 전달합니다.
```

반환값은 text, segments(start/end/text), txt_path, srt_path입니다. import 시 실행하지 않으며 기존 requirements.txt의 Whisper 의존성을 사용합니다. 기존 Python 모듈 파일은 변경하지 않았습니다.
