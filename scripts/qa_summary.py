"""Build the offline release dashboard from FontBakery and Fontspector reports.

Run make quality to refresh all inputs and write Build/work/Quality.html.
"""

import json
from collections import Counter
from html import escape

from pathlib import Path
from corpus import base_inventories
from presentation import typography
from metadata import NAME, VERSION
from stage import STAGE, WORK
from subset_review import EXPECTED, check_findings, check_digest

PROFILES = {
    "ttf": "Desktop · universal",
    "variable": "Variable · universal",
    "googlefonts": "Google Fonts · binaries",
    "preflight": "Google Fonts · staged",
    "fontspector": "Fontspector · staged",
}
STATUSES = ["PASS", "WARN", "FAIL", "ERROR", "SKIP", "INFO"]


def details(check, status, message):
    return (
        f"<details><summary><b>{escape(status)}</b> {escape(check)}</summary>"
        f"<pre>{escape(message)}</pre></details>"
    )


# Hash the pinned profile's input assignments and check IDs, never the outcomes.
BAKERY_CHECKS = {
    "ttf": "4f8112ccffd328e68673db2aaa21890ca6d611779cc0fde39e041ce3e17c10fc",
    "variable": "8b0d8b774c30dda32285da27b9a911c3e075dd09048eb42668a37b240c532cc5",
    "googlefonts": "ff9291cc1f5db65c11eecc01e360d14b34d0514668075c7c5f8b38d626b2c66b",
}


# Check the exact skipped inputs separately. The two Google profiles share
# check IDs but have different metadata available at runtime.
REVIEWED_SKIPS = {
    "ttf": "6e2999cdc42a102d29b8b9ed1c9ae1436d108ff961d85f3b993df81c904e5e2d",
    "variable": "38eb3ae1b7b03525679c873b2d0780e3126a94f381e8362a16f4c27b1823fe3a",
    "googlefonts": "8f82f7a53efb366e17ed3b6030dd6035a721c88aae0275a47697ec705c78a46f",
    "preflight": "066d8a0d4d8248fe6b41359d2a166901577ade11e661846455cc10c913aaf889",
}


def bakery_totals(data, profile):
    checks = [c for s in data["sections"] for c in s["checks"]]
    counts = Counter(c["result"] for c in checks)
    if not counts["PASS"] or counts != Counter(data["result"]) or not set(counts) <= set(STATUSES):
        raise ValueError(f"Inconsistent {profile} report")
    if counts["FAIL"] or counts["ERROR"]:
        raise ValueError(f"Failed FontBakery checks: {profile}")
    expected = BAKERY_CHECKS["googlefonts" if profile == "preflight" else profile]
    inputs = [(json.dumps((c["key"], c.get("filename"))), c["result"]) for c in checks]
    if check_digest(key for key, _ in inputs) != expected:
        raise ValueError(f"Changed FontBakery check inventory: {profile}")
    skipped = (key for key, status in inputs if status == "SKIP")
    if check_digest(skipped) != REVIEWED_SKIPS[profile]:
        raise ValueError(f"Unreviewed FontBakery skip change: {profile}")
    return counts


def report():
    rows, issues = [], []
    for profile, label in PROFILES.items():
        data = json.loads((WORK / f"{profile}.json").read_text())
        if profile == "fontspector":
            check_findings(data)
            totals = data["summary"]
        else:
            totals = bakery_totals(data, profile)
        if not totals.get("PASS") or totals.get("(not finished)") or totals.get("FATAL"):
            raise ValueError(f"Incomplete {profile} profile: {totals}")
        cells = "".join(f"<td>{totals.get(status, 0)}</td>" for status in STATUSES)
        rows.append(f'<tr><th><a href="{profile}.html">{label}</a></th>{cells}</tr>')
        if profile == "preflight":
            for group in data["sections"]:
                for check in group["checks"]:
                    status = check["result"]
                    if status not in ("WARN", "FAIL", "ERROR"):
                        continue
                    message = "\n".join(
                        entry["message"]["message"]
                        for entry in check["logs"]
                        if entry["status"] == status
                    )
                    issues.append(details(check["key"][1], status, message))
        if profile == "fontspector":
            for group in data["results"].values():
                for checks in group.values():
                    for check in checks:
                        for item in check["subresults"]:
                            if item["severity"] in ("WARN", "FAIL", "ERROR"):
                                issues.append(
                                    details(check["check_id"], item["severity"], item["message"])
                                )

    cases = "".join(
        f"<li>{escape(language)} · {escape(sample)} · {' '.join('U+' + c for c in codes.split())}</li>"
        for language, sample, codes in EXPECTED
    )
    inventory = base_inventories()
    auxiliary = "".join(f"<li>{escape(row[1])} · {row[9]}</li>" for row in inventory if row[9])
    gaps = Path("tests/subset-gaps.txt").read_text().split()
    metadata = escape((STAGE / "METADATA.pb").read_text())
    return f"""<!doctype html>
<html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{escape(NAME)} · Quality</title>
<style>
body{{max-width:56rem;margin:5vh auto;padding:0 5vw;font:18px/1.55 Proof;color:#201f2e}}
h1,h2{{line-height:1.2;letter-spacing:-.035em}} h2{{margin-top:2em}}
a,b,small{{color:#543cb0}}small{{font-weight:650;letter-spacing:.08em}}
div{{overflow:auto}}table{{width:100%;border-collapse:collapse;text-align:right;font-variant-numeric:tabular-nums}}
th:first-child{{text-align:left}}td,th,details{{padding:.65em;border-bottom:1px solid #ddd}}
summary{{cursor:pointer;overflow-wrap:anywhere}}pre{{white-space:pre-wrap;overflow-wrap:anywhere;background:#f5f4fa;padding:1em}}
{typography()}
</style>
<main>
<small>OFFLINE REVIEW · {escape(VERSION)}</small><h1>{escape(NAME)} · Google Fonts readiness</h1>
<p>Offline validation only. A passing build does not imply catalogue acceptance. Each row opens its full report. Profiles overlap. Skipped checks remain unverified.</p>
<div><table><thead><tr><th>Profile</th>{"".join(f"<th>{s}</th>" for s in STATUSES)}</tr></thead>
<tbody>{"".join(rows)}</tbody></table></div>
<h2>Language evidence</h2>
<p>{len(inventory)} Latin-script records have complete base inventories.
{sum(bool(r[5]) for r in inventory)} have usable reference texts
({sum(r[5] for r in inventory)} samples). These counts include variants and do not certify natural usage.</p>
<details><summary>Auxiliary gaps · {sum(bool(r[9]) for r in inventory)} records</summary>
<ul>{auxiliary}</ul></details>
<h2>Google Fonts review</h2>
<details><summary>{len(gaps)} code points outside the declared delivery subsets</summary>
<p>{" ".join(gaps)}</p></details>
<p>Check the staged metadata, authorship, license and specimen before submitting.
Confirm the axis range against the live catalogue separately. The date below is a staging value.</p>
<details><summary>Candidate METADATA.pb</summary><pre>{metadata}</pre></details>
<details><summary>{len(EXPECTED)} language samples at risk after subsetting</summary>
<p>The complete fonts shape these samples locally. Check the affected code points with the onboarding team before relying on hosted delivery.</p>
<ul>{cases}</ul></details>
<h2>Staged findings</h2>{"".join(issues)}
</main></html>"""


if __name__ == "__main__":
    output = WORK / "Quality.html"
    output.write_text(report())
    print(output)
