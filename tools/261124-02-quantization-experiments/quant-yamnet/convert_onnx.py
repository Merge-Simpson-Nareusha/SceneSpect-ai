"""YAMNet SavedModel -> ONNX FP32. macOS TF2.20에서 로컬 grappler Cluster.Shutdown이 교착하므로
가상 CPU cluster 하나를 만들어 OptimizeGraph에 넘긴다(변환 그래프 최적화 결과에는 영향 없음).
사용: python convert_onnx.py <saved_model_dir> <out.onnx>"""
import sys
from tensorflow.core.framework import device_attributes_pb2 as d
from tensorflow.core.protobuf import device_properties_pb2 as p
from tensorflow.python.grappler import cluster, tf_optimizer
vc = cluster.Cluster(devices=[p.NamedDevice(name="/CPU:0", properties=p.DeviceProperties(type="CPU", num_cores=1))])
_orig = tf_optimizer.OptimizeGraph
tf_optimizer.OptimizeGraph = lambda config, mg, *a, **k: _orig(config, mg, *a, cluster=vc, **{x: y for x, y in k.items() if x != "cluster"})
import tf2onnx.convert as c
src, out = sys.argv[1:3]
sys.argv = ["tf2onnx", "--saved-model", src, "--opset", "13", "--output", out]
c.main()
