"""Human labels: python label.py, then http://127.0.0.1:8765 (blind, every banner)
or http://127.0.0.1:8765/?review=1 (only banners the judge panel disagreed on, majority pre-filled)."""
import json, sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from spec import checklist, load_brief
import panel

ROOT = Path(__file__).parent
DATA = ROOT / "data"
LABELS = DATA / "labels.jsonl"
FAIL_TEXT = {
    "products_present": "A mug is missing",
    "layout": "Wrong placement",
    "red_stripes": "Red mug: not exactly two stripes",
    "blue_star": "Blue mug: not exactly one star",
    "blue_handle": "Blue mug: handle not angular",
    "has_people": "People or figures",
    "has_text": "Text, signature or watermark",
    "has_extra_products": "Extra mugs or products",
    "malformed": "Malformed mug",
    "headline_zone": "Headline zone not usable",
}


def items():
    rows = [json.loads(l) for l in (DATA / "gen.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    rows.sort(key=lambda r: r.get("shuffle", 0))
    return rows


def labels():
    out = {}
    if LABELS.exists():
        for l in LABELS.read_text(encoding="utf-8").splitlines():
            if l.strip():
                r = json.loads(l)
                out[(r["id"], r["rater"])] = r
    return out


class H(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def send(self, body, ctype="application/json"):
        data = body if isinstance(body, bytes) else body.encode()
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if self.path.split("?")[0] == "/":
            return self.send(PAGE, "text/html; charset=utf-8")
        if self.path.startswith("/api/items"):
            rater = "me"
            done = labels()
            brief = load_brief()
            checks = checklist(brief)
            review = "review=1" in self.path
            agg = panel.aggregate(checks) if review else {}
            out = []
            for r in items():
                a = agg.get(r["id"])
                if review and not (a and any(v["disputed"] for v in a.values())):
                    continue
                item = {"id": r["id"], "image": r["path"], "ref": r["ref"], "label": done.get((r["id"], rater))}
                if a:
                    item["majority"] = [k for k, v in a.items() if not v["pass"]]
                    item["disputed"] = {k: v["votes"] for k, v in a.items() if v["disputed"]}
                out.append(item)
            return self.send(json.dumps({"checks": [{"id": c["id"], "text": FAIL_TEXT[c["id"]]} for c in checks],
                                         "zone": brief["headline_zone"], "items": out}))
        f = (ROOT / self.path.lstrip("/")).resolve()
        if ROOT in f.parents and f.is_file():
            return self.send(f.read_bytes(), "image/png" if f.suffix == ".png" else "image/jpeg")
        self.send_error(404)

    def do_POST(self):
        r = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        with LABELS.open("a", encoding="utf-8") as f:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
        self.send("{}")


PAGE = r"""<!doctype html><meta charset=utf-8><title>Banner labeling</title>
<style>
body{font:15px Inter,system-ui,sans-serif;margin:0;background:#f6f5f0;color:#1d2228;display:flex;height:100vh}
main{flex:1;display:flex;flex-direction:column;align-items:center;justify-content:center;padding:16px;gap:10px}
#wrap{position:relative;max-width:100%}#img{max-height:72vh;max-width:100%;display:block;border-radius:8px}
#zone{position:absolute;border:2px dashed #fff;box-shadow:0 0 0 1px #0006;display:none;pointer-events:none}
aside{width:360px;background:#fff;padding:18px;display:flex;flex-direction:column;gap:8px;border-left:1px solid #ddd}
#ref{width:100%;border-radius:6px}.chip{display:flex;gap:8px;align-items:center;padding:7px 10px;border:1px solid #ccc;border-radius:6px;cursor:pointer;user-select:none}
.chip.on{background:#fde8e6;border-color:#c8432b;color:#8f2412}.chip.disp{outline:2px solid #e0a419;outline-offset:1px}
.votes{font-size:11px;color:#8a6a10;margin-left:auto}.k{font:12px monospace;color:#888;width:14px}
.btns{display:flex;gap:8px;margin-top:6px}button{flex:1;padding:10px;font-size:15px;border-radius:6px;border:0;cursor:pointer}
#acc{background:#2e7d5b;color:#fff}#rej{background:#c8432b;color:#fff}#prog{color:#666}small{color:#777}
</style>
<main><div id=wrap><img id=img><div id=zone></div></div><div id=prog></div></main>
<aside><b>Product reference</b><img id=ref><b>Defects</b><div id=chips></div>
<div class=btns><button id=acc>Accept (A)</button><button id=rej>Reject (R)</button></div>
<small>1-9, 0: toggle defects · H: headline zone · ←/→: navigate · Enter: same as Accept/Reject by defects</small></aside>
<script>
const review = new URLSearchParams(location.search).get('review') ? '?review=1' : '';
let S, i = 0, on = new Set();
const $ = s => document.querySelector(s);
async function load(){ S = await (await fetch('/api/items' + review)).json();
  i = S.items.findIndex(x => !x.label); if (i < 0) i = 0;
  $('#chips').innerHTML = S.checks.map((c, k) => '<div class=chip data-id=' + c.id + '><span class=k>' + ((k + 1) % 10) + '</span>' + c.text + '</div>').join('');
  document.querySelectorAll('.chip').forEach(el => el.onclick = () => toggle(el.dataset.id)); show(); }
function toggle(id){ on.has(id) ? on.delete(id) : on.add(id); paint(); }
function paint(){ document.querySelectorAll('.chip').forEach(el => el.classList.toggle('on', on.has(el.dataset.id))); }
function show(){ const it = S.items[i]; $('#img').src = '/' + it.image; $('#ref').src = '/' + it.ref;
  on = new Set(it.label ? it.label.defects : (it.majority || [])); paint();
  document.querySelectorAll('.chip').forEach(el => { const d = (it.disputed || {})[el.dataset.id]; el.classList.toggle('disp', !!d);
    const v = el.querySelector('.votes'); if (v) v.remove(); if (d) el.insertAdjacentHTML('beforeend', '<span class=votes>' + d.map(String).join(' / ') + '</span>'); });
  const done = S.items.filter(x => x.label).length;
  $('#prog').textContent = (i + 1) + ' / ' + S.items.length + ' · labeled ' + done + (it.label ? ' · ' + (it.label.accept ? 'accepted' : 'rejected') : ''); placeZone(); }
function placeZone(){ const [x1,y1,x2,y2] = S.zone, im = $('#img'), z = $('#zone');
  Object.assign(z.style, {left: x1*im.clientWidth+'px', top: y1*im.clientHeight+'px', width: (x2-x1)*im.clientWidth+'px', height: (y2-y1)*im.clientHeight+'px'}); }
async function save(accept){ const it = S.items[i]; const label = {id: it.id, rater: 'me', accept, defects: accept ? [...on].filter(k => k === 'headline_zone') : [...on], t: Date.now()};
  await fetch('/api/label', {method: 'POST', body: JSON.stringify(label)}); it.label = label; if (i < S.items.length - 1) i++; show(); }
$('#acc').onclick = () => save(true); $('#rej').onclick = () => save(false); $('#img').onload = placeZone;
onkeydown = e => { const k = e.key;
  if (k >= '0' && k <= '9') { const c = S.checks[(+k + 9) % 10]; if (c) toggle(c.id); }
  else if (k === 'a' || k === 'A') save(true); else if (k === 'r' || k === 'R') save(false);
  else if (k === 'Enter') save(on.size === 0);
  else if (k === 'h' || k === 'H') { const z = $('#zone'); z.style.display = z.style.display === 'block' ? 'none' : 'block'; }
  else if (k === 'ArrowRight' && i < S.items.length - 1) { i++; show(); } else if (k === 'ArrowLeft' && i > 0) { i--; show(); } };
load();
</script>"""

if __name__ == "__main__":
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8765
    print(f"http://127.0.0.1:{port}")
    ThreadingHTTPServer(("127.0.0.1", port), H).serve_forever()
