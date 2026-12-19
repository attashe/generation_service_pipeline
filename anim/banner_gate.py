"""Animated diagram: banners travel through code -> detectors -> Jev and land in accept / review / reject, using the routed gate's real verdicts.
python anim/banner_gate.py ru|en"""
import json, random, shutil, sys
from pathlib import Path
from PIL import Image, ImageDraw
sys.path.insert(0, str(Path(__file__).parents[1]))
from common import *
from spec import ROOT, checklist, decide, load_brief, NOTES
from report import rows, reference
from routing import ROUTE

W = H = 1080
FPS = 30
T = {"ru": {"title": "Путь баннера через проверки", "sub": "Чек-лист из брифа · каждая проверка на своём уровне",
            "code": ("Код", "миллисекунды"), "detect": ("Детекторы", "YOLO + SAM, ~6 с"), "jev": ("Jev", "0,2 с · $0,0001"),
            "accept": "Принят", "review": "На просмотр", "reject": "Отклонён", "total": "Все 120 баннеров стенда",
            "foot": "Проверка 1000 баннеров: Jev ≈ $0,11 · GPT-6.2-sol ≈ $6,79", "pre": "предварительно: эталон без ручной проверки"},
     "en": {"title": "A banner's path through the checks", "sub": "Checklist from the brief · each check on its own tier",
            "code": ("Code", "milliseconds"), "detect": ("Detectors", "YOLO + SAM, ~6 s"), "jev": ("Jev", "0.2 s · $0.0001"),
            "accept": "Accepted", "review": "Review", "reject": "Rejected", "total": "All 120 banners on the bench",
            "foot": "Checking 1000 banners: Jev ≈ $0.11 · GPT-6.2-sol ≈ $6.79", "pre": "preliminary: reference without human review"}}


def verdicts():
    checks = checklist(load_brief())
    expected = {c["id"]: c["expected"] for c in checks}
    gen = {r["id"]: r for r in rows("gen.jsonl")}
    jev = {r["id"]: r for r in rows("checks_jev.jsonl")}
    det = {r["id"]: r for r in rows("checks_detect.jsonl")}
    code = {r["id"]: r["checks"] for r in rows("checks_code.jsonl")}
    out = []
    for g, r in gen.items():
        if r["generator"].startswith("article1"):
            continue
        tiers = {"code": [code[g]["aspect"]["pass"]], "detect": [], "jev": []}
        v = {"code_aspect": {"pass": code[g]["aspect"]["pass"]}}
        for k, tier in ROUTE.items():
            if tier == "detect":
                ok = det[g]["checks"][k] == expected[k]
                v[k] = {"pass": ok}
                tiers["detect"].append(ok)
            elif tier == "jev":
                v[k] = jev[g]["checks"][k]
                tiers["jev"].append(None if v[k].get("unsure") else v[k]["pass"])
        state = {t: ("fail" if False in xs else "unsure" if None in xs else "pass") for t, xs in tiers.items()}
        out.append({"id": g, "path": ROOT / r["path"], "tiers": state, "verdict": decide(v)})
    return out


CHECKS = {"ru": {"code": ["формат кадра", "контраст *", "зона заголовка *"], "detect": ["обе кружки на месте", "раскладка", "нет людей", "нет лишнего"],
                 "jev": ["две полоски", "одна звезда", "угловатая ручка", "нет текста", "нет брака"]},
          "en": {"code": ["aspect ratio", "contrast *", "headline zone *"], "detect": ["both mugs present", "layout", "no people", "no extras"],
                 "jev": ["two stripes", "one star", "angular handle", "no text", "no broken mug"]}}
MARK = {"pass": "✓", "unsure": "?", "fail": "✕"}


def badge(d, x, y, state):
    col = {"pass": OK, "unsure": REV, "fail": BAD}[state]
    d.ellipse((x - 13, y - 13, x + 13, y + 13), fill=col, outline="#ffffff", width=2)
    d.text((x, y + 1), MARK[state], font=SYM, fill="#ffffff", anchor="mm")


