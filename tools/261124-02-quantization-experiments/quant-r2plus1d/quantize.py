"""python quantize.py dynamic|static[-per_channel|-minmax...] — 시도 결과를 attempts.log에 남긴다."""
import sys, json, traceback, glob
import numpy as np
from common import *
from onnxruntime.quantization import (quantize_dynamic, quantize_static, QuantType, QuantFormat,
                                      CalibrationDataReader, CalibrationMethod)
SRC = f"{MODELS}/r2plus1d18-fp32.onnx"

class Reader(CalibrationDataReader):
    def __init__(self):
        import cv2, torch
        from r2plus1d_training.video import preprocess_video
        self.paths = [os.path.join(ROOT, l.strip()) for l in open(f"{ROOT}/tools/261124-02-quantization-experiments/calib-list.txt") if l.strip()]
        self.it = iter(self.gen(cv2, torch, preprocess_video))
    def gen(self, cv2, torch, pre):
        for p in self.paths:
            cap = cv2.VideoCapture(p); fr = []
            while True:
                ok, b = cap.read()
                if not ok: break
                fr.append(cv2.cvtColor(b, cv2.COLOR_BGR2RGB))
            cap.release()
            if len(fr) < 2: continue
            yield {"clip": pre(torch.from_numpy(np.stack(fr))).unsqueeze(0).numpy()}
    def get_next(self): return next(self.it, None)

mode = sys.argv[1]
dst = f"{MODELS}/r2plus1d18-{mode}.onnx"
try:
    if mode == "dynamic":
        quantize_dynamic(SRC, dst, weight_type=QuantType.QInt8)
    elif mode == "static":  # QDQ, MinMax, 텐서 단위
        quantize_static(SRC, dst, Reader(), quant_format=QuantFormat.QDQ, activation_type=QuantType.QUInt8,
                        weight_type=QuantType.QInt8, calibrate_method=CalibrationMethod.MinMax)
    elif mode == "static-pc":  # QDQ, MinMax, 채널 단위 가중치
        quantize_static(SRC, dst, Reader(), quant_format=QuantFormat.QDQ, activation_type=QuantType.QUInt8,
                        weight_type=QuantType.QInt8, per_channel=True, calibrate_method=CalibrationMethod.MinMax)
    # 로드·추론 가능 여부 확인
    import onnxruntime as ort
    s = ort.InferenceSession(dst, providers=["CPUExecutionProvider"])
    y = s.run(None, {"clip": np.random.randn(1, 3, 16, 112, 112).astype("float32")})[0]
    msg = f"OK size={os.path.getsize(dst)} sha256={sha256(dst)} logits={y.tolist()}"
except Exception as e:
    msg = "FAIL " + repr(e)[:400]
print(mode, msg)
open(os.path.join(os.path.dirname(__file__), "attempts.log"), "a").write(f"{mode}: {msg}\n")
