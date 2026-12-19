#!/bin/bash
# cheap refine (12 steps) on 8189 once the H3 shots are done, so the GPU runs one job at a time
cd "$(dirname "$0")"
until grep -q '"h3_toast_preview_2"' ../video/shots.jsonl 2>/dev/null; do sleep 30; done
python -u refine_run.py 8189 0.5 12 > refine_s12.log 2>&1
echo done
