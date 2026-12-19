"""Jev gate: one request per banner, all checks as typed questions."""
import io, json, os, time, uuid
import requests
from PIL import Image
from spec import checklist, passed

URL = "https://api.typesafe.ai/v1/systemone"
MODEL = "jev-1.16.0"
PRICE_PER_MTOK = 0.021  # launch price for jev-1.16.0 until 2026-12-31, standard 0.042
YES, NO = 0.7, 0.3       # noul thresholds from the docs
SURE = 0.67              # choice top-probability threshold


def jpeg(path, side=1536):
    im = Image.open(path).convert("RGB")
    im.thumbnail((side, side))
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=90)
    return buf.getvalue()


def question(c):
    if c["kind"] == "noul":
        return {"type": "noul", "instructions": c["text"]}
    if c["kind"] == "choice":
        return {"type": "choice", "instructions": c["text"], "criteria": {o: None for o in c["options"]}}
    return {"type": "score", "instructions": c["text"], "criteria": c["options"]}


def ask(banner, ref, checks, boxes=True):
    ub, ur = str(uuid.uuid4()), str(uuid.uuid4())
    questions = {c["id"]: question(c) for c in checks}
    if boxes:
        questions["box_red_mug"] = {"type": "box", "instructions": "the red mug in the generated banner"}
        questions["box_blue_mug"] = {"type": "box", "instructions": "the blue mug in the generated banner"}
    req = {"model": MODEL, "questions": questions,
           "state": ["Generated marketing banner:", ub, "Product reference photo:", ur],
           "assets": {ub: {"type": "image", "part": "banner"}, ur: {"type": "image", "part": "ref"}}}
    files = {"request": (None, json.dumps(req), "application/json"),
             "banner": ("banner.jpg", jpeg(banner), "image/jpeg"),
             "ref": ("ref.jpg", jpeg(ref, 768), "image/jpeg")}
    t = time.time()
    r = requests.post(URL, files=files, timeout=120, headers={
        "Authorization": "Bearer " + os.environ["TYPESAFE_API_KEY"], "TypeSafe-Danger-Zone-Images": "true"})
    r.raise_for_status()
    return r.json(), time.time() - t


def verdict(checks, answers):
    """Per check: (answer, pass, unsure). Unsure answers go to a human."""
    out = {}
    for c in checks:
        a = answers[c["id"]]
        if c["kind"] == "noul":
            p = a["noul"]
            out[c["id"]] = {"answer": p >= 0.5, "p": p, "pass": passed(c, p >= 0.5), "unsure": NO < p < YES}
        elif c["kind"] == "choice":
            top = a["probabilities"][a["choice"]]
            out[c["id"]] = {"answer": a["choice"], "p": top, "pass": passed(c, a["choice"]), "unsure": top < SURE}
        else:
            out[c["id"]] = {"answer": a["score"], "p": a["confidence"], "pass": passed(c, a["score"]), "unsure": a["confidence"] < 0.3}
    return out


def gate(banner, ref, checks):
    resp, dt = ask(banner, ref, checks)
    v = verdict(checks, resp["answers"])
    boxes = {k[4:]: a["box"] for k, a in resp["answers"].items() if k.startswith("box_")}
    tokens = resp["usage"]["input_tokens"]
    return {"checks": v, "boxes": boxes, "latency": dt, "tokens": tokens,
            "cost": tokens * PRICE_PER_MTOK / 1e6, "model": resp["model"]}
