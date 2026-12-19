# Generation service pipeline: checks between generation steps

Test bench for a LinkedIn article series on controllable image generation, quality checks, pipeline gates and the cost of an accepted result. Everything here is experiment code: small scripts, resumable runs, results as JSON/JSONL.

## What is inside

**Banners (Part 2).** One brief (`brief.json`) drives both the prompt and a typed checklist (`spec.py`). 120 banners from six generators (`generate.py`, `workflows.py`) are checked by four gates:

- `gate_code.py`: format, headline-zone contrast, mug placement measured from boxes;
- `gate_detect.py`: YOLO + SAM + pixel rules;
- `gate_jev.py`: the TypeSafe Jev model, one request per banner, every check is a typed question;
- `gate_gpt.py`: a general VLM with structured output as a baseline.

Reference labels come from a panel of model judges with majority vote (`panel.py`, `gate_local.py` for a local llama.cpp model) plus a human review of the disputed banners (`label.py`). `report.py` scores every gate, `routing.py` compares the routed gate with a single VLM, and `live.py` is the side-by-side demo.

**Character sheet (Parts 3–4).** `character/`: Qwen-Image 2.1 character sheets in ComfyUI, a Jev gate per panel (`gate_sheet.py`), preview-vs-final cascades, a preview → 6 MP refine (`refine_run.py`), and compute per accepted sheet from analytic FLOPs (`flops.py`, `cascade_cost.py`).

**Video (Parts 3–4).** `video/`: LTX-2.5 and MiniMax H3 clips in ComfyUI, a Jev gate on sampled frames (`gate_video.py`), and AuraFace face similarity per frame (`face.py`). `series/` holds the GPT Image photo series used as keyframes and hard negatives for face similarity.

**Figures.** `figures.py`, `fig_*.py` and `anim/` rebuild the article figures and animations into `figures/`.

## Data

Included: the brief, every gate output and human label (`data/*.jsonl`), the reports (`data/report.json`, `data/routing.json`, `character/*.json`, `video/*.json`), and the Jev/GPT answers for sheets and clips.

Not included: images, videos, ComfyUI workflows and model weights. The scripts expect the mug references in `refs/`, the generated banners in `data/images/`, and the ComfyUI workflows in `comfy_workflows/` (a character-sheet workflow and a `Clear_All.json` that frees VRAM) and `video/tpl_*.json` (LTX-2.5 and MiniMax H3 templates, converted with `video/ui2api.py`). Bring your own. The gate outputs and reports are kept, so the numbers can be read without rerunning anything; `report.py` and `routing.py` reopen the banners to recompute the code checks.

## Running

```
pip install -r requirements.txt
export TYPESAFE_API_KEY=...   # Jev
export OPENAI_API_KEY=...     # GPT gate, GPT Image, judge panel

python run_gates.py jev gpt detect code    # run the gates over data/images (resumable)
python report.py                           # metrics against the reference labels
python routing.py                          # routed gate vs a single VLM, also times the detectors
python label.py                            # human review UI
python live.py                             # side-by-side demo
```

Generation needs a ComfyUI server (default ports 8188 and 8189) with the models named in `workflows.py` and in your own workflows (see Data).

Weights go to `weights/`: `yolo11x.pt` (downloaded by ultralytics), `sam_vit_b_01ec64.pth` (Segment Anything), and `auraface/` with `scrfd_10g_bnkps.onnx` and `glintr100.onnx` from [fal/AuraFace-v1](https://huggingface.co/fal/AuraFace-v1) (Apache-2.0).

Prices in `prices.json` are as of December 2026; Jev is at its promotional rate.
