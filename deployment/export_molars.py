"""Export only a local training checkpoint. Check numerical parity on a real scan."""

import argparse
from pathlib import Path
import torch
import cv2
import numpy as np
from training.molars import network
from utils.third_molar import patches


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("scan")
    parser.add_argument("--checkpoint", default="weights/molars.pt")
    parser.add_argument("--output", default="weights/molars.onnx")
    args = parser.parse_args()
    torch.set_num_threads(1)
    model = network().eval()
    model.load_state_dict(
        torch.load(args.checkpoint, weights_only=True, map_location="cpu")
    )
    x = np.stack([p[0] for p in patches(cv2.imread(args.scan, 0))])[:, None]
    tensor = torch.from_numpy(x)
    with torch.inference_mode():
        expected = model(tensor).numpy()
        torch.onnx.export(model, tensor, args.output, opset_version=17, dynamo=False)
    net = cv2.dnn.readNetFromONNX(args.output)
    net.setInput(x)
    np.testing.assert_allclose(net.forward(), expected, atol=0.0002, rtol=0.0002)
    print("Export verified", Path(args.output).name)


if __name__ == "__main__":
    main()
