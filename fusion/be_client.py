"""BE로 Fusion 진행 상황과 결과를 전송하는 클라이언트(인증 없음, 표준 라이브러리만 사용).

명세: docs/plans/261111-02-fusion-result-storage-api.yaml
"""

import json
import os
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from urllib.parse import quote

# CONTRACT: BE 주소는 `/api/v1`까지 포함한다. 비어 있으면 전송을 끈다.
BASE_URL = os.environ.get("FUSION_BE_BASE_URL", "").rstrip("/")  # 예: https://host/api/v1
# ASSUMPTION: 30초는 BE 응답 시간을 모르는 상태의 기본값. BE 확정 후 조정한다.
TIMEOUT = float(os.environ.get("FUSION_BE_TIMEOUT_SECONDS", "30"))
# ASSUMPTION: 5회(약 15초 백오프)는 BE 재시도 규칙 미확정 상태의 기본값.
RESULT_ATTEMPTS = int(os.environ.get("FUSION_BE_ATTEMPTS", "5"))
# WHY: 진행 보고는 부가 정보라 짧게 재시도하고 분석 흐름을 오래 막지 않는다.
PROGRESS_ATTEMPTS = 2
# WHY: PUT은 같은 ID를 교체 저장(멱등)해서 일시 오류만 재시도해도 중복 저장이 없다.
RETRYABLE = {429, 500, 502, 503, 504}


class DeliveryError(Exception):
    """DB에 남기는 안정적인 전송 오류 코드(be_http_404, be_unreachable)."""

    def __init__(self, code: str):
        super().__init__(code)
        self.code = code


def enabled() -> bool:
    return bool(BASE_URL)


def _put(be_analysis_id: str, resource: str, body: dict, attempts: int) -> None:
    # CONSTRAINT: ID는 URL 경로에 들어가므로 반드시 인코딩한다.
    url = f"{BASE_URL}/analyses/{quote(be_analysis_id, safe='')}/{resource}"
    data = json.dumps(body, ensure_ascii=False).encode("utf-8")
    request = urllib.request.Request(
        url, data=data, method="PUT", headers={"Content-Type": "application/json"})
    # ASSUMPTION: 백오프 1초 시작, 2배씩 증가, 상한 30초는 BE 부하 규칙 미확정 값.
    delay = 1.0
    for attempt in range(1, attempts + 1):
        wait = delay
        try:
            with urllib.request.urlopen(request, timeout=TIMEOUT):
                return
        except urllib.error.HTTPError as exc:  # URLError보다 먼저 처리
            code = f"be_http_{exc.code}"
            retry_after = exc.headers.get("Retry-After", "")
            # CONSTRAINT: 오류 응답도 소켓을 닫아야 연결이 새지 않는다.
            exc.close()
            if exc.code not in RETRYABLE:
                raise DeliveryError(code) from exc
            if retry_after.isdigit():
                # CONSTRAINT: BE가 준 대기 시간이 길어도 worker를 60초 넘게 막지 않는다.
                wait = min(int(retry_after), 60)
        except OSError:  # URLError, 타임아웃, 연결 거부
            code = "be_unreachable"
        if attempt == attempts:
            raise DeliveryError(code)
        time.sleep(wait)
        delay = min(delay * 2, 30)


def send_result(be_analysis_id: str, payload: dict) -> None:
    """Fusion 서비스 payload v1.0을 BE에 저장한다. 실패하면 DeliveryError."""
    _put(be_analysis_id, "fusion-result", payload, RESULT_ATTEMPTS)


def report_progress(be_analysis_id: str, status: str, stages: dict | None = None,
                    error_code: str | None = None) -> None:
    """진행 상태를 BE에 알린다. 실패는 로그만 남기고 삼킨다."""
    body = {
        # CONTRACT: status는 running, completed, failed 중 하나.
        "status": status,
        "stages": stages or {},
        "error_code": error_code,
        "updated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }
    # WHY: 진행 보고 실패로 분석 결과가 버려지면 안 되므로 예외를 전파하지 않는다.
    try:
        _put(be_analysis_id, "fusion-progress", body, PROGRESS_ATTEMPTS)
    except DeliveryError as exc:
        print(f"BE progress report failed for {be_analysis_id}: {exc.code}", flush=True)
