#!/bin/bash
set -e

echo "=== Job Tracker Peru - Entrypoint ==="
echo "Mode: ${RUN_MODE:-run}"

case "${RUN_MODE}" in
    run)
        echo "Running pipeline once..."
        python main.py
        ;;
    schedule)
        echo "Starting scheduler..."
        python scripts/scheduler.py
        ;;
    *)
        echo "Unknown mode: ${RUN_MODE}"
        echo "Use 'run' or 'schedule'"
        exit 1
        ;;
esac
