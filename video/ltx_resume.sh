#!/bin/bash
cd "$(dirname "$0")"
until curl -s -m 5 http://127.0.0.1:8188/system_stats > /dev/null; do sleep 15; done
python -u shots.py ltx 1,2 preview 1.4 >> ltx_chain.log 2>&1
echo exit $?
