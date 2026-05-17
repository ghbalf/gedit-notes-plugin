#!/usr/bin/env bash
set -euo pipefail
DEST="${HOME}/.local/share/gedit/plugins"
SRC="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
mkdir -p "${DEST}"
ln -sfn "${SRC}/notes.plugin" "${DEST}/notes.plugin"
ln -sfn "${SRC}/notes" "${DEST}/notes"
echo "Linked notes plugin into ${DEST}"
