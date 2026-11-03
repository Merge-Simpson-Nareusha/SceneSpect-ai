"""OpenAI Responses API: 표준 라이브러리만 사용, 키를 출력하지 않음."""
import json
import os
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError

ROOT = Path(__file__).resolve().parents[1]
SCHEMA = {
    "type": "object", "additionalProperties": False,
    "properties": {
        "label": {"type": "integer", "enum": [0, 1]},
        "type": {"type": "string", "enum": ["normal", "insult", "threat", "incitement"]},
        "severity": {"type": "integer", "enum": [0, 1, 2, 3]},
        "reason": {"type": "string"},
        "review_required": {"type": "boolean"},
    },
    "required": ["label", "type", "severity", "reason", "review_required"],
}


def load_settings():
    """환경변수를 우선하고 프로젝트 폴더의 .env만 읽습니다."""
    path = ROOT / '.env'
    values = {}
    if path.is_file():
        for line in path.read_text(encoding='utf-8').splitlines():
            name, sep, value = line.strip().partition('=')
            if sep and name in {'OPENAI_API_KEY', 'OPENAI_MODEL'}:
                values[name] = value.strip().strip('\"\'')
    key = os.environ.get('OPENAI_API_KEY') or values.get('OPENAI_API_KEY', '')
    model = os.environ.get('OPENAI_MODEL') or values.get('OPENAI_MODEL') or 'gpt-4.1-mini'
    if not key or key in {'YOUR_API_KEY', '발급받은키'}:
        raise ValueError('SenceSpectSound-code/.env에 OPENAI_API_KEY를 설정하세요. 키는 채팅에 보내지 마세요.')
    return key, model


class OpenAIClassifier:
    def __init__(self, api_key, model='gpt-4.1-mini', *, transport=None):
        self.api_key = api_key
        self.model = model
        self.transport = transport or urlopen
        self.usage = []

    def __call__(self, messages):
        payload = dict(model=self.model, input=messages, store=False,
                       max_output_tokens=1000,
                       text={"format": {"type": "json_schema", "name": "violence_result",
                                        "strict": True, "schema": SCHEMA}})
        request = Request('https://api.openai.com/v1/responses',
                          data=json.dumps(payload, ensure_ascii=False).encode('utf-8'),
                          headers={'Authorization': 'Bearer ' + self.api_key,
                                   'Content-Type': 'application/json'}, method='POST')
        try:
            with self.transport(request, timeout=90) as response:
                result = json.load(response)
        except HTTPError as error:
            raise RuntimeError(f'OpenAI API HTTP {error.code}: 키·사용 한도·모델 접근 권한을 확인하세요.') from None
        except (URLError, TimeoutError):
            raise RuntimeError('OpenAI API 연결 실패 또는 시간 초과. 다시 실행하세요.') from None
        if result.get('status') != 'completed':
            raise RuntimeError('OpenAI 응답 미완료. 정상 판정으로 처리하지 않았습니다.')
        texts = []
        for item in result.get('output', []):
            if item.get('type') == 'message':
                for part in item.get('content', []):
                    if part.get('type') == 'refusal':
                        raise RuntimeError('모델이 분류를 거절했습니다. 수동 확인이 필요합니다.')
                    if part.get('type') == 'output_text':
                        texts.append(part['text'])
        if not texts:
            raise RuntimeError('OpenAI 분류 텍스트가 없습니다.')
        self.usage.append(result.get('usage', {}))
        return ''.join(texts)