def main(lang):
    global SYM
    from PIL import ImageFont
    SYM = ImageFont.truetype("C:/Windows/Fonts/seguisym.ttf", 18)
    t = T[lang]
    vs = verdicts()
    totals = {k: sum(x["verdict"] == k for x in vs) for k in ("accept", "review", "reject")}
    random.seed(7)
    show = []
    for k, n in (("accept", 4), ("review", 2), ("reject", 3)):
        show += random.sample([x for x in vs if x["verdict"] == k], n)
    random.shuffle(show)
    tw, th = 150, 84
    thumbs = [thumb(x["path"], tw, th) for x in show]
    gates = [("code", CODE), ("detect", DET), ("jev", JEV)]
    gx = [150, 350, 550]
    gtop, gbot, lane = 190, 560, 650
    bins = {"accept": (700, 200, OK), "review": (700, 400, REV), "reject": (700, 600, BAD)}
    start, gap, travel = 1.8, 0.95, 3.4
    end_show = start + gap * len(show) + travel
    dur = end_show + 4.5
    tmp = Path(__file__).parent / "_frames"
    shutil.rmtree(tmp, ignore_errors=True)
    tmp.mkdir()
    for f in range(int(dur * FPS)):
        s = f / FPS
        im = Image.new("RGB", (W, H), BG)
        d = ImageDraw.Draw(im)
        d.text((60, 50), t["title"], font=font(46, True), fill=INK)
        d.text((60, 112), t["sub"], font=font(26), fill=MUTED)
        d.line((0, lane, 640, lane), fill=LINE, width=4)
        pos = []
        for i, x in enumerate(show):
            p = (s - start - gap * i) / travel
            if 0 <= p < 0.75:
                pos.append(lerp(-tw / 2, gx[-1], p / 0.75))
        for j, ((key, col), x) in enumerate(zip(gates, gx)):
            a = ease((s - 0.3 - 0.25 * j) / 0.6)
            if a <= 0:
                continue
            busy = any(abs(cx - x) < 50 for cx in pos)
            y0 = gtop + int(20 * (1 - a))
            rounded(d, (x - 92, y0, x + 92, gbot), fill="#ffffff", outline=col, width=6 if busy else 3)
            d.text((x, y0 + 36), t[key][0], font=font(27, True), fill=col, anchor="mm")
            for li, part in enumerate(t[key][1].split(", ")):
                d.text((x, y0 + 70 + 22 * li), part, font=font(17), fill=MUTED, anchor="mm")
            for li, c in enumerate(CHECKS[lang][key]):
                d.text((x - 80, y0 + 130 + 30 * li), "• " + c, font=font(15), fill=INK)
            d.line((x, gbot, x, lane - 10), fill=col, width=2)
            if key == "code":
                d.text((x - 80, gbot - 40), "* " + ("подсказка дизайнеру" if lang == "ru" else "note for the designer"), font=font(14), fill=MUTED)
        for k, (bx, by, col) in bins.items():
            rounded(d, (bx - 20, by - 10, W - 30, by + 170), fill="#ffffff", outline=col, width=3)
            d.text((bx, by + 6), t[k], font=font(26, True), fill=col)
        counts = {k: 0 for k in bins}
        landed = {k: [] for k in bins}
        moving = []
        for i, (x, tb) in enumerate(zip(show, thumbs)):
            p = (s - start - gap * i) / travel
            if p < 0:
                continue
            if p >= 1:
                counts[x["verdict"]] += 1
                landed[x["verdict"]].append(tb)
                continue
            bx, by, _ = bins[x["verdict"]]
            if p < 0.75:
                cx, cy = lerp(-tw / 2, gx[-1], p / 0.75), lane
            else:
                q = ease((p - 0.75) / 0.25)
                cx, cy = lerp(gx[-1], bx + 170, q), lerp(lane, by + 110, q)
            passed = [k for k, g in zip(("code", "detect", "jev"), gx) if cx >= g or p >= 0.75]
            moving.append((cx, cy, tb, [x["tiers"][k] for k in passed]))
        for k, (bx, by, col) in bins.items():
            n = counts[k]
            if s > end_show:
                n = round(lerp(n, totals[k], ease((s - end_show) / 1.6)))
            d.text((W - 50, by + 4), str(n), font=font(30, True), fill=col, anchor="ra")
            for j, tb in enumerate(landed[k][-3:]):
                im.paste(tb.resize((96, 54)), (bx + j * 104, by + 60))
        for cx, cy, tb, marks in moving:
            im.paste(tb, (int(cx - tw / 2), int(cy - th / 2)))
            d.rectangle((int(cx - tw / 2), int(cy - th / 2), int(cx + tw / 2), int(cy + th / 2)), outline="#ffffff", width=2)
            for m, st in enumerate(marks):
                badge(d, int(cx - tw / 2 + 16 + m * 30), int(cy + th / 2 + 4), st)
        if s > end_show:
            a = ease((s - end_show) / 0.8)
            col = tuple(int(lerp(int(BG[i:i + 2], 16), int(INK[i:i + 2], 16), a)) for i in (1, 3, 5))
            d.text((60, 830), t["total"], font=font(30, True), fill=col)
            d.text((60, 880), t["foot"], font=font(26), fill=col)
            d.text((60, 930), t["pre"], font=font(20), fill="#b3261e")
        im.save(tmp / f"{f:05d}.png")
        if f == int(6.2 * FPS):
            im.save(OUT / f"banner_gate_{lang}_mid.png")
    out = encode(tmp, f"banner_gate_{lang}", FPS)
    shutil.copy(tmp / f"{int(dur * FPS) - 1:05d}.png", OUT / f"banner_gate_{lang}_last.png")
    shutil.rmtree(tmp)
    return out


if __name__ == "__main__":
    print(main(sys.argv[1]))
