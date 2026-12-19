#!/bin/bash
# after the first 30-image run, spend the extra $6 on the series
cd "$(dirname "$0")/.."
until [ "$(wc -l < series/series.jsonl)" -ge 30 ]; do sleep 15; done
sleep 30
python -u series/gen_series.py 1000 6.0 > series/gen6.log 2>&1
echo done
