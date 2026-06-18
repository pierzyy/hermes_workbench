#!/bin/bash
# Workbench 保活脚本，每5分钟检查一次
PORT=25610
WORKDIR="/opt/data/workbench-streamlit"
VENV="$WORKDIR/.venv"

if ! ss -tlnp | grep -q ":$PORT "; then
    cd "$WORKDIR" && nohup "$VENV/bin/streamlit" run app.py \
        --server.port "$PORT" \
        --server.address 0.0.0.0 \
        --server.headless true \
        > /dev/null 2>&1 &
fi
