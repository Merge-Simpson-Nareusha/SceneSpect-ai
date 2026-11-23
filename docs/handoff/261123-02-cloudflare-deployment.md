# Fusion API Cloudflare 배포 (Tunnel 방식)

- 기준일: 2026-11-23
- 상태: 구성 파일만 준비했고 **실제 터널 생성·배포는 하지 않았다.** 서버·Cloudflare 계정 정보가 필요하다.
- 선택 근거: Fusion API는 SQLite 큐, PyTorch/Whisper/YAMNet worker, 376MB 체크포인트가 필요해 Cloudflare Workers/Pages에서 직접 실행할 수 없다. 분석 서버는 기존 `compose.yaml` 그대로 두고 **Cloudflare Tunnel이 도메인과 TLS를 앞단에서 맡는다.**
- 연계 문서: [`261111-01-fusion-api-deployment-handoff.md`](261111-01-fusion-api-deployment-handoff.md)(서버 준비), [`261123-01-fusion-api-consumer-contract.md`](261123-01-fusion-api-consumer-contract.md)(응답 계약)

```text
Client → Cloudflare(TLS, WAF, Rate limit, Access) → cloudflared → nginx:80 → api:8000
                                                                          └→ worker(GPU)
```

## 1. 이 PR이 추가한 것

| 파일 | 내용 |
|---|---|
| `compose.cloudflare.yaml` | `cloudflared` 서비스. `CLOUDFLARE_TUNNEL_TOKEN`이 없으면 `config`가 실패한다. 포트는 공개하지 않는다(outbound 연결만). |
| `.env.example` | `CLOUDFLARE_TUNNEL_TOKEN=` 항목 추가 |

## 2. 배포 절차

1. 서버 준비는 `261111-01` 문서 §1~2를 따른다 (체크포인트, GPU, `.env`).
2. Cloudflare Zero Trust → Networks → Tunnels에서 터널을 만들고 토큰을 `.env`의 `CLOUDFLARE_TUNNEL_TOKEN`에 넣는다. 토큰은 Git·채팅에 넣지 않는다.
3. 터널의 Public Hostname을 추가한다: 예) `fusion-api.<도메인>` → 서비스 `HTTP` `nginx:80`.
4. 기동:

```sh
docker compose -f compose.yaml -f compose.gpu.yaml -f compose.cloudflare.yaml up -d --build
docker compose -f compose.yaml -f compose.gpu.yaml -f compose.cloudflare.yaml logs --tail=50 cloudflared
curl -fsS https://fusion-api.<도메인>/health
```

5. 인증 확인: 키 없이 `POST /v1/analyses`가 401인지, 키를 넣으면 202인지 확인한다.

`FUSION_BIND_ADDRESS`는 `127.0.0.1`로 유지한다. 터널이 내부 네트워크로 nginx에 붙으므로 호스트 포트를 외부에 열 필요가 없다.

## 3. 배포 전에 결정해야 할 것

| 항목 | 내용 |
|---|---|
| **업로드 크기** | Cloudflare 프록시는 요금제별 요청 본문 상한이 있다. 알고 있는 값은 Free/Pro 100MB, Business 200MB, Enterprise 500MB이나 **이 PR에서 공식 문서로 재확인하지 못했다.** 현재 앱 상한 2GiB와 nginx `client_max_body_size 2g`는 그대로이므로, 요금제 상한을 넘는 영상은 Cloudflare에서 거부된다. 큰 영상이 필요하면 R2 presigned 업로드 등 구조 변경이 필요하며 이 PR 범위 밖이다. |
| **`/docs`, `/openapi.json`** | 앱이 항상 연다. 공개할 필요가 없으면 Cloudflare Access 또는 WAF 규칙으로 해당 경로를 막는다. |
| **속도 제한** | Cloudflare Rate limiting 규칙을 `/v1/analyses` POST에 적용한다. 앱의 큐 상한(20건, 초과 시 429)은 별개로 유지된다. |
| **인증** | 앱 Bearer 키는 단일 공유 키다. 호출자를 구분하려면 Cloudflare Access(서비스 토큰)를 앞에 둔다. |
| **응답 시간** | 업로드는 202를 즉시 돌려주고 분석은 비동기라 프록시 타임아웃에 걸리지 않는다. 업로드 자체가 오래 걸리는 큰 파일의 한계는 위 크기 항목에서 다룬다. |
| **이미지 태그** | `compose.cloudflare.yaml`은 `cloudflare/cloudflared:latest`다. 운영 전 검증된 태그로 고정한다. |

## 4. 원복

`-f compose.cloudflare.yaml` 없이 다시 `up -d`하면 cloudflared 컨테이너는 고아로 남으므로 `docker compose ... rm -sf cloudflared`로 제거한다. 토큰이 노출되면 Cloudflare 대시보드에서 터널 토큰을 재발급하고 `.env`를 교체한다. `job-data`, `model-cache` 볼륨은 삭제하지 않는다.

## 5. 확인하지 않은 것

- 실제 터널 연결, 도메인, Cloudflare 요금제와 본문 크기 상한
- GPU 서버에서의 기동 (compose 문법만 `docker compose config`로 확인)
