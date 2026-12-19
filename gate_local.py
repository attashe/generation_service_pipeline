"""Local judge: llama.cpp OpenAI-compatible server with a multimodal Qwen model, same checklist and schema."""
import base64, json, time
import requests
from gate_jev import jpeg
from gate_gpt import prompt, schema
from spec import passed

URL = "http://127.0.0.1:5000/v1/chat/completions"


def image(path, side):
    return {"type": "image_url", "image_url": {"url": "data:image/jpeg;base64," + base64.b64encode(jpeg(path, side)).decode()}}


def gate(banner, ref, checks, thinking=False):
    body = {"model": "qwen4", "temperature": 0,
            "chat_template_kwargs": {"enable_thinking": thinking},
            "messages": [{"role": "user", "content": [
                {"type": "text", "text": prompt(checks)},
                {"type": "text", "text": "Generated banner:"}, image(banner, 1344),
                {"type": "text", "text": "Product reference photo:"}, image(ref, 768)]}],
            "response_format": {"type": "json_schema", "json_schema": {"name": "banner_checks", "strict": True, "schema": schema(checks)}}}
    t = time.time()
    r = requests.post(URL, json=body, timeout=600)
    r.raise_for_status()
    dt = time.time() - t
    resp = r.json()
    answers = json.loads(resp["choices"][0]["message"]["content"])
    out = {}
    for c in checks:
        a, conf = answers[c["id"]]["answer"], answers[c["id"]]["confidence"]
        out[c["id"]] = {"answer": a, "p": conf, "pass": passed(c, a), "unsure": conf < 0.67}
    return {"checks": out, "latency": dt, "usage": resp.get("usage", {}), "model": "qwen4-local"}
