"""New photo series via GPT Image: shots of the character from the reference (video keyframes), a second character, and lookalikes
(same outfit, different face) as hard negatives for face similarity. Resumable; stops on a quota error.
python series/gen_series.py [max_images]"""
import base64, json, os, sys, time
from pathlib import Path
import requests

HERE = Path(__file__).parent
OUT = HERE / "images"
LOG = HERE / "series.jsonl"
REF = HERE.parent / "character" / "reference.png"
MODEL = "gpt-image-2.6-sunburst"
STYLE = "Photorealistic winter lifestyle campaign photo, natural skin texture, soft evening light, 35mm lens, no text, no logos, no watermark."
OUTFIT = ("mustard knitted beanie with a white pompom, dark green quilted puffer jacket with a red zipper pull, cream cable-knit scarf, "
          "charcoal wool trousers, brown leather boots, holding a glossy red mug with two cream stripes")
SAME = "The same woman as in the reference image: same face, same copper bob with a fringe, same freckles, same outfit. "
SHOTS = {
    "a_walk": SAME + "She walks towards the camera along a snowy forest path at dusk, holding the red mug, breath visible. Medium-wide shot, full body.",
    "a_sip": SAME + "Medium close-up: she wraps both hands around the red mug and takes a slow sip, eyes half closed, snowy pine forest behind her.",
    "a_face": SAME + "Close-up portrait: she looks up at falling snowflakes and smiles warmly, snowflakes on the beanie, the red mug near her chin.",
    "a_toast": SAME + "Medium shot on the porch of a wooden cabin with warm window light: she raises the red mug towards the camera in a toast and smiles.",
    "a_side": SAME + "Three-quarter profile, she stands at the edge of a frozen lake looking into the distance, holding the red mug with both hands.",
}
LOOKALIKE = ("A different woman, clearly not the person in the reference image: different face shape, different eyes and nose, {who}. "
             "She wears exactly the same outfit as in the reference: " + OUTFIT + ". Standing in a snowy pine forest at dusk, medium shot.")
LOOKS = {"l_1": "late thirties, dark brown straight hair", "l_2": "early twenties, platinum blonde bob", "l_3": "early thirties, auburn bob with a fringe and no freckles"}
HARD = ("A different woman, clearly not the person in the reference image, with the same copper-red bob with a fringe and exactly the same outfit as in the reference: " + OUTFIT +
        ". Only her face is different: {face}. Standing in a snowy pine forest at dusk, medium shot.")
HARD_FACES = {"h_1": "round face, wide-set dark brown eyes, broad nose, full lips, no freckles",
              "h_2": "long narrow face, deep-set grey eyes, aquiline nose, thin lips",
              "h_3": "heart-shaped face, large hazel eyes, small upturned nose, dimples",
              "h_4": "square jaw, hooded blue eyes, straight wide nose, strong eyebrows",
              "h_5": "oval face in her late forties, laugh lines, light brown eyes, wide mouth",
              "h_6": "soft round cheeks, almond-shaped green eyes set close together, button nose, many freckles"}
C_REF = ("Full-length character reference photo of a fictional woman in her sixties with short silver curly hair and round glasses, "
         "long camel wool coat, teal knitted gloves, mustard scarf, grey trousers, black winter boots, holding a white ceramic mug with a small red heart. "
         "She stands facing the camera, smiling, snowy pine forest at dusk in the background.")
C_SAME = "The same woman as in the reference image: same face, glasses, silver hair and outfit. "
C_SHOTS = {"c_sip": C_SAME + "Medium close-up: she sips from the white mug on a snowy wooden bench.",
           "c_face": C_SAME + "Close-up portrait: she laughs with her eyes closed, snow falling.",
           "c_walk": C_SAME + "She walks along a snowy village street with warm shop windows, holding the mug, medium-wide shot."}
B_REF = ("Full-length character reference photo of a fictional man in his forties with a short dark beard and grey temples, "
         "charcoal wool coat, burgundy knitted scarf, grey flat cap, dark jeans, tan boots, holding a matte blue enamel mug with a white star. "
         "He stands facing the camera, relaxed, neutral background of a snowy pine forest at dusk.")
