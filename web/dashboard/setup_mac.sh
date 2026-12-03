#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
if [ ! -f config.json ]; then cp config.example.json config.json; fi
# If the key needs a passphrase, load it locally with ssh-add before this script.
python3 ssh_access.py --config config.json --trust
