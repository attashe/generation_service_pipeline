"""Minimal ComfyUI API client: upload, queue, wait, download."""
import json, time, uuid
from pathlib import Path
import requests
from PIL import Image


class Comfy:
    def __init__(self, port):
        self.url = f"http://127.0.0.1:{port}"
        self.client_id = str(uuid.uuid4())

    def upload(self, path):
        with open(path, "rb") as f:
            r = requests.post(self.url + "/upload/image", files={"image": (Path(path).name, f)}, data={"overwrite": "true"})
        r.raise_for_status()
        return r.json()["name"]

    def submit(self, prompt):
        r = requests.post(self.url + "/prompt", json={"prompt": prompt, "client_id": self.client_id})
        if r.status_code != 200:
            raise RuntimeError(r.text[:2000])
        return r.json()["prompt_id"]

    def wait(self, pid, timeout=1800):
        t = time.time()
        while time.time() - t < timeout:
            h = requests.get(f"{self.url}/history/{pid}").json().get(pid)
            if h and h.get("status", {}).get("completed"):
                break
            if h and h.get("status", {}).get("status_str") == "error":
                raise RuntimeError(json.dumps(h["status"])[:2000])
            time.sleep(0.5)
        else:
            raise TimeoutError(pid)
        return h

    def run(self, prompt, out_path, timeout=1800):
        t = time.time()
        h = self.wait(self.submit(prompt), timeout)
        img = next(i for o in h["outputs"].values() for v in o.values() if isinstance(v, list) for i in v if isinstance(i, dict) and i.get("type") == "output" and "filename" in i)
        data = requests.get(self.url + "/view", params=img).content
        Path(out_path).write_bytes(data)
        return time.time() - t

    def clear(self, image):
        """The author's Clear_All graph (clear caches, free VRAM) between workflow/model switches; any uploaded image feeds it."""
        p = json.loads((Path(__file__).parent / "comfy_workflows" / "Clear_All.json").read_text(encoding="utf-8"))
        p["4"] = {"class_type": "LoadImage", "inputs": {"image": image}}
        p["5"]["inputs"]["seed"] = uuid.uuid4().int % 2**50
        self.wait(self.submit(p), 300)


def workflow_from_png(path):
    """ComfyUI stores the API prompt in the PNG text chunk 'prompt'."""
    return json.loads(Image.open(path).info["prompt"])
