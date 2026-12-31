# Upstream projects and GitHub Releases

We maintain a type collection in one repository. Each family has editable UFOs, Designspaces, features and a small TOML manifest. A single command builds the fonts. CI verifies two builds, runs the quality checks and attaches versioned assets and SHA-256 checksums to a release.

We currently commit the two variable TTFs and keep static TTFs, WOFF2s, proof pages and diagnostic reports out of Git. We would value clarification on a few conventions.

1. Can a tagged upstream repository omit compiled binaries entirely if the release ZIP contains the complete distribution and a reproducible build is available? If binaries are required in Git, are the two variable TTFs sufficient?
2. For several related families, can each use its own source directory, release archive and version tag? Which tag form works best for automated ingestion, for example `1.122`, `v1.122` or a family-qualified tag?
3. Is there a preferred archive layout for the variable fonts, OFL text, credits and article assets? Should a project supply a separate archive limited to Google Fonts inputs?
4. Would a checked-in family manifest and generated release metadata be useful for onboarding? Which fields should remain exclusively under catalogue control?
5. Could the guide include a small source-only example and a multi-family example with a recommended release workflow?

The [upstream guide](https://googlefonts.github.io/gf-guide/upstream.html) lists a binary directory among the essentials. The [project template](https://github.com/googlefonts/googlefonts-project-template) describes release automation, and the [metadata guide](https://googlefonts.github.io/gf-guide/metadata.html) describes archive URLs. A short statement on how these fit together would help maintainers avoid unnecessary binary history.
