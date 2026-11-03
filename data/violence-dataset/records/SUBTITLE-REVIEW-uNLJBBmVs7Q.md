# 튜토리얼 영상 자막 검토 기록

작성일: 2026-10-19
대상: https://www.youtube.com/watch?v=uNLJBBmVs7Q

## 확인한 내용

- 제목: `[SWTT] yt-dlp를 활용한 영상 데이터셋 구축`
- 길이: 754초
- 채널: Software Tool Time
- 라이선스 메타데이터: Creative Commons Attribution license
- 영상 파일은 다운로드하지 않았다.
- 한국어 원본/자동 자막을 받아 전체 구간을 읽었다.

자막의 핵심 내용은 폭력 행동 라벨링이 아니라 다음 수집 절차다.

1. Python 3.8 이상, YouTube Data API v3 key, yt-dlp, FFmpeg를 준비한다.
2. API key와 FFmpeg 경로를 `.env`에 둔다.
3. 여러 YouTube URL을 입력한다.
4. 세 Python 프로그램을 순서대로 실행한다.
5. 댓글, 영상 메타데이터, 영상 파일을 각각 JSON/MP4로 저장한다.
6. FFmpeg가 없거나 경로가 틀리면 영상·오디오가 분리된 채 저장될 수 있다.

## 데이터셋 재구축 판단

이 영상은 현재 폭력 데이터셋의 새로운 영상 원본이나 라벨 근거가 아니다. 영상 안의 예시 URL·코드·댓글 API 응답 스키마가 자막에 충분히 제공되지 않아, 자막만으로 동일한 세 프로그램을 정확히 재구축할 수 없다.

현재 프로젝트에 적용한 범위는 다음으로 제한했다.

- `yt-dlp`와 FFmpeg 존재 여부를 확인했다.
- 튜토리얼 영상의 메타데이터 JSON과 자막을 보관했다.
- 기존 3개 원본의 영상·메타데이터 수집 흐름과 일치하는지 확인했다.
- 댓글 수집은 `YOUTUBE_API_KEY`가 없어 실행하지 않았다.
- 새 폭력 clip, 새 라벨, 새 split은 만들지 않았다.

## 결론

자막 내용 자체는 이해 가능했지만, 이 영상만으로 폭력 데이터셋을 재구축하는 것은 근거가 부족하다. 따라서 여기서 재구축을 중지한다. 댓글 수집을 추가하려면 사용자가 API key를 직접 환경변수로 제공하고, 별도의 댓글 개인정보·보관 정책을 확정해야 한다.

메타데이터 원본은 `sources/metadata/uNLJBBmVs7Q.info.json`, 자막 원본은 `sources/subtitles/uNLJBBmVs7Q.ko-orig.srt`와 `uNLJBBmVs7Q.ko.srt`다.
