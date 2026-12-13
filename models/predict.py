import hashlib
from pathlib import Path
import cv2, torch, numpy as np
from ultralytics import YOLO
from models.canal import AttentionUNet
from utils.image import CFG, preprocess


class Predictor:
    def __init__(self):
        self.device = "cuda" if torch.cuda.is_available() else "cpu"
        seg, pose = Path("weights/canal.pt"), Path("weights/landmarks.pt")
        state = torch.load(seg, map_location="cpu", weights_only=True)
        for key in ["size", "preprocess"]:
            if state["cfg"][key] != CFG[key]:
                raise RuntimeError("Preprocessing differs from checkpoint")
        self.net = AttentionUNet()
        self.net.load_state_dict(state["model"])
        self.net.to(self.device).eval()
        self.pose = YOLO(str(pose), task="pose") if pose.is_file() else None
        if self.pose is not None and list(self.pose.names.values()) != CFG["labels"]:
            raise RuntimeError("Landmark label mismatch")
        self.version = "-".join(
            hashlib.sha256(p.read_bytes()).hexdigest()[:10]
            for p in [seg, pose]
            if p.is_file()
        )

    @torch.inference_mode()
    def __call__(self, im):
        src = preprocess(im, CFG["preprocess"])
        x = (
            torch.from_numpy(cv2.resize(src, tuple(CFG["size"])))
            .float()[None, None]
            .to(self.device)
            / 255
        )
        prob = cv2.resize(self.net(x).sigmoid()[0, 0].cpu().numpy(), im.shape[::-1])
        fg = prob >= CFG["threshold"]
        marks = []
        if self.pose is not None:
            result = self.pose.predict(
                cv2.cvtColor(src, cv2.COLOR_GRAY2BGR),
                imgsz=max(CFG["size"]),
                device=self.device,
                verbose=False,
            )[0]
            for i, box in enumerate(result.boxes):
                point = result.keypoints.data[i, 0].tolist()
                if len(point) > 2 and point[2] < 0.5:
                    continue
                marks.append(
                    dict(
                        name=result.names[int(box.cls.item())],
                        xy=point[:2],
                        confidence=float(box.conf.item()),
                        keypoint_confidence=point[2] if len(point) > 2 else None,
                        box=box.xyxy[0].tolist(),
                    )
                )
        return (
            fg.astype(np.uint8) * 255,
            marks,
            dict(
                mean_probability=round(float(prob[fg].mean()), 4) if fg.any() else None,
                threshold=CFG["threshold"],
            ),
        )
