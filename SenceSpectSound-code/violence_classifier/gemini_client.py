"""Gemini generateContent 연결. 표준 라이브러리만 사용합니다."""
import json
import re
import random
import time
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError
from .openai_client import SCHEMA


class GeminiClassifier:
    def __init__(self, api_key, model='gemini-3.8-flash', *, transport=None, sleeper=None):
        if not re.fullmatch(r'[a-zA-Z0-9._-]+', model):
            raise ValueError('GEMINI_MODEL에 올바른 모델 ID를 넣으세요.')
        self.api_key, self.model = api_key, model
        self.transport = transport or urlopen
        self.sleeper = sleeper or time.sleep
        self.usage = []

    def __call__(self, messages):
        system = '\n'.join(m['content'] for m in messages if m['role']=='system')
        contents = [{'role':'model' if m['role']=='assistant' else 'user',
                     'parts':[{'text':m['content']}]} for m in messages if m['role']!='system']
        payload = {'systemInstruction':{'parts':[{'text':system}]}, 'contents':contents,
                   'generationConfig':{'maxOutputTokens':4096,
                                       'responseMimeType':'application/json',
                                       'responseJsonSchema':SCHEMA}}
        request = Request(f'https://generativelanguage.googleapis.com/v1beta/models/{self.model}:generateContent',
                          data=json.dumps(payload,ensure_ascii=False).encode('utf-8'),
                          headers={'x-goog-api-key':self.api_key,'Content-Type':'application/json'},method='POST')
        for attempt in range(4):
            try:
                with self.transport(request, timeout=90) as response:
                    data = json.load(response)
                break
            except HTTPError as error:
                status = error.code
                retry_after = error.headers.get('Retry-After') if error.headers else None
                error.close()
                if status in {500, 502, 503, 504} and attempt < 3:
                    delay = 2 ** (attempt + 1) + random.uniform(0, .5)
                    if retry_after:
                        try:
                            delay = max(delay, float(retry_after))
                        except ValueError:
                            pass
                    delay = min(delay, 30)
                    print(f'Gemini 서버 일시 오류 HTTP {status}: {delay:.1f}초 후 재시도 ({attempt+1}/3)', flush=True)
                    self.sleeper(delay)
                    continue
                if status in {500, 502, 503, 504}:
                    message = 'Gemini 서버 일시 오류가 재시도 후에도 지속됩니다. 잠시 후 저장된 전사문으로 다시 실행하세요.'
                elif status == 429:
                    message = 'Gemini 요청 속도·사용 한도에 도달했습니다. 사용량과 한도 초기화 시간을 확인하세요.'
                elif status in {401, 403}:
                    message = 'Gemini 키 또는 API 접근 권한을 확인하세요.'
                elif status == 404:
                    message = 'GEMINI_MODEL의 모델 ID와 계정 지원 여부를 확인하세요.'
                else:
                    message = 'Gemini 요청 설정을 확인하세요.'
                raise RuntimeError(f'Gemini API HTTP {status}: {message}') from None
            except (URLError, TimeoutError):
                raise RuntimeError('Gemini API 연결 실패 또는 시간 초과입니다.') from None
        candidates=data.get('candidates',[])
        if data.get('promptFeedback',{}).get('blockReason') or not candidates:
            raise RuntimeError('Gemini 응답 차단 또는 결과 없음. 수동 확인이 필요합니다.')
        candidate=candidates[0]
        if candidate.get('finishReason')!='STOP':
            raise RuntimeError('Gemini 응답 미완료 또는 차단. 정상 판정으로 처리하지 않았습니다.')
        parts=candidate.get('content',{}).get('parts',[])
        text=''.join(p.get('text','') for p in parts if not p.get('thought',False))
        if not text.strip():
            raise RuntimeError('Gemini 분류 텍스트가 없습니다.')
        self.usage.append(data.get('usageMetadata',{}))
        return text
