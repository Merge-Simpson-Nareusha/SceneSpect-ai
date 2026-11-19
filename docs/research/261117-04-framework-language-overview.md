# 기술 스택 아키텍처

## 시스템 구성

```mermaid
flowchart LR
    Client[사용자 / 호출 시스템]
    Nginx[Nginx]

    subgraph Compose[Docker Compose]
        API[Fusion API<br/>FastAPI · Uvicorn]
        Queue[(SQLite 작업 DB)]
        Volume[(공유 데이터 볼륨<br/>입력 영상 · 분석 결과)]

        subgraph Worker[Fusion Worker · Python]
            Split[장면 분할<br/>Transformers CLIP · OpenCV]
            Vision[영상 분석<br/>PyTorch · R(2+1)D-18]
            Speech[음성 전사<br/>faster-whisper · Silero VAD]
            Audio[오디오 분석<br/>TensorFlow Hub · YAMNet]
        end
    end

    Client --> Nginx --> API
    API <--> Queue
    API <--> Volume
    Worker <--> Queue
    Worker <--> Volume
    Worker --- Split
    Worker --- Vision
    Worker --- Speech
    Worker --- Audio
```

## 프레임워크·서비스

| 구분 | 기술 |
|---|---|
| API 서비스 | FastAPI · Uvicorn |
| 영상 모델 | PyTorch · TorchVision · R(2+1)D-18 |
| 장면 분석 | Hugging Face Transformers · CLIP · OpenCV |
| 음성 분석 | faster-whisper · CTranslate2 · Silero VAD |
| 오디오 분석 | TensorFlow · TensorFlow Hub · YAMNet |
| 미디어 처리 | FFmpeg · ffprobe · OpenCV · soundfile |
| 작업 저장소 | SQLite · Docker named volume |
| 배포·런타임 | Docker Compose · NVIDIA CUDA/cuDNN · Nginx |

## 언어·설정 형식

| 구분 | 기술 |
|---|---|
| 주 구현 언어 | Python |
| 검토 도구 화면 | HTML · CSS · JavaScript |
| 실행 스크립트 | Shell |
| 구성·데이터 형식 | YAML · JSON · JSONL |
