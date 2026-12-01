"""Bake the same open vocabulary as OWL-ViT into YOLO-World v2 Small for Linux."""
import hashlib
from pathlib import Path

import clip
import torch
from torch import nn
from ultralytics.nn.modules.block import BNContrastiveHead, Bottleneck, C2f, C2fAttn, DFL, MaxSigmoidAttnBlock, SPPF
from ultralytics.nn.modules.conv import Concat, Conv
from ultralytics.nn.modules.head import WorldDetect
from ultralytics.nn.tasks import WorldModel
from vocabulary import QUERIES

CACHE = Path(__file__).resolve().parents[2] / "training/data/raw/edge-bench"


def main():
    checkpoint = CACHE / "world.pt"
    if hashlib.sha256(checkpoint.read_bytes()).hexdigest() != "9b2c17ab6124a913e9b3a5c170617920d91b0f01111a8479da69f00e2cf27792":
        raise ValueError("Unexpected checkpoint")
    torch.serialization.add_safe_globals([
        set, nn.SiLU, nn.BatchNorm2d, nn.ModuleList, nn.Sequential, nn.Conv2d,
        nn.Linear, nn.Identity, nn.MaxPool2d, nn.Upsample, BNContrastiveHead,
        Bottleneck, C2f, C2fAttn, DFL, MaxSigmoidAttnBlock, SPPF, Concat, Conv,
        WorldDetect, WorldModel,
    ])
    stored = torch.load(checkpoint, weights_only=True, map_location="cpu")
    model = (stored.get("ema") or stored["model"]).float().eval()
    torch.set_num_threads(2)
    with torch.inference_mode():
        encoder, _ = clip.load("ViT-B/32", device="cpu")
        tokens = clip.tokenize([q[0] for q in QUERIES])
        embeddings = nn.functional.normalize(encoder.encode_text(tokens).float(), dim=-1)
        model.txt_feats = embeddings.unsqueeze(0)
        head = model.model[-1]
        head.nc, head.export, head.format = len(QUERIES), True, "onnx"
        image = torch.zeros(1, 3, 640, 640)
        assert model(image).shape[1] == 4 + len(QUERIES)
        torch.onnx.export(model, image, str(CACHE / "world.onnx"), opset_version=17,
                          input_names=["images"], output_names=["output0"])


if __name__ == "__main__":
    main()
