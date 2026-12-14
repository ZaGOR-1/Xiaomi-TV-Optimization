#!/usr/bin/env bash
set -euo pipefail

cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.."
bash -n scripts/check.sh
shellcheck scripts/check.sh
ruff check scripts tests
python3 scripts/check_repository.py
python3 scripts/tv_toolkit.py validate-profiles
python3 -m unittest discover -s tests -v
gitleaks dir --redact=100 --no-banner .
if ! git diff --cached --quiet; then
  gitleaks git --staged --redact=100 --no-banner .
fi
if [[ -n $(git for-each-ref --count=1 --format='%(refname)') ]]; then
  gitleaks git --log-opts='--all' --redact=100 --no-banner .
fi
