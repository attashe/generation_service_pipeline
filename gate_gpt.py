"""Baseline: the same checklist answered by a general VLM with structured output."""
import base64, json, os, time
import requests
from gate_jev import jpeg
from spec import passed

URL = "https://api.openai.com/v1/responses"
MODEL = "gpt-6.2-sol"


def schema(checks):
    props = {}
    for c in checks:
        if c["kind"] == "noul":
            ans = {"type": "boolean"}
        elif c["kind"] == "choice":
            ans = {"type": "string", "enum": c["options"]}
        else:
            ans = {"type": "integer", "enum": list(range(len(c["options"])))}
        props[c["id"]] = {"type": "object", "additionalProperties": False, "required": ["answer", "confidence"],
                          "properties": {"answer": ans, "confidence": {"type": "number"}}}
    return {"type": "object", "additionalProperties": False, "required": list(props), "properties": props}


def prompt(checks):
    lines = ["You are checking a generated marketing banner against the product reference photo.",
             "Answer every check. confidence is your probability (0-1) that the answer is correct.", ""]
    for c in checks:
        if c["kind"] == "noul":
            lines.append(f"- {c['id']}: true or false? {c['text']}")
        elif c["kind"] == "choice":
            lines.append(f"- {c['id']}: {c['text']}")
        else:
            levels = "; ".join(f"{i} = {o}" for i, o in enumerate(c["options"]))
            lines.append(f"- {c['id']}: {c['text']} Levels: {levels}")
    return "\n".join(lines)


def image(path, side):
    return {"type": "input_image", "image_url": "data:image/jpeg;base64," + base64.b64encode(jpeg(path, side)).decode()}


def gate(banner, ref, checks, effort="low", model=MODEL):
    body = {"model": model, "reasoning": {"effort": effort},
            "input": [{"role": "user", "content": [
                {"type": "input_text", "text": prompt(checks)},
                {"type": "input_text", "text": "Generated banner:"}, image(banner, 1536),
                {"type": "input_text", "text": "Product reference photo:"}, image(ref, 768)]}],
            "text": {"format": {"type": "json_schema", "name": "banner_checks", "strict": True, "schema": schema(checks)}}}
    t = time.time()
    r = requests.post(URL, json=body, timeout=300, headers={"Authorization": "Bearer " + os.environ["OPENAI_API_KEY"]})
    r.raise_for_status()
    dt = time.time() - t
    resp = r.json()
    text = next(c["text"] for o in resp["output"] if o["type"] == "message" for c in o["content"] if c["type"] == "output_text")
    answers = json.loads(text)
    out = {}
    for c in checks:
        a, conf = answers[c["id"]]["answer"], answers[c["id"]]["confidence"]
        out[c["id"]] = {"answer": a, "p": conf, "pass": passed(c, a), "unsure": conf < 0.67}
    return {"checks": out, "latency": dt, "usage": resp["usage"], "model": resp["model"]}
