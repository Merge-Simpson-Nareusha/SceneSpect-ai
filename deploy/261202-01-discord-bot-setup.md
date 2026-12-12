# Discord 로컬 배포 봇

이 봇은 이 Mac에서 Discord Gateway에 연결해 `/배포`, `/배포종료` 명령을 받는다. Discord가 로컬 PC에 접속할 공개 포트는 필요하지 않다. Mac과 봇 프로세스가 켜져 있어야 명령을 받을 수 있다.

## 최초 설정

1. Discord Developer Portal에서 애플리케이션과 Bot을 만들고, 앱을 사용할 서버에 `bot` 및 `applications.commands` scope로 초대한다. 봇에는 채널에서 응답할 `Send Messages` 권한이 필요하다. Privileged Gateway Intents는 필요하지 않다.
2. 양자화 브랜치의 ONNX 모델 파일을 확인한다. 저장소 루트에서 이미 만든 모델을 사용할 경우 `.env`에서 모델 디렉터리와 기대 해시를 맞춘다.

   ```dotenv
   FUSION_MODEL_DIR=./runs/quantization/r2plus1d
   FUSION_VIDEO_ONNX_SHA256=07b4bc8ebff1932c8cff31069f214dc3d4f1da75b77539b0b93c42fc06438328
   ```

   모델 파일은 `r2plus1d18-static-pc.onnx`여야 한다. 배포 스크립트는 시작 전에 실제 SHA-256을 비교한다.
3. 서버 ID와 허용할 사용자 ID를 복사하고 저장소 루트 `.env`에 다음 값을 설정한다. 이 파일은 로컬 전용이다.

   ```dotenv
   DISCORD_BOT_TOKEN=봇_토큰
   DISCORD_GUILD_ID=디스코드_서버_ID
   DISCORD_ALLOWED_USER_IDS=허용할_사용자_ID
   ```

   여러 사용자는 쉼표로 구분한다. 키 발급·종료 명령은 지정한 서버와 사용자에게만 허용된다. 설정 후 `.env` 권한을 제한한다.

   ```bash
   chmod 600 .env
   ```
4. 의존성을 설치하고 봇을 실행한다.

   ```bash
   .venv/bin/pip install -r deploy/requirements-discord.txt
   .venv/bin/python deploy/discord_bot.py
   ```

## 명령

- `/배포`: 매번 256비트 난수 API 키를 생성해 루트 `.env`에 권한 `0600`으로 원자적으로 저장한다. `deploy/fusion-deploy.sh`가 QDQ ONNX 해시, worker health, CPU 모드, Swagger와 HTTPS 주소를 확인하면 호출 채널에 주소와 API 키를 공개 출력한다. 배포가 실패하면 키를 출력하지 않는다.
- `/배포종료`: Fusion Compose 서비스만 종료하고 Fusion 포트에 연결된 ngrok 터널만 삭제한다. Compose 볼륨과 작업 데이터는 보존하고 `.env`의 API 키는 비운다. 다른 ngrok 터널은 그대로 둔다.

한 번에 하나의 배포 명령만 실행한다. 종료 후에도 다른 터널을 위해 ngrok 에이전트 프로세스는 유지한다. 시작 시 봇은 명령을 해당 서버에 guild-scoped로 동기화한다.

## 키 공개 범위

배포 결과는 요청한 채널에 공개 메시지로 남는다. 해당 채널을 볼 수 있는 사람은 API 키를 확인할 수 있고, 메시지 기록에도 남으므로 신뢰할 수 있는 제한 채널에서만 사용한다. 사용자 허용 목록은 명령 실행자를 제한하며 결과 메시지의 열람 권한을 제한하지 않는다.

## 자동 실행 (macOS launchd)

`~/Library/LaunchAgents/com.merge-simpson.discord-bot.plist`가 로그인 시 봇을 실행하고(`RunAtLoad`) 죽으면 되살린다(`KeepAlive`). launchd는 PATH가 `/usr/bin:/bin:/usr/sbin:/sbin`뿐이라 봇이 시작할 때 `docker`/`ngrok` 경로를 PATH에 보강한다. Docker Desktop은 로그인 항목에 등록해 함께 시작한다.

```bash
U=gui/$(id -u); L=com.merge-simpson.discord-bot
launchctl bootstrap $U ~/Library/LaunchAgents/$L.plist   # 등록 + 시작
launchctl kickstart -k $U/$L                             # 재시작
launchctl bootout $U/$L                                  # 중지
launchctl disable $U/$L                                  # 자동 실행 해제 (enable로 복구)
tail -f ~/Library/Logs/merge-simpson-discord-bot-error.log
```
