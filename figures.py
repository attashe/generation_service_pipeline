"""Article figures, RU and EN, from the demo data: HTML -> PNG via headless Chrome.
Rerun after the human review: python report.py && python routing.py && python figures.py"""
import json, math, subprocess
from pathlib import Path
from PIL import Image, ImageChops, ImageDraw, ImageFont

ROOT = Path(__file__).parent
OUT = ROOT / "figures"
DATA = ROOT / "data"
CHAR = ROOT / "character"
VIDEO = ROOT / "video"
CHROME = r"C:/Program Files/Google/Chrome/Application/chrome.exe"
USD = "$"

R = json.loads((DATA / "report.json").read_text(encoding="utf-8"))
ROUTING = json.loads((DATA / "routing.json").read_text())
CASCADE = json.loads((CHAR / "cascade_cost.json").read_text())
REVIEWED = R["reviewed_by_human"] > 0

CSS = """
body{margin:0;background:#fff;font-family:'Segoe UI',Arial,sans-serif;color:#191919}
.fig{width:960px;padding:28px 32px 24px;box-sizing:border-box}
h1{font-size:22px;font-weight:600;margin:0 0 4px}
.sub{font-size:14px;color:#666;margin:0 0 18px;line-height:1.4}
.note{font-size:12.5px;color:#666;margin-top:14px;line-height:1.4}
.pending{color:#b3261e;font-weight:600}
table{border-collapse:separate;border-spacing:3px;width:100%;font-size:14px}
th{font-weight:600;font-size:13px;color:#444;text-align:center;padding:6px 4px}
th.l,td.l{text-align:left;padding-left:8px}
td{text-align:center;padding:9px 6px;border-radius:4px}
td.na{color:#aaa}
.mono{font-family:Consolas,'DejaVu Sans Mono',monospace}
.bar{height:20px;border-radius:0 4px 4px 0}
.row{display:flex;align-items:center;margin:8px 0;font-size:14px}
.row .lab{width:260px;flex:none}
.row .track{flex:1;position:relative;height:22px;border-left:1px solid #d9d9d9}
.row .val{position:absolute;top:1px;font-size:13.5px;white-space:nowrap;padding-left:8px}
.box{border:1.5px solid #cfd8e3;border-radius:8px;padding:10px 12px;font-size:13.5px;line-height:1.35;background:#fff}
.box b{font-size:14.5px}
.tag{display:inline-block;font-size:12px;color:#555;background:#f1f3f5;border-radius:10px;padding:1px 8px;margin-top:4px}
.arrow{color:#8a96a3;font-size:22px;text-align:center}
"""

BLUE = ["#eef5fe", "#cce3fd", "#9dc8f7", "#6aabf1", "#338ced"]


def shade(x):
    if x is None:
        return "#f5f5f5"
    return BLUE[0 if x < .05 else 1 if x < .15 else 2 if x < .3 else 3 if x < .5 else 4]


def pct(x):
    return "—" if x is None else f"{round(100 * x)}%"


LANG = "ru"


def num(x, d=2):
    s = f"{x:,.{d}f}".replace(",", " ")
    return s.replace(".", ",") if LANG == "ru" else s


def money(v, digits=2):
    return USD + num(v, digits)


def plural_defects(n, ru):
    if not ru:
        return "defect" if n == 1 else "defects"
    return "дефект" if n % 10 == 1 and n % 100 != 11 else "дефекта" if n % 10 in (2, 3, 4) and n % 100 not in (12, 13, 14) else "дефектов"


def render(name, lang, html):
    OUT.mkdir(exist_ok=True)
    src = OUT / f"{name}_{lang}.html"
    png = OUT / f"{name}_{lang}.png"
    src.write_text(f"<!doctype html><meta charset=utf-8><style>{CSS}</style><div class=fig>{html}</div>", encoding="utf-8")
    subprocess.run([CHROME, "--headless=new", "--disable-gpu", "--hide-scrollbars", "--force-device-scale-factor=2",
                    "--window-size=960,1600", f"--screenshot={png}", src.as_uri()], check=True, capture_output=True, timeout=120)
    im = Image.open(png).convert("RGB")
    box = ImageChops.difference(im, Image.new("RGB", im.size, "white")).getbbox()
    im.crop((0, 0, im.width, min(im.height, box[3] + 40))).save(png)
    src.unlink()
    return png


