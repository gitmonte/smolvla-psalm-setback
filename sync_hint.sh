#!/usr/bin/env bash
# Print the copy command for a pod stop. Pass a remote spec or use the placeholder.
REMOTE="${1:-user@remote:~/smolvla-psalm-backup}"
cat <<EOF
rsync -av --relative results.csv logs/ videos/ config.json report.md ${REMOTE}/
scp results.csv config.json report.md ${REMOTE}/
scp -r logs videos ${REMOTE}/
EOF
