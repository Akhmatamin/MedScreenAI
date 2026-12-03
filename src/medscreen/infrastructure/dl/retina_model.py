"""Fundus photo -> quality and need for an eye examination (EfficientNet-B0). Imported ONLY by the worker."""
import io
import json
from pathlib import Path

import matplotlib
import numpy as np
import torch
import torch.nn.functional as F
from PIL import Image
from torch import nn
from torchvision import models, transforms

from medscreen.domain.retina import MIN_SIDE_PX, EyeAssessment, EyeStatus


def is_grayscale(image: Image.Image) -> bool:
    a = np.asarray(image.convert("RGB").resize((128, 128))).astype(np.float32)
    return (np.abs(a[..., 0] - a[..., 1]) + np.abs(a[..., 1] - a[..., 2])).mean() < 4


def prepare(image: Image.Image, size: int) -> Image.Image:
    """Crops black borders, pads to a square, resizes. Must stay the same as in training."""
    image = image.convert("RGB")
    mask = np.asarray(image).max(axis=2) > 15
    if mask.mean() > 0.05:
        ys, xs = np.where(mask)
        image = image.crop((xs.min(), ys.min(), xs.max() + 1, ys.max() + 1))
    w, h = image.size
    side = max(w, h)
    square = Image.new("RGB", (side, side))
    square.paste(image, ((side - w) // 2, (side - h) // 2))
    return square.resize((size, size), Image.BILINEAR)


def overlay_png(image: Image.Image, cam: np.ndarray, alpha: float = 0.45) -> bytes:
    colours = (matplotlib.colormaps["jet"](cam)[..., :3] * 255).astype(np.uint8)
    heat = Image.fromarray(colours).resize(image.size, Image.BILINEAR)
    buffer = io.BytesIO()
    Image.blend(image, heat, alpha).save(buffer, format="PNG")
    return buffer.getvalue()


class RetinaModel:
    def __init__(self, weights: Path, meta: Path):
        self._meta = json.loads(meta.read_text(encoding="utf-8"))
        self._classes = self._meta["classes"]
        net = models.efficientnet_b0(weights=None)
        net.classifier[1] = nn.Linear(net.classifier[1].in_features, len(self._classes))
        net.load_state_dict(torch.load(weights, map_location="cpu"))
        self._net = net.eval()
        self._transform = transforms.Compose([
            transforms.Resize(self._meta["img_size"]), transforms.ToTensor(),
            transforms.Normalize(self._meta["mean"], self._meta["std"])])

    def analyze(self, image: Image.Image) -> EyeAssessment:
        # Size and colour are checked in code: the network was confidently wrong on such photos
        if min(image.size) < MIN_SIDE_PX:
            return EyeAssessment(EyeStatus.TOO_SMALL)
        small = prepare(image, self._meta["cache_size"])
        x = self._transform(small).unsqueeze(0)
        with torch.no_grad():
            p = F.softmax(self._net(x), 1)[0].cpu().numpy()
        probs = {name: float(v) for name, v in zip(self._classes, p)}
        top = max(probs, key=probs.get)
        if top != "not_fundus" and is_grayscale(image):
            return EyeAssessment(EyeStatus.GRAYSCALE)

        confident = probs[top] >= self._meta["confidence_threshold"]
        prob_referable, gradcam = None, None
        if top in ("not_fundus", "bad_quality"):
            status = EyeStatus(top)
        else:
            prob_referable = probs["referable"] / (probs["normal"] + probs["referable"])
            status = EyeStatus.REFERABLE if prob_referable >= self._meta["t_referable"] else EyeStatus.NORMAL
            if not confident:
                status = EyeStatus.LOW_CONFIDENCE
            target = "referable" if status == EyeStatus.REFERABLE else "normal"
            gradcam = overlay_png(small, self._gradcam(x, self._classes.index(target)))
        return EyeAssessment(
            status=status, prob_referable=None if prob_referable is None else round(prob_referable, 3),
            confidence=round(probs[top], 3), confident=confident,
            probs={name: round(v, 3) for name, v in probs.items()}, gradcam_png=gradcam)

    def _gradcam(self, x: torch.Tensor, class_index: int) -> np.ndarray:
        """Map 0..1: where the model looked when deciding about the class."""
        store = {}
        layer = self._net.features[-1]
        hooks = [layer.register_forward_hook(lambda m, i, o: store.__setitem__("activation", o)),
                 layer.register_full_backward_hook(lambda m, gi, go: store.__setitem__("gradient", go[0]))]
        try:
            self._net.zero_grad()
            self._net(x)[0, class_index].backward()
        finally:
            for hook in hooks:
                hook.remove()
        weights = store["gradient"].mean(dim=(2, 3), keepdim=True)
        cam = F.relu((weights * store["activation"]).sum(1)).squeeze().detach().cpu().numpy()
        return cam / cam.max() if cam.max() > 0 else cam