B_SAME = "The same man as in the reference image: same face, beard, flat cap and outfit. "
B_SHOTS = {"b_sip": B_SAME + "Medium close-up: he sips from the blue mug by a campfire in the snow.",
           "b_face": B_SAME + "Close-up portrait: he laughs, looking slightly off camera, snow falling.",
           "b_walk": B_SAME + "He walks through deep snow between pine trees, holding the blue mug, medium-wide shot."}


def call(prompt, ref=None, size="1024x1536"):
    h = {"Authorization": "Bearer " + os.environ["OPENAI_API_KEY"]}
    data = {"model": MODEL, "prompt": prompt + " " + STYLE, "size": size, "quality": "medium"}
    if ref is None:
        r = requests.post("https://api.openai.com/v1/images/generations", headers=h, json=data, timeout=600)
    else:
        with open(ref, "rb") as f:
            r = requests.post("https://api.openai.com/v1/images/edits", headers=h, files=[("image[]", (Path(ref).name, f, "image/png"))], data=data, timeout=600)
    if r.status_code != 200:
        raise RuntimeError(f"{r.status_code} {r.text[:300]}")
    j = r.json()
    return base64.b64decode(j["data"][0]["b64_json"]), j.get("usage", {})


def jobs():
    yield "b_ref_1", B_REF, None
    yield "b_ref_2", B_REF, None
    for v in (1, 2):
        for k, p in SHOTS.items():
            yield f"{k}_{v}", p, REF
        for k, who in LOOKS.items():
            yield f"{k}_{v}", LOOKALIKE.format(who=who), REF
        for k, p in B_SHOTS.items():
            yield f"{k}_{v}", p, OUT / "b_ref_1.png"
    for v in range(3, 9):
        for k, p in SHOTS.items():
            yield f"{k}_{v}", p, REF
    for v in (1, 2, 3):
        for k, face in HARD_FACES.items():
            yield f"{k}_{v}", HARD.format(face=face), REF
    yield "c_ref_1", C_REF, None
    for v in (1, 2, 3, 4):
        for k, p in C_SHOTS.items():
            yield f"{k}_{v}", p, OUT / "c_ref_1.png"
        for k, p in B_SHOTS.items():
            if v > 2:
                yield f"{k}_{v}", p, OUT / "b_ref_1.png"
    for v in range(9, 13):
        for k, p in SHOTS.items():
            yield f"{k}_{v}", p, REF


if __name__ == "__main__":
    cap = int(sys.argv[1]) if len(sys.argv) > 1 else 10**6
    budget = float(sys.argv[2]) if len(sys.argv) > 2 else 10**6  # dollars for this run, from the usage the API reports
    spent = 0.0
    OUT.mkdir(parents=True, exist_ok=True)
    done = {json.loads(l)["id"] for l in LOG.read_text().splitlines()} if LOG.exists() else set()
    n = 0
    for gid, prompt, ref in jobs():
        if gid in done:
            continue
        if n >= cap:
            break
        t = time.time()
        try:
            png, usage = call(prompt, ref)
        except RuntimeError as e:
            print(gid, "FAILED", e, flush=True)
            if "insufficient_quota" in str(e) or "billing" in str(e):
                break
            continue
        (OUT / f"{gid}.png").write_bytes(png)
        with LOG.open("a") as f:
            f.write(json.dumps({"id": gid, "ref": None if ref is None else Path(ref).name, "prompt": prompt, "seconds": round(time.time() - t, 1), "usage": usage}) + "\n")
        n += 1
        d = usage.get("input_tokens_details", {})
        spent += (d.get("image_tokens", 0) * 8 + d.get("text_tokens", 0) * 5 + usage.get("output_tokens", 0) * 30) / 1e6
        print(gid, round(time.time() - t, 1), f"spent {spent:.2f}", flush=True)
        if spent >= budget:
            break
