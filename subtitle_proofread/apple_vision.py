"""macOS Vision으로 화면에 적힌 한국어·영어 자막을 읽는다."""
from .ocr import arrange_text


def pixel_box(rect, width, height):
    """Vision의 좌하단 원점 좌표를 영상의 좌상단 원점 픽셀 좌표로 바꾼다."""
    left, bottom, box_width, box_height = rect
    right = (left + box_width) * width
    left *= width
    top = (1.0 - bottom - box_height) * height
    bottom = (1.0 - bottom) * height
    return [(left, top), (right, top), (right, bottom), (left, bottom)]


class AppleVisionOCR:
    def __init__(self, min_confidence=0.35):
        try:
            import CoreML
            import objc
            import Vision
        except ImportError as error:
            raise RuntimeError(
                "Apple Vision 연동 패키지가 필요합니다. "
                "python -m pip install -r subtitle_proofread/requirements.txt"
            ) from error

        self._objc = objc
        self._vision = Vision
        self.min_confidence = min_confidence
        request = Vision.VNRecognizeTextRequest.alloc().init()
        request.setRecognitionLevel_(Vision.VNRequestTextRecognitionLevelAccurate)
        # 화면에 실제로 적힌 오탈자를 보존한다. 교정 제안은 ET5에서 별도로 만든다.
        request.setUsesLanguageCorrection_(False)
        languages, error = request.supportedRecognitionLanguagesAndReturnError_(None)
        if languages is None:
            raise RuntimeError(f"Apple Vision 지원 언어를 확인할 수 없습니다: {error}")
        korean = next((str(language) for language in languages if language.startswith("ko")), None)
        if korean is None:
            raise RuntimeError("이 macOS의 Apple Vision에서 한국어를 지원하지 않습니다. --ocr-backend easyocr를 지정하세요.")
        self.languages = [korean] + (["en-US"] if "en-US" in languages else [])
        request.setRecognitionLanguages_(self.languages)
        if hasattr(request, "supportedComputeStageDevicesAndReturnError_"):
            stages, _ = request.supportedComputeStageDevicesAndReturnError_(None)
            for stage, options in (stages or {}).items():
                cpu = next((device for device in options if isinstance(device, CoreML.MLCPUComputeDevice)), None)
                if cpu is not None:
                    request.setComputeDevice_forComputeStage_(cpu, stage)
        else:
            request.setUsesCPUOnly_(True)
        self.request = request
        self.revision = int(request.revision())

    def read(self, image, *, min_text_height=0):
        import cv2
        from Foundation import NSData, NSDictionary

        height, width = image.shape[:2]
        ok, png = cv2.imencode(".png", image, [cv2.IMWRITE_PNG_COMPRESSION, 1])
        if not ok:
            raise RuntimeError("Apple Vision 입력 이미지를 변환하지 못했습니다.")
        detections = []
        with self._objc.autorelease_pool():
            data = NSData.dataWithBytes_length_(png.tobytes(), png.nbytes)
            handler = self._vision.VNImageRequestHandler.alloc().initWithData_options_(
                data, NSDictionary.dictionary()
            )
            ok, error = handler.performRequests_error_([self.request], None)
            if not ok:
                detail = f" {error}" if error is not None else ""
                raise RuntimeError(f"Apple Vision이 이미지 인식에 실패했습니다.{detail}")
            for observation in self.request.results() or ():
                candidates = observation.topCandidates_(1)
                if candidates:
                    rect = observation.boundingBox()
                    box = pixel_box((rect.origin.x, rect.origin.y, rect.size.width, rect.size.height),
                                    width, height)
                    candidate = candidates[0]
                    detections.append((box, str(candidate.string()), float(candidate.confidence())))
        return arrange_text(detections, self.min_confidence, min_text_height=min_text_height)
