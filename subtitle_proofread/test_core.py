"""실제 OCR 성능이 아닌, 자막 원문·시간 처리 규칙을 검증한다."""
import unittest
from unittest.mock import patch

from .apple_vision import pixel_box
from .config import OCRConfig
from .extractor import merge_samples
from .ocr import arrange_text, resolve_backend


def sample(time, text):
    return {"timestamp": time, "text": text, "confidence": 0.9}


class SubtitleTests(unittest.TestCase):
    def test_typo_preserved_and_duplicates_merged(self):
        result = merge_samples([sample(0, "너무 조아요"), sample(.5, "너무 조아요"),
                                sample(1, "너무 좋아요")], .5, 1, 1.5)
        self.assertEqual([s["text"] for s in result], ["너무 조아요", "너무 좋아요"])
        self.assertEqual([(s["start"], s["end"]) for s in result], [(0, 1), (1, 1.5)])

    def test_repeated_caption_after_long_gap_is_separate(self):
        result = merge_samples([sample(0, "안녕"), sample(.5, ""), sample(2, "안녕")], .5, 1, 2.2)
        self.assertEqual(len(result), 2)
        self.assertEqual(result[0]["end"], .5)
        self.assertEqual(result[1]["end"], 2.2)

    def test_short_blank_preserves_first_text(self):
        result = merge_samples([sample(0, "안 녕"), sample(.5, ""), sample(1, "안 녕")], .5, 1, 1.5)
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]["text"], "안 녕")
        self.assertEqual(result[0]["sample_count"], 2)

    def test_spacing_change_is_not_hidden_by_merging(self):
        result = merge_samples([sample(0, "할수 있어"), sample(.5, "할 수 있어")], .5, 1, 1)
        self.assertEqual(len(result), 2)

    def test_lowest_ocr_confidence_is_preserved(self):
        result = merge_samples([sample(0, "원문"), {"timestamp": .5, "text": "원문", "confidence": .4}], .5, 1, 1)
        self.assertEqual(result[0]["ocr_confidence"], .4)

    def test_blank_video_does_not_make_up_text(self):
        self.assertEqual(merge_samples([sample(0, "")], .5, 1, 1), [])

    def test_bad_configuration_rejected(self):
        for kwargs in ({"interval": 0}, {"interval": float("nan")},
                       {"region": (0, .8, 1, .2)}, {"min_confidence": 2}, {"max_gap": .1}):
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                OCRConfig(**kwargs)

    def test_reading_order_and_confidence_filter(self):
        def box(x, y, text, confidence=.9):
            return ([[x, y], [x+50, y], [x+50, y+20], [x, y+20]], text, confidence)
        text, confidence = arrange_text([box(70, 0, "줄"), box(0, 40, "두번째"),
                                         box(0, 0, "첫번째"), box(200, 0, "잡음", .1)], .35)
        self.assertEqual(text, "첫번째 줄\n두번째")
        self.assertAlmostEqual(confidence, .9)

    def test_size_filter_keeps_wide_caption_and_ignores_chat_with_high_confidence(self):
        caption = ([(10, 0), (170, 0), (170, 40), (10, 40)], "오른쪽까지 큰 자막", .7)
        chat = ([(130, 45), (190, 45), (190, 56), (130, 56)], "작은 채팅", .99)
        text, confidence = arrange_text([chat, caption], .35, min_text_height=25)
        self.assertEqual(text, "오른쪽까지 큰 자막")
        self.assertAlmostEqual(confidence, .7)

    def test_vision_coordinates_keep_reading_order_and_exclude_small_text(self):
        upper = pixel_box((.125, .625, .625, .25), 800, 400)
        lower = pixel_box((.125, .125, .625, .25), 800, 400)
        chat = pixel_box((.75, .625, .125, .0625), 800, 400)
        detections = [(lower, "아랫줄", .9), (chat, "채팅", .99), (upper, "윗줄", .9)]
        self.assertEqual(arrange_text(detections, .35, min_text_height=50)[0], "윗줄\n아랫줄")

    def test_ocr_selection_respects_platform_and_explicit_override(self):
        with patch("subtitle_proofread.ocr.sys.platform", "darwin"):
            self.assertEqual(resolve_backend("auto"), "apple-vision")
            self.assertEqual(resolve_backend("easyocr"), "easyocr")
        with patch("subtitle_proofread.ocr.sys.platform", "linux"):
            self.assertEqual(resolve_backend("auto"), "easyocr")
            with self.assertRaises(ValueError):
                resolve_backend("apple-vision")


if __name__ == "__main__":
    unittest.main()