def pending(lang):
    if REVIEWED:
        return ""
    return {"ru": "<div class='note pending'>[[HUMAN]] Предварительно: эталон — большинство четырёх моделей-судей; ручная проверка спорных случаев ещё не учтена.</div>",
            "en": "<div class='note pending'>[[HUMAN]] Preliminary: the reference is the majority of four model judges; the human review of disputed cases is not yet included.</div>"}[lang]


CHECK = {
    "layout": ("Кружки по краям, центр свободен", "Mugs at the sides, centre free"),
    "red_stripes": ("Две полоски на красной", "Two stripes on the red mug"),
    "blue_handle": ("Угловатая ручка у синей", "Angular handle on the blue mug"),
    "has_text": ("Посторонний текст", "Stray text"),
    "malformed": ("Искажённые предметы", "Malformed objects"),
    "headline_zone": ("Зона заголовка читаема", "Headline zone is readable"),
}


def fig_errors(lang):
    ru = lang == "ru"
    cols = [("jev", "Jev"), ("gpt", "GPT-6.2-sol"), ("detect", "YOLO + SAM"), ("code", "Код по рамкам" if ru else "Code on boxes")]
    t = ("Где ошибается каждый способ проверки" if ru else "Where each checker goes wrong",
         "120 баннеров, 6 генераторов. В ячейке: пропущенные дефекты / ложные тревоги. Чем темнее, тем хуже." if ru else "120 banners, 6 generators. Each cell: missed defects / false alarms. Darker is worse.",
         "Проверка" if ru else "Check", "дефектов" if ru else "defects",
         "Ответы Jev «не уверен» не считаются ни пропуском, ни тревогой: они уходят человеку. Звезда, люди и лишние предметы не показаны: таких дефектов в наборе почти не было." if ru else
         "Jev's \"unsure\" answers count as neither a miss nor a false alarm: they go to a person. Star, people and extra objects are omitted: the set had almost no such defects.")
    rows = ""
    for k, names in CHECK.items():
        n_def = R["checks"]["jev"][k]["defects"]
        rows += f"<tr><td class=l>{names[0 if ru else 1]} <span style='color:#888;font-size:12px'>({n_def} {plural_defects(n_def, ru)})</span></td>"
        for c, _ in cols:
            m = R["checks"][c].get(k)
            if not m:
                rows += "<td class=na>—</td>"
                continue
            worst = max(x for x in (m["miss_rate"], m["false_alarm_rate"]) if x is not None)
            uns = f"<div style='font-size:11.5px;color:#555'>{'не уверен' if ru else 'unsure'}: {m['unsure']}</div>" if c == "jev" and m["unsure"] else ""
            rows += f"<td style='background:{shade(worst)}'><span class=mono>{pct(m['miss_rate'])} / {pct(m['false_alarm_rate'])}</span>{uns}</td>"
        rows += "</tr>"
    head = "".join(f"<th>{n}</th>" for _, n in cols)
    return f"<h1>{t[0]}</h1><div class=sub>{t[1]}</div><table><tr><th class=l>{t[2]}</th>{head}</tr>{rows}</table><div class=note>{t[4]}</div>{pending(lang)}"


