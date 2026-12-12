#!/usr/bin/env bash
set -Eeuo pipefail

ROOT=$(cd "$(dirname "$0")/.." && pwd)
ENV_FILE="$ROOT/.env"
fail() { printf 'Fusion deploy: %s\n' "$*" >&2; exit 1; }
[[ -f "$ENV_FILE" ]] || fail "repository .env is missing; configure the local Fusion API key first"
for command in docker curl python3 ngrok; do command -v "$command" >/dev/null || fail "required command not found: $command"; done
for path in Dockerfile requirements-fusion-api.txt compose.yaml fusion shot_split r2plus1d_training speech audio_events deploy/nginx.conf; do
    [[ -e "$ROOT/$path" ]] || fail "required Fusion source is missing: $path"
done

HTTP_PORT=$(python3 - "$ENV_FILE" "$ROOT" <<'PY'
from pathlib import Path
import sys
import hashlib
import re
values = {}
for line in Path(sys.argv[1]).read_text().splitlines():
    if line and not line.lstrip().startswith('#') and '=' in line:
        key, _, value = line.partition('=')
        values[key] = value
if not values.get('FUSION_API_KEY'):
    raise SystemExit('FUSION_API_KEY is empty in .env')
if values.get('FUSION_BIND_ADDRESS', '127.0.0.1') != '127.0.0.1':
    raise SystemExit('Set FUSION_BIND_ADDRESS=127.0.0.1; ngrok is the public ingress')
port = values.get('FUSION_HTTP_PORT', '8080')
if not port.isdigit() or not 1 <= int(port) <= 65535:
    raise SystemExit('FUSION_HTTP_PORT must be between 1 and 65535')
model_dir = Path(values.get('FUSION_MODEL_DIR', './models'))
if not model_dir.is_absolute():
    model_dir = Path(sys.argv[2]) / model_dir
model = model_dir / 'r2plus1d18-static-pc.onnx'
if not model.is_file():
    raise SystemExit(f'Fusion QDQ ONNX model is missing: {model}')
expected_sha256 = values.get('FUSION_VIDEO_ONNX_SHA256', '').lower()
if not re.fullmatch(r'[0-9a-f]{64}', expected_sha256):
    raise SystemExit('FUSION_VIDEO_ONNX_SHA256 must be a 64-character SHA-256')
actual_sha256 = hashlib.sha256(model.read_bytes()).hexdigest()
if actual_sha256 != expected_sha256:
    raise SystemExit(f'Fusion QDQ ONNX SHA-256 mismatch: {actual_sha256}')
print(port)
PY
) || fail "local .env validation failed"

compose=(docker compose --project-name merge-simpson --env-file "$ENV_FILE")
printf 'Building and starting Fusion in local CPU mode on port %s...\n' "$HTTP_PORT"
FUSION_REQUIRE_CUDA=0 "${compose[@]}" up -d --build --force-recreate
deadline=$((SECONDS + 180))
until curl --max-time 5 -fsS "http://127.0.0.1:$HTTP_PORT/health" >/dev/null; do
    (( SECONDS < deadline )) || { "${compose[@]}" ps; fail "Fusion did not become ready"; }
    sleep 3
done
worker_id=$("${compose[@]}" ps -q worker)
[[ -n "$worker_id" ]] || fail "Fusion worker container is missing"
health=$(docker inspect --format '{{.State.Health.Status}}' "$worker_id")
[[ "$health" == healthy ]] || fail "Fusion worker is $health, not healthy"
docker logs --tail 100 "$worker_id" 2>&1 | grep -q 'Fusion worker ready: CUDA=False' || fail "worker did not confirm local CPU mode"
curl --max-time 10 -fsS -o /dev/null "http://127.0.0.1:$HTTP_PORT/docs"

ngrok config check >/dev/null
if ! curl --max-time 2 -fsS http://127.0.0.1:4040/api/tunnels >/dev/null 2>&1; then
    if pgrep -x ngrok >/dev/null 2>&1; then fail "ngrok is running but its local API is unavailable; leaving it untouched"; fi
    nohup ngrok http "$HTTP_PORT" --log stdout >"${TMPDIR:-/tmp}/fusion-ngrok.log" 2>&1 </dev/null &
    deadline=$((SECONDS + 30))
    until curl --max-time 2 -fsS http://127.0.0.1:4040/api/tunnels >/dev/null 2>&1; do
        (( SECONDS < deadline )) || fail "ngrok did not start; see ${TMPDIR:-/tmp}/fusion-ngrok.log"
        sleep 1
    done
fi

PUBLIC_URL=$(python3 - "$HTTP_PORT" <<'PY'
import json
import sys
from urllib.parse import urlparse, quote
from urllib.request import Request, urlopen

port = sys.argv[1]
base = 'http://127.0.0.1:4040/api/tunnels'

def call(method, path='', body=None):
    data = None if body is None else json.dumps(body).encode()
    headers = {} if data is None else {'Content-Type': 'application/json'}
    with urlopen(Request(base + path, data=data, headers=headers, method=method), timeout=10) as response:
        raw = response.read()
        return json.loads(raw) if raw else {}

def matches(tunnel):
    addr = tunnel.get('config', {}).get('addr', '')
    parsed = urlparse(addr if '://' in addr else '//' + addr)
    return addr == port or parsed.port == int(port)

tunnels = call('GET').get('tunnels', [])
for tunnel in tunnels:
    if tunnel.get('name') == 'fusion-local' and not matches(tunnel):
        raise SystemExit('ngrok tunnel named fusion-local points elsewhere; leaving it untouched')
for tunnel in tunnels:
    if matches(tunnel):
        call('DELETE', '/' + quote(tunnel['name'], safe=''))

created = call('POST', '', {'name': 'fusion-local', 'addr': 'localhost:' + port, 'proto': 'http'})
url = created.get('public_url', '')
if not url.startswith('https://'):
    tunnels = call('GET').get('tunnels', [])
    url = next((t.get('public_url', '') for t in tunnels if t.get('name') == 'fusion-local' and t.get('public_url', '').startswith('https://')), '')
if not url.startswith('https://'):
    raise SystemExit('ngrok did not return an HTTPS URL')
print(url)
PY
) || fail "could not refresh the Fusion ngrok tunnel"
curl --max-time 20 -fsS -o /dev/null "$PUBLIC_URL/docs" || fail "Swagger did not respond through ngrok at $PUBLIC_URL/docs"
printf 'Fusion local QDQ CPU deployment ready. Swagger: %s/docs\n' "$PUBLIC_URL"
