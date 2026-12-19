"""Jev gate for a short video: sampled frames plus the reference in one request; per-frame identity and anatomy, plus whole-clip consistency."""
import io, json, os, sys, time, uuid
from pathlib import Path
import requests
sys.path.insert(0, str(Path(__file__).parent))
sys.path.insert(0, str(Path(__file__).parents[1] / "character"))
from frames import sample
from spec_char import TRAITS

URL = "https://api.typesafe.ai/v1/systemone"
PER_FRAME = ["hair", "beanie", "jacket", "scarf", "mug"]
FRAME_TEXT = {"hair": "She has copper-red hair visible under the beanie.",  # the beanie hides the fringe, so the reference wording was unanswerable
              "mug": "She holds a red mug (its stripes may be hidden by her hands)."}


def jpeg(im, side=1152):
    im = im.copy()
    s = 320 / min(im.size)
    if s > 1:
        im = im.resize((round(im.width * s), round(im.height * s)))
    im.thumbnail((side, side))
    b = io.BytesIO()
    im.convert("RGB").save(b, "JPEG", quality=88)
    return b.getvalue()


def questions(n):
    q = {"same_person": {"type": "noul", "instructions": "Judge only facial features (face shape, eyes, nose, mouth, eyebrows, freckles) and ignore clothing, hat, hairstyle and pose. "
                                                         "Every FRAME shows the same individual as the REFERENCE."},
         "outfit_stable": {"type": "noul", "instructions": "Her clothing, beanie, scarf and the red striped mug stay the same across all FRAME images (no item appears, disappears or changes color)."},
         "extra_people": {"type": "noul", "instructions": "Any FRAME shows a second person."},
         "text": {"type": "noul", "instructions": "Any FRAME contains text, letters, a logo or a watermark."}}
    for i in range(1, n + 1):
        for t in PER_FRAME:
            q[f"f{i}_{t}"] = {"type": "noul", "instructions": f"In FRAME_{i}: {FRAME_TEXT.get(t, TRAITS[t][0])}"}
        q[f"f{i}_anatomy"] = {"type": "noul", "instructions": f"In FRAME_{i} the face, hands or body look distorted or malformed (melted features, extra or fused fingers, broken limbs)."}
    return q


def expected(n):
    e = {"same_person": True, "outfit_stable": True, "extra_people": False, "text": False}
    for i in range(1, n + 1):
        e.update({f"f{i}_{t}": True for t in PER_FRAME})
        e[f"f{i}_anatomy"] = False
    return e


def aggregate(checks, n):
    """Per trait over frames: the median frame decides, but two clearly failing frames fail the clip (a defect that lasts)."""
    out = {k: v for k, v in checks.items() if not k.startswith("f")}
    for t in PER_FRAME + ["anatomy"]:
        ps = sorted(checks[f"f{i}_{t}"] for i in range(1, n + 1))
        out[t] = 0.0 if sum(p < 0.3 for p in ps) >= 2 else ps[len(ps) // 2]
    return out


def gate(video, ref, n=8):
    frames, info = sample(video, n)
    imgs = {"REFERENCE": jpeg(__import__("PIL.Image", fromlist=["Image"]).open(ref)), **{f"FRAME_{i + 1}": jpeg(f) for i, f in enumerate(frames)}}
    ids = {k: str(uuid.uuid4()) for k in imgs}
    state = [x for k in imgs for x in (f"{k}:", ids[k])]
    req = {"model": "jev-1.16.0", "state": state, "questions": questions(len(frames)), "assets": {ids[k]: {"type": "image", "part": k.lower()} for k in imgs}}
    files = {"request": (None, json.dumps(req), "application/json"), **{k.lower(): (k.lower() + ".jpg", v, "image/jpeg") for k, v in imgs.items()}}
    t = time.time()
    r = requests.post(URL, files=files, timeout=180, headers={"Authorization": "Bearer " + os.environ["TYPESAFE_API_KEY"], "TypeSafe-Danger-Zone-Images": "true"})
    r.raise_for_status()
    body = r.json()
    checks = {k: round(body["answers"][k]["noul"] if want else 1 - body["answers"][k]["noul"], 3) for k, want in expected(len(frames)).items()}
    clip = aggregate(checks, len(frames))
    return {"checks": checks, "clip": clip, "fails": [k for k, p in clip.items() if p < 0.3], "unsure": [k for k, p in clip.items() if 0.3 <= p < 0.7],
            "score": round(sum(clip.values()) / len(clip), 4), "latency": round(time.time() - t, 2), "tokens": body["usage"]["input_tokens"], "video": info}


if __name__ == "__main__":
    print(json.dumps(gate(sys.argv[1], sys.argv[2]), indent=1))
