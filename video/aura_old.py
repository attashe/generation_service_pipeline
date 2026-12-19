"""AuraFace similarity per sampled frame for the first video batch (full-body framing, lower resolution). -> video/aura_old.json"""
import json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
sys.path.insert(0, str(Path(__file__).parents[1]))
from frames import sample
import face

HERE = Path(__file__).parent
ref_e, _ = face.embed(HERE.parent / "character" / "reference.png")
out = {}
for p in sorted((HERE / "out").glob("*_final_*.mp4")):
    frames, info = sample(p, 8)
    sims, sizes = [], []
    for f in frames:
        e, box = face.embed(f)
        sims.append(None if e is None else round(float(e @ ref_e), 4))
        sizes.append(None if box is None else int(box[2] - box[0]))
    out[p.stem] = {"aura": sims, "face_px": sizes, "size": info["size"]}
    print(p.stem, sims, sizes, flush=True)
(HERE / "aura_old.json").write_text(json.dumps(out, indent=1))