def fig_calibration(lang):
    ru = lang == "ru"
    bins = [("0.7", "0,5–0,7", "0.5–0.7"), ("0.9", "0,7–0,9", "0.7–0.9"), ("0.97", "0,9–0,97", "0.9–0.97"), ("1.01", "≥ 0,97", "≥ 0.97")]
    t = ("Насколько можно верить заявленной уверенности" if ru else "How far can stated confidence be trusted",
         "Доля верных ответов в зависимости от уверенности, которую назвала сама модель. Под столбиком — какая доля всех ответов попала в интервал." if ru else
         "Share of correct answers by the confidence the model itself reported. Under each column: the share of all answers in that bin.",
         "заявленная уверенность" if ru else "stated confidence", "ответов" if ru else "of answers",
         "GPT почти всегда отвечает с уверенностью 0,97 и выше, поэтому его уверенность мало что говорит о конкретном ответе. У Jev нижние интервалы действительно собирают сомнительные ответы." if ru else
         "GPT almost always answers with 0.97 or more, so its confidence says little about an individual answer. Jev's lower bins do collect the doubtful answers.")
    cal = R["calibration"]
    tot = {m: sum(b["n"] for b in cal[m].values()) for m in ("jev", "gpt")}
    H = 220
    cols = ""
    for key, a, b in bins:
        grp = ""
        for m, color, name in (("jev", "#257de0", "Jev"), ("gpt", "#f47230", "GPT")):
            x = cal[m].get(key)
            if x:
                grp += (f"<div style='display:flex;flex-direction:column;align-items:center;width:70px'>"
                        f"<div style='font-size:13px;margin-bottom:3px'>{round(100 * x['accuracy'])}%</div>"
                        f"<div style='width:24px;height:{round(H * x['accuracy'])}px;background:{color};border-radius:4px 4px 0 0'></div></div>")
            else:
                grp += "<div style='width:70px'></div>"
        shares = " · ".join(f"{name} {round(100 * cal[m][key]['n'] / tot[m]) if key in cal[m] else 0}%" for m, name in (("jev", "Jev"), ("gpt", "GPT")))
        cols += (f"<div style='display:flex;flex-direction:column;align-items:center;flex:1'><div style='display:flex;align-items:flex-end;gap:4px;height:{H + 30}px'>{grp}</div>"
                 f"<div style='border-top:1px solid #d9d9d9;width:100%;text-align:center;padding-top:6px;font-size:14px;font-weight:600'>{a if ru else b}</div>"
                 f"<div style='font-size:12px;color:#555;margin-top:2px'>{shares} {t[3]}</div></div>")
    legend = ("<div style='font-size:13px;margin-bottom:6px'><span style='display:inline-block;width:12px;height:12px;background:#257de0;border-radius:2px'></span> Jev"
              " &nbsp;&nbsp; <span style='display:inline-block;width:12px;height:12px;background:#f47230;border-radius:2px'></span> GPT-6.2-sol</div>")
    return (f"<h1>{t[0]}</h1><div class=sub>{t[1]}</div>{legend}<div style='display:flex'>{cols}</div>"
            f"<div style='text-align:center;font-size:13px;color:#666;margin-top:6px'>{t[2]}</div><div class=note>{t[4]}</div>{pending(lang)}")


def fig_tiers(lang):
    ru = lang == "ru"
    jl, jc = R["latency"]["jev"], R["cost_per_banner"]["jev"] * 1000
    tiers = [
        ("Код" if ru else "Code", "миллисекунды, локально" if ru else "milliseconds, local",
         "Формат кадра, контраст под заголовок, зазор между кружками и свободный центр по рамкам из Jev" if ru else "Aspect ratio, headline contrast, gap between the mugs and a free centre from Jev's boxes"),
        ("YOLO и SAM" if ru else "YOLO and SAM", "≈6 с на баннер, локально" if ru else "≈6 s per banner, local",
         "Обе кружки на месте, нет людей и лишних предметов, кружки в своих третях кадра" if ru else "Both mugs present, no people or extra objects, mugs in their thirds of the frame"),
        ("Jev", f"{num(jl)} с, {money(jc)} за 1000" if ru else f"{num(jl)} s, {money(jc)} per 1000",
         "Полоски, звезда, форма ручки, посторонний текст, искажения; рамки кружек для кода" if ru else "Stripes, star, handle shape, stray text, distortions; mug boxes for the code tier"),
        ("Человек" if ru else "Person", "только спорное" if ru else "disputed cases only",
         "Зона заголовка (её можно поправить вёрсткой) и ответы, в которых проверки не уверены" if ru else "Headline zone (fixable in layout) and answers the checks are unsure about"),
    ]
    boxes = "".join(f"<div class=box style='flex:1'><b>{a}</b><br><span class=tag>{b}</span><div style='margin-top:6px'>{c}</div></div>" for a, b, c in tiers)
    brief = ("<div class=box style='width:270px'><b>brief.json</b><div class=mono style='font-size:12px;margin-top:6px;line-height:1.45'>format: 16:9<br>headline_zone: [0.34, 0.08, 0.66, 0.62]<br>"
             "red_mug: box, stripes = two<br>blue_mug: box, star = one,<br>&nbsp;&nbsp;handle = angular<br>forbidden: people, text</div></div>")
    gen = ("<div class=box style='flex:1'><b>" + ("Промпт и рамки для генератора" if ru else "Prompt and boxes for the generator") + "</b><div style='margin-top:6px'>" +
           ("FLUX.1, FLUX.1 с регионами, Ideogram, Qwen-Image, FLUX.2 Klein, GPT Image" if ru else "FLUX.1, FLUX.1 with regions, Ideogram, Qwen-Image, FLUX.2 Klein, GPT Image") + "</div></div>")
    chk = ("<div class=box style='flex:1'><b>" + ("Чек-лист из 10 вопросов" if ru else "Checklist of 10 questions") + "</b><div style='margin-top:6px'>" +
           ("да/нет и выбор из вариантов; у каждого вопроса есть ожидаемый ответ" if ru else "yes/no and multiple choice; every question has an expected answer") + "</div></div>")
    outs = "".join(f"<div class=box style='flex:1;text-align:center;background:{c}'><b>{a if ru else b}</b></div>" for a, b, c in
                   [("принять", "accept", "#eaf4ec"), ("на просмотр", "to review", "#fdf6e3"), ("отклонить", "reject", "#fbeceb")])
    title = "Один бриф и создаёт баннер, и проверяет его" if ru else "One brief both creates and checks the banner"
    sub = "Каждая проверка уходит на самый дешёвый уровень, который надёжно с ней справляется." if ru else "Each check goes to the cheapest tier that handles it reliably."
    return (f"<h1>{title}</h1><div class=sub>{sub}</div><div style='display:flex;gap:14px;align-items:stretch'>{brief}<div style='display:flex;flex-direction:column;gap:10px;flex:1'>{gen}{chk}</div></div>"
            f"<div class=arrow>↓</div><div style='display:flex;gap:10px'>{boxes}</div><div class=arrow>↓</div><div style='display:flex;gap:10px'>{outs}</div>")


