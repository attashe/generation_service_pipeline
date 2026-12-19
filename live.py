"""Screencast view: banners stream in, Jev and the VLM baseline race over the same checklist.
python live.py  ->  http://127.0.0.1:8770   (?source=klein generates new banners on the 8189 server)"""
import json, queue, random, sys, threading, time
from concurrent.futures import ThreadPoolExecutor
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from spec import ROOT, checklist, decide, load_brief
import gate_code, gate_gpt, gate_jev, workflows as wf
from comfy import Comfy

DATA = ROOT / "data"
LIVE = DATA / "live"
GPT_PRICE = json.loads((ROOT / "prices.json").read_text())["gpt-6.2-sol"]
subscribers = []
history = []


def emit(kind, **data):
    msg = json.dumps({"kind": kind, **data})
    if kind == "start":
        history.clear()
    history.append(msg)
    for q in list(subscribers):
        q.put(msg)


def dataset(n):
    items = [json.loads(l) for l in (DATA / "gen.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    items = [i for i in items if not i["generator"].startswith("article1")]
    random.shuffle(items)
    yield from items[:n]


def klein(n, brief):
    c = Comfy(8189)
    refs = [c.upload(ROOT / brief["products"][0]["ref"]), c.upload(ROOT / brief["style"]["ref"])]
    LIVE.mkdir(parents=True, exist_ok=True)
    for _ in range(n):
        seed = random.randrange(10**9)
        out = LIVE / f"klein_{seed}.png"
        c.run(wf.klein_refs(wf.brief_prompt(brief), refs, seed, 1344, 768), out)
        yield {"id": f"live_{seed}", "generator": "klein9b", "path": out.relative_to(ROOT).as_posix(), "ref": brief["products"][0]["ref"]}


def session(source, n, gpt_workers):
    brief = load_brief()
    checks = checklist(brief)
    emit("start", checks=[{"id": c["id"], "text": c["text"], "kind": c["kind"]} for c in checks], brief=brief, n=n)
    jev_pool, gpt_pool = ThreadPoolExecutor(1), ThreadPoolExecutor(gpt_workers)

    def run_jev(item):
        r = gate_jev.gate(ROOT / item["path"], ROOT / item["ref"], checks)
        code = gate_code.gate(ROOT / item["path"], brief, r["boxes"])
        v = {**r["checks"], **{f"code_{k}": {"pass": x["pass"], "answer": x["value"]} for k, x in code.items()}}
        emit("jev", id=item["id"], verdict=decide(v), checks=v, boxes=r["boxes"], latency=round(r["latency"], 2), cost=r["cost"])

    def run_gpt(item):
        r = gate_gpt.gate(ROOT / item["path"], ROOT / item["ref"], checks)
        u = r["usage"]
        cost = (u["input_tokens"] * GPT_PRICE["input"] + u["output_tokens"] * GPT_PRICE["output"]) / 1e6
        emit("gpt", id=item["id"], verdict=decide(r["checks"]), checks=r["checks"], latency=round(r["latency"], 2), cost=cost)

    items = dataset(n) if source == "dataset" else klein(n, brief)
    futures = []
    for item in items:
        emit("banner", id=item["id"], src="/" + item["path"], generator=item["generator"])
        futures += [jev_pool.submit(run_jev, item), gpt_pool.submit(run_gpt, item)]
    for f in futures:
        try:
            f.result()
        except Exception as e:
            emit("error", message=str(e)[:300])
    emit("done")


class H(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_GET(self):
        if self.path == "/" or self.path.startswith("/?"):
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            return self.wfile.write((ROOT / "live.html").read_bytes())
        if self.path.startswith("/events"):
            q = queue.Queue()
            subscribers.append(q)
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.send_header("Cache-Control", "no-cache")
            self.end_headers()
            try:
                while True:
                    self.wfile.write(f"data: {q.get()}\n\n".encode())
                    self.wfile.flush()
            except OSError:
                subscribers.remove(q)
            return
        if self.path.startswith("/history"):
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            return self.wfile.write(("[" + ",".join(history) + "]").encode())
        if self.path.startswith("/start"):
            args = dict(p.split("=") for p in self.path.split("?")[1].split("&")) if "?" in self.path else {}
            threading.Thread(target=session, args=(args.get("source", "dataset"), int(args.get("n", 24)), int(args.get("gpt", 1))), daemon=True).start()
            self.send_response(204)
            return self.end_headers()
        f = (ROOT / self.path.lstrip("/")).resolve()
        if ROOT in f.parents and f.is_file():
            self.send_response(200)
            self.send_header("Content-Type", "image/png")
            self.end_headers()
            return self.wfile.write(f.read_bytes())
        self.send_error(404)


if __name__ == "__main__":
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8770
    print(f"http://127.0.0.1:{port}")
    ThreadingHTTPServer(("127.0.0.1", port), H).serve_forever()
