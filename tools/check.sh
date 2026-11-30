#!/bin/bash
# usage: check.sh <brief> <logname>
cd ~/projects/smolvla-psalm
mkdir -p logs reviews
~/.local/bin/grok --prompt-file "$1" --always-approve --cwd ~/projects/smolvla-psalm --output-format plain --no-memory > logs/$2.log 2>&1
echo "CHECKER_EXIT $?" >> logs/$2.log
~/projects/smolvla-psalm/tools/log.sh "Checker run $2 finished (exit see logs/$2.log)"
