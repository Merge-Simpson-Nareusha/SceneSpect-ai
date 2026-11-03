"""LLM 서비스와 독립적인 전사문 폭력성 분류 인터페이스."""
import json
from typing import Callable

from .prompts import SYSTEM_PROMPT, build_user_prompt

EXPECTED = {
    "normal": (0, 0),
    "insult": (1, 1),
    "threat": (1, 2),
    "incitement": (1, 3),
}
FIELDS = {"label", "type", "severity", "reason", "review_required"}


class LLMOutputError(ValueError):
    """LLM 응답이 지정한 JSON 형식이나 분류 기준과 일치하지 않습니다."""


def build_messages(text: str, previous_text: str = "", next_text: str = "") -> list[dict]:
    """기존 프롬프트로 모델에 전달할 메시지를 구성합니다."""
    for name, value in [("text", text), ("previous_text", previous_text), ("next_text", next_text)]:
        if not isinstance(value, str):
            raise TypeError(f"{name}는 문자열이어야 합니다.")
    if not text.strip():
        raise ValueError("전사문이 비어 있어 분류할 수 없습니다.")
    return [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": build_user_prompt(text, previous_text, next_text)},
    ]


def _unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise LLMOutputError(f"중복된 JSON 필드: {key}")
        result[key] = value
    return result


def validate_result(response: str | dict) -> dict:
    """형식 오류를 정상 판정으로 바꾸지 않고 호출자에게 알립니다."""
    if isinstance(response, str):
        try:
            result = json.loads(response, object_pairs_hook=_unique_object)
        except json.JSONDecodeError as error:
            raise LLMOutputError("LLM 응답은 JSON 객체 하나여야 합니다.") from error
    elif isinstance(response, dict):
        result = dict(response)
    else:
        raise LLMOutputError("LLM 호출 함수는 JSON 문자열 또는 dict를 반환해야 합니다.")
    if not isinstance(result, dict) or set(result) != FIELDS:
        raise LLMOutputError("분류 결과의 필드가 지정된 형식과 다릅니다.")
    kind = result["type"]
    if not isinstance(kind, str) or kind not in EXPECTED:
        raise LLMOutputError("지원하지 않는 분류 type입니다.")
    if type(result["label"]) is not int or type(result["severity"]) is not int:
        raise LLMOutputError("label과 severity는 정수여야 합니다.")
    if (result["label"], result["severity"]) != EXPECTED[kind]:
        raise LLMOutputError("type·label·severity가 서로 일치하지 않습니다.")
    if not isinstance(result["reason"], str) or not result["reason"].strip():
        raise LLMOutputError("reason에는 분류 이유가 있어야 합니다.")
    if type(result["review_required"]) is not bool:
        raise LLMOutputError("review_required는 true 또는 false여야 합니다.")
    return result


def classify_text(
    text: str,
    llm_call: Callable[[list[dict]], str | dict],
    *,
    previous_text: str = "",
    next_text: str = "",
) -> dict:
    """전사문을 외부에서 전달한 실제 LLM 호출 함수로 분류합니다.

    llm_call(messages)는 선택한 LLM에 메시지를 보내고 JSON 문자열 또는
    파싱된 dict를 반환해야 합니다. 모델 호출 실패는 그대로 전달합니다.
    """
    if not callable(llm_call):
        raise TypeError("선택한 LLM을 실행하는 llm_call 함수를 전달해야 합니다.")
    messages = build_messages(text, previous_text, next_text)
    return validate_result(llm_call(messages))