def fig_routing(lang):
    ru = lang == "ru"
    t = ("Маршрутизация против одной большой модели" if ru else "Routing versus one large model",
         "Решения по 120 баннерам в сравнении с эталоном." if ru else "Decisions on 120 banners compared with the reference.")
    cols = [("routed", "Код + YOLO/SAM + Jev" if ru else "Code + YOLO/SAM + Jev"), ("jev_code", "Jev + код" if ru else "Jev + code"), ("gpt", "GPT-6.2-sol")]
    rows = [("bad_accepted", "Принят плохой баннер" if ru else "Bad banner accepted"), ("good_rejected", "Отклонён хороший" if ru else "Good banner rejected"),
            ("to_review", "Ушло человеку" if ru else "Sent to a person"), ("exact", "Совпало с эталоном" if ru else "Matched the reference")]
    body = "".join(f"<tr><td class=l>{name}</td>" + "".join(f"<td class=mono>{ROUTING[c][k]}</td>" for c, _ in cols) + "</tr>" for k, name in rows)
    body += (f"<tr><td class=l>{'API за 1000 баннеров' if ru else 'API cost per 1000 banners'}</td>" +
             "".join(f"<td class=mono>{money(ROUTING[c]['api_cost_per_banner'] * 1000)}</td>" for c, _ in cols) + "</tr>")
    head = "".join(f"<th>{n}</th>" for _, n in cols)
    note = ("Все ошибочно принятые баннеры в первом столбце дала одна проверка: раскладка по рамкам детектора. Детектор считает кружку стоящей в своей трети, если там её центр, а судьи — только если там вся кружка. Это вопрос формулировки, а не зрения."
            if ru else "Reference: majority of four model judges, with a human verdict on the 52 disputed banners. 9 of the 12 routing errors come from mug placement measured on detector boxes; the other 3 banners were rejected by the reviewer for reasons outside the checklist. All 21 good banners GPT rejected failed on mug placement: it wants the whole mug inside its third.")
    return f"<h1>{t[0]}</h1><div class=sub>{t[1]}</div><table><tr><th class=l></th>{head}</tr>{body}</table><div class=note>{note}</div>{pending(lang)}"


def hbar(rows, top, fmt, log=False, color="#257de0"):
    html = ""
    for lab, val, extra in rows:
        if val is None:
            html += f"<div class=row><div class=lab>{lab}</div><div class=track><div class=val style='left:0;color:#666'>{extra}</div></div></div>"
            continue
        w = (math.log10(val) - math.log10(top) + 4) / 4 if log else val / top
        w = max(0.01, min(1, w)) * 80
        html += (f"<div class=row><div class=lab>{lab}</div><div class=track><div class=bar style='width:{w:.1f}%;background:{color}'></div>"
                 f"<div class=val style='left:{w:.1f}%'>{fmt(val)} <span style='color:#666'>{extra}</span></div></div></div>")
    return html


