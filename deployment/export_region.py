"""Export the small localizer and check OpenCV parity on a real panoramic image."""

import argparse
from pathlib import Path

import cv2
import numpy as np
import torch

from models.region import RegionNet
from utils.region import region_input
from utils.image import decode


def main():
    p = argparse.ArgumentParser()
    p.add_argument("image", type=Path)
    p.add_argument("--checkpoint", default="weights/region.pt")
    p.add_argument("--out", default="weights/region.onnx")
    args = p.parse_args()
    torch.set_num_threads(1)
    cv2.setNumThreads(1)
    model = RegionNet().eval()
    model.load_state_dict(
        torch.load(args.checkpoint, map_location="cpu", weights_only=True)
    )
    x = region_input(decode(args.image.read_bytes(), args.image.suffix))
    tensor = torch.from_numpy(x)
    with torch.inference_mode():
        expected = model(tensor).numpy()
        torch.onnx.export(
            model,
            tensor,
            args.out,
            input_names=["opg"],
            output_names=["region_logits"],
            opset_version=17,
            dynamo=False,
        )
    net = cv2.dnn.readNetFromONNX(args.out)
    net.setInput(x)
    actual = net.forward()
    np.testing.assert_allclose(actual, expected, rtol=1e-4, atol=1e-4)
    print("Max logit difference", abs(expected - actual).max())


if __name__ == "__main__":
    main()
