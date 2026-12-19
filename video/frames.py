"""Sample frames from a video: python frames.py video.mp4 n out.jpg -> grid; import sample(path, n) for gates."""
import sys
import cv2
from PIL import Image


def sample(path, n):
    cap = cv2.VideoCapture(str(path))
    total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    out = []
    for i in range(n):
        cap.set(cv2.CAP_PROP_POS_FRAMES, round(i * (total - 1) / max(1, n - 1)))
        ok, f = cap.read()
        if ok:
            out.append(Image.fromarray(cv2.cvtColor(f, cv2.COLOR_BGR2RGB)))
    info = {"frames": total, "fps": cap.get(cv2.CAP_PROP_FPS), "size": out[0].size if out else None}
    cap.release()
    return out, info


if __name__ == "__main__":
    fr, info = sample(sys.argv[1], int(sys.argv[2]))
    w = 300
    h = round(fr[0].height * w / fr[0].width)
    g = Image.new("RGB", (w * len(fr), h), "white")
    for i, f in enumerate(fr):
        g.paste(f.resize((w, h)), (i * w, 0))
    g.save(sys.argv[3])
    print(info)
