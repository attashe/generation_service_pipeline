"""Static figure: who is the same person? AuraFace cosine vs Jev (face-only question) per group of images. -> figures/p3_identity_{ru,en}.png"""
import json, sys
from pathlib import Path
from PIL import Image, ImageDraw
sys.path.insert(0, str(Path(__file__).parent / "anim"))
from common import font, INK, MUTED, LINE, JEV

ROOT = Path(__file__).parent
OUT = ROOT / "figures"
GROUPS = [("series: same woman", "Та же героиня, новые сцены", "Same woman, new scenes"),
          ("sheet portraits", "Портреты листа персонажа", "Character sheet portraits"),
          ("reference candidates", "Кандидаты других моделей по тому же описанию", "Other models' candidates, same description"),
          ("series: same hair and outfit, different face", "Та же причёска и одежда, другое лицо", "Same hair and outfit, prompted a different face"),
          ("series: lookalike, same outfit", "Та же одежда, другая причёска", "Same outfit, different hair"),
          ("series: other person", "Другие персонажи", "Other characters")]
AURA = "#3d4451"


def main(lang):
    rows = [json.loads(l) for l in (ROOT / "data" / "face_eval.jsonl").read_text().splitlines() if l.strip()]
    rows = [r for r in rows if r["id"] not in ("l_3_1", "l_3_2")]  # GPT Image kept the original face despite the prompt
    W, H = 1800, 220 + 110 * len(GROUPS) + 120
    im = Image.new("RGB", (W, H), "#ffffff")
    d = ImageDraw.Draw(im)
    ru = lang == "ru"
    d.text((60, 40), "Тот же ли это человек?" if ru else "Is it the same person?", font=font(44, True), fill=INK)
    d.text((60, 100), ("Каждая точка — одно изображение против референса. Слева специализированная модель лиц AuraFace, справа Jev с вопросом «только по чертам лица»."
                       if ru else "Each dot is one image against the reference. Left: the AuraFace face model. Right: Jev asked to judge facial features only."), font=font(24), fill=MUTED)
    lx, pw = 640, 520
    panels = [(lx, "AuraFace, косинус" if ru else "AuraFace, cosine", "auraface", AURA, (0.0, 1.0)),
              (lx + pw + 60, "Jev, вероятность «тот же»" if ru else "Jev, probability of \"same\"", "face_only", JEV, (0.0, 1.0))]
    top = 200
    for x0, title, key, col, (lo, hi) in panels:
        d.text((x0, top - 40), title, font=font(24, True), fill=col)
        for v in (0, 0.25, 0.5, 0.75, 1.0):
            x = x0 + pw * (v - lo) / (hi - lo)
            d.line((x, top, x, top + 110 * len(GROUPS)), fill=LINE, width=1)
            d.text((x, top + 110 * len(GROUPS) + 8), f"{v:g}".replace(".", "," if ru else "."), font=font(18), fill=MUTED, anchor="ma")
    for gi, (g, gru, gen) in enumerate(GROUPS):
        y = top + 110 * gi + 55
        sel = [r for r in rows if r["group"] == g]
        d.text((60, y - 14), (gru if ru else gen), font=font(22), fill=INK)
        d.text((60, y + 14), f"n = {len(sel)}", font=font(18), fill=MUTED)
        for x0, _, key, col, (lo, hi) in panels:
            vals = [r["auraface"] if key == "auraface" else r["jev"][key] for r in sel]
            vals = [v for v in vals if v is not None]
            for i, v in enumerate(sorted(vals)):
                x = x0 + pw * (max(lo, min(hi, v)) - lo) / (hi - lo)
                jy = y + ((i % 5) - 2) * 7
                d.ellipse((x - 7, jy - 7, x + 7, jy + 7), fill=col, outline="#ffffff", width=2)
            if vals:
                m = sorted(vals)[len(vals) // 2]
                x = x0 + pw * (m - lo) / (hi - lo)
                d.line((x, y - 30, x, y + 30), fill=INK, width=3)
    d.multiline_text((60, H - 90), ("Вертикальная черта — медиана группы. Одежда и причёска сбивают Jev, лицо он различает хуже специализированной модели."
                          if ru else "Bar: group median. At its 0.7 threshold Jev calls 8 of 8 other-model candidates the same person; AuraFace at 0.5 passes 1 of 8,\nbut also misses 11 of 60 true matches (profile, mug over the face). The same-hair group fools both at their thresholds."), font=font(20), fill=MUTED)
    im.save(OUT / f"p3_identity_{lang}.png")


if __name__ == "__main__":
    main("en")
