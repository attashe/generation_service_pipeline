"""Animated diagram: the joy portrait of the same seed rendered directly at 6 MP vs a 1.5 MP preview refined to 6 MP,
with Jev's probability that the portrait shows joy; then compute per accepted sheet. python anim/cascade.py"""
import json, shutil, sys
from pathlib import Path
from PIL import Image, ImageDraw
sys.path.insert(0, str(Path(__file__).parents[1]))
sys.path.insert(0, str(Path(__file__).parents[1] / "character"))
from common import *
from analyze import structural

CH = Path(__file__).parents[1] / "character"
W = H = 1080
FPS = 30
SEEDS = [1, 10, 13]
N = 16


def portrait(name):
    im = Image.open(CH / "sheets" / f"{name}.png").convert("RGB")
    w, h = im.size
    m = h // 40  # trim the edges of the neighbouring portraits
    return im.crop((m, h // 4 + m, int(w * 0.2) - m, h // 2 - m)).resize((200, 200 * (h // 4 - 2 * m) // (int(w * 0.2) - 2 * m)))


def main():
    g = {json.loads(l)["id"]: json.loads(l) for l in (CH / "sheet_gates.jsonl").read_text().splitlines()}
    share = {k: v["share_of_final"] for k, v in json.loads((CH / "flops.json").read_text()).items()}

    def accepted(v):
        return sum(1 for s in range(1, N + 1) if f"v2_{v}_{s}" in g and not any(p < 0.3 for p in structural(g[f"v2_{v}_{s}"]["checks"]).values()))

    plans = [("Direct 6 MP final, 25 steps", "final", 1.0, CODE),
             ("Preview + refine, 25 steps", "refine50", share["p_low"] + 1.0, JEV),
             ("Preview + refine, 12 steps", "refine50s12", share["p_low"] + 12 / 25, OK)]
    rows = []
    for label, v, cost, col in plans:
        n = sum(1 for s in range(1, N + 1) if f"v2_{v}_{s}" in g)
        if n < N:
            continue
        k = accepted(v)
        rows.append((label, k, cost * (N + 1) / (k + 1), col))  # expected cost of trying seeds in random order until one is accepted
    faces = [(portrait(f"v2_final_{s}"), portrait(f"v2_p_low_{s}"), portrait(f"v2_refine50_{s}"),
              g[f"v2_final_{s}"]["checks"]["portrait_2_expr"], g[f"v2_refine50_{s}"]["checks"]["portrait_2_expr"]) for s in SEEDS]
    pw, ph = faces[0][0].size
    dur = 13.0
    tmp = Path(__file__).parent / "_frames"
    shutil.rmtree(tmp, ignore_errors=True)
    tmp.mkdir()
    cols = [60, 390, 720]
    heads = ["Direct 6 MP", "1.5 MP preview", "Preview refined to 6 MP"]
    top = 230
    sc = 0.95
    tw, th = int(pw * sc), int(ph * sc)
    for f in range(int(dur * FPS)):
        s = f / FPS
        im = Image.new("RGB", (W, H), BG)
        d = ImageDraw.Draw(im)
        d.text((60, 50), "Preview first, then refine", font=font(46, True), fill=INK)
        d.text((60, 110), "Same prompt and seed. The \"joy\" portrait of the character sheet; Jev's probability that it shows joy.", font=font(21), fill=MUTED)
        for c, h in zip(cols, heads):
            d.text((c, top - 50), h, font=font(22, True), fill=INK)
        for i, (fin, pre, ref, pf, pr) in enumerate(faces):
            x = (s - 0.6 - 0.7 * i)
            if x < 0:
                continue
            a = ease(x / 0.6)
            y = top + i * (th + 18)
            for j, (c, img) in enumerate(zip(cols, (fin, pre, ref))):
                if s < 0.6 + 0.7 * i + 0.35 * j:
                    continue
                im.paste(img.resize((tw, th)), (c, y))
            pal = lambda p: OK if p >= 0.7 else BAD if p < 0.3 else REV
            if s > 0.9 + 0.7 * i:
                d.text((cols[0], y - 2), f"seed {SEEDS[i]}", font=font(15), fill=MUTED, anchor="lb")
                d.text((cols[0] + tw + 14, y + th // 2), f"{pf:.2f}", font=font(30, True), fill=pal(pf), anchor="lm")
            if s > 1.6 + 0.7 * i:
                d.text((cols[2] + tw + 14, y + th // 2), f"{pr:.2f}", font=font(30, True), fill=pal(pr), anchor="lm")
                d.line((cols[1] + tw + 12, y + th // 2, cols[2] - 12, y + th // 2), fill=MUTED, width=3)
                d.polygon([(cols[2] - 12, y + th // 2), (cols[2] - 24, y + th // 2 - 7), (cols[2] - 24, y + th // 2 + 7)], fill=MUTED)
        t0 = 5.0
        if s > t0:
            yb = top + len(SEEDS) * (th + 18) + 20
            d.text((60, yb), "Compute per accepted sheet, in direct 6 MP renders", font=font(28, True), fill=INK)
            mx = max(r[2] for r in rows)
            for i, (label, k, cost, col) in enumerate(rows):
                a = ease((s - t0 - 0.4 * i) / 1.0)
                y = yb + 56 + i * 58
                d.text((60, y + 4), label, font=font(22), fill=INK)
                bw = max(3, int(300 * cost / mx * a))
                d.rounded_rectangle((420, y + 4, 420 + bw, y + 36), 4, fill=col)
                d.text((432 + bw, y + 6), f"{cost:.2f}", font=font(22, True), fill=INK)
                d.text((432 + bw + 70, y + 6), f"{k} of {N} accepted", font=font(20), fill=MUTED)
            d.text((60, H - 50), "Accepted: no hard check below 0.3. Preview = 0.17 of a final; refine time does not shrink with denoise, it scales with steps.", font=font(16), fill=MUTED)
        im.save(tmp / f"{f:05d}.png")
    out = encode(tmp, "cascade_en", FPS)
    shutil.copy(tmp / f"{int(dur * FPS) - 1:05d}.png", OUT / "cascade_en_last.png")
    shutil.rmtree(tmp)
    return out, rows


if __name__ == "__main__":
    print(main())
