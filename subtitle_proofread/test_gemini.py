"""Gemini 요청의 일시 오류와 결과 보존을 검증한다."""
import io
import json
import unittest
from unittest.mock import patch
from urllib.error import HTTPError

from .gemini import GeminiSpellChecker
from .spellcheck import proofread_result


def unavailable():
    return HTTPError("https://generativelanguage.googleapis.com", 503, "Unavailable", None, None)


def response():
    changes = {"changes": [{"original": "갈께요", "replacement": "갈게요"}]}
    body = {"candidates": [{"finishReason": "STOP", "content": {"parts": [{"text": json.dumps(changes)}]}}]}
    return io.BytesIO(json.dumps(body).encode())


class GeminiRetryTests(unittest.TestCase):
    def setUp(self):
        env = patch.dict("os.environ", {"GEMINI_API_KEY": "test-key"})
        env.start()
        self.addCleanup(env.stop)

    @patch("subtitle_proofread.gemini.time.sleep")
    @patch("subtitle_proofread.gemini.urlopen")
    def test_503_recovers_after_retry(self, request, sleep):
        request.side_effect = [unavailable(), response()]
        self.assertEqual(GeminiSpellChecker().correct("내일 갈께요."), "내일 갈게요.")
        sleep.assert_called_once_with(1)

    @patch("subtitle_proofread.gemini.time.sleep")
    @patch("subtitle_proofread.gemini.urlopen")
    def test_repeated_503_keeps_success_and_marks_remaining_segments(self, request, _sleep):
        request.side_effect = [response(), *(unavailable() for _ in range(6))]
        captions = ["내일 갈께요.", "안녕하세요.", "반갑습니다.", "다음 문장입니다."]
        segments = [dict(start=i, end=i + 1, text=text) for i, text in enumerate(captions)]
        result = proofread_result({"segments": segments}, GeminiSpellChecker())
        rows = result["proofreading"]
        self.assertEqual(rows[0]["suggested_text"], "내일 갈게요.")
        self.assertEqual([row["status"] for row in rows], ["suggestion", *["not_checked"] * 3])
        self.assertEqual([row["text"] for row in rows], captions)
        self.assertEqual(result["spellcheck"]["status"], "partial")
        self.assertIn("추가 호출을 멈췄습니다", rows[-1]["reason"])
        self.assertEqual(request.call_count, 7)
