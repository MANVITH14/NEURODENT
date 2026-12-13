import os
from pathlib import Path
import pytest


def test_source_guard():
    if not os.getenv("PAIR"):
        pytest.skip("Set PAIR to an image from d2")
    from training.segmentation import CanalDataset
    from training.landmarks import prepare

    path = Path(os.environ["PAIR"])
    row = dict(
        image=path,
        annotation=path.parent.parent / "ann" / (path.name + ".json"),
        format="supervisely",
    )
    with pytest.raises(ValueError, match="No reviewed canal"):
        CanalDataset([row])[0]
    from tempfile import TemporaryDirectory

    with TemporaryDirectory() as d:
        with pytest.raises(ValueError, match="No matched landmarks"):
            prepare(Path(d), {"train": [row]})


def test_model_shape():
    if not os.getenv("PAIR"):
        pytest.skip("Set PAIR to an image from d2")
    import torch, cv2
    from utils.image import CFG, decode, preprocess
    from models.canal import AttentionUNet
    from ultralytics import YOLO

    path = Path(os.environ["PAIR"])
    src = preprocess(decode(path.read_bytes(), path.suffix), CFG["preprocess"])
    x = torch.from_numpy(cv2.resize(src, tuple(CFG["size"]))).float()[None, None] / 255
    with torch.inference_mode():
        assert AttentionUNet().eval()(x).shape == x.shape
        assert YOLO("yolo11n-pose.yaml").task == "pose"
