#!/bin/bash
# Reversible RAM guard for the code-v4infra rerun: SIGSTOP the Lean dev workers (and their REPL children) when
# MemAvailable < 800 MB, SIGCONT them when > 2000 MB. Logged in runs/PAUSES.log. Never kills anything.
L=/work/lean_eval/runs/PAUSES.log; PIDS="2258805 2262782 2264802 2190330"; paused=0
tree() { for p in $PIDS; do [ -d /proc/$p ] && echo $p && pgrep -P $p; for c in $(pgrep -P $p); do pgrep -P $c; for g in $(pgrep -P $c); do pgrep -P $g; done; done; done | sort -u; }
while [ ! -f /work/lean_eval/exp/memguard_v4i.stop ]; do
  a=$(awk '/MemAvailable/{print int($2/1024)}' /proc/meminfo)
  if [ $paused = 0 ] && [ $a -lt 800 ]; then t=$(tree); kill -STOP $t 2>/dev/null; paused=1; echo "$(date '+%F %T') memguard_v4i SIGSTOP Lean workers ($a MB available): $(echo $t|tr '\n' ' ')" >> $L; fi
  if [ $paused = 1 ] && [ $a -gt 2000 ]; then t=$(tree); kill -CONT $t 2>/dev/null; paused=0; echo "$(date '+%F %T') memguard_v4i SIGCONT Lean workers ($a MB available)" >> $L; fi
  sleep 10
done
[ $paused = 1 ] && { t=$(tree); kill -CONT $t 2>/dev/null; echo "$(date '+%F %T') memguard_v4i stop: SIGCONT Lean workers" >> $L; }
