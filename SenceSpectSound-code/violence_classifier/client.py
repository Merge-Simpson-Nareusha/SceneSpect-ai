""".env의 LLM_PROVIDER로 Gemini/OpenAI를 선택합니다."""
import os
from pathlib import Path
from .gemini_client import GeminiClassifier
from .openai_client import OpenAIClassifier

ROOT=Path(__file__).resolve().parents[1]


def create_client():
    values={}
    if (ROOT/'.env').is_file():
        for line in (ROOT/'.env').read_text(encoding='utf-8').splitlines():
            name,sep,value=line.strip().partition('=')
            if sep and not name.startswith('#'):
                values[name]=value.strip().strip('\"\'')
    def setting(name,default=''):
        return os.environ.get(name) or values.get(name) or default
    provider=setting('LLM_PROVIDER','gemini').lower()
    if provider=='gemini':
        key=setting('GEMINI_API_KEY') or setting('GOOGLE_API_KEY')
        model=setting('GEMINI_MODEL','gemini-3.8-flash')
        cls=GeminiClassifier
        keyname='GEMINI_API_KEY'
    elif provider=='openai':
        key=setting('OPENAI_API_KEY')
        model=setting('OPENAI_MODEL','gpt-4.1-mini')
        cls=OpenAIClassifier
        keyname='OPENAI_API_KEY'
    else:
        raise ValueError('LLM_PROVIDER는 gemini 또는 openai여야 합니다.')
    if not key or key in {'YOUR_API_KEY','발급받은키'}:
        raise ValueError(f'.env에 {keyname}를 설정하세요. 키는 채팅에 보내지 마세요.')
    return cls(key,model)
