"""Convert a ComfyUI UI-format workflow (with one level of subgraphs) to API format, using the server's /object_info."""
import json, sys
import requests

FRONTEND_ONLY = {"MarkdownNote", "Note", "Reroute"}
CONTROL = {"fixed", "randomize", "increment", "decrement"}
WIDGET_TYPES = {"INT", "FLOAT", "STRING", "BOOLEAN", "COMBO"}


def is_widget(spec):
    t = spec[0]
    return isinstance(t, list) or t in WIDGET_TYPES or (isinstance(t, str) and t.startswith("COMFY_"))


def flatten(wf):
    """-> nodes {id: node}, links {link_id: (origin_id, origin_slot)}; subgraph inner nodes get ids 'outer:inner'."""
    subs = {s["id"]: s for s in wf.get("definitions", {}).get("subgraphs", [])}
    nodes, links = {}, {}
    for l in wf["links"]:
        links[l[0]] = (str(l[1]), l[2])
    redirect = {}  # (subgraph node id, output slot) -> (inner origin)
    for n in wf["nodes"]:
        if n["type"] not in subs:
            nodes[str(n["id"])] = n
            continue
        sg, sid = subs[n["type"]], str(n["id"])
        inst_links = {i["name"]: i.get("link") for i in n.get("inputs", [])}
        vals = list(n.get("widgets_values") or [])
        in_source = {}
        for i, s in enumerate(sg["inputs"]):
            v = None
            if s["type"] in WIDGET_TYPES:
                v = vals.pop(0) if vals else None
                if vals and s["type"] == "INT" and isinstance(vals[0], str) and vals[0] in CONTROL:
                    vals.pop(0)
            link = inst_links.get(s["name"])
            in_source[i] = ("link", links[link]) if link is not None else ("value", v)
        inner_links = {}
        for l in sg["links"]:
            lid, o, os_, t, ts = l["id"], l["origin_id"], l["origin_slot"], l["target_id"], l["target_slot"]
            if o == -10:
                inner_links[lid] = in_source[os_]
            else:
                inner_links[lid] = ("link", (f"{sid}:{o}", os_))
        for inner in sg["nodes"]:
            m = dict(inner)
            m["_links"] = inner_links
            nodes[f"{sid}:{inner['id']}"] = m
        for l in sg["links"]:
            if l["target_id"] == -20:
                redirect[(sid, l["target_slot"])] = (f"{sid}:{l['origin_id']}", l["origin_slot"])
        links.update({k: v for k, v in []})
    # outer links whose origin is a subgraph node point at its inner producer
    for k, (o, s) in list(links.items()):
        if (o, s) in redirect:
            links[k] = redirect[(o, s)]
    return nodes, links, redirect


def convert(wf, object_info):
    nodes, links, redirect = flatten(wf)
    api = {}
    for nid, n in nodes.items():
        t = n["type"]
        if t in FRONTEND_ONLY or n.get("mode") in (2, 4):
            continue
        info = object_info[t]
        order = info.get("input_order", {})
        names = order.get("required", []) + order.get("optional", [])
        specs = {**info["input"].get("required", {}), **info["input"].get("optional", {})}
        ui_inputs = {i["name"]: i for i in n.get("inputs", [])}
        vals = list(n.get("widgets_values") or []) if isinstance(n.get("widgets_values"), list) else []
        local = n.get("_links")
        inputs = {}
        for name in names:
            spec = specs[name]
            src = None
            ui = ui_inputs.get(name)
            if ui and ui.get("link") is not None:
                src = local[ui["link"]] if local is not None else ("link", links[ui["link"]])
            if is_widget(spec):
                v = vals.pop(0) if vals else None
                if vals and spec[0] == "INT" and isinstance(vals[0], str) and vals[0] in CONTROL:
                    vals.pop(0)
                if src is None and v is not None:
                    inputs[name] = v
            if src is not None:
                kind, x = src
                if kind == "value":
                    if x is not None:
                        inputs[name] = x
                else:
                    o, s = x
                    o, s = redirect.get((o, s), (o, s))
                    inputs[name] = [o, s]
        for name, ui in ui_inputs.items():  # autogrow inputs (e.g. ref_images.ref_image_0) are not in input_order
            if name not in names and ui.get("link") is not None:
                kind, x = local[ui["link"]] if local is not None else ("link", links[ui["link"]])
                inputs[name] = [*redirect.get(tuple(x), tuple(x))] if kind == "link" else x
        api[nid] = {"class_type": t, "inputs": inputs}
    # drop links to nodes that were skipped (bypassed/muted) — leave it to the server to complain
    return api


if __name__ == "__main__":
    wf = json.load(open(sys.argv[1], encoding="utf-8"))
    oi = requests.get(f"http://127.0.0.1:{sys.argv[2]}/object_info").json()
    json.dump(convert(wf, oi), open(sys.argv[3], "w", encoding="utf-8"), indent=1)
