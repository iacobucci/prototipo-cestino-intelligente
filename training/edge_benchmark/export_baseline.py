"""Rebuild the shipped MobileNetV2 TF.js graph for a common Linux CPU runtime."""
import json
from pathlib import Path

import numpy as np
import onnx
from onnx import TensorProto, helper, numpy_helper

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "web/public/model"


def main():
    spec = json.loads((SOURCE / "model.json").read_bytes())
    manifest, = spec["weightsManifest"]
    shard, = manifest["paths"]
    flat = np.frombuffer((SOURCE / shard).read_bytes(), dtype="<f4")
    offset, weights = 0, {}
    for w in manifest["weights"]:
        size = int(np.prod(w["shape"]))
        assert w["dtype"] == "float32"
        weights[w["name"]] = flat[offset:offset+size].reshape(w["shape"])
        offset += size
    assert offset == flat.size
    nodes, initializers = [], []

    def const(name, value):
        initializers.append(numpy_helper.from_array(np.asarray(value), name))
        return name

    def node(op, inputs, out, **attrs):
        nodes.append(helper.make_node(op, inputs, [out], **attrs))
        return out

    outer = spec["modelTopology"]["config"]["layers"]
    scale = outer[1]["config"]
    node("Mul", ["rgb", const("scale", np.float32(scale["scale"]))], "scaled")
    node("Add", ["scaled", const("offset", np.float32(scale["offset"]))], "input_1")
    limits = [const("zero", np.float32(0)), const("six", np.float32(6))]
    for layer in outer[2]["config"]["layers"][1:]:
        cls, cfg, name = layer["class_name"], layer["config"], layer["name"]
        inputs = [p[0] for p in layer["inbound_nodes"][0]]
        if cls in ("Conv2D", "DepthwiseConv2D"):
            depth = cls == "DepthwiseConv2D"
            key = name + ("/depthwise_kernel" if depth else "/kernel")
            kernel = weights[key].transpose((2, 3, 0, 1) if depth else (3, 2, 0, 1))
            pad = "SAME_UPPER" if cfg["padding"] == "same" else "VALID"
            node("Conv", inputs + [const(key, kernel)], name, strides=cfg["strides"],
                 group=kernel.shape[0] if depth else 1, auto_pad=pad)
        elif cls == "BatchNormalization":
            keys = [name + "/" + s for s in ("gamma", "beta", "moving_mean", "moving_variance")]
            node("BatchNormalization", inputs + [const(k, weights[k]) for k in keys], name,
                 epsilon=cfg["epsilon"])
        elif cls == "ReLU":
            assert cfg["max_value"] == 6
            node("Clip", inputs + limits, name)
        elif cls == "ZeroPadding2D":
            (top, bottom), (left, right) = cfg["padding"]
            pads = np.array([0, 0, top, left, 0, 0, bottom, right], dtype=np.int64)
            node("Pad", inputs + [const(name + "_pads", pads)], name)
        elif cls == "Add":
            node("Add", inputs, name)
        else:
            raise ValueError(cls)
    last = node("GlobalAveragePool", [name], "pool")
    last = node("Flatten", [last], "flatten")
    for layer in outer[-2:]:
        name, activation = layer["name"], layer["config"]["activation"]
        keys = [name + "/kernel", name + "/bias"]
        linear = node("Gemm", [last] + [const(k, weights[k]) for k in keys], name + "_linear")
        last = node({"relu": "Relu", "softmax": "Softmax"}[activation], [linear], name)
    graph = helper.make_graph(nodes, "repo_mobilenet",
                              [helper.make_tensor_value_info("rgb", TensorProto.FLOAT, [1,3,128,128])],
                              [helper.make_tensor_value_info(last, TensorProto.FLOAT, [1,3])], initializers)
    model = helper.make_model(graph, opset_imports=[helper.make_opsetid("", 13)], ir_version=8)
    onnx.checker.check_model(model)
    onnx.save(model, ROOT / "training/data/raw/edge-bench/baseline.onnx")


if __name__ == "__main__":
    main()