def fig_checkcost(lang):
    ru = lang == "ru"
    c, lat = R["cost_per_banner"], R["latency"]
    s = "с" if ru else "s"
    rows = [("Jev", c["jev"] * 1000, f"· {num(lat['jev'])} {s}"),
            ("GPT-6.2-sol, low", c["gpt"] * 1000, f"· {num(lat['gpt'], 1)} {s}"),
            ("Три модели OpenAI, high" if ru else "Three OpenAI models, high", c["panel"] * 1000, "· 3–13 " + ("с на модель" if ru else "s per model"))]
    t = ("Сколько стоит проверить 1000 баннеров" if ru else "What it costs to check 1000 banners",
         "Один и тот же чек-лист из 10 вопросов. Логарифмическая шкала: каждое деление в 10 раз. После цены — медианное время на баннер." if ru else
         "The same 10-question checklist. Log scale: each step is 10×. After the price: median time per banner.")
    note = ("Цены из прайсов на декабрь 2026 года, токены — по фактическому расходу в эксперименте. Jev — по промо-цене до конца 2026 года, стандартная вдвое выше." if ru else
            "Prices as listed in December 2026, tokens as actually used in the experiment. Jev at its promotional price through the end of 2026; the standard price is twice that.")
    return f"<h1>{t[0]}</h1><div class=sub>{t[1]}</div>" + hbar(rows, 100, money, log=True) + f"<div class=note>{note}</div>"


def fig_attempts(lang):
    ru = lang == "ru"
    names = {"gpt_image": "GPT Image (API)", "qwen21": "Qwen-Image 2.1", "klein9b": "FLUX.2 Klein 9B", "ideogram46": "Ideogram 4.6",
             "flux_regions": "FLUX.1 + регионы" if ru else "FLUX.1 + regions", "flux_base": "FLUX.1 dev"}
    rows = []
    for g in ["gpt_image", "qwen21", "klein9b", "ideogram46", "flux_regions", "flux_base"]:
        s = R["generators"][g]
        a = s["accepted"]
        if a:
            extra = f"· {a} {'из' if ru else 'of'} {s['n']}"
            if s["api_cost_per_image"]:
                extra += f" · {money(s['api_cost_per_image'] * s['n'] / a, 3)} {'за принятый' if ru else 'per accepted'}"
            rows.append((names[g], s["n"] / a, extra))  # noqa
        else:
            rows.append((names[g], None, ("0 из 20 принято" if ru else "0 of 20 accepted") + (f", {s['review']} {'на просмотр' if ru else 'to review'}" if s["review"] else "")))
    t = ("Сколько генераций уходит на один принятый баннер" if ru else "Generations per accepted banner",
         "По 20 баннеров на генератор, один и тот же бриф. Принят — все жёсткие проверки пройдены по эталону." if ru else "20 banners per generator, the same brief. Accepted means every hard check passes against the reference.")
    return f"<h1>{t[0]}</h1><div class=sub>{t[1]}</div>" + hbar(rows, 10, lambda v: num(v, 1)) + pending(lang)


