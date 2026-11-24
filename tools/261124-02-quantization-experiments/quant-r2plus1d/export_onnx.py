import torch
from common import *
from fusion import visual as v
m = v.load_model(CKPT, "cpu")
x = torch.randn(1, 3, 16, 112, 112)
p = f"{MODELS}/r2plus1d18-fp32.onnx"
torch.onnx.export(m, x, p, input_names=["clip"], output_names=["logits"], opset_version=17, dynamo=False)
import onnx; onnx.checker.check_model(onnx.load(p)); print(p, sha256(p), os.path.getsize(p))
