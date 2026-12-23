#!/bin/bash
# usage: run_all.sh <work dir>. All YOHO 315, 305 and 325 deg cases on three grids (background 64, 48 and 36 m), one after another. Safe to start again after an interruption.
P=$(cd "$(dirname "$0")" && pwd); mkdir -p "$1"; cd "$1" || exit 1; exec 8> .lock; flock -n 8 || { echo "queue already running"; exit 1; }
for c in 315_64 315_48 305_64 325_64 305_48 325_48 315_36 305_36 325_36; do
  [ -f $c/.done ] && continue
  [ -f $c/info.json ] || python3 "$P/case.py" make yoho-town-3-29h ${c%_*} ${c#*_} $c
  "$P/run.sh" "$PWD/$c" 8>&- && python3 "$P/case.py" read $c > /dev/null && touch $c/.done
  echo "$(date +%T) $c $(cat $c/result.json)"
done
echo "all cases finished"
