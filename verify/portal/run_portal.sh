#!/bin/bash
# Start the Kanchay verification portal (standard-library Python, no installs). Binds 127.0.0.1:8765, or the next free
# port up to 8774 if 8765 is taken (set PORTAL_PORT to force one). Actual port: data/portal.port
# ./run_portal.sh          foreground
# ./run_portal.sh --bg     background (log: data/portal.log, pid: data/portal.pid)
cd "$(dirname "$0")"; mkdir -p data/jobs
if [ "$1" = "--bg" ]; then
  if [ -f data/portal.pid ] && kill -0 "$(cat data/portal.pid)" 2>/dev/null; then echo "already running (pid $(cat data/portal.pid), port $(cat data/portal.port))"; exit 0; fi
  rm -f data/portal.port
  nohup python3 server.py >> data/portal.log 2>&1 & echo $! > data/portal.pid
  for i in 1 2 3 4 5 6 7 8 9 10; do sleep 1; P=$(cat data/portal.port 2>/dev/null)
    [ -n "$P" ] && curl -sf "http://127.0.0.1:$P/health" | grep -q kanchay-portal && { echo "up: http://127.0.0.1:$P (pid $(cat data/portal.pid))"; exit 0; }; done
  echo "did not come up; see data/portal.log"; exit 1
fi
exec python3 server.py
