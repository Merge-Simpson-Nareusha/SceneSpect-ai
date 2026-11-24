"""CLIP ViT-B/32 이미지 인코더(get_image_features 등가) -> ONNX fp32 -> onnxruntime 동적 int8 후보.
다운로드 없음(HF_HUB_OFFLINE). 변환본: runs/quantization/clip/. 후보 3개(동적 양자화, 보정 데이터 불필요)."""
import hashlib, json, os, sys
from pathlib import Path
os.environ["HF_HUB_OFFLINE"] = "1"
import torch
from transformers import CLIPModel
from onnxruntime.quantization import quantize_dynamic, QuantType

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / "runs/quantization/clip"
OUT.mkdir(parents=True, exist_ok=True)

class Enc(torch.nn.Module):
    def __init__(s, m): super().__init__(); s.m = m
    def forward(s, x): return s.m.get_image_features(pixel_values=x)

def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""): h.update(b)
    return h.hexdigest()

m = CLIPModel.from_pretrained("openai/clip-vit-base-patch32").eval()
fp = str(OUT / "clip_fp32.onnx")
if not os.path.exists(fp):
  with torch.inference_mode():
    torch.onnx.export(Enc(m), torch.randn(2, 3, 224, 224), fp, input_names=["pixel_values"],
        output_names=["image_embeds"], dynamic_axes={"pixel_values": {0: "b"}, "image_embeds": {0: "b"}}, opset_version=17)
# 후보: c1 기본(MatMul, per-tensor), c2 per-channel, c3 per-channel + 마지막 투영/첫 패치 임베딩 제외 불가시 Gemm 포함
cands = {
 "dyn-int8-matmul": dict(op_types_to_quantize=["MatMul"], per_channel=False),
 "dyn-int8-matmul-pc": dict(op_types_to_quantize=["MatMul"], per_channel=True),
 # c3: 모델에 Gemm이 없어 (MatMul,Gemm)은 c2와 동일했음 -> 민감한 끝단(투영, 마지막 두 층 MLP)을 FP32로 제외
 "dyn-int8-pc-skip-tail": dict(op_types_to_quantize=["MatMul"], per_channel=True, nodes_to_exclude=["/visual_projection/MatMul"] + [f"/vision_model/encoder/layers.{i}/mlp/fc{j}/MatMul" for i in (10, 11) for j in (1, 2)]),
}
info = {"fp32": {"path": fp, "mib": os.path.getsize(fp) / 2**20, "sha256": sha(fp)}}
for n, kw in cands.items():
    p = str(OUT / f"clip_{n}.onnx")
    quantize_dynamic(fp, p, weight_type=QuantType.QInt8, **kw)
    info[n] = {"path": p, "mib": os.path.getsize(p) / 2**20, "sha256": sha(p), "args": {k: str(v) for k, v in kw.items()}}
json.dump(info, open(OUT / "models.json", "w"), indent=1)
print(json.dumps(info, indent=1))
