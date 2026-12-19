"""Static figure: the four mini-clip shots from LTX-2.5 and MiniMax H3, a middle frame each, with AuraFace median and Jev "same person". -> figures/p3_shots_en.png"""
import json, sys
from pathlib import Path
from PIL import Image, ImageDraw
sys.path.insert(0, str(Path(__file__).parent / "anim"))
sys.path.insert(0, str(Path(__file__).parent / "video"))
from common import font, INK, MUTED, JEV
from frames import sample

ROOT = Path(__file__).parent
rep = json.loads((ROOT / "video" / "shots_report.json").read_text())
SHOTS = [("walk", "Walking"), ("sip", "Sip"), ("face", "Close-up"), ("toast", "Toast")]
MODELS = [("ltx", "LTX-2.5, from a keyframe"), ("h3", "MiniMax H3, from the reference")]


def best(model, shot):
    ids = [f"{model}_{shot}_final_{s}" for s in (1, 2)]
    return max(ids, key=lambda k: rep[k]["jev_score"] + rep[k]["aura_median"])


tw, th = 400, 600
W = 60 + 4 * (tw + 20) + 40
H = 200 + 2 * (th + 130) + 60
im = Image.new("RGB", (W, H), "#ffffff")
d = ImageDraw.Draw(im)
d.text((60, 40), "Mini-clip, four shots at 1.4 MP", font=font(44, True), fill=INK)
d.text((60, 100), "Middle frame of each shot. Under it: AuraFace median similarity to the reference over 8 frames, and Jev's \"same person\" (facial features only).", font=font(22), fill=MUTED)
for r, (m, lab) in enumerate(MODELS):
    y = 170 + r * (th + 130)
    d.text((60, y), lab, font=font(28, True), fill=INK)
    for c, (shot, sl) in enumerate(SHOTS):
        k = best(m, shot)
        fr, _ = sample(ROOT / "video" / "shots" / f"{k}.mp4", 8)
        f = fr[4]
        f = f.resize((tw, round(tw * f.height / f.width)))
        f = f.crop((0, (f.height - th) // 2, tw, (f.height - th) // 2 + th)) if f.height > th else f
        x = 60 + c * (tw + 20)
        im.paste(f, (x, y + 45))
        g = rep[k]
        d.text((x, y + 45 + th + 10), sl, font=font(22, True), fill=INK)
        d.text((x, y + 45 + th + 42), f"AuraFace {g['aura_median']:.2f}", font=font(22), fill=INK)
        d.text((x + 190, y + 45 + th + 42), f"Jev {g['jev_same_person']:.2f}", font=font(22), fill=JEV)
d.text((60, H - 50), "First batch (full body, face about 73 px): AuraFace median 0.23 for both models; Jev 0.72 for LTX and 0.83 for H3.", font=font(20), fill=MUTED)
im.save(ROOT / "figures" / "p3_shots_en.png")
