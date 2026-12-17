#!/bin/bash
# OS Starter Kit (Mac): opens the setup page in your browser. Mac support is untested.
cd "$(dirname "$0")" || exit 1
if [ ! -f wizard/server.py ]; then
  echo "The kit has to be unzipped first: double-click the zip file, open the new folder,"
  echo "and double-click Start Here.command there."
  exit 1
fi
if command -v python3 >/dev/null 2>&1; then
  nohup python3 wizard/server.py --open >/dev/null 2>&1 &
  echo "Setup is opening in your browser. You can close this window."
else
  echo "Python isn't installed yet. Your browser will open the download page."
  echo "Install Python 3, then double-click Start Here.command again."
  open https://www.python.org/downloads/
fi
