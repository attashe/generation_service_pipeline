"""Gate every mini-clip shot: Jev on 8 sampled frames plus AuraFace similarity of each frame's face to the reference.
python video/analyze_shots.py  -> video/shots_gates.jsonl, video/shots_report.json"""
import json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
sys.path.insert(0, str(Path(__file__).parents[1]))
from gate_video import gate
from frames import sample
import face

HERE = Path(__file__).parent
REF = HERE.parent / "character" / "reference.png"
GATES = HERE / "shots_gates.jsonl"

if __name__ == "__main__":
    runs = [json.loads(l) for l in (HERE / "shots.jsonl").read_text().splitlines() if l.strip()]
    have = {json.loads(l)["id"]: json.loads(l) for l in GATES.read_text().splitlines()} if GATES.exists() else {}
    ref_e, _ = face.embed(REF)
    for r in runs:
        if r["id"] in have:
            continue
        path = HERE / "shots" / f"{r['id']}.mp4"
        g = gate(path, REF)
        frames, _ = sample(path, 8)
        sims = []
        for f in frames:
            e, box = face.embed(f)
            sims.append(None if e is None else round(float(e @ ref_e), 4))
        have[r["id"]] = {"id": r["id"], **r, **g, "aura": sims}
        with GATES.open("a") as fh:
            fh.write(json.dumps(have[r["id"]]) + "\n")
        print(r["id"], g["score"], g["fails"], g["unsure"], sims, flush=True)
    rep = {}
    for gid, g in have.items():
        s = [x for x in g["aura"] if x is not None]
        rep[gid] = {"model": g["model"], "shot": g["shot"], "variant": g["variant"], "seed": g["seed"], "seconds": g["seconds"],
                    "jev_same_person": g["clip"]["same_person"], "jev_anatomy": g["clip"]["anatomy"], "jev_score": g["score"],
                    "fails": g["fails"], "unsure": g["unsure"], "aura_median": sorted(s)[len(s) // 2] if s else None,
                    "aura_min": min(s) if s else None, "faces_found": len(s)}
    (HERE / "shots_report.json").write_text(json.dumps(rep, indent=1))
