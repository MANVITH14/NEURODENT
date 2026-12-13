"""Export only verified checkpoints. TensorRT engines are machine-specific."""

import argparse, subprocess
from pathlib import Path
import torch, onnx
from ultralytics import YOLO
from models.canal import AttentionUNet
from utils.image import CFG, decode, preprocess
import cv2


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "image", type=Path, help="Real de-identified OPG used to trace the graph"
    )
    parser.add_argument("--trt", action="store_true")
    args = parser.parse_args()
    state = torch.load("weights/canal.pt", map_location="cpu", weights_only=True)
    net = AttentionUNet()
    net.load_state_dict(state["model"])
    net.eval()
    src = preprocess(
        decode(args.image.read_bytes(), args.image.suffix), CFG["preprocess"]
    )
    tensor = (
        torch.from_numpy(cv2.resize(src, tuple(CFG["size"]))).float()[None, None] / 255
    )
    path = "weights/canal.onnx"
    torch.onnx.export(
        net,
        tensor,
        path,
        opset_version=17,
        input_names=["image"],
        output_names=["logits"],
        dynamo=False,
    )
    pose = YOLO("weights/landmarks.pt").export(
        format="onnx", imgsz=max(CFG["size"]), opset=17, simplify=False
    )
    for file in (path, pose):
        onnx.checker.check_model(str(file))
        if args.trt:
            subprocess.run(
                [
                    "trtexec",
                    "--onnx=" + str(file),
                    "--saveEngine=" + str(Path(file).with_suffix(".engine")),
                    "--fp16",
                ],
                check=True,
            )


if __name__ == "__main__":
    main()