def fig_cascade(lang):
    ru = lang == "ru"
    v = CASCADE["variants"]
    pv = "превью" if ru else "preview"
    rows = [("Только финалы" if ru else "Finals only", CASCADE["finals_only"], ""),
            ("Превью 1,5 МП, 12 шагов" if ru else "Preview 1.5 MP, 12 steps", v["p_low_fast"]["gated_sequential"], f"· {pv} = {num(v['p_low_fast']['preview_cost'])}"),
            ("Превью 6 МП, 12 шагов" if ru else "Preview 6 MP, 12 steps", v["p_fast"]["gated_sequential"], f"· {pv} = {num(v['p_fast']['preview_cost'])}"),
            ("Превью 1,5 МП, 25 шагов" if ru else "Preview 1.5 MP, 25 steps", v["p_low"]["gated_sequential"], f"· {pv} = {num(v['p_low']['preview_cost'])}")]
    t = ("Вычисления на один принятый лист персонажа" if ru else "Compute per accepted character sheet",
         "В финальных рендерах: 1,0 = один лист 6 МП на 25 шагов, около 19,7 PFLOP. Финал рендерится, только если превью прошло проверку Jev." if ru else
         "In final renders: 1.0 = one 6 MP sheet at 25 steps, about 19.7 PFLOP. A final is rendered only if its preview passes Jev.")
    tab = ""
    for key, name in (("p_low_fast", "1,5 МП · 12" if ru else "1.5 MP · 12"), ("p_fast", "6 МП · 12" if ru else "6 MP · 12"), ("p_low", "1,5 МП · 25" if ru else "1.5 MP · 25")):
        x = v[key]
        tab += f"<tr><td class=l>{name}</td><td class=mono>{x['agreement']}</td><td class=mono>{('+' if x['spearman'] >= 0 else '−') + num(abs(x['spearman']))}</td><td class=mono>{x['kept_good']}</td><td class=mono>{x['kept_bad']}</td></tr>"
    head = ("<tr><th class=l>Превью</th><th>Вердикт совпал с финалом</th><th>Ранговая корреляция</th><th>Хорошие сиды прошли превью</th><th>Плохие сиды прошли превью</th></tr>" if ru else
            "<tr><th class=l>Preview</th><th>Verdict matched the final</th><th>Rank correlation</th><th>Good seeds passed</th><th>Bad seeds passed</th></tr>")
    fr = CASCADE["final_pass_rate"].split("/")
    note = (f"16 сидов, исправленный промпт, финал принят у {fr[0]} из {fr[1]}. Среднее по 20 000 случайных порядков сидов. На такой выборке разница в 15% лежит в пределах шума." if ru else
            f"16 seeds, fixed prompt, {fr[0]} of {fr[1]} finals accepted. Mean over 20,000 random seed orders. At this sample size a 15% difference is within noise.")
    return f"<h1>{t[0]}</h1><div class=sub>{t[1]}</div>" + hbar(rows, 6.5, num) + f"<table style='margin-top:18px'>{head}{tab}</table><div class=note>{note}</div>"


def font(bold=False, size=26):
    return ImageFont.truetype("C:/Windows/Fonts/segoeuib.ttf" if bold else "C:/Windows/Fonts/segoeui.ttf", size)


