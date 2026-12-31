"""Audit pinned build and engineering dependencies with pip-audit.

Run make audit online. Only exact reviewed package, version and advisory triples may pass.
"""

import json
import subprocess
import sys

# The GF toolchain requires protobuf <4. Pillow has no patched release in this audit.
# Retain the reports and fail on any new advisory or a newly available Pillow fix.
REVIEWED = {
    ("protobuf", "3.20.3", "PYSEC-2026-1805"),
    ("protobuf", "3.20.3", "PYSEC-2026-1806"),
    ("pillow", "13.0.0", "CVE-2026-137940"),
}


def findings(report):
    seen = set()
    for dep in report["dependencies"]:
        if "skip_reason" in dep:
            raise ValueError(f"Incomplete audit: {dep['name']} {dep['skip_reason']}")
        for issue in dep["vulns"]:
            key = (dep["name"].lower(), dep["version"], issue["id"])
            if key in seen:
                continue
            seen.add(key)
            if key not in REVIEWED or (key[0] == "pillow" and issue["fix_versions"]):
                yield key
            else:
                print("Unresolved dependency advisory:", *key)


if __name__ == "__main__":
    for lock in ("requirements.txt", "requirements-tools.txt"):
        result = subprocess.run(
            ["pip-audit", "--disable-pip", "--no-deps", "-f", "json", "-r", lock],
            stdout=subprocess.PIPE,
            text=True,
        )
        if result.returncode not in (0, 1):
            result.check_returncode()
        report = json.loads(result.stdout)
        if not report["dependencies"] or result.returncode != int(
            any(d.get("vulns") for d in report["dependencies"])
        ):
            sys.exit(f"Incomplete audit of {lock}")
        if errors := list(findings(report)):
            sys.exit(f"Unreviewed advisories in {lock}: {errors}")
