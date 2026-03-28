#!/usr/bin/env bash
# Palia-Link AI — One-click launcher
cd "$(dirname "$0")"
source .venv/bin/activate
python main.py "$@"
