# Development guide

For contributors and automated agents.

## Engineering principles

1. **Single source of truth.** Assign one authoritative source to each fact.
2. **Derive whenever possible.** Generate values that can be measured or computed.
3. **Reference instead of repeating.** Link to the owner of a rule or explanation.
4. **Automate enforceable rules.** Turn repeatable requirements into build checks.
5. **Document intent.** Explain constraints and decisions that code alone cannot convey.
6. **Keep history in Git.** Describe current behavior in documentation.
7. **Separate sources from artifacts.** Keep editable inputs and approved references in Git. Publish products through releases.
8. **Remove obsolete information.** Retire stale instructions, unused fixtures and temporary reports.

## Environment

Use macOS with Homebrew, Make, Swift, Chrome, Python [version](.python-version) and Node [version](.node-version). Follow the [quick start](README.md#development). Make selects the local virtual environment. CI uses the same setup. Run `make help` for the command list.

Keep temporary work under `Build/work/`. Cleaning removes this entire directory. Use Make for all tasks. A checkout accepts one invocation at a time.

## Where to edit

| Input                                       | Responsibility                                                                  |
| ------------------------------------------- | ------------------------------------------------------------------------------- |
| [project.toml](project.toml)                | Shared identity, repository, license and vendor                                 |
| [Family manifest](sources/Cora/family.toml) | Version, designer, Google Fonts settings, editorial paragraphs and review notes |
| [Family page](documentation/Cora/README.md) | Handwritten content below the family notes boundary and links to design sources |
| [Toolchain](scripts/setup.sh)               | External tools and verified downloads                                           |
| [Python inputs](requirements.in)            | Direct dependencies. Keep the resolved requirements file in sync.               |

After metadata changes run `make metadata`. Never patch a compiled font. Run `make docs` after building to refresh the family page, specimen and article. Preserve the family notes boundary.

For another family, add a sibling under `sources/` with its own TOML, UFOs, Designspaces and shared features. Use `make build FAMILY=<Family>` for isolated output. Add a page under `documentation/<Family>/` and review its fixtures before enabling documentation and releases. Only the default family has those profiles today.

Keep source code, interface text and documentation in English. Preserve the language of proof samples. Start scripts with their purpose, caller and invocation. Reuse existing shaping, staging and test helpers. Prefer a small change over a new dependency or abstraction.

## Preserve the design

- Preserve approved letterforms and optical corrections. Compare roman and italic at every named weight and across the affected interpolation range. Inspect outlines enlarged and rasterized at reading sizes.
- Check spacing in words, beside punctuation and across style changes where kerning stops. For marks, compare composed and decomposed text, stacking and attachment in relevant languages. Check accents and dots for collisions, clipping and unintended loss.
- Verify affected features alone and in combination. Compare static and variable output in TTF and WOFF2. Use the proof for optical judgment and measurements for repeatable failures.

## Make failures observable

- Give each test a distinct failure to detect. For a confirmed defect, demonstrate a failing case on the old behavior and a pass on the fix. Use an independent expectation. Include a nearby case that should remain unchanged.
- Before extending coverage, check whether an existing test or corpus entry can carry the case. Keep randomized probes reproducible and retain a minimal failing example.
- Challenge critical checks with a deliberate fault and a valid control. Report what was exercised, what failed as expected and what remains unverified. Distinguish measured results from estimates.
- Investigate every new failure, skip and warning. Document the reason, scope and evidence for each exception or tolerance change. Never refresh a baseline solely to make a check pass.

## Verification

- Run `make test` after changes. Rebuild first for changes to the font. For web or proof changes run `make browser`. Open `Build/work/proof/index.html` for optical review.
- Check the [identity sheet](tests/data/identity.png) at reading and display sizes. For intentional changes render `identity_sheet()[0]` from [the raster tests](tests/test_rasterization.py) into the work directory, review each changed cell and commit the approved replacement. Never auto-update this baseline.
- For engineering changes preserve the version and compare every distribution file with the starting revision by SHA-256. Check for unexpected tracked and untracked outputs.
- Keep common features in shared FEA files and master-specific corrections in their UFOs. Commit reviewed changes to sources, generated family documentation, specimen and the two variable TTF references together.

## Commits

Follow [Conventional Commits](https://www.conventionalcommits.org/en/v1.0.0/) for every commit. Use `type(scope): description` with optional scope and optional `!` before the colon. Explain motivation in the body. For example, `fix(shaping): preserve adjacent accents`. Squash or rebase to keep merge subjects compliant.

Commitizen checks the message and the incoming range. Use `.tools/bin/cz commit` for interactive authoring or Git directly. Setup installs [commit checks](.pre-commit-config.yaml) and [push protection](scripts/push.sh) in standard clones. Run `make check` for the same source checks and `make audit` for the online dependency and history scans. Review version-specific exceptions in [audit.py](scripts/audit.py) when updating dependencies.

Use topic branches and pull requests. Require Cora QA before merging. Protect main and release tags, disallow force pushes and deletion, require resolved conversations and linear history.

## Publication privacy

Keep personal identities, local paths and host information out of filenames, messages, credits, binaries and reports. Use the institutional identity or your GitHub login and matching ID-based noreply address for commit metadata only. Keep personal email and local account names out of the project. See [identity checks](scripts/privacy.py). Keep one private identifier per line in the untracked Git metadata file `.git/cora-privacy`. Never commit that list. Check the index with `make lint`.

Use a new Git root for the initial public snapshot. Never change the visibility of the original repository or import its history, issues, logs or releases. Validate all proposed public ancestors with `.venv/bin/python scripts/privacy.py history HEAD` before transfer. Review all changes and package checksums privately. Authorize only the exact reviewed commit and files. Push only reviewed topic branches to the public origin. GitHub records the acting profile. Use UTC for local commits. Git identity alone does not hide the account acting on GitHub. CI runs after transfer and cannot prevent disclosure.

## Distribution

Run `make release` in a clean checkout. The isolated candidate replaces local outputs only after all checks succeed. Inspect the proof, web kit and dashboard, then verify the downloaded assets with `shasum -a 256 -c SHA256SUMS` from the directory containing them.

The [quality workflow](.github/workflows/qa.yml) compares a second build and checks committed references. A maintainer creates a lightweight `v<version>` tag on an approved main commit to trigger [publication](.github/workflows/release.yml). Staging is local. Review [open Google Fonts questions](documentation/GoogleFonts.md) before submission.
