#!/bin/bash
# wait for the LTX probe and the sheet refine, then render the rest of the mini-clip shots
cd "$(dirname "$0")"
PY=python
until grep -q '"ltx_toast_final_1"' shots.jsonl 2>/dev/null; do sleep 20; done
$PY -u shots.py ltx 1,2 final,preview 1.4 > ltx_chain.log 2>&1 &
until grep -q '"v2_refine50_16"' ../character/sheets.jsonl 2>/dev/null; do sleep 20; done
$PY -u shots.py h3 1,2 final,preview 1.0 > h3_chain.log 2>&1 &
wait
echo chain done
