#!/bin/bash
# usage: build.sh <brief> <logname>
cd ~/projects/smolvla-psalm
mkdir -p logs
~/.local/bin/cursor-agent -p --force --trust --model composer-2.5 --output-format text "Read $1 in this project and carry out every item completely, autonomously, without asking questions." > logs/$2.log 2>&1
echo "BUILDER_EXIT $?" >> logs/$2.log
~/projects/smolvla-psalm/tools/log.sh "Builder run $2 finished (exit see logs/$2.log)"
