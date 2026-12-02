#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/../.."
python_bin="$(command -v python3)"
cpu_pair="$("$python_bin" -c 'import os; print(",".join(map(str, sorted(os.sched_getaffinity(0))[:2])))')"
for model in baseline waste bower rf owl world adapted; do
    for cohort in scenes receipts; do
        args=()
        if [[ "$cohort" == receipts ]]; then args=(--cord); fi
        systemd-run --user --pipe --wait --collect --working-directory="$PWD" \
            -p MemoryMax=3G -p MemorySwapMax=0 -p PrivateNetwork=yes \
            --setenv=PYTHONPATH="${PYTHONPATH:-}" --setenv=OPENBLAS_NUM_THREADS=1 \
            --setenv=OMP_NUM_THREADS=2 --setenv=TOKENIZERS_PARALLELISM=false \
            taskset -c "$cpu_pair" "$python_bin" training/edge_benchmark/run.py "$model" "${args[@]}"
    done
done
"$python_bin" training/edge_benchmark/score.py
