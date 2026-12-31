#!/bin/bash
# Keep interactive pushes private. Installed by make setup as the pre-push hook.
set -euo pipefail
remote=$1
changed=false
while read -r local_ref head target base; do
    case "$target" in
        refs/heads/main) echo "Use a topic branch and pull request for main." >&2; exit 1 ;;
        refs/tags/*) echo "Release tags are immutable and publisher-only." >&2; exit 1 ;;
        refs/heads/*) ;;
        *) echo "Unsupported outgoing ref." >&2; exit 1 ;;
    esac
    if [[ "$remote" != origin || "${2:-}" != https://github.com/Romboli/Cora.git ||
          $(gh api repos/Romboli/Cora --jq .private) != true ]]; then
        echo "Interactive pushes to public or unverified destinations are disabled." >&2
        exit 1
    fi
    [[ "$local_ref" == "(delete)" ]] && continue
    if [[ $base =~ ^0+$ ]]; then
        base=$(git merge-base "$head" "refs/remotes/$remote/main")
    fi
    git merge-base --is-ancestor "$base" "$head"
    .venv/bin/python scripts/privacy.py outgoing "$target" "$head" "$base"
    if [[ "$base" != "$head" ]]; then
        .tools/bin/cz check --allowed-prefixes --rev-range "$base..$head"
        changed=true
    fi
done
if [[ $changed == true ]]; then
    make push-check
fi
