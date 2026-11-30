#!/bin/bash
# usage: log.sh "message"   -> appends timestamped line under ## Log
f=~/projects/smolvla-psalm/STATUS.md
python3 - "$f" "$(date '+%Y-%m-%d %H:%M CT') — $*" <<'P'
import sys
f,line=sys.argv[1],sys.argv[2]
t=open(f).read()
marker="## Log (America/Chicago)\n"
i=t.index(marker)+len(marker)
j=t.find("\n## ",i)
if j==-1: j=len(t)
body=t[i:j].rstrip("\n")
t=t[:i]+body+"\n- "+line+"\n"+t[j:]
open(f,"w").write(t)
P