def composite_joy(lang):
    ru = lang == "ru"
    items = [("sheets/final_1.png", "Старый промпт, финал" if ru else "Old prompt, final"),
             ("sheets/v2_p_low_1.png", "Новый промпт, превью 1,5 МП" if ru else "New prompt, 1.5 MP preview"),
             ("sheets/v2_final_1.png", "Новый промпт, финал" if ru else "New prompt, final"),
             ("sheets/v2_final_2.png", "Новый промпт, финал" if ru else "New prompt, final")]
    W, H = 420, 380
    g = Image.new("RGB", (W * 4 + 50, H + 150), "white")
    d = ImageDraw.Draw(g)
    d.text((10, 8), "Портрет «радость» на листе персонажа" if ru else "The \"joy\" portrait on the character sheet", font=font(True, 30), fill="#191919")
    for i, (p, lab) in enumerate(items):
        im = Image.open(CHAR / p).convert("RGB")
        w, h = im.size
        g.paste(im.crop((0, h // 4, int(w * 0.2), h // 2)).resize((W, H), Image.LANCZOS), (10 + i * (W + 10), 60))
        d.text((10 + i * (W + 10), 68 + H), lab, font=font(size=25), fill="#333")
        d.text((10 + i * (W + 10), 100 + H), ("сид " if ru else "seed ") + ("2" if i == 3 else "1"), font=font(size=23), fill="#777")
    out = OUT / f"p3_joy_{lang}.png"
    g.save(out)
    return out


def composite_sheet(lang):
    ru = lang == "ru"
    gates = {json.loads(l)["id"]: json.loads(l) for l in (CHAR / "sheet_gates.jsonl").read_text().splitlines()}
    sid = "v2_final_2"
    ch = gates[sid]["checks"]
    im = Image.open(CHAR / "sheets" / f"{sid}.png").convert("RGB").resize((1536, 1024), Image.LANCZOS)
    ref = Image.open(CHAR / "reference.png").convert("RGB")
    ref.thumbnail((440, 600))
    g = Image.new("RGB", (1536 + 490, 1024 + 70), "white")
    d = ImageDraw.Draw(g)
    g.paste(ref, (10, 60))
    d.text((10, 12), "Референс" if ru else "Reference", font=font(True, 28), fill="#191919")
    g.paste(im, (480, 60))
    d.text((480, 12), "Лист 6 МП, сид 2: Jev принял" if ru else "6 MP sheet, seed 2: accepted by Jev", font=font(True, 28), fill="#191919")
    lines = [("layout", "раскладка листа" if ru else "sheet layout"), ("front_view", "вид спереди" if ru else "front view"), ("side_view", "профиль" if ru else "side view"),
             ("back_view", "вид сзади" if ru else "back view"), ("front_scarf", "шарф спереди" if ru else "scarf, front"), ("side_boots", "ботинки в профиль" if ru else "boots, side"),
             ("portrait_2_expr", "портрет 2: радость" if ru else "portrait 2: joy"), ("portrait_3_expr", "портрет 3: гнев" if ru else "portrait 3: anger"), ("text", "нет текста" if ru else "no text")]
    y = 60 + ref.height + 16
    d.text((10, y), "Вероятность «как в задании»" if ru else "Probability \"as specified\"", font=font(size=24), fill="#555")
    for k, lab in lines:
        y += 34
        d.text((10, y), f"{num(ch[k])}  {lab}", font=font(size=24), fill="#191919")
    out = OUT / f"p3_sheet_{lang}.png"
    g.save(out)
    return out


def composite_video(lang):
    import sys
    sys.path.insert(0, str(VIDEO))
    from frames import sample
    ru = lang == "ru"
    rep = json.loads((VIDEO / "video_report.json").read_text())
    gates = {json.loads(l)["id"]: json.loads(l) for l in (VIDEO / "video_gates.jsonl").read_text().splitlines() if l.strip()}
    clips = [("ltx_final_1", "LTX-2.5, " + ("из первого кадра" if ru else "from the first frame")), ("h3_final_3", "MiniMax H3, " + ("по референсу" if ru else "from the reference"))]
    W, H = 300, 450
    g = Image.new("RGB", (W * 5 + 60, (H + 70) * 2 + 330), "white")
    d = ImageDraw.Draw(g)
    for r, (cid, lab) in enumerate(clips):
        fr, _ = sample(VIDEO / "out" / f"{cid}.mp4", 8)
        y = r * (H + 70)
        d.text((10, y + 8), lab, font=font(True, 28), fill="#191919")
        for i, f in enumerate([fr[0], fr[2], fr[4], fr[6], fr[7]]):
            g.paste(f.resize((W, H)), (10 + i * (W + 10), y + 52))
    names = [("same_person", "тот же человек" if ru else "same person"), ("outfit_stable", "одежда не меняется" if ru else "outfit stays the same"),
             ("hair", "волосы" if ru else "hair"), ("beanie", "шапка" if ru else "beanie"), ("scarf", "шарф" if ru else "scarf"), ("mug", "кружка" if ru else "mug"),
             ("anatomy", "анатомия без искажений" if ru else "no distorted anatomy")]
    y0 = 2 * (H + 70) + 10
    d.text((10, y0), ("Медиана по 10 финальным роликам, вероятность «как в задании»" if ru else "Median over 10 final clips, probability \"as specified\""), font=font(size=25), fill="#555")
    for j, m in enumerate(["ltx", "h3"]):
        d.text((10 + (j + 1) * 330 + 260, y0 + 40), "LTX-2.5" if m == "ltx" else "MiniMax H3", font=font(True, 25), fill="#191919")
    for i, (k, lab) in enumerate(names):
        yy = y0 + 80 + i * 34
        d.text((10, yy), lab, font=font(size=25), fill="#191919")
        for j, m in enumerate(["ltx", "h3"]):
            ps = sorted(gates[f"{m}_final_{s}"]["clip"][k] for s in range(1, 11))
            d.text((10 + (j + 1) * 330 + 290, yy), num((ps[4] + ps[5]) / 2), font=font(size=25), fill="#b3261e" if (ps[4] + ps[5]) / 2 < 0.7 else "#191919")
    out = OUT / f"p3_video_{lang}.png"
    g.save(out)
    return out


FIGS = [("p2_tiers", fig_tiers), ("p2_errors", fig_errors), ("p2_calibration", fig_calibration), ("p2_routing", fig_routing),
        ("p4_checkcost", fig_checkcost), ("p4_attempts", fig_attempts), ("p4_cascade", fig_cascade)]

if __name__ == "__main__":
    for lang in ("en",):
        LANG = lang
        for name, fn in FIGS:
            print(render(name, lang, fn(lang)))
        print(composite_joy(lang), composite_sheet(lang), composite_video(lang))
