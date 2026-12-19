"""Face similarity with AuraFace (Apache-2.0): SCRFD detector + glintr100 ArcFace embedding, cosine similarity.
python face.py a.png b.png"""
import sys
from pathlib import Path
import cv2
import numpy as np
import onnxruntime as ort
from PIL import Image

MODELS = Path(__file__).parent / "weights" / "auraface"
PROVIDERS = ["CPUExecutionProvider"]  # onnxruntime-gpu here lacks its CUDA 13 libs; CPU takes ~0.2 s per face
ARC = np.array([[38.2946, 51.6963], [73.5318, 51.5014], [56.0252, 71.7366], [41.5493, 92.3655], [70.7299, 92.2041]], np.float32)
_det = _rec = None


def sessions():
    global _det, _rec
    if _det is None:
        _det = ort.InferenceSession(str(MODELS / "scrfd_10g_bnkps.onnx"), providers=PROVIDERS)
        _rec = ort.InferenceSession(str(MODELS / "glintr100.onnx"), providers=PROVIDERS)
    return _det, _rec


def detect(bgr, size=640, thresh=0.5):
    """Largest face: (score, box, 5 keypoints) in image coordinates, or None."""
    det, _ = sessions()
    h, w = bgr.shape[:2]
    s = size / max(h, w)
    canvas = np.zeros((size, size, 3), np.uint8)
    canvas[:int(h * s), :int(w * s)] = cv2.resize(bgr, (int(w * s), int(h * s)))
    blob = cv2.dnn.blobFromImage(canvas, 1 / 128, (size, size), (127.5, 127.5, 127.5), swapRB=True)
    outs = det.run(None, {det.get_inputs()[0].name: blob})
    found = []
    for i, stride in enumerate((8, 16, 32)):
        scores, boxes, kps = outs[i][:, 0], outs[i + 3] * stride, outs[i + 6] * stride
        n = size // stride
        centers = np.stack(np.mgrid[:n, :n][::-1], -1).reshape(-1, 2).astype(np.float32) * stride
        centers = np.repeat(centers, 2, axis=0)
        for j in np.where(scores >= thresh)[0]:
            c = centers[j]
            box = np.array([c[0] - boxes[j, 0], c[1] - boxes[j, 1], c[0] + boxes[j, 2], c[1] + boxes[j, 3]]) / s
            pts = (c + kps[j].reshape(5, 2)) / s
            found.append((float(scores[j]), box, pts))
    if not found:
        return None
    return max(found, key=lambda f: (f[1][2] - f[1][0]) * (f[1][3] - f[1][1]) * f[0])


def embed(image):
    """image: path or PIL.Image -> (unit embedding, face box) or (None, None) when no face is found."""
    im = image if isinstance(image, Image.Image) else Image.open(image)
    bgr = cv2.cvtColor(np.asarray(im.convert("RGB")), cv2.COLOR_RGB2BGR)
    f = detect(bgr)
    if f is None:
        return None, None
    m, _ = cv2.estimateAffinePartial2D(f[2], ARC)
    face = cv2.warpAffine(bgr, m, (112, 112))
    _, rec = sessions()
    blob = cv2.dnn.blobFromImage(face, 1 / 127.5, (112, 112), (127.5, 127.5, 127.5), swapRB=True)
    e = rec.run(None, {rec.get_inputs()[0].name: blob})[0][0]
    return e / np.linalg.norm(e), f[1]


def similarity(a, b):
    ea, _ = embed(a)
    eb, _ = embed(b)
    return None if ea is None or eb is None else float(ea @ eb)


if __name__ == "__main__":
    print(similarity(sys.argv[1], sys.argv[2]))
