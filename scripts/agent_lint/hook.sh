#!/bin/sh
set -eu
root=$(cd "$(dirname "$0")/../.." && pwd)
cd "$root"
has_deps() {
    [ -x "${1:-}" ] && "$1" -c "import markdown_it, yaml" 2>/dev/null
}
python=
for candidate in \
    .venv/bin/python \
    "${VIRTUAL_ENV:+$VIRTUAL_ENV/bin/python}" \
    "$(dirname "$(git rev-parse --path-format=absolute --git-common-dir)")/.venv/bin/python"
do
    if has_deps "$candidate"; then
        python=$candidate
        break
    fi
done
exec "${python:-python3}" scripts/agent_lint/feedback.py
