"""Face + eye detector worker for the stage-3 face pass (runs in the ComfyUI venv).

Not imported by the pipeline: lw_face_guard.detect() runs this file as a
subprocess under `<ComfyUI>/venv/Scripts/python.exe` (it has ultralytics),
CREATE_NO_WINDOW, and reads one JSON object from stdout:

  {"faces": [{"box": [x0, y0, x1, y1], "conf": c}, ...],
   "eyes":  [{"box": [...], "conf": c, "poly": [[x, y], ...]}, ...]}

Faces: bbox/face_yolov8m.pt at conf >= 0.5 (== the FaceDetailer bbox_threshold
in lw_comfy.facedetailer_workflow, so the faces checked are the faces repaired).
Eyes: segm/Anzhc_Eyes_seg_hd.pt at conf >= 0.25 (bench eyes.py setting) on each
face crop, with
the segmentation polygon so iris colour is read on the eye, not its box.
CPU only: the GPU is held by the caller for ComfyUI, never by this worker.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

FACE_MODEL = "bbox/face_yolov8m.pt"
EYE_MODEL = "segm/Anzhc_Eyes_seg_hd.pt"
FACE_CONF = 0.5
EYE_CONF = 0.25
CROP = 1.5  # face box scale for the eye search crop


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    image, models_dir = argv[0], Path(argv[1])
    from ultralytics import YOLO  # only inside the ComfyUI venv

    out = {"faces": [], "eyes": []}
    r = YOLO(str(models_dir / FACE_MODEL)).predict(
        image, conf=FACE_CONF, device="cpu", verbose=False)[0]
    for b, c in zip(r.boxes.xyxy.tolist(), r.boxes.conf.tolist(), strict=True):
        out["faces"].append({"box": [round(v, 1) for v in b], "conf": round(c, 4)})
    from PIL import Image
    eye_model = YOLO(str(models_dir / EYE_MODEL))
    with Image.open(image) as im:
        rgb = im.convert("RGB")
    for face in out["faces"]:
        # Eyes are searched on the face crop (crop factor CROP), not the whole
        # frame: at 2560x1440 resized to 640 a 300 px face's eyes are ~10 px
        # and the seg model misses them (caitlyn: 0 eyes full-frame).
        x0, y0, x1, y1 = face["box"]
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        hw, hh = (x1 - x0) * CROP / 2, (y1 - y0) * CROP / 2
        ox, oy = max(0, int(cx - hw)), max(0, int(cy - hh))
        crop = rgb.crop((ox, oy, min(rgb.width, int(cx + hw)),
                         min(rgb.height, int(cy + hh))))
        r = eye_model.predict(crop, conf=EYE_CONF, device="cpu", verbose=False)[0]
        polys = r.masks.xy if r.masks is not None else [None] * len(r.boxes)
        for b, c, p in zip(r.boxes.xyxy.tolist(), r.boxes.conf.tolist(), polys,
                           strict=True):
            poly = [] if p is None else [[round(float(x) + ox, 1),
                                          round(float(y) + oy, 1)] for x, y in p]
            box = [b[0] + ox, b[1] + oy, b[2] + ox, b[3] + oy]
            out["eyes"].append({"box": [round(v, 1) for v in box],
                                "conf": round(c, 4), "poly": poly})
    print(json.dumps(out))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
