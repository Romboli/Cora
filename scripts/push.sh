#!/bin/bash
# Verify the destination and every outgoing commit before transfer. Installed by make setup.
set -euo pipefail
remote=$1
changed=false
while read -r local_ref head target base; do
    case "$target" in
        refs/heads/main) echo "Use a topic branch and pull request for main." >&2; exit 1 ;;
        refs/tags/*)
            if [[ ! $base =~ ^0+$ ]]; then
                echo "Release tags are immutable." >&2; exit 1
            fi ;;
        refs/heads/*) ;;
        *) echo "Unsupported outgoing ref." >&2; exit 1 ;;
    esac
    if [[ "$remote" != origin || "${2:-}" != https://github.com/Romboli/Cora.git ||
          $(gh api repos/Romboli/Cora --jq .private) != false ]]; then
        echo "Blocked unverified destination." >&2
        exit 1
    fi
    [[ "$local_ref" == "(delete)" ]] && continue
    .venv/bin/python scripts/privacy.py outgoing "$target" "$head"
    if [[ "$target" == refs/tags/* ]]; then
        git merge-base --is-ancestor "$head" refs/remotes/origin/main
        PYTHONPATH=scripts .venv/bin/python -c 'import sys,metadata; metadata.validate_tag(sys.argv[1])' "${target#refs/tags/}"
        continue
    fi
    if [[ $base =~ ^0+$ ]]; then
        base=$(git merge-base "$head" refs/remotes/origin/main)
    fi
    git merge-base --is-ancestor "$base" "$head"
    if [[ "$base" != "$head" ]]; then
        .tools/bin/cz check --allowed-prefixes --rev-range "$base..$head"
        gitleaks git --redact=100 --no-banner --log-opts="$base..$head" .
        changed=true
    fi
done
if [[ $changed == true ]]; then
    make push-check
fi
