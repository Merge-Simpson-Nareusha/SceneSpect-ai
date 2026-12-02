# Fusion E2E 평가 입력

- 합계: 980,718,365 bytes (0.981 GB / 935.3 MiB), 폭력 473,127,370 bytes / 비폭력 507,590,995 bytes (클래스별 용량 차이 6.8%). 각 35분이며 오디오 트랙을 유지했다.
- 사용자 확인 사용 권한이 기록된 YouTube 출처다. 원본 URL, 업로더, 라이선스/권한 근거, 추출 시각, 출력 크기·SHA-256은 `manifest.csv`에 있다.
- 폭력: `88OLSM9Rxf8` 격투 경기 00:00–35:00. 비폭력: `94S3w376w90` 서울 야간 산책 00:00–35:00. 원본 추출물은 각기 다른 코덱을 유지했고 오디오를 포함했다.
- 각 입력에서 0, 5, 10, 15, 20, 25, 30분 프레임을 점검했다. 라벨은 source-level proxy이며 개별 숏 전체를 사람이 분류한 ground truth가 아니다. 정확도 지표는 탐색용이다. 비폭력 출처의 기존 타임라인 annotation도 AI provisional이다.
- `raw/` 두 클립은 원본에서 35분씩 추출한 입력이다. `.gitignore`로 Git 추적을 막고 `manifest.csv`에 파일 SHA-256을 고정했다.

## 별도 정규화·결합본

- 이 폴더에는 `normalized/`의 별도 인코딩본과 `composed/261130-03-balanced-1gb.mp4`도 있다. `composed/concat.ffconcat`은 비폭력 35분 뒤 폭력 35분을 잇는다.
- 원본 코덱/해상도가 달라 두 쪽을 모두 H.264 1280×720 30fps·AAC 48kHz stereo로 재인코딩했다. FFmpeg 설정: `fps=30,scale=1280:720:force_original_aspect_ratio=decrease,pad=1280:720:(ow-iw)/2:(oh-ih)/2,setsar=1`, libx264 veryfast 1800k target, AAC 128k. 이어 붙일 때는 stream copy를 사용했다.
- 결합본은 1,014,935,711 bytes, 4,200.021354초다. 비폭력은 0–2,100초, 폭력은 2,100–4,200.021초다. 출력 및 정규화 입력 SHA-256은 `261130-03-composite-manifest.csv`에 기록했다.
- 첫 FP32 warm-up 시도는 임시 코드 스냅샷이 별도 Whisper model cache 경로를 찾지 못해 실패했다. 기존 Hugging Face 캐시를 두 임시 스냅샷에 연결해 두 warm-up을 성공적으로 마쳤다. 본 측정은 버전별 2회씩 완료했고, 사용자 지시에 따라 3회차는 실행하지 않았다.
- 성공한 본 측정 결과는 각 16개 샷, threshold 0.5를 사용했고 네 실행 모두 같은 샷 경계를 만들었다. 로컬 호스트의 scene-split CPU 편차 때문에 FP32 반복은 25.4–49.7분, QDQ는 24.8–32.8분이었다. 세부 측정은 `docs/reports/261130-04-fusion-e2e-results.md`에 있다.
- `normalized/`와 `composed/` 영상도 로컬 전용이며 Git에서 제외한다. 원본 권한·시간 구간·source-level 라벨 근거는 `manifest.csv`의 두 source 행을 기준으로 한다.


## 후속 별도 재검증

위의 70분 정규화 합본·2회 비교와 별도로, 원본 35분 파일 두 개를 합치지 않은 3회 반복 비교를 수행했다. 조건과 결과는 [`261130-05-fusion-e2e-rerun.md`](../../docs/reports/261130-05-fusion-e2e-rerun.md)에 기록되어 있다. 합본 실험이 사용자의 요청으로 2회에서 끝났다는 과거 기록은 이 후속 원본별 재검증에 적용되지 않는다.
