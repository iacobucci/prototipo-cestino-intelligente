"""Export the pinned Bower two-head checkpoint using the authors' ultralytics_bower fork."""
import hashlib
import json
from pathlib import Path

import torch
from torch import nn
from ultralytics_bower.nn.modules.block import Bottleneck, C2f, DFL, SPPF
from ultralytics_bower.nn.modules.conv import Concat, Conv
from ultralytics_bower.nn.modules.head import DetectMultiHead
from ultralytics_bower.nn.tasks import DetectionModel
from ultralytics_bower.utils import IterableSimpleNamespace
from ultralytics_bower.utils.loss import BboxLoss, v8MultiHeadDetectionLoss
from ultralytics_bower.utils.tal import MultiLabelTaskAlignedAssigner

CACHE = Path(__file__).resolve().parents[2] / "training/data/raw/edge-bench"


def _load_type(name):
    # This checkpoint uses dill solely to reconstruct the empty sets in nn.Module.
    if name != "set":
        raise ValueError(name)
    return set


def main():
    checkpoint = CACHE / "bower.pt"
    if hashlib.sha256(checkpoint.read_bytes()).hexdigest() != "991a827c81d30627cd5504e40fb967499cb844c8f24fb686fd5dada9af506dac":
        raise ValueError("Unexpected checkpoint")
    _load_type.__module__ = "dill._dill"
    torch.serialization.add_safe_globals([
        _load_type, set, nn.SiLU, nn.BatchNorm2d, nn.ModuleList, nn.Sequential, nn.Conv2d,
        nn.BCEWithLogitsLoss, nn.MaxPool2d, nn.Upsample, Bottleneck, C2f, DFL, SPPF,
        Concat, Conv, DetectMultiHead, DetectionModel, IterableSimpleNamespace, BboxLoss,
        v8MultiHeadDetectionLoss, MultiLabelTaskAlignedAssigner,
    ])
    stored = torch.load(checkpoint, weights_only=True, map_location="cpu")
    model = (stored.get("ema") or stored["model"]).float().eval()
    head = model.model[-1]
    head.export, head.format = True, "onnx"
    rgb = torch.zeros(1, 3, 512, 512)
    torch.set_num_threads(2)
    with torch.inference_mode():
        expected = model(rgb)
        torch.onnx.export(model, rgb, str(CACHE / "bower.onnx"), opset_version=17,
                          input_names=["images"], output_names=["output0"])
    assert expected.shape[1] == 4 + sum(len(names) for names in model.names.values())
    (CACHE / "bower-labels.json").write_text(json.dumps(model.names))


if __name__ == "__main__":
    main()
