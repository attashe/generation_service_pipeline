"""Animated diagram: a clip plays while AuraFace similarity to the reference is plotted frame by frame; then the cost of one 5 s clip:
generation in Seedance vs checking every frame with GPT-6.2-sol or Jev.
python anim/video_check.py ru|en [clip_id]"""
import json, shutil, sys
from pathlib import Path
import cv2
from PIL import Image, ImageDraw
sys.path.insert(0, str(Path(__file__).parents[1]))
from common import *
import face

ROOT = Path(__file__).parents[1]
W = H = 1080
FPS = 30
# per 5 s clip at 24 fps. Seedance: official ByteDance price per 1M tokens x (5 s x width x height x 24 / 1024) tokens.
# GPT and Jev: every frame plus the reference, token counts measured on our banner and video checks.
COST = [("Seedance 2.5 · 1080p", 3.41, "#7a7f87"), ("Seedance 2.0 · 720p", 0.91, "#7a7f87"),
        ("GPT-6.2-sol", 0.38, "#f47230"), ("Jev", 0.005, JEV)]
T = {"ru": {"title": "Покадровая проверка: лицо уплывает", "sub": "Сходство лица с референсом по AuraFace, каждый кадр",
            "ref": "референс", "jev": "Jev, «тот же человек» по 8 кадрам: {p}", "y": "сходство", "x": "секунды",
            "cost": "Цена одного 5-секундного ролика", "gen": "генерация", "chk": "проверка каждого кадра",
            "note": "Seedance — официальный прайс ByteDance; GPT и Jev — оценка по токенам наших проверок"},
     "en": {"title": "Frame-by-frame check: the face drifts", "sub": "Face similarity to the reference with AuraFace, every frame",
            "ref": "reference", "jev": "Jev, \"same person\" over 8 frames: {p}", "y": "similarity", "x": "seconds",
            "cost": "Cost of one 5-second clip", "gen": "generation", "chk": "checking every frame",
            "note": "Seedance: official ByteDance pricing; GPT and Jev: estimated from the tokens of our checks"}}


def frames(path):
    cap = cv2.VideoCapture(str(path))
    out = []
    while True:
        ok, f = cap.read()
        if not ok:
            break
        out.append(Image.fromarray(cv2.cvtColor(f, cv2.COLOR_BGR2RGB)))
    return out, cap.get(cv2.CAP_PROP_FPS) or 24


def main(lang, clip):
    t = T[lang]
    fr, vfps = frames(ROOT / "video" / "shots" / f"{clip}.mp4")
    ref = Image.open(ROOT / "character" / "reference.png")
    cache = ROOT / "video" / f"aura_curve_{clip}.json"
    if cache.exists():
        sims = json.loads(cache.read_text())
    else:
        ref_e, _ = face.embed(ref)
        sims = []
        for i in range(0, len(fr), 3):
            e, _ = face.embed(fr[i])
            sims.append([i / vfps, None if e is None else round(float(e @ ref_e), 4)])
        cache.write_text(json.dumps(sims))
    gate = {json.loads(l)["id"]: json.loads(l) for l in (ROOT / "video" / "shots_gates.jsonl").read_text().splitlines()}[clip]
    jp = gate["clip"]["same_person"]
    clip_s = len(fr) / vfps
    dur = clip_s + 5.5
    vw = 380
    vh = int(vw * fr[0].height / fr[0].width)
    rthumb = ref.convert("RGB").resize((120, 180))
    px0, px1, py0, py1 = 520, 1020, 230, 600
    tmp = Path(__file__).parent / "_frames"
    shutil.rmtree(tmp, ignore_errors=True)
    tmp.mkdir()
    for f in range(int(dur * FPS)):
        s = f / FPS
        im = Image.new("RGB", (W, H), BG)
        d = ImageDraw.Draw(im)
        d.text((60, 50), t["title"], font=font(44, True), fill=INK)
        d.text((60, 108), t["sub"], font=font(24), fill=MUTED)
        k = min(int(s * vfps), len(fr) - 1)
        im.paste(fr[k].resize((vw, vh)), (60, 170))
        im.paste(rthumb, (60 + vw - 130, 180))
        d.rectangle((60 + vw - 130, 180, 60 + vw - 10, 360), outline="#ffffff", width=3)
        d.text((60 + vw - 70, 372), t["ref"], font=font(16, True), fill="#ffffff", anchor="mm")
        # plot
        d.line((px0, py1, px1, py1), fill=LINE, width=2)
        d.line((px0, py0, px0, py1), fill=LINE, width=2)
        for v in (0.25, 0.5, 0.75, 1.0):
            y = py1 - (py1 - py0) * v
            d.line((px0, y, px1, y), fill="#ecebe5", width=1)
            d.text((px0 - 10, y), f"{v:.2f}".replace(".", "," if lang == "ru" else "."), font=font(16), fill=MUTED, anchor="rm")
        d.text((px0, py0 - 30), t["y"], font=font(18), fill=MUTED)
        for sec in range(int(clip_s) + 1):
            x = px0 + (px1 - px0) * sec / clip_s
            d.line((x, py1, x, py1 + 6), fill=LINE, width=2)
            d.text((x, py1 + 10), str(sec), font=font(16), fill=MUTED, anchor="ma")
        d.text((px1, py1 + 44), t["x"], font=font(18), fill=MUTED, anchor="rm")
        pts = [(px0 + (px1 - px0) * ts / clip_s, py1 - (py1 - py0) * v) for ts, v in sims if v is not None and ts <= s]
        if len(pts) > 1:
            d.line(pts, fill=JEV, width=5, joint="curve")
        if pts:
            x, y = pts[-1]
            d.ellipse((x - 8, y - 8, x + 8, y + 8), fill=JEV, outline="#ffffff", width=2)
            cur = [v for ts, v in sims if v is not None and ts <= s][-1]
            d.text((x + 12, y - 30), f"{cur:.2f}".replace(".", "," if lang == "ru" else "."), font=font(24, True), fill=INK)
        if s > clip_s * 0.6:
            a = ease((s - clip_s * 0.6) / 0.8)
            col = tuple(int(lerp(int(BG[i:i + 2], 16), int(INK[i:i + 2], 16), a)) for i in (1, 3, 5))
            p = f"{jp:.2f}".replace(".", "," if lang == "ru" else ".")
            d.text((px0, py1 + 60), t["jev"].format(p=p), font=font(22), fill=col)
        # costs
        if s > clip_s + 0.3:
            a = ease((s - clip_s - 0.3) / 1.2)
            d.text((60, 760), t["cost"], font=font(30, True), fill=INK)
            mx = COST[0][1]
            for i, (name, v, col) in enumerate(COST):
                y = 820 + i * 52
                d.text((60, y + 4), name, font=font(22), fill=INK)
                bw = max(3, int(560 * v / mx * a))
                d.rounded_rectangle((360, y + 6, 360 + bw, y + 34), 4, fill=col)
                lab = ("$" + (f"{v:.3f}" if v < 0.01 else f"{v:.2f}")).replace(".", "," if lang == "ru" else ".")
                d.text((370 + bw, y + 4), lab, font=font(22, True), fill=INK)
            d.text((60, 1035), t["note"], font=font(16), fill=MUTED)
        im.save(tmp / f"{f:05d}.png")
    out = encode(tmp, f"video_check_{lang}", FPS)
    shutil.copy(tmp / f"{int(dur * FPS) - 1:05d}.png", OUT / f"video_check_{lang}_last.png")
    shutil.rmtree(tmp)
    return out


if __name__ == "__main__":
    print(main(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else "ltx_toast_final_1"))
