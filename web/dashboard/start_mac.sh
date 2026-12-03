#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
if [ ! -f config.json ]; then cp config.example.json config.json; fi
python3 ssh_access.py --config config.json
exec python3 app.py --config config.json
